#!/usr/bin/env python3
"""Build tables, plot and written defense from the native CSV. No synthetic data."""
import csv,json,math,statistics,sys,textwrap
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'results'
h=json.loads((out/'hardware.json').read_text())
rows=list(csv.DictReader((out/'results.csv').open()))
N=h['n']; MOD=1000000007
for r in rows:
    assert int(r['n'])==N
    assert int(r['threads_requested'])==int(r['threads_actual'])
    assert sum(map(int,r['thread_steps'].split(';')))%MOD==int(r['checksum'])
assert len({(r['max_steps'],r['checksum'],r['hits']) for r in rows})==1

def group(phase,**kw):
    a=sorted([r for r in rows if r['phase']==phase and all(str(r[k])==str(v) for k,v in kw.items())],key=lambda r:int(r['run']))
    assert [int(r['run']) for r in a]==[1,2,3],(phase,kw)
    return a

def mean(a,k='seconds'):return statistics.mean(float(r[k]) for r in a[1:])
def f(v):return f'{v:.6f}'
def fmt_bytes(v):
    try: x=int(v)
    except (ValueError,TypeError):return str(v)
    if x<=0:return 'Not reported'
    if x>=1048576:return f'{x/1048576:g} MiB'
    if x>=1024:return f'{x/1024:g} KiB'
    return f'{x} bytes'
seq=group('sequential'); t_seq=mean(seq)
ks=sorted({int(r['threads_actual']) for r in rows if r['phase']=='scaling'})
sc=[group('scaling',threads_actual=k) for k in ks]
p_raw=2*(1-mean(group('scaling',threads_actual=2))/t_seq)
p=min(1,max(0,p_raw)); bounded=p!=p_raw
fit_label='Bounded Amdahl (p clipped)' if bounded else 'Fitted Amdahl'
speed=[t_seq/mean(a) for a in sc]
theory=[1/(1-p+p/k) for k in ks]
gaps=[t-s for t,s in zip(theory,speed)]
sharing=[group('sharing',variant=v) for v in ['packed','reduction']]
share_k=int(sharing[0][0]['threads_actual']); ratio=mean(sharing[0])/mean(sharing[1])
scheds=[('static',0),('static',1000),('dynamic',100),('dynamic',10000),('guided',0)]
slabels=['static','static, 1000','dynamic, 100','dynamic, 10000','guided']
sg=[group('scheduling',schedule=s,chunk=c) for s,c in scheds]
stimes=[mean(a) for a in sg]; best=min(range(len(sg)),key=lambda i:stimes[i]);

def active_range(a):
    v=[list(map(float,r['thread_active_s'].split(';'))) for r in a[1:]]
    return statistics.mean(min(z) for z in v),statistics.mean(max(z) for z in v)

with (out/'summary.csv').open('w',newline='') as fh:
    w=csv.writer(fh);w.writerow(['phase','variant','threads','run1_cold_s','run2_s','run3_s','avg_s','empirical_speedup','theoretical_speedup','reality_gap','throughput_iter_s','work_imbalance','mean_min_active_s','mean_max_active_s'])
    def summary(phase,name,a,se='',th='',gap=''):
        lo,hi=active_range(a);w.writerow([phase,name,a[0]['threads_actual'],*[r['seconds'] for r in a],mean(a),se,th,gap,N/mean(a),mean(a,'work_imbalance'),lo,hi])
    summary('sequential','serial',seq,1)
    for i,a in enumerate(sc):summary('scaling','static reduction',a,speed[i],theory[i],gaps[i])
    for a in sharing:summary('sharing',a[0]['variant'],a)
    for name,a in zip(slabels,sg):summary('scheduling',name,a)

# Required PNG, 300 dpi. The linear ideal has the same worker counts as the tests.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig,ax=plt.subplots(figsize=(8,4.6),layout='constrained')
ax.plot(ks,ks,'--',color='#7b8491',label='Linear ideal')
ax.plot(ks,theory,'s-',color='#bc7030',label=fit_label)
ax.plot(ks,speed,'o-',color='#165b9a',label='Empirical speedup',linewidth=2.4)
ax.set(xlabel='OpenMP worker threads (k)',ylabel='Speedup vs. sequential baseline (x)',xticks=ks,title='Collatz stopping time: observed and modeled scaling')
ax.grid(alpha=.2);ax.legend(loc='best',frameon=False)
fig.savefig(out/'speedup_plot.png',dpi=300);plt.close(fig)

