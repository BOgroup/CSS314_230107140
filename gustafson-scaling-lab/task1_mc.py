"""Task 1: calibrated, embarrassingly parallel Monte Carlo path integral."""
import math
import random
import struct
from common import calibrate, pool_trial, run_task, seed_for, sha

STEPS = 16
DT = 1.0 / STEPS
SQRT_DT = math.sqrt(DT)


def kernel(n, worker_id):
    # Brownian paths starting at x=0; estimate E[exp(-integral x(t)^2 dt)].
    rng = random.Random(seed_for(worker_id))
    normal = rng.gauss
    exp = math.exp
    def weights():
        for _ in range(n):
            x = 0.0
            integral = 0.0
            for _ in range(STEPS):
                x += SQRT_DT * normal(0.0, 1.0)
                integral += DT*x*x
            yield exp(-integral)
    return worker_id, n, math.fsum(weights())


def reduce(results):
    results.sort()
    total_n = sum(r[1] for r in results)
    estimate = math.fsum(r[2] for r in results)/total_n
    state = b''.join(struct.pack('<QQd', *r) for r in results)
    return sha(state), {"path_steps": STEPS, "samples": total_n, "estimate": estimate}


def trial(p, base, mode="default"):
    return pool_trial(1, p, base, kernel, reduce)


def calibration():
    return calibrate(1, trial, 100_000, 195, 180, 210)


if __name__ == '__main__':
    run_task(1, trial, calibration, repetitions=3)
