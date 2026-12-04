"""Task 3: parallel SHA-256 collision-candidate generation, serial global reduction."""
import hashlib
import struct
from common import calibrate, pool_trial, run_task, seed_for

# Deliberately use a truncated SHA-256 prefix to create observable candidate
# collisions. These are NOT collisions of the full SHA-256 digest.
PREFIX_BITS = 12
ROUNDS = 256


def kernel(k, worker_id):
    seed = seed_for(worker_id).to_bytes(32, 'big')
    h = hashlib.sha256
    kept = []
    for i in range(k):
        digest = h(seed + i.to_bytes(8, 'little')).digest()
        for _ in range(ROUNDS-1):
            digest = h(digest).digest()
        # Keep 1/8 of candidates using independent digest bits.
        if digest[2] & 7 == 0:
            prefix = int.from_bytes(digest[:2], 'big') >> (16-PREFIX_BITS)
            kept.append((prefix, digest, worker_id, i))
    return kept


def merge_sort(items):
    # Bottom-up deterministic merge sort; no parallel sorting in the parent.
    n = len(items)
    src = items
    dst = [None] * n
    width = 1
    while width < n:
        for lo in range(0, n, 2*width):
            mid, hi = min(lo+width,n), min(lo+2*width,n)
            a,b,c = lo,mid,lo
            while a < mid and b < hi:
                if src[a] <= src[b]:
                    dst[c] = src[a]; a += 1
                else:
                    dst[c] = src[b]; b += 1
                c += 1
            if a < mid: dst[c:hi] = src[a:mid]
            elif b < hi: dst[c:hi] = src[b:hi]
        src,dst = dst,src
        width *= 2
    return src


def reduce(results):
    # Deduplicate by full digest; keep the lexicographically first candidate.
    unique = {}
    for batch in results:
        for item in batch:
            old = unique.get(item[1])
            if old is None or item < old:
                unique[item[1]] = item
    ordered = merge_sort(list(unique.values()))
    h = hashlib.sha256()
    count_pairs = 0
    cross_worker_pairs = 0
    last_prefix = None
    count = 0
    by_worker = {}
    for prefix,digest,wid,i in ordered:
        if prefix != last_prefix:
            last_prefix = prefix
            count = 0
            by_worker = {}
        # Exact cross-correlation count of all matching-prefix pairs,
        # with a separate count for pairs from different workers.
        count_pairs += count
        cross_worker_pairs += count-by_worker.get(wid,0)
        count += 1
        by_worker[wid] = by_worker.get(wid,0)+1
        h.update(struct.pack('<HQQ',prefix,wid,i)); h.update(digest)
    h.update(struct.pack('<QQ',count_pairs,cross_worker_pairs))
    return h.hexdigest(), {"prefix_bits": PREFIX_BITS, "sha_rounds": ROUNDS,
                           "retained": sum(map(len,results)), "unique":len(ordered),
                           "matching_prefix_pairs": count_pairs,
                           "cross_worker_pairs": cross_worker_pairs}


def trial(p, base, mode="default"):
    return pool_trial(3, p, base, kernel, reduce)


def calibration():
    return calibrate(3, trial, 50_000, 155, 150, 165)


if __name__ == '__main__':
    run_task(3, trial, calibration)