# Standalone PDF using the same installed matplotlib dependency as the previous lab.
NAVY='#152c47';BLUE='#215e95';GRAY='#526173';LIGHT='#edf2f7'
PDF=out/'analysis.pdf'

def new_page(pdf,num,title,sub):
    fig=plt.figure(figsize=(8.27,11.69),facecolor='white')
    fig.text(.075,.955,'CSS314  /  AMDAHL REALITY GAP',color=BLUE,fontsize=10,fontweight='bold')
    fig.text(.075,.918,title,color=NAVY,fontsize=23,fontweight='bold')
    fig.text(.075,.89,sub,color=GRAY,fontsize=10)
    fig.text(.075,.035,f'Student ID {h["student_id"]}  |  {"QUICK TEST - NOT SUBMISSION DATA" if h["quick"] else "Native OpenMP experiment"}',fontsize=8,color=GRAY)
    fig.text(.925,.035,str(num),ha='right',fontsize=8,color=GRAY)
    return fig

def para(fig,y,s,width=91,size=10.4):
    wrapped='\n'.join(textwrap.fill(p,width=width,break_long_words=False,break_on_hyphens=False) for p in s.split('\n'))
    fig.text(.075,y,wrapped,va='top',fontsize=size,color='#263443',linespacing=1.5)
    return y-(wrapped.count('\n')+1)*.0205-.014

def heading(fig,y,s):fig.text(.075,y,s,va='top',fontsize=13,color=BLUE,fontweight='bold');return y-.035

def table(fig,top,height,headers,data,widths,fs=9):
    ax=fig.add_axes([.075,top-height,.85,height]);ax.axis('off')
    tab=ax.table(cellText=data,colLabels=headers,colWidths=widths,cellLoc='center',bbox=[0,0,1,1]);tab.auto_set_font_size(False);tab.set_fontsize(fs)
    for (r,c),cell in tab.get_celld().items():
        cell.set_edgecolor('#c6d0da');cell.set_linewidth(.55);cell.PAD=.07
        if r==0:cell.set_facecolor(NAVY);cell.set_text_props(color='white',weight='bold')
        else:cell.set_facecolor('white');cell.set_text_props(color='#253243')
        if c==0 and r>0:cell.set_text_props(ha='left')
    return top-height-.035

def end(pdf,fig):pdf.savefig(fig);plt.close(fig)

