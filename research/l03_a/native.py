"""One public solution only. Requires an external scientific authorization and both sealed gates."""

from pathlib import Path
import sys, time

sys.path.insert(0, str(Path(__file__).parent))
from common import H, check, sha, load, save, encode
from seal import verify, installed, MODEL
import qf_solver


def run():
    assert sys.argv[1:] == ["L03-A-single-J23"] and Path.cwd().name == "qf_l03_a_20261215"
    assert (H / "jobs/native/command.json").exists() and not (H / "jobs/native/receipt.json").exists()
    for name in ("design02", "ready"):
        verify(H / (name + ".json"))
        rec = load(H / ("jobs/" + name + "/receipt.json"))
        assert rec["exit_code"] == rec["active_processes_after"] == 0 and not rec["stop_reason"]
    assert sha(H / "J23_MODEL.json") == MODEL
    folder = H / "native"
    folder.mkdir()
    t = time.perf_counter()
    model = qf_solver.load_model(H / "J23_MODEL.json")
    save(folder / "origin.json", installed())
    before = time.perf_counter()
    with (H / "invoked.json").open("xb") as f:
        f.write(
            encode(dict(public_call=1, model=MODEL, gate=sha(H / "ready.json"), epoch=time.time(), load_s=before - t))
        )
    print("Public call 1 of 1, enforce_policy default", flush=True)
    result = qf_solver.solve_model(model)
    end = time.perf_counter()
    qf_solver.save_result(result, folder / "result.json")
    saved = time.perf_counter()
    check()
    save(folder / "end-origin.json", installed())
    stats = dict(
        seconds_public=end - before,
        save_seconds=saved - end,
        n_steps=len(list(folder.glob("state.step*.npz"))),
        result=sha(folder / "result.json"),
        finish_epoch=time.time(),
    )
    save(folder / "receipt.json", stats)
    print(stats)
    assert stats["n_steps"] == 800


if __name__ == "__main__":
    run()

