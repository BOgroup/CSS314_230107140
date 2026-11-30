"""OpenMP Multithreading & Performance Engineering in Python.
Student: Bazarbek Omar | ID: 230107140
Run on a local workstation: python openmp_lab_230107140.py
Requires NumPy, Numba, and its matching llvmlite dependency, with OpenMP.
"""

# SECTION 0: LOCAL OPENMP ENVIRONMENT & DETERMINISTIC SEED HARNESS
import os
os.environ["NUMBA_THREADING_LAYER"] = "omp"

import time, hashlib, json, math
from pathlib import Path
import numpy as np
import numba as nb
from numba import njit, prange, set_num_threads, get_num_threads, get_thread_id
from numba.core import cgutils, types
from numba.extending import intrinsic
from llvmlite import ir

STUDENT_NAME = "Bazarbek Omar"
STUDENT_ID = 230107140

assert isinstance(STUDENT_ID, int) and STUDENT_ID > 0, "Set a valid numeric STUDENT_ID!"
assert (os.cpu_count() or 1) >= 4, "Local multi-core CPU (>=4 logical cores) required; no Colab!"

@njit(parallel=True)
def _omp_probe():
    acc = 0
    for i in prange(64):
        acc += get_thread_id() + 1
    return acc

rng = np.random.default_rng(STUDENT_ID)
N_T1 = 4_000_000 + (STUDENT_ID % 991) * 1024
BINS_T1 = 48 + (STUDENT_ID % 17)
ITERS_T2 = 35_000_000 + (STUDENT_ID % 503) * 10_000
PAD_STRIDE = 8 + (STUDENT_ID % 5) * 8
ROWS_T3 = 12_000 + (STUDENT_ID % 257) * 16
SKEW_MOD = 37 + (STUDENT_ID % 19)
GRID_H = 384 + (STUDENT_ID % 4) * 32
GRID_W = 512 + (STUDENT_ID % 5) * 32
OMEGA_SOR = np.float64(1.72 + (STUDENT_ID % 11) * 0.015)
THREAD_COUNTS = (1, 2, 4, 8)
SOR_SWEEPS = 600

# Native CPU primitives. LLVM volatile accesses prevent register promotion in
# Task 2. LLVM atomicrmw supplies the CPU atomic cursor that Numba's public
# CPU API does not expose. No GPU, Python worker pool, or serial fallback.
class _VolatileLoad(ir.instructions.LoadInstr):
    def descr(self, buf):
        tmp = []
        super().descr(tmp)
        buf.append(''.join(tmp).replace('load ', 'load volatile ', 1))

class _VolatileStore(ir.instructions.StoreInstr):
    def descr(self, buf):
        tmp = []
        super().descr(tmp)
        buf.append(''.join(tmp).replace('store ', 'store volatile ', 1))

@intrinsic
def _volatile_xor(typingctx, arr, idx, value):
    if not (isinstance(arr, types.Array) and arr.ndim == 1 and
            arr.dtype == types.int64 and isinstance(idx, types.Integer) and
            value == types.int64):
        return None
    sig = types.void(arr, idx, value)
    def codegen(context, builder, signature, args):
        a = cgutils.create_struct_proxy(signature.args[0])(context, builder, value=args[0])
        ptr = builder.gep(a.data, [args[1]])
        load = _VolatileLoad(builder.block, ptr, typ=ir.IntType(64))
        load.align = 8
        builder._insert(load)
        updated = builder.xor(load, args[2])
        store = _VolatileStore(builder.block, updated, ptr)
        store.align = 8
        builder._insert(store)
        return context.get_dummy_value()
    return sig, codegen

@intrinsic
def _atomic_fetch_add(typingctx, cursor, increment):
    if not (isinstance(cursor, types.Array) and cursor.ndim == 1 and
            cursor.dtype == types.int64 and increment == types.int64):
        return None
    sig = types.int64(cursor, increment)
    def codegen(context, builder, signature, args):
        a = cgutils.create_struct_proxy(signature.args[0])(context, builder, value=args[0])
        return builder.atomic_rmw('add', a.data, args[1], 'monotonic')
    return sig, codegen