with PdfPages(PDF) as pdf:
    fig=new_page(pdf,1,'System & methodology','Phase 1-2  |  Host configuration and unique workload')
    y=.845
    y=para(fig,y,f'Student: Omar Bazarbek | Student ID: {h["student_id"]}\nActual benchmark start: {h["started_at"]}\nRepository: github.com/BOgroup/CSS314_230107140 (reference only)')
    y=heading(fig,y,'Host hardware')
    hw=[['CPU / architecture',h['cpu']+' / '+h['architecture']],['Laptop model / OS',h['model']+' / '+h['os']],['Kernel',h['kernel']],['Physical / logical cores',f'{h["physical"]} / {h["logical"]}'],['OpenMP max / visible CPUs',f'{h["omp_max_threads"]} / {h["omp_num_procs"]}'],['Cache line size',fmt_bytes(h['cache_line'])],['L1 data / instruction',fmt_bytes(h['l1d'])+' / '+fmt_bytes(h['l1i'])],['L2 / L3',fmt_bytes(h['l2'])+' / '+fmt_bytes(h['l3'])]]
    y=table(fig,y,.205,['Property','Locally reported value'],hw,[.36,.64],fs=9)
    for level in h.get('levels',[]):
        y=para(fig,y,f'{level["name"]}: {level["physicalcpu"]} physical / {level["logicalcpu"]} logical; L1d {fmt_bytes(level["l1dcachesize"])}, L1i {fmt_bytes(level["l1icachesize"])}, L2 {fmt_bytes(level["l2cachesize"])} shared by {level["cpusperl2"]} CPUs.',width=99,size=9.3)
    y=heading(fig,y,'Workload and verification')
    y=para(fig,y,f'N = 10,000,000 + ({int(h["student_id"][-4:])} x 1,000) = {10_000_000+int(h["student_id"][-4:])*1000:,}. Executed N = {N:,}. Each integer follows the exact 3x+1 stopping-time kernel; no memoization. Maximum steps: {seq[0]["max_steps"]}; checksum (mod 1,000,000,007): {seq[0]["checksum"]}; hits (>100 steps): {seq[0]["hits"]}. All variants agree.')
    y=heading(fig,y,'Measurement protocol')
    y=para(fig,y,f'{h["compiler"]}. Flags: -O2 -fopenmp. Timer: omp_get_wtime(); reported tick {h["timer_resolution_s"]:.3g} s. Three trials per configuration in a single process; Run 1 excluded, average Runs 2 and 3. No claim of physically flushed caches. Raw timings and timestamps are in results.csv; thread active times are elapsed loop times, not hardware counter measurements.',width=96,size=9.5)
    assert y>.055,y;end(pdf,fig)

    fig=new_page(pdf,2,'Scaling & Amdahl fit','Phase 3  |  Sequential baseline, measured speedup and reality gap')
    y=.845
    y=para(fig,y,f'Sequential baseline: Run 1 = {f(float(seq[0]["seconds"]))} s; Run 2 = {f(float(seq[1]["seconds"]))} s; Run 3 = {f(float(seq[2]["seconds"]))} s. T_seq = {f(t_seq)} s. The one-worker OpenMP row includes runtime and instrumentation overhead.')
    data=[[str(k),*[f(float(r['seconds'])) for r in a],f(mean(a)),f'{speed[i]:.3f}',f'{theory[i]:.3f}',f'{gaps[i]:+.3f}'] for i,(k,a) in enumerate(zip(ks,sc))]
    y=table(fig,y,.18,['k','Run 1 (s)','Run 2 (s)','Run 3 (s)','Mean (s)','S_emp','S_theo','Delta'],data,[.055,.15,.15,.15,.15,.115,.115,.115],fs=8.2)
    y=para(fig,y,f'S_emp(2) = T_seq / T_2 = {t_seq/mean(group("scaling",threads_actual=2)):.6f}. p = 2[1 - 1/S_emp(2)] = {p_raw:.6f}. '+(f'The raw fit falls outside [0,1]; the physical Amdahl model cannot fit this pair. The displayed curve uses the bounded p = {p:.6f} as an explicitly labeled projection, not an exact fit.' if bounded else f'S_theo(k) = 1 / [(1-p) + p/k], with sequential fraction {1-p:.6f}.')+' Delta = S_theo - S_emp (signed).')
    ax=fig.add_axes([.14,.16,.73,.28]);ax.plot(ks,ks,'--',color='#7b8491',label='Linear ideal');ax.plot(ks,theory,'s-',color='#bc7030',label=fit_label);ax.plot(ks,speed,'o-',color=BLUE,label='Empirical',linewidth=2);ax.set(xlabel='OpenMP threads',ylabel='Speedup (x)',xticks=ks);ax.grid(alpha=.2);ax.legend(frameon=False,fontsize=9)
    # Text above plot must not overlap it.
    assert y>.45,y
    fig.text(.075,.095,f'Best measured speedup: {max(speed):.3f}x at k={ks[speed.index(max(speed))]}.\nTheoretical curves are projections, not measured hardware results.',fontsize=10,color=GRAY,linespacing=1.5)
    end(pdf,fig)

    fig=new_page(pdf,3,'Hardware penalties','Phase 4  |  False sharing and scheduling')
    y=.845
    y=heading(fig,y,'Experiment A: false sharing')
    y=para(fig,y,f'Both variants use {share_k} physical worker threads and identical input, static scheduling, max/checksum calculations and work instrumentation. The packed counters force memory updates; the reduction keeps private counts and combines them at the end.')
    y=table(fig,y,.105,['Variant','Threads','Mean (s)','Iter/s','Penalty'],[[name,str(share_k),f(mean(a)),f'{N/mean(a):,.0f}',f'{mean(a)/mean(sharing[1]):.3f}x'] for name,a in zip(['Packed counters','Reduction'],sharing)],[.26,.12,.21,.24,.17],fs=9)
    y=para(fig,y,f'Packed/reduction time ratio = {ratio:.3f}x. '+('Packed counters were slower in these measurements.' if ratio>1 else 'The packed variant was not slower in these measurements; the expected effect was not established.'))
    y=heading(fig,y,'Experiment B: scheduling and work imbalance')
    data=[]
    for name,a in zip(slabels,sg):
        lo,hi=active_range(a);data.append([name,f(mean(a)),f'{mean(a,"work_imbalance"):.4f}',f'{lo:.4f} - {hi:.4f}'])
    y=table(fig,y,.19,['Schedule','Mean (s)','Work imbalance','Active time min-max (s)'],data,[.28,.18,.22,.32],fs=8.7)
    y=para(fig,y,f'Fastest observed schedule: {slabels[best]} ({stimes[best]:.6f} s). Work imbalance is (maximum thread steps - minimum thread steps) / average thread steps. Active-time ranges average the per-trial minimum and maximum loop time across ranks; they are elapsed-time proxies rather than sampled per-core CPU utilization.',width=93)
    y=para(fig,y,'Each iteration can take a different number of Collatz steps. Static assigns work in advance; dynamic claims chunks through the runtime work queue; guided progressively decreases the chunk size. Full per-thread step counts and times are stored in results.csv.')
    assert y>.055,y;end(pdf,fig)

    fig=new_page(pdf,4,'Technical defense','Phase 5  |  Interpretations of the measured experiments')
    y=.845
    y=heading(fig,y,'Q1. Micro-architectural root cause of false sharing')
    y=para(fig,y,f'The OS reports a cache-line size of {h["cache_line"]} bytes. Independent adjacent 4-byte counters can occupy the same line. Repeated writes by different cores require exclusive ownership of that line and invalidate other cached copies. MESI/MOESI-style coherence explains the resulting transfer traffic; the exact proprietary coherence states on Apple Silicon are not measured here. The observed packed/reduction ratio is {ratio:.3f}x. '+('This is consistent with a sharing penalty, but not proof of specific invalidation counts.' if ratio>1 else 'A slowdown was not demonstrated by this run; timing alone cannot establish invalidation traffic.'))
    y=heading(fig,y,'Q2. SMT saturation and physical core ceilings')
    if h['physical']==h['logical']:
        smt=f'The host reports {h["physical"]} physical and {h["logical"]} logical cores, so there is no extra SMT tier to compare. The sweep ends at {ks[-1]} workers, where speedup is {speed[-1]:.3f}x. On SMT hardware, sibling threads share execution units, caches, and bandwidth; doubling logical workers does not double physical resources. Hybrid core throughput can also differ.'
    else:
        smt=f'The host reports {h["physical"]} physical and {h["logical"]} logical cores. At the highest tested k={ks[-1]}, speedup is {speed[-1]:.3f}x. SMT siblings share execution units, cache and bandwidth. If the sweep does not include both exact core counts, it cannot isolate an SMT-only effect.'
    y=para(fig,y,smt)
    y=heading(fig,y,'Q3. Empirical versus theoretical Amdahl discrepancy')
    y=para(fig,y,f'The two-thread estimate is p = {p_raw:.6f}. At k={ks[-1]}, the displayed model predicts {theory[-1]:.3f}x versus {speed[-1]:.3f}x measured (Delta = {gaps[-1]:+.3f}x). '+('The raw estimate is nonphysical; the plotted bounded model is a reference only. ' if bounded else '')+'Amdahl assumes a constant parallel fraction and no growing parallel overhead. Real limits include unequal per-core throughput or workload tails, runtime synchronization and scheduling overhead, memory/coherence traffic, and frequency changes. These are candidate explanations, not separately measured causes.')
    y=heading(fig,y,'Q4. Scheduling trade-off')
    a,b,c=stimes[2],stimes[3],stimes[0]
    observation=(f'Dynamic(100) was slower than dynamic(10000) by {(a/b-1)*100:.2f}%. More frequent queue claims are a plausible cost.' if a>b else f'Dynamic(100) was faster than dynamic(10000) by {(1-a/b)*100:.2f}%; fine-grained scheduling did not show an overall penalty against the coarse setting.')
    y=para(fig,y,f'Static: {c:.6f} s; dynamic(100): {a:.6f} s; dynamic(10000): {b:.6f} s. {observation} The fastest policy was {slabels[best]}. Large chunks reduce queue operations but can increase the tail of remaining work. These timings do not isolate lock or queue latency directly; compare measured step imbalance and active-time spread before assigning causality.',width=94)
    assert y>.055,y;end(pdf,fig)
print(f'Generated {PDF}, speedup_plot.png, summary.csv')
