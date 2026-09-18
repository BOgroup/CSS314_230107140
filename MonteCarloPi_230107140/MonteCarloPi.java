import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.OffsetDateTime;
import java.util.Locale;
import java.util.SplittableRandom;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicLong;

/** CSS314: Monte Carlo pi, shared-state races, atomics and reduction. */
public class MonteCarloPi {
    private static final int CHUNKS = 64;
    private static final long SEED = 230107140L;
    private static final long[] CHUNK_SEEDS = makeSeeds();
    private static long[] makeSeeds() {
        SplittableRandom master = new SplittableRandom(SEED);
        long[] seeds = new long[CHUNKS];
        for (int i = 0; i < CHUNKS; i++) seeds[i] = master.nextLong();
        return seeds;
    }
    private static long totalHits = 0; // deliberately unsafe in Part 1
    private static final AtomicLong atomicHits = new AtomicLong();
    private enum Mode { RACE, ATOMIC, REDUCTION, SERIAL }

    private static class Result {
        final long points, hits;
        final double ms;
        Result(long points, long hits, long nanos) {
            this.points = points; this.hits = hits; this.ms = nanos / 1_000_000.0;
        }
        double pi() { return 4.0 * hits / points; }
    }

    // Fixed logical chunks make exactly the same random points available to
    // every implementation, regardless of the number of worker threads.
    private static long chunkSize(long points, int chunk) {
        return points / CHUNKS + (chunk < points % CHUNKS ? 1 : 0);
    }
    private static SplittableRandom rng(int chunk) {
        return new SplittableRandom(CHUNK_SEEDS[chunk]);
    }
    private static boolean hit(SplittableRandom random) {
        double x = random.nextDouble(), y = random.nextDouble();
        return x*x + y*y <= 1.0;
    }
    private static void raceChunk(long n, SplittableRandom random) {
        for (long i = 0; i < n; i++) if (hit(random)) totalHits++;
    }
    private static void atomicChunk(long n, SplittableRandom random) {
        for (long i = 0; i < n; i++) if (hit(random)) atomicHits.incrementAndGet();
    }
    private static long localChunk(long n, SplittableRandom random) {
        long hits = 0;
        for (long i = 0; i < n; i++) if (hit(random)) hits++;
        return hits;
    }

    private static Result run(Mode mode, long points, int threads) throws InterruptedException {
        totalHits = 0;
        atomicHits.set(0);
        long start = System.nanoTime();
        long hits = 0;
        if (mode == Mode.SERIAL) {
            // Plain serial loops: no worker threads and no synchronization.
            for (int c = 0; c < CHUNKS; c++) hits += localChunk(chunkSize(points, c), rng(c));
        } else {
            long[] partial = new long[threads];
            Thread[] workers = new Thread[threads];
            CountDownLatch ready = new CountDownLatch(threads);
            CountDownLatch go = new CountDownLatch(1);
            for (int t = 0; t < threads; t++) {
                final int worker = t;
                workers[t] = new Thread(() -> {
                    ready.countDown();
                    try { go.await(); }
                    catch (InterruptedException e) { Thread.currentThread().interrupt(); return; }
                    long local = 0;
                    for (int c = worker; c < CHUNKS; c += threads) {
                        long n = chunkSize(points, c);
                        SplittableRandom random = rng(c);
                        if (mode == Mode.RACE) raceChunk(n, random);
                        else if (mode == Mode.ATOMIC) atomicChunk(n, random);
                        else local += localChunk(n, random);
                    }
                    // One publication per worker, not one shared write per hit.
                    partial[worker] = local;
                }, "pi-worker-" + t);
                workers[t].start();
            }
            ready.await();
            go.countDown();
            for (Thread worker : workers) worker.join();
            if (mode == Mode.RACE) hits = totalHits;
            else if (mode == Mode.ATOMIC) hits = atomicHits.get();
            else for (long local : partial) hits += local;
        }
        return new Result(points, hits, System.nanoTime() - start);
    }