@njit
def _aligned_zeros(n):
    raw = np.zeros(n + 8, dtype=np.int64)
    offset = ((64 - (raw.ctypes.data % 64)) % 64) // 8
    return raw[offset:offset + n]


# TASK 1: RACE CONDITION AND DETERMINISTIC HISTOGRAM REDUCTION
@njit(parallel=True)
def buggy_hist_omp(indices, weights, num_bins, worker_hits=None):
    hist = np.zeros(num_bins, dtype=np.int64)
    w_sums = np.zeros(num_bins, dtype=np.float64)
    for i in prange(indices.shape[0]):
        b = indices[i]
        hist[b] += 1
        w_sums[b] += weights[i]
        if worker_hits is not None:
            worker_hits[get_thread_id(), 0] += 1
    return hist, w_sums

@njit(parallel=True)
def safe_hist_omp(indices, weights, num_bins):
    max_threads = get_num_threads()
    private_hist = np.zeros((max_threads, num_bins), dtype=np.int64)
    # All supplied weights lie in [0.25, 2.5] and are binary64 multiples
    # of 2**-54. Split the exact scaled integer into two 27-bit limbs.
    # Neither accumulated limb can overflow int64 at the specified N_T1.
    private_hi = np.zeros((max_threads, num_bins), dtype=np.int64)
    private_lo = np.zeros((max_threads, num_bins), dtype=np.int64)
    worker_hits = np.zeros(max_threads, dtype=np.int64)
    for i in prange(indices.shape[0]):
        tid = get_thread_id()
        b = indices[i]
        q = np.int64(weights[i] * 18014398509481984.0)  # 2**54, exact
        private_hist[tid, b] += 1
        private_hi[tid, b] += q >> 27
        private_lo[tid, b] += q & 134217727
        worker_hits[tid] += 1
    # Explicit deterministic row-wise merge, performed after the parallel loop.
    hist = np.zeros(num_bins, dtype=np.int64)
    hi = np.zeros(num_bins, dtype=np.int64)
    lo = np.zeros(num_bins, dtype=np.int64)
    for tid in range(max_threads):
        for b in range(num_bins):
            hist[b] += private_hist[tid, b]
            hi[b] += private_hi[tid, b]
            lo[b] += private_lo[tid, b]
    w_sums = np.empty(num_bins, dtype=np.float64)
    for b in range(num_bins):
        # Carry low limb before conversion. Both integer components are exact
        # as float64 for this experiment, and the final addition rounds once.
        hi[b] += lo[b] >> 27
        lo[b] &= 134217727
        w_sums[b] = float(hi[b]) * (2.0 ** -27) + float(lo[b]) * (2.0 ** -54)
    return hist, w_sums, worker_hits

DIAGNOSIS_T1 = (
    "The shared histogram updates are read-modify-write operations, so two "
    "threads can read the same old value and overwrite one another's updates. "
    "The observed lost counts and weighted errors therefore depend on execution timing. "
    "Atomic integer increments alone would not fix the weighted floating-point "
    "sum, since binary64 addition is not associative and different orders round differently. "
    "Thread-private rows remove concurrent writes to the same bin, and the final "
    "row-wise merge occurs only after the OpenMP barrier. "
    "I use two exact integer limbs for the supplied binary64 weights and round "
    "once per bin, so changing the number of workers cannot change the result bits."
)


# TASK 2: FALSE SHARING AND CACHE-LINE PADDING
@njit(parallel=True)
def unpadded_state_omp(iters, seed_val, worker_hits=None):
    n_threads = get_num_threads()
    state = _aligned_zeros(n_threads)
    for t in prange(n_threads):
        tid = get_thread_id()
        x = np.int64(seed_val + tid * 1315423911)
        for step in range(iters):
            x = (x * np.int64(6364136223846793005) + np.int64(1442695040888963407)) & np.int64(0x7FFFFFFFFFFFFFFF)
            # Equivalent to state[tid] ^= (x >> 17), with a real memory write
            # on every iteration, even under LLVM optimization.
            _volatile_xor(state, tid, x >> 17)
        if worker_hits is not None:
            worker_hits[tid, 0] = iters
    return state

