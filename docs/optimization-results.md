# Faster routing with fewer encoder tokens

**Proposed Framework · Implementation and packet simulation · 1 January 2027**

> The optimized hybrid policy delivered **97.61%** of offered packets by their deadline, up from **88.09%**. In the RF-only test it reached **58.05%** and remained behind DPCI-GPSR at **77.54%**. The strongest simple alternative was minimum airtime.

### Main results

| Experiment | Previous | Optimized | Change |
| --- | ---: | ---: | ---: |
| Correct first route across 400 prompts | 78.75% | 91.75% | +13.00 points |
| Encoder input tokens, warm | 6,628 | 880 | −86.72% |
| Calls to MiniLM | 400 | 152 | −62.00% |
| Median warm route execution | 489.77 ms | 43.48 ms | −91.12% |
| Hybrid delivery, known service | 94.39% | 97.64% | +3.25 points |
| Hybrid on-time delivery | 88.09% | 97.61% | +9.52 points |
| Hybrid mean delay of receipts | 10.71 ms | 2.50 ms | −76.69% |
| Hybrid delivered goodput | 2.80 Mb/s | 2.92 Mb/s | +0.12 Mb/s |
| RF-only on-time delivery | 56.19% | 58.05% | +1.86 points |

### What changed

The interface checks explicit service names and clear keywords locally. MiniLM handles indirect descriptions. The original per-service neural reliability gates remain in place. The planner estimates transmission time including retries, accounts for repeated use of the shared RF channel, and checks every returned path against the requested limits. A separate experiment evaluates immediate switching and repair after optical failure.

### How to interpret the evidence

The previous packet engine was recompiled and the original study replayed. All 5,341 distinct earlier jobs selected for the combined comparison reproduced their archived counters across all 20 seeds. The original and optimized routes faced the same exogenous traffic and channel seeds. There is one fixed network snapshot, with 100 vehicles and three UAVs.

The results support a gain over the previous hybrid framework. They leave the added value of the deadline penalty over minimum airtime unresolved. The 400 constructed requests were available during development. Independent users and additional moving network topologies remain necessary for a general claim.

[Interactive comparison](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/optimized.html) · [Code, sources and reproduction steps](../Routing_Study/Optimized/README.md) · [Raw tables](../Routing_Study/Optimized/results/summary.csv)

## 1. Prompt interpretation and execution

### Where the improvement came from

| Outcome | Previous | Optimized |
| --- | ---: | ---: |
| Exact interpretation of valid requests | 324 / 400 | 376 / 400 |
| Correct routes for named classes | 77 / 80 | 78 / 80 |
| Correct routes for keywords | 155 / 160 | 155 / 160 |
| Correct routes for indirect descriptions | 83 / 160 | 134 / 160 |
| Vague requests routed without clarification | 25 / 50 | 0 / 50 |
| Impossible requests with a route | 0 / 50 | 0 / 50 |

The new interpreter preserves endpoints, required relay, medium, numerical comparisons and units before selecting the service. It uses an expanded reference bank with the same MiniLM weights. Of the 33 valid requests that did not complete, 24 required clarification and nine reached a search limit. No wrong class was accepted on these 400 valid inputs.

**Uncertainty.** The optimized first-attempt score was 91.75%. Resampling the 100 description families in 5,000 bootstrap draws gave a descriptive 95% interval of approximately 86.5–96.0%. Its lower limit falls below 90%. The points are encouraging, but sustained performance above 90% on unseen authors has yet to be established.

### Controller time and packet time

| CPU timing | Previous | Optimized |
| --- | ---: | ---: |
| Median interpretation | 28.28 ms | 0.75 ms |
| 95th percentile interpretation | 33.36 ms | 24.51 ms |
| Median route execution | 489.77 ms | 43.48 ms |
| 95th percentile route execution | 3,033.00 ms | 554.83 ms |

The controller test alternated planners over the same 48 selected structured requests, repeated three times. Both returned 138 routes in 144 executions. These wall times were measured under shared CPU load. They exclude startup, HTTP and user review. They should be compared within this run. The 10 ms Safety deadline still requires preinstalled paths.

### Prompt-to-packet simulation

Each method faced 3 million packets across 400 requests and 20 seeds. A wrong interpretation, unresolved request or missing route contributed zero successful packets. With installation completed before packet generation, the on-time fraction rose from **68.23% to 91.31%**. Delivery rose from 76.00% to 92.94%. First-packet deadline success rose from 77.47% to 91.66%.

[Prompt outcomes](../Routing_Study/Optimized/results/prompts.csv) · [Timing samples](../Routing_Study/Optimized/results/timing.csv) · [Experiment definitions](../Routing_Study/Optimized/README.md)

## 2. Hybrid packet delivery

![Hybrid methods compared across three measures](../Routing_Study/Optimized/results/Hybrid.png)

**Workload.** 40 endpoint pairs × 4 services × 3 loads × 20 seeds. Each method received 3.6 million offered packets. The primary comparison uses known services. This separates forwarding quality from interpretation failures.

### Why performance improved

| Outcome | Previous | Optimized |
| --- | ---: | ---: |
| Cases with a compliant route | 468 / 480 | 472 / 480 |
| Packets without a selected path | 120,000 | 70,000 |
| Full-queue drops | 81,432 | 14,902 |
| Retry-limit drops | 430 | 8 |
| Delivered after deadline | 226,809 | 1,030 |

