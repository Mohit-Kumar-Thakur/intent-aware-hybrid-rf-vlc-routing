"""Measure the existing interface and two isolated optimization probes on public inputs.

Run in a fresh Python process. The patches live inside this process only. No server
or concurrent request should share the objects while they are instrumented.
"""
import argparse
import csv
import json
import platform
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "Manuscript_Router"
sys.path.insert(0, str(APP))

import engine
import local_model
import numpy as np

BENCH = ROOT / "Routing_Study" / "Benchmark"
CLASSES = re.compile(r"\b(safety|emergency|infotainment|telemetry)\b", re.I)


def stats(values):
    return {k: round(float(np.percentile(values, p)), 3)
            for k, p in [("median", 50), ("p95", 95)]}


def read(name):
    with (BENCH / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def task(text, online=True):
    try:
        return engine.prepare(text, "High", online)
    except ValueError as exc:
        return str(exc)


def action(plan):
    if isinstance(plan, str):
        return plan
    request = {k: v for k, v in plan["request"].items() if k not in ("backend", "model")}
    return request, plan["limits"]


def language(rows, repeats):
    started = perf_counter()
    encode, bank = local_model.load()
    startup = perf_counter() - started
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(local_model.DIR, local_files_only=True)
    examples = sum(local_model.EXAMPLES.values(), [])
    refs = tokenizer(examples, padding=True)
    captured = []

    def observe(items):
        captured.extend(items)
        return encode(items)

    gold = {}
    with patch.object(local_model, "load", lambda: (observe, bank)):
        for row in rows:
            gold[row["id"]] = task(row["text"])
    assert len(captured) == len(rows)
    tokens = tokenizer(captured, truncation=True, max_length=256, return_length=True)["length"]
    raw = tokenizer([r["text"] for r in rows], return_length=True)["length"]
    lengths = dict(zip(captured, tokens))
    name_count = sum(len(set(CLASSES.findall(r["text"].lower()))) == 1 for r in rows)
    timings = defaultdict(list)
    probes = {}
    for repeat in range(repeats):
        order = list(rows)
        random.Random(2027 + repeat).shuffle(order)
        for mode in (["base", "explicit", "reuse"] if repeat % 2 == 0
                     else ["reuse", "explicit", "base"]):
            cache, work = {}, []

            def instrument(items):
                key, = items
                if mode == "reuse" and key in cache:
                    return cache[key]
                work.append(key)
                output = encode(items)
                if mode == "reuse":
                    cache[key] = output
                return output

            with patch.object(local_model, "load", lambda: (instrument, bank)):
                for row in order:
                    text = row["text"]
                    start = perf_counter()
                    explicit = mode != "base" and len(set(CLASSES.findall(text.lower()))) == 1
                    plan = task(text, not explicit)
                    timings[mode].append(1000 * (perf_counter() - start))
                    assert action(plan) == action(gold[row["id"]]), row["id"]
            probes[mode] = dict(calls=len(work), tokens=sum(lengths[s] for s in work),
                                ms=stats(timings[mode]))
    return gold, dict(process_first_load_s=round(startup, 3), prompts=len(rows),
                      explicit=name_count, raw_tokens=sum(raw), input_tokens=stats(tokens),
                      max_tokens=max(tokens), unique_texts=len(lengths),
                      reference_tokens=sum(map(sum, refs["attention_mask"])),
                      padded_reference_slots=sum(map(len, refs["input_ids"])), probes=probes)


def route_profile(plans, repeats):
    # Only the request-local probe deduplicates calls to score_candidates.
    # A new cache is created for each call. This keeps a blocked graph private.
    original = engine.p.score_candidates
    samples = []
    for plan in plans.values():
        r = plan["request"]
        engine.p._base_scored_edges(r["scenario"], r["intent"])
    for repeat in range(repeats):
        ids = list(plans)
        random.Random(2027 + repeat).shuffle(ids)
        for idx, key in enumerate(ids):
            modes = ["base", "reuse"]
            if (idx + repeat) % 2:
                modes.reverse()
            decisions = []
            for mode in modes:
                cache, builds = {}, []

                def score(*args, **kwargs):
                    name = args, tuple(sorted(kwargs.items()))
                    if mode == "reuse" and name in cache:
                        return cache[name]
                    start = perf_counter()
                    graph = original(*args, **kwargs)
                    builds.append(1000 * (perf_counter() - start))
                    if mode == "reuse":
                        cache[name] = graph
                    return graph

                with patch.object(engine.p, "score_candidates", score):
                    start = perf_counter()
                    result = engine.execute(plans[key])
                    duration = 1000 * (perf_counter() - start)
                decisions.append([result.get(k) for k in
                                  ["path", "edges", "metrics", "checks", "status", "reason", "route_id"]])
                samples.append(dict(id=key, mode=mode, ms=duration, build_ms=sum(builds),
                                    builds=len(builds), initial=bool(result.get("initial")),
                                    status=result["status"]))
            assert decisions[0] == decisions[1], key
        print("Completed routing pass", repeat + 1, flush=True)

    result = {"ids": list(plans)}
    for mode in ("base", "reuse"):
        records = [s for s in samples if s["mode"] == mode]
        result[mode] = dict(n=len(records), ms=stats([s["ms"] for s in records]),
                            builds=sum(s["builds"] for s in records),
                            score_share=round(sum(s["build_ms"] for s in records)
                                              / sum(s["ms"] for s in records), 4),
                            status=dict(Counter(s["status"] for s in records)),
                            rejected_initial=sum(s["initial"] for s in records))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.repeats <= 0:
        parser.error("repeats must be positive")
    rows = read("per_request.csv")
    assert len(rows) == 400
    plans, language_metrics = language(rows, args.repeats)
    print(json.dumps(language_metrics, indent=2), flush=True)
    # Fixed first interpretable request per service, profile and congestion cell.
    selected = {}
    for row in rows:
        if isinstance(plans[row["id"]], dict):
            key = row["intent"], row["profile"], row["scenario"]
            selected.setdefault(key, row["id"])
    route_metrics = route_profile({i: plans[i] for i in selected.values()}, args.repeats)
    import torch
    import transformers
    report = dict(python=platform.python_version(), torch=str(torch.__version__),
                  transformers=transformers.__version__, threads=torch.get_num_threads(),
                  repeats=args.repeats, language=language_metrics, routing=route_metrics)
    print(json.dumps(route_metrics, indent=2))
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
