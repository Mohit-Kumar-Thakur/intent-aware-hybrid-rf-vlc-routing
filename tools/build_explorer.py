"""Bundle public CSV snapshots for the static explorer using only Python 3.12."""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTS = "tx rx window_rx queue_drop retry_drop no_route late attempts vlc_attempts".split()


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def aggregate_record(row):
    counts = {k: int(row[k]) for k in COUNTS}
    assert counts["tx"] == sum(counts[k] for k in ("rx", "queue_drop", "retry_drop", "no_route"))
    counts["duration"] = float(row["duration"])
    counts["delay_sum_ms"] = float(row["delay_sum_ms"])
    for key in ("method", "label", "band", "scenario", "intent"):
        if key in row:
            counts[key] = row[key]
    return counts


def video_case(names, links, trials, trace, job):
    samples = [row for row in trials if row["job"] == job]
    assert len(samples) == 20 and len(names) == len(links) + 1
    totals = {key: sum(int(row[key]) for row in samples) for key in COUNTS}
    assert totals["tx"] == 15000 == totals["rx"] + totals["queue_drop"] + totals["retry_drop"]
    totals["delay_sum_ms"] = sum(float(r["delay_sum_ms"]) for r in samples)
    totals["duration"] = len(samples)
    outcomes = [None] * 750
    for row in trace:
        if row["job"] != job:
            continue
        index = int(row["packet"])
        # Retain the final event for each packet, including the hop at which it stopped.
        outcome = row["outcome"]
        finish = float(row["arrival_ms" if outcome == "queue" else "finish_ms"])
        outcomes[index] = [outcome, int(row["hop"]), round(finish - index * 1000 / 750, 4)]
    assert all(outcomes)
    assert sum(o[0] == "received" for o in outcomes) == int(samples[0]["rx"])
    return dict(nodes=names, links=links, totals=totals, packets=outcomes, seed=samples[0]["seed"])


def videos(study, packet, app):
    original = next(r for r in rows(packet / "routing_schedule.csv")
                    if r["id"] == "41" and r["method"] == "PF")
    result = [video_case(original["path"].split(">"), original["links"].split(">"),
                         rows(packet / "sim_counts.csv"), rows(packet / "trace.csv"), original["job"])]
    video = study / "Video"
    nodes = [r["node_id"] for r in rows(app / "data/node_positions.csv")]
    with (video / "events.in").open() as events:
        for line in events:
            job, _, _, _, hops, _ = line.split()
            names, links = [], []
            for _ in range(int(hops)):
                edge_id = int(next(events).split()[0])
                source, dest = divmod(edge_id // 2, len(nodes))
                if not names:
                    names.append(nodes[source])
                assert names[-1] == nodes[source]
                names.append(nodes[dest])
                links.append("VLC" if edge_id % 2 else "RF")
            result.append(video_case(names, links, rows(video / "sim_counts.csv"),
                                     rows(video / "trace.csv"), job))
    assert len(result) == 3
    return result


def heatmap(packet):
    # Each cell joins the chosen path to the aggregate over its 20 simulation seeds.
    pairs = [r["src"] + " → " + r["dst"] for r in rows(packet / "table8.csv")]
    methods = {"PF", "CB", "CLGR", "AHP", "ML"}

    def key(r):
        return "|".join(r[k] for k in ("method", "scenario", "intent", "id"))

    choices = {key(r): r for r in rows(packet / "routing_schedule.csv")
               if int(r["id"]) <= 40 and r["method"] in methods}
    cells = {}
    for row in rows(packet / "per_flow.csv"):
        if row["method"] not in methods:
            continue
        choice = choices[key(row)]
        cells[key(row)] = dict(
            path=choice["path"], links=choice["links"], status=choice["status"],
            sent=int(row["tx"]), received=int(row["rx"]), late=int(row["late"]),
        )
    assert len(cells) == len(methods) * len(pairs) * 4 * 3
    return dict(pairs=pairs, cells=cells)


def build(base):
    study = base / "Routing_Study"
    packet = study / "PacketStudy"
    prompt_fields = "text intent kind app rules nearest mini failure".split()
    prompts = [{k: row[k] for k in prompt_fields}
               for row in rows(study / "Benchmark/per_request.csv")]
    assert len(prompts) == 400
    services = [aggregate_record(r) for r in rows(packet / "service_results.csv")]
    rf = [aggregate_record(r) for r in rows(packet / "rf_distance.csv")]
    return dict(videos=videos(study, packet, base / "Manuscript_Router"),
                services=services, rf=rf, prompts=prompts, grid=heatmap(packet))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check the bundle without modifying it")
    args = parser.parse_args()
    data = json.dumps(build(ROOT), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    script = "// Generated by tools/build_explorer.py\nconst study = " + data + ";\n"
    target = ROOT / "docs/study.js"
    if args.check:
        if target.read_text(encoding="utf-8") != script:
            raise SystemExit("Rebuild the explorer with python tools/build_explorer.py")
    else:
        target.write_text(script, encoding="utf-8", newline="\n")
    print("Explorer data verified:", target.name)

