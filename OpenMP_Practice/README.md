# Shared-memory concurrency — OpenMP practice (Java)

This is a **reference learning kit** covering the six labs in `OpenMP_Lab_Practice_Manual.pdf`, not a representation of original independent student work. The manual's honor code requires original implementations, measurements, graphs and explanations. Study the examples, develop and verify your own implementation, and write your own analysis. No benchmark results are prefilled.

## Run on macOS (Java 17+ / Python 3)

```sh
java -version
javac -version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_all.py --quick
.venv/bin/python run_all.py
```

The quick run uses smaller inputs; its separate `quick_test/` results must not be submitted as full-size measurements. Full tests deliberately use the specified large workloads and can be CPU intensive, especially Labs 3–5. Keep the Mac powered, close unrelated workloads, and allow the tests to finish. The JVM heap limit is 2 GB; the machine may need additional RAM for compilation/plotting. You can interrupt with Ctrl+C if necessary. Re-running a mode replaces that mode's CSV files.

`run_all.py` compiles the six modules into `build/`, performs a hardware audit and saves stdout, raw CSV data, graph PNGs, and `results/OpenMP_Practice_Report.docx`. There are no external Java libraries. The Python dependencies are used only for report creation. To regenerate the report without running the measurements:

```sh
.venv/bin/python make_report.py results
```

## Coverage

| Lab | Experiment | Output |
|---|---|---|
| 1 | 10 separate JVM order logs; P=1,2,4,8,16,32,64, 3 trials; 10M square roots per worker | lab1.csv, lab1_order.txt |
| 2 | 100M-step midpoint race P=1,2,4,8; 1M-step lock vs serial; reduction P=1,2,4,8,16, 5 trials | lab2.csv, speedup and efficiency plots |
| 3 | 1920×1080 Mandelbrot, max 1000; static/dynamic 4×4 sweep, 3 trials; guided and block comparisons | lab3.csv, lab3_rank_work.csv, heatmap and chunk plots |
| 4 | 100M increments per worker, packed/padded/local, P=1,2,4,8,16 | lab4.csv, scaling plot |
| 5 | 5M integers; K=1,10,100,1000,10000,50000,100000, 3 trials; one-worker baseline and work-span model | lab5.csv, logarithmic cutoff plot |
| 6 | 3-stage bounded Gaussian-filter pipeline, workloads 1,4,12 passes | lab6.csv, lab6_packets.csv, throughput plot |

For Task 1.3, run `.venv/bin/python run_all.py --observe` and capture **Activity Monitor > Window > CPU History** during the 20-second workload. Keep the screenshot with your report. JVM thread IDs are not native OS thread IDs. The per-process CPU % is measured independently, not a per-core screenshot. On Linux the conditional perf exercise may be run after compilation as `perf stat -e L1-dcache-load-misses,L1-dcache-store-misses java -cp build Lab4` if the counters are supported; this measures the whole JVM including startup and all variants. On macOS that Linux-specific command is not required. No hardware cache-miss counters are invented.

## Report completion

Read `STUDY_GUIDE.md` for all 20 analytical prompts and concepts. The generated Word document contains actual tables and graphs plus sections IV and V for your original interpretation. Review your hardware audit: macOS may not expose L3 and some cache details. Add the authentic monitor screenshot and fill in your own written answers and conclusion. Use the actual measurement date recorded by the program. The manual requires a PDF/DOCX, source subfolders, README and raw CSV. The `.gitignore` excludes build products, virtual environments and smoke tests.
