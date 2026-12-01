"""Read original measurements and print derived values without editing results.

Run from the repository root: python submission/verify_evidence.py
"""
from pathlib import Path
import hashlib
import json
import math


ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def main():
    baseline = read("results/s1/bench_baseline.json")
    print("S1: tag, train img/s, infer img/s, train speedup, infer speedup, agreement")
    for p in sorted((ROOT / "results/s1").glob("bench_*.json")):
        run = json.loads(p.read_text(encoding="utf-8"))
        tag = run["tag"]
        snapshot = ROOT / "submission/s1/code_snapshots" / (tag + ".py")
        actual = hashlib.sha256(snapshot.read_bytes()).hexdigest()[:16]
        assert actual == run["config"]["pipeline_sha"], f"Snapshot mismatch: {tag}"
        print(tag, round(run["train"]["img_s"], 3), round(run["infer"]["img_s"], 3),
              round(run["train"]["img_s"] / baseline["train"]["img_s"], 3),
              round(run["infer"]["img_s"] / baseline["infer"]["img_s"], 3), run["infer"]["agreement"])

    matrix = read("results/s2/matrix.json")
    pred = ROOT / "submission/s2/predictions.yaml"
    assert hashlib.sha256(pred.read_bytes()).hexdigest()[:16] == matrix["predictions_sha"]
    seconds = matrix["seconds"]
    print("\nS2: workload, threads speedup, processes speedup, async speedup")
    for w in ("w1", "w2", "w3"):
        seq = seconds[w + "/sequential"]
        print(w, *(round(seq / seconds[w + "/" + m], 3) for m in ("threads", "processes", "async")))

    scale = read("results/s2/scale_w1_processes.json")["seconds"]
    # Least squares on T(n)/T(1) = s + (1-s)/n, with the baseline fixed.
    points = [(1 - 1 / int(n), t / scale["1"] - 1 / int(n)) for n, t in scale.items() if int(n) > 1]
    s = sum(x * y for x, y in points) / sum(x * x for x, y in points)
    print("\nAmdahl effective s (least squares on normalized time):", round(s, 6))
    for n, t in scale.items():
        speedup = scale["1"] / t
        print("n", n, "S", round(speedup, 3), "efficiency", round(speedup / int(n), 3))

    s2 = read("results/s2.json")
    print("\nAutoscale: policy, p95 wait, worker-seconds, late-task-seconds, composite cost")
    for policy in ("cpu", "queue"):
        r = s2["autoscale_" + policy + "_sim"]
        print(policy, *(r[k] for k in ("p95_wait_s", "worker_seconds", "late_task_seconds", "cost")))

    s1 = read("results/s1.json")
    export = read("results/s1/" + s1["source"])
    assert s1["valid"] and export["infer"]["agreement_ok"]
    assert math.isclose(s1["X_gpu_img_s"], export["infer"]["img_s"])
    assert math.isclose(s1["T_cold_s"], export["infer"]["cold_start_s"])
    print("\nPASS: snapshots match raw benchmark hashes; predictions unchanged; S1 export matches source.")

    personal = ["submission/s1/OPTIMISE.md", "submission/s2/FINDINGS.md"]
    print("\nPersonal artifacts (AI-assisted drafts require student review under RULES.md):")
    for name in personal:
        print(name, "exists; review content" if (ROOT / name).exists() else "MISSING")
    # Windows glob('DESIGN*') also matches lowercase design.yaml. Check the
    # required explanation separately without changing the frozen checker.
    explanations = [p for p in (ROOT / "submission/s3").iterdir()
                    if p.is_file() and p.name.startswith("DESIGN.")]
    print("S3 DESIGN explanation:", [p.name for p in explanations] or "MISSING (design.yaml is not the explanation)")
    print("Report: report/individual/2A202603500_VuManhHoach.md is an AI-assisted technical draft, not a student-authorship certification.")


if __name__ == "__main__":
    main()
