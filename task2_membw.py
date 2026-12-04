"""Task 2: private uint64 arrays; 40 pseudo-random strided RMW sweeps."""
from array import array
import hashlib
import math
import os
from pathlib import Path
import random
import struct
import subprocess
from common import calibrate, pool_trial, run_task, seed_for

SWEEPS = 40
MASK = (1 << 64) - 1


def kernel(m, worker_id):
    rng = random.Random(seed_for(worker_id))
    buf = array('Q', [rng.getrandbits(64)]) * m
    for sweep in range(SWEEPS):
        stride = rng.randrange(1, m)
        while math.gcd(stride, m) != 1:
            stride = (stride+1) % m or 1
        idx = rng.randrange(m)
        salt = rng.getrandbits(64)
        for _ in range(m):
            nxt = idx+stride
            if nxt >= m:
                nxt -= m
            buf[idx] = (buf[idx] ^ buf[nxt] ^ salt) & MASK
            idx = nxt
    return worker_id, hashlib.sha256(memoryview(buf).cast('B')).digest(), m


def reduce(results):
    results.sort()
    h = hashlib.sha256()
    for wid, digest, m in results:
        h.update(struct.pack('<QQ', wid, m)); h.update(digest)
    return h.hexdigest(), {"sweeps": SWEEPS, "bytes_per_worker": results[0][2]*8,
                           "total_buffer_bytes": sum(r[2]*8 for r in results)}


def trial(p, base, mode="default"):
    row = pool_trial(2, p, base, kernel, reduce)
    row["detected_l2_bytes"] = l2_bytes()
    return row


def l2_bytes():
    values = []
    for path in Path('/sys/devices/system/cpu/cpu0/cache').glob('index*'):
        try:
            if (path/'level').read_text().strip() == '2':
                s = (path/'size').read_text().strip().upper()
                values.append(int(s[:-1])*{'K':1024,'M':1024**2}[s[-1]] if s[-1] in 'KM' else int(s))
        except (OSError, ValueError):
            pass
    if values:
        return max(values)
    for key in ('hw.l2cachesize', 'hw.perflevel0.l2cachesize', 'hw.perflevel1.l2cachesize'):
        try:
            values.append(int(subprocess.check_output(['sysctl','-n',key], stderr=subprocess.DEVNULL)))
        except (OSError, ValueError, subprocess.CalledProcessError):
            pass
    return max(values) if values else None


def memory_limit():
    try:
        ram = os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')
        if ram <= 0: raise ValueError
    except (OSError, ValueError):
        try:
            ram = int(subprocess.check_output(['sysctl','-n','hw.memsize']))
        except (OSError, ValueError, subprocess.CalledProcessError):
            return None
    # Also respect a Linux cgroup memory limit when available.
    try:
        value = Path('/sys/fs/cgroup/memory.max').read_text().strip()
        if value != 'max': ram = min(ram, int(value))
    except (OSError, ValueError):
        pass
    return int(ram*0.50)//(8*8)


def calibration():
    l2 = l2_bytes()
    minimum = max(524_288, (l2 or 2*1024**2)//8+1)
    maximum = memory_limit()
    if maximum is not None and maximum < minimum:
        raise RuntimeError('Insufficient RAM for 8 private buffers above detected L2 size')
    print(f'L2 cache: {l2 if l2 is not None else "unknown"} bytes; minimum array: {minimum*8} bytes', flush=True)
    return calibrate(2, trial, max(524_288, minimum), 155, 150, 165,
                     minimum=minimum, maximum=maximum)


if __name__ == '__main__':
    run_task(2, trial, calibration)
