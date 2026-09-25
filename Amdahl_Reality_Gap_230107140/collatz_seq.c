/* Build: gcc -O2 -Wall -Wextra -std=c11 -fopenmp collatz_seq.c -o collatz_seq
 * OpenMP supplies the wall clock only; the calculation is sequential.
 * Usage: ./collatz_seq N
 */
#include "collatz_common.h"
int main(int argc, char **argv) {
    if (argc != 2) return 2;
    uint64_t n = strtoull(argv[1], NULL, 10);
    if (!n) return 2;
    for (int run = 1; run <= 3; ++run) {
        uint64_t sum = 0, hits = 0;
        uint32_t max_steps = 0;
        time_t stamp = time(NULL);
        double start = omp_get_wtime();
        for (uint64_t i = 1; i <= n; ++i) {
            uint32_t s = collatz_steps(i);
            sum += s;
            if (s > max_steps) max_steps = s;
            if (s > 100) ++hits;
        }
        double elapsed = omp_get_wtime() - start;
        printf("%d,1,%.9f,%u,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%.9f,%lld\n",
               run, elapsed, max_steps, sum % MOD, hits, sum, elapsed, (long long)stamp);
        fflush(stdout);
    }
    return 0;
}
