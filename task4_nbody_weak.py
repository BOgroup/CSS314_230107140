"""Task 4: 25-step all-pairs N-body simulation, Pool.map vs SharedMemory."""
from array import array
import hashlib
import math
import multiprocessing as mp
from multiprocessing.shared_memory import SharedMemory
import os
import queue
import random
import time
import traceback
from common import begin, calibrate, finish, run_task, seed_for, snapshot, telemetry

STEPS = 25
DT = 0.0001
SOFTENING = 0.01
WIDTH = 6  # x, y, z, vx, vy, vz
_IPC_BARRIER = None


def initial_state(n):
    rng = random.Random(seed_for(0))
    state = array('d')
    for _ in range(n):
        state.extend([rng.uniform(-1,1) for _ in range(3)] + [0.,0.,0.])
    return state


def advance(state, n, lo, hi):
    result = array('d')
    # Fixed j order and identical arithmetic in both modes give identical bits.
    for i in range(lo, hi):
        a = WIDTH*i
        xi,yi,zi,vx,vy,vz = (state[a+k] for k in range(WIDTH))
        fx = fy = fz = 0.0
        for j in range(n):
            if j == i: continue
            b = WIDTH*j
            dx = state[b]-xi; dy = state[b+1]-yi; dz = state[b+2]-zi
            r2 = dx*dx + dy*dy + dz*dz + SOFTENING
            inv = 1.0/(r2*math.sqrt(r2))
            fx += dx*inv; fy += dy*inv; fz += dz*inv
        vx += DT*fx; vy += DT*fy; vz += DT*fz
        result.extend((xi+DT*vx,yi+DT*vy,zi+DT*vz,vx,vy,vz))
    return result


