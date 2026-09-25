#!/usr/bin/env python3
"""Convert measured CSVs into a Word practice report. No timings are generated here."""
import csv, json, statistics as st, sys, math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

root=Path(__file__).resolve().parent
out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'results'
plots=out/'plots';plots.mkdir(parents=True,exist_ok=True)
hw=json.loads((out/'hardware.json').read_text());quick=hw['mode']=='quick'

def load(name):
    with (out/name).open(newline='') as f:return list(csv.DictReader(f))
def select(rows,**kwargs):return [r for r in rows if all(str(r[k])==str(v) for k,v in kwargs.items())]
def avg(rows,key='ms'):return st.mean(float(r[key]) for r in rows)
def f(v,n=3):return f'{v:.{n}f}'
def chart(name,x,series,xlab,ylab,logx=False,logy=False):
    fig,ax=plt.subplots(figsize=(7.0,2.7),layout='constrained');
    for label,y in series: ax.plot(x,y,marker='o',linewidth=1.7,label=label)
    if logx:ax.set_xscale('log')
    if logy:ax.set_yscale('log')
    ax.set_xlabel(xlab);ax.set_ylabel(ylab);ax.grid(alpha=.23)
    if len(series)>1:ax.legend(fontsize=8)
    fig.savefig(plots/name,dpi=200);plt.close(fig);return plots/name

doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11);sec.top_margin=sec.bottom_margin=Inches(.65);sec.left_margin=sec.right_margin=Inches(.72)
normal=doc.styles['Normal'];normal.font.name='Calibri';normal.font.size=Pt(10.5);normal.paragraph_format.space_after=Pt(5)
for name,sz in [('Title',24),('Heading 1',17),('Heading 2',13)]:
    sty=doc.styles[name];sty.font.name='Calibri';sty.font.size=Pt(sz);sty.font.color.rgb=RGBColor.from_string('16334C')
    sty.paragraph_format.space_before=Pt(9);sty.paragraph_format.space_after=Pt(6)
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT;run=footer.add_run('OpenMP practice | ');run.font.size=Pt(9);fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)

def para(s):doc.add_paragraph(s)
def h(s):doc.add_heading(s,2)
def page(title):doc.add_page_break();doc.add_heading(title,1)
def table(headers,rows,widths=None):
    t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid';t.alignment=WD_TABLE_ALIGNMENT.CENTER
    if widths:
        t.autofit=False
        for c,width in zip(t.columns,widths):c.width=Inches(width)
    for ri,row in enumerate([headers]+list(rows)):
        cells=t.rows[0].cells if ri==0 else t.add_row().cells
        if widths:
            for cell,width in zip(cells,widths):cell.width=Inches(width)
        for j,(cell,value) in enumerate(zip(cells,row)):
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3)
            if j>0 and len(str(value))<21:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            r=p.add_run(str(value));r.font.size=Pt(9)
            if ri==0:
                r.bold=True;r.font.color.rgb=RGBColor(255,255,255);sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'16334C');cell._tc.get_or_add_tcPr().append(sh)
        pr=t.rows[ri]._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
        if ri==0:pr.append(OxmlElement('w:tblHeader'))
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t

def pic(path,width=6.75):doc.add_picture(str(path),width=Inches(width));doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER

title=doc.add_paragraph(); title.paragraph_format.space_after=Pt(8); tr=title.add_run('Shared-Memory Concurrency'); tr.bold=True; tr.font.size=Pt(24); tr.font.color.rgb=RGBColor.from_string('16334C')
para('OpenMP paradigms | Java reference experiments | Labs 1–6')
para('Student: ____________________     Student ID: ____________________')
para('Actual execution started: '+hw['run_started'])
para('Run mode: '+('QUICK TEST — reduced inputs, not valid as full lab measurements.' if quick else 'FULL — specified experimental workloads.'))
doc.add_heading('I. System & hardware specifications',1)
vals=[['CPU model',hw['cpu']],['Architecture',hw['architecture']],['Physical cores',hw['physical_cores']],['Logical hardware threads',hw['logical_threads']],['Cache-line bytes',hw['cache_line']],['OS',hw['os']],['Java',hw['java'].splitlines()[0]],['Compiler',hw['javac']]]
if 'sysctl' in hw:
    s=hw['sysctl']
    for i in range(4):
        prefix=f'hw.perflevel{i}.';name=s.get(prefix+'name','Not reported')
        if name=='Not reported':continue
        def size(key):
            value=s.get(prefix+key,'Not reported');return f'{int(value)/1024:g} KiB' if value.isdigit() else value
        vals.append([f'{name} cache',f'L1d {size("l1dcachesize")}; L1i {size("l1icachesize")}; L2 {size("l2cachesize")}; CPUs/L2 {s.get(prefix+"cpusperl2","Not reported")}'])
    vals.append(['L3 cache',s.get('hw.l3cachesize','Not reported')+' bytes' if s.get('hw.l3cachesize','').isdigit() else 'Not reported by macOS'])
