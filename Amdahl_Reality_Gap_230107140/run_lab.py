#!/usr/bin/env python3
"""Compile native C/OpenMP, run real experiments and preserve all raw timings."""
import argparse, csv, datetime as dt, glob, json, os, platform, shutil, subprocess, sys, tarfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent


def call(args, **kwargs):
    return subprocess.run(args, text=True, check=True, **kwargs)


def query(args):
    p = subprocess.run(args, text=True, capture_output=True)
    return p.stdout.strip() if p.returncode == 0 else "Not reported"


def sysctl(key):
    return query(["sysctl", "-n", key])


def number(v, default):
    try: return int(v)
    except (ValueError, TypeError): return default


def compiler():
    candidates = ([os.environ["CC"]] if os.environ.get("CC") else [])
    for base in ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"]:
        candidates.extend(sorted(glob.glob(base+"/gcc-[0-9]*"),key=lambda p:number(p.rsplit("-",1)[-1],0),reverse=True))
    candidates.append(shutil.which("gcc") or "gcc")
    for c in candidates:
        if not shutil.which(c): continue
        version = query([c,"--version"])
        if "clang" not in version.lower() and "not reported" not in version.lower(): return c,version
    raise SystemExit("GNU GCC with OpenMP was not found. On macOS install it with: brew install gcc (requires Homebrew). Then rerun.")


