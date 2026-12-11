// Reference for lsort: same data generator, same timing window.
// mode "std"   : single-thread std::sort (C++ analogue of Rust sort_unstable)
// mode "radix" : the exact same 8-thread MSB+LSD radix as lsort, plain C++ threads
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <algorithm>
#include <thread>
#include <vector>
#include <chrono>
static void lsort_radix_bucket(uint32_t *src, uint32_t *tmp, int count) {
  if (count <= 1) return;
  uint32_t c0[1024], c1[1024], c2[512];
  memset(c0,0,sizeof c0); memset(c1,0,sizeof c1); memset(c2,0,sizeof c2);
  for (int i=0;i<count;i++){uint32_t v=src[i];c0[v&1023]++;c1[(v>>10)&1023]++;c2[(v>>20)&511]++;}
  uint32_t s0=0,s1=0,s2=0;
  for(int i=0;i<1024;i++){uint32_t t0=c0[i];c0[i]=s0;s0+=t0;uint32_t t1=c1[i];c1[i]=s1;s1+=t1;}
  for(int i=0;i<512;i++){uint32_t t2=c2[i];c2[i]=s2;s2+=t2;}
  for(int i=0;i<count;i++){uint32_t v=src[i];tmp[c0[v&1023]++]=v;}
  for(int i=0;i<count;i++){uint32_t v=tmp[i];src[c1[(v>>10)&1023]++]=v;}
  for(int i=0;i<count;i++){uint32_t v=src[i];tmp[c2[(v>>20)&511]++]=v;}
  memcpy(src,tmp,(size_t)count*4);
}
int main(int argc,char**argv){
  int n=10000000; const char*mode=argc>1?argv[1]:"std";
  std::vector<uint32_t> src(n),dst(n),tmp(n);
  uint64_t rng=0x123456789ABCDEF0ULL;
  for(int i=0;i<n;i++){rng^=rng>>12;rng^=rng<<25;rng^=rng>>27;src[i]=(uint32_t)((rng*0x2545F4914F6CDD1DULL)>>32);}
  auto t0=std::chrono::steady_clock::now();
  if(!strcmp(mode,"std")){ dst=src; t0=std::chrono::steady_clock::now(); std::sort(dst.begin(),dst.end()); }
  else {
    int counts[8]={0},off[8],cur[8],acc=0;
    for(int i=0;i<n;i++)counts[src[i]>>29]++;
    for(int b=0;b<8;b++){off[b]=acc;acc+=counts[b];}
    memcpy(cur,off,sizeof cur);
    for(int i=0;i<n;i++){uint32_t v=src[i];dst[cur[v>>29]++]=v;}
    std::vector<std::thread> th;
    for(int k=0;k<8;k++) th.emplace_back(lsort_radix_bucket,dst.data()+off[k],tmp.data()+off[k],counts[k]);
    for(auto&t:th)t.join();
  }
  double dt=std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count();
  bool ok=std::is_sorted(dst.begin(),dst.end());
  printf("%s: %.2f ms (%.1f M/s) verified=%s\n",mode,dt*1e3,n/dt/1e6,ok?"OK":"FAIL");
}
