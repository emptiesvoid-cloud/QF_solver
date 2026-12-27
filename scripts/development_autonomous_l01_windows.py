"""Windows job adapter for L01. All descendants join the job before execution."""
from __future__ import annotations

import ctypes as C
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

import psutil

import ci_windows_job_synthetic as win


class PIDLIST(C.Structure):
    _fields_ = [("assigned", win.W.DWORD), ("count", win.W.DWORD), ("ids", C.c_size_t * 256)]


def sampled_job_rss(job):
    members = PIDLIST()
    if not win.query_job(job, 3, C.byref(members), C.sizeof(members), None):
        raise C.WinError(C.get_last_error())
    if members.count > len(members.ids):
        raise RuntimeError("job process list exceeds the registered process limit")
    total = 0
    for pid in members.ids[:members.count]:
        try:
            total += psutil.Process(pid).memory_info().rss
        except psutil.NoSuchProcess:
            continue
    return total


def sampled_size(directories):
    """Sample existing files while tolerating entries removed during the scan.

    A missing monitored root is still an error. Directory symlinks are not
    traversed, matching pathlib.rglob's default behaviour.
    """
    total = 0
    for directory in directories:
        root = Path(directory)
        root.stat()
        pending = [root]
        while pending:
            current = pending.pop()
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                pending.append(Path(entry.path))
                            elif entry.is_file():
                                total += entry.stat().st_size
                        except FileNotFoundError:
                            # A child was removed between enumeration and stat.
                            continue
            except FileNotFoundError:
                # The root must remain present even if an ephemeral child was
                # removed while scandir was opening or iterating it.
                root.stat()
        root.stat()
    return total