    private static String fmt(String format, Object... args) {
        return String.format(Locale.ROOT, format, args);
    }
    private static String command(String... args) {
        try {
            Process p = new ProcessBuilder(args).redirectErrorStream(true).start();
            StringBuilder output = new StringBuilder();
            try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
                String s; while ((s = r.readLine()) != null) { if (output.length() > 0) output.append(' '); output.append(s); }
            }
            return p.waitFor() == 0 ? output.toString().trim() : "Not reported";
        } catch (Exception e) { return "Not reported"; }
    }
    private static void check(boolean condition, String message) {
        if (!condition) throw new IllegalStateException(message);
    }
    private static void record(StringBuilder csv, String part, String mode, int threads, int trial, Result r) {
        csv.append(fmt("%s,%s,%d,%d,%d,%d,%.9f,%.6f%n", part, mode, threads, trial, r.points, r.hits, r.pi(), r.ms));
        System.out.printf(Locale.ROOT, "%s | %-9s | %2d threads | run %d | %,d hits | pi=%.9f | %.3f ms%n", part, mode, threads, trial, r.hits, r.pi(), r.ms);
    }
    private static double mean(Result[] runs) {
        double sum = 0; for (Result r : runs) sum += r.ms; return sum / runs.length;
    }
    private static void write(Path path, String text) throws Exception {
        Files.write(path, text.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 1 || (args.length == 1 && !args[0].equals("--quick"))) {
            throw new IllegalArgumentException("Usage: java MonteCarloPi [--quick]");
        }
        boolean quick = args.length == 1;
        long points12 = quick ? 500_000L : 50_000_000L;
        long points3 = quick ? 1_000_000L : 100_000_000L;
        int[] counts = {1, 2, 4, 8, 16, 32};
        int reps = 3;
        Path out = Paths.get(quick ? "smoke-test" : "results");
        Files.createDirectories(out);
        String started = OffsetDateTime.now().toString();
        String os = System.getProperty("os.name") + " " + System.getProperty("os.version");
        String arch = System.getProperty("os.arch");
        String java = System.getProperty("java.version");
        int logical = Runtime.getRuntime().availableProcessors();
        boolean mac = os.toLowerCase(Locale.ROOT).contains("mac");
        String cpu = mac ? command("sysctl", "-n", "machdep.cpu.brand_string") : "Not reported";
        String physical = mac ? command("sysctl", "-n", "hw.physicalcpu") : "Not reported";
        if (mac && cpu.equals("Not reported")) cpu = command("sysctl", "-n", "hw.model");
        System.out.println("Host: " + cpu + " | " + os + " | " + arch + " | Java " + java + " | JVM processors " + logical);
        System.out.println(quick ? "SMOKE TEST ONLY - reduced workloads" : "FULL BENCHMARK - assignment workload sizes");
        // Warm up JIT and code paths; warmups are excluded from all tables.
        long warm = quick ? 100_000L : 2_000_000L;
        run(Mode.SERIAL, warm, 1);
        run(Mode.RACE, warm, 4);
        run(Mode.ATOMIC, warm, 4);
        run(Mode.REDUCTION, warm, 4);

        StringBuilder csv = new StringBuilder("part,mode,threads,trial,points,hits,pi,runtime_ms\n");
        Result[] race = new Result[5], serial = new Result[reps], atomic = new Result[reps];
        for (int i = 0; i < race.length; i++) {
            race[i] = run(Mode.RACE, points12, 4);
            record(csv, "1", "race", 4, i+1, race[i]);
        }
        // Alternate serial and atomic runs to reduce ordering bias.
        for (int i = 0; i < reps; i++) {
            serial[i] = run(Mode.SERIAL, points12, 1);
            record(csv, "2", "serial", 1, i+1, serial[i]);
            atomic[i] = run(Mode.ATOMIC, points12, 4);
            record(csv, "2", "atomic", 4, i+1, atomic[i]);
            check(serial[i].hits == serial[0].hits && atomic[i].hits == serial[0].hits, "Part 2 counts disagree");
        }
        Result[][] reduction = new Result[counts.length][reps];
        for (int j = 0; j < counts.length; j++) {
            for (int i = 0; i < reps; i++) {
                reduction[j][i] = run(Mode.REDUCTION, points3, counts[j]);
                record(csv, "3", "reduction", counts[j], i+1, reduction[j][i]);
                check(reduction[j][i].hits == reduction[0][0].hits, "Reduction counts disagree");
            }
        }
        check(Math.abs(serial[0].pi() - Math.PI) < 0.02 && Math.abs(reduction[0][0].pi() - Math.PI) < 0.02, "Unexpected Monte Carlo estimate");
        String finished = OffsetDateTime.now().toString();
        double sMean = mean(serial), aMean = mean(atomic), baseline = mean(reduction[0]);
        double t8 = mean(reduction[3]), t16 = mean(reduction[4]);
        StringBuilder md = new StringBuilder();
        md.append("# CSS314 - Monte Carlo Pi: Race Conditions and Reduction\n\n");
        md.append("**Student ID:** 230107140  \n**Assigned lesson date:** 18 September 2026  \n");
        md.append("**Benchmark started:** ").append(started).append("  \n**Benchmark finished:** ").append(finished).append("\n\n");
        if (quick) md.append("> SMOKE TEST ONLY. Reduced iteration counts; not the assignment measurements.\n\n");
        md.append("## Environment and method\n\n");
        md.append("| Property | Measured / reported value |\n|---|---|\n");
        md.append(fmt("| CPU model | %s |%n| OS | %s |%n| Architecture | %s |%n| Java version | %s |%n| Physical cores (OS) | %s |%n| Available processors (JVM) | %d |%n", cpu, os, arch, java, physical, logical));
        md.append("\nUniform pseudorandom points are sampled in [0,1) x [0,1). A hit satisfies x*x + y*y <= 1, so pi is estimated as 4 * hits / total points. I used 64 reproducibly seeded logical chunks, distributed across native Java platform threads. All methods at the same workload size process identical samples. Timing uses System.nanoTime() and includes thread startup, joining and aggregation. Warmup runs are excluded. Part 2 and Part 3 report the arithmetic mean of three measured runs. No measurements are substituted or generated artificially.\n\n");
        md.append("## Part 1 - The Phantom Bug\n\n").append(fmt("%,d points, four threads, five independent executions of the same workload. Each thread uses the shared, non-atomic static long totalHits with totalHits++.\n\n", points12));
        md.append("| Run | Shared hits | Estimated pi | Lost hits vs. correct count | Runtime (ms) |\n|---:|---:|---:|---:|---:|\n");
        long minRace = Long.MAX_VALUE, maxRace = Long.MIN_VALUE;
        for (int i = 0; i < race.length; i++) {
            Result r = race[i]; minRace = Math.min(minRace, r.hits); maxRace = Math.max(maxRace, r.hits);
            md.append(fmt("| %d | %,d | %.9f | %,d | %.3f |%n", i+1, r.hits, r.pi(), serial[0].hits-r.hits, r.ms));
        }
        md.append(fmt("%nThe race produced pi estimates from %.6f to %.6f. The correct hit count for these same points is %,d. The increment is a read-modify-write operation: two threads can read the same value, both add one, and both store the same new value, losing an increment. Without a happens-before relationship, the Java memory model does not guarantee visibility or correctness. The handout's illustrative pi range is not a guaranteed result. Joining threads ensures their completion but cannot repair lost updates.%n%n", 4.0*minRace/points12, 4.0*maxRace/points12, serial[0].hits));
        md.append("## Part 2 - The Synchronization Trap\n\n").append(fmt("%,d points in each run, comparing a plain serial loop with four threads using AtomicLong.incrementAndGet().\n\n", points12));
        md.append("| Implementation | Threads | Run 1 (ms) | Run 2 (ms) | Run 3 (ms) | Mean (ms) | Estimated pi |\n|---|---:|---:|---:|---:|---:|---:|\n");
        md.append(fmt("| Plain serial | 1 | %.3f | %.3f | %.3f | %.3f | %.9f |%n", serial[0].ms,serial[1].ms,serial[2].ms,sMean,serial[0].pi()));
        md.append(fmt("| AtomicLong | 4 | %.3f | %.3f | %.3f | %.3f | %.9f |%n",atomic[0].ms,atomic[1].ms,atomic[2].ms,aMean,atomic[0].pi()));
        md.append(fmt("%nAll six correct runs returned the same %,d hits. The atomic-to-serial time ratio was %.3fx. Atomic read-modify-write operations guarantee that every increment is counted, but concurrent writers contend for the same cache line. Cache coherence traffic and serialized access can dominate the inexpensive arithmetic. No hardware stall percentage was measured.%n%n",serial[0].hits,aMean/sMean));
        md.append("## Part 3 - OpenMP-style reduction\n\n").append(fmt("%,d points per run. Each worker uses a private counter; the main thread sums partial counts only after join().\n\n",points3));
        md.append("| Threads | Run 1 (ms) | Run 2 (ms) | Run 3 (ms) | Runtime mean (ms) | Speedup | Efficiency |\n|---:|---:|---:|---:|---:|---:|---:|\n");
        int best = 0;
        for (int j=0; j<counts.length; j++) {
            double m=mean(reduction[j]), speed=baseline/m;
            if (m<mean(reduction[best])) best=j;
            md.append(fmt("| %d | %.3f | %.3f | %.3f | %.3f | %.3fx | %.2f%% |%n",counts[j],reduction[j][0].ms,reduction[j][1].ms,reduction[j][2].ms,m,speed,100*speed/counts[j]));
        }
        md.append(fmt("%nSpeedup S(T) = time(1) / time(T); efficiency E(T) = 100 * S(T) / T. All 18 reduction runs produced %,d hits (pi = %.9f), exactly matching across thread counts. The fastest tested configuration was %d threads, with %.3fx speedup.%n%n",reduction[0][0].hits,reduction[0][0].pi(),counts[best],baseline/mean(reduction[best])));
        md.append("## Questions\n\n### 1. Why did 16 threads not run twice as fast as 8?\n\n");
        md.append(fmt("The measured means were %.3f ms at 8 threads and %.3f ms at 16 threads. The improvement factor from 8 to 16 was %.3fx. The question assumes an 8-core CPU; this run reported %s physical cores and %d available processors. Once runnable threads exceed the available cores, the OS schedules and time-slices them. More threads do not create more execution units. On heterogeneous CPUs, performance and efficiency cores also differ in throughput. Thread management, shared cache resources, scheduling, and frequency changes can reduce scaling. These are possible explanations, not separately measured causes.\n\n",t8,t16,t8/t16,physical,logical));
        md.append("### 2. Why was the synchronized version slower than one core?\n\n");
        md.append(fmt("The AtomicLong mean was %.3f ms versus %.3f ms for the serial loop (%.3fx ratio). A single core can increment its own local counter without coordination. With four workers, every successful hit performs an atomic update on one shared cache line. The hardware must coordinate exclusive ownership and ordering, so simultaneous increments contend. In contrast, reduction avoids that hot shared location and combines results only once per worker. The exact slowdown depends on the JVM, CPU and current load.\n\n",aMean,sMean,aMean/sMean));
        md.append("## Reproducibility\n\nSource: MonteCarloPi.java. Compile with `javac MonteCarloPi.java`, then execute `java MonteCarloPi`. Raw timings and hit counts are in `measurements.csv`. The lesson date identifies the assignment; the timestamps above identify the actual execution.\n");
        write(out.resolve("measurements.csv"), csv.toString());
        write(out.resolve("REPORT.md"), md.toString());
        System.out.println("All correctness checks passed. Saved " + out.resolve("REPORT.md") + " and " + out.resolve("measurements.csv"));
    }
}