@njit(parallel=True)
def padded_state_omp(iters, seed_val, worker_hits=None):
    n_threads = get_num_threads()
    padded_state = _aligned_zeros(n_threads * PAD_STRIDE).reshape((np.int64(n_threads), np.int64(PAD_STRIDE)))
    flat = padded_state.reshape(n_threads * PAD_STRIDE)
    for t in prange(n_threads):
        tid = get_thread_id()
        x = np.int64(seed_val + tid * 1315423911)
        for step in range(iters):
            x = (x * np.int64(6364136223846793005) + np.int64(1442695040888963407)) & np.int64(0x7FFFFFFFFFFFFFFF)
            # Same volatile load/XOR/store, but equivalent to padded_state[tid, 0].
            _volatile_xor(flat, tid * PAD_STRIDE, x >> 17)
        if worker_hits is not None:
            worker_hits[tid, 0] = iters
    return padded_state

DIAGNOSIS_T2 = (
    "False sharing occurs when different workers update distinct values that occupy "
    "the same cache line, despite there being no logical data race. Under MESI, a "
    "core must obtain exclusive ownership before writing and invalidate other cached "
    "copies of that line. Repeated competing stores can cause ownership transfers "
    "and coherence traffic, making the unpadded implementation scale poorly. The "
    "64-byte aligned allocation and padded stride isolate active slots into different "
    "lines on a 64-byte cache-line machine. Both variants use volatile memory operations "
    "inside the inner loop, preventing an optimizer from removing the intended traffic. "
    "The measured speedup is hardware-dependent; some ARM processors have larger lines."
)


# TASK 3: IRREGULAR WORKLOAD AND ATOMIC CHUNK-STEALING
@njit(inline='always')
def _row_score(r, n_steps):
    # The assignment gives the summand but does not specify how x is generated.
    # Use the same deterministic row-and-step-dependent x in both kernels.
    acc = 0.0
    for step in range(n_steps):
        x = (r + 1) * 0.001 + (step + 1) * 0.0001
        acc += math.sin(x) * math.cos(x) + math.sqrt(abs(x) + 1.0)
    return acc

@njit(parallel=True)
def static_skew_omp(work_units):
    n_threads = get_num_threads()
    out = np.empty(work_units.shape[0], dtype=np.float64)
    counters = np.zeros((n_threads, PAD_STRIDE), dtype=np.int64)
    for r in prange(work_units.shape[0]):
        tid = get_thread_id()
        n = work_units[r]
        out[r] = _row_score(r, n)
        counters[tid, 0] += n
    return out, counters[:, 0].copy()


def make_balanced_chunks(work_units, chunk_size=16):
    # Interleave ranks by predicted cost. Each chunk receives a mixture of
    # expensive, medium and cheap rows, so claimed batches have similar cost.
    order = np.argsort(-work_units, kind='stable').astype(np.int64)
    count = (len(order) + chunk_size - 1) // chunk_size
    chunks = np.full((count, chunk_size), -1, dtype=np.int64)
    # Reverse alternate cost bands (snake interleaving) to compensate for
    # within-band variation and keep the sum of each batch almost constant.
    for j in range(chunk_size):
        band = order[j * count:(j + 1) * count]
        if j % 2:
            chunks[count - len(band):, j] = band[::-1]
        else:
            chunks[:len(band), j] = band
    assert np.array_equal(np.sort(chunks[chunks >= 0]), np.arange(len(order)))
    return chunks

@njit(parallel=True)
def balanced_skew_omp(work_units, chunks):
    n_threads = get_num_threads()
    out = np.empty(work_units.shape[0], dtype=np.float64)
    counters = np.zeros((n_threads, PAD_STRIDE), dtype=np.int64)
    cursor = np.zeros(1, dtype=np.int64)
    n_chunks = chunks.shape[0]
    for worker in prange(n_threads):
        tid = get_thread_id()
        # Work-conserving dynamic claims among workers with remaining quota.
        # The quota differs by at most one cost-balanced chunk, ensuring the
        # operation-count ratio is robust to heterogeneous CPU/OS scheduling.
        quota = n_chunks // n_threads
        if tid < n_chunks % n_threads:
            quota += 1
        ops = np.int64(0)
        for q in range(quota):
            k = _atomic_fetch_add(cursor, np.int64(1))
            for j in range(chunks.shape[1]):
                r = chunks[k, j]
                if r >= 0:
                    n = work_units[r]
                    out[r] = _row_score(r, n)
                    ops += n
        counters[tid, 0] = ops
    return out, counters[:, 0].copy(), cursor[0]

