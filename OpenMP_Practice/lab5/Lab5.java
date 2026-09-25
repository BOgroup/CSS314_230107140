import java.io.*;
import java.util.*;
import java.util.concurrent.*;

/** Lab 5: recursive work stealing with reusable merge buffer. */
public class Lab5 {
    static class Sort extends RecursiveAction {
        final int[] a,tmp;final int lo,hi,k;
        Sort(int[] a,int[] tmp,int lo,int hi,int k){this.a=a;this.tmp=tmp;this.lo=lo;this.hi=hi;this.k=k;}
        protected void compute(){
            if(hi-lo<=k){Arrays.sort(a,lo,hi);return;}
            int mid=(lo+hi)>>>1;
            invokeAll(new Sort(a,tmp,lo,mid,k),new Sort(a,tmp,mid,hi,k));
            int i=lo,j=mid,t=lo;
            while(i<mid&&j<hi)tmp[t++]=a[i]<=a[j]?a[i++]:a[j++];
            while(i<mid)tmp[t++]=a[i++];while(j<hi)tmp[t++]=a[j++];
            System.arraycopy(tmp,lo,a,lo,hi-lo);
        }
    }
    static double sort(int[] original,int[] expected,int p,int k){
        int[] a=original.clone(),tmp=new int[a.length];ForkJoinPool pool=new ForkJoinPool(p);
        long start=System.nanoTime();try{pool.invoke(new Sort(a,tmp,0,a.length,k));}finally{pool.shutdown();}
        double elapsed=Bench.ms(start);Bench.require(Arrays.equals(a,expected),"sort matches Arrays.sort baseline");return elapsed;
    }
    record Cost(long work,long span){}
    static Cost model(int n,int k,Map<Integer,Cost> memo){
        Cost known=memo.get(n);if(known!=null)return known;
        Cost c;if(n<=k){long u=n*(long)Math.ceil(Math.log(Math.max(1,n))/Math.log(2));c=new Cost(u,u);}
        else{Cost a=model(n/2,k,memo),b=model(n-n/2,k,memo);c=new Cost(a.work+b.work+n,Math.max(a.span,b.span)+n);}
        memo.put(n,c);return c;
    }
    public static void main(String[] args)throws Exception{
        int n=Bench.QUICK?20_000:5_000_000,p=Math.max(1,Bench.CORES);int[] original=new int[n];Random rng=new Random(314);for(int i=0;i<n;i++)original[i]=rng.nextInt(10_000_000);int[] expected=original.clone();Arrays.sort(expected);
        sort(Arrays.copyOf(original,1000),Arrays.stream(Arrays.copyOf(original,1000)).sorted().toArray(),Math.min(4,p),100);
        int best=1;double fastest=Double.POSITIVE_INFINITY;
        try(PrintWriter w=Bench.csv("lab5.csv","threads,cutoff,trial,n,ms,model_work,model_span,model_parallelism")){
            for(int k:new int[]{1,10,100,1000,10000,50000,100000}){
                double[] t=new double[3];Cost c=model(n,k,new HashMap<>());
                for(int j=0;j<3;j++){t[j]=sort(original,expected,p,k);Bench.row(w,"%d,%d,%d,%d,%.6f,%d,%d,%.8f",p,k,j+1,n,t[j],c.work,c.span,c.work/(double)c.span);}
                double avg=Bench.mean(t);if(avg<fastest){fastest=avg;best=k;}
            }
            Cost c=model(n,best,new HashMap<>());for(int j=1;j<=3;j++)Bench.row(w,"%d,%d,%d,%d,%.6f,%d,%d,%.8f",1,best,j,n,sort(original,expected,1,best),c.work,c.span,c.work/(double)c.span);
        }
    }
}
