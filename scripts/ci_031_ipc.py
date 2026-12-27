"""Observe Linux spawn failures without changing solver replies or their deadlines."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys


def disposition():
    # getsignal() only knows what the Python runtime installed. A native
    # dependency can change the kernel disposition behind its back.
    flags = {s.split(":")[0]: int(s.split()[1], 16)
             for s in Path("/proc/self/status").read_text().splitlines()
             if s.startswith(("SigIgn:", "SigCgt:", "SigBlk:"))}
    return {sig.name: [k for k, mask in flags.items() if mask & (1 << (sig - 1))]
            for sig in (signal.SIGPIPE, signal.SIGCHLD)}


def python_pipes():
    before = disposition()
    if "SigIgn" not in before["SIGPIPE"]:
        if signal.getsignal(signal.SIGPIPE) != signal.SIG_IGN or before["SIGPIPE"]:
            raise RuntimeError("unexpected custom SIGPIPE disposition")
        signal.signal(signal.SIGPIPE, signal.SIG_IGN)
    if disposition()["SIGPIPE"] != ["SigIgn"]:
        raise RuntimeError("CPython pipe handling unavailable")
    return before


def synthetic(output):
    """No solver import, mesh or FEM. Isolate a closed reader in each process."""
    summary = {}
    for mode in ("native", "default", "restored"):
        run = subprocess.run([sys.executable, "-B", __file__, mode], capture_output=True,
                             text=True, timeout=30, check=False)
        lines = [json.loads(x[4:]) for x in run.stdout.splitlines() if x.startswith("IPC ")]
        summary[mode] = dict(exit=run.returncode, states=lines)
        print(mode, summary[mode], flush=True)
        if not lines or run.returncode != (0 if lines[-1]["SIGPIPE"] == ["SigIgn"] else -signal.SIGPIPE):
            raise RuntimeError("unexpected closed pipe result: " + run.stderr[-512:])
    if summary["default"]["exit"] != -signal.SIGPIPE or summary["restored"]["exit"] != 0:
        raise RuntimeError("negative pipe control failed")
    with output.open("x", encoding="utf-8") as f:
        json.dump(summary, f, sort_keys=True)


def control(mode):
    import ctypes

    def trace():
        print("IPC " + json.dumps(disposition()), flush=True)

    trace()
    if mode == "native":
        import gmsh
        trace()
        gmsh.initialize([], readConfigFiles=False)
        trace()
        gmsh.finalize()
    elif mode in ("default", "restored"):
        # Simulate a native reset without modifying CPython's handler table.
        libc = ctypes.CDLL(None)
        libc.signal.argtypes = [ctypes.c_int, ctypes.c_void_p]
        libc.signal.restype = ctypes.c_void_p
        libc.signal(signal.SIGPIPE, None)
        trace()
        if mode == "restored":
            python_pipes()
    else:
        raise ValueError(mode)
    trace()
    reader, writer = os.pipe()
    os.close(reader)
    try:
        os.write(writer, b"probe")
    except BrokenPipeError:
        return
    finally:
        os.close(writer)
    raise RuntimeError("write unexpectedly succeeded")


class SpawnEvidence:
    """Append bounded diagnostic fields directly to the supervised log."""

    def __init__(self, scratch):
        if not os.path.samefile(scratch / "pytest.log", "/proc/self/fd/2"):
            raise RuntimeError("expected the supervised log")
        # A duplicate shares the file offset with the supervisor. Pytest
        # redirects fd 2 during each call, then restores it for its summary.
        self.log = os.fdopen(os.dup(2), "wb", buffering=0)
        self.last = disposition()
        self.node = ""

    def record(self, **fields):
        self.log.write(("\nQF_IPC " + json.dumps(dict(node=self.node, **fields), sort_keys=True) + "\n").encode())

    def observe(self, frame, event, result):
        if (event == "return" and frame.f_code.co_name == "_spawn_monitored"
                and frame.f_globals.get("__name__") == "solveur.experimental.eas_residual.bounded_exact_supervisor"
                and isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], dict)):
            allowed = {"reason", "seconds", "child_exitcode", "sampled_peak_rss_bytes"}
            self.record(monitor={k: v for k, v in result[1].items() if k in allowed})

    def pytest_runtest_setup(self, item):
        self.node = item.nodeid
        if self.node.startswith("tests/unit/test_eas_"):
            before = python_pipes()
            if "diagnostic_accepted_result" in self.node or "diagnostic_adapter" in self.node:
                self.record(start=before, effective=disposition())
                if sys.getprofile() is not None:
                    raise RuntimeError("cannot replace an existing profiler")
                sys.setprofile(self.observe)

    def pytest_runtest_teardown(self, item):
        if sys.getprofile() == self.observe:
            sys.setprofile(None)
        current = disposition()
        if current != self.last:
            self.record(previous=self.last, current=current)
            self.last = current

    def pytest_runtest_logreport(self, report):
        if report.failed and report.nodeid.startswith("tests/unit/test_eas_"):
            self.record(failure=report.when, stderr=report.capstderr[-3072:])


def probe_spawn(science_scripts, output, *, current=False):
    """Recreate the conflicting path order with a real, non-solver spawn."""
    import __main__
    import multiprocessing as mp
    import tempfile

    scripts = Path(__file__).resolve().parent
    worker = scripts / "ci_031_r6_worker.py"
    # This isolated process reproduces the path order inherited from pytest.
    sys.path.insert(0, str(science_scripts.resolve(strict=True)))
    import ci_main_reviewed_suite as shadow
    path = (science_scripts / "ci_main_reviewed_suite.py").resolve()
    expected = ("f53aec48dce4350f0dc241768d37d3b115f0a44da68d579d60d16ffb9b53b674" if current else
                "9074e98ff9789451968eed6958987c0d93506dad9e2278c534642b3c7770c5ba")
    if (Path(shadow.__file__).resolve() != path or hashlib.sha256(path.read_bytes()).hexdigest() != expected
            or hasattr(shadow, "validate_scope_entry") != current):
        raise RuntimeError("unexpected child suite identity or API")
    __main__.__file__ = str(worker)
    ctx = mp.get_context("spawn")
    sizes = [32, 262144]
    with tempfile.TemporaryDirectory() as tmp:
        for size in sizes:
            dst = Path(tmp) / str(size)
            payload = bytes(range(32)) * (size // 32)
            child = ctx.Process(target=dst.write_bytes, args=(payload,))
            child.start()
            child.join(20)
            if child.is_alive():
                child.kill()
                child.join()
                raise RuntimeError("spawn timeout")
            if child.exitcode != 0 or dst.read_bytes() != payload:
                raise RuntimeError("child did not finish")
            child.close()
    with output.open("x", encoding="utf-8") as stream:
        json.dump({"shadowed": True, "sizes": sizes, "exits": [0, 0]}, stream)


if __name__ == "__main__":
    if sys.argv[1] == "spawn":
        probe_spawn(Path(sys.argv[2]), Path(sys.argv[3]))
    elif sys.argv[1] == "spawn-current":
        probe_spawn(Path(sys.argv[2]), Path(sys.argv[3]), current=True)
    elif sys.argv[1] == "probe":
        synthetic(Path(sys.argv[2]))
    else:
        control(sys.argv[1])