The optimized policy selected routes that required less shared channel work. The largest change was in late deliveries. Queue losses and cases without a route also fell. All 472 selected routes passed the service limits and the modeled 90% delivery floor. Six cases were infeasible on the gated graph and two searches exhausted their budgets.

The simpler minimum-airtime control reached 97.59% on time with 2.56 ms mean delay. The observed advantage of the full policy over this control is small. Earlier weight sweeps are included as exploratory comparisons because they used different routing constraints.

[Service results](../Routing_Study/Optimized/results/service.csv) · [Validated route counts](../Routing_Study/Optimized/results/compliance.csv)

## 3. What happens under heavy traffic

![On-time delivery by congestion and service](../Routing_Study/Optimized/results/services.png)

| High load | Deadline | Previous | Optimized | Minimum airtime |
| --- | ---: | ---: | ---: | ---: |
| Safety | 10 ms | 60.50% | 99.52% | 99.58% |
| Emergency | 20 ms | 66.36% | 100.00% | 100.00% |
| Telemetry | 100 ms | 77.27% | 97.10% | 97.06% |
| Infotainment | 200 ms | 93.01% | 95.75% | 95.71% |

Values are rounded to two decimals. Across all three loads, one of the 600,000 optimized Emergency packets arrived late. The RF-first unicast control achieved 98.89% on time across those loads.

**Paired evidence.** Giving equal weight to each service and congestion cell, the optimized policy reached 98.06% versus 85.24% previously. The gain was 12.82 percentage points, with a descriptive 95% interval of 7.59 to 18.74 points. Against minimum airtime the corresponding difference was only 0.008 points with an interval from −0.035 to +0.050.

Intervals use 5,000 endpoint-pair bootstrap draws, preserving service, load and seed groups. They are exploratory and conditional on this network. The evidence supports airtime accounting as a useful change. It does not isolate an additional reliable gain from the more complex penalty.

[Paired differences](../Routing_Study/Optimized/results/paired.csv) · [Optimization plan](optimization-plan.md)

## 4. RF-only performance and limits

![RF-only methods compared across three measures](../Routing_Study/Optimized/results/RF.png)

Each method faced 6.75 million packets across 75 vehicle pairs, four services, three loads and 20 seeds. The constrained policy and minimum-airtime control produced the same aggregate outcomes. DPCI-GPSR led on pooled on-time delivery. Its delay was 21.48 ms versus 46.17 ms for the optimized constrained policy.

### Why the comparison needs two views

| Policy | On time | Routes passing class limits and 90% modeled floor |
| --- | ---: | ---: |
| Optimized | 58.05% | 900 / 900 |
| Previous | 56.19% | 900 / 900 |
| Optimized with optional floor off | 74.13% | 349 / 900 |
| DPCI-GPSR | 77.54% | 227 / 900 |
| GPSR-CB | 75.34% | 236 / 900 |
| CLGR AHP–TOPSIS | 74.94% | 226 / 900 |

The model-based floor uses link outages and omits the shared queue. Passing it does not guarantee simulated delivery. Disabling only the default floor in a separate sensitivity experiment increased delivery from 72.39% to 80.29%. DPCI-GPSR reached 83.12%. An explicit user limit should stay in force.

**Next experiment.** Evaluate a queue-calibrated reliability estimate on independent traces and compare constrained variants of geographic methods. Distinguish a strict service contract from best-effort forwarding.

## 5. What happens when an optical link fails

The first optical link was blocked before a burst on all 469 eligible optimized routes. The recovery experiment used 20 paired seeds per case. Packet time included measured recovery time and an assumed 0.25 ms installation cost. A standby was prepared specifically for the tested failure.

| Recovery strategy | First packet on time | All packets on time | Mean delay |
| --- | ---: | ---: | ---: |
| Same-hop RF substitution | 75.61% | 60.42% | 8.63 ms |
| Local one-relay repair | 95.39% | 95.84% | 6.84 ms |
| Fresh route search | 84.49% | 99.32% | 2.99 ms |
| Standby only | 98.64% | 98.66% | 2.80 ms |
| Adaptive, fresh standby | 99.06% | 99.05% | 3.00 ms |
| Adaptive, expired standby | 93.59% | 91.98% | 6.44 ms |

The fresh adaptive controller used 467 backups and two RF substitutions. With the backup age set to 100 ms against a 50 ms expiry, it used 362 substitutions and 90 local repairs. Seventeen cases ran out of budget. Median backup preparation took 38.44 ms before the burst. Periodic signaling and maintenance traffic were outside this experiment.

**Trade-off.** Having a fresh backup helped the first packet most. Full search achieved the highest on-time fraction across the entire burst. These results motivate a follow-up that starts on a standby and improves the route while forwarding.

### Scope of the protocol comparison

The packet studies reran local adaptations of GPSR-CB, CLGR, DPCI-GPSR, VANET-GPSR+ and NWRCA*. Additional controls isolate service-specific cost, queue bottleneck, directional learning, RF-first relay selection and optical switching. They do not reproduce ICRT, PTAR-DSDV, Traj-Q-GPSR or complete emergency and handover protocols. A synthetic SUMO heading overlay provides direction for the learning control. Links remain fixed during each packet burst.

The data support a scoped claim about this hybrid simulator. A broader claim would need independently authored prompts, changing radio and optical channels, matched protocol implementations and control overhead.

[Sources and implementation boundaries](../Routing_Study/Optimized/README.md) · [Recovery records](../Routing_Study/Optimized/results/failures.csv) · [Expired backups](../Routing_Study/Optimized/results/stale.csv)