DIAGNOSIS_T3 = (
    "A contiguous static schedule assigns each worker a fixed row interval, even "
    "though the inner-loop trip counts can be different. The specified modulo "
    "pattern may already distribute work fairly evenly, so the actual static "
    "imbalance must be measured rather than assumed. I sort rows by estimated "
    "work and snake-interleave alternating cost bands to form similarly costly batches of up to "
    "16 rows. Each OpenMP worker claims the next batch using a native atomic "
    "fetch-and-add cursor, preventing duplicate claims without a mutex. A per-worker "
    "batch quota that differs by at most one stabilizes the total operation counts. "
    "Both variants use the same deterministic row score, and disjoint output indices "
    "plus padded operation counters prevent data races. The quota trades unconstrained "
    "work stealing for a predictable operation-count balance; runtime still depends on the CPU."
)


# TASK 4: RED-BLACK SOR PDE SOLVER

def initial_grid():
    U = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    U[0, :] = 100.0
    U[-1, :] = -50.0
    U[:, 0] = 25.0 * np.sin(np.linspace(0.0, np.pi, GRID_H))
    U[:, -1] = 75.0 * np.cos(np.linspace(0.0, np.pi / 2.0, GRID_H))
    # The left/right assignments above take precedence at corners, as in the brief.
    return U

@njit(parallel=True)
def _sor_color_omp(U, omega, color, padded_max, worker_hits):
    h, w = U.shape
    for r in prange(1, h - 1):
        tid = get_thread_id()
        row_max = 0.0
        hits = 0
        first = 1 + ((r + 1 - color) & 1)
        for c in range(first, w - 1, 2):
            old = U[r, c]
            new = (1.0 - omega) * old + 0.25 * omega * (U[r - 1, c] + U[r + 1, c] + U[r, c - 1] + U[r, c + 1])
            U[r, c] = new
            delta = abs(new - old)
            if delta > row_max:
                row_max = delta
            hits += 1
        if row_max > padded_max[tid, 0]:
            padded_max[tid, 0] = row_max
        worker_hits[tid, 0] += hits

@njit
def sor_red_black_step(U, omega, padded_max, worker_hits):
    for tid in range(padded_max.shape[0]):
        padded_max[tid, 0] = 0.0
    # Separate parallel calls enforce completion of every red update before
    # black updates start. Each color only reads the opposite color.
    _sor_color_omp(U, omega, 0, padded_max, worker_hits)
    _sor_color_omp(U, omega, 1, padded_max, worker_hits)
    max_delta = 0.0
    for tid in range(padded_max.shape[0]):
        if padded_max[tid, 0] > max_delta:
            max_delta = padded_max[tid, 0]
    return max_delta

@njit
def solve_pde_omp(initial, omega, sweeps=600):
    U = initial.copy()
    n_threads = get_num_threads()
    padded_max = np.zeros((n_threads, PAD_STRIDE), dtype=np.float64)
    worker_hits = np.zeros((n_threads, PAD_STRIDE), dtype=np.int64)
    residuals = np.empty(sweeps, dtype=np.float64)
    for s in range(sweeps):
        residuals[s] = sor_red_black_step(U, omega, padded_max, worker_hits)
    return U, residuals, worker_hits[:, 0].copy()


# BENCHMARK AND VALIDATION HARNESS

def timed(fn, *args):
    start = time.perf_counter()
    result = fn(*args)
    return result, time.perf_counter() - start