def hardware(out):
    mac = platform.system() == "Darwin"
    if mac:
        raw = subprocess.run(["sysctl","-a"],text=True,capture_output=True).stdout
        lines = [line for line in raw.splitlines() if line.startswith(("machdep.cpu", "hw.ncpu", "hw.l"))]
        (out/"hw_info.txt").write_text("\n".join(lines)+"\n")
        physical = number(sysctl("hw.physicalcpu"),os.cpu_count() or 1)
        logical = number(sysctl("hw.logicalcpu"),os.cpu_count() or 1)
        levels=[]
        for j in range(number(sysctl("hw.nperflevels"),0)):
            prefix=f"hw.perflevel{j}."
            levels.append({key:sysctl(prefix+key) for key in ["name","physicalcpu","logicalcpu","l1dcachesize","l1icachesize","l2cachesize","cpusperl2"]})
        return dict(cpu=sysctl("machdep.cpu.brand_string"), model=sysctl("hw.model"), os="macOS "+platform.mac_ver()[0],kernel=platform.release(), architecture=platform.machine(),physical=physical,logical=logical,cache_line=sysctl("hw.cachelinesize"),l1d=sysctl("hw.l1dcachesize"),l1i=sysctl("hw.l1icachesize"),l2=sysctl("hw.l2cachesize"),l3=sysctl("hw.l3cachesize"),levels=levels)
    raw=query(["lscpu"]); (out/"hw_info.txt").write_text(raw+"\n")
    fields=dict(line.split(":",1) for line in raw.splitlines() if ":" in line)
    val=lambda k:fields.get(k,"Not reported").strip()
    logical=os.cpu_count() or 1
    physical=number(val("Core(s) per socket"),logical)*number(val("Socket(s)"),1)
    line=query(["getconf","LEVEL1_DCACHE_LINESIZE"])
    return dict(cpu=val("Model name"),model="Not reported",os=platform.system(),kernel=platform.release(),architecture=platform.machine(),physical=physical,logical=logical,cache_line=line,l1d=val("L1d cache"),l1i=val("L1i cache"),l2=val("L2 cache"),l3=val("L3 cache"),levels=[])


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--student-id",default="230107140")
    ap.add_argument("--quick",action="store_true",help="Small smoke test only; not valid submission data")
    args=ap.parse_args()
    if not args.student_id.isdigit() or len(args.student_id)<4: ap.error("numeric student ID required")
    n=20000 if args.quick else 10_000_000+int(args.student_id[-4:])*1000
    out=ROOT/("quick_results" if args.quick else "results");out.mkdir(exist_ok=True)
    build=ROOT/"build";build.mkdir(exist_ok=True)
    info=hardware(out)
    cc,version=compiler(); info["compiler"]=version.splitlines()[0]
    for src in ["collatz_seq","collatz"]:
        call([cc,"-O2","-Wall","-Wextra","-std=c11","-fopenmp",str(ROOT/(src+".c")),"-o",str(build/src)])
    probe=call([str(build/"collatz"),"--probe"],capture_output=True).stdout.strip().split(",")
    info.update(omp_max_threads=int(probe[0]),omp_num_procs=int(probe[1]),openmp_macro=probe[2],timer_resolution_s=float(probe[3]),student_id=args.student_id,n=n,quick=args.quick,started_at=dt.datetime.now().astimezone().isoformat())
    (out/"hardware.json").write_text(json.dumps(info,indent=2)+"\n")
    limit=min(info["physical"],info["omp_num_procs"],256)
    if args.quick:limit=min(limit,4)
    if limit<2:raise SystemExit("At least two usable cores are needed for the worksheet fit.")
    upper=min(info["logical"],info["omp_num_procs"],16)
    if args.quick:upper=min(upper,4)
    # Include 16 only when supported; otherwise use the machine maximum.
    sweep=sorted({k for k in [1,2,4,8,upper] if k<=upper})
    fields="phase variant schedule chunk threads_requested threads_actual run n seconds max_steps checksum hits thread_steps thread_active_s work_imbalance timestamp_utc".split()
    ref=None
    print(f"Host: {info['cpu']} | physical={info['physical']} | logical={info['logical']} | N={n:,}",flush=True)
    with (out/"results.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        def run(phase,variant,sched,chunk,k):
            nonlocal ref
            cmd=[str(build/"collatz_seq"),str(n)] if phase=="sequential" else [str(build/"collatz"),str(n),str(k),variant,sched,str(chunk)]
            print(f"Running {phase}: {variant}, {sched}({chunk}), k={k}",flush=True)
            proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True)
            count=0
            for line in proc.stdout:
                a=line.strip().split(","); assert len(a)==9,line
                r,actual,secs,mx,checksum,hits,work,active,stamp=a
                assert int(actual)==k, f"Expected {k} OpenMP threads, got {actual}"
                key=(mx,checksum,hits,sum(map(int,work.split(";"))))
                if ref is None:ref=key
                assert key==ref,f"Result mismatch: {key} != {ref}"
                ws=list(map(int,work.split(";")))
                assert len(ws)==k and len(active.split(";"))==k
                imbalance=(max(ws)-min(ws))/(sum(ws)/len(ws)) if sum(ws) else 0
                writer.writerow(dict(zip(fields,[phase,variant,sched,chunk,k,actual,r,n,secs,mx,checksum,hits,work,active,f"{imbalance:.9f}",dt.datetime.fromtimestamp(int(stamp),dt.timezone.utc).isoformat()])))
                f.flush();count+=1
                print(f"  Run {r}: {float(secs):.6f} s | max={mx} | checksum={checksum} | hits={hits}",flush=True)
            if proc.wait()!=0 or count!=3:raise RuntimeError(f"Experiment failed: {cmd}")
        run("sequential","serial","none",0,1)
        for k in sweep:run("scaling","reduction","static",0,k)
        for variant in ["packed","reduction"]:run("sharing",variant,"static",0,limit)
        for sched,chunk in [("static",0),("static",1000),("dynamic",100),("dynamic",10000),("guided",0)]:run("scheduling","reduction",sched,chunk,limit)
    print("All native experiments finished. Cross-variant checks passed.",flush=True)
    call([sys.executable,str(ROOT/"make_report.py"),str(out)])
    if not args.quick:
        archive=ROOT.parent/f"lab1_{args.student_id}.tar.gz"
        with tarfile.open(archive,"w:gz") as t:
            for name in ["collatz.c","collatz_seq.c","collatz_common.h","run_lab.py","make_report.py","README.md","requirements.txt"]:
                t.add(ROOT/name,arcname=f"lab1_{args.student_id}/{name}")
            for path in sorted(out.iterdir()):
                if path.is_file():t.add(path,arcname=f"lab1_{args.student_id}/{path.name}")
        print(f"Submission archive: {archive}")
    else:print("Quick test only. Do not submit these measurements.")

if __name__=="__main__":main()
