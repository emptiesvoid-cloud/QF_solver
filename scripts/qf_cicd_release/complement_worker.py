"""Execute one reviewed engineering batch inside the existing bounded worker.

The caller authenticates the plan and verifies the checkout and recovered
archive. Runtime checks below are defense in depth for trusted tests; Python
profiling does not isolate native code or independently spawned interpreters.
"""
from __future__ import annotations

from contextlib import contextmanager
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
from ci_031_r6_contract import save

CLI = (
    ("-m", "compileall", "-q", "src", "scripts", "tests", "qf_solver.py", "mitc4_solver.py"),
    ("qf_solver.py", "verify", "--quick"),
    ("mitc4_solver.py", "verify", "--quick"),
    ("qf_solver.py", "verify-tet10"),
)
TEST_GROUPS = {"engineering", "documentation", "wp14", "benchmark"}


def _context(source: Path, recovered: Path) -> Path:
    source = source.resolve(strict=True)
    recovered = recovered.resolve(strict=True)
    scratch = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
    if (Path.cwd().resolve() != source or not recovered.is_dir()
            or Path(os.environ["TEMP"]).resolve() != scratch
            or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1"
            or any(any(word in key.upper() for word in
                       ("TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "QF_MANIFEST_", "QF_APPROVED_", "GITHUB_"))
                   for key in os.environ)):
        raise ValueError("Invalid bounded engineering worker context")
    spec = importlib.util.find_spec("solveur")
    if spec is None or spec.origin is None or Path(spec.origin).resolve() != source / "src/solveur/__init__.py":
        raise ValueError("Solver origin does not match the reviewed checkout")
    return scratch


def _selection(batch: dict) -> tuple[str, list]:
    group = batch["group"]
    selected = batch["selected"]
    if (batch.get("obligatory") is not True or batch.get("omissions") != []
            or batch.get("separate_scratch") is not True or not isinstance(selected, list)):
        raise ValueError("Invalid engineering batch")
    if group == "cli":
        if batch["unit"] != "argv" or len(selected) != len(CLI) or tuple(
                tuple(args) for args in selected) != CLI:
            raise ValueError("CLI selection differs from the reviewed commands")
    elif group == "mitc4":
        if batch["unit"] != "argv" or selected != [["qf_solver.py", "verify"]]:
            raise ValueError("Unexpected MITC4 command")
    elif group in TEST_GROUPS:
        if (batch["unit"] != "pytest" or not selected or (group == "benchmark" and len(selected) != 1)
                or len(set(selected)) != len(selected)
                or not all(isinstance(n, str) and n.startswith("tests/") and "::test_" in n for n in selected)):
            raise ValueError("Invalid exact pytest selection")
    else:
        raise ValueError("Unknown engineering group")
    return group, selected


def _run_cli(commands: list, scratch: Path) -> int:
    records = []
    for args in commands:
        # Bind the child to the same checkout validated by _context and the audit hook.
        status = subprocess.run([sys.executable, "-B", *args], cwd=Path.cwd(), check=False).returncode
        records.append(dict(argv=args, code=status))
        if status:
            break
    save(scratch / "coverage.json", records)
    return status


def worker(batch, source, recovered) -> int:
    """Run exactly one caller-authenticated batch without optional omissions."""
    source = Path(source).resolve(strict=True)
    recovered = Path(recovered).resolve(strict=True)
    # Resolve the checkout before importing the solver or running pytest.
    sys.path[:0] = [str(source / "src"), str(source)]
    scratch = _context(source, recovered)
    group, selected = _selection(batch)
    if group == "wp14":
        os.environ.update(QF_SOLVER_EVIDENCE_ARCHIVE_ROOT=str(recovered),
                          QF_SOLVER_RUN_RECOVERED_EVIDENCE="1")
    os.environ.update(
        PYTHONPYCACHEPREFIX=str(scratch / "bytecode"),
        PYTHONPATH=os.pathsep.join((str(source / "src"), str(source))),
        HYPOTHESIS_STORAGE_DIRECTORY=str(scratch / "hypothesis"),
        MKL_NUM_THREADS="1",
    )
    with scope_guard():
        if batch["unit"] == "argv":
            return _run_cli(selected, scratch)
        from ci_031_r6_worker import run_tests

        return run_tests(selected, {}, "engineering-complement", scratch)


_audit_state = None
_audit_installed = False


def _permitted_process(executable, args, cwd, root):
    """Recognize the subprocess forms used by the reviewed tests and launchers."""
    if not isinstance(args, (list, tuple)) or not args:
        return False
    try:
        argv = [os.fsdecode(a) for a in args]
        program = os.fsdecode(executable)
        working = Path.cwd() if cwd is None else Path(os.fsdecode(cwd))
        if working.resolve() != root:
            return False
        resolved = Path(shutil.which(program) or program).resolve()
        git = shutil.which("git")
        if git and resolved == Path(git).resolve():
            tail = argv[1:]
            return (
                len(tail) == 2 and tail[0] == "rev-parse"
                and (tail[1] in {"HEAD", "HEAD^{tree}"} or ":" in tail[1])
                or len(tail) == 3 and tail[:2] == ["cat-file", "-e"] and ":" in tail[2]
                # Exact read used by solveur.io.manifest.git_source_state.
                or tail == ["status", "--porcelain"]
                or tail == ["status", "--porcelain=v1", "-z", "--untracked-files=all"]
                or tail == ["ls-files", "-v", "-z", "--cached"]
                or tail == ["ls-files", "--others", "--exclude-standard", "-z"]
                or tail == ["ls-files", "--cached", "--others", "--exclude-standard"]
                or len(tail) == 3 and tail[:2] == ["cat-file", "blob"]
                and len(tail[2]) == 40 and all(c in "0123456789abcdef" for c in tail[2])
                or tail == ["diff", "--binary", "HEAD", "--"]
            )
        # platform.processor() may use uname; platform.architecture() can
        # inspect the interpreter with file on Linux.
        fonts = shutil.which("fc-list")
        if fonts and resolved == Path(fonts).resolve():
            # Matplotlib queries fontconfig while importing the plotting backend.
            return argv[1:] in (["--help"], ["--format=%{file}\\n"])
        uname = shutil.which("uname")
        file_cmd = shutil.which("file")
        if uname and resolved == Path(uname).resolve():
            return argv[1:] == ["-p"]
        if file_cmd and resolved == Path(file_cmd).resolve():
            return (len(argv) == 3 and argv[1] == "-b"
                    and Path(argv[2]).resolve() == Path(sys.executable).resolve())
        if resolved != Path(sys.executable).resolve():
            return False
        tail = argv[1:]
        if tail[:1] == ["-B"]:
            tail = tail[1:]
        if tuple(tail) in CLI or tail == ["qf_solver.py", "verify"]:
            return True
        # Only the selected RBE2 test launches solve. Its input is frozen and
        # its output belongs to the current bounded scratch volume.
        if (len(tail) != 7 or tail[:3] != ["qf_solver.py", "solve", "--input"]
                or tail[4] != "--output" or tail[6] != "--overwrite"):
            return False
        input_path = Path(tail[3]).resolve()
        output_path = Path(tail[5]).resolve()
        scratch = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve()
        return (input_path == (root / "examples/rbe2_rigid_arm.json").resolve()
                and output_path.name == "rbe2_result.json" and output_path.is_relative_to(scratch))
    except (KeyError, TypeError, ValueError, OSError):
        return False


def _process_audit(event, arguments):
    """Remain inert outside the scope; audit hooks cannot be removed in Python."""
    state = _audit_state
    if state is None:
        return
    if event == "subprocess.Popen":
        executable, argv, cwd, _env = arguments
        if not _permitted_process(executable, argv, cwd, state[0]):
            state[1].append("unreviewed subprocess")
            raise RuntimeError("Subprocess is outside the reviewed engineering scope")
    elif event in {"os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.forkpty"}:
        state[1].append("unreviewed process")
        raise RuntimeError("Process launch is outside the reviewed engineering scope")


@contextmanager
def scope_guard():
    """Refuse entry to the authority even if a test handles the raised exception."""
    global _audit_state, _audit_installed
    if _audit_state is not None:
        raise RuntimeError("Nested engineering scope")
    if not _audit_installed:
        sys.addaudithook(_process_audit)
        _audit_installed = True
    monitor = sys.monitoring
    tool = monitor.PROFILER_ID
    violations = []

    def guard(code, offset):
        if (code.co_filename.replace("\\", "/").endswith("/solveur/experimental/shells/campaign_authority.py")
                and code.co_name in {"_from_bytes", "load_campaign_authority", "require_campaign_input"}):
            violations.append("campaign authority")
            raise RuntimeError("M2-J authority is outside this complement")
        return monitor.DISABLE

    monitor.use_tool_id(tool, "release-scope")
    try:
        _audit_state = (Path.cwd().resolve(), violations)
        monitor.register_callback(tool, monitor.events.PY_START, guard)
        monitor.set_events(tool, monitor.events.PY_START)
        yield
        if violations:
            raise RuntimeError("Excluded campaign entry")
    finally:
        _audit_state = None
        monitor.set_events(tool, 0)
        monitor.register_callback(tool, monitor.events.PY_START, None)
        monitor.free_tool_id(tool)
