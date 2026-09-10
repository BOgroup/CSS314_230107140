#!/usr/bin/env python3
"""Run the practicum on the current host; never synthesize timing or cache results."""
import argparse
import datetime as dt
import json
import os
import platform
from pathlib import Path
import shutil
import statistics
import subprocess
import time

HERE = Path(__file__).resolve().parent
OUT = HERE / 'results'
EXE = HERE / 'lab_bench'
COUNTS = [1, 2, 4, 8, 16, 32]
EXPECTED = 10_000_000


def command(*args):
    try:
        return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return ''


def number(s):
    try:
        return int(s)
    except (ValueError, TypeError):
        return None


def audit():
    data = {'architecture': platform.machine(), 'kernel': platform.release(),
            'os': platform.system(), 'python': platform.python_version(), 'raw': {}}
    if platform.system() == 'Darwin':
        raw = data['raw']
        keys = ['machdep.cpu.brand_string', 'hw.model', 'hw.machine', 'hw.physicalcpu',
                'hw.logicalcpu', 'hw.l1dcachesize', 'hw.l1icachesize', 'hw.l2cachesize',
                'hw.l3cachesize', 'hw.cachelinesize', 'hw.cpufrequency', 'hw.cpufrequency_min',
                'hw.cpufrequency_max', 'machdep.cpu.features', 'machdep.cpu.leaf7_features',
                'machdep.cpu.extfeatures', 'hw.optional.neon', 'hw.optional.arm.FEAT_ASIMD',
                'hw.nperflevels', 'hw.optional.arm64', 'sysctl.proc_translated']
        for key in keys:
            raw[key] = command('sysctl', '-n', key)
        levels = []
        for i in range(number(raw['hw.nperflevels']) or 0):
            values = {}
            for field in ['name', 'physicalcpu', 'logicalcpu', 'l1dcachesize', 'l1icachesize',
                          'l2cachesize', 'l3cachesize', 'cpusperl2', 'cpusperl3']:
                key = f'hw.perflevel{i}.{field}'
                values[field] = raw[key] = command('sysctl', '-n', key)
            levels.append(values)
        data.update(cpu=raw['machdep.cpu.brand_string'] or raw['hw.model'] or 'Not reported',
                    os_version=command('sw_vers', '-productVersion'),
                    physical=number(raw['hw.physicalcpu']), logical=number(raw['hw.logicalcpu']),
                    l1d=number(raw['hw.l1dcachesize']), l1i=number(raw['hw.l1icachesize']),
                    l2=number(raw['hw.l2cachesize']), l3=number(raw['hw.l3cachesize']),
                    nominal_hz=number(raw['hw.cpufrequency']), max_hz=number(raw['hw.cpufrequency_max']),
                    levels=levels)
        flags = ' '.join(raw.get(k, '') for k in ['machdep.cpu.features','machdep.cpu.leaf7_features','machdep.cpu.extfeatures']).upper().split()
        simd = [x for x in flags if x.startswith(('SSE', 'AVX'))]
        if raw['hw.optional.neon'] == '1' or raw['hw.optional.arm.FEAT_ASIMD'] == '1':
            simd.append('ARM NEON / Advanced SIMD')
        elif data['architecture'] == 'arm64':
            simd.append('AArch64 Advanced SIMD (architecture; sysctl flag not exposed)')
        data['simd'] = ', '.join(dict.fromkeys(simd)) or 'Not reported'
        if raw['sysctl.proc_translated'] == '1':
            data['note'] = 'Python is running under Rosetta; use native arm64 Python for native silicon results.'
    else:
        # Portable smoke-test support. The actual submission should be run on the student's Mac.
        raw = data['raw']
        raw['lscpu'] = command('lscpu')
        fields = dict(line.split(':', 1) for line in raw['lscpu'].splitlines() if ':' in line)
        fields = {k.strip(): v.strip() for k, v in fields.items()}
        core = number(fields.get('Core(s) per socket'))
        sockets = number(fields.get('Socket(s)'))
        flags = fields.get('Flags','').split()
        data.update(cpu=fields.get('Model name', platform.processor() or 'Not reported'),
                    os_version=platform.version(), physical=core * sockets if core and sockets else None,
                    logical=os.cpu_count(), l1d=None, l1i=None, l2=None, l3=None, nominal_hz=None,
                    max_hz=None, levels=[], simd=', '.join(x for x in flags if x.startswith(('sse','avx'))))
        data['note'] = 'Non-macOS host; cache fields are not parsed by the portable audit.'
    return data


def compile_code():
    compiler = shutil.which('clang++') or shutil.which('g++')
    if not compiler:
        raise SystemExit('C++ compiler missing. On macOS run xcode-select --install, then try again.')
    args = [compiler, '-std=c++17', '-O2', '-pthread', str(HERE/'benchmark.cpp'), '-o', str(EXE)]
    subprocess.run(args, check=True)
    return command(compiler, '--version').splitlines()[0]


