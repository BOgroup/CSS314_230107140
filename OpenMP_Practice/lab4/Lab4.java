import java.io.*;
import java.lang.invoke.*;
import java.util.*;

/** Lab 4: independent array elements, host-aware padding, private accumulation. */
public class Lab4 {
    static final VarHandle VH=MethodHandles.arrayElementVarHandle(long[].class);
    static final int LINE=Integer.getInteger("cache.line",128);
    static final int STRIDE=Math.max(16,(LINE+7)/8);
    static double run(String mode,int p,int n)throws Exception{
        int stride=mode.equals("packed")?1:STRIDE;
        long[] array=new long[p*stride];long start=System.nanoTime();
        Bench.team(p,r->{int index=r*stride;
            if(mode.equals("local")){long x=0;for(int i=0;i<n;i++)x++;array[index]=x;}
            else for(int i=0;i<n;i++){
                // Opaque element accesses (not volatile reference): keep memory traffic visible.
                long x=(long)VH.getOpaque(array,index);VH.setOpaque(array,index,x+1);
            }
        });double ms=Bench.ms(start);
        for(int r=0;r<p;r++)Bench.require(array[r*stride]==n,"independent counter");
        return ms;
    }
    public static void main(String[] args)throws Exception{
        int n=Bench.QUICK?100_000:100_000_000;
        for(String mode:new String[]{"packed","padded","local"})run(mode,4,100_000);
        try(PrintWriter w=Bench.csv("lab4.csv","mode,threads,trial,increments_per_thread,stride_bytes,cache_line_bytes,ms")){
            for(int p:Bench.THREADS)for(String mode:new String[]{"packed","padded","local"}){
                double ms=run(mode,p,n);Bench.row(w,"%s,%d,1,%d,%d,%d,%.6f",mode,p,n,mode.equals("packed")?8:STRIDE*8,LINE,ms);}
        }
    }
}
