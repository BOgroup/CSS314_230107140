#ifndef COLLATZ_COMMON_H
#define COLLATZ_COMMON_H
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <omp.h>
#define MOD UINT64_C(1000000007)

/* The worksheet's stopping-time definition: every odd or even step counts. */
static inline uint32_t collatz_steps(uint64_t n) {
    uint32_t steps = 0;
    while (n > 1) {
        if ((n & 1u) == 0) n >>= 1;
        else n = 3 * n + 1;
        ++steps;
    }
    return steps;
}
#endif
