import java.io.*;
import java.util.concurrent.*;
import java.util.stream.LongStream;

/** Lab 2: midpoint integration, race, lock, and private reduction. */
public class Lab2 {
    static double term(long i,double dx){double x=(i+0.5)*dx;return 4/(1+x*x);}
    static double serial(int n){double sum=0,dx=1.0/n;for(int i=0;i<n;i++)sum+=term(i,dx);return sum*dx;}
    static double shared(int n,int p,boolean locked)throws Exception{
        double[] a={0};Object lock=new Object();double dx=1.0/n;
        Bench.team(p,r->{for(int i=Bench.begin(r,p,n);i<Bench.begin(r+1,p,n);i++){
            double value=term(i,dx);
            if(locked){synchronized(lock){a[0]+=value;}}else{a[0]+=value;} // deliberate race
        }});return a[0]*dx;
    }
    static double reduction(int n,int p)throws Exception{
        double dx=1.0/n;ForkJoinPool pool=new ForkJoinPool(p);
        try{return pool.submit(()->LongStream.range(0,n).parallel().mapToDouble(i->term(i,dx)).sum()).get()*dx;}
        finally{pool.shutdown();}
    }
    static void row(PrintWriter w,String mode,int p,int k,int n,double pi,double ms){
        if(!mode.equals("race")||p==1)Bench.require(Math.abs(pi-Math.PI)<(n<10000?1e-6:1e-9),"accurate integration");
        Bench.row(w,"%s,%d,%d,%d,%.12f,%.12g,%.6f",mode,p,k,n,pi,Math.abs(pi-Math.PI),ms);
    }
    public static void main(String[] args)throws Exception{
        int n=Bench.QUICK?100_000:100_000_000,small=Bench.QUICK?20_000:1_000_000;
        serial(100_000);shared(100_000,4,false);shared(100_000,4,true);reduction(100_000,4);
        try(PrintWriter w=Bench.csv("lab2.csv","mode,threads,trial,steps,pi,abs_error,ms")){
            for(int p:new int[]{1,2,4,8})for(int k=1;k<=3;k++){
                long start=System.nanoTime();double pi=shared(n,p,false);row(w,"race",p,k,n,pi,Bench.ms(start));}
            for(int k=1;k<=5;k++){
                long start=System.nanoTime();double pi=serial(small);row(w,"serial",1,k,small,pi,Bench.ms(start));
                for(int p:new int[]{1,4}){start=System.nanoTime();pi=shared(small,p,true);row(w,"critical",p,k,small,pi,Bench.ms(start));}
            }
            for(int p:Bench.THREADS)for(int k=1;k<=5;k++){
                long start=System.nanoTime();double pi=reduction(n,p);row(w,"reduction",p,k,n,pi,Bench.ms(start));}
        }
    }
}
