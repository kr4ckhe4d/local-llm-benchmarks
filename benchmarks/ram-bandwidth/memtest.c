// Userspace RAM test: memtest GIB SECONDS. Writes address-derived pseudo-random data over GIB, reads it back twice
// (the second time after a hold), then the inverse; every fifth pair holds 20 s. Exit 1 if any word was wrong.
// gcc -O3 -march=native -fopenmp memtest.c -o memtest
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <sys/mman.h>
#include <unistd.h>
#include <time.h>
#include <omp.h>
#include <immintrin.h>
static inline uint64_t h(uint64_t x){x^=x>>31;x*=0x9E3779B97F4A7C15ull;x^=x>>29;x*=0xBF58476D1CE4E5B9ull;return x^(x>>32);}
static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int c,char**v){if(c<3)return 2;uint64_t n=(uint64_t)atoi(v[1])<<27;double lim=atof(v[2]);
 uint64_t*p=mmap(0,n*8,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_NORESERVE,-1,0);if(p==MAP_FAILED){perror("mmap");return 2;}
 madvise(p,n*8,MADV_HUGEPAGE);double t0=now();uint64_t total=0;int shown=0;
 for(int pass=0;now()-t0<lim;pass++){uint64_t s=h(pass/2+12345),inv=(pass&1)?~0ull:0,bad=0;
  #pragma omp parallel for schedule(static)
  for(uint64_t i=0;i<n;i++)_mm_stream_si64((long long*)&p[i],h(i+s)^inv);
  _mm_sfence();
  for(int r=0;r<2;r++){ if(r)sleep((pass/2)%5==0?20:1);
   #pragma omp parallel for schedule(static) reduction(+:bad)
   for(uint64_t i=0;i<n;i++){uint64_t w=h(i+s)^inv,g=((volatile uint64_t*)p)[i];if(g!=w){bad++;
    #pragma omp critical
    if(shown++<200)printf("BAD pass %d read %d idx %#lx want %016lx got %016lx xor %016lx\n",pass,r,i,w,g,w^g);}}}
  total+=bad;printf("pass %d done %.0f s bad(total)=%lu\n",pass,now()-t0,total);fflush(stdout);fsync(1);}
 printf("FINISHED bad(total)=%lu\n",total);return total?1:0;}
