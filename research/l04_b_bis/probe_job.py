"""Sample process membership and lifetime under the unchanged job adapter."""

import argparse
import ctypes as C
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import psutil

from supervise_replay import LIMITS, THREADS, adapter


def inspect(job, windows, probes, inject, base_python, *, detached=False):
    win = windows.win
    query = win.query_job
    create = win.create_process
    is_member = win.api("IsProcessInJob", [win.W.HANDLE, win.W.HANDLE, C.POINTER(win.W.BOOL)], win.W.BOOL)
    process = win.api("OpenProcess", [win.W.DWORD, win.W.BOOL, win.W.DWORD], win.W.HANDLE)
    terminate = win.api("TerminateProcess", [win.W.HANDLE, win.W.UINT], win.W.BOOL)
    external = win.api("GetCurrentProcess", [], win.W.HANDLE)()
    external_member = win.W.BOOL()
    rejected = None
    samples = []
    attempt = None

    def trace(handle, info_class, buffer, length, returned):
        nonlocal rejected, attempt
        if info_class != 1:
            return query(handle, info_class, buffer, length, returned)
        state = buffer._obj
        ok = query(handle, info_class, buffer, length, returned)
        if not ok:
            return ok
        if not is_member(external, handle, C.byref(external_member)):
            raise C.WinError(C.get_last_error())
        if inject and attempt is None and state.ActiveProcesses == 2:
            text = C.create_unicode_buffer(subprocess.list2cmdline(
                [str(base_python), "-I", "-B", "-c", "raise RuntimeError('must never resume')"]))
            startup = win.STARTUP()
            startup.cb = C.sizeof(startup)
            rejected = win.PROCESS()
            if not win.create_process(None, text, None, None, False, 0x08000004, None, None,
                                      C.byref(startup), C.byref(rejected)):
                raise C.WinError(C.get_last_error())
            accepted = bool(win.assign(handle, rejected.process))
            error = C.get_last_error()
            attempt = {"pid": rejected.pid, "accepted": accepted, "last_error": error,
                       "wait_after_assign": win.wait(rejected.process, 1000)}
            if attempt["wait_after_assign"] != 0:
                assert terminate(rejected.process, 1)
                assert win.wait(rejected.process, 1000) == 0
            ok = query(handle, info_class, buffer, length, returned)

        limits = win.EXTENDED()
        members = windows.PIDLIST()
        assert query(handle, 9, C.byref(limits), C.sizeof(limits), None)
        assert query(handle, 3, C.byref(members), C.sizeof(members), None)
        rows = []
        for pid in members.ids[:members.count]:
            hproc = process(0x00101000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
            if not hproc:
                rows.append({"pid": pid, "open_error": C.get_last_error()})
                continue
            try:
                member = win.W.BOOL()
                assert is_member(hproc, handle, C.byref(member))
                row = {"pid": pid, "in_job": bool(member.value), "wait": win.wait(hproc, 0)}
                try:
                    known = psutil.Process(pid)
                    row.update(image=known.name(), image_directory=Path(known.exe()).parent.name, parent_pid=known.ppid())
                except psutil.NoSuchProcess:
                    pass
                rows.append(row)
            finally:
                win.close(hproc)
        transient = None
        if rejected is not None:
            still_counted = win.W.BOOL()
            assert is_member(rejected.process, handle, C.byref(still_counted))
            transient = {"pid": rejected.pid, "in_job": bool(still_counted.value),
                         "wait": win.wait(rejected.process, 0)}
        row = {"active_accounting": state.ActiveProcesses, "cumulative": state.TotalProcesses,
               "terminated_for_limit": state.TotalTerminatedProcesses, "pid_list_assigned": members.assigned,
               "pid_list_count": members.count, "pids": rows, "rejected_retained_handle": transient,
               "active_limit_readback": limits.BasicLimitInformation.ActiveProcessLimit,
               "flag_active_limit": bool(limits.BasicLimitInformation.LimitFlags & 8)}
        if not samples or row != samples[-1]["observation"]:
            samples.append({"t_seconds": round(time.monotonic() - started, 6), "observation": row})
        if rejected is not None:
            win.close(rejected.thread)
            win.close(rejected.process)
            rejected = None
        return ok

    job.mkdir()
    logs = job / "logs"
    logs.mkdir()
    environment = dict(os.environ, **dict.fromkeys(THREADS, "1"))
    for name in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        environment.pop(name, None)
    def detached_create(app, cmd, pa, ta, inherit, flags, env, cwd, startup, process_info):
        return create(app, cmd, pa, ta, inherit, (flags & ~0x08000000) | 0x8, env, cwd, startup, process_info)

    started = time.monotonic()
    try:
        if detached:
            win.create_process = detached_create
        win.query_job = trace
        receipt = windows.run(probes, cwd=job, environment=environment, output_dir=logs,
                              disk_paths=[job], **LIMITS)
    finally:
        win.query_job = query
        win.create_process = create
        if rejected is not None:
            if win.wait(rejected.process, 0) != 0:
                terminate(rejected.process, 1)
            win.close(rejected.thread)
            win.close(rejected.process)
    assert not receipt["exit_code"] and not receipt["stop_reason"] and not receipt["active_processes_after"]
    return {"receipt": receipt, "samples": samples, "external_pid": os.getpid(),
            "external_is_in_job": bool(external_member.value), "third_assignment": attempt,
            "stdout": (logs / "stdout.log").read_text(encoding="utf-8"),
            "stderr": (logs / "stderr.log").read_text(encoding="utf-8")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scripts", type=Path)
    parser.add_argument("venv_python", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--replay", nargs="+")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir()
    windows = adapter(args.scripts.resolve())
    base = Path(sys.executable).resolve()
    venv = args.venv_python.resolve()
    idle = "import os,time; print(os.getpid(),os.getppid(),flush=True); time.sleep(0.7)"
    observations = {}
    for name, python, inject, detached in (
        ("base_simple", base, False, False),
        ("venv_simple", venv, False, False),
        ("venv_detached", venv, False, True),
        ("base_detached", base, False, True),
        ("venv_gui_launcher", venv.with_name("pythonw.exe"), False, False),
        ("venv_gui_attempted_third", venv.with_name("pythonw.exe"), True, False),
    ):
        observations[name] = inspect(args.output / name, windows, [str(python), "-I", "-B", "-c", idle],
                                     inject, base, detached=detached)
    if args.replay:
        observations["recovery"] = inspect(args.output / "recovery", windows,
                                            [str(venv), "-I", "-B", *args.replay], False, base)
    (args.output / "trace.json").write_text(json.dumps(observations, indent=2, sort_keys=True) + "\n",
                                          encoding="utf-8", newline="\n")
    for name, probe in observations.items():
        print(name, probe["receipt"]["peak_sampled_process_count"], probe["third_assignment"])
