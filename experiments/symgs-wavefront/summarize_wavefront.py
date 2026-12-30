#!/usr/bin/env python3
"""Summarize native MG/CG times and separately observed SYMGS times."""
import argparse
import csv
import json
import math
from pathlib import Path
import runpy
import shlex

HERE = Path(__file__).resolve().parent


def normalize_build(path):
    commands = []
    for line in path.read_text().splitlines():
        if not line.startswith("/usr/bin/g++ "):
            continue
        command = []
        for token in shlex.split(line):
            if token.startswith("-I/") and token.endswith("/src"):
                token = "-I<source>/src"
            elif token.startswith("/") and token.endswith(".cpp"):
                token = "<source>/src/" + Path(token).name
            command.append(token)
        commands.append(tuple(command))
    return sorted(commands)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    helper = runpy.run_path(str(HERE.parent / "symgs-timing" / "summarize_symgs.py"))
    stats = helper["stats"]
    write_csv = helper["write_csv"]
    builds = [normalize_build(args.raw / f"{variant}-build" / "build.log")
              for variant in ("csr", "wavefront")]
    if len(builds[0]) != 41 or builds[0] != builds[1]:
        raise ValueError("CSR/wavefront compiler or linker options differ")

    timing = {"native": {"csr": {}, "wavefront": {}}, "observed": {"csr": {}, "wavefront": {}}}
    level_data = []
    with (args.raw / "run-order.csv").open(newline="") as stream:
        order = list(csv.DictReader(stream))
    if len(order) != 28:
        raise ValueError("Expected a warmup pair and six measured pairs for each series")
    for record in order:
        pair, variant, series = int(record["pair"]), record["variant"], record["series"]
        if not pair:
            continue
        directory = args.raw / series / f"{pair:02}-{variant}"
        run = helper["report_for"](directory, pair, variant)
        report, = directory.glob("HPCG-Benchmark_*.txt")
        fields = helper["fields"](report)
        run.update(
            series=series,
            sequence=int(record["sequence"]),
            report=str(report.relative_to(args.raw)),
            opt_ms=1000 * float(fields["User Optimization Overheads::Optimization phase time (sec)"]),
            wavefront_prep_ms=1000 * float(fields.get(
                "User Optimization Overheads::SYMGS finest wavefront preparation time (sec)", 0)),
            wavefront_bytes=int(float(fields.get(
                "User Optimization Overheads::SYMGS finest wavefront storage (bytes)", 0))),
            waves=int(fields.get("User Optimization Overheads::SYMGS finest wavefront groups", 0)),
            scaled_residual_mean=float(fields["Reproducibility Information::Scaled residual mean"]),
            unpreconditioned_iterations=int(fields[
                "Spectral Convergence Tests::Unpreconditioned::Maximum iteration count"]),
            preconditioned_iterations=int(fields[
                "Spectral Convergence Tests::Preconditioned::Maximum iteration count"]),
        )
        symmetry, = (float(value) for key, value in fields.items() if key.endswith("::Departure for MG"))
        if not math.isfinite(symmetry) or abs(symmetry) > 1:
            raise ValueError(f"MG symmetry validation failed: {report}")
        run["mg_symmetry_departure"] = symmetry
        if series == "observed":
            levels = helper["level_rows"](directory, run)
            for level in levels:
                level["variant"] = variant
            level_data.extend(levels)
            run["finest_symgs_ms_per_call"] = levels[0]["ms_per_call"]
            run["finest_symgs_ms_per_50"] = levels[0]["ms_per_50_iterations"]
        timing[series][variant][pair] = run

    args.output.mkdir(parents=True)
    metrics = ("cg_s", "mg_s", "cg_s_per_50", "mg_s_per_50", "hpcg_gflops",
               "cg_sets", "opt_ms", "wavefront_prep_ms", "wavefront_bytes", "waves",
               "scaled_residual_mean", "mg_symmetry_departure")
    summary = {"matched_build_commands": len(builds[0])}
    paired_runs = []
    all_runs = []
    for series, groups in timing.items():
        summary[series] = {}
        for variant, entries in groups.items():
            if set(entries) != set(range(1, 7)):
                raise ValueError(f"Incomplete pair coverage: {series} {variant}")
            all_runs.extend(entries.values())
            keys = metrics
            if series == "observed":
                keys += ("symgs_ms_per_50", "finest_symgs_ms_per_call", "finest_symgs_ms_per_50")
            summary[series][variant] = {key: stats([entry[key] for entry in entries.values()]) for key in keys}

        time_keys = ["cg_s_per_50", "mg_s_per_50"]
        if series == "observed":
            time_keys.extend(["symgs_ms_per_50", "finest_symgs_ms_per_call"])
        paired_metrics = {key: [] for key in time_keys}
        for pair in range(1, 7):
            csr = groups["csr"][pair]
            wave = groups["wavefront"][pair]
            differences = {key: csr[key] / wave[key] for key in time_keys}
            for key, value in differences.items():
                paired_metrics[key].append(value)
            paired_runs.append({
                "series": series, "pair": pair, "csr_cg_sets": csr["cg_sets"], "wavefront_cg_sets": wave["cg_sets"],
                **{key + "_speedup": value for key, value in differences.items()},
            })
        summary[series]["comparison"] = {
            key: {
                "speedup_median_ratio": (summary[series]["csr"][key]["median"] /
                                         summary[series]["wavefront"][key]["median"]),
                "pair_speedup": stats(values),
                "wavefront_faster_pairs": sum(value > 1 for value in values),
            }
            for key, values in paired_metrics.items()
        }

    summary["observed_levels"] = {}
    for variant in timing["observed"]:
        rows = []
        for level in range(4):
            chosen = [row for row in level_data if row["variant"] == variant and row["level"] == level]
            rows.append({"level": level, "grid": chosen[0]["grid"],
                         "ms_per_call": stats([row["ms_per_call"] for row in chosen]),
                         "ms_per_50_iterations": stats([row["ms_per_50_iterations"] for row in chosen])})
        summary["observed_levels"][variant] = rows
    write_csv(args.output / "runs.csv", all_runs)
    write_csv(args.output / "pairs.csv", paired_runs)
    write_csv(args.output / "level-timings.csv", level_data)
    details = json.dumps(summary, indent=2) + "\n"
    (args.output / "summary.json").write_text(details, encoding="utf-8")
    print(details, end="")


if __name__ == "__main__":
    main()
