"""Reproduce the deadline diagnostic from existing discrete-event counters.

Run at the repository root with the experiment dependencies. No simulator,
checkpoint or internet connection is needed. Use --figure to save the chart.
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "Routing_Study" / "PacketStudy"
KEY = ["scenario", "intent", "id"]
FIELDS = ["tx", "rx", "late", "queue_drop", "retry_drop", "no_route"]
SERVICES = ["Safety", "Emergency", "Telemetry", "Infotainment"]


def cases():
    route = pd.read_csv(DATA / "routing_schedule.csv")
    # Pair 41 is the separate example with a waypoint.
    main = route.method.isin(["PF", "AHP", "ML", "CB", "CLGR", "WA6", "WG6"]) & route.id.between(1, 40)
    radio = route.method.isin(["Router", "DPCI"]) & route.id.between(101, 175)
    route = route.loc[main | radio].copy()
    route["rf"] = route.links.fillna("").str.count("RF")
    counts = pd.read_csv(DATA / "sim_counts.csv")
    assert (counts.groupby("job").seed.nunique() == 20).all()
    assert not counts.duplicated(["job", "seed"]).any()
    sums = counts.groupby("job")[FIELDS].sum()
    data = route.merge(sums, left_on="job", right_index=True, validate="many_to_one", how="left")
    assert data.tx.notna().all() and not data.duplicated(KEY + ["method"]).any()
    assert (data.tx == data.rx + data.queue_drop + data.retry_drop + data.no_route).all()
    data["timely"] = data.rx - data.late
    totals = [pd.read_csv(DATA / name).set_index("method")
                        for name in ("main_summary.csv", "rf_summary.csv")]
    for method, block in data.groupby("method"):
        assert len(block) == (900 if method in ("Router", "DPCI") else 480)
        assert (block[FIELDS].sum() == totals[int(method in ("Router", "DPCI"))].loc[method, FIELDS]).all(), method
    return data


def compare(data):
    rf = data[data.method.isin(["Router", "DPCI"])]
    pairs = rf[rf.status == "ok"].pivot(index=KEY, columns="method", values=["rf", "tx", "timely"]).dropna()
    assert (pairs.tx.Router == pairs.tx.DPCI).all()
    group = np.sign(pairs.rf.Router - pairs.rf.DPCI)
    summary = pairs.timely.copy()
    summary["offered"] = pairs.tx.Router
    summary["cases"] = 1
    summary = summary.groupby(group).sum().rename(index={-1: "shorter", 0: "equal", 1: "longer"})
    summary["gap_pp"] = 100 * (summary.Router - summary.DPCI) / summary.offered
    print("Paired RF routes by Proposed Framework hop count relative to DPCI-GPSR")
    print("Counts in method columns are on-time receipts. Unpaired cases:", 900 - len(pairs))
    print(summary.round(4).to_string())
    print("Mean RF hops on returned routes")
    print(rf[rf.status == "ok"].groupby("method").rf.mean().round(4).to_string())
    hops = rf[rf.method == "Router"].groupby("rf")[["tx", "timely", "queue_drop"]].sum()
    hops["pct"] = 100 * hops.timely / hops.tx
    print(hops.round(3).to_string())
    hybrid = data[~data.method.isin(["Router", "DPCI"])]
    cells = hybrid.groupby(["scenario", "intent", "method"])[["tx", "timely"]].sum()
    cells = (100 * cells.timely / cells.tx).unstack()
    print("Mean across 12 service/load cells, then high load only")
    print(cells.mean().round(3).to_string())
    high = cells.loc["High"].loc[SERVICES]
    print(high.round(3).to_string())
    return high, hops


def chart(high, hops, path):
    navy, gray, teal, orange = "#132d47", "#475d71", "#007669", "#b44726"
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.65))
    fig.subplots_adjust(left=.146, right=.967, bottom=.225, top=.73, wspace=.37)
    fig.text(.028, .91, "Where the Proposed Framework misses deadlines",
             fontsize=18, color=navy, weight="bold")
    fig.text(.028, .843, "On-time receipts as a percentage of all offered packets   /   Saved packet simulations",
             color=gray, fontsize=11)
    for ax, title in [(left, "A    Hybrid network at high load"), (right, "B    RF-only routes across all loads")]:
        ax.set_title(title, loc="left", fontsize=12, color=navy, weight="bold", pad=13)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, colors=gray, labelsize=10, pad=6)
        ax.set_axisbelow(True)
    y = np.arange(len(high))
    left.set_xlim(50, 102)
    left.set_ylim(3.55, -.55)
    left.set_yticks(y, SERVICES)
    left.set_xticks([50, 60, 70, 80, 90, 100])
    left.grid(axis="x", color="#dfe7eb")
    left.hlines(y, high.PF, high.AHP, color="#aebec8", lw=2.5)
    for name, color, mark, offset in [("PF", teal, "o", -13), ("AHP", orange, "D", 12)]:
        left.scatter(high[name], y, color=color, marker=mark, s=46, zorder=3)
        for i, value in enumerate(high[name]):
            left.annotate(f"{value:.1f}", (value, i), xytext=(0, offset), textcoords="offset points",
                          color=color, ha="center", va="center", fontsize=9, weight="bold")
    left.legend(handles=left.collections[1:], labels=["Proposed Framework", "AHP only"],
                loc="upper center", bbox_to_anchor=(.50, -.11), ncol=2, frameon=False, fontsize=9)
    right.set_ylim(0, 111)
    right.set_yticks([0, 25, 50, 75, 100])
    right.grid(axis="y", color="#dfe7eb")
    right.set_xticks(hops.index)
    right.set_xlabel("RF hops on the selected path", labelpad=9, fontsize=10, color=gray)
    bars = right.bar(hops.index, hops.pct, width=.62, color=teal)
    right.bar_label(bars, fmt="%.1f", padding=3, color=teal, weight="bold", fontsize=10)
    fig.text(.028, .028, "A   40 endpoint pairs per service.     B   900 routing cases. Distance, traffic and load vary by hop count. The association is descriptive.",
             color=gray, fontsize=9)
    fig.savefig(path, dpi=165, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure", type=Path)
    args = parser.parse_args()
    high, hops = compare(cases())
    if args.figure:
        chart(high, hops, args.figure)
