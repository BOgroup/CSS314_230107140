"""Shared timing, kernel telemetry, calibration and JSONL utilities (stdlib only)."""
import argparse
import getpass
import hashlib
import json
import math
import multiprocessing as mp
import os
import platform
import resource
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKERS = (1, 2, 4, 8)
NS = 1_000_000_000

@lru_cache(maxsize=1)
def machine():
    try:
        login = os.getlogin()
    except OSError:
        login = getpass.getuser()
    physical = None
    try:
        if sys.platform == "darwin":
            physical = int(subprocess.check_output(["sysctl", "-n", "hw.physicalcpu"], stderr=subprocess.DEVNULL))
        elif sys.platform.startswith("linux"):
            cores = set()
            for cpu in Path("/sys/devices/system/cpu").glob("cpu[0-9]*"):
                try:
                    topo = cpu / "topology"
                    cores.add(((topo / "physical_package_id").read_text().strip(), (topo / "core_id").read_text().strip()))
                except OSError:
                    continue
            physical = len(cores) or None
    except (OSError, ValueError, subprocess.CalledProcessError):
        pass
    affinity_count = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
    return {"hostname": os.uname().nodename, "login": login,
            "system": platform.system(), "release": platform.release(),
            "architecture": platform.machine(), "logical_cpus": os.cpu_count(),
            "physical_cores": physical, "affinity_cpu_count": affinity_count,
            "python": platform.python_version()}


def seed_for(worker_id):
    m = machine()
    return int(hashlib.sha256(f"{m['hostname']}:{m['login']}:{worker_id}".encode()).hexdigest(), 16)


def snapshot():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return {"pid": os.getpid(), "ru_utime": r.ru_utime,
            "ru_stime": r.ru_stime, "ru_maxrss": r.ru_maxrss,
            "ru_maxrss_unit": "bytes" if sys.platform == "darwin" else "KiB",
            "peak_rss_bytes": r.ru_maxrss if sys.platform == "darwin" else 1024*r.ru_maxrss,
            "ru_nvcsw": r.ru_nvcsw, "ru_nivcsw": r.ru_nivcsw}


def telemetry(before, after):
    return {"pid": after["pid"], "before": before, "after": after,
            "cpu_user_s": after["ru_utime"]-before["ru_utime"],
            "cpu_system_s": after["ru_stime"]-before["ru_stime"],
            "ru_maxrss": after["ru_maxrss"], "ru_maxrss_unit": after["ru_maxrss_unit"],
            "peak_rss_bytes": after["peak_rss_bytes"],
            "ru_nvcsw": after["ru_nvcsw"]-before["ru_nvcsw"],
            "ru_nivcsw": after["ru_nivcsw"]-before["ru_nivcsw"]}


def timed_worker(fn, args):
    before = snapshot()
    start = time.perf_counter_ns()
    result = fn(*args)
    end = time.perf_counter_ns()
    t = telemetry(before, snapshot())
    t.update({"start_ns": start, "end_ns": end, "elapsed_s": (end-start)/NS})
    return result, t


_READY = None

def pool_init(barrier):
    global _READY
    _READY = barrier


def ready():
    _READY.wait(timeout=180)
    return os.getpid()


def begin():
    return time.time_ns(), time.perf_counter_ns(), snapshot()


def finish(task, p, base, size, mode, marks, started, digest, worker_stats, extra=None):
    epoch_start, t0, parent_before = started
    t1, t2, t3 = marks
    setup, parallel, reduce = (t1-t0)/NS, (t2-t1)/NS, (t3-t2)/NS
    wall = (t3-t0)/NS
    parent = telemetry(parent_before, snapshot())
    stats = sorted(worker_stats, key=lambda w: w["pid"])
    if len({s['pid'] for s in stats}) != p or len(stats) != p:
        raise RuntimeError(f"Expected {p} distinct workers, got {[s['pid'] for s in stats]}")
    row = {"schema_version": 1, "task": task, "mode": mode, "p": p,
           "base_size": base, "size_per_worker": size if task != 4 else None,
           "total_size": p*size if task != 4 else size,
           "work_ratio": p if task != 4 else size*(size-1)/(base*(base-1)),
           "machine": machine(), "parent_pid": os.getpid(),
           "worker_pids": [s['pid'] for s in stats], "parent_resource": parent,
           "worker_resources": stats,
           "epoch_start_ns": epoch_start, "epoch_end_ns": time.time_ns(),
           "start_ns": t0, "setup_end_ns": t1, "parallel_end_ns": t2, "end_ns": t3,
           "Tsetup": setup, "Tparallel": parallel, "Treduce": reduce, "Tp": wall,
           "alpha_p": (setup+reduce)/wall,
           "alpha_reduce_only": reduce/wall,
           "sha256": digest}
    row["Sscaled"] = p-row["alpha_p"]*(p-1)
    if extra:
        row.update(extra)
    return row


