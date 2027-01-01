# Framework report

The [technical report](../../docs/framework-report.pdf) explains the request-to-route workflow, scoring formulas and measured outcomes for the archived study at `ccaedc3`. It uses the public constructed request `0-15-3` and checks its selected links, input features and packet counters. All method comparisons refer to the local implementations. The two screenshots show the live interface in Optimized mode after warm-up.

## Rebuild from the repository root

After the [project setup](../../README.md#quick-start), use Python 3.12 with Matplotlib and ReportLab. The reference build used Matplotlib 3.10.7 and ReportLab 5.1.0.

```sh
python -m pip install matplotlib==3.10.7 reportlab==5.1.0
python tools/framework_report/build.py
```

The builder uses the committed screenshots and recorded packet experiments. It writes `docs/framework-report.pdf`. The narrative describes a specific archived run. Several assertions guard the reported values. When preparing a new study, review the text, comparisons, figure notes and source revision against the new experiments.

## Refresh only the live screenshots

On Windows, use the project environment with the pinned MiniLM weights, Playwright and Edge installed. Run `python tools/framework_report/capture.py` before rebuilding the PDF. The capture starts a temporary local server, warms up the application and checks the returned path. It writes only the two screenshots in this folder. Its temporary request log is discarded. Timing in screenshots is machine dependent and separate from the formal timing benchmark.
