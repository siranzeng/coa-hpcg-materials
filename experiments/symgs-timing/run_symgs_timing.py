#!/usr/bin/env python3
"""Time serial HPCG SYMGS calls by level using a separately linked CSR observer."""
import argparse
import csv
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

CG = "_Z2CGRK19SparseMatrix_STRUCTR13CGData_STRUCTRK13Vector_STRUCTRS4_idRiRdS9_Pdb"
SYMGS = "_Z16ComputeSYMGS_refRK19SparseMatrix_STRUCTRK13Vector_STRUCTRS2_"
HERE = Path(__file__).resolve().parent


def validate_scope(directory, expected_observer, fields):
    console = (directory / "console.log").read_text(encoding="utf-8")
    levels = [line for line in console.splitlines() if line.startswith("SYMGS_LEVEL ")]
    if not expected_observer:
        if levels:
            raise ValueError(f"Observer appeared in the control: {directory}")
        return
    scope = re.search(r"^SYMGS_SCOPE sets=(\d+) iterations=(\d+) untracked=(\d+)$", console, re.M)
    if not scope or int(scope.group(3)) != 0 or len(levels) != 4:
        raise ValueError(f"Unexpected SYMGS timing coverage: {directory}")
    sets, iterations = map(int, scope.groups()[:2])
    report, = directory.glob("HPCG-Benchmark_*.txt")
    output = fields(report)
    expected_iterations = int(output["Iteration Count Information::Total number of optimized iterations"])
    iterations_per_set = int(output["Iteration Count Information::Optimized CG iterations per set"])
    if iterations != expected_iterations or sets * iterations_per_set != iterations:
        raise ValueError(f"Observer ran outside the timed CG phase: {directory}")
    for index, line in enumerate(levels):
        record = dict(item.split("=", 1) for item in line.split()[1:])
        expected_per_iteration = 2 if index < 3 else 1
        if (int(record["level"]) != index or int(record["calls_per_iteration"]) != expected_per_iteration
                or int(record["calls"]) != iterations * expected_per_iteration
                or float(record["seconds"]) <= 0):
            raise ValueError(f"Unexpected level call count: {line}")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csr_binary", type=Path)
    parser.add_argument("csr_raw", type=Path, help="original compact CSR raw evidence directory")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    project = HERE.parents[2]
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(project / "core" / "course"))
    from compare_csr import check_run, report_fields
    from run_baseline import run_logged

    binary = args.csr_binary.resolve(strict=True)
    build = binary.parents[1]
    source = binary.parents[2] / "source" / "src"
    raw = args.csr_raw.resolve(strict=True)
    settings = report_fields(raw / "baseline-settings.txt")
    reference = report_fields(raw / "comparison-settings.txt")
    if digest(binary) != reference["csr_sha256"]:
        raise ValueError("CSR control executable does not match the archived digest")
    mask = settings["vcpu_list"]
    cpus = sorted(map(int, mask.split(",")))
    grid = settings["grid"]
    grid_flags = [f"--n{axis}={side}" for axis, side in zip("xyz", grid.split("x"))]
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("OMP_", "GOMP_"))}
    env.update((key, value) for key, value in settings.items() if key.startswith("OMP_"))
    env["LC_ALL"] = "C"
    if env["OMP_WAIT_POLICY"] != "ACTIVE":
        raise ValueError("Expected the archived ACTIVE configuration")

    output = args.output.resolve()
    output.mkdir(parents=True)
    shutil.copyfile(raw / "baseline-settings.txt", output / "baseline-settings.txt")
    shutil.copyfile(raw / "comparison-settings.txt", output / "csr-settings.txt")
    build_evidence = output / "build"
    build_evidence.mkdir()
    workspace = Path(tempfile.mkdtemp(prefix="symgs-observer-", dir=project / "build"))
    observer = workspace / "xhpcg-symgs-observer"
    object_file = workspace / "symgs_observer.o"
    original_log = (raw / "csr-build" / "build.log").read_text(encoding="utf-8")
    original_link, = [shlex.split(line) for line in original_log.splitlines()
                      if line.startswith("/usr/bin/g++ ") and line.endswith(" -o bin/xhpcg")]
    first_object = next(i for i, token in enumerate(original_link) if token.endswith(".o"))
    all_objects = [build / token for token in original_link if token.endswith(".o")]
    (build_evidence / "csr-objects-sha256.txt").write_text(
        "".join(f"{digest(path)}  {path.relative_to(build)}\n" for path in all_objects),
        encoding="utf-8")
    run_logged([*original_link[:first_object], "-I", str(source), "-c",
                str(HERE / "symgs_observer.cpp"), "-o", str(object_file)],
               build_evidence / "observer-compile.log", build, env)
    run_logged([*original_link[:-2], str(object_file), f"-Wl,--wrap={CG}", f"-Wl,--wrap={SYMGS}",
                "-o", str(observer)], build_evidence / "observer-link.log", build, env)
    run_logged(["nm", str(observer)], build_evidence / "observer-symbols.log", build, env)
    (output / "observation-settings.txt").write_text(
        f"start={datetime.now().astimezone().isoformat(timespec='seconds')}\n"
        f"csr_revision={reference['csr_revision']}\ncsr_sha256={digest(binary)}\n"
        f"observer_sha256={digest(observer)}\n"
        f"grid={grid}\nvcpu_list={mask}\nOMP_WAIT_POLICY=ACTIVE\n"
        f"target_seconds={settings['target_seconds']}\n"
        "pairs=6\nwarmups_per_variant=1\nclock=mytimer (omp_get_wtime)\n",
        encoding="utf-8")
    binaries = {"csr": binary, "observer": observer}

    smoke = output / "validation"
    smoke.mkdir()
    print("Checking the observer against the unchanged CSR numerical tests and expected call counts", flush=True)
    run_logged(["taskset", "-c", mask, str(observer), *grid_flags, "--rt=0"],
               smoke / "console.log", smoke, env)
    check_run(smoke, "csr", env, cpus, grid)
    validate_scope(smoke, True, report_fields)

    with (output / "run-order.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("sequence", "pair", "variant", "start", "end"))
        for pair in range(7):
            order = ("csr", "observer") if pair % 2 else ("observer", "csr")
            for offset, variant in enumerate(order, 1):
                print(f"{'warmup' if not pair else f'pair {pair}'} {variant}", flush=True)
                directory = output / "measure" / f"{pair:02}-{variant}"
                directory.mkdir(parents=True)
                start = datetime.now().astimezone().isoformat(timespec="milliseconds")
                cmd = ["taskset", "-c", mask, str(binaries[variant]), *grid_flags,
                       f"--rt={settings['target_seconds']}"]
                run_logged(cmd, directory / "console.log", directory, env)
                end = datetime.now().astimezone().isoformat(timespec="milliseconds")
                check_run(directory, "csr", env, cpus, grid)
                validate_scope(directory, variant == "observer", report_fields)
                writer.writerow((2 * pair + offset, pair, variant, start, end))
                stream.flush()
    print(f"Captured per-level SYMGS timing: {output}", flush=True)


if __name__ == "__main__":
    main()