else:
    for key in ['L1d cache','L1i cache','L2 cache','L3 cache']:
        for line in hw.get('lscpu','').splitlines():
            if line.startswith(key+':'):vals.append([key,line.split(':',1)[1].strip()])
table(['Property','Observed value'],vals,[2.05,4.95])
doc.add_heading('II. Experimental methodology',1)
para('Wall time: System.nanoTime(); time includes platform-thread or pool startup and join. Warm-up calls precede each experiment. Fixed seeds and fixed input sizes are used where relevant. Arithmetic means summarize repeated trials. Raw files retain individual observations. Lab 4 uses opaque element accesses to prevent replacing the packed and padded loops with a single store; its local scalar loop may be optimized by the JIT. Full cache audit: hardware.json.')

p1=load('lab1.csv');ps=sorted(set(int(r['threads']) for r in p1));team=[avg(select(p1,threads=p),'team_ms') for p in ps];work=[avg(select(p1,threads=p),'work_ms') for p in ps];cpu=[avg(select(p1,threads=p),'process_cpu_pct') for p in ps]
page('III. Empirical results & visualizations');h('Lab 1 | Fork-join and oversubscription')
para(f'10 separate JVM invocations of four-thread teams are logged in lab1_order.txt. The team sweep uses {p1[0]["roots_per_worker"]} square roots per worker; each configuration has three trials. Process CPU percentage can exceed 100% when multiple cores are busy; it is not a per-core OS monitor measurement.')
table(['Threads','Team mean (ms)','Work mean (ms)','Process CPU %'],[[p,f(a),f(b),f(c,1)] for p,a,b,c in zip(ps,team,work,cpu)])
pic(chart('lab1_teams.png',ps,[('Create + join',team),('Work + join',work)],'Platform threads','Mean wall time (ms)',True,True))
para('Task 1.3: attach a real Activity Monitor CPU History screenshot captured during the observation run. Compare changes around the physical and logical core limits using the observed times.')

r2=load('lab2.csv');ps2=[1,2,4,8,16];means=[avg(select(r2,mode='reduction',threads=p)) for p in ps2];speeds=[means[0]/v for v in means];eff=[s/p*100 for s,p in zip(speeds,ps2)]
page('Lab 2 | Midpoint integration');para(f'Race/reduction steps: {select(r2,mode="race")[0]["steps"]}; critical/serial steps: {select(r2,mode="serial")[0]["steps"]}. Each pi value is compared with Math.PI.')
table(['Race threads','Mean pi','Mean absolute error'],[[p,f(avg(select(r2,mode='race',threads=p),'pi'),9),f'{avg(select(r2,mode="race",threads=p),"abs_error"):.3g}'] for p in [1,2,4,8]])
serial=avg(select(r2,mode='serial'));locked=avg(select(r2,mode='critical',threads=4));locked1=avg(select(r2,mode='critical',threads=1));para(f'Critical-section comparison (same step count): plain serial {serial:.3f} ms; locked 1 thread {locked1:.3f} ms; locked 4 threads {locked:.3f} ms. Four-thread overhead versus plain serial = {(locked/serial-1)*100:.2f}%.')
table(['Threads','Mean ms','Speedup','Efficiency'],[[p,f(t),f(s,2),f(e,1)+'%'] for p,t,s,e in zip(ps2,means,speeds,eff)])
pic(chart('lab2_speedup.png',ps2,[('Measured',speeds),('Ideal',ps2)],'Threads','Speedup (×)'))
chart('lab2_efficiency.png',ps2,[('Efficiency',eff)],'Threads','Efficiency (%)')

r3=load('lab3.csv');ps3=[2,4,8,16];cs=[1,16,64,256]
page('Lab 3 | Mandelbrot scheduling');para(f'Image: {r3[0]["width"]} × {r3[0]["height"]}, maximum {r3[0]["max_iter"]} recurrence steps per pixel. Static cyclic and dynamic rows: 3 trials per cell. Every output is compared element-by-element with a serial image.')
for mode in ['static','dynamic']:
    h(mode.title()+' — mean milliseconds');table(['P / chunk']+cs,[[p]+[f(avg(select(r3,mode=mode,threads=p,chunk=c)),2) for c in cs] for p in ps3])
