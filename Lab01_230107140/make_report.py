#!/usr/bin/env python3
"""Create the annotated Word submission from locally collected measurements."""
import argparse
import json
import math
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

HERE = Path(__file__).resolve().parent
OUT = HERE/'results'
NAVY = '142A47'
BLUE = '245891'


def size(n):
    if n is None or n == '': return 'Not reported'
    n = int(n)
    if n == 0: return '0 (reported)'
    return f'{n/1048576:g} MiB' if n >= 1048576 else f'{n/1024:g} KiB'


def hz(n):
    return f'{n/1e9:.3g} GHz' if n else 'Not exposed by OS'


def present(n):
    return str(n) if n is not None and n != '' else 'Not reported'


def shade(cell, fill):
    pr = cell._tc.get_or_add_tcPr(); e=OxmlElement('w:shd'); e.set(qn('w:fill'), fill); pr.append(e)


def table(doc, headers, rows, widths=None):
    t=doc.add_table(rows=1, cols=len(headers))
    t.style='Table Grid'; t.alignment=WD_TABLE_ALIGNMENT.CENTER
    if widths:
        t.autofit=False
        for c,w in zip(t.columns,widths): c.width=Inches(w)
    for i, row in enumerate([headers]+list(rows)):
        cells=t.rows[0].cells if i==0 else t.add_row().cells
        for j,(cell,value) in enumerate(zip(cells,row)):
            if widths: cell.width=Inches(widths[j])
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.text=str(value)
            for p in cell.paragraphs:
                p.paragraph_format.space_before=Pt(3); p.paragraph_format.space_after=Pt(3)
                p.paragraph_format.line_spacing=1.05
                if len(headers)>3: p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.font.size=Pt(9.5 if len(headers)>3 else 10)
                    if i==0: r.bold=True; r.font.color.rgb=RGBColor.from_string('FFFFFF')
            if i==0: shade(cell,NAVY)
        trpr=t.rows[i]._tr.get_or_add_trPr(); trpr.append(OxmlElement('w:cantSplit'))
        if i==0: trpr.append(OxmlElement('w:tblHeader'))
    doc.add_paragraph().paragraph_format.space_after=Pt(1)
    return t


def question(doc, title, answer):
    doc.add_heading(title,2); doc.add_paragraph(answer)


def heading(doc,n,title):
    doc.add_heading(f'Task {n} | {title}',1)