def ranges(n,p):
    return [(i*n//p, (i+1)*n//p) for i in range(p)]


def ipc_init(barrier, ready):
    global _IPC_BARRIER
    _IPC_BARRIER = barrier
    ready.put(os.getpid())


def ipc_step(args):
    state,n,lo,hi = args
    _IPC_BARRIER.wait(timeout=900)
    before = snapshot(); start = time.perf_counter_ns()
    data = advance(state,n,lo,hi)
    end = time.perf_counter_ns(); after = snapshot()
    return lo,data,before,after,start,end


def ipc_run(ctx, p, state, n):
    ready = ctx.Queue()
    barrier = ctx.Barrier(p)
    pool = ctx.Pool(p, initializer=ipc_init, initargs=(barrier,ready))
    try:
        pids = [ready.get(timeout=180) for _ in range(p)]
        if len(set(pids)) != p: raise RuntimeError('Duplicate IPC worker PID')
        t1 = time.perf_counter_ns()
        stats = {}
        assembly_ns = 0
        for _ in range(STEPS):
            # Pool.map serializes the full coordinate/velocity array for each
            # worker at each step. Only that worker's updated slice is returned.
            values = pool.map(ipc_step, [(state,n,lo,hi) for lo,hi in ranges(n,p)], chunksize=1)
            assemble_start = time.perf_counter_ns()
            new_state = array('d')
            for lo,data,before,after,start,end in sorted(values, key=lambda x:x[0]):
                new_state.extend(data)
                pid = before['pid']
                if pid not in stats:
                    stats[pid] = [before, after, start, end, 0, 0.0, 0.0, 0, 0]
                s = stats[pid]
                s[1] = after; s[3] = end; s[4] += end-start
                s[5] += after['ru_utime']-before['ru_utime']; s[6] += after['ru_stime']-before['ru_stime']
                s[7] += after['ru_nvcsw']-before['ru_nvcsw']; s[8] += after['ru_nivcsw']-before['ru_nivcsw']
            state = new_state
            assembly_ns += time.perf_counter_ns()-assemble_start
        t2 = time.perf_counter_ns()
        digest = hashlib.sha256(state.tobytes()).hexdigest()
        pool.close(); pool.join()
        resources = []
        for before,after,start,end,compute,ut,st,nv,ni in stats.values():
            r = telemetry(before,after)
            r.update({'start_ns':start,'end_ns':end,'elapsed_s':(end-start)/1e9,'compute_s':compute/1e9,
                      'step_cpu_user_s':ut,'step_cpu_system_s':st,'step_ru_nvcsw':nv,'step_ru_nivcsw':ni})
            resources.append(r)
        return t1,t2,digest,resources,{'ipc_parent_assembly_s':assembly_ns/1e9}
    except BaseException:
        pool.terminate(); pool.join()
        raise
    finally:
        ready.close(); ready.join_thread()


def shm_worker(names, n, lo, hi, barrier, go, ready, out):
    blocks = []; views = []
    try:
        blocks = [SharedMemory(name=name) for name in names]
        views = [block.buf.cast('d') for block in blocks]
        ready.put(os.getpid())
        if not go.wait(timeout=180): raise RuntimeError('Start gate timed out')
        before = snapshot(); start = time.perf_counter_ns()
        for step in range(STEPS):
            # Read the entire old state in-place, with no serialized broadcast.
            source, dest = views[step%2], views[(step+1)%2]
            updated = advance(source,n,lo,hi)
            dest[lo*WIDTH:hi*WIDTH] = memoryview(updated)
            barrier.wait(timeout=900)
        end = time.perf_counter_ns()
        r = telemetry(before,snapshot())
        r.update({'start_ns':start,'end_ns':end,'elapsed_s':(end-start)/1e9})
        out.put(('ok',r))
    except BaseException:
        try: barrier.abort()
        except Exception: pass
        out.put(('error',traceback.format_exc()))
    finally:
        for view in views: view.release()
        for block in blocks: block.close()


def receive_workers(q, p, procs, timeout):
    results = []
    deadline = time.monotonic()+timeout
    while len(results)<p:
        try:
            item = q.get(timeout=1)
            results.append(item)
            if isinstance(item,tuple) and item[0]=='error':
                raise RuntimeError(item[1])
        except queue.Empty:
            if any(proc.exitcode not in (None,0) for proc in procs):
                raise RuntimeError('Shared-memory worker exited unexpectedly')
            if time.monotonic()>=deadline:
                raise RuntimeError('Shared-memory worker timed out')
    return results


def shared_run(ctx,p,state,n):
    blocks=[]; procs=[]
    ready=ctx.Queue(); out=ctx.Queue()
    barrier=ctx.Barrier(p); go=ctx.Event()
    try:
        for _ in range(2): blocks.append(SharedMemory(create=True,size=len(state)*state.itemsize))
        blocks[0].buf[:] = state.tobytes()
        names=[b.name for b in blocks]
        for lo,hi in ranges(n,p):
            proc=ctx.Process(target=shm_worker,args=(names,n,lo,hi,barrier,go,ready,out))
            proc.start(); procs.append(proc)
        pids=receive_workers(ready,p,procs,180)
        if len(set(pids))!=p: raise RuntimeError('Duplicate SharedMemory worker PID')
        t1=time.perf_counter_ns(); go.set()
        results=receive_workers(out,p,procs,7200)
        t2=time.perf_counter_ns()
        digest=hashlib.sha256(blocks[STEPS%2].buf).hexdigest()
        for proc in procs:
            proc.join(timeout=30)
            if proc.exitcode != 0: raise RuntimeError(f'Worker {proc.pid} did not exit cleanly')
        return t1,t2,digest,[r[1] for r in results],{'shared_buffer_bytes':len(state)*state.itemsize*2}
    finally:
        for proc in procs:
            if proc.is_alive(): proc.terminate()
            proc.join()
        for block in blocks:
            block.close(); block.unlink()
        for q in (ready,out): q.close(); q.join_thread()


def trial(p,base,mode='ipc'):
    started=begin()
    n=int(round(math.sqrt(p)*base))
    ctx=mp.get_context('spawn')
    state=initial_state(n)
    if mode=='ipc': t1,t2,digest,stats,extra=ipc_run(ctx,p,state,n)
    elif mode=='shm': t1,t2,digest,stats,extra=shared_run(ctx,p,state,n)
    else: raise ValueError(mode)
    t3=time.perf_counter_ns()
    extra.update({'particles':n,'timesteps':STEPS,'pair_interactions':STEPS*n*(n-1)})
    return finish(4,p,base,n,mode,(t1,t2,t3),started,digest,stats,extra)


def calibration():
    return calibrate(4,trial,450,165,155,175,exponent=2,minimum=8,mode='ipc')


if __name__=='__main__':
    run_task(4,trial,calibration,repetitions=1,modes=('ipc','shm'))