fig,axs=plt.subplots(1,2,figsize=(7,2.8),layout='constrained');matrices=[[[avg(select(r3,mode=m,threads=p,chunk=c)) for c in cs] for p in ps3] for m in ['static','dynamic']];hi=max(v for m in matrices for row in m for v in row);lo=min(v for m in matrices for row in m for v in row)
for ax,m,title in zip(axs,matrices,['Static','Dynamic']):
    im=ax.imshow(m,vmin=lo,vmax=hi,cmap='viridis',aspect='auto');ax.set_xticks(range(4),cs);ax.set_yticks(range(4),ps3);ax.set_xlabel('Rows / chunk');ax.set_ylabel('Threads');ax.set_title(title)
fig.colorbar(im,ax=axs,label='Mean ms',shrink=.85);fig.savefig(plots/'lab3_heatmap.png',dpi=200);plt.close(fig);pic(plots/'lab3_heatmap.png')
para('Load imbalance = (max work − min work) / average work, based on actual escape iterations, not row count. Individual rank measurements are saved in lab3_rank_work.csv.')

page('Lab 3 | Work distribution');h('Mean load imbalance (static and dynamic)')
for mode in ['static','dynamic']:
    para(mode.title());table(['P / chunk']+cs,[[p]+[f(avg(select(r3,mode=mode,threads=p,chunk=c),'imbalance'),3) for c in cs] for p in ps3])
h('Supplementary block and guided comparisons');table(['Threads','Block ms','Block imbalance','Guided ms','Guided imbalance'],[[p,f(avg(select(r3,mode='block',threads=p)),2),f(avg(select(r3,mode='block',threads=p),'imbalance'),2),f(avg(select(r3,mode='guided',threads=p)),2),f(avg(select(r3,mode='guided',threads=p),'imbalance'),2)] for p in ps3])
for mode in ['static','dynamic']:
    chart('lab3_'+mode+'_chunks.png',cs,[(f'{p} threads',[avg(select(r3,mode=mode,threads=p,chunk=c)) for c in cs]) for p in ps3],'Rows per chunk','Mean ms',True)
para('The guided example uses a decreasing chunk size with a minimum of 16 rows. The static block experiment makes contiguous-row stragglers visible. Use the raw rank file to identify the actual stragglers.')

r4=load('lab4.csv');ps4=[1,2,4,8,16];modes=['packed','padded','local'];series4=[(mode,[avg(select(r4,mode=mode,threads=p)) for p in ps4]) for mode in modes]
page('Lab 4 | Cache coherence and false sharing');para(f'Each worker performs {r4[0]["increments_per_thread"]} increments. Packed stride: 8 bytes. Padded stride: {select(r4,mode="padded")[0]["stride_bytes"]} bytes. One full timed trial per configuration after warm-up. All counters are validated.')
table(['Threads','Packed ms','Padded ms','Local ms','Packed/padded'],[[p,f(a),f(b),f(c),f(a/b,2)+'×'] for p,a,b,c in zip(ps4,series4[0][1],series4[1][1],series4[2][1])])
pic(chart('lab4_false_sharing.png',ps4,series4,'Threads','Wall time (ms)',True,True))
para('Linux-only perf cache counters are not inferred from elapsed time. On macOS the manual’s Linux perf command is not applicable. The local loop may be simplified by JIT compilation; compare packed against padded to isolate the layout effect more directly.')
h('MESI diagram (illustrative 64-byte line)');table(['Action','Core 0','Core 1'],[['Both read different longs','S','S'],['Core 0 writes a0','M','I'],['Core 1 writes a1','I','M'],['Core 0 writes again','M','I']])
para('The actual host cache line size is reported in Section I. MESI is an illustrative coherence model, not a direct measurement of the Apple coherence implementation.')

