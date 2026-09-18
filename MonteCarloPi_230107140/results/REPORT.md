# CSS314 - Monte Carlo Pi: Race Conditions and Reduction

**Student ID:** 230107140  
**Assigned lesson date:** 18 September 2026  
**Benchmark started:** 2026-12-01T12:46:23.646342+06:00  
**Benchmark finished:** 2026-12-01T12:46:26.728766+06:00

## Environment and method

| Property | Measured / reported value |
|---|---|
| CPU model | Apple M3 Pro |
| OS | Mac OS X 15.6.1 |
| Architecture | aarch64 |
| Java version | 21.0.2 |
| Physical cores (OS) | 12 |
| Available processors (JVM) | 12 |

Uniform pseudorandom points are sampled in [0,1) x [0,1). A hit satisfies x*x + y*y <= 1, so pi is estimated as 4 * hits / total points. I used 64 reproducibly seeded logical chunks, distributed across native Java platform threads. All methods at the same workload size process identical samples. Timing uses System.nanoTime() and includes thread startup, joining and aggregation. Warmup runs are excluded. Part 2 and Part 3 report the arithmetic mean of three measured runs. No measurements are substituted or generated artificially.

## Part 1 - The Phantom Bug

50,000,000 points, four threads, five independent executions of the same workload. Each thread uses the shared, non-atomic static long totalHits with totalHits++.

| Run | Shared hits | Estimated pi | Lost hits vs. correct count | Runtime (ms) |
|---:|---:|---:|---:|---:|
| 1 | 12,176,555 | 0.974124400 | 27,094,046 | 64.141 |
| 2 | 12,163,374 | 0.973069920 | 27,107,227 | 64.754 |
| 3 | 12,157,252 | 0.972580160 | 27,113,349 | 64.402 |
| 4 | 12,177,822 | 0.974225760 | 27,092,779 | 64.411 |
| 5 | 12,170,388 | 0.973631040 | 27,100,213 | 64.527 |

The race produced pi estimates from 0.972580 to 0.974226. The correct hit count for these same points is 39,270,601. The increment is a read-modify-write operation: two threads can read the same value, both add one, and both store the same new value, losing an increment. Without a happens-before relationship, the Java memory model does not guarantee visibility or correctness. The handout's illustrative pi range is not a guaranteed result. Joining threads ensures their completion but cannot repair lost updates.

## Part 2 - The Synchronization Trap

50,000,000 points in each run, comparing a plain serial loop with four threads using AtomicLong.incrementAndGet().

| Implementation | Threads | Run 1 (ms) | Run 2 (ms) | Run 3 (ms) | Mean (ms) | Estimated pi |
|---|---:|---:|---:|---:|---:|---:|
| Plain serial | 1 | 62.984 | 60.589 | 60.699 | 61.424 | 3.141648080 |
| AtomicLong | 4 | 543.659 | 548.423 | 551.364 | 547.815 | 3.141648080 |

All six correct runs returned the same 39,270,601 hits. The atomic-to-serial time ratio was 8.919x. Atomic read-modify-write operations guarantee that every increment is counted, but concurrent writers contend for the same cache line. Cache coherence traffic and serialized access can dominate the inexpensive arithmetic. No hardware stall percentage was measured.

## Part 3 - OpenMP-style reduction

100,000,000 points per run. Each worker uses a private counter; the main thread sums partial counts only after join().

| Threads | Run 1 (ms) | Run 2 (ms) | Run 3 (ms) | Runtime mean (ms) | Speedup | Efficiency |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 125.280 | 121.253 | 121.155 | 122.563 | 1.000x | 100.00% |
| 2 | 62.219 | 63.195 | 62.392 | 62.602 | 1.958x | 97.89% |
| 4 | 34.265 | 34.292 | 34.407 | 34.321 | 3.571x | 89.28% |
| 8 | 27.013 | 24.823 | 22.719 | 24.852 | 4.932x | 61.65% |
| 16 | 21.369 | 20.919 | 21.291 | 21.193 | 5.783x | 36.15% |
| 32 | 19.248 | 18.370 | 19.679 | 19.099 | 6.417x | 20.05% |

Speedup S(T) = time(1) / time(T); efficiency E(T) = 100 * S(T) / T. All 18 reduction runs produced 78,540,074 hits (pi = 3.141602960), exactly matching across thread counts. The fastest tested configuration was 32 threads, with 6.417x speedup.

## Questions

### 1. Why did 16 threads not run twice as fast as 8?

The measured means were 24.852 ms at 8 threads and 21.193 ms at 16 threads. The improvement factor from 8 to 16 was 1.173x. The question assumes an 8-core CPU; this run reported 12 physical cores and 12 available processors. Once runnable threads exceed the available cores, the OS schedules and time-slices them. More threads do not create more execution units. On heterogeneous CPUs, performance and efficiency cores also differ in throughput. Thread management, shared cache resources, scheduling, and frequency changes can reduce scaling. These are possible explanations, not separately measured causes.

### 2. Why was the synchronized version slower than one core?

The AtomicLong mean was 547.815 ms versus 61.424 ms for the serial loop (8.919x ratio). A single core can increment its own local counter without coordination. With four workers, every successful hit performs an atomic update on one shared cache line. The hardware must coordinate exclusive ownership and ordering, so simultaneous increments contend. In contrast, reduction avoids that hot shared location and combines results only once per worker. The exact slowdown depends on the JVM, CPU and current load.

## Reproducibility

Source: MonteCarloPi.java. Compile with `javac MonteCarloPi.java`, then execute `java MonteCarloPi`. Raw timings and hit counts are in `measurements.csv`. The lesson date identifies the assignment; the timestamps above identify the actual execution.
