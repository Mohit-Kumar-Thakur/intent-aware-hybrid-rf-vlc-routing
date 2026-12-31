# Faster intent-aware routing for hybrid RF/VLC networks

**Research and implementation plan · 1 January 2027**

Proposed Framework · Vehicles and UAVs · Baseline [9c6376a](https://github.com/Mohit-Kumar-Thakur/intent-aware-hybrid-rf-vlc-routing/tree/9c6376a)

> **Recommendation.** Spend the first engineering effort on repeated route construction and the first research effort on radio airtime under load. Keep MiniLM for indirect requests. A faster parser alone cannot recover packets lost to queues.

### What the evidence changes

| Question | Finding | Decision |
| --- | --- | --- |
| Can we use fewer tokens? | A single-class shortcut saved **20.8%** of warm encoder tokens on 400 constructed requests. Language p95 stayed around 11 ms. | Test a guarded shortcut and protect the meaning of the request. |
| Where does the user wait? | On a selected sample, graph building took **64.7%** of warm routing time. Reuse reduced routing p95 from **902 to 686 ms**. | Reuse each destination graph within one request first. |
| Can the system handle new wording? | Only **83/160** indirect requests led to the right compliant route. | Collect independent paraphrases and ambiguous messages. |
| Where do packets miss deadlines? | At high load **60.50%** of Safety packets arrived on time. RF-only traffic lost **1.91 million** packets to full queues. | Compare feasible paths by shared radio demand and deadline risk. |

The first two rows are new, isolated CPU measurements. The last two use previously saved language and simulated packet outcomes. No deployed routing rule, trained weight or packet trace changed in this study. All performance goals below are proposed tests.

### The research question

Can a controller decide **when it is worth spending more time to find a path** using the service deadline, age of network observations and current queue pressure? A useful outcome would be more requests served correctly and more packets delivered on time under the same computation and signaling budget.

**Example.** A user asks for an ambulance alert from V3 to V42 within 20 ms. Parse and validate the request once, bind it to a flow, then prepare a primary path and a backup. If an optical link fails, check the backup against current measurements. An already waiting packet may have too little time for a fresh search. Count the miss if neither a valid backup nor a repair is available in time.

**What would weaken the claim?** If a simple minimum-airtime policy, a tuned AHP control or a fixed search budget matches the adaptive method on unseen traces, report that simpler result. The evidence currently supports only workload-specific conclusions.

## 1. Where tokens and time go

The local [all-MiniLM-L6-v2 encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) produces a 384-dimensional vector. The app compares it with 32 cached service examples. It generates **zero output tokens**. The route comes from graph search. Token use measures encoder work here. A route with fewer hops can reduce radio transmissions, independently of the number of words in the prompt.

### Language measurements

| Warm pass over 400 valid requests | Calls | WordPieces | Median | p95 |
| --- | ---: | ---: | ---: | ---: |
| Current parser with MiniLM | 400 | 6,628 | 9.89 ms | 11.28 ms |
| Skip encoding when one class is named | 320 | 5,248 | 9.72 ms | 11.47 ms |
| Add exact encoder-input reuse | 320 | 5,248 | 9.67 ms | 11.60 ms |

The raw text would contain 10,912 tokens. [Existing preprocessing](../Manuscript_Router/local_model.py) strips endpoint identifiers, load phrases and some numeric limits before encoding. Actual input lengths including special tokens were 18 at the median, 22 at p95 and 25 at maximum. Reducing the 256-token cap to 32 saves **zero** tokens on these requests. All 400 cleaned texts were distinct. An exact cache had zero hits.

The explicit shortcut preserved each parsed routing decision or error in this sample. Model metadata differs. A literal class mention can be negated or quoted, so this experiment alone does not justify deployment. The timing differences in the last column do not establish a language speedup.

### Route measurements

| Warm execution after parsing | Graph builds | Median | p95 | Returned / runs |
| --- | ---: | ---: | ---: | ---: |
| Current interface engine | 258 | 143.69 ms | 901.84 ms | 138 / 144 |
| Reuse within each request | 180 | 123.31 ms | 685.72 ms | 138 / 144 |

The first parseable request in each service × request profile × load cell gave **48 distinct inputs**, repeated three times. This selection emphasizes earlier wording in the file. Identical plans yielded the same paths, edges, metrics, checks, statuses, reasons and route IDs across variants. Builds fell 30.2%, median time 14.2% and p95 24.0%. These are sample effects with a small tail sample.

**Measurement boundary.** Windows, Ryzen 5 5600H, Python 3.12.6, PyTorch 2.9.1 CPU, two Torch threads, Transformers 5.8.0. First model load took 26.29 s once after engine import, including imports, verification and reference encoding (198 tokens, 288 padded slots). Three shuffled passes with alternating order used warm base scores, one request at a time, default floor off. Timings exclude HTTP, UI and user review. Token counts are per pass. Percentiles pool repeated calls within a variant. Measure complete requests directly before claiming an end-to-end speedup. [Raw profile](profile.json)

## 2. Where packets miss their deadlines

![High-load delivery by service and on-time delivery by RF hop count](deadline-diagnostic.png)

For the Proposed Framework, **94.39%** of offered hybrid packets eventually arrived. Only **88.09%** arrived by the service deadline. Of 3.6 million offered, 226,809 arrived late, 120,000 had no selected route, 81,432 hit full queues and 430 exhausted retries. Six routing cases reached the search limit and six were infeasible on the gated graph.

At high load, Safety had 90.68% delivery but only 60.50% on time against a 10 ms deadline. Emergency reached 66.36% on time against 20 ms. Telemetry reached 77.27% against 100 ms. Video reached 93.01% against 200 ms. Video contributes half of the hybrid packets. Giving all 12 service/load cells equal weight reduces the current score to **85.24%**, versus **91.71%** for AHP alone.

### A matched RF-only comparison

| Proposed path compared with DPCI-GPSR | Cases | Offered per method | On time, proposed | On time, DPCI | Gap in points |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fewer RF hops | 2 | 10,000 | 314 | 59 | +2.55 |
| Same RF hops | 206 | 1,390,000 | 1,280,519 | 1,280,430 | +0.0064 |
| More RF hops | 690 | 5,340,000 | 2,511,933 | 3,953,390 | −26.99 |

Both methods returned paths in 898 of 900 cases. The two DPCI no-route cases remain in overall scores. Returned routes averaged 2.47 radio hops for the Proposed Framework and 1.41 for DPCI. The shared RF queue lost 1,910,245 and 1,012,700 packets respectively.

**Interpretation.** Extra hops consume repeated service on one shared radio channel in this simulator. Distance, load, link quality, feasibility and route selection also vary. Test hop count against airtime with fixed endpoints and matched constraints, then repeat with spatial reuse. [Reproduce this analysis](../tools/diagnose_deadlines.py)

## 3. What a stronger method has to beat

These are **our saved packet simulations** with known service classes. Protocol names denote local adaptations. Their original authors did not produce these numbers. Model accuracy, packet delivery ratio (PDR) and on-time delivery answer different questions.

### Hybrid workload · 3.60 million packets per method

| Method | PDR % | On time % | Mean delay, ms | Goodput, Mb/s |
| --- | ---: | ---: | ---: | ---: |
| **Proposed Framework** | **94.39** | **88.09** | **10.71** | **2.80** |
| GPSR-CB, hybrid adaptation | 84.41 | 82.74 | 9.03 | 2.51 |
| CLGR, AHP–TOPSIS hybrid adaptation | 85.69 | 83.56 | 9.94 | 2.54 |
| AHP only | 90.27 | 88.93 | 6.11 | 2.69 |
| ML only | 87.41 | 85.53 | 10.55 | 2.59 |
| WA6, AHP weight sweep | 94.88 | 93.88 | 4.21 | 2.84 |
| WG6, gated weight sweep | 94.99 | 92.22 | 6.97 | 2.83 |

WA6 and WG6 are exploratory 0.90 focal-weight settings selected after inspecting the sweep. They use Dijkstra before the urgent shortcut and bounded retry. The main planner enforces its modeled 90% delivery floor. Re-evaluate all three with the same admissibility rules, relays and computation limits. Tune on development traces, then lock the choices.

### RF vehicle workload · 6.75 million packets per method

| Method | PDR % | On time % | Mean delay, ms | Goodput, Mb/s |
| --- | ---: | ---: | ---: | ---: |
| **Proposed Framework** | **71.69** | **56.19** | **48.84** | **2.04** |
| DPCI-GPSR | 83.12 | 77.54 | 21.48 | 2.44 |
| VANET-GPSR+ uniform headings | 82.29 | 75.90 | 23.06 | 2.41 |
| VANET-GPSR+ split headings | 82.16 | 75.09 | 24.31 | 2.40 |
| CLGR, AHP–TOPSIS | 81.69 | 74.94 | 23.44 | 2.39 |
| GPSR-CB | 81.60 | 75.34 | 22.08 | 2.39 |
| NWRCA* adaptation | 71.45 | 55.22 | 50.19 | 2.03 |

Across 40 hybrid or 75 RF pairs, four classes, three loads and 20 random seeds, on-time delivery divides timely receipts by all offered packets. PDR includes late arrivals after draining queues. Delay covers delivered packets. Goodput counts payloads received in the first second. The RF study uses a common MLP-filtered graph. Compare methods within each workload. [Hybrid counters](../Routing_Study/PacketStudy/main_summary.csv) · [RF counters](../Routing_Study/PacketStudy/rf_summary.csv) · [Simulation design](../Routing_Study/PacketStudy/README.md)

## 4. Use fewer tokens without losing intent

The [frozen benchmark](../Routing_Study/Benchmark/README.md) has 100 constructed descriptions in four frames, 25 endpoint pairs and one topology. The app completed **315/400 (78.75%)** valid requests correctly on the first attempt. Strictly exceeding 90% on a set of that size takes at least 361 successes, a net gain of 46. The benchmark stays frozen as a regression check.

| Current test | Result | What it measures |
| --- | ---: | --- |
| Forced nearest MiniLM label | 363 / 400 | Intent only, forced even when uncertain |
| Exact app interpretation | 324 / 400 | Service, endpoints and required request fields |
| Compliant route, rules only | 233 / 400 | First attempt without MiniLM |
| Compliant route, correct structured input | 390 / 400 | Planner diagnostic when language errors are removed |
| Vague service accepted as Emergency | 25 / 50 | Unsafe default that needs a separate test |
| Impossible requests rejected | 50 / 50 | Separate negative control |

Of 85 first-attempt failures, 75 asked for clarification, eight hit search limits, one had no path and one selected a wrong intent. Indirect wording caused 74 of the 75 clarifications. Forcing the closest class on those 75 would give **16 wrong labels**. With its current 0.34 similarity and 0.045 margin checks, MiniLM alone correctly labels just 286/400. The app applies additional rules and a 0.40 threshold for model-only predictions. Lowering the abstention threshold across the board risks more incorrect service selections. [Request outcomes](../Routing_Study/Benchmark/per_request.csv)

### Proposed decision sequence

1. **Protect the full request.** In [language.py](../Manuscript_Router/language.py) and [constraints.py](../Manuscript_Router/constraints.py), extract source, destination, relay, medium, negations, units, strict operators and user limits with original spans. Validate conflicts and missing service information before taking shortcuts. A bare “send data” should ask for a service.
2. **Skip encoding only on a clear instruction.** A selected service or one affirmative, unambiguous class with no conflicting evidence takes the direct path. “No emergency traffic, use telemetry” tests scope. Quoted, negated, conflicting or uncertain mentions need interpretation or clarification. Record which branch ran.
3. **Encode the service phrase once.** For “send the dashboard readings from V3 to V42 via U2 in under 20 ms”, preserve the relay and strict delay separately and compare “dashboard readings” with the current full cleaned text. Retain surrounding text if scope is uncertain. Clarify before truncating a potentially meaningful clause. Reuse the confirmed plan for blockage and repair events.
4. **Learn on separate data.** Compare rules, character/word TF–IDF with a linear classifier, frozen MiniLM plus a calibrated head, and [SetFit](https://arxiv.org/abs/2209.11055) adaptation. Include near-confusions, unsupported traffic and vague requests. Fit confidence and top-two margin thresholds on development authors. Report risk versus coverage per service.

Test a cheap high-confidence classifier before MiniLM only if it saves work at the same error rate. [Selective escalation research](https://aclanthology.org/2026.emnlp-industry.257/) motivates the experiment. Its benchmark scores do not transfer to routing.

## 5. Shorten the controller response

### Where to change the code

| Order | Change | Test before enabling |
| --- | --- | --- |
| 1 · Request reuse | In [engine.py](../Manuscript_Router/engine.py) build each graph once per destination and filter setting, then pass it to the urgent branch, AHP and fallback. | Replay all plans, waypoint cases, strict inequalities, failed searches and optical blocks. Compare the full decision with the original. |
| 2 · Data access | In [paper.py](../Manuscript_Router/paper.py) index validated edge rows by source, destination and medium. Batch final MLP verification and replace repeated table scans with indexed numeric arrays. | Match gate probabilities within a fixed tolerance, preserve threshold decisions and independently recompute every returned metric. |
| 3 · Search | Precompute reverse lower bounds for delay, nonnegative cost and negative log survival. Track queue size, expanded states and best feasible path. | On small graphs compare with exhaustive search, including required relays, mixed media, strict limits and loops. Retain distinct timeout and infeasible outcomes. |
| 4 · Parallel load | Isolate per-request state, then narrow the global routing lock. Preload the encoder in each serving worker. | Measure lock wait, memory, cold start and warm latency at concurrency 1, 4 and 16. Check cross-request isolation. |
| 5 · Encoder runtime | Compare current PyTorch with ONNX Runtime FP32 and [dynamic INT8](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html) on the target CPU. | Record token-identical speed, memory and decision changes near thresholds. Drop the variant if it harms correctness or adds latency. |

The current base link scores already use a cache. The offline experiment also wraps graph scoring. The [server](../Manuscript_Router/server.py) can reuse a preview ticket when selecting a route or blocking a link. Retain these behaviors. The largest measured new opportunity is duplication **within** one interface request.

### Rules for later reuse across requests

Keep shared graphs immutable. Use a request-local exclusion set for blocked links because the current fallback removes an edge. Key cached values by graph revision, service, destination or leg, model and policy versions, active filters and any restriction used in the calculation. Include queue state age in dynamic decisions. Recompute bounds after adding links or reducing costs. Invalidate a route on broken edges, stale observations or changed constraints. Check feasibility again at dispatch.

Cache embeddings only after measuring repeated traffic. Use a bounded in-memory store keyed by exact service text, preprocessing and model revision. Never reuse a whole route from semantic similarity. Log counts, durations and decision types without retaining personal prompts.

**Latency instrumentation.** Record cold start, parsing, encoding, lock wait, scoring, bounds, candidate search, verification and response serialization. Time whole requests separately. Report the median (p50), 95th and 99th percentiles (p95, p99), CPU time and memory across fresh processes. Include misses, failures and fallback calls.

## 6. Test a deadline-aware routing policy

> **Proposed contribution.** A flow retains its verified intent. At a link event the controller chooses between immediate backup, bounded local repair and wider search according to packet slack and information age. Compare these choices at the same CPU and control-traffic budget.

### Select a feasible path

1. **Compile once per flow.** Store an immutable plan with endpoints, required UAV, allowed media, class, rate, bit-error limit, deadline, reliability requirement and strict comparisons. Attach a flow identifier, policy version and expiry. A changed request needs a new plan. An unchanged request needs zero encoder calls during repair.
2. **Generate alternatives.** Start with the existing gated path, the feasible direct or minimum-hop path, a minimum-airtime path and a backup with low shared-link exposure. Test candidate limits of 1, 2, 4 and 8. Enforce the same hard constraints on every alternative. Discard loops and revalidate after any replacement.
3. **Measure service demand.** For link e, estimate the one-attempt failure probability q from recent ACKs and use the simulator's three-attempt limit. Under independent equal-probability attempts, expected attempts per admitted hop are 1 + q + q². Multiply by per-attempt service time. Sum this work across repeated uses of each shared RF channel and separately per optical transmitter. Track retries, queue age, competing traffic and optical blockage. Recheck the approximation with burst losses.
4. **Rank by timely delivery.** On development traces calibrate the probability of both receipt and arrival before the deadline, using only past observations, accumulated resource demand, service, queue backlog and path stability. Compare a simple airtime rule with a calibrated predictor. Include dropped packets as failures. Break ties by radio airtime, then original utility. Preserve the requested reliability floor and report predicted and simulated values separately.

### Decide how much time to spend

For a waiting packet let **slack = deadline − elapsed time − remaining forwarding reserve − installation reserve**. Estimate reserves from past data by load and service. Use conservative quantiles and test how well they cover future delays. Spend at most the smaller of positive slack and the remaining controller budget. Keep validating the incumbent while new candidates are examined.

If a fresh backup meets the requirements, switch when waiting for search is too risky. Otherwise try local repair, followed by wider search only if time permits. Stop on budget expiry and report whether a valid incumbent exists. If time is already exhausted, count the miss. Charge backup maintenance, telemetry and switching overhead.

**Timing example, illustrative only.** With a 20 ms deadline, 6 ms elapsed, 10 ms reserved for forwarding and 2 ms for installation, only 2 ms remains. Both measured median routing times exceed that budget. Preinstall urgent paths and measure the actual switch time. Count setup for packets that wait for it, once. Keep initial user review outside packet delay.

## 7. Is the extra computation worth it?

A [vehicular VLC/RF handover study](https://www.mdpi.com/1424-8220/24/13/4323) already considers waiting or switching after disruption. [Anytime constrained path planning](https://mers-papers.csail.mit.edu/Journal/2022/AIJ_SHong/AIJ_SHong.pdf) already studies improving a solution as computation continues. The open question for this project concerns the **measured value of extra search under a moving network and a binding service deadline**.

### A concrete rule to test

At installation or failure, compare the current feasible path with the expected outcome of one more search step. Learn the following two quantities from development traces for each action, load and observation age.

- **Cost.** Estimate an upper quantile of computation, signaling and installation time. Exclude actions outside the remaining budget. Account for waiting packets using their original arrival times.
- **Benefit.** Estimate the fraction of offered packets that will arrive on time if the action is taken, including those lost while the controller works. Test the improvement over dispatching the validated incumbent now. Use a conservative lower bound from independent calibration traces.

Begin with a lookup table over load, remaining time and observation age. Spend more time only when the estimated gain clears a predeclared margin. Use a deterministic feasible fallback in sparse or stale states. If the incumbent has failed, evaluate repair against a no-service outcome. Recheck the network version before installing a path. Test on unseen traces without access to future success.

### Isolate each source of improvement

| Controlled change | Hold fixed | Evidence to collect |
| --- | --- | --- |
| Direct parsing vs MiniLM on every valid request | Search, limits, class mix | WordPieces per request and per correct route, wrong-service rate and clarification burden |
| Graph reuse vs fresh graphs | Inputs and search order | Warm and cold time, memory and path agreement |
| Hop count vs airtime vs queue forecasting | Feasible path set, traffic and scheduling | Queue drops, retry losses, late receipts and geographic progress |
| Fixed vs adaptive search | Candidate generator, aggregate CPU and feedback bytes | Timely delivery, tail latency, failed repairs and stale switches |
| Combined vs either optimization alone | Same arriving requests and controller hardware | Interaction between reduced parsing work and switch delay under competing requests |

**Critical check.** The planner currently multiplies per-link survival against outage. [Packet simulation](../Routing_Study/PacketStudy/sim.cpp) separately models bit errors, retries and queues. A modeled 90% floor cannot establish 90% packet delivery. Plot observed versus predicted success by load, class and hop count. Compare the current floor and a calibrated alternative only for internal policy defaults. Never silently loosen a user constraint.

## 8. What recent routing work already covers

The comparison should isolate the effect of language processing, forwarding and network control. The papers below define the scope of the next experiments. Their published performance figures belong to different workloads.

### Forwarding baselines to implement or complete

| Research and scope | What is already established | Fair test in this project |
| --- | --- | --- |
| [GPSR-CB](https://doi.org/10.1016/j.adhoc.2025.103828) · FANET | Cross-layer selection with a multilevel UAV backbone | Add dynamic backbone maintenance, ACK feedback and power control. Charge their overhead. |
| [CLGR](https://doi.org/10.1007/s12083-024-01879-5) · FANET | AHP–TOPSIS ranks connectivity, link quality and progress | Use measured ETX, beacons and mobility-dependent recovery. Report failed delivery after expiry. |
| [DPCI-GPSR](https://doi.org/10.3390/electronics15102172) and [VANET-GPSR+](https://doi.org/10.3390/s26082525) · VANET | Directional neighbor capacity and heading-aware forwarding | Replace assumed headings with traces. Implement each policy's beacon and recovery behavior. Run a vehicle-only track. |
| [Traj-Q-GPSR](https://doi.org/10.3390/drones9070489) · UAV swarms | Trajectory-informed Q-learning | Compare a mobile UAV track. Disclose trajectory knowledge and include training and update costs. |
| [PTAR-DSDV](https://doi.org/10.1109/ACCESS.2026.3710875) · aerial networks | Predictive congestion avoidance using traffic forecasts and queues | Compare forecast-based routing against recent-queue and airtime rules. Charge sensing and inference. |
| [NWRCA*](https://arxiv.org/abs/2503.11037) · constrained search | Resource-constrained A* pathfinding | Use nonnegative budgets on identical graphs. Compare optimality on small instances, timeout and CPU on larger ones. |

### Closest challenges to novelty

- [ICRT](https://doi.org/10.1109/TVT.2026.3666952) already separates task control and service forwarding in heterogeneous FANETs. Compare how often each controller must recompute a route and how much signaling it needs after a change.
- [Hybrid RF/VLC emergency routing](https://www.mdpi.com/2673-4001/5/1/2) already combines optical and radio relays in congested traffic. Test dissemination on a shared emergency scenario. Report coverage by deadline separately from single-destination delivery.
- [Validated intent compilation](https://arxiv.org/abs/2604.07264) is a satellite-routing preprint with typed constraints and verification. Test exact meaning and verification cost on compatible requests. [Semantic routing for telecom intents](https://arxiv.org/abs/2610.24487) is a separate preprint relevant to request interpretation.

**Claim boundary.** Test whether a measured time budget changes the best repair decision in a moving hybrid network. An interface, a small model, intent separation or a queue term alone provides a weak novelty argument.

## 9. How to test the claim fairly

### Separate the comparisons

| Track | Common input | Primary outcome |
| --- | --- | --- |
| Language and planning | Independently written requests, same snapshots and feasibility checker | Correct full request and compliant first route divided by all valid requests |
| Forwarding | Same verified intents, endpoints, application load and radio opportunities | Timely offered-packet fraction, averaged equally over services and loads |
| Complete system | Same prompts, arrival times, channel histories and feedback delays | Fraction of valid requests with a correct plan and a first packet delivered by its stated deadline |
| Failure recovery | Same exogenous obstruction or motion event, same measurement age | Time to first timely delivery after the event, failed recoveries and control bytes |

For protocols without a language interface, give each the same frontend in the complete-system track. Give all methods known structured intents in the forwarding track. Report native policy performance and a separate common-constraint comparison. Include both local-information and global-controller groups. Charge discovery, feedback, installation, state transfer and backup maintenance. Keep AODV and DSDV as historical checks.

### Build independent trials

1. **Language.** Pilot with independent authors, then size the held-out sample from author-level variation. Start planning around 40 test authors × 25 valid requests across all services plus separate vague, conflicting, negated and impossible cases. Split by author, wording family and scenario before training. Have two people label service and constraints independently and resolve disagreements blind to the router.
2. **Reproduce the static study.** Replay original seeds first. The current static graph has 100 vehicles and three UAVs. Each run has one foreground flow, exponential background traffic at 10/35/60% nominal load, one shared RF server and one optical server per transmitter. Vary the background rate and buffer size independently. Audit coordinate discrepancies before deriving headings, propagation or distance bands.
3. **Add dynamic trials.** Couple [SUMO and OMNeT++ through Veins](https://veins.car2x.org/) for vehicle motion and radio interactions. Add documented UAV trajectories and separately validate optical line of sight, field of view, alignment, blockage duration and handover. Include urban intersections, highways and UAV relays. Repeat with concurrent flows, correlated losses, spatial reuse, stale reports and controller saturation.
4. **Prevent leakage.** Separate maps, days or synthetic mobility seeds across development and test. Pair methods on exogenous arrivals and link-time randomness. Let each policy induce its own queues. Keep future events hidden. Sample measured controller runtimes conditional on workload or run the controller in the loop. A late update cannot affect an earlier packet.

The [Computer Networks review of UAV–VANET integration](https://doi.org/10.1016/j.comnet.2024.110873), [ACM Computing Surveys review of UAV path planning](https://doi.org/10.1145/3560261) and [FANET routing review](https://link.springer.com/article/10.1007/s44227-026-00104-4) guide scenario selection. Distinguish UAV movement from packet forwarding.

## 10. Implementation order and decision rules

### Sequence of work

| Phase | Deliverable | Proposed decision gate |
| --- | --- | --- |
| 1 · Establish controls | Freeze current results. Implement guarded explicit parsing and request-local graph reuse behind separate switches. | At least 20% fewer tokens and 20% lower warm routing p95 on a fresh workload, with equivalent valid decisions for optimizations intended to preserve behavior. |
| 2 · Language quality | Collect development data and train the small classifiers. Freeze thresholds, labels and the outside-domain policy. | Aim above 90% correct first routes on independent valid requests. Require zero silent emergency defaults on the designated vague regression set. |
| 3 · Routing quality | Compare tuned AHP, direct, minimum hops, minimum airtime, queue-aware ranking and the original planner. | Check RF recovery and high-load Safety first. Reject any hard-constraint violation. Preserve video performance. |
| 4 · Time-limited repair | Compare no backup, backup only, fixed search time and adaptive repair with identical CPU and signaling limits. | Continue only if the adaptive choice improves timely delivery over simpler controls after overhead. |
| 5 · Independent evaluation | Run frozen code on unseen mobilities and authors. Publish configurations, seeds, anonymized inputs with permission, raw counters, charts and failures. | State exactly which comparisons pass the predeclared tests. Report losses and unresolved comparisons. |

These are engineering targets. No optimized packet-delivery result has been obtained yet. Use development pilots to predeclare a practical difference, power and sample size before opening the held-out results. A possible primary margin is **+2 percentage points** in macro on-time delivery with **at most 1 point** loss in PDR and each critical service. Justify the margins with application needs.

### Evidence for the manuscript

Use paired confidence intervals clustered by independent mobility trace or test author. Random channel seeds on one topology do not supply independent mobility samples. Compare each eligible method with multiplicity control such as Holm at 5%. Require positive adjusted evidence and the prespecified effect size for every named superiority claim. For a claim of sustained accuracy above 90%, require the lower 95% confidence bound to exceed 90%. Report conditional success and coverage as well as all-request results.

Plot per-service deadline delivery against load, PDR, delay distributions, goodput, RF airtime, queue/retry losses, recovery and control bytes. Add risk versus coverage, encoder tokens versus correct routes, latency percentiles, cache hits, and accuracy versus CPU budget. Show paired differences with intervals. Keep paper-derived adaptations visibly labeled until complete protocol behavior is verified.

[Wireless real-time scheduling at INFOCOM](https://doi.org/10.1109/INFOCOM41043.2020.9155504), [latency-constrained FANET routing at GLOBECOM](https://ieeexplore.ieee.org/document/10437037/) and a [multi-hop scheduling preprint](https://arxiv.org/abs/2604.17493) motivate controlling interference, power and scheduling when attributing gains to a routing policy.

## 11. Reproduce the diagnostics

Use the [repository setup](../README.md#quick-start) with 64-bit Python 3.12. Activate the environment and run commands from the repository root. The current packet counters are already included. The profile also requires the pinned local encoder.

### Verify the saved evidence

```sh
python -m pip install -r requirements.txt
python tools/diagnose_deadlines.py --figure deadline-diagnostic.png
```

[diagnose_deadlines.py](../tools/diagnose_deadlines.py) joins the [routing schedule](../Routing_Study/PacketStudy/routing_schedule.csv) to the [discrete-event counters](../Routing_Study/PacketStudy/sim_counts.csv). It checks seed counts, packet conservation and the published workload totals before comparing paths. It excludes the separate video example. The plot groups the Proposed Framework's RF routes by observed hop count. The paired table uses only cases where both methods returned a route.

To rebuild the packet results from saved routes, install the C++ compiler described in the [reproduction guide](../README.md#reproduce-the-experiments) and run `python reproduce.py replay`. To regenerate the language study, planning decisions and packet experiments, fetch the encoder and run `python reproduce.py all`.

### Time the interface functions in isolation

```sh
python Manuscript_Router/fetch_model.py
python tools/profile_routing.py --repeats 3 --output local-profile.json
```

[profile_routing.py](../tools/profile_routing.py) uses the original 400 valid texts and the local tokenizer. Its instrumentation runs in a separate process. It alternates variant order and shuffles inputs with seeds 2027–2029. The first language experiment uses the current rules-only branch when exactly one distinct service name occurs. The second adds an empty embedding cache at the start of each pass. Routing comparisons reuse the original parsed plan on both sides, isolating the effect of graph reuse. [Reference measurements and request IDs](profile.json)

The script checks returned decisions against the current implementation, which can itself make mistakes. It does not certify generalization, new packet performance or the safety of turning shortcuts on by default. Run with normal Python assertions enabled. Timing will vary by machine and background load.

### First implementation experiment

Keep the current router as a reference and enable only request-local graph reuse. First replay the full suite with a block, a required relay, strict limits and two interleaved sessions. Next run direct, minimum-hop and minimum-airtime routing with matched gates on the original high-load Safety and RF-only cases. Check the gap against DPCI-GPSR and tuned AHP before adding a learned queue predictor.

**Release rule.** Keep proposal results separate from the public [explorer](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/) until a new simulation has been run, audited and archived.
