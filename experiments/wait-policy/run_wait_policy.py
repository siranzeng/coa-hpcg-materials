#!/usr/bin/env python3
"""Alternate ACTIVE/PASSIVE on the pinned HPCG executable."""
import argparse
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess

PROFILING = Path(__file__).resolve().parents[1] / "profiling"
LIBGOMP = Path("/usr/lib/x86_64-linux-gnu/libgomp.so.1.0.0")
PRIOR_BUILD_ID = "fa0c1b446610c4b7aca51e1183050acf5aa79503"


def verify_run(directory, fingerprint, policy, check_hpcg):
    check_hpcg(directory, fingerprint)
    console = (directory / "console.log").read_text(encoding="utf-8")
    if not re.search(rf"OMP_WAIT_POLICY\s*=\s*'{policy}'", console):
        raise SystemExit(f"OpenMP did not report the requested policy: {directory}")
    if not re.search(r"GOMP_SPINCOUNT\s*=\s*'\d+'", console):
        raise SystemExit(f"OpenMP did not report its spin count: {directory}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("baseline_settings", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("native", type=Path, help="local-only directory for DWARF captures")
    args = parser.parse_args()

    helpers = runpy.run_path(str(PROFILING / "profile_reference.py"))
    perf = helpers["PERF"]
    log_run = helpers["log_run"]
    baseline = helpers["check_hpcg"]
    events = helpers["EVENTS"]
    binary = args.binary.resolve(strict=True)
    settings = dict(line.split("=", 1)
                    for line in args.baseline_settings.read_text(encoding="utf-8").splitlines())
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != settings["executable_sha256"]:
        raise SystemExit("The HPCG binary does not match the baseline SHA-256")

    cpus = settings["vcpu_list"]
    fingerprint = sorted(map(int, cpus.split(",")))
    pin = ["taskset", "-c", cpus]
    nx, ny, nz = settings["grid"].split("x")
    benchmark = [str(binary), f"--nx={nx}", f"--ny={ny}", f"--nz={nz}",
                 f"--rt={settings['target_seconds']}"]
    base_env = {key: value for key, value in os.environ.items()
                if not key.startswith(("OMP_", "GOMP_"))}
    base_env.update((key, value) for key, value in settings.items() if key.startswith("OMP_"))
    base_env["LC_ALL"] = "C"

    notes = subprocess.check_output(["readelf", "-n", str(LIBGOMP)], text=True, env=base_env)
    if f"Build ID: {PRIOR_BUILD_ID}" not in notes:
        raise SystemExit("libgomp changed since locating the spin loop")
    output = args.output.resolve()
    native = args.native.resolve()
    output.mkdir(parents=True)
    native.mkdir(parents=True)
    shutil.copyfile(args.baseline_settings, output / "baseline-settings.txt")
    (output / "libgomp-notes.log").write_text(notes, encoding="utf-8")
    version = subprocess.check_output([perf, "--version"], text=True, env=base_env).strip()
    (output / "experiment-settings.txt").write_text(
        f"start={datetime.now().astimezone().isoformat(timespec='seconds')}\n"
        f"executable_sha256={digest}\nperf_version={version}\n"
        f"libgomp_build_id={PRIOR_BUILD_ID}\n"
        f"benchmark={shlex.join(benchmark)}\n"
        f"stat_events={','.join(events)}\n"
        "variable=OMP_WAIT_POLICY\nrepeats_per_group=6\n"
        "sample_event=cpu-clock:u\nsample_rate_hz=99\ncall_graph=dwarf,4096\n",
        encoding="utf-8",
    )

    with (output / "run-order.csv").open("x", encoding="utf-8", buffering=1) as sequence:
        print("sequence,phase,pair,policy,start,end", file=sequence)
        position = 0
        for phase in ("stat", "sample"):
            first = ("ACTIVE", "PASSIVE") if phase == "stat" else ("PASSIVE", "ACTIVE")
            pair_orders = [first, first]
            pair_orders.extend((first[::-1], first) * 2)
            pair_orders.append(first[::-1])
            for pair, policies in enumerate(pair_orders):
                for policy in policies:
                    directory = output / phase / f"{pair:02}-{policy.lower()}"
                    directory.mkdir(parents=True)
                    position += 1
                    env = dict(base_env, OMP_WAIT_POLICY=policy)
                    print(f"{phase} {pair:02} {policy} {'warmup' if not pair else ''}", flush=True)
                    if not pair:
                        command = benchmark
                    elif phase == "stat":
                        command = [perf, "stat", "-x", ",", "--no-big-num", "-e", ",".join(events),
                                   "-o", "perf-stat.csv", "--", *benchmark]
                    else:
                        capture = native / f"{directory.name}.perf.data"
                        command = [perf, "record", "-e", "cpu-clock:u", "-F", "99",
                                   "--call-graph", "dwarf,4096", "-o", str(capture), "--", *benchmark]
                    start = datetime.now().astimezone().isoformat(timespec="milliseconds")
                    log_run([*pin, *command], directory / "console.log", directory, env)
                    end = datetime.now().astimezone().isoformat(timespec="milliseconds")
                    verify_run(directory, fingerprint, policy, baseline)
                    print(f"{position},{phase},{pair},{policy},{start},{end}", file=sequence)
    print(f"Finished all paired benchmarking runs: {output}", flush=True)


if __name__ == "__main__":
    main()