r5=load('lab5.csv');p=max(int(r['threads']) for r in r5);ks=sorted(set(int(r['cutoff']) for r in select(r5,threads=p)));times=[avg(select(r5,threads=p,cutoff=k)) for k in ks];best=ks[times.index(min(times))];one=avg(select(r5,threads=1,cutoff=best));model=select(r5,threads=p,cutoff=best)[0]
page('Lab 5 | Recursive merge sort');para(f'Input: {r5[0]["n"]} integers. Pool parallelism: {p}. Same seeded input and preallocated merge buffer for every run. Three trials per cutoff; the output is compared with Arrays.sort.')
table(['Cutoff K','Mean ms','Model work units','Model span units'],[[k,f(t),select(r5,threads=p,cutoff=k)[0]['model_work'],select(r5,threads=p,cutoff=k)[0]['model_span']] for k,t in zip(ks,times)])
pic(chart('lab5_cutoff.png',ks,[('Measured mean',times)],'Cutoff K (log scale)','Mean runtime (ms)',True))
h('Work-span model');para(f'Best measured cutoff: {best}; measured one-worker time T1: {one:.3f} ms. At this cutoff the model gives W = {model["model_work"]} units, D = {model["model_span"]} units, W/D = {float(model["model_parallelism"]):.3f}. Model leaf cost is n ceil(log2 n); each sequential merge costs n units. These units are not measured milliseconds.')
para('W(n)=W(left)+W(right)+n; D(n)=max(D(left),D(right))+n. For cutoff 1, W=Theta(n log n), D=Theta(n), so theoretical parallelism is Theta(log n). The actual JVM sorting and task overhead differ from this simplified model.')

r6=load('lab6.csv');passes=[int(r['passes']) for r in r6]
page('Lab 6 | Bonus pipeline');para(f'{r6[0]["packets"]} frames per configuration, each {r6[0]["side"]} × {r6[0]["side"]}; bounded queues of capacity {r6[0]["queue_capacity"]}. Producer generates frames, filter applies Gaussian blur, consumer computes statistics. One timed stream per filter workload.')
table(['Passes','Packets/s','Mean latency ms','P95 ms','Q1 mean','Q2 mean'],[[r['passes'],f(float(r['packets_per_sec']),1),f(float(r['mean_latency_ms']),2),f(float(r['p95_latency_ms']),2),f(float(r['q1_mean_after_put']),2),f(float(r['q2_mean_after_put']),2)] for r in r6])
pic(chart('lab6_throughput.png',passes,[('Throughput',[float(r['packets_per_sec']) for r in r6])],'Gaussian passes','Packets per second'))
table(['Passes','Producer busy ms','Filter busy ms','Consumer busy ms','Largest busy stage'],[[r['passes']]+[f(float(r[s+'_busy_ms']),2) for s in ('producer','filter','consumer')]+[max(('producer','filter','consumer'),key=lambda s:float(r[s+'_busy_ms']))] for r in r6])
para('Queue occupancy is a sample taken after enqueue, not a time-weighted average. Busy times exclude blocking queue waits. No disk I/O is performed by this synthetic pipeline. Packet statistics and individual latency values are in lab6_packets.csv.')

page('IV. Analytical & discussion responses');para('Prepare your own numbered answers after reviewing the manual and the reference study guide. Use actual evidence from the experiments; distinguish observations from possible explanations.')
qs={1:['Scheduling and observed ordering','Oversubscription and context switching','Implicit barrier and memory visibility','Hardware, kernel and virtual threads'],2:['Read-modify-write and lost updates','Reduction tree depth and work','Amdahl limit for 5% serial work','Coherent hardware atomic primitives'],3:['Fine-grained atomic queue contention','Spatial stragglers and measured rank work','Guided chunk sizing','Static/dynamic/guided selection'],4:['MESI line transitions','Bus bouncing and fixed work per worker','True vs. false sharing','HotSpot @Contended and 128-byte padding'],5:['Task overhead at cutoff 1','Work-stealing deque behavior','Sequential merge span and parallel merge','Loop versus irregular task parallelism']}
for lab,items in qs.items():
    h(f'Lab {lab}')
    for i,item in enumerate(items,1):para(f'{lab}.{i}  {item}: _____________________________________')
page('V. Conclusions & insights');para('Record your own conclusion about the measurements, including the most efficient thread counts, synchronization cost, scheduling trade-offs, cache-layout effect, and the best merge-sort cutoff. Explain deviations from ideal behavior. Include any environmental limitations and reproduction steps.')
for s in ['Observed scaling limit and supporting measurements','Race correctness and synchronization cost','Static versus dynamic scheduling and imbalance','Packed versus padded cache layout','Task cutoff and pipeline bottleneck']:
    h(s);para('________________________________________________________________________\n________________________________________________________________________')
h('Reference material');para('OpenMP Lab Practice Manual, sections 2–8. OpenJDK JEP 142: https://openjdk.org/jeps/142. HotSpot runtime flags: https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/globals.hpp.')
name=out/('Quick_Test_Report.docx' if quick else 'OpenMP_Practice_Report.docx');doc.save(name);print('Report saved:',name)
