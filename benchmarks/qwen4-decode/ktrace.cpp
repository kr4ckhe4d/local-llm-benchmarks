// LD_PRELOAD kernel tracer: sums GPU time per kernel name (roctracer HIP_OPS activity), prints on exit.
// Build: g++ -O2 -shared -fPIC -D__HIP_PLATFORM_AMD__ -I/opt/rocm/include -I/opt/rocm/include/roctracer ktrace.cpp -o libktrace.so -L/opt/rocm/lib -lroctracer64
// KTRACE_SKIP=N ignores the first N dispatches (load/prefill), KTRACE_DIV=steps divides totals for per-step numbers.
#include <roctracer/roctracer.h>
#include <roctracer/roctracer_hip.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <vector>
#include <algorithm>
#include <cxxabi.h>
struct Acc { double ns = 0; long n = 0; };
static std::map<std::string, Acc>* g_acc;
static std::mutex g_mu;
static long g_seen = 0, g_skip = 0;
static std::string short_name(const char* nm) {
  if (!nm) return "?";
  int st = 0; char* dm = abi::__cxa_demangle(nm, nullptr, nullptr, &st);
  std::string s = (st == 0 && dm) ? dm : nm; free(dm);
  for (const char* junk : {"(anonymous namespace)::", "void ", "yskn_q4::"}) {
    for (auto q = s.find(junk); q != std::string::npos; q = s.find(junk)) s.erase(q, strlen(junk));
  }
  int depth = 0; size_t p = std::string::npos;  // cut at the '(' of the argument list, not one inside template args
  for (size_t i = 0; i < s.size(); ++i) {
    if (s[i] == '<') ++depth; else if (s[i] == '>') --depth;
    else if (s[i] == '(' && depth == 0) { p = i; break; }
  }
  if (p != std::string::npos) s = s.substr(0, p);
  if (s.size() > 140) s = s.substr(0, 140);
  return s;
}
static void cb(const char* begin, const char* end, void*) {
  std::lock_guard<std::mutex> lk(g_mu);
  for (const roctracer_record_t* r = (const roctracer_record_t*)begin; (const char*)r < end; roctracer_next_record(r, &r)) {
    if (r->domain != ACTIVITY_DOMAIN_HIP_OPS) continue;
    if (r->op != HIP_OP_ID_DISPATCH) continue;
    if (g_seen++ < g_skip) continue;
    static long seq_n = getenv("KTRACE_SEQ") ? atol(getenv("KTRACE_SEQ")) : 0;
    static long seq_i = 0; static uint64_t prev_end = 0;
    if (seq_i < seq_n) { fprintf(stderr, "SEQ %4ld gap %6.2f dur %7.2f  %s\n", seq_i, prev_end ? (double(r->begin_ns) - double(prev_end)) / 1e3 : 0.0, (r->end_ns - r->begin_ns) / 1e3, short_name(r->kernel_name).c_str()); ++seq_i; }
    prev_end = r->end_ns;
    auto& a = (*g_acc)[short_name(r->kernel_name)];
    a.ns += double(r->end_ns - r->begin_ns); a.n++;
  }
}
__attribute__((constructor)) static void init() {
  g_acc = new std::map<std::string, Acc>();
  if (getenv("KTRACE_SKIP")) g_skip = atol(getenv("KTRACE_SKIP"));
  roctracer_properties_t p{}; p.buffer_size = 1 << 24; p.buffer_callback_fun = cb;
  roctracer_open_pool(&p);
  roctracer_enable_domain_activity(ACTIVITY_DOMAIN_HIP_OPS);
}
__attribute__((destructor)) static void fini() {
  roctracer_flush_activity();
  roctracer_disable_domain_activity(ACTIVITY_DOMAIN_HIP_OPS);
  roctracer_flush_activity();
  const double div = getenv("KTRACE_DIV") ? atof(getenv("KTRACE_DIV")) : 1.0;
  std::vector<std::pair<std::string, Acc>> v(g_acc->begin(), g_acc->end());
  std::sort(v.begin(), v.end(), [](auto& a, auto& b) { return a.second.ns > b.second.ns; });
  double tot = 0; for (auto& e : v) tot += e.second.ns;
  fprintf(stderr, "\n== ktrace: %ld dispatches traced, %.3f ms total GPU (per step %.3f ms)\n", g_seen - g_skip, tot / 1e6, tot / 1e6 / div);
  for (size_t i = 0; i < v.size() && i < 45; ++i)
    fprintf(stderr, "%8.1f us/step %5.1f%% %6.1f calls/step %7.2f us/call  %s\n", v[i].second.ns / 1e3 / div, 100 * v[i].second.ns / tot,
            v[i].second.n / div, v[i].second.ns / 1e3 / v[i].second.n, v[i].first.c_str());
}
