# Start here | Proposed Framework

This folder contains the natural-language routing app, earlier manuscript code, the optimized controller and the simulator. Extract the **entire** folder before opening anything. Use a short writable path such as `D:\Routing`. Keep the subfolders together.

[Search the team ZIP file guide](https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/team-files.html) or [read the PDF](docs/team-files.pdf). The guide describes revision `c9a48ea` and identifies the extra files in the team edition. For a new request, start with notebook 03. For the earlier manuscript, run notebook 02 from the notebooks folder.

## First ten minutes

1. **Understand the work.** Open [the illustrated report](docs/framework-report.pdf). Pages 2–3 show the workflow and interface. Pages 4–7 explain the formulas and worked route. Pages 8–13 cover the packet results and limits.
2. **Explore without installing software.** Open [the optimized explorer](docs/optimized.html) in a web browser. It reads local JavaScript files. Compare Hybrid, RF, Requests and Recovery. [The original explorer](docs/index.html) shows the earlier experiments.
3. **Run the updated controller.** Follow the setup below and open [notebook 03](notebooks/03_proposed_framework.ipynb). Run all cells before changing the example. It uses the same application code as the browser, with no hosted inference or API key.
4. **Trace the earlier work.** Open [notebook 02](notebooks/02_hybrid_routing_framework.ipynb) in its own fresh kernel. It uses the supplied congestion data. It can take a long time because it trains models and runs many routing comparisons.

## Windows setup

Use 64-bit Python 3.12. For the browser alone, double-click [Setup.cmd](Manuscript_Router/Setup.cmd) once and [Launch.cmd](Manuscript_Router/Launch.cmd) on later visits. For notebooks and the full experiment environment, double-click [Start_Jupyter.cmd](Start_Jupyter.cmd) in this top folder instead. It installs the pinned packages in a project-local environment and verifies the encoder files. On later visits it reuses the environment. Use a short folder path to avoid Windows path length limits.

## Manual setup on Windows, Linux or macOS

Start a terminal in this folder. Use `py -3.12` on Windows or `python3.12` if needed for the first command.

```sh
python -m venv .venv
```

