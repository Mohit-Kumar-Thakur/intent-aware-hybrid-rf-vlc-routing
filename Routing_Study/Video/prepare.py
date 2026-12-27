"""Recompute the interface example and translate its hops to packet events."""
import csv
import json
from pathlib import Path
import sys

APP = Path(__file__).resolve().parents[2] / "Manuscript_Router"
sys.path.insert(0, str(APP))
import engine

PROMPT = "Stream video from V64 to V85 via U2 in high congestion."


def main():
    request = engine.prepare(PROMPT, level="High", online=True, floor=True)
    first = engine.execute(request)
    blocked = ["U2", "V83", "VLC"]
    assert any([hop["u"], hop["v"], hop["link"]] == blocked for hop in first["edges"])
    retry = dict(request, request=dict(request["request"], blocked=blocked))
    second = engine.execute(retry)
    assert first["status"] == second["status"] == "ok"
    assert all([hop["u"], hop["v"], hop["link"]] != blocked for hop in second["edges"])
    ids = {name: i for i, name in enumerate(engine.p.nodes.index)}
    # Keep the original decimal strings for the reference video schedule.
    with (APP / "data" / "high_congestion_dataset.csv").open(newline="") as graph:
        links = {(r["src_id"], r["dst_id"], r["link_type"]): r for r in csv.DictReader(graph)}
    with open("events.in", "w") as events, open("paths.json", "w") as paths:
        json.dump([first, second], paths, indent=2)
        for job, result in enumerate([first, second]):
            print(job, result["path"], result["metrics"])
            # Paired with packet study case 41, high congestion and video traffic.
            print(job, 22041, 2, 2, len(result["edges"]), 1, file=events)
            for hop in result["edges"]:
                u, v, kind = hop["u"], hop["v"], hop["link"]
                edge = links[u, v, kind]
                link_id = (ids[u] * len(ids) + ids[v]) * 2 + int(kind == "VLC")
                resource = 0 if kind == "RF" else ids[u] + 1
                print(link_id, resource, edge["capacity_mbps"], edge["outage_prob"],
                      edge["ber"], float(edge["distance_m"]) / 299792.458, file=events)


if __name__ == "__main__":
    main()
