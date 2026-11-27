"""Run the two unchanged official entry points and measure their process trees on Linux."""

import argparse
import json
import os
from pathlib import Path
import platform
import resource
import sqlite3
import subprocess
import sys
import time


def memory_kib(root_pid):
    pending = [root_pid]
    seen = set()
    rss = vms = 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        folder = Path("/proc") / str(pid)
        try:
            fields = (folder / "statm").read_text().split()
            vms += int(fields[0])
            rss += int(fields[1])
            for children in (folder / "task").glob("*/children"):
                pending.extend(int(child) for child in children.read_text().split())
        except (OSError, IndexError, ValueError):
            continue  # A bounded SQLite worker can exit between samples.
    page_kib = os.sysconf("SC_PAGE_SIZE") // 1024
    return rss * page_kib, vms * page_kib


def run_stage(command, package, env):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    peak_rss = peak_vms = 0
    with subprocess.Popen(command, cwd=package, env=env) as child:
        while child.poll() is None:
            rss, vms = memory_kib(child.pid)
            peak_rss, peak_vms = max(rss, peak_rss), max(vms, peak_vms)
            time.sleep(0.02)
        if child.returncode:
            raise subprocess.CalledProcessError(child.returncode, command)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {
        "wall_s": round(time.monotonic() - start, 3),
        "user_cpu_s": round(usage.ru_utime - before.ru_utime, 3),
        "system_cpu_s": round(usage.ru_stime - before.ru_stime, 3),
        "sampled_tree_rss_kib": peak_rss,
        "sampled_tree_vms_kib": peak_vms,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--package",
        type=Path,
        required=True,
        help="Directory containing the official mp3_sql/ package",
    )
    parser.add_argument("--out", type=Path, required=True, help="Fresh output directory")
    parser.add_argument("--split", choices=("train", "validation", "test"), default="test")
    parser.add_argument(
        "--variant",
        choices=[
            "starter",
            *sorted(p.stem for p in (Path(__file__).resolve().parent / "configs").glob("*.json")),
        ],
        default="full",
    )
    args = parser.parse_args()
    package, out = args.package.resolve(), args.out.resolve()
    export = Path(__file__).resolve().parent
    if not (package / "mp3_sql" / "predict.py").is_file():
        parser.error("--package must contain mp3_sql/predict.py")
    out.mkdir(parents=True, exist_ok=True)
    cpus = sorted(os.sched_getaffinity(0))[:4]
    os.sched_setaffinity(0, cpus)
    limits = [v for v in resource.getrlimit(resource.RLIMIT_AS) if v >= 0]
    cap = min([2 * 1024**3, *limits])
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    env = dict(
        os.environ,
        PYTHONPATH=str(export),
        MALLOC_ARENA_MAX="2",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONHASHSEED="0",
    )
    common = ["--split", args.split, "--workers", "4"]
    predictions = out / (args.split + ".json")
    score = out / (args.split + "-score.json")
    method = (
        []
        if args.variant == "starter"
        else [
            "--method",
            str(export / "submission.py"),
            "--checkpoint",
            str(export / "configs" / (args.variant + ".json")),
        ]
    )
    result = {
        "split": args.split,
        "variant": args.variant,
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "platform": platform.platform(),
        "cpus": cpus,
        "address_limit_bytes": cap,
    }
    result["prediction"] = run_stage(
        [sys.executable, "-m", "mp3_sql.predict", *common, *method, "--output", str(predictions)],
        package,
        env,
    )
    result["scoring"] = run_stage(
        [
            sys.executable,
            "-m",
            "mp3_sql.score",
            *common,
            "--predictions",
            str(predictions),
            "--output",
            str(score),
        ],
        package,
        env,
    )
    (out / "run-metrics.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
