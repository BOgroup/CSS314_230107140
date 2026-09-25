# Study guide: OpenMP paradigms (Java reference)

Use this guide to understand and implement your own version, then interpret the measurements from your own machine. The manual requires original individual implementations and write-ups. The examples and notes below are reference material, not evidence of independent student authorship.

## Lab 1 — Fork–join
- **1.1 Scheduling:** A rank is a label, not a schedule. The kernel chooses runnable platform threads based on core availability, priorities, load and wake-up timing. Concurrent stdout serialization and differing execution delays change the observed order. JVM thread IDs are not OS-native thread IDs.
- **1.2 Oversubscription:** When there are more runnable threads than hardware contexts, the scheduler time-slices them. A context switch saves and restores architectural state, and migrating threads may lose cache locality or contend for cache capacity and memory bandwidth. Extra threads can make completion slower, although workload and core types matter.
- **1.3 Barriers:** Join ensures every worker has finished and its results are visible to the joining thread. Without it, later code could read incomplete data or mutate memory that workers still use.
- **1.4 Mapping:** A hardware context executes instructions (SMT shares physical core resources); a kernel thread is an OS-scheduled entity; a virtual/green thread is scheduled by a language/runtime onto carrier threads. Virtual threads are useful for many waiting tasks but cannot create extra CPU execution capacity.

## Lab 2 — Integration and reductions
- **2.1 RMW:** Two threads can load the same old accumulator, independently add different terms, and store competing results. The second store overwrites the first, losing an update. Cache coherence does not make an entire compound update atomic. More threads increase opportunities for conflict, not necessarily error monotonically in every run.
- **2.2 Reduction trees:** Combining P partial sums uses P−1 additions in total but logarithmic depth if balanced. A single critical section serializes P contributors, and locking on every integration step serializes far more operations. Private accumulators avoid shared writes until merging.
- **2.3 Amdahl:** If 5% is serial, S(infinity)=1/0.05=20. A smaller observed limit can reflect synchronization, scheduling, memory bandwidth, different P/E core speeds, and frequency changes. State which are measured and which are hypotheses.
- **2.4 Hardware:** An atomic RMW obtains coherent exclusive ownership of its cache line; x86 often uses locked instructions with cache coherence, not a literal global bus lock for every operation. ARM can use exclusive load/store retry loops or LSE atomics. A failed exclusive store retries when another agent has interfered. MESI is an illustrative coherence protocol, not proof of a specific Apple implementation.

## Lab 3 — Scheduling
- **3.1 Fine chunks:** Workers repeatedly claim the next chunk through an atomic counter. Its cache line moves between cores; frequent atomic RMW and scheduling overhead can outweigh improved balancing. C=1 is not guaranteed to be slower for every workload; examine the actual table.
- **3.2 Spatial imbalance:** Contiguous middle row blocks intersect more of the Mandelbrot interior, whose pixels often reach MAX_ITER. They can become stragglers. With cyclic static chunks the ranks are interleaved, so use the measured per-rank work instead of assuming a rank.
- **3.3 Guided:** Claim chunks roughly max(minimum_chunk, ceil(remaining/P)) and reduce their size as remaining work decreases. Larger early chunks reduce queue operations, smaller late chunks reduce the tail imbalance; the precise OpenMP implementation can differ.
- **3.4 Policy:** Choose static for uniform predictable work and locality; dynamic for highly variable unpredictable work where chunks amortize queue cost; guided for uneven work with a large remaining workload and diminishing tail.

## Lab 4 — False sharing
- **4.1 MESI:** The diagram below illustrates a generic 64-byte line (four used longs plus four unused long slots). It is a teaching model; the host cache line size is measured separately.
```
byte 0      8       16      24      32................63
     [a0]    [a1]    [a2]    [a3]    [unused 32 bytes]
      C0      C1
state:             C0       C1
both read          S        S
C0 writes a0       M        I    C0 obtains exclusive ownership
C1 writes a1       I        M    C1 obtains ownership; line transferred
C0 writes again    M        I    repeat
one sole clean reader may initially be E; E -> M on local write.
```
- **4.2 Bus bouncing:** Distinct words still share coherence granularity. Repeated invalidation and ownership transfer consume interconnect capacity and add latency. More cores can cause more traffic; total work also increases in this experiment because increments per worker stay fixed.
- **4.3 True versus false sharing:** True sharing accesses the same memory location; if there are unsynchronized competing writes it can be a race. False sharing accesses distinct locations in one cache line; it can be entirely race-free and still slow. Padding addresses false sharing, but cannot fix a race on the same variable.
- **4.4 Contended:** HotSpot's default ContendedPaddingWidth is 128 bytes. Extra spacing is conservative against line sharing with unknown object placement and adjacent-line/pair prefetch effects. It is configurable, not a universal hardware line size. The annotation is internal and restricted by default; using it on user classes can require module export and -XX:-RestrictContended. This exercise uses a padded array instead. Verify the actual JVM setting with `java -XX:+PrintFlagsFinal -version 2>&1 | grep ContendedPaddingWidth`.
  References: https://openjdk.org/jeps/142 ; https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/globals.hpp

## Lab 5 — Recursive tasks
- **5.1 Granularity:** With cutoff 1, a binary recursion creates roughly 2N−1 tasks. Allocating millions of task objects, maintaining queues, executing calls, joining, and garbage collection can overwhelm useful sorting.
- **5.2 Work stealing:** Workers normally execute their own local deque from one end (LIFO for locality); an idle worker steals older work from another deque's opposite end. Older work often contains a larger subproblem. This balances irregular workloads with distributed scheduling.
- **5.3 Span:** With sequential linear-time merging, W(N)=2W(N/2)+Theta(N)=Theta(N log N), D(N)=D(N/2)+Theta(N)=Theta(N). Thus available parallelism is Theta(log N), not N. A parallel merge may split one sorted input and binary-search its pivot in the other input, then merge independent ranges concurrently. The model in the benchmark uses explicit operation units, not fictitious milliseconds for infinite processors.
- **5.4 Loop vs tasking:** A regular loop with independent similarly sized iterations suits work-sharing; irregular recursive trees, graphs, adaptive search and divide-and-conquer suit tasking because work becomes known dynamically.

## Lab 6 — Bonus
- Bounded queues apply backpressure. A poison packet travels through all stages so the consumer knows when the stream ends. The producer generates reproducible frames, a filter applies Gaussian blur, and a consumer computes min/max/mean/checksum.
- Throughput = number of completed packets / elapsed seconds. Latency = packet creation to completed statistics. Mean queue occupancy is sampled immediately after enqueue, not a time-weighted mean. A saturated first queue and large compute-stage busy time suggest the filter is the bottleneck. The producer/consumer are memory-based in this reference; no disk I/O measurements are claimed.

## Before submitting your own work
Read the source, implement or adapt each algorithm independently in line with the instructor's policy, run full workloads, compare results, and write your own explanation of what was observed. Keep actual benchmark dates. Do not label reduced smoke tests as full experiments or report estimates as measurements.
