#!/usr/bin/env python3
"""Calculate paired wall time, SpMV, CPU time and spin metrics from raw logs."""
import argparse
import csv
import json
from pathlib import Path
import re
import runpy
from statistics import median

PROFILING = Path(__file__).resolve().parents[1] / "profiling"
SPIN_ADDRESS = 0x256C2


def busy_wait(directory):
    text = (directory / "perf-report.log").read_text()
    if "# Total Lost Samples: 0" not in text:
        raise ValueError(f"Perf reported sample loss: {directory}")
    console = (directory / "console.log").read_text()
    count = re.search(r"\((\d+) samples\)", console)
    spin_count = re.search(r"GOMP_SPINCOUNT\s*=\s*'(\d+)'", console)
    if not count or not spin_count:
        raise ValueError(f"Missing sample or spin count: {directory}")

    spin_weight = 0.0
    spin_hits = 0
    gomp_weight = 0.0
    rows = re.finditer(r"^\s*(\d+\.\d+)%\s+(\d+)\s+(libgomp\S*)\s+\[\.\]\s+(\S+)",
                       text, re.M)
    for row in rows:
        weight, hits, _, symbol = row.groups()
        gomp_weight += float(weight)
        if re.fullmatch(r"0x[0-9a-f]+", symbol) and int(symbol, 16) == SPIN_ADDRESS:
            spin_weight += float(weight)
            spin_hits += int(hits)
    if "ComputeSYMGS_ref(" not in text:
        raise ValueError(f"HPCG samples are missing: {directory}")
    return {
        "samples": int(count.group(1)), "spin_loop_hits": spin_hits,
        "spin_loop_pct": spin_weight, "libgomp_pct": gomp_weight,
        "effective_gomp_spincount": int(spin_count.group(1)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    helpers = runpy.run_path(str(PROFILING / "summarize_profile.py"))
    phases = {"stat": [], "sample": []}
    with (args.raw / "run-order.csv").open(encoding="utf-8", newline="") as source:
        runs = list(csv.DictReader(source))
    for entry in runs:
        pair = int(entry["pair"])
        if not pair:
            continue
        policy = entry["policy"]
        phase = entry["phase"]
        directory = args.raw / phase / f"{pair:02}-{policy.lower()}"
        result = {"pair": pair, "sequence": int(entry["sequence"]), "policy": policy}
        source, = directory.glob("HPCG-Benchmark_*.txt")
        fields = helpers["as_fields"](source)
        timing = helpers["timing"](directory)
        set_size = int(fields["Iteration Count Information::Optimized CG iterations per set"])
        cg_iters = int(fields["Iteration Count Information::Total number of optimized iterations"])
        result.update({key: value for key, value in timing.items() if key != "run"})
        result["cg_iterations"] = cg_iters
        result["cg_sets"] = cg_iters // set_size
        result["cg_s_per_50_iterations"] = 50 * timing["cg_total_s"] / cg_iters
        result.update(helpers["counter_stats"](directory) if phase == "stat" else busy_wait(directory))
        result["hpcg_report"] = str(source.relative_to(args.raw))
        phases[phase].append(result)

    metrics = ("cg_total_s", "cg_s_per_50_iterations", "cg_sets", "spmv_ms_per_call",
               "spmv_gflops", "hpcg_gflops", "task_cpu_s", "cpus_utilized")
    spin_metrics = ("samples", "spin_loop_hits", "spin_loop_pct", "libgomp_pct",
                    "effective_gomp_spincount")
    details = {}
    pairs = []
    args.output.mkdir(parents=True)
    for name, evidence in phases.items():
        wanted = metrics if name == "stat" else spin_metrics
        details[name] = {}
        groups = {}
        for policy in ("ACTIVE", "PASSIVE"):
            runs = {row["pair"]: row for row in evidence if row["policy"] == policy}
            if len(runs) != 6 or len(evidence) != 12 or set(runs) != set(range(1, 7)):
                raise ValueError(f"Incomplete six-pair design: {name} {policy}")
            groups[policy] = runs
            details[name][policy] = {key: helpers["span"]([row[key] for row in runs.values()])
                                     for key in wanted}
        details[name]["paired_passive_minus_active"] = {}
        for key in wanted:
            differences = [groups["PASSIVE"][i][key] - groups["ACTIVE"][i][key]
                           for i in range(1, 7)]
            details[name]["paired_passive_minus_active"][key] = {
                "median": median(differences), "passive_lower": sum(delta < 0 for delta in differences),
                "passive_higher": sum(delta > 0 for delta in differences),
            }
        if name == "stat":
            for i in range(1, 7):
                a, p = groups["ACTIVE"][i], groups["PASSIVE"][i]
                pairs.append({"pair": i, "active_sets": a["cg_sets"], "passive_sets": p["cg_sets"],
                              **{f"passive_minus_active_{key}": p[key] - a[key] for key in metrics}})
        helpers["write_csv"](args.output / f"{name}-runs.csv", evidence)
    helpers["write_csv"](args.output / "paired-stat-deltas.csv", pairs)
    as_json = json.dumps(details, ensure_ascii=False, indent=2) + "\n"
    (args.output / "summary.json").write_text(as_json, encoding="utf-8")
    print(as_json, end="")


if __name__ == "__main__":
    main()