def measure(*args):
    result = subprocess.check_output([str(EXE), *map(str,args)], text=True).strip().split(',')
    if len(result) != 2:
        raise RuntimeError('Unexpected benchmark output: ' + repr(result))
    return float(result[0]), int(result[1])


def run(args):
    OUT.mkdir(exist_ok=True)
    compiler = compile_code()
    hw = audit()
    if hw.get('note'):
        print('NOTE:', hw['note'], flush=True)
    print('CPU:', hw['cpu'], '| physical:', hw['physical'], '| logical:', hw['logical'], flush=True)
    work = args.work
    if work is None:
        probe = 500_000
        sec, _ = measure('scale', 1, probe)
        work = max(100_000, min(100_000_000, round(probe * 1.5 / max(sec, 0.001))))
    print(f'Fixed workload: {work:,} items x 32 mixing rounds. Three runs per thread count.', flush=True)
    started = dt.datetime.now().astimezone().isoformat(timespec='seconds')
    rows = []
    expected_checksum = None
    for n in COUNTS:
        times = []
        for r in range(3):
            seconds, checksum = measure('scale', n, work)
            if expected_checksum is None:
                expected_checksum = checksum
            if checksum != expected_checksum:
                raise RuntimeError(f'Incorrect checksum at N={n}, run {r+1}')
            times.append(seconds)
            print(f'Task 2 | {n:2} threads | run {r+1} | {seconds:.6f} s | checksum {checksum}', flush=True)
        avg = statistics.mean(times)
        base = rows[0]['avg'] if rows else avg
        rows.append({'n': n, 'runs': times, 'avg': avg, 'speedup': base/avg, 'efficiency': base/avg/n})
    race = []
    for i in range(10):
        ms, count = measure('race', 'unlocked')
        race.append({'run': i+1, 'count': count, 'error': EXPECTED-count, 'ms': ms})
        print(f'Task 3 | unlocked #{i+1} | {count:,} | error {EXPECTED-count:,} | {ms:.3f} ms', flush=True)
    locked = []
    for i in range(3):
        ms, count = measure('race', 'locked')
        if count != EXPECTED:
            raise RuntimeError('Locked count failed correctness check')
        locked.append({'run': i+1, 'count': count, 'ms': ms})
        print(f'Task 3 | locked #{i+1} | {count:,} | {ms:.3f} ms', flush=True)
    t1,t2 = rows[0]['avg'],rows[1]['avg']
    p = 2*(t1-t2)/t1
    data = dict(started=started, finished=dt.datetime.now().astimezone().isoformat(timespec='seconds'),
                name=args.name, student_id='230107140', lesson_date='2026-12-11',
                hardware=hw, compiler=compiler, flags='-std=c++17 -O2 -pthread', work=work,
                checksum=str(expected_checksum), scaling=rows, race=race, locked=locked,
                unlocked_avg_ms=statistics.mean(r['ms'] for r in race),
                locked_avg_ms=statistics.mean(r['ms'] for r in locked), p=p,
                amdahl_valid=0 <= p <= 1)
    (OUT/'measurements.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    (OUT/'hardware_audit.json').write_text(json.dumps(hw, indent=2), encoding='utf-8')
    print('Saved actual measurements:', OUT/'measurements.json', flush=True)
    from make_report import create_report
    create_report(data, OUT, screenshot=None)
    print('Report saved:', OUT/'Lab01_Report.docx', flush=True)


def observe():
    if platform.system() != 'Darwin':
        raise SystemExit('The screenshot helper is intended for macOS.')
    data=json.loads((OUT/'measurements.json').read_text())
    if not EXE.exists(): compile_code()
    n=8
    row=next(r for r in data['scaling'] if r['n']==n)
    work=max(data['work'], round(data['work']*35/max(row['avg'],0.001)))
    print(f'Observation: same Task 2 kernel, N={n}, enlarged workload={work:,}.', flush=True)
    print('Capture this terminal while top shows lab_bench CPU use and thread count.', flush=True)
    proc=subprocess.Popen([str(EXE),'scale',str(n),str(work)])
    try:
        time.sleep(0.4)
        subprocess.run(['top','-pid',str(proc.pid),'-l','8','-s','1'], check=False)
        proc.wait()
    finally:
        if proc.poll() is None:
            proc.terminate(); proc.wait()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--name',default='Omar Bazarbek')
    parser.add_argument('--work',type=int,help='Override auto calibration (fixed item count).')
    parser.add_argument('--observe',action='store_true',help='Show real Task 2 threads in macOS top.')
    args=parser.parse_args()
    if args.work is not None and args.work <= 0: parser.error('--work must be positive')
    observe() if args.observe else run(args)
