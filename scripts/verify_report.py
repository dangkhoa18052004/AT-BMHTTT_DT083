"""Check the published results against the report tables without downloading data."""
import csv
import hashlib
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "docs/bao-cao"
DATA = ROOT / "du-lieu"


def records(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def compare(number, rows):
    with (ROOT / "bang" / f"{number}.csv").open(encoding="utf-8-sig", newline="") as stream:
        actual = list(csv.reader(stream))[1:]
    expected = list(rows)
    if actual != expected:
        raise ValueError(f"Table {number}: expected {expected}, found {actual}")
    print(f"Table {number}: {len(actual)} rows OK")


def fmt(value):
    return f"{float(value):.2f}".replace(".", ",")


def pct(value):
    return fmt(100 * float(value))


def main():
    receipt = json.loads((DATA / "v2/confirmation_commit.json").read_text(encoding="utf8"))
    for name in ("confirmation_metrics.csv", "paired_group_ci.csv", "prevalence_scenarios.csv"):
        if hashlib.sha256((DATA / "v2" / name).read_bytes()).hexdigest() != receipt["outputs"]["results/" + name]:
            raise ValueError(f"Changed confirmation output: {name}")

    rf = {(int(r["original_category"]), int(r["segment_kib"])): r
          for r in records("author/metrics_summary.csv")}
    if len(rf) != 30 or any(int(r["folds"]) != 30 for r in rf.values()):
        raise ValueError("Expected 30 RF combinations with 30 folds each")
    classes = ["Binary", "Image", "MP3", "PDF", "TXT", "Video"]
    compare("3-1", ([c] + [pct(rf[i, k]["f1_mean"]) for k in [64, 128, 256, 512, 1024]]
                    for i, c in enumerate(classes)))
    compare("3-2", ([r["model"]] + [pct(r[k + "_mean"]) for k in
                     ("precision", "recall", "f1", "fpr_archive")]
                    for r in records("tong-hop/metrics_summary.csv")
                    if r["segment_kib"] == "64" and r["policy"] == "interior"))

    models = ["B0", "B1", "M1", "M2"]
    metrics = records("v1/file_metrics.csv")
    def mean_sd(model, field):
        values = [float(r[field]) for r in metrics if r["model_id"] == model and r["sampler"] == "uniform"]
        return pct(statistics.mean(values)) + " ± " + pct(statistics.stdev(values))

    compare("3-3", ([m] + [mean_sd(m, k) for k in ("recall", "fpr", "f1")] for m in models))
    compare("3-4", ([r["model"]] + [fmt(r[k]) for k in ("uniform_KiB", "adaptive_KiB", "byte_saved_pct")]
                    for r in records("v1/main_comparison.csv")))
    labels = ["Recall chính", "FPR tệp gốc", "FPR GZIP", "FPR gộp"]
    compare("3-5", ([name] + [pct(r[k]) for k in ("estimate", "lower_95", "upper_95")]
                    for name, r in zip(labels, records("v2/paired_group_ci.csv"), strict=True)))
    policy = {(r["model_id"], r["sampler"]): pct(r["recall"]) + " / " + pct(r["fpr"])
              for r in records("v1/all_policy_means.csv")}
    compare("3-6", ([m] + [policy[m, s] for s in ("head", "uniform", "random")] for m in models))
    rules = {r["rule_id"]: r for r in records("v2/confirmation_metrics.csv")}
    primary = {e: rules[e + "_primary_target0.05"] for e in ("E1", "E2")}
    compare("3-7", ([e, r["tp"], r["fp"], r["tn"], r["fn"], pct(r["file_observation_precision"]),
                     pct(r["file_observation_f1"])] for e, r in primary.items()))

    def rates(r):
        return [pct(r[k]) for k in ("primary_recall", "fpr_original", "fpr_gzip")]

    ablation = {"A": rules["E2_A_target0.05"], "B": rules["E2_B_target0.05"], "C chính": primary["E2"]}
    compare("3-8", ([name, r["k"]] + rates(r) for name, r in ablation.items()))
    compare("3-9", ([r["seed"]] + rates(r) for r in
                    [primary["E2"], rules["E2_sensitivity_seed123"], rules["E2_sensitivity_seed2026"]]))
    scenarios = records("v2/prevalence_scenarios.csv")
    compare("3-10", ([e] + [pct(r["expected_precision"]) for r in scenarios if r["rule_id"] == p["rule_id"]]
                     for e, p in primary.items()))
    ratios = records("v1/recall_by_ratio.csv")
    compare("A-1", ([m] + [pct(r["mean"]) for r in ratios if r["model_id"] == m] for m in models))


if __name__ == "__main__":
    main()
