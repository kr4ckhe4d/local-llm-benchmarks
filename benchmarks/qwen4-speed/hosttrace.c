// hosttrace.so: LD_PRELOAD into Radiance; writes when each thread rings a queue's doorbell, waits on a signal or sleeps, into the file HOSTTRACE_OUT
// (a shared map, so nothing has to be flushed). Times are CLOCK_BOOTTIME, the clock of the start and end times RADIANCE_AQL_STAMP writes.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
typedef struct { uint64_t h; } sig_t;
typedef struct { uint64_t t0, t1, a, b; uint32_t tid, kind; } ev_t;
static ev_t* E; static _Atomic uint64_t* N; static uint64_t CAP; static __thread uint32_t me;
static inline uint64_t now(void) { struct timespec t; clock_gettime(CLOCK_BOOTTIME, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static inline void put(uint32_t k, uint64_t t0, uint64_t t1, uint64_t a, uint64_t b) {
    if (!E) return;
    if (!me) me = (uint32_t)syscall(SYS_gettid);
    uint64_t i = atomic_fetch_add_explicit(N, 1, memory_order_relaxed); if (i >= CAP) return;
    E[i] = (ev_t){t0, t1, a, b, me, k};
}
__attribute__((constructor)) static void init(void) {
    const char* p = getenv("HOSTTRACE_OUT"); if (!p) return;
    int fd = open(p, O_RDWR | O_CREAT, 0666); if (fd < 0) return;
    size_t len = 256u << 20; if (ftruncate(fd, (off_t)len)) return;
    void* m = mmap(0, len, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0); if (m == MAP_FAILED) return;
    N = (_Atomic uint64_t*)m; CAP = (len - 64) / sizeof(ev_t); E = (ev_t*)((char*)m + 64);
}
#define REAL(ret, name, ...) static ret (*real)(__VA_ARGS__); if (!real) real = (ret(*)(__VA_ARGS__))dlsym(RTLD_NEXT, name)
void hsa_signal_store_relaxed(sig_t s, int64_t v) { REAL(void, "hsa_signal_store_relaxed", sig_t, int64_t); uint64_t t = now(); real(s, v); put(1, t, now(), s.h, (uint64_t)v); }
void hsa_signal_store_screlease(sig_t s, int64_t v) { REAL(void, "hsa_signal_store_screlease", sig_t, int64_t); uint64_t t = now(); real(s, v); put(2, t, now(), s.h, (uint64_t)v); }
int64_t hsa_signal_wait_scacquire(sig_t s, int c, int64_t v, uint64_t hint, int st) {
    REAL(int64_t, "hsa_signal_wait_scacquire", sig_t, int, int64_t, uint64_t, int); uint64_t t = now(); int64_t r = real(s, c, v, hint, st); put(3 + 10 * (uint32_t)st, t, now(), s.h, (uint64_t)r); return r; }
int nanosleep(const struct timespec* a, struct timespec* b) { REAL(int, "nanosleep", const struct timespec*, struct timespec*); uint64_t t = now(); int r = real(a, b); put(4, t, now(), (uint64_t)a->tv_nsec, 0); return r; }
