# Amdahl Reality Gap — native OpenMP practicum

Student ID: 230107140. Workload: N = 10,000,000 + 7140 * 1000 = 17,140,000.

The worksheet requires actual native execution on the student's machine. This package is an AI-assisted implementation to run, inspect and explain individually. No benchmark results are shipped. The measured timestamp is never backdated. The report generator uses only your CSV and hardware dump. Review the analysis and use your own observations before submitting.

## macOS (Apple Silicon)

Use a real GNU GCC compiler with OpenMP support (Apple's /usr/bin/gcc is usually Clang). If GCC is absent and Homebrew is installed, run `brew install gcc`. The runner discovers versioned GCC binaries automatically. Alternatively set `CC` to your GNU GCC executable, e.g. `CC=/opt/homebrew/bin/gcc-15` if that version is installed. Xcode command-line tools may be required by Homebrew.

Python 3.10+ with matplotlib is needed only for the plot and report. You can reuse the virtual environment in the previous OpenMP_Practice folder, since it already has matplotlib installed:

```sh
../OpenMP_Practice/.venv/bin/python run_lab.py
```

Or create a new environment with `python3 -m venv .venv` and install `requirements.txt` with `.venv/bin/python -m pip install -r requirements.txt`. Close unrelated programs, plug in the laptop and keep its power settings unchanged for all runs. Run the full workload with no `--quick` flag.

## Experiments

- Sequential `collatz_seq.c`: three runs, discard Run 1. Use `omp_get_wtime()`.
- Native parallel `collatz.c`: static reduction across 1, 2, 4, 8 and 16 workers if supported (otherwise hardware maximum); three trials each.
- False sharing: distinct volatile packed int counters vs OpenMP reduction, at the physical core count. Both count stopping times above 100 and also compute the maximum and checksum. No data race is introduced. Volatile prevents eliminating the counter updates.
- Scheduling: static, static(1000), dynamic(100), dynamic(10000), guided; same workload and physical core count. Per-thread work counts and elapsed loop times are recorded. They are not sampled per-core CPU utilization.
- `make_report.py`: computes averages from Runs 2 and 3, speedup, Amdahl p, theoretical curve, signed reality gap, throughput and imbalance, then creates a PDF and 300-dpi PNG. An out-of-range p is explicitly reported and a bounded model is plotted, rather than pretending the model is exact.

Rebuild report without rerunning benchmarks: `../OpenMP_Practice/.venv/bin/python make_report.py results`.

The full run produces `results/hw_info.txt`, `hardware.json`, `results.csv`, `summary.csv`, `speedup_plot.png`, and `analysis.pdf`. It also creates `../lab1_230107140.tar.gz` containing source and results. Review `analysis.pdf` and verify the archive with `tar -tzf ../lab1_230107140.tar.gz`. The worksheet specifies a compressed archive OR a private repository with instructor access. The previously used public course repository is not private; use the archive or an approved private repo. The quick mode (`--quick`) is solely a smoke test and must not be submitted.