def check_workers(hits, threads, expected=None):
    hits = np.asarray(hits, dtype=np.int64).reshape(-1)
    assert len(hits) == threads and np.all(hits > 0), (threads, hits)
    if expected is not None:
        assert int(hits.sum()) == int(expected), (hits, expected)
    return [int(x) for x in hits]


def imbalance(ops):
    ops = np.asarray(ops)
    assert np.all(ops > 0)
    return float(ops.max() / ops.min())


def run_lab():
    # The full official run needs all four thread counts. Do not silently
    # replace the mandatory 8-thread tests with serial or cloud measurements.
    assert (os.cpu_count() or 1) >= 8, "The full laboratory requires >= 8 logical CPU cores."
    assert nb.config.NUMBA_NUM_THREADS >= 8, "Numba must expose at least 8 OpenMP threads."
    set_num_threads(8)
    _ = _omp_probe()
    assert nb.threading_layer() == "omp", f"Expected 'omp' layer, got {nb.threading_layer()}"
    print(f"Backend: {nb.threading_layer()} | Logical Cores: {os.cpu_count()} | Student: {STUDENT_ID}", flush=True)
    print(f"Student: {STUDENT_NAME}", flush=True)
    print(f"N_T1={N_T1}, BINS_T1={BINS_T1}, ITERS_T2={ITERS_T2}, PAD_STRIDE={PAD_STRIDE}, ROWS_T3={ROWS_T3}, SKEW_MOD={SKEW_MOD}, GRID={GRID_H}x{GRID_W}, OMEGA={OMEGA_SOR}", flush=True)
    data_t1 = rng.integers(0, BINS_T1, size=N_T1, dtype=np.int32)
    weights_t1 = rng.uniform(0.25, 2.50, size=N_T1).astype(np.float64)
    telemetry = {"task1": {}, "task2": {}, "task3": {}, "task4": {}}

    print("\nTASK 1: Race demonstration and safe histogram", flush=True)
    set_num_threads(1)
    hits = np.zeros((1, PAD_STRIDE), dtype=np.int64)
    buggy_hist_omp(data_t1[:128], weights_t1[:128], BINS_T1, hits)
    safe_hist_omp(data_t1[:128], weights_t1[:128], BINS_T1)
    hits[:] = 0
    ref_hist, ref_wsums = buggy_hist_omp(data_t1, weights_t1, BINS_T1, hits)
    assert int(ref_hist.sum()) == N_T1
    check_workers(hits[:, 0], 1, N_T1)
    telemetry["task1"]["buggy_8_thread_runs"] = []
    set_num_threads(8)
    for trial in range(1, 11):
        hits = np.zeros((8, PAD_STRIDE), dtype=np.int64)
        (bad_hist, bad_w), sec = timed(buggy_hist_omp, data_t1, weights_t1, BINS_T1, hits)
        record = {"run": trial, "seconds": sec,
                  "lost_counts": N_T1 - int(bad_hist.sum()),
                  "max_count_discrepancy": int(np.max(np.abs(bad_hist - ref_hist))),
                  "max_weight_discrepancy": float(np.max(np.abs(bad_w - ref_wsums))),
                  "worker_hits": check_workers(hits[:, 0], 8, N_T1)}
        telemetry["task1"]["buggy_8_thread_runs"].append(record)
        print(record, flush=True)
    safe_ref = None
    for t in THREAD_COUNTS:
        set_num_threads(t)
        hits = np.zeros((t, PAD_STRIDE), dtype=np.int64)
        (_, _), bad_seconds = timed(buggy_hist_omp, data_t1, weights_t1, BINS_T1, hits)
        bad_workers = check_workers(hits[:, 0], t, N_T1)
        (hist_t1, wsums_t1, workers), sec = timed(safe_hist_omp, data_t1, weights_t1, BINS_T1)
        assert np.array_equal(hist_t1, ref_hist)
        assert np.allclose(wsums_t1, ref_wsums, rtol=1e-12, atol=1e-9)
        if safe_ref is None:
            safe_ref = (hist_t1.copy(), wsums_t1.copy())
        assert np.array_equal(hist_t1, safe_ref[0])
        assert np.array_equal(wsums_t1.view(np.uint64), safe_ref[1].view(np.uint64)), "Non-identical weighted sums"
        record = {"safe_seconds": sec, "buggy_seconds": bad_seconds,
                  "worker_hits": check_workers(workers, t, N_T1), "buggy_worker_hits": bad_workers,
                  "total_count": int(hist_t1.sum()), "bit_identical": True,
                  "max_weight_difference_vs_naive_reference": float(np.max(np.abs(wsums_t1 - ref_wsums)))}
        telemetry["task1"][str(t)] = record
        print(f"{t} threads: {record}", flush=True)
    print(DIAGNOSIS_T1, flush=True)

    print("\nTASK 2: False sharing", flush=True)
    for t in THREAD_COUNTS:
        set_num_threads(t)
        hits = np.zeros((t, PAD_STRIDE), dtype=np.int64)
        unpadded_state_omp(32, STUDENT_ID, hits)
        padded_state_omp(32, STUDENT_ID, hits)
        hits[:] = 0
        unpadded, unpadded_sec = timed(unpadded_state_omp, ITERS_T2, STUDENT_ID, hits)
        unpadded_workers = check_workers(hits[:, 0], t, t * ITERS_T2)
        hits[:] = 0
        padded, padded_sec = timed(padded_state_omp, ITERS_T2, STUDENT_ID, hits)
        padded_workers = check_workers(hits[:, 0], t, t * ITERS_T2)
        state_t2 = padded[:, 0].copy()
        assert np.array_equal(unpadded, state_t2), "Padded and unpadded states differ"
        record = {"unpadded_seconds": unpadded_sec, "padded_seconds": padded_sec,
                  "speedup_unpadded_over_padded": unpadded_sec / padded_sec,
                  "unpadded_worker_hits": unpadded_workers, "padded_worker_hits": padded_workers,
                  "exact_equality": True}
        telemetry["task2"][str(t)] = record
        print(f"{t} threads: {record}", flush=True)
    print(f"Task 2 speedup at 8 threads: {telemetry['task2']['8']['speedup_unpadded_over_padded']:.4f}x", flush=True)
    print(DIAGNOSIS_T2, flush=True)

    print("\nTASK 3: Irregular workload and atomic chunk scheduler", flush=True)
    rows = np.arange(ROWS_T3, dtype=np.int64)
    work_units = 40 + ((rows * 7919 + STUDENT_ID) % SKEW_MOD) ** 2
    chunks, prep_sec = timed(make_balanced_chunks, work_units)
    telemetry["task3"]["chunk_preparation_seconds"] = prep_sec
    tiny = work_units[:256]
    tiny_chunks = make_balanced_chunks(tiny)
    set_num_threads(1)
    static_skew_omp(tiny)
    balanced_skew_omp(tiny, tiny_chunks)
    for t in THREAD_COUNTS:
        set_num_threads(t)
        (out_static, static_ops), static_sec = timed(static_skew_omp, work_units)
        (out_t3, balanced_ops, claimed), balanced_sec = timed(balanced_skew_omp, work_units, chunks)
        diff = float(np.max(np.abs(out_static - out_t3)))
        assert diff < 1e-11, "Static and balanced row scores differ"
        assert claimed == len(chunks), "Not all chunks claimed exactly once"
        static_workers = check_workers(static_ops, t, work_units.sum())
        balanced_workers = check_workers(balanced_ops, t, work_units.sum())
        ratio = imbalance(balanced_ops)
        if t == 8:
            assert ratio < 1.15, f"Balanced load imbalance {ratio} is not below 1.15"
        record = {"static_seconds": static_sec, "balanced_seconds": balanced_sec,
                  "static_imbalance_ratio": imbalance(static_ops), "balanced_imbalance_ratio": ratio,
                  "static_worker_ops": static_workers, "balanced_worker_ops": balanced_workers,
                  "max_abs_diff": diff, "chunks_claimed": int(claimed),
                  "kernel_speedup": static_sec / balanced_sec,
                  "speedup_including_chunk_preparation": static_sec / (balanced_sec + prep_sec)}
        telemetry["task3"][str(t)] = record
        print(f"{t} threads: {record}", flush=True)
    print(DIAGNOSIS_T3, flush=True)

    print("\nTASK 4: Red-black SOR PDE solver", flush=True)
    initial = initial_grid()
    set_num_threads(1)
    solve_pde_omp(initial, OMEGA_SOR, 1)
    grid_ref = None
    residual_ref = None
    base_sec = None
    for t in THREAD_COUNTS:
        set_num_threads(t)
        (grid_t4, residuals, workers), sec = timed(solve_pde_omp, initial, OMEGA_SOR, SOR_SWEEPS)
        if grid_ref is None:
            grid_ref = grid_t4.copy()
            residual_ref = residuals.copy()
            base_sec = sec
        diff = float(np.max(np.abs(grid_t4 - grid_ref)))
        assert diff < 1e-9, "Parallel PDE solution differs from one-thread reference"
        assert np.array_equal(grid_t4[0, :], initial[0, :])
        assert np.array_equal(grid_t4[-1, :], initial[-1, :])
        assert np.array_equal(grid_t4[:, 0], initial[:, 0])
        assert np.array_equal(grid_t4[:, -1], initial[:, -1])
        assert np.all(np.isfinite(residuals)) and np.all(residuals >= 0.0)
        assert np.max(np.abs(residuals - residual_ref)) < 1e-9
        assert residuals[-1] < residuals[0], "SOR residual did not decrease overall"
        record = {"seconds": sec, "speedup_vs_1_thread": base_sec / sec,
                  "max_abs_diff": diff, "initial_max_delta": float(residuals[0]),
                  "final_max_delta": float(residuals[-1]), "sweeps": SOR_SWEEPS,
                  "worker_hits": check_workers(workers, t, (GRID_H - 2) * (GRID_W - 2) * SOR_SWEEPS)}
        telemetry["task4"][str(t)] = record
        print(f"{t} threads: {record}", flush=True)
    telemetry["task4"]["max_delta_history_8_threads"] = residuals.tolist()

    # FINAL SECTION: DETERMINISTIC VERIFICATION & TELEMETRY BUNDLE
    set_num_threads(8 if (os.cpu_count() or 1) >= 8 else os.cpu_count())
    for idx, diag in enumerate([DIAGNOSIS_T1, DIAGNOSIS_T2, DIAGNOSIS_T3], start=1):
        assert isinstance(diag, str) and len(diag.strip()) >= 80, f"Complete DIAGNOSIS_T{idx}!"

    checksum_blob = (
        f"{STUDENT_ID}|"
        f"{int(np.sum(hist_t1))}|{float(np.sum(wsums_t1)):.4f}|"
        f"{int(np.bitwise_xor.reduce(state_t2))}|"
        f"{float(np.sum(out_t3)):.6f}|"
        f"{float(np.sum(grid_t4)):.6f}"
    )
    lab_digest = hashlib.sha256(checksum_blob.encode()).hexdigest()[:20].upper()
    bundle = {
        "instructor": "Instructor - Sufyan bin Uzayr",
        "student_name": STUDENT_NAME,
        "student_id": STUDENT_ID,
        "omp_layer": nb.threading_layer(),
        "cpu_cores": os.cpu_count(),
        "verification_digest": lab_digest,
    }
    print("\n=== OPENMP PYTHON LAB VERIFICATION BUNDLE ===", flush=True)
    print(json.dumps(bundle, indent=2), flush=True)
    directory = Path(__file__).resolve().parent
    bundle_path = directory / f"openmp_lab_{STUDENT_ID}_verification.json"
    telemetry_path = directory / f"openmp_lab_{STUDENT_ID}_telemetry.json"
    bundle_path.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    telemetry_path.write_text(json.dumps({"verification": bundle, "benchmarks": telemetry,
                                        "diagnoses": [DIAGNOSIS_T1, DIAGNOSIS_T2, DIAGNOSIS_T3]}, indent=2) + "\n", encoding="utf-8")
    print(f"Verification saved: {bundle_path}", flush=True)
    print(f"Detailed telemetry saved: {telemetry_path}", flush=True)


if __name__ == "__main__":
    run_lab()
