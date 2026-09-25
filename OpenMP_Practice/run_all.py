#!/usr/bin/env python3
"""Compile and run reference labs, preserving actual hardware and raw measurements."""
import argparse, datetime as dt, json, os, platform, re, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def command(*args):
    try:
        p=subprocess.run(args, capture_output=True,text=True,check=True)
        return (p.stdout or p.stderr).strip()
    except (OSError,subprocess.CalledProcessError): return "Not reported"

def hardware(quick):
    result={'run_started':dt.datetime.now().astimezone().isoformat(timespec='seconds'), 'mode':'quick' if quick else 'full', 'os':platform.platform(),'architecture':platform.machine(),'java':command('java','-version'),'javac':command('javac','-version'),'logical_threads':os.cpu_count()}
    if platform.system()=='Darwin':
        keys=['machdep.cpu.brand_string','hw.physicalcpu','hw.logicalcpu','hw.cachelinesize','hw.l1dcachesize','hw.l1icachesize','hw.l2cachesize','hw.l3cachesize','hw.nperflevels']
        for i in range(4):
            keys.extend(f'hw.perflevel{i}.{key}' for key in ('name','physicalcpu','logicalcpu','l1dcachesize','l1icachesize','l2cachesize','cpusperl2'))
        vals={k:command('sysctl','-n',k) for k in keys}
        result.update(cpu=vals['machdep.cpu.brand_string'],physical_cores=vals['hw.physicalcpu'],logical_threads=vals['hw.logicalcpu'],cache_line=vals['hw.cachelinesize'],sysctl=vals)
    else:
        ls=command('lscpu'); result['lscpu']=ls;result['caches']=command('lscpu','--caches')
        def match(key):
            m=re.search(r'^'+re.escape(key)+r':\s*(.*)$',ls,re.M);return m.group(1).strip() if m else 'Not reported'
        result['cpu']=match('Model name'); result['physical_cores']=int(match('Core(s) per socket'))*int(match('Socket(s)')) if match('Core(s) per socket').isdigit() and match('Socket(s)').isdigit() else 'Not reported'
        result['cache_line']=command('getconf','LEVEL1_DCACHE_LINESIZE')
    return result

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--quick',action='store_true',help='Reduced workloads for a smoke test only');parser.add_argument('--observe',action='store_true',help='Run Lab 1 for Activity Monitor screenshot');a=parser.parse_args()
    os.chdir(ROOT);build=ROOT/'build';build.mkdir(exist_ok=True);out=ROOT/'results';out.mkdir(exist_ok=True)
    subprocess.run(['javac','-d',str(build),'Bench.java',*[str(p.relative_to(ROOT)) for p in sorted(ROOT.glob('lab*/Lab*.java'))]],check=True)
    if a.observe: subprocess.run(['java','-cp',str(build),'Lab1','observe'],check=True);return
    # Keep smoke measurements separate from full measurements, to avoid mixing modes.
    if a.quick:
        out=ROOT/'quick_test';out.mkdir(exist_ok=True)
        work=out; raw=out/'results';raw.mkdir(exist_ok=True)
    else: work=ROOT;raw=out
    hw=hardware(a.quick);(raw/'hardware.json').write_text(json.dumps(hw,indent=2),encoding='utf8')
    line=str(hw['cache_line']);line=line if line.isdigit() and int(line)>0 else '128'
    with (raw/'lab1_order.txt').open('w',encoding='utf8') as log:
        for i in range(1,11):
            print(f'Lab 1 order run {i}/10',flush=True)
            log.write(f'Run {i}: separate JVM invocation\n')
            proc=subprocess.run(['java','-cp',str(build),'Lab1','order'],cwd=work,capture_output=True,text=True,check=True)
            log.write(proc.stdout+'\n');print(proc.stdout,end='',flush=True)
    for i in range(1,7):
        print(f'\n=== LAB {i} ===',flush=True)
        args=['java','-Xmx2g',f'-Dquick={str(a.quick).lower()}',f'-Dcache.line={line}','-cp',str(build),f'Lab{i}']
        with (raw/f'lab{i}_stdout.txt').open('w',encoding='utf8') as log:
            with subprocess.Popen(args,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1) as proc:
                for l in proc.stdout: print(l,end='',flush=True);log.write(l)
                if proc.wait(): raise SystemExit(f'Lab {i} failed; inspect log.')
    print(f'All experiments completed. Raw data: {raw}')
    subprocess.run([sys.executable,str(ROOT/'make_report.py'),str(raw)],check=True)
if __name__=='__main__':main()
