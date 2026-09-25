import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;

/** Lab 1: team lifecycle, nondeterminism, oversubscription. */
public class Lab1 {
    static volatile double sink;
    static final int[] PS={1,2,4,8,16,32,64};
    static double work(int n,int rank) {
        double sum=0; for(int i=1;i<=n;i++) sum+=Math.sqrt(i+rank);
        return sum;
    }
    public static void observe() throws Exception {
        int p=Bench.CORES; long until=System.nanoTime()+20_000_000_000L; double[] sums=new double[p];
        System.out.println("Open Activity Monitor > Window > CPU History. Capture the per-core graph while Lab1 runs.");
        Bench.team(p,r->{double x=0;while(System.nanoTime()<until)x+=work(1_000_000,r);sums[r]=x;});
        sink=Arrays.stream(sums).sum();
    }
    public static void main(String[] args) throws Exception {
        if(args.length>0 && args[0].equals("observe")){observe();return;}
        if(args.length>0 && args[0].equals("order")){
            System.out.println("Fork 4 platform threads");
            Bench.team(4,r->System.out.println("rank="+r+"; JVM thread ID="+Thread.currentThread().getId()+"; name="+Thread.currentThread().getName()));
            System.out.println("Joined all threads; serial continuation");
            return;
        }
        OperatingSystemMXBean os=ManagementFactory.getPlatformMXBean(OperatingSystemMXBean.class);
        int n=Bench.QUICK?10_000:10_000_000;
        work(100_000,0);
        try(PrintWriter w=Bench.csv("lab1.csv","threads,trial,team_ms,work_ms,process_cpu_pct,roots_per_worker,checksum")){
            for(int p:PS)for(int k=1;k<=3;k++){
                long start=System.nanoTime();Bench.team(p,r->{});double empty=Bench.ms(start);
                double[] results=new double[p];long cpu=os.getProcessCpuTime();start=System.nanoTime();
                Bench.team(p,r->results[r]=work(n,r));double elapsed=Bench.ms(start);
                double pct=(os.getProcessCpuTime()-cpu)/1e6/elapsed*100;
                sink=Arrays.stream(results).sum();
                Bench.row(w,"%d,%d,%.6f,%.6f,%.3f,%d,%.8f",p,k,empty,elapsed,pct,n,sink);
            }
        }
    }
}
