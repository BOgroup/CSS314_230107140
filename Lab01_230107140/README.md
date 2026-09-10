# CSS314 - Lab Practicum 01: Empirical Parallel Computing

Student: Omar Bazarbek | ID: 230107140  
Assigned lesson date: 11 December 2026. The report records the actual local measurement timestamps separately.

## Run on the MacBook

The handout explicitly permits AI-generated code, but requires physically measured local hardware and timings. No benchmark results are included in this archive. The scripts collect them on your machine.

1. Open Terminal in this directory. Check `python3 --version` and `clang++ --version`. If the latter is unavailable, run `xcode-select --install` and finish installation.
2. Create a virtual environment and install the document generator:
   ```sh
   python3 -m venv .venv
   .venv/bin/python -m pip install python-docx
   ```
3. Run the complete benchmark (avoid other CPU-intensive apps; preferably connect power):
   ```sh
   .venv/bin/python run_lab.py
   ```
   This builds a native C++17 executable; records sysctl CPU topology/cache/SIMD data; calibrates a fixed CPU workload; performs three timed runs for each of 1, 2, 4, 8, 16 and 32 threads; checks the identical checksum; performs ten unlocked counter trials and three mutex trials; computes Amdahl and Gustafson from the observed means; and generates `results/Lab01_Report.docx`.
4. Collect the actual screenshot for Task 2. Run:
   ```sh
   .venv/bin/python run_lab.py --observe
   ```
   The same kernel runs on eight threads with an enlarged workload while macOS `top` reports CPU activity. While its `lab_bench` row is visible, press Command+Shift+4 and select the relevant Terminal area. Save/rename the screenshot as `results/task2_terminal.png`. Do not use the observation run for the three timed trials.
5. Regenerate the report including the screenshot:
   ```sh
   .venv/bin/python make_report.py --screenshot results/task2_terminal.png
   open results/Lab01_Report.docx
   ```
   Submit the completed DOCX (or export it to PDF using Word or Pages) to the course portal. The source also allows submission as an annotated Word/PDF.

## Notes

- The unlocked counter intentionally contains a C++ data race. Its results are not guaranteed; the mutex version must always return 10,000,000. No lost-update values or timings are fabricated.
- Apple Silicon may not expose nominal/boost clocks or every cache size through `sysctl`. The report preserves the actual readings and labels unavailable values. It does not invent metrics or pretend to directly measure thermal throttling.
- The report explicitly flags an out-of-range empirical Amdahl fraction instead of silently clipping it.
- The `--observe` helper is macOS-specific. The benchmark itself is portable to Unix-like systems. A non-macOS run is not evidence of the student's MacBook.
- The supplied date labels the assigned lesson; the benchmark and submission should retain their actual timestamps.

## Repository contents

`benchmark.cpp`: native C++17 parallel benchmark and counter tests.  
`run_lab.py`: hardware audit, timing, result collection, observation.  
`make_report.py`: data-driven English Word report with all four tasks.  
`results/`: generated on your machine; raw JSON, report, and terminal evidence.  
