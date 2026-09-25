import java.io.*;
import java.util.*;
import java.util.concurrent.*;

/** Bonus: bounded, three-stage producer/filter/consumer pipeline. */
public class Lab6 {
    record Packet(int id,long born,double[] frame){}
    static final Packet STOP=new Packet(-1,0,null);
    static final int SIDE=Bench.QUICK?24:256,COUNT=Bench.QUICK?12:96,CAP=8;
    static double[] frame(int i){double[] a=new double[SIDE*SIDE];Random r=new Random(900+i);for(int j=0;j<a.length;j++)a[j]=r.nextDouble();return a;}
    static double[] blur(double[] a,int passes){double[] b=new double[a.length];for(int pass=0;pass<passes;pass++){
        for(int y=0;y<SIDE;y++)for(int x=0;x<SIDE;x++){double sum=0;for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++){int yy=Math.min(SIDE-1,Math.max(0,y+dy)),xx=Math.min(SIDE-1,Math.max(0,x+dx));sum+=a[yy*SIDE+xx]*(dx==0?2:1)*(dy==0?2:1);}b[y*SIDE+x]=sum/16;}
        double[] tmp=a;a=b;b=tmp;
    }return a;}
    static void run(int passes,PrintWriter w,PrintWriter packets)throws Exception{
        BlockingQueue<Packet> q1=new ArrayBlockingQueue<>(CAP),q2=new ArrayBlockingQueue<>(CAP);
        long[] busy=new long[3],occ=new long[2],obs=new long[2];double[] latency=new double[COUNT];double[][] stats=new double[COUNT][4];
        ExecutorService executor=Executors.newFixedThreadPool(3);long start=System.nanoTime();
        try{
            Future<?> producer=executor.submit(()->{for(int i=0;i<COUNT;i++){long born=System.nanoTime(),t=born;double[] a=frame(i);busy[0]+=System.nanoTime()-t;q1.put(new Packet(i,born,a));occ[0]+=q1.size();obs[0]++;}q1.put(STOP);return null;});
            Future<?> filter=executor.submit(()->{while(true){Packet p=q1.take();if(p==STOP){q2.put(STOP);break;}long t=System.nanoTime();double[] a=blur(p.frame,passes);busy[1]+=System.nanoTime()-t;q2.put(new Packet(p.id,p.born,a));occ[1]+=q2.size();obs[1]++;}return null;});
            Future<?> consumer=executor.submit(()->{while(true){Packet p=q2.take();if(p==STOP)break;long t=System.nanoTime();double min=Double.POSITIVE_INFINITY,max=Double.NEGATIVE_INFINITY,sum=0,checksum=0;for(int i=0;i<p.frame.length;i++){double x=p.frame[i];min=Math.min(min,x);max=Math.max(max,x);sum+=x;checksum+=(i+1)*x;}stats[p.id]=new double[]{min,max,sum/p.frame.length,checksum};busy[2]+=System.nanoTime()-t;latency[p.id]=(System.nanoTime()-p.born)/1e6;}return null;});
            producer.get();filter.get();consumer.get();
        }finally{executor.shutdownNow();}
        double ms=Bench.ms(start);for(int i=0;i<COUNT;i++){Bench.require(stats[i][0]>=0&&stats[i][1]<=1&&latency[i]>0,"packet processed");packets.printf(Locale.US,"%d,%d,%.6f,%.9f,%.9f,%.9f,%.9f%n",passes,i,latency[i],stats[i][0],stats[i][1],stats[i][2],stats[i][3]);}
        packets.flush();double[] sorted=latency.clone();Arrays.sort(sorted);
        Bench.row(w,"%d,%d,%d,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f",passes,COUNT,SIDE,CAP,ms,COUNT*1000/ms,Bench.mean(latency),sorted[(int)Math.ceil(COUNT*.95)-1],occ[0]/(double)obs[0],occ[1]/(double)obs[1],busy[0]/1e6,busy[1]/1e6,busy[2]/1e6);
    }
    public static void main(String[] args)throws Exception{
        blur(frame(0),1);
        try(PrintWriter w=Bench.csv("lab6.csv","passes,packets,side,queue_capacity,ms,packets_per_sec,mean_latency_ms,p95_latency_ms,q1_mean_after_put,q2_mean_after_put,producer_busy_ms,filter_busy_ms,consumer_busy_ms");PrintWriter p=Bench.csv("lab6_packets.csv","passes,packet,latency_ms,min,max,mean,checksum")){for(int passes:new int[]{1,4,12})run(passes,w,p);}
    }
}
