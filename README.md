[![Sky Relay — a drone sends a light pulse to a car speeding through the city](docs/chase.svg)](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/)

# Intent-aware routing for hybrid RF/VLC vehicle and UAV networks

**[▶ Play Sky Relay](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/)** · [Run locally](#quick-start) · [Reproduce experiments](#reproduce-the-experiments) · [Results](#reference-results) · [Report](docs/packet-study.pdf) · [Optimization plan](docs/optimization-plan.md) · [PDF](docs/optimization-plan.pdf)

### Getting started with the notebooks

[Team setup and code map](START_HERE.md) · [Current controller](notebooks/03_proposed_framework.ipynb) · [Earlier manuscript](notebooks/02_hybrid_routing_framework.ipynb) · [Data generation](notebooks/01_tihan_extended_dataset_generation.ipynb)

[Search all 239 files in the team ZIP](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/team-files.html) · [Download the file guide (PDF)](docs/team-files.pdf). The guide covers the team edition at `c9a48ea`. It distinguishes public source files from bundled weights, archived notebooks and offline previews.

### New optimization study

[Latest comparison plots · notebook 04](notebooks/04_latest_comparison_plots.ipynb) displays the seven saved figures in one place. See [notebook setup](START_HERE.md#notebook-map) for the optional PDF viewer dependency.

**[Interactive results](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/optimized.html)** · [Framework, formulas and results (PDF)](docs/framework-report.pdf) · [Six-page overview](docs/optimization-results.pdf) · [Run the simulations](Routing_Study/Optimized/README.md) · [Results and code](Routing_Study/Optimized/)

On the 400 constructed requests, the optimized app completed 367 first routes versus 315 previously. On the fixed hybrid network with known service classes, on-time delivery rose from 88.09% to 97.61%. Minimum airtime reached 97.59%. In the separate RF-only study the optimized policy reached 58.05%, behind the DPCI-GPSR adaptation at 77.54%. The study documents the limits of the protocol adaptations and the additional mechanism controls.

The local interface starts in **Optimized** mode. Select **Previous** for the original demonstration and results below. Clear service names and keywords can bypass MiniLM in optimized mode. The interface displays planning estimates. The interactive study displays simulated packet outcomes.

> “Stream video from V64 to V85 via U2 in high congestion.”

The router turns that sentence into a path through cars and a drone. MiniLM identifies the service, rules extract the constraints, and a search chooses radio (RF) or visible light (VLC) for each hop. The packet simulator then tests what gets through.

### Can blocking a link improve delivery?

The planner estimates **92.83%** delivery for two routes. One takes ten hops. Blocking the optical link from U2 to V83 forces an eight-hop detour. [Pick a winner in the explorer](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#challenge) or reveal the outcome here.

<details>
<summary><b>Reveal the packet counts</b></summary>

The detour delivered **1,763 more packets**. Of 15,000 packets per route, 11,491 arrived on the detour and 9,728 on the ten-hop path. Full queues dropped 3,507 packets on the detour and 5,247 on the ten-hop route. This result describes one simulated video request.

[Find a queue drop in the trace](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#packets) · [Inspect the counters](Routing_Study/Video/sim_counts.csv)

</details>

The replay cycles through the original path, the 90% estimated delivery requirement and the detour. Animation speed shows hop order only.

[![Replay three RF and VLC routes through UAV U2](docs/routes.gif)](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#replay)

## Explore the experiments

Select a preview to open the interactive chart. The explorer uses saved results and runs in a browser without installing Python.

<p align="center">
  <a href="https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#compare"><img align="top" width="48%" src="docs/compare.png" alt="Compare hybrid and RF-only packet outcomes"></a>
  <a href="https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#pairs"><img align="top" width="48%" src="docs/pairs.png" alt="Inspect deadline delivery for 40 vehicle pairs"></a>
</p>

- [Compare protocols ↗](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#compare) by load, service or distance. Select a method to inspect losses and transmission attempts.
- [Inspect 40 vehicle pairs ↗](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#pairs) and select a square to see the route, link technologies and missed deadlines.

<p align="center">
  <a href="https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#sweep"><img align="top" width="48%" src="docs/sweep.png" alt="Weight and blockage sensitivity curves"></a>
  <a href="https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#language"><img align="top" width="48%" src="docs/language.png" alt="Intent confusion matrix and a prompt example"></a>
</p>

- [Change routing weights ↗](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#sweep) with the slider or test different optical blockage thresholds.
- [Explore 400 MiniLM prompts ↗](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/#language) by classifier and wording. Open a matrix cell to read individual prompts.

<details>
<summary><b>See the natural-language router and workflow</b></summary>

The local browser app uses a fixed network of 100 vehicles and three UAVs. Try **“Stream video from V64 to V85 via U2 in high congestion.”** Review the detected service and limits before confirming the route.

[![Request review screen](docs/review-card.png)](docs/reviewed.png)

[Workflow diagram](docs/flowchart.png) · [Route output](docs/result.png) · [After optical blockage](docs/blocked.png) · [Comparison code](Routing_Study/PacketStudy/baselines.py)

</details>

<details>
<summary><b>Run the explorer offline or update the charts</b></summary>

Open [docs/index.html](docs/index.html) in a browser from a local clone. The explorer reads [study.js](docs/study.js), a compact bundle of the repository's simulation and prompt records. After updating the source CSVs or event schedules, regenerate the bundle from the repository root.

```sh
python tools/build_explorer.py
python tools/build_explorer.py --check
```

To refresh the rounded chart cards and replay, install [FFmpeg](https://ffmpeg.org/) on PATH, then run `python -m pip install playwright`, `python -m playwright install chromium` and `python tools/render_previews.py`. The script also uses [Gifsicle](https://www.lcdf.org/gifsicle/) when available on PATH to compress the transparent GIF. Commit the regenerated files with their source changes. GitHub Pages publishes the `docs/` folder from the main branch.

[The animated cover](docs/chase.svg) runs entirely in SVG and CSS. It respects reduced motion. Use **Cover art** in the explorer to show the [still illustration](docs/sky-relay.webp). Neither cover encodes timing or measurements.

The challenge compares received counts for the two constrained video cases in `study.videos`. **Find next queue drop** cycles through the selected route’s single-seed trace. If the paths change, update the question, estimates and counts in this README and [the explorer](docs/index.html).

</details>

## Quick start

Use 64-bit Python 3.12. Run these commands from a terminal. The Python environment, app and reference data are local. The first setup downloads packages and about 91 MB of model files. No API key is needed.

```sh
git clone https://github.com/Mohit-Kumar-Thakur/intent-aware-hybrid-rf-vlc-routing.git
cd intent-aware-hybrid-rf-vlc-routing
python -m venv .venv
```

Activate the environment with the command for your shell.

| Shell | Command |
|---|---|
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `.venv\Scripts\activate.bat` |
| Linux or macOS | `source .venv/bin/activate` |

Use `py -3.12` or `python3.12` in place of the initial `python` if necessary. From the repository root, run

```sh
python -m pip install -r requirements.txt
python Manuscript_Router/fetch_model.py
python Manuscript_Router/server.py
```

Open [localhost on port 8765](http://127.0.0.1:8765/). Use **Review request** to check the inferred class and limits, then **Find route**. The first inference loads MiniLM. Use **Save result** to export a JSON record. Press Ctrl+C in the terminal to stop the server.

On Windows the optional [Setup.cmd](Manuscript_Router/Setup.cmd) creates an app-only environment and launches the interface. [Launch.cmd](Manuscript_Router/Launch.cmd) opens it on later visits. Use the root installation above for all experiments.

### Try the video case

1. Choose **Previous** and run the default video request with the 90% delivery checkbox clear. The manuscript policy returns V64 → U2 → V90 → V79 → V89 → V85.
2. Enable **Require PDR ≥ 90%**, review and search again. The original route misses the estimated delivery floor. The constrained search returns ten hops, using RF to U2 and VLC for the remaining hops.
3. Choose **Block U2 → V83**. The engine starts again at V64 and returns an eight-hop path through U2 and V41. [See the rerouting screen](docs/blocked.png).

For a saved result, replace the last argument in `python Manuscript_Router/replay.py Manuscript_Router/demo_result.json` with the path to the JSON export. Replay checks the route, link records, constraints and metrics against the local snapshot.

## Reproduce the experiments

Use the activated environment and the repository root. Packet simulations require a C++14 compiler on PATH. The default is `g++`. Set `CXX` to an alternative compiler executable if needed. The reference toolchain was Windows, Python 3.12 and MinGW GCC 6.3.0. Random draws can differ across C++ standard libraries.

| Command | What runs |
|---|---|
| `python reproduce.py check` | Test seven routes, validation failures, held-out MLP counts, semantic inference, mixed interfaces, optical blockage and replay. |
| `python reproduce.py plots` | Audit stored packet counters, analyze saved prompt results and rebuild 12 benchmark and 15 simulation figures. No compiler or MiniLM download required. |
| `python reproduce.py replay` | Compile the simulator, run four controlled cases, replay both packet studies, compare counters and regenerate figures. |
| `python reproduce.py all` | Regenerate prompts, score MiniLM and rules, solve routes, rebuild protocol comparisons, run packet experiments and export plots with the included MLP checkpoint. |
| `python reproduce.py train` | Train three structured intent MLPs and twelve link reliability MLPs from the six supplied data files. |
| `python reproduce.py all --retrain` | Train first, then run the entire comparison with the rebuilt checkpoint. |

Each command prints a fresh `runs/<task>-<id>/` directory. Follow the same relative paths as the reference files below inside that directory. The scripts write candidate results there and preserve the checked-in reference files. The training output is `Manuscript_Router/models/rebuilt.joblib` and `validation.json`. Allow extra time for training and route enumeration. The runner verifies input hashes, packet accounting and the detailed trace. It reports whether the counters match the reference after line-ending normalization.

For a minimal packet replay, copy [sim.cpp](Routing_Study/PacketStudy/sim.cpp) and [events.in](Routing_Study/PacketStudy/events.in) into an empty folder, compile with `g++ -O3 -std=c++14 sim.cpp -o packet` and run `./packet` or `.\packet.exe` in that folder. This writes `sim_counts.csv` and `trace.csv` using only the C++ standard library.

## Where the router spends time

[Read the research plan](docs/optimization-plan.md) or [download the PDF](docs/optimization-plan.pdf). In an isolated test, skipping MiniLM for explicit service names saved 20.8% of encoder tokens on 400 constructed requests. Reusing destination graphs within a request cut p95 routing time from 902 to 686 ms on 48 sampled requests. These experiments leave the live routing policy unchanged.

| Run after [setup](#quick-start) | Output |
| --- | --- |
| `python tools/profile_routing.py --output local-profile.json` | Measure language and routing separately. Compare with the [reference run](docs/profile.json). |
| `python tools/diagnose_deadlines.py --figure deadline-diagnostic.png` | Check the saved packet counters and reproduce the [deadline chart](docs/deadline-diagnostic.png). |

To export the plan after editing the Markdown, install `markdown-it-py` and `playwright`, run `python -m playwright install chromium` and then `python tools/render_plan.py`. Use `--channel chrome` to print with an installed Chrome browser.

## Reference results

These are the original experiments. See the [optimized study](Routing_Study/Optimized/README.md) for the new comparison.

### Language and routing

The benchmark contains 100 constructed service descriptions in four prompt formats and 100 extra challenges. Authors knew the parsing rules. These results measure performance on the supplied examples. [Prompts](Routing_Study/Benchmark/prompts.csv) · [Counts and intervals](Routing_Study/Benchmark/performance.csv) · [Per-request outcomes](Routing_Study/Benchmark/per_request.csv) · [Failure cases](Routing_Study/Benchmark/failures.csv)

| Task | Correct / 400 | Rate |
|---|---:|---:|
| Nearest class from MiniLM, forced choice | 363 | 90.75% |
| Exact fields with MiniLM and rules | 324 | 81.00% |
| Complete request with rules alone | 233 | 58.25% |
| Complete request with MiniLM and rules | 315 | 78.75% |
| Original policy with known fields | 245 | 61.25% |
| Extended routing with known fields | 390 | 97.50% |

A complete request requires correct interpretation and a compliant route on the first attempt. The language benchmark counted 75 deferrals among the 85 failed service requests. Of 50 vague requests, 25 were misclassified as emergencies. All 50 impossible requests were rejected. On 162 successful reference routes with optical links, removing the first VLC hop produced 160 compliant recomputations from the source.

### Simulated packets

The hybrid study supplies known traffic classes and uses 40 endpoint pairs × 4 services × 3 loads × 20 seeds. Each method receives 3.6 million packets. Packet delivery ratio (PDR) counts eventual arrivals. On-time delivery uses all offered packets and class deadlines of 10, 20, 200 and 100 ms for Safety, Emergency, Infotainment and Telemetry. Delay covers delivered packets. Goodput counts payload received in the one-second injection window. [Hybrid counters](Routing_Study/PacketStudy/main_summary.csv) · [RF-only counters](Routing_Study/PacketStudy/rf_summary.csv)

| Hybrid method | PDR | On time | Delay (ms) | Goodput (Mbps) |
|---|---:|---:|---:|---:|
| GPSR-CB | 84.41% | 82.74% | 9.03 | 2.51 |
| CLGR (AHP–TOPSIS) | 85.69% | 83.56% | 9.94 | 2.54 |
| AHP only | 90.27% | 88.93% | 6.11 | 2.69 |
| ML only | 87.41% | 85.53% | 10.55 | 2.59 |
| Proposed Framework | 94.39% | 88.09% | 10.71 | 2.80 |

The RF-only workload tests 900 vehicle requests on a common filtered graph. PDR was 71.69% for the Proposed Framework, 81.60% for GPSR-CB, 81.69% for CLGR, 83.12% for DPCI-GPSR, 82.16–82.29% for the two VANET-GPSR+ heading assumptions and 71.45% for NWRCA*. The experiment uses local static adaptations of the published algorithms. The implementation omits mobility, live neighbor updates, control traffic and radio interference. See the [assumptions, papers and protocol differences](Routing_Study/PacketStudy/README.md).

**The app displays planning estimates.** In the video example the ten-hop and eight-hop paths each showed 92.83% estimated delivery. The simulator delivered 9,728 and 11,491 of 15,000 packets respectively (64.85% and 76.61%). Full queues accounted for most losses. [Video preparation](Routing_Study/Video/prepare.py) · [Video counters](Routing_Study/Video/sim_counts.csv)

## How it works

1. [MiniLM](Manuscript_Router/local_model.py) matches an English request against eight descriptions per class. [Parsing rules](Manuscript_Router/language.py) extract endpoints, one optional UAV waypoint and [service constraints](Manuscript_Router/constraints.py). The user reviews the interpretation.
2. The confirmed class and congestion level select one of twelve MLP gates. A score of at least 0.5 and a class-specific optical blockage check determine which links qualify. The original structured Stage 1 model is evaluated offline.
3. [Routing policies](Manuscript_Router/paper.py) use a low-delay shortcut or analytic hierarchy process (AHP) weights and Dijkstra search. The [engine](Manuscript_Router/engine.py) checks all requirements and can retry with bounded path search. Reaching its search limit leaves feasibility unresolved.
4. [Benchmark](Routing_Study/Benchmark/README.md) compares the language and routing pipelines. [Protocol code](Routing_Study/Benchmark/protocols.py) implements the matched RF controls. [Hybrid baselines](Routing_Study/PacketStudy/baselines.py) and [RF matching](Routing_Study/PacketStudy/matched.py) feed the [event schedule](Routing_Study/PacketStudy/schedule.py). The simulator models finite queues, background traffic, sampled errors and two retries per hop. [Measurement](Routing_Study/PacketStudy/measure.py) and [plotting](Routing_Study/PacketStudy/plots.py) use the resulting counters.

### Earlier structured routing pilot

The [pilot](Routing_Study/Pilot) contains 240 unrestricted requests and 120 requests via U2, each evaluated with four policies. These use planning estimates. Run `python Routing_Study/Pilot/audit.py` from the repository root to verify the 1,440 archived rows. For a new pilot in a separate checkout, run `python Routing_Study/Pilot/paired_pilot.py` followed by `python Routing_Study/Pilot/via_u2.py`. These scripts replace their local CSVs.

## Data, models and licensing

- Project code uses the [MIT license](LICENSE). The six [generated files](Manuscript_Router/data) retain the original [CC BY 4.0 notice](LICENSE-DATA). See the [data dictionary](docs/DATA_DICTIONARY.md). Credit the authors listed in the license and cite the [TIHAN C-V2X source](https://doi.org/10.21227/f2kd-9g03) when using the calibration.
- [Notebooks 01 and 02](notebooks) document the earlier pipeline, including AODV and DSDV. Outputs were cleared and file lookup was adapted. To explore them, install `jupyterlab` in the environment and run `jupyter lab notebooks`. Notebook 01 needs a separately obtained `FinalV2V_Dataset.csv` in that folder. Its historical propagation fit differs from the frozen calibration. It writes to `generated_datasets/`. The current experiments use the included graph and fitted parameters. Notebook 02 skips its optional raw-data plot when the field file is absent. Its final 200-trial sweep is opt-in. Notebook 03 imports the current app and checks a published example against the packet counters.
- The included [MLP checkpoint](Manuscript_Router/models) was reconstructed from the archived training procedure. Only load joblib files from a trusted source. [Training](Manuscript_Router/fit.py) and [validation](Manuscript_Router/models/validation.json) include shared holdout checks. The graph is static and all congestion levels use related links.
- The sentence encoder is [all-MiniLM-L6-v2 at revision c9745ed](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf). Setup verifies the [download hashes](Manuscript_Router/models/encoder.json) and stores the files locally. See the [Apache 2.0 license](LICENSE-MiniLM). On an offline machine, copy the verified `Manuscript_Router/models/all-MiniLM-L6-v2/` directory from a prepared install.

