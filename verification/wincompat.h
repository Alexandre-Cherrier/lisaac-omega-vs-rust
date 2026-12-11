/* Linux shim for the Win32 timing API used by the benchmarks (QueryPerformanceCounter). */
#ifndef _WIN32
#include <time.h>
#include <stdint.h>
typedef union { int64_t QuadPart; } LARGE_INTEGER;
static inline int QueryPerformanceFrequency(LARGE_INTEGER *f) { f->QuadPart = 1000000000LL; return 1; }
static inline int QueryPerformanceCounter(LARGE_INTEGER *c) {
  struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
  c->QuadPart = (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec; return 1; }
#endif