def run(argv, *, cwd, environment, output_dir, disk_paths, seconds, memory, processes,
        stream_limit, total_limit, disk_floor, temporary_dirs=(), temporary_limit=268435456,
        archive_dirs=(), archive_limit=67108864, rss_soft_limit=4294967296, cpu_cores=None):
    """Capture bounded streams and wait for an empty hard-limited Windows job."""
    if not argv or min(seconds, memory, processes, stream_limit, total_limit, disk_floor) <= 0:
        raise ValueError("command and limits must be positive")
    output_dir = Path(output_dir)
    if not output_dir.is_dir() or any(output_dir.iterdir()):
        raise ValueError("supervisor output directory must be empty")
    job = win.create_job(None, None)
    if not job:
        raise C.WinError(C.get_last_error())
    pi = win.PROCESS()
    fds = []
    threads = []
    counts = {"stdout": 0, "stderr": 0, "total": 0}
    lock = threading.Lock()
    exceeded = threading.Event()
    errors = []
    started = time.monotonic()
    try:
        limits = win.EXTENDED()
        limits.BasicLimitInformation.LimitFlags = 0x00002000 | 0x00000200 | 0x00000008
        limits.BasicLimitInformation.ActiveProcessLimit = processes
        limits.JobMemoryLimit = memory
        cpu = {}
        if cpu_cores is not None:
            available = sorted(psutil.Process().cpu_affinity())
            logical = os.cpu_count()
            if (type(cpu_cores) is not int or not logical or logical > 64
                    or not 1 <= cpu_cores <= len(available) <= logical):
                raise ValueError("unverified Windows processor topology")
            mask = sum(1 << i for i in available[:cpu_cores])
            limits.BasicLimitInformation.LimitFlags |= 0x10  # JOB_OBJECT_LIMIT_AFFINITY
            limits.BasicLimitInformation.Affinity = mask
            # ENABLE | HARD_CAP, in hundredths of one percent of total CPU.
            rate = 10000 * cpu_cores // logical
            setting = (win.W.DWORD * 2)(0x5, rate)
            actual = (win.W.DWORD * 2)()
            if not win.set_job(job, 15, C.byref(setting), C.sizeof(setting)):
                raise C.WinError(C.get_last_error())
            if not win.query_job(job, 15, C.byref(actual), C.sizeof(actual), None):
                raise C.WinError(C.get_last_error())
            if list(actual) != list(setting):
                raise RuntimeError("CPU rate limit was not installed")
            cpu = dict(cpu_rate=rate, cpu_affinity=mask, logical_processors=logical)
        if not win.set_job(job, 9, C.byref(limits), C.sizeof(limits)):
            raise C.WinError(C.get_last_error())
        if cpu:
            verified = win.EXTENDED()
            if not win.query_job(job, 9, C.byref(verified), C.sizeof(verified), None):
                raise C.WinError(C.get_last_error())
            basic = verified.BasicLimitInformation
            if (basic.LimitFlags & limits.BasicLimitInformation.LimitFlags != limits.BasicLimitInformation.LimitFlags
                    or basic.Affinity != mask or basic.ActiveProcessLimit != processes or verified.JobMemoryLimit != memory):
                raise RuntimeError("unverified Windows job limits")
        out_read, out_write = os.pipe()
        err_read, err_write = os.pipe()
        null_fd = os.open(os.devnull, os.O_RDONLY)
        fds.extend((out_read, out_write, err_read, err_write, null_fd))
        for fd in (out_write, err_write, null_fd):
            os.set_inheritable(fd, True)
        startup = win.STARTUP()
        startup.cb = C.sizeof(startup)
        startup.flags = 0x00000100  # STARTF_USESTDHANDLES
        startup.stdin = msvcrt.get_osfhandle(null_fd)
        startup.stdout = msvcrt.get_osfhandle(out_write)
        startup.stderr = msvcrt.get_osfhandle(err_write)
        cmd = C.create_unicode_buffer(subprocess.list2cmdline(list(argv)))
        block = C.create_unicode_buffer("\0".join(f"{key}={value}" for key, value in sorted(environment.items(), key=lambda x: x[0].upper())) + "\0\0")
        flags = 0x00000004 | 0x08000000 | 0x00000400  # suspended, no window, Unicode environment
        if not win.create_process(None, cmd, None, None, True, flags, C.cast(block, C.c_void_p), str(cwd),
                                  C.byref(startup), C.byref(pi)):
            raise C.WinError(C.get_last_error())
        if not win.assign(job, pi.process):
            error = C.get_last_error()
            win.K.TerminateProcess.argtypes = [win.W.HANDLE, win.W.UINT]
            win.K.TerminateProcess.restype = win.W.BOOL
            if not win.K.TerminateProcess(pi.process, 1):
                raise C.WinError(C.get_last_error())
            raise C.WinError(error)
        for fd in (out_write, err_write, null_fd):
            os.close(fd)
            fds.remove(fd)

        def capture(fd, name):
            try:
                with os.fdopen(fd, "rb", buffering=0) as source, (output_dir / (name + ".log")).open("wb") as target:
                    while True:
                        chunk = source.read(65536)
                        if not chunk:
                            break
                        with lock:
                            allowed = min(len(chunk), max(0, stream_limit - counts[name]),
                                          max(0, total_limit - counts["total"]))
                            if allowed:
                                target.write(chunk[:allowed])
                                counts[name] += allowed
                                counts["total"] += allowed
                            if allowed != len(chunk):
                                exceeded.set()
            except BaseException as exc:
                errors.append(repr(exc))
                exceeded.set()

        for fd, name in ((out_read, "stdout"), (err_read, "stderr")):
            thread = threading.Thread(target=capture, args=(fd, name), daemon=True)
            thread.start()
            threads.append(thread)
            fds.remove(fd)
        if win.resume(pi.thread) == 0xFFFFFFFF:
            raise C.WinError(C.get_last_error())
        stop_reason = None
        peak_active = 0
        peak_temporary_bytes = 0
        peak_archive_bytes = 0
        peak_rss_bytes = 0
        while True:
            state = win.BASIC_ACCOUNTING()
            if not win.query_job(job, 1, C.byref(state), C.sizeof(state), None):
                raise C.WinError(C.get_last_error())
            peak_active = max(peak_active, state.ActiveProcesses)
            if state.ActiveProcesses == 0:
                break
            if exceeded.is_set():
                stop_reason = "CAPTURED_OUTPUT_LIMIT_EXCEEDED"
            elif time.monotonic() - started >= seconds:
                stop_reason = "WALL_TIMEOUT_EXCEEDED"
            elif any(shutil.disk_usage(path).free < disk_floor for path in disk_paths):
                stop_reason = "MINIMUM_FREE_DISK_FLOOR_CROSSED"
            else:
                temporary_bytes = sampled_size(temporary_dirs)
                archive_bytes = sampled_size([output_dir, *archive_dirs])
                rss_bytes = sampled_job_rss(job)
                peak_temporary_bytes = max(peak_temporary_bytes, temporary_bytes)
                peak_archive_bytes = max(peak_archive_bytes, archive_bytes)
                peak_rss_bytes = max(peak_rss_bytes, rss_bytes)
                if temporary_bytes > temporary_limit:
                    stop_reason = "TEMPORARY_SIZE_LIMIT_OBSERVED"
                elif archive_bytes > archive_limit:
                    stop_reason = "RUN_ARCHIVE_SIZE_LIMIT_OBSERVED"
                elif rss_bytes > rss_soft_limit:
                    stop_reason = "RSS_SOFT_LIMIT_EXCEEDED"
            if stop_reason:
                if not win.terminate(job, 124):
                    raise C.WinError(C.get_last_error())
                break
            time.sleep(0.05)
        deadline = time.monotonic() + 5
        while True:
            state = win.BASIC_ACCOUNTING()
            if not win.query_job(job, 1, C.byref(state), C.sizeof(state), None):
                raise C.WinError(C.get_last_error())
            if state.ActiveProcesses == 0:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError("job descendants did not terminate")
            time.sleep(0.05)
        for thread in threads:
            thread.join(5)
        if any(thread.is_alive() for thread in threads) or errors:
            raise RuntimeError(f"capture failed: {errors}")
        if exceeded.is_set() and stop_reason is None:
            stop_reason = "CAPTURED_OUTPUT_LIMIT_EXCEEDED"
        code = win.W.DWORD()
        if not win.exit_code(pi.process, C.byref(code)):
            raise C.WinError(C.get_last_error())
        measured = win.EXTENDED()
        if not win.query_job(job, 9, C.byref(measured), C.sizeof(measured), None):
            raise C.WinError(C.get_last_error())
        return {**cpu, "exit_code": code.value, "stop_reason": stop_reason,
                "elapsed_seconds": time.monotonic() - started, "active_processes_after": state.ActiveProcesses,
                "peak_sampled_process_count": peak_active, "peak_job_commit_bytes": measured.PeakJobMemoryUsed,
                "job_commit_limit_bytes": measured.JobMemoryLimit, "active_process_limit": processes,
                "captured_bytes": counts, "peak_sampled_temporary_bytes": peak_temporary_bytes,
                "temporary_soft_limit_bytes": temporary_limit, "peak_sampled_archive_bytes": peak_archive_bytes,
                "archive_soft_limit_bytes": archive_limit, "peak_sampled_rss_bytes": peak_rss_bytes,
                "rss_soft_limit_bytes": rss_soft_limit, "cpu_user_seconds": state.TotalUserTime / 10_000_000,
                "cpu_kernel_seconds": state.TotalKernelTime / 10_000_000}
    except BaseException:
        if pi.process:
            if not win.terminate(job, 127):
                raise C.WinError(C.get_last_error())
            deadline = time.monotonic() + 5
            while True:
                state = win.BASIC_ACCOUNTING()
                if not win.query_job(job, 1, C.byref(state), C.sizeof(state), None):
                    raise C.WinError(C.get_last_error())
                if state.ActiveProcesses == 0:
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError("failed to verify job cleanup after supervisor error")
                time.sleep(0.05)
        raise
    finally:
        for fd in fds:
            try:
                os.close(fd)
            except OSError:
                pass
        for handle in (pi.thread, pi.process, job):
            if handle:
                win.close(handle)
