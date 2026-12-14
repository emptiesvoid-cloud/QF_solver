"""Capture one trusted L01 child inside a Linux cgroup with strict byte caps."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

import psutil


def sampled_size(directories):
    total = 0
    for directory in directories:
        for path in Path(directory).rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except FileNotFoundError:
                # Temporary files can disappear while a trusted child is finishing.
                continue
    return total


def run(command, output, stream_cap, total_cap, seconds, primary, temporary, disk_floor, disk_paths=()):
    if sys.platform != "linux" or not command or min(stream_cap, total_cap, seconds) <= 0:
        raise ValueError("Linux, an explicit command and positive limits are required")
    output = Path(output)
    if not output.is_dir() or any(output.iterdir()):
        raise ValueError("capture directory must be new and empty")
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=True, bufsize=0)
    counts = {"stdout": 0, "stderr": 0, "total": 0}
    lock, exceeded, failures = threading.Lock(), threading.Event(), []

    def pump(pipe, name):
        try:
            with pipe, (output / (name + ".log")).open("xb") as target:
                while True:
                    chunk = pipe.read(65536)
                    if not chunk:
                        break
                    with lock:
                        allowed = min(len(chunk), max(0, stream_cap - counts[name]),
                                      max(0, total_cap - counts["total"]))
                        if allowed:
                            target.write(chunk[:allowed])
                            counts[name] += allowed
                            counts["total"] += allowed
                        if allowed != len(chunk):
                            exceeded.set()
        except (OSError, ValueError) as exc:
            failures.append(str(exc))
            exceeded.set()

    assert process.stdout is not None and process.stderr is not None
    threads = [threading.Thread(target=pump, args=(process.stdout, "stdout"), daemon=True),
               threading.Thread(target=pump, args=(process.stderr, "stderr"), daemon=True)]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + seconds
    stop, monitor_error = None, None
    peak_rss = peak_archive = peak_temporary = peak_processes = 0
    while process.poll() is None:
        if exceeded.is_set():
            stop = "CAPTURED_OUTPUT_LIMIT_EXCEEDED"
            break
        if time.monotonic() >= deadline:
            stop = "WALL_TIMEOUT_EXCEEDED"
            break
        try:
            parent = psutil.Process(process.pid)
            processes = [parent, *parent.children(recursive=True)]
            rss = 0
            for item in processes:
                try:
                    rss += item.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            peak_rss, peak_processes = max(peak_rss, rss), max(peak_processes, len(processes))
            archive = sampled_size((output, primary))
            temporary_bytes = sampled_size((temporary,))
            peak_archive, peak_temporary = max(peak_archive, archive), max(peak_temporary, temporary_bytes)
            if rss > 4294967296:
                stop = "RSS_SOFT_LIMIT_EXCEEDED"
            elif archive > 67108864:
                stop = "ARCHIVE_SOFT_LIMIT_EXCEEDED"
            elif temporary_bytes > 268435456:
                stop = "TEMPORARY_SOFT_LIMIT_EXCEEDED"
            elif min(shutil.disk_usage(path).free for path in (output, primary, temporary, *disk_paths)) < disk_floor:
                stop = "MINIMUM_FREE_DISK_FLOOR_CROSSED"
        except psutil.NoSuchProcess:
            pass
        except OSError as exc:
            monitor_error = str(exc)
            stop = "RESOURCE_MONITOR_FAILURE"
        if stop:
            break
        time.sleep(0.02)
    if stop:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    code = process.wait(timeout=5)
    for thread in threads:
        thread.join(timeout=2)
    if exceeded.is_set() and stop is None:
        stop = "CAPTURED_OUTPUT_LIMIT_EXCEEDED"
    if failures or any(thread.is_alive() for thread in threads):
        stop = "CAPTURE_FAILURE"
    metrics = {"stop_reason": stop, "captured_bytes": counts, "peak_sampled_rss_bytes": peak_rss,
               "monitor_error": monitor_error,
               "peak_sampled_process_count": peak_processes, "peak_sampled_archive_bytes": peak_archive,
               "peak_sampled_temporary_bytes": peak_temporary, "rss_soft_limit_bytes": 4294967296,
               "archive_soft_limit_bytes": 67108864, "temporary_soft_limit_bytes": 268435456}
    (output / "observation.json").write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if stop:
        print(stop, file=sys.stderr)
        return 124 if stop == "WALL_TIMEOUT_EXCEEDED" else 125
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stream-bytes", type=int, required=True)
    parser.add_argument("--total-bytes", type=int, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument("--temporary", type=Path, required=True)
    parser.add_argument("--minimum-free-bytes", type=int, required=True)
    parser.add_argument("--disk-path", action="append", type=Path, default=[])
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    return run(command, args.output, args.stream_bytes, args.total_bytes, args.seconds,
               args.primary, args.temporary, args.minimum_free_bytes, args.disk_path)


if __name__ == "__main__":
    raise SystemExit(main())
