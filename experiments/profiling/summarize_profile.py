#!/usr/bin/env python3
"""Extract phase timings, perf self samples and STREAM bandwidth for the profiling draft."""
import argparse
import csv
import json
from pathlib import Path
import re
from statistics import median


def span(values):
    return {"median": median(values), "min": min(values), "max": max(values)}


def as_fields(path):
    entries = (line.rsplit("=", 1) for line in path.read_text().splitlines() if "=" in line)
    return {key: value for key, value in entries if value}


def timing(directory):
    report, = directory.glob("HPCG-Benchmark_*.txt")
    values = as_fields(report)
    phases = {name: float(values[f"Benchmark Time Summary::{name}"])
              for name in ("Total", "SpMV", "MG", "DDOT", "WAXPBY")}
    if "Final Summary::HPCG result is VALID with a GFLOP/s rating of" not in values:
        raise ValueError(f"No passed HPCG result: {report}")
    item = {"run": directory.name, "cg_total_s": phases["Total"]}
    item.update({f"{name.lower()}_pct": 100 * phases[name] / phases["Total"]
                 for name in ("SpMV", "MG", "DDOT", "WAXPBY")})
    iters = int(values["Iteration Count Information::Total number of optimized iterations"])
    per_set = int(values["Iteration Count Information::Optimized CG iterations per set"])
    sets, leftover = divmod(iters, per_set)
    if not sets or leftover:
        raise ValueError(f"Bad CG counts: {report}")
    item["spmv_calls"] = iters + sets
    item["spmv_ms_per_call"] = 1000 * phases["SpMV"] / item["spmv_calls"]
    item["spmv_gflops"] = float(values["GFLOP/s Summary::Raw SpMV"])
    item["hpcg_gflops"] = float(values["Final Summary::HPCG result is VALID with a GFLOP/s rating of"])
    return item


def counter_stats(directory):
    rows = {}
    with (directory / "perf-stat.csv").open(newline="") as source:
        for row in csv.reader(line for line in source if line.strip() and not line.startswith("#")):
            value, unit, event = row[:3]
            if value.startswith("<"):
                raise ValueError(f"Unsupported event found in successful run: {event}")
            rows[event] = float(value)
            if event == "task-clock:u":
                if unit != "msec" or row[6] != "CPUs utilized":
                    raise ValueError(f"Unexpected task-clock fields: {row}")
                rows["cpus_utilized"] = float(row[5])
    return {
        "task_cpu_s": rows["task-clock:u"] / 1000,
        "cpus_utilized": rows["cpus_utilized"],
        "page_faults": int(rows["page-faults:u"]),
        "major_faults": int(rows["major-faults:u"]),
        "context_switches_user": int(rows["context-switches:u"]),
        "migrations_user": int(rows["cpu-migrations:u"]),
    }


def samples(directory):
    text = (directory / "perf-report.log").read_text()
    if "# Total Lost Samples: 0" not in text:
        raise ValueError(f"Lost or unavailable samples: {directory}")
    console = (directory / "console.log").read_text()
    sample_count = re.search(r"\((\d+) samples\)", console)
    if not sample_count:
        raise ValueError(f"Missing sample count: {directory}")
    groups = {"omp_spin_self_pct": 0.0, "symgs_self_pct": 0.0, "spmv_worker_self_pct": 0.0}
    prefix = r"^\s*(\d+\.\d+)%\s+(\S+)\s+\[\.\]\s+(.+)$"
    for match in re.finditer(prefix, text, re.M):
        weight, dso, symbol = match.groups()
        if dso.startswith("libgomp") and symbol.startswith("0x00000000000256c2"):
            groups["omp_spin_self_pct"] += float(weight)
        if dso == "xhpcg" and symbol.startswith("ComputeSYMGS_ref("):
            groups["symgs_self_pct"] += float(weight)
        if dso == "xhpcg" and symbol.startswith("ComputeSPMV_ref(") and "._omp_fn.0" in symbol:
            groups["spmv_worker_self_pct"] += float(weight)
    if not all(groups.values()):
        raise ValueError(f"Expected symbols missing: {directory}")
    return {"run": directory.name, "samples": int(sample_count.group(1)), **groups}


def stream_triad(path):
    log = path.read_text()
    if "Solution Validates" not in log:
        raise ValueError(f"Invalid STREAM run: {path}")
    result = re.search(r"^Triad:\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", log, re.M)
    if not result:
        raise ValueError(f"No STREAM Triad output: {path}")
    best, average, minimum, maximum = map(float, result.groups())
    return {"run": path.stem, "triad_best_gb_s": best / 1000, "triad_avg_s": average,
            "triad_min_s": minimum, "triad_max_s": maximum}


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path, help="new directory for derived files")
    args = parser.parse_args()
    reference = args.evidence / "reference"
    size = int(as_fields(reference / "baseline-settings.txt")["repeats"])
    stats = [reference / f"stat-{i:02}" for i in range(1, size + 1)]
    captures = [reference / f"sample-{i:02}" for i in range(1, size + 1)]
    timed = [{**timing(path), **counter_stats(path)} for path in stats]
    sampled = [samples(path) for path in captures]
    stream = [stream_triad(args.evidence / "stream" / f"run-{i:02}.log") for i in range(1, 6)]
    sample_timings = [timing(path) for path in captures]
    args.output.mkdir(parents=True)
    write_csv(args.output / "phase-timings.csv", timed)
    write_csv(args.output / "samples.csv", sampled)
    write_csv(args.output / "stream-triad.csv", stream)
    write_csv(args.output / "sampling-phase-timings.csv", sample_timings)

    details = {}
    for name, values in (("stat", timed), ("samples", sampled), ("stream", stream),
                         ("sampling_timing", sample_timings)):
        details[name] = {key: span([entry[key] for entry in values])
                         for key in values[0] if key != "run"}
    details["top_spmv_only_max_speedup_median"] = 1 / (1 - details["stat"]["spmv_pct"]["median"] / 100)
    report = json.dumps(details, ensure_ascii=False, indent=2) + "\n"
    (args.output / "summary.json").write_text(report, encoding="utf-8")
    print(report, end="")


if __name__ == "__main__":
    main()