def create_report(d, out=OUT, screenshot=None):
    out=Path(out); out.mkdir(exist_ok=True,parents=True)
    doc=Document(); sec=doc.sections[0]
    sec.page_width=Inches(8.5); sec.page_height=Inches(11)
    sec.left_margin=sec.right_margin=Inches(.72); sec.top_margin=sec.bottom_margin=Inches(.7)
    norm=doc.styles['Normal']; norm.font.name='Calibri'; norm.font.size=Pt(11)
    norm.paragraph_format.space_after=Pt(6); norm.paragraph_format.line_spacing=1.12
    for name,sz,col in [('Title',25,NAVY),('Heading 1',18,NAVY),('Heading 2',12,BLUE)]:
        st=doc.styles[name]; st.font.name='Calibri'; st.font.size=Pt(sz); st.font.color.rgb=RGBColor.from_string(col)
        st.font.bold=True; st.paragraph_format.space_before=Pt(8); st.paragraph_format.space_after=Pt(5)
    h=d['hardware']; pcore=h.get('physical'); logical=h.get('logical')
    doc.core_properties.title='Lab Practicum 01: Empirical Parallel Computing'; doc.core_properties.author=d['name']
    doc.add_paragraph('CSS314  /  LAB PRACTICUM 01',style='Subtitle')
    doc.add_heading('Empirical Parallel Computing',0)
    doc.add_paragraph('Silicon Profiling, Multi-Core Scaling Limits, and Concurrency Hazards')
    table(doc,['Student','Student ID','Assigned lesson date'],[[d['name'],d['student_id'],'11 December 2026']],[2.75,1.75,2.56])
    doc.add_paragraph('Actual benchmark started: '+d['started'])
    doc.add_paragraph('Host: '+h['cpu']+' | '+h['architecture']+' | '+h['os']+' '+h.get('os_version','')+' | kernel '+h['kernel'])
    heading(doc,1,'Host Silicon Audit & Flynn\'s Taxonomy')
    l1=f"L1d: {size(h.get('l1d'))}; L1i: {size(h.get('l1i'))}"
    l2=size(h.get('l2'))+' (sysctl-reported cache size; scope not assumed)'
    l3=size(h.get('l3'))
    levels=h.get('levels',[])
    if levels:
        l1='; '.join(f"{x.get('name') or 'Level '+str(i)}: D {size(x.get('l1dcachesize'))}, I {size(x.get('l1icachesize'))}" for i,x in enumerate(levels))
        l2='; '.join(f"{x.get('name') or 'Level '+str(i)}: {size(x.get('l2cachesize'))}"+(f" shared by {x['cpusperl2']} CPUs" if x.get('cpusperl2') else ' (sharing not reported)') for i,x in enumerate(levels))
        if any(x.get('l3cachesize') for x in levels):
            l3 += '; '+ '; '.join(f"{x.get('name') or 'Level '+str(i)}: {size(x.get('l3cachesize'))}" for i,x in enumerate(levels))
    table(doc,['Hardware property','Local reported value'],[
        ['CPU model & architecture',h['cpu']+' / '+h['architecture']],
        ['Nominal / maximum clock',hz(h.get('nominal_hz'))+' / '+hz(h.get('max_hz'))],
        ['Physical / logical cores',f'{present(pcore)} / {present(logical)}'],
        ['L1 data / instruction',l1],['L2 cache',l2],['L3 cache',l3],['SIMD vector extensions',h.get('simd') or 'Not reported']],[2.15,4.91])
    if levels:
        doc.add_paragraph('Performance levels: '+'; '.join(f"{x.get('name') or 'Level '+str(i)}: {present(x.get('physicalcpu'))} physical / {present(x.get('logicalcpu'))} logical CPUs" for i,x in enumerate(levels))+'.')
    doc.add_paragraph('Clock fields are OS-reported nominal and maximum values, not measured real-time boost. Unavailable fields are not estimated. Cache sizes are hardware properties reported by the OS, not cache hit/miss measurements.')
    if h.get('note'): doc.add_paragraph(h['note'])
    question(doc,'Q1.1 | Flynn\'s Taxonomy','SISD: a single thread can run a serial compiler pass or scalar loop on one core (one instruction stream, one data stream). SIMD: a vector instruction can operate on several elements together, for example in matrix or array arithmetic, using the host vector extensions shown above. MIMD: multiple independent threads execute separate instruction streams on different data concurrently when scheduled on different cores. The operating system can also time-slice threads when there are more runnable threads than execution resources.')
    doc.add_page_break()
    heading(doc,2,'Multi-Thread Scaling Benchmark & Contention Wall')
    doc.add_paragraph('Algorithm: fixed-size independent 64-bit integer mixing workload (32 dependent mixing rounds per item), partitioned into disjoint ranges. C++17 std::thread; '+d['compiler']+'.')
    doc.add_paragraph(f"Work: {d['work']:,} items for every run. Build flags: {d['flags']}. Timing uses std::chrono::steady_clock (wall clock), including thread creation, synchronization at start, join, and reduction. The unsigned checksum is identical for all 18 runs: {d['checksum']}.")
    rows=d['scaling']; table(doc,['Threads N','Run 1 (s)','Run 2 (s)','Run 3 (s)','Avg (s)','Speedup','Efficiency'],[
        [r['n'],*[f'{x:.6f}' for x in r['runs']],f"{r['avg']:.6f}",f"{r['speedup']:.3f}x",f"{100*r['efficiency']:.1f}%"] for r in rows],[.79,1.02,1.02,1.02,1.04,1.05,1.12])
    best=min(rows,key=lambda r:r['avg']); prev=rows[0]; sub=None; reverse=None
    for r in rows[1:]:
        ideal=r['n']/prev['n']; gain=r['speedup']/prev['speedup']
        if sub is None and gain < .9*ideal: sub=(prev,r,gain)
        if reverse is None and r['avg'] > prev['avg']: reverse=(prev,r)
        prev=r
    info=f"Peak measured speedup is {best['speedup']:.3f}x at N={best['n']} ({best['avg']:.6f} s). "
    if sub:
        a,b,g=sub; info+=f"The first substantial sub-linear doubling is N={a['n']} to N={b['n']}: the speedup increases by a factor of {g:.3f} instead of 2.0 (threshold: less than 90% of ideal gain). "
    else: info+='No doubling falls below the stated 90%-of-ideal threshold in these measurements. '
    if reverse:
        a,b=reverse; info+=f"The first observed reversal occurs at N={b['n']}, with average time increasing from {a['avg']:.6f} s to {b['avg']:.6f} s. "
    else: info+='No reversal is observed at the tested thread counts. '
    if pcore and logical:
        info+=f"The host has {pcore} physical and {logical} logical CPUs (logical/physical ratio {logical/pcore:.2f}). "
        if logical>pcore: info+='SMT siblings share execution resources; logical threads are not extra physical cores. '
        else: info+='The reported topology has one logical CPU per physical core. '
        if 32>logical: info+='Counts exceeding the logical CPU count oversubscribe the machine and can cause time-slicing. '
    info+='Thread start/join costs and OS scheduling reduce ideal scaling. Shared execution resources and cache pressure may contribute; thermal or frequency limits are possible but were not directly measured. This kernel uses mostly registers and small thread-local state, so cache thrashing is less likely than for large memory-intensive arrays. The timing data alone cannot isolate a single cause.'
    question(doc,'Q2.1 | Scaling saturation and hardware contention',info)
    doc.add_paragraph('Speedup S_N = T_1 / T_N; efficiency E_N = S_N / N. Values are calculated from unrounded measured averages.')
    doc.add_page_break()
    heading(doc,3,'Unsynchronized Shared Counter & Race Condition')
    doc.add_paragraph('Ten C++ threads each increment the same global integer 1,000,000 times. Expected total: 10,000,000. Each run starts with a counter of zero. The start gate coordinates launching threads but does not protect the unlocked counter.')
    table(doc,['Run','Measured output','Error (10,000,000 - output)','Run time (ms)'],[[r['run'],f"{r['count']:,}",f"{r['error']:,}",f"{r['ms']:.3f}"] for r in d['race']],[.7,1.7,2.85,1.81])
    wrong=sum(r['count']!=10_000_000 for r in d['race'])
    question(doc,'Q3.1 | Read-Modify-Write (RMW) window',f"{wrong} of 10 unlocked runs differed from the expected value. An increment is a read-modify-write operation: load the counter, add one, and store the new value. If two cores both read 41 before either writes, both compute 42 and both store 42; one increment is lost. Volatile does not make the operation atomic. In C++, an unsynchronized conflicting access is a data race and has undefined behavior; exact outcomes are not guaranteed, even if a run happens to return 10,000,000.")
    u,l=d['unlocked_avg_ms'],d['locked_avg_ms']; ratio=l/u
    table(doc,['Mode','Mean elapsed time','Correctness'],[['Unlocked (10 runs)',f'{u:.3f} ms',f'{10-wrong}/10 correct'],['Mutex (3 runs)',f'{l:.3f} ms','3/3 correct']],[2.35,2.05,2.66])
    # Avoid nested quote syntax on Python versions prior to 3.12.
    detail='Individual locked times: '+', '.join('{:.3f}'.format(x['ms']) for x in d['locked'])+' ms. '
    if ratio>=1: detail+=f'The mutex implementation was {ratio:.2f}x slower on average. '
    else: detail+=f'The locked/unlocked time ratio was {ratio:.2f} in this run; the expected penalty was not observed. '
    question(doc,'Q3.2 | Synchronization penalty',detail+'The mutex protects the entire increment, so only one thread modifies the counter at a time. Lock acquisition/release, cache-line ownership transfers, waiting and potentially OS wakeups serialize a highly contended operation. The unlocked version performs fewer successful updates and is not a correct alternative. Per-thread counters with a final reduction would usually avoid the shared-counter bottleneck.')
    doc.add_page_break()
    heading(doc,4,'Empirical Amdahl Verification vs. Gustafson')
    t1,t2=rows[0]['avg'],rows[1]['avg']; p=d['p']; seq=1-p
    def quotient(den): return 'Unbounded' if abs(den)<1e-15 else f'{1/den:.4f}x'
    valid=d['amdahl_valid']; warn='' if valid else ' (raw extrapolation; outside valid model range)'
    table(doc,['Quantity','Formula','Measured or calculated value'],[
        ['T1','Mean of N=1 runs',f'{t1:.6f} s'],['T2','Mean of N=2 runs',f'{t2:.6f} s'],
        ['Parallel fraction p','2 (T1 - T2) / T1',f'{p:.6f}'],['Sequential fraction','1 - p',f'{seq:.6f}'],
        ['Amdahl ceiling','1 / (1 - p)',quotient(seq)+warn],['64-core Amdahl','1 / [(1 - p) + p/64]',quotient(seq+p/64)+warn],
        ['64-core Gustafson','(1 - p) + 64p',f'{seq+64*p:.4f}x'+warn]],[2.0,2.25,2.81])
    if not valid:
        doc.add_paragraph('The measured p is outside [0, 1]. This can occur because of measurement noise, overhead, heterogeneous cores or frequency differences. The algebraic outputs above are not physically meaningful speedup predictions; no value was silently clipped. Repeat the benchmark under stable conditions before drawing a theoretical conclusion.')
    question(doc,'Q4.1 | Strong vs. weak scaling','Amdahl assumes a fixed total problem size (strong scaling). Adding cores reduces the parallel portion, but the sequential portion stays fixed, so it imposes a speedup ceiling. Gustafson assumes a growing problem size (scaled/weak-scaling interpretation): when the core count increases, more parallel work can be performed in approximately the same elapsed time. If the parallel fraction is high, scaled speedup approaches linear growth. The two models answer different questions; neither guarantees real 64-core performance. Scheduling, communication, memory bandwidth and synchronization can further reduce actual scaling.')
    doc.add_heading('Submission evidence',2)
    doc.add_paragraph('Source: Lab Practicum 01 handout, Tasks 1–4. Raw host audit and benchmark runs are saved in hardware_audit.json and measurements.json. Source code: benchmark.cpp and run_lab.py.')
    doc.add_paragraph('Actual measurements finished: '+d['finished'])
    if screenshot is None:
        doc.add_paragraph('Terminal screenshot: not yet attached. Capture real Task 2 thread activity using the observation command, then regenerate this document with the screenshot.')
    else:
        doc.add_page_break(); doc.add_heading('Appendix | Task 2 terminal evidence',1)
        doc.add_paragraph('Actual host screenshot of the Task 2 compute kernel executing on eight worker threads; the observation run uses a larger workload only to keep the process visible.')
        from docx.image.image import Image
        img=Image.from_file(str(screenshot)); width=min(6.9,7.9*img.px_width/img.px_height)
        doc.add_picture(str(screenshot),width=Inches(width))
    doc.save(out/'Lab01_Report.docx')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--screenshot',type=Path)
    args=parser.parse_args()
    if args.screenshot and not args.screenshot.is_file(): parser.error('Screenshot does not exist')
    data=json.loads((OUT/'measurements.json').read_text())
    create_report(data,OUT,args.screenshot)
    print('Saved',OUT/'Lab01_Report.docx')