def pool_trial(task, p, base, kernel, reducer):
    started = begin()
    ctx = mp.get_context("spawn")
    barrier = ctx.Barrier(p)
    with ProcessPoolExecutor(max_workers=p, mp_context=ctx,
                             initializer=pool_init, initargs=(barrier,)) as pool:
        ready_pids = [f.result() for f in [pool.submit(ready) for _ in range(p)]]
        if len(set(ready_pids)) != p:
            raise RuntimeError("Worker pool startup failed")
        t1 = time.perf_counter_ns()
        # The same barrier ensures even tiny smoke workloads run on p distinct PIDs.
        futures = [pool.submit(run_synced, kernel, (base, i)) for i in range(p)]
        results = [f.result() for f in futures]
        t2 = time.perf_counter_ns()
        digest, extra = reducer([r[0] for r in results])
    t3 = time.perf_counter_ns()
    return finish(task, p, base, base, "default", (t1,t2,t3), started,
                  digest, [r[1] for r in results], extra)


def run_synced(fn, args):
    _READY.wait(timeout=180)
    return timed_worker(fn, args)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def append_json(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True, allow_nan=False)+"\n")
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def calibrate(task, trial, initial, target, lower, upper, exponent=1, minimum=1, maximum=None, mode="default"):
    """Use measured single-worker trials; no sleeps or synthetic timing."""
    path = ROOT / "calibration" / f"task{task}.jsonl"
    history = read_jsonl(path)
    m = machine()
    if history:
        if any(h["machine"] != m for h in history):
            raise RuntimeError("Calibration belongs to a different machine")
        if lower <= history[-1]["Tp"] <= upper:
            return history[-1]["base_size"]
    size = max(minimum, initial)
    if maximum is not None:
        size = min(size, maximum)
    for attempt in range(12):
        print(f"Task {task}: calibrating p=1, size={size:,}", flush=True)
        row = trial(1, size, mode)
        append_json(path, row)
        elapsed = row["Tp"]
        print(f"  measured {elapsed:.3f}s; target {lower}-{upper}s", flush=True)
        if lower <= elapsed <= upper:
            return size
        factor = min(20.0, max(0.1, (target/max(elapsed, 0.001))**(1/exponent)))
        new = max(minimum, int(round(size*factor)))
        if maximum is not None:
            new = min(new, maximum)
        if new == size:
            raise RuntimeError("Calibration cannot reach target within safe workload bounds")
        size = new
    raise RuntimeError("Calibration did not converge; check system load and available resources")


def run_task(task, trial, calibration, repetitions=2, modes=("default",)):
    parser = argparse.ArgumentParser(description=f"Run Task {task} weak-scaling trials")
    parser.add_argument("--smoke", action="store_true", help="Tiny tests; never write submission logs")
    args = parser.parse_args()
    if args.smoke:
        smoke_size = {1: 128, 2: 1024, 3: 256, 4: 12}[task]
        for p in WORKERS:
            rows = [trial(p, smoke_size, mode) for mode in modes]
            if task == 4 and rows[0]['sha256'] != rows[1]['sha256']:
                raise RuntimeError("N-body smoke hash mismatch")
            print(f"SMOKE ONLY: task={task} p={p} modes={','.join(modes)} OK", flush=True)
        return
    path = ROOT / "logs" / f"task{task}.jsonl"
    rows = read_jsonl(path)
    expected = [(p, mode, n) for p in WORKERS for mode in modes for n in range(1, repetitions+1)]
    existing = [(r['p'],r['mode'],r['trial']) for r in rows]
    if existing != expected[:len(existing)]:
        raise RuntimeError(f"Unexpected or duplicate trial sequence in {path}")
    if rows:
        base = rows[0]['base_size']
        if any(r['machine'] != machine() or r['base_size'] != base for r in rows):
            raise RuntimeError("Existing logs do not match current machine or workload")
        if base != calibration():
            raise RuntimeError("Existing logs do not match accepted calibration")
    else:
        base = calibration()
    baselines = {r['mode']: r['Tp'] for r in rows if r['p']==1 and r['trial']==1}
    for p, mode, n in expected[len(rows):]:
        print(f"Task {task}: p={p}, mode={mode}, trial={n}, base={base:,}", flush=True)
        row = trial(p, base, mode)
        row['trial'] = n
        if p == 1 and n == 1:
            baselines[mode] = row['Tp']
        row['baseline_T1'] = baselines[mode]
        row['Eweak'] = baselines[mode]/row['Tp']
        append_json(path, row)
        print(f"  Tp={row['Tp']:.3f}s alpha={row['alpha_p']:.5f} Eweak={row['Eweak']:.4f} Sscaled={row['Sscaled']:.4f}", flush=True)
    print(f"Task {task} complete: {path.name}", flush=True)
