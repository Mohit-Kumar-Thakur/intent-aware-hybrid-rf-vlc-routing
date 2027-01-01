# Optimized Proposed Framework

[Interactive results](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/optimized.html) · [Framework and formulas (PDF)](../../docs/framework-report.pdf) · [Rebuild the report](../../tools/framework_report/) · [Simulation overview](../../docs/optimization-results.pdf) · [All counters by method](results/summary.csv) · [Service and load breakdown](results/service.csv) · [Paired comparisons](results/paired.csv) · [Hard-limit audit](results/compliance.csv)

## Reproduce

Use the [root setup](../../README.md#quick-start), the verified MiniLM weights and a C++14 compiler. All commands below run from the repository root. These scripts replace their respective generated files in this study. Save a copy first if you need the precise recorded wall times.

```sh
python Manuscript_Router/verify_optimized.py
python Routing_Study/Optimized/simulate.py
python Routing_Study/Optimized/prompts.py
python Routing_Study/Optimized/mechanisms.py
python Routing_Study/Optimized/episodes.py
python Routing_Study/Optimized/analyze.py
python Routing_Study/Optimized/contention.py
python Routing_Study/Optimized/buffers.py
python Routing_Study/Optimized/panels.py
```

- For the original full study use `python reproduce.py replay`. This also runs the small controlled simulator checks. The optimized runner reads only case identities, paths and link types from the previous schedules for routing. It recompiles the same [packet simulator](../PacketStudy/sim.cpp) and reruns the original and new routes. It compares the prior counters after simulation. Identical routes for the same request share one event run. Rerun `simulate.py --saved` for the archived optimized schedules. See [input hashes](results/manifest.json).
- Run `headings.py` before `mechanisms.py` to regenerate the synthetic heading overlay with SUMO and netconvert 1.27.0. A generated [trace](headings.csv) is supplied. Synthetic cars travel on two opposing 2.4 km road edges. At second four, only the sign of longitudinal velocity is transferred by vehicle ID. The saved RF and optical channels remain stationary. UAV velocity is zero.
- Run `episodes.py --saved` to reuse archived controller delays instead of retiming them. In the additional studies the original simulator is compiled in a temporary directory with three documented changes. Packets wait for the controller release time, strict per-request deadlines replace default ones where given, and the first packet's timely arrival is counted. In each study join a schedule to its own compressed counters by `job`. Counters are indexed by job and seed. Files named `counts.csv.gz` correspond to `schedule.csv`. Other pairs share the same stem.
- `analyze.py` audits packet conservation, 20 seeds per job, endpoint and waypoint identity, route simplicity, link metrics and hard feasibility. It regenerates figures, the summary tables and `docs/optimized.js`. The original explorer continues to use the previous snapshot. Timing samples vary with machine, thread contention and power settings. For quiet latency trials run `prompts.py` alone.
- The reference run used Windows, 64-bit Python 3.12, the pinned project environment for MiniLM and MinGW GCC. Other standard libraries may draw different random variates. Use the same build for every method.

## Optical contention experiment

The [sensitivity runner](contention.py) holds all hybrid paths fixed and assigns optical transmitters to 103, 8, 2 or 1 FIFO queues using the zero-based source index modulo the pool count. The shared RF resource remains separate. These are stress tests of queue independence. They do not model physical interference. Recompile and replay all 1,304 jobs at each setting. The 103-queue delivery, loss and late counts must match the original. See [summary](results/optical_summary.csv), [routes](results/optical_routes.csv) and [per-seed counters](results/optical_counts.csv.gz). With one optical queue, minimum airtime delivered 93.03% on time, the optimized policy 92.14% and the previous framework 79.44%. The panels command produces the vector figures and regenerates the interactive optical comparison.

## Separating buffer size from traffic

[Buffer experiment](buffers.py) · [Summary](results/buffer_summary.csv) · [Routes](results/buffer_routes.csv) · [Per-seed counts](results/buffer_counts.csv.gz)

Select the six policies on the high-load hybrid snapshot. Freeze their paths and packet sources, then cross 10%, 35% and 60% background traffic with capacities of 20, 40 and 50 frames. Only the simulator's background rate and queue capacity change. Route eligibility and the controller's estimated load stay fixed. Each setting uses 160 cases per policy, 563 distinct case–path jobs across the six policies, 20 seeds and 1.2 million offered packets per policy. Run after simulate.py with the same compiler. The script compares 11 counters per job and seed at 60% and 50 frames against the main run, checks conservation and regenerates the interactive queue table. Join these files by their own job column. The original_job column links back to the main study.

At 60% background traffic, increasing capacity from 20 to 50 frames reduced queue losses for the previous policy from 61,553 to 56,368 but increased late receipts from 108,011 to 137,263. On-time delivery fell from 82.53% to 80.52%. It rose from 97.24% to 97.31% for the proposed policy. Across the nine settings the observed difference between the proposed policy and minimum airtime stayed below 0.06 percentage points. The experiment isolates queue settings on one set of paths. It does not measure adaptation to changing congestion.

## What changed

The local interface defaults to optimized mode. Choose Previous to keep the historical parser and route selection. For backward compatibility API calls without `optimized: true` keep the original policy. Saved requests identify their policy so [replay](../../Manuscript_Router/replay.py) selects the same implementation.

[Selective service interpretation](../../Manuscript_Router/selective.py) keeps full text for structured limits. A single class or recognized unambiguous keyword can skip inference. For indirect wording it strips request scaffolding, encodes the service phrase and compares it with 16 examples per class. The score mixes the highest cosine similarity (75%) with the top-three average (25%). The closest example must reach 0.33 and the class margin 0.025. These are development choices. The encoder weights remain unchanged. Cached references are startup work and are excluded from steady-state token counts. Direct decisions still require the user's review. This is an English heuristic, with no general guarantee on negation or out-of-domain inputs.

[Routing](../../Manuscript_Router/adaptive.py) starts from the original per-service MLP gate and optical blockage checks. It reuses immutable indexed adjacency lists, precomputes lower bounds, keeps per-request exclusions separate, and batches path verification. The interface validates requested media, relay, strict comparisons, path simplicity, end-to-end limits and individual gate probabilities. Offline simulation checks use pinned gated rows and verify metrics against source data. Stored base tables belong to one fixed version of the topology. Restart the process after any data or model change.

For a link with predicted one-attempt failure q from outage and bit errors, the planned airtime is (8 / capacity in Mb/s + 0.05) × (1 + q + q²) ms. For work w, packet interval g and background load b, the ranking penalty is

```text
D(w) = w / max(0.08, 1 − b − w/g) + 20g × max(0, b + w/g − 0.92)
```

The path price adds D(total RF airtime), one D term per optical transmitter, and the deadline times the sum of three-attempt failure probabilities. The coefficient and saturation point are heuristic. This is a planning cost. All reported packet metrics come from the simulated queues. This version uses configured load and frozen link parameters, with no live traffic estimator. Fastest requests use the delay objective.

The search retains the prior 12,000 expansion and 60,000 queued-state limits. Deadline searches with a required relay cap the primary search at 256 expansions. An exhausted search can retry minimum airtime with up to 1,000 expansions and the same hard requirements. Fallback use appears as `air_fallback` in [the plans](results/plans.csv). The solver distinguishes exhausted and infeasible outcomes. The optional 90% condition uses a modeled product of per-hop survival probabilities. A path passing the floor can still lose packets or miss deadlines.

## Protocol and framework scope

| Comparison | Implemented here | Limitation |
| --- | --- | --- |
| Previous framework, AHP, ML, [GPSR-CB](https://doi.org/10.1016/j.adhoc.2025.103828), [CLGR AHP–TOPSIS](https://doi.org/10.1007/s12083-024-01879-5) | Rerun on the earlier hybrid and applicable RF schedules | Static adaptations lack live backbone, power, ACK or store-carry-forward behavior. |
| [DPCI-GPSR](https://doi.org/10.3390/electronics15102172), [VANET-GPSR+](https://doi.org/10.3390/s26082525), [NWRCA*](https://arxiv.org/abs/2503.11037) | Vehicle RF study, with both heading assumptions and constrained A* | See [original adaptations](../PacketStudy/README.md). The earlier methods have different information and hard limits. |
| Minimum hops, airtime, focal AHP 0.90 | Same MLP, media, endpoint, waypoint, floor and service requirements as the new planner | WA6 and WG6 are separate exploratory sweeps with different admissibility rules. |
| [ICRT](https://doi.org/10.1109/TVT.2026.3666952) | Service metric control uses delay, inverse throughput or outage cost selected by intent | No named-data plane, domain protocol, or ICRT reproduction. |
| [PTAR-DSDV](https://doi.org/10.1109/ACCESS.2026.3710875) | Queue bottleneck control minimizes hops / 10 plus a queue threshold over six thresholded graphs using queue persistence | No ConvLSTM history, DSDV update traffic or training. |
| [Traj-Q-GPSR](https://doi.org/10.3390/drones9070489) | Direction & Q control uses geographic progress, queue occupancy and SUMO direction in six discounted value updates | Local simplified reward. No full trajectory learning, energy or airborne control plane. |
| [Hybrid emergency routing](https://www.mdpi.com/2673-4001/5/1/2) | RF-first unicast followed by airtime-based relays with an optical preference | No zone broadcast, RSU congestion forecasting or road clearance measurement. |
| [VLC/RF handover](https://www.mdpi.com/1424-8220/24/13/4323) | Same-hop conversion to RF after blocking an optical hop | No full infrastructure or horizontal handover. |

The last five rows are independent mechanism controls. Results must not be attributed to the papers. Intent compilation in [LEO networks](https://arxiv.org/abs/2604.07264) and [telecom semantic routing](https://arxiv.org/abs/2610.24487) have different tasks and no matching validated local packet implementation.

## Reading the experiments

The hybrid study has 40 endpoint pairs and the separate RF-only study has 75. Both use four services, three background loads and 20 paired seeds. The main deadline, minimum airtime, constrained AHP and constrained hop policies enforce a 90% modeled floor. Geographic policies can choose paths outside those limits. The RF sensitivity arm disables just the optional floor for requests without a user floor. It does not alter the constrained runs. Restricted RF uses the 40 original pairs and can include UAVs.

The 400 requests come from 100 constructed descriptions, with four sentence frames. The original routes were frozen for the previous app. We reran its parser and verified exact interpretation status. New routes use the optimized app. A route must interpret every required field correctly and obey the request. Incorrect or unresolved requests receive zero timely packets. Packet deadlines start after installation for this track. Stage timings exclude browser and human review. The 48-request warm timing comparison applies both planners to the same structured requests, alternates order, and repeats three times. These runs shared the CPU with other experiments. The benchmark informed development. No independent author test has been collected.

The [recovery experiment](../../Manuscript_Router/recovery.py) blocks the first VLC link on each eligible optimized flow just before a fresh burst. It prepares a backup specifically for this failure. Timed decisions include validation against the cached snapshot and a 0.25 ms installation assumption. Build time is reported separately. The controller uses a standby up to 50 ms old, otherwise checks an RF substitution, up to eight one-relay repairs, and a wider bounded search when slack allows. Available time uses the class deadline less installation and estimated forwarding reserve, capped at 12 ms. The stale test sets the backup age to 100 ms. Timing limits are cooperative, so actual overruns count in the queue simulation. Recovery is a separate experiment. The interactive block button runs a new constrained search.

PDR uses all receipts after draining, on-time delivery uses all offered packets in its denominator, mean delay uses receipts and goodput counts payloads delivered by one second. One shared RF server and one optical server per sender are used. Pooled service traffic weights video more heavily. Macro scores average service/load cells. Paired percentile intervals resample complete endpoint pairs 5,000 times, conditional on this snapshot. They are exploratory, unadjusted and do not establish general superiority across mobility scenarios.
