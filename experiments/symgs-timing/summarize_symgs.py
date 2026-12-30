#!/usr/bin/env python3
"""Summarize per-level SYMGS timings and compare the observer to its CSR control."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median


def stats(values):
    return {"median": median(values), "min": min(values), "max": max(values)}


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        columns = list(rows[0])
        for row in rows[1:]:
            columns.extend(key for key in row if key not in columns)
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def fields(path):
    return dict(line.rsplit("=", 1) for line in path.read_text().splitlines() if "=" in line)


def report_for(directory, pair, variant):
    report, = directory.glob("HPCG-Benchmark_*.txt")
    values = fields(report)
    if ([value for key, value in values.items() if key.endswith("::Result")] != ["PASSED"] * 4 or
            "Final Summary::Reference version of ComputeSPMV used" in values):
        raise ValueError(f"Invalid CSR verification: {report}")
    iterations = int(values["Iteration Count Information::Total number of optimized iterations"])
    per_set = int(values["Iteration Count Information::Optimized CG iterations per set"])
    sets, remainder = divmod(iterations, per_set)
    if not sets or remainder:
        raise ValueError(f"Invalid CG iteration counts: {report}")
    cg_s = float(values["Benchmark Time Summary::Total"])
    mg_s = float(values["Benchmark Time Summary::MG"])
    return {
        "pair": pair, "variant": variant, "cg_sets": sets, "cg_iterations": iterations,
        "cg_s": cg_s, "mg_s": mg_s, "cg_s_per_50": 50 * cg_s / iterations,
        "mg_s_per_50": 50 * mg_s / iterations,
        "hpcg_gflops": float(values["Final Summary::HPCG result is VALID with a GFLOP/s rating of"]),
        "report": str(report.relative_to(directory.parent.parent)),
    }


def level_rows(directory, run):
    lines = (directory / "console.log").read_text().splitlines()
    scope, = [line for line in lines if line.startswith("SYMGS_SCOPE ")]
    scope = dict(item.split("=", 1) for item in scope.split()[1:])
    iterations = int(scope["iterations"])
    if iterations != run["cg_iterations"] or int(scope["sets"]) != run["cg_sets"] or int(scope["untracked"]):
        raise ValueError(f"Incomplete timing scope: {directory}")

    levels = []
    for line in lines:
        if not line.startswith("SYMGS_LEVEL "):
            continue
        item = dict(field.split("=", 1) for field in line.split()[1:])
        size = int(item["level"])
        expected_calls = 2 if size < 3 else 1
        calls = int(item["calls"])
        time = float(item["seconds"])
        if int(item["calls_per_iteration"]) != expected_calls or calls != iterations * expected_calls:
            raise ValueError(f"Wrong count for the SYMGS timing: {line}")
        levels.append({
            "pair": run["pair"], "level": size, "grid": item["grid"], "rows": int(item["rows"]),
            "calls_per_iteration": expected_calls, "calls": calls, "symgs_seconds": time,
            "ms_per_call": 1000 * time / calls,
            "ms_per_50_iterations": 50_000 * time / iterations,
            "percent_of_mg_wall": 100 * time / run["mg_s"],
            "percent_of_cg_wall": 100 * time / run["cg_s"],
        })
    total = sum(level["symgs_seconds"] for level in levels)
    if sorted(level["level"] for level in levels) != list(range(4)) or total > run["mg_s"] or total <= 0:
        raise ValueError(f"Impossible total SYMGS time in {directory}: {total}")
    for level in levels:
        level["percent_of_symgs_wall"] = 100 * level["symgs_seconds"] / total
    run.update(
        symgs_s=total,
        symgs_ms_per_50=50_000 * total / iterations,
        symgs_percent_of_mg=100 * total / run["mg_s"],
        symgs_percent_of_cg=100 * total / run["cg_s"],
    )
    return levels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    observations = {"csr": {}, "observer": {}}
    all_levels = []
    with (args.raw / "run-order.csv").open(newline="") as stream:
        experiment = list(csv.DictReader(stream))
    for record in experiment:
        pair, name = int(record["pair"]), record["variant"]
        if pair == 0:
            continue
        directory = args.raw / "measure" / f"{pair:02}-{name}"
        run = report_for(directory, pair, name)
        if name == "observer":
            all_levels.extend(level_rows(directory, run))
        observations[name][pair] = run

    if len(experiment) != 14 or any(set(runs) != set(range(1, 7)) for runs in observations.values()):
        raise ValueError("Expected six complete paired repeats")
    args.output.mkdir(parents=True)
    write_csv(args.output / "runs.csv", [row for group in observations.values() for row in group.values()])
    write_csv(args.output / "level-timings.csv", all_levels)

    by_level = []
    metrics = ("symgs_seconds", "calls", "ms_per_call", "ms_per_50_iterations",
               "percent_of_mg_wall", "percent_of_cg_wall", "percent_of_symgs_wall")
    for level in range(4):
        entries = [row for row in all_levels if row["level"] == level]
        meta = {(row["grid"], row["rows"], row["calls_per_iteration"]) for row in entries}
        (grid, row_count, calls), = meta
        by_level.append({"level": level, "grid": grid, "rows": row_count, "calls_per_iteration": calls,
                         **{metric: stats([item[metric] for item in entries]) for metric in metrics}})
    control = observations["csr"]
    observed = observations["observer"]
    summary = {
        "levels": by_level,
        "csr": {key: stats([row[key] for row in control.values()]) for key in
                ("cg_s", "cg_s_per_50", "mg_s_per_50", "hpcg_gflops", "cg_sets")},
        "observer": {key: stats([row[key] for row in observed.values()]) for key in
                     ("cg_s", "cg_s_per_50", "mg_s_per_50", "hpcg_gflops", "cg_sets",
                      "symgs_ms_per_50", "symgs_percent_of_mg", "symgs_percent_of_cg")},
        "paired_observer_change_cg_per_50_percent": stats(
            [100 * (observed[i]["cg_s_per_50"] / control[i]["cg_s_per_50"] - 1) for i in control]),
    }
    fraction = by_level[0]["percent_of_cg_wall"]["median"] / 100
    summary["ideal_four_thread_cg_speedup_if_only_level_0_symgs_changes"] = 1 / (1 - fraction * 0.75)
    result = json.dumps(summary, indent=2) + "\n"
    (args.output / "summary.json").write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
