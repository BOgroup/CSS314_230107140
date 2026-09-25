import java.io.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

/** Lab 3: static block/cyclic scheduling and dynamic/guided chunk queues. */
public class Lab3 {
    static final int W=Bench.QUICK?160:1920,H=Bench.QUICK?90:1080,MAX=Bench.QUICK?100:1000;
    static int pixel(int px,int py){double cx=(px-W/2.0)*4/W,cy=(py-H/2.0)*4/H,x=0,y=0;int k=0;
        while(x*x+y*y<=4 && k<MAX){double nx=x*x-y*y+cx;y=2*x*y+cy;x=nx;k++;}return k;}
    static long rows(int[] img,int start,int end){long work=0;for(int y=start;y<end;y++)for(int x=0;x<W;x++){int v=pixel(x,y);img[y*W+x]=v;work+=v;}return work;}
    record Result(double ms,int[] image,long[] work){}
    static Result render(String mode,int p,int c)throws Exception{
        int[] img=new int[W*H];long[] work=new long[p];AtomicInteger next=new AtomicInteger();long start=System.nanoTime();
        Bench.team(p,r->{long count=0;
            if(mode.equals("block")){count=rows(img,Bench.begin(r,p,H),Bench.begin(r+1,p,H));}
            else if(mode.equals("static")){for(int y=r*c;y<H;y+=p*c)count+=rows(img,y,Math.min(y+c,H));}
            else if(mode.equals("dynamic")){for(int y;(y=next.getAndAdd(c))<H;)count+=rows(img,y,Math.min(y+c,H));}
            else{while(true){int y=next.get();if(y>=H)break;int size=Math.max(c,(H-y+p-1)/p);int end=Math.min(y+size,H);if(next.compareAndSet(y,end))count+=rows(img,y,end);}}
            work[r]=count;
        });return new Result(Bench.ms(start),img,work);
    }
    static void save(PrintWriter w,PrintWriter ranks,String mode,int p,int c,int k,Result r,int[] expected){
        Bench.require(Arrays.equals(r.image(),expected),"identical Mandelbrot image");
        long min=Arrays.stream(r.work()).min().orElseThrow(),max=Arrays.stream(r.work()).max().orElseThrow(),total=Arrays.stream(r.work()).sum();
        double imb=(max-min)/(total/(double)p);
        Bench.row(w,"%s,%d,%d,%d,%d,%d,%d,%.6f,%.6f,%d",mode,p,c,k,W,H,MAX,r.ms(),imb,total);
        for(int i=0;i<p;i++)ranks.printf(Locale.US,"%s,%d,%d,%d,%d,%d%n",mode,p,c,k,i,r.work()[i]);ranks.flush();
    }
    public static void main(String[] args)throws Exception{
        render("static",4,16);int[] expected=render("block",1,1).image();
        try(PrintWriter w=Bench.csv("lab3.csv","mode,threads,chunk,trial,width,height,max_iter,ms,imbalance,work");PrintWriter ranks=Bench.csv("lab3_rank_work.csv","mode,threads,chunk,trial,rank,escape_iterations")){
            for(int p:new int[]{2,4,8,16}){
                save(w,ranks,"block",p,0,1,render("block",p,1),expected);
                for(int c:new int[]{1,16,64,256})for(String mode:new String[]{"static","dynamic"})for(int k=1;k<=3;k++)save(w,ranks,mode,p,c,k,render(mode,p,c),expected);
                save(w,ranks,"guided",p,16,1,render("guided",p,16),expected);
            }
        }
    }
}
