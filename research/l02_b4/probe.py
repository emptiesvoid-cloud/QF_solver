"""A bounded descendant to exercise the actual Windows timeout and cleanup."""

import subprocess
import sys
import time

if __name__ == "__main__":
    if len(sys.argv) > 1:
        print("child alive", flush=True)
        time.sleep(20)
    else:
        print("parent alive", flush=True)
        subprocess.run([sys.executable, "-I", "-B", __file__, "descendant"], check=True)
