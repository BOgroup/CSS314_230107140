import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.IntConsumer;

/** Shared timing, validation and CSV helpers for the reference experiments. */
public final class Bench {
    public static final Path OUT = Path.of("results");
    public static final boolean QUICK = Boolean.getBoolean("quick");
    public static final int[] THREADS = {1,2,4,8,16};
    public static final int CORES = Runtime.getRuntime().availableProcessors();
    static double ms(long start) { return (System.nanoTime()-start)/1e6; }
    static void require(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }
    static PrintWriter csv(String file, String header) throws IOException {
        Files.createDirectories(OUT);
        PrintWriter w = new PrintWriter(Files.newBufferedWriter(OUT.resolve(file)));
        w.println(header); return w;
    }
    static void row(PrintWriter w, String format, Object... args) {
        String s = String.format(Locale.US, format, args); w.println(s); w.flush(); System.out.println(s);
    }
    // A common gate releases native JVM platform threads together. Join publishes results.
    static void team(int p, IntConsumer task) throws InterruptedException {
        Thread[] threads = new Thread[p]; CountDownLatch ready = new CountDownLatch(p), go = new CountDownLatch(1);
        ConcurrentLinkedQueue<Throwable> errors = new ConcurrentLinkedQueue<>();
        for (int i=0;i<p;i++) {
            final int rank=i;
            threads[i] = new Thread(() -> {
                try { ready.countDown(); go.await(); task.accept(rank); }
                catch (Throwable e) { errors.add(e); }
            }, "rank-"+i);
            threads[i].start();
        }
        ready.await(); go.countDown();
        for (Thread t:threads) t.join();
        if (!errors.isEmpty()) throw new RuntimeException("Worker failed",errors.peek());
    }
    static int begin(int rank,int p,int n) { return (int)((long)rank*n/p); }
    static double mean(double[] x){return Arrays.stream(x).average().orElseThrow();}
}