Activate with `.venv\Scripts\activate.bat` in Windows Command Prompt, `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in a Unix shell. Then run

```sh
python -m pip install -r requirements-notebooks.txt
python Manuscript_Router/fetch_model.py
python -m jupyter lab
```

First-time package installation needs internet access. If the pinned MiniLM files are already included, the model verifier checks their hashes locally. A source-only download fetches approximately 91 MB once. The model runs locally after installation. Keep the project in a trusted location because the application loads a serialized model.

For the web interface, stop Jupyter or open another terminal with the same activated environment. Run `python Manuscript_Router/server.py` and visit [the local app](http://127.0.0.1:8765/). Select **Optimized**, enter a request, review the interpretation, then select **Find route**. Stop the server with Ctrl+C.

> I need an alert about a child running into the street sent from V88 to V2 via U2 with at least 90% packet delivery, traffic is low.

For the frozen inputs, expect Safety and the sequence **V88 → V66 → U2 → V2** using VLC, RF and RF. The app estimates 5.20 ms delay and 94.57% outage survival. The simulator recorded a 2.54 ms mean and 5,000 timely receipts in 20 seeds. The two measurements answer different questions.

## Notebook map

| Notebook | Purpose | Dependencies and scope |
|---|---|---|
| [01 · Dataset generation](notebooks/01_tihan_extended_dataset_generation.ipynb) | Historical TiHAN extension and link generation | Optional. Obtain the separately distributed [TiHAN-V2X measurements](https://doi.org/10.21227/f2kd-9g03) and place `FinalV2V_Dataset.csv` next to notebook 01. Its older calibration differs. Keep generated files separate. |
| [02 · Earlier manuscript](notebooks/02_hybrid_routing_framework.ipynb) | Structured intent classifier, per-service link gates, AHP, AODV, DSDV, ablations and figures | Uses the six shipped inputs. The raw-data coverage plot is optional. The last cell includes the original 200-trial plotting variant for the four weight sweeps, disabled by default. |
| [03 · Current framework](notebooks/03_proposed_framework.ipynb) | Run a prompt, verify previous and current paths, block one link, and audit measured packet outcomes | Uses the rebuilt checkpoint, MiniLM and recorded counters. Does not overwrite the benchmark. |
| [04 · Latest comparison plots](notebooks/04_latest_comparison_plots.ipynb) | View the seven saved hybrid, RF, service, paired, optical and language figures | Install `python -m pip install pymupdf==1.27.2` in your notebook environment for the PDF panels, then run all cells. No simulation or training is required. |

Notebook 04 was added after the original team ZIP. To use it with that edition, place the notebook in the extracted `notebooks/` folder. The [saved figures](Routing_Study/Optimized/results/) are already included.

Cell positions in notebook 02 count Markdown cells. Start with 12 for intent training, 15 for link gates, 28 for requested-service routing, 87 for the joint check and 117 for the optional sweep. The previous app mode uses a MiniLM front end over the earlier controller. The original manuscript classifier was trained on structured features. The original serialized checkpoint was unavailable, so both app modes use the frozen reconstruction.

## Where the implementation lives

| Task | Files to read |
|---|---|
| Browser and local API | [index.html](Manuscript_Router/index.html), [server.py](Manuscript_Router/server.py) |
| Service parsing and limits | [language.py](Manuscript_Router/language.py), [constraints.py](Manuscript_Router/constraints.py), [selective.py](Manuscript_Router/selective.py), [local_model.py](Manuscript_Router/local_model.py) |
| Earlier AHP, hard checks and MLP training | [paper.py](Manuscript_Router/paper.py), [engine.py](Manuscript_Router/engine.py), [fit.py](Manuscript_Router/fit.py) |
| Current shared-airtime path search | [adaptive.py](Manuscript_Router/adaptive.py) |
| Timed failure recovery experiment | [recovery.py](Manuscript_Router/recovery.py), [episodes.py](Routing_Study/Optimized/episodes.py) |
| Inputs and checkpoint | [Six frozen files](Manuscript_Router/data), [model and validation](Manuscript_Router/models), [data dictionary](docs/DATA_DICTIONARY.md) |
| Packet simulator and geographic comparisons | [sim.cpp](Routing_Study/PacketStudy/sim.cpp), [baselines.py](Routing_Study/PacketStudy/baselines.py), [matched.py](Routing_Study/PacketStudy/matched.py) |
| New experiments, charts and results | [Study instructions](Routing_Study/Optimized/README.md), [summary](Routing_Study/Optimized/results/summary.csv), [paired intervals](Routing_Study/Optimized/results/paired.csv), [prompt results](Routing_Study/Optimized/results/language_summary.csv) |

## Running experiments

Run `python Manuscript_Router/verify_optimized.py` for the current controller and `python reproduce.py check` for the previous mode. The [main README](README.md#reproduce-the-experiments) covers earlier experiments, training and plot regeneration. Historical runs write under `runs/`. Training directly with `fit.py` replaces the local checkpoint.

For current simulations, use a **working copy** and follow [the optimized experiment sequence](Routing_Study/Optimized/README.md#reproduce). Its scripts overwrite the corresponding generated tables. Actual packet replay needs a C++14 compiler such as `g++` on PATH. The saved synthetic heading trace is included. SUMO is required only to regenerate that trace. Opening the explorers and inspecting the counters need no compiler.

The reported 367/400 first routes use constructed English prompts. Hybrid on-time delivery was 97.61%, compared with 88.09% previously and 97.59% for minimum airtime. The RF-only result was 58.05% versus 77.54% for the DPCI-GPSR adaptation. All results use one network snapshot. See the report for limits of the local protocol adaptations.

Use the [code license](LICENSE), [generated data attribution](LICENSE-DATA) and [encoder license](LICENSE-MiniLM) when redistributing. Keep personal prompt logs, credentials and unpublished drafts outside shared copies.
