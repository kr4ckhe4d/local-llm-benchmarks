#include <stdio.h>
#include <stdlib.h>
#include <omp.h>
#define N (512UL*1024*1024/8)
int main(){double *a=malloc(N*8),*b=malloc(N*8),*c=malloc(N*8);
#pragma omp parallel for
for(size_t i=0;i<N;i++){a[i]=1;b[i]=2;c[i]=0;}
double best=1e9;for(int k=0;k<10;k++){double t=omp_get_wtime();
#pragma omp parallel for
for(size_t i=0;i<N;i++)a[i]=b[i]+3.0*c[i];
t=omp_get_wtime()-t;if(t<best)best=t;}
printf("%d threads triad %.1f GB/s\n",omp_get_max_threads(),3.0*N*8/best/1e9);}
