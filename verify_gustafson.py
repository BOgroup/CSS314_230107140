"""Audit real JSONL measurements and print the required ASCII results table."""
import math
import re
import statistics
import sys
from common import ROOT, WORKERS, read_jsonl


def require(condition, message):
    if not condition: raise ValueError(message)


def close(a,b):
    return math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-9)


def expected(task):
    modes = ('ipc','shm') if task==4 else ('default',)
    repeats = {1:3,2:2,3:2,4:1}[task]
    return [(p,mode,i) for p in WORKERS for mode in modes for i in range(1,repeats+1)]


def verify():
    all_rows = []
    identity = None
    last_end = 0
    for task in range(1,5):
        path=ROOT/'logs'/f'task{task}.jsonl'
        rows=read_jsonl(path)
        require(rows, f'Missing or empty {path.name}; execute Task {task} first.')
        require([(r['p'],r['mode'],r['trial']) for r in rows]==expected(task),f'Task {task}: wrong trial count/order')
        calibration=read_jsonl(ROOT/'calibration'/f'task{task}.jsonl')
        require(calibration, f'Task {task}: missing calibration')
        base=rows[0]['base_size']; c=calibration[-1]
        lo,hi={1:(180,210),2:(150,165),3:(150,165),4:(155,175)}[task]
        require(c['base_size']==base and c['p']==1 and lo<=c['Tp']<=hi,f'Task {task}: invalid accepted calibration')
        require(c['machine']==rows[0]['machine'], f'Task {task}: calibration machine mismatch')
        baselines={r['mode']:r['Tp'] for r in rows if r['p']==1 and r['trial']==1}
        hashes={}
        for r in rows:
            p=r['p']; tag=f'Task {task} / p={p} / {r["mode"]} / trial={r["trial"]}'
            require(r['task']==task and r['base_size']==base,tag+': inconsistent task/base')
            require(r['schema_version']==1,tag+': schema version')
            if identity is None: identity=r['machine']
            require(identity==r['machine'],tag+': different machine')
            require(r['epoch_start_ns']>=last_end and r['epoch_end_ns']>r['epoch_start_ns'],tag+': nonchronological execution')
            last_end=r['epoch_end_ns']
            t0,t1,t2,t3=(r[k] for k in ('start_ns','setup_end_ns','parallel_end_ns','end_ns'))
            require(t0<=t1<=t2<=t3 and t3>t0,tag+': invalid phase timestamps')
            require(all(close(r[k],value/1e9) for k,value in zip(('Tsetup','Tparallel','Treduce','Tp'),(t1-t0,t2-t1,t3-t2,t3-t0))),tag+': invalid timing fields')
            require(close(r['Tp'],r['Tsetup']+r['Tparallel']+r['Treduce']),tag+': phase sum')
            require(close(r['alpha_p'],(r['Tsetup']+r['Treduce'])/r['Tp']),tag+': alpha')
            require(close(r['alpha_reduce_only'],r['Treduce']/r['Tp']),tag+': reduction-only alpha')
            require(close(r['Sscaled'],p-r['alpha_p']*(p-1)),tag+': speedup')
            require(close(r['baseline_T1'],baselines[r['mode']]) and close(r['Eweak'],baselines[r['mode']]/r['Tp']),tag+': efficiency')
            require(re.fullmatch(r'[0-9a-f]{64}',r['sha256']) is not None,tag+': digest format')
            workers=r['worker_resources']; pids=r['worker_pids']
            require(len(workers)==len(pids)==len(set(pids))==p and sorted(w['pid'] for w in workers)==sorted(pids) and r['parent_pid'] not in pids,tag+': PID count/identity')
            require(r['parent_resource']['pid']==r['parent_pid'],tag+': parent PID')
            for w in [r['parent_resource']]+workers:
                require(w['before']['pid']==w['after']['pid']==w['pid'],tag+': resource PID')
                for k in ('cpu_user_s','cpu_system_s','ru_maxrss','peak_rss_bytes','ru_nvcsw','ru_nivcsw'):
                    require(math.isfinite(w[k]) and w[k]>=0,tag+': invalid '+k)
                require(w['ru_maxrss']>0,tag+': zero peak RSS')
                for raw,delta in (('ru_utime','cpu_user_s'),('ru_stime','cpu_system_s'),('ru_nvcsw','ru_nvcsw'),('ru_nivcsw','ru_nivcsw')):
                    require(close(w[delta],w['after'][raw]-w['before'][raw]),tag+': resource delta mismatch')
                require(w['ru_maxrss']==w['after']['ru_maxrss'],tag+': RSS mismatch')
            if task==4:
                n=int(round(math.sqrt(p)*base))
                require(r['particles']==r['total_size']==n and r['timesteps']==25 and r['pair_interactions']==25*n*(n-1),tag+': N-body work')
                require(close(r['work_ratio'],n*(n-1)/(base*(base-1))),tag+': work ratio')
            else:
                require(r['size_per_worker']==base and r['total_size']==p*base and r['work_ratio']==p,tag+': weak scaling work')
                if task==1: require(r['samples']==p*base,tag+': sample count')
                if task==2:
                    require(r['sweeps']==40 and r['bytes_per_worker']==base*8 and r['total_buffer_bytes']==p*base*8,tag+': memory work')
                    l2=r['detected_l2_bytes']
                    require(l2 is None or r['bytes_per_worker']>l2,tag+': buffer not larger than detected L2')
            key=p if task==4 else (p,r['mode'])
            if key in hashes: require(hashes[key]==r['sha256'],tag+': deterministic hash mismatch')
            hashes[key]=r['sha256']
        all_rows.extend(rows)
    total=sum(r['Tp'] for r in all_rows)
    print('GUSTAFSON WEAK-SCALING LAB | measured trial results')
    print('T1 reference: first measured p=1 trial of each task/mode.')
    print('alpha = (Tsetup + Treduce) / Tp; N-body ratio uses actual directed pairs.')
    print('The summary uses arithmetic means across repeated trials.')
    print('')
    header=f'{"Task":<6} {"Mode":<8} {"p":>3} {"W(p)/W1":>10} {"Tp(s)":>12} {"alpha_p":>10} {"Eweak":>10} {"Sscaled":>10}'
    print(header); print('-'*len(header))
    for task in range(1,5):
        for mode in (('ipc','shm') if task==4 else ('default',)):
            for p in WORKERS:
                group=[r for r in all_rows if r['task']==task and r['mode']==mode and r['p']==p]
                mean=lambda k:statistics.mean(r[k] for r in group)
                print(f'{task:<6} {mode:<8} {p:>3d} {mean("work_ratio"):>10.4f} {mean("Tp"):>12.3f} {mean("alpha_p"):>10.6f} {mean("Eweak"):>10.5f} {mean("Sscaled"):>10.5f}')
    print('-'*len(header))
    print(f'Trials: {len(all_rows)} (12 + 8 + 8 + 8)')
    print(f'Cumulative measured execution: {total:.3f} s ({total/60:.2f} min)')
    print('Task 4 IPC vs SharedMemory SHA-256: MATCH for all worker counts')
    def avg(task,p,key,mode='default'):
        return statistics.mean(r[key] for r in all_rows if r['task']==task and r['p']==p and r['mode']==mode)
    print('Measured comparisons (not assumed hardware causes):')
    print(f'  Task 1: Eweak(8) = {avg(1,8,"Eweak"):.4f}.')
    print(f'  Task 2: Tp(8)/Tp(1) = {avg(2,8,"Tp")/avg(2,1,"Tp"):.4f}; Eweak(8) = {avg(2,8,"Eweak"):.4f}.')
    print(f'  Task 3: alpha(1) = {avg(3,1,"alpha_p"):.6f}; alpha(8) = {avg(3,8,"alpha_p"):.6f}; Sscaled(8) = {avg(3,8,"Sscaled"):.4f}.')
    for p in WORKERS:
        print(f'  Task 4: p={p}, IPC/SHM wall-time ratio = {avg(4,p,"Tp","ipc")/avg(4,p,"Tp","shm"):.4f}.')
    require(total>=5700, 'Cumulative timed trials below 5,700 seconds; runtime gate not satisfied.')
    print('Runtime gate >= 5,700 s: PASS')
    print('Verification: PASS')


if __name__=='__main__':
    try:
        verify()
    except (ValueError,KeyError,TypeError,ZeroDivisionError,OSError) as e:
        print(f'Verification: FAIL - {e}')
        sys.exit(1)
