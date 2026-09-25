/* Native OpenMP implementation of the worksheet's scaling, false sharing and
 * scheduling experiments. Build:
 * gcc -O2 -Wall -Wextra -std=c11 -fopenmp collatz.c -o collatz
 * Usage: ./collatz N threads packed|reduction static|dynamic|guided chunk
 * Probe: ./collatz --probe
 */
#include "collatz_common.h"
#include <string.h>

/* Each rank owns a distinct counter, but adjacent counters may share a line.
 * Volatile forces actual loads/stores instead of optimizing away updates.
 * It is NOT a synchronization primitive; distinct elements have one writer each.
 * The mitigated version uses an OpenMP reduction rather than guessed padding.
 */
int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--probe") == 0) {
        printf("%d,%d,%d,%.12g\n", omp_get_max_threads(), omp_get_num_procs(), _OPENMP, omp_get_wtick());
        return 0;
    }
    if (argc != 6) return 2;
    uint64_t n = strtoull(argv[1], NULL, 10);
    int k = atoi(argv[2]), chunk = atoi(argv[5]);
    int packed = strcmp(argv[3], "packed") == 0;
    if (!n || k < 1 || k > 256 || chunk < 0 || (!packed && strcmp(argv[3],"reduction"))) return 2;
    omp_sched_t schedule;
    if (!strcmp(argv[4], "static")) schedule = omp_sched_static;
    else if (!strcmp(argv[4], "dynamic")) schedule = omp_sched_dynamic;
    else if (!strcmp(argv[4], "guided")) schedule = omp_sched_guided;
    else return 2;
    omp_set_dynamic(0);
    omp_set_schedule(schedule, chunk);
    for (int run = 1; run <= 3; ++run) {
        volatile int *counts = calloc((size_t)k, sizeof(int));
        uint64_t *work = calloc((size_t)k, sizeof(uint64_t));
        double *active = calloc((size_t)k, sizeof(double));
        if (!counts || !work || !active) return 3;
        uint64_t sum = 0, hits = 0;
        uint32_t max_steps = 0;
        int actual = 0;
        time_t stamp = time(NULL);
        double start = omp_get_wtime();
        #pragma omp parallel num_threads(k) reduction(+:sum,hits) reduction(max:max_steps)
        {
            int tid = omp_get_thread_num();
            #pragma omp single
            actual = omp_get_num_threads();
            uint64_t own_work = 0;
            double begin = omp_get_wtime();
            if (packed) {
                #pragma omp for schedule(runtime) nowait
                for (uint64_t i = 1; i <= n; ++i) {
                    uint32_t s = collatz_steps(i);
                    sum += s; own_work += s;
                    if (s > max_steps) max_steps = s;
                    if (s > 100) counts[tid]++;
                }
                hits += (uint64_t)counts[tid];
            } else {
                #pragma omp for schedule(runtime) nowait
                for (uint64_t i = 1; i <= n; ++i) {
                    uint32_t s = collatz_steps(i);
                    sum += s; own_work += s;
                    if (s > max_steps) max_steps = s;
                    if (s > 100) ++hits;
                }
            }
            active[tid] = omp_get_wtime() - begin;
            work[tid] = own_work;
        }
        double elapsed = omp_get_wtime() - start;
        printf("%d,%d,%.9f,%u,%" PRIu64 ",%" PRIu64 ",",run,actual,elapsed,max_steps,sum % MOD,hits);
        for (int t=0;t<actual;++t) printf("%s%" PRIu64,t?";":"",work[t]);
        printf(",");
        for (int t=0;t<actual;++t) printf("%s%.9f",t?";":"",active[t]);
        printf(",%lld\n",(long long)stamp);
        fflush(stdout);
        free((void *)counts); free(work); free(active);
    }
    return 0;
}
