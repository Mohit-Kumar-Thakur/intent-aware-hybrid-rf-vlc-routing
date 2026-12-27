"""Run from any working directory. Each run writes a new isolated copy."""
import argparse
import csv
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(folder, *args):
    print(f"\n[{folder.name}] {' '.join(str(a) for a in args)}", flush=True)
    subprocess.run(args, cwd=folder, check=True, env=dict(os.environ, PYTHONUTF8="1"))


def scripts(folder, *names):
    for name in names:
        run(folder, sys.executable, "-X", "utf8", "-u", name + ".py")


def simulate(study, video):
    compiler = os.environ.get("CXX", "g++")
    exe = study / ("packet.exe" if os.name == "nt" else "packet")
    run(study, compiler, "-O3", "-std=c++14", "sim.cpp", "-o", exe)
    checks = study / "checks"
    run(checks, exe)
    with (checks / "sim_counts.csv").open() as f:
        tests = list(csv.DictReader(f))
    assert len(tests) == 80
    for row in tests:
        outcome = ["rx", "retry_drop", "retry_drop", "no_route"][int(row["job"])]
        assert int(row[outcome]) == int(row["tx"]) == 250
    run(study, exe)
    run(video, exe)
    scripts(study, "measure")
    for folder in (study, video):
        result = (folder / "sim_counts.csv").read_bytes().replace(b"\r\n", b"\n")
        reference = (ROOT / "Routing_Study" / folder.name / "sim_counts.csv").read_bytes()
        print(folder.name, "reference counters match:", result == reference.replace(b"\r\n", b"\n"))


def video_summary(folder):
    with (folder / "sim_counts.csv").open() as f:
        rows = list(csv.DictReader(f))
    for job, name in enumerate(["Delivery floor", "After optical blockage"]):
        sample = [r for r in rows if int(r["job"]) == job]
        assert len(sample) == len({r["seed"] for r in sample}) == 20
        totals = {k: sum(int(r[k]) for r in sample)
                  for k in ("tx", "rx", "queue_drop", "retry_drop", "no_route")}
        assert totals["tx"] == 15000
        assert totals["tx"] == totals["rx"] + totals["queue_drop"] + totals["retry_drop"] + totals["no_route"]
        print(name, totals, f'PDR {totals["rx"]/totals["tx"]:.2%}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["check", "plots", "replay", "train", "all"])
    parser.add_argument("--retrain", action="store_true", help="Retrain before the full study")
    args = parser.parse_args()
    if args.retrain and args.task != "all":
        parser.error("--retrain applies to all")
    if args.task in ("check", "all"):
        scripts(ROOT / "Manuscript_Router", "fetch_model")
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix=args.task + "-", dir=runs))
    print("Run directory:", dest, flush=True)
    app = dest / "Manuscript_Router"
    study = dest / "Routing_Study"
    ignore = shutil.ignore_patterns(".venv", "__pycache__", "*.exe", "*.log", "runs.jsonl", "figures")
    shutil.copytree(ROOT / app.name, app, ignore=ignore)
    if args.task == "train" or args.retrain:
        scripts(app, "fit")
    if args.task == "train":
        return
    if args.task == "check":
        scripts(app, "verify_routes", "verify_interface")
        return
    shutil.copytree(ROOT / study.name, study, ignore=ignore)
    bench = study / "Benchmark"
    packets = study / "PacketStudy"
    video = study / "Video"
    if args.task == "all":
        scripts(bench, "prompts", "evaluate", "ranking", "protocols", "distances", "blockage")
        scripts(packets, "proposed", "baselines", "matched", "schedule")
        scripts(video, "prepare")
    if args.task in ("all", "replay"):
        simulate(packets, video)
    else:
        scripts(packets, "measure")
    video_summary(video)
    scripts(bench, "analysis", "figures", "diagnostics")
    scripts(packets, "plots")
    assert len(list((packets / "figures").glob("*.pdf"))) == 15
    assert len(list((bench / "figures").glob("*.pdf"))) == 12
    print("Outputs:", study)


if __name__ == "__main__":
    main()
