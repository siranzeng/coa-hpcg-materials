#!/usr/bin/env python3
"""Export each perf capture as a report and symbolic trace, keeping native data local."""
import argparse
import csv
import gzip
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess

PROFILING = Path(__file__).resolve().parents[1] / "profiling"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("native", type=Path)
    args = parser.parse_args()

    helpers = runpy.run_path(str(PROFILING / "profile_reference.py"))
    raw = args.raw.resolve(strict=True)
    native = args.native.resolve(strict=True)
    perf = helpers["PERF"]
    env = dict(os.environ, LC_ALL="C")
    evidence = []
    with (raw / "run-order.csv").open(encoding="utf-8", newline="") as entries:
        runs = [row for row in csv.DictReader(entries)
                if row["phase"] == "sample" and int(row["pair"])]
    for row in runs:
        name = f"{int(row['pair']):02}-{row['policy'].lower()}"
        folder = raw / "sample" / name
        capture = native / f"{name}.perf.data"
        command = [perf, "report", "--stdio", "--no-children", "-n", "-i", str(capture),
                   "--sort", "dso,symbol", "--percent-limit", "0"]
        helpers["log_run"](command, folder / "perf-report.log", folder, env)
        with (folder / "perf-script-errors.log").open("xb") as errors:
            trace = subprocess.check_output([perf, "script", "--ns", "-i", str(capture)],
                                            cwd=folder, stderr=errors, env=env)
        expected = re.search(r"\((\d+) samples\)", (folder / "console.log").read_text())
        exported = sum(b"cpu-clock:u:" in line for line in trace.splitlines())
        if not expected or int(expected.group(1)) != exported:
            raise SystemExit(f"Unexpected sample count in {name}: {exported}")
        with gzip.GzipFile(folder / "perf-script.log.gz", "xb", mtime=0) as output:
            output.write(trace)
        compressed_path = native / f"{capture.name}.gz"
        with gzip.GzipFile(compressed_path, "xb", mtime=0) as compressed:
            with capture.open("rb") as data:
                shutil.copyfileobj(data, compressed)
        with gzip.open(compressed_path, "rb") as compressed, capture.open("rb") as data:
            assert hashlib.file_digest(compressed, "sha256").hexdigest() == hashlib.file_digest(data, "sha256").hexdigest()
        digest = hashlib.sha256(compressed_path.read_bytes()).hexdigest()
        evidence.append(f"{digest}  {compressed_path.name}")
        capture.unlink()
        print(f"{name}: {exported} exported samples", flush=True)
    with (raw / "native-perf-sha256.txt").open("x", encoding="utf-8") as manifest:
        print("\n".join(evidence), file=manifest)


if __name__ == "__main__":
    main()
