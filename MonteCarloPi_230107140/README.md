# CSS314 - Monte Carlo Pi

Student ID: 230107140  
Assigned lesson date: 18 September 2026

## Run on your own computer

Requires a Java Development Kit (JDK 8 or newer). From this folder:

```bash
java -version
javac -version
javac MonteCarloPi.java
java MonteCarloPi
```

The program runs the three requested experiments with the exact workloads:

1. 50,000,000 points, 4 native Java threads, unsynchronized `static long totalHits++`, five runs.
2. 50,000,000 points, plain serial loop vs. four threads with `AtomicLong.incrementAndGet()`, three runs each.
3. 100,000,000 points, private counters and reduction, at 1, 2, 4, 8, 16 and 32 threads, three runs each.

The results are generated in `results/REPORT.md` (all tables and reflection answers) and `results/measurements.csv` (all raw measurements). The report records the actual measurement time and host details. The code checks that race-free implementations return the same counts for identical workloads. Different hardware or JVMs may produce different timings and race outcomes. The 32-thread row is included because the task text requires it, even though the printed grid ends at 16.

A reduced-workload smoke test is available via `java MonteCarloPi --quick`. Its output is saved separately and is not submission data.

## Submission

Review `results/REPORT.md` and commit the source, report, and raw measurements to the course repository. The handout asks you to share repository access with `@sufyanism`. If your repository is private, invite the instructor via repository Settings > Collaborators. Actual submission dates are determined by GitHub's upload history.
