#!/usr/bin/env python3
"""Profile the exact executable from the HPCG reference run."""
import argparse
from datetime import datetime
import gzip
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess

PERF = "/usr/lib/linux-tools/6.8.0-149-generic/perf"
EVENTS = (
    "task-clock:u", "cpu-clock:u", "context-switches:u", "cpu-migrations:u",
    "page-faults:u", "minor-faults:u", "major-faults:u",
)


def log_run(command, log, cwd, env, timeout=90):
    with log.open("x", encoding="utf-8", buffering=1) as output:
        print(f"$ {shlex.join(command)}", file=output)
        result = subprocess.run(command, cwd=cwd, env=env, stdout=output,
                                stderr=subprocess.STDOUT, check=False, timeout=timeout)
        print(f"[exit {result.returncode}]", file=output)
    if result.returncode:
        raise SystemExit(f"Command failed ({result.returncode}): {log}")


def check_hpcg(directory, fingerprint):
    report, = directory.glob("HPCG-Benchmark_*.txt")
    text = report.read_text(encoding="utf-8")
    checks = [line for line in text.splitlines() if "::Result=" in line]
    if (len(checks) != 4 or
            any(not line.endswith("=PASSED") for line in checks) or
            "HPCG result is VALID" not in text or
            "Reference version of ComputeSPMV used" not in text):
        raise SystemExit(f"HPCG validation failed: {report}")
    console = (directory / "console.log").read_text(encoding="utf-8").splitlines()
    affinity = sorted(int(line.split()[-1]) for line in console
                      if line.startswith("level 1 thread ") and " affinity " in line)
    if affinity != fingerprint:
        raise SystemExit(f"Unexpected thread affinity: {directory}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("reference_settings", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--perf", default=PERF)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    settings = dict(line.split("=", 1)
                    for line in args.reference_settings.read_text(encoding="utf-8").splitlines())
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != settings["executable_sha256"]:
        raise SystemExit(f"Executable digest differs from the baseline: {digest}")

    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("OMP_", "GOMP_"))}
    env.update((key, value) for key, value in settings.items() if key.startswith("OMP_"))
    env["LC_ALL"] = "C"
    cpus = settings["vcpu_list"]
    fingerprint = sorted(map(int, cpus.split(",")))
    pin = ["taskset", "-c", cpus]
    nx, ny, nz = settings["grid"].split("x")
    benchmark = [str(binary), f"--nx={nx}", f"--ny={ny}", f"--nz={nz}",
                 f"--rt={settings['target_seconds']}"]
    repeats = int(settings["repeats"])

    output = args.output.resolve()
    output.mkdir(parents=True)
    version = subprocess.check_output([args.perf, "--version"], text=True, env=env).strip()
    copied = output / "baseline-settings.txt"
    shutil.copyfile(args.reference_settings, copied)
    run = output / "profile-settings.txt"
    run.write_text(
        f"profile_start={datetime.now().astimezone().isoformat(timespec='seconds')}\n"
        f"perf_binary={args.perf}\nperf_version={version}\n"
        f"executable_sha256={digest}\n"
        f"stat_events={','.join(EVENTS)}\nstat_runs={repeats}\n"
        f"sample_event=cpu-clock:u\nsample_frequency_hz=99\n"
        f"call_graph=dwarf,4096\nsample_runs={repeats}\n"
        f"benchmark={shlex.join(benchmark)}\n",
        encoding="utf-8",
    )

    for label in ["warmup", *(f"stat-{i:02}" for i in range(1, repeats + 1)),
                  *(f"sample-{i:02}" for i in range(1, repeats + 1))]:
        print(f"Running {label}", flush=True)
        directory = output / label
        directory.mkdir()
        if label.startswith("stat-"):
            command = [args.perf, "stat", "-x", ",", "--no-big-num", "-e", ",".join(EVENTS),
                       "-o", "perf-stat.csv", "--", *benchmark]
        elif label.startswith("sample-"):
            command = [args.perf, "record", "-e", "cpu-clock:u", "-F", "99",
                       "--call-graph", "dwarf,4096", "-o", "perf.data", "--", *benchmark]
        else:
            command = benchmark

        log_run([*pin, *command], directory / "console.log", directory, env)
        check_hpcg(directory, fingerprint)
        if label.startswith("sample-"):
            log_run([args.perf, "report", "--stdio", "--no-children", "-i", "perf.data",
                     "--sort", "dso,symbol", "--percent-limit", "0"], directory / "perf-report.log",
                    directory, env)
            with gzip.GzipFile(directory / "perf.data.gz", "xb", mtime=0) as compressed:
                with (directory / "perf.data").open("rb") as source:
                    shutil.copyfileobj(source, compressed)
            (directory / "perf.data").unlink()
    print(f"Saved profiling evidence: {output}", flush=True)


if __name__ == "__main__":
    main()
