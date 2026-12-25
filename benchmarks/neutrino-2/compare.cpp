// compare MODEL TEXT N_PROMPT N_STEPS: decodes a text in small batches, some of which end in wrong tokens that are taken back afterwards, in three contexts:
// A the ordinary graph, B the single-op layer passes, C the ordinary graph one token at a time (how much the batch size alone changes). Compares the logits of the right tokens.
// compare time MODEL TEXT N_PROMPT N_STEPS: times steps of 1 to 5 tokens on both paths
#include "llama.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <random>
#include <sstream>
#include <string>
#include <vector>
static int n_vocab;
static void decode(llama_context * c, const std::vector<llama_token> & t, int pos, bool all) {
    llama_batch b = llama_batch_init(t.size(), 0, 1); b.n_tokens = t.size();
    for (size_t i = 0; i < t.size(); ++i) { b.token[i] = t[i]; b.pos[i] = pos + i; b.n_seq_id[i] = 1; b.seq_id[i][0] = 0; b.logits[i] = all || i + 1 == t.size(); }
    if (int r = llama_decode(c, b)) { fprintf(stderr, "decode failed: %d\n", r); exit(1); }
    llama_batch_free(b);
}
static std::vector<double> logp(const float * l) { double m = -1e30, s = 0; for (int i = 0; i < n_vocab; ++i) m = std::max(m, (double) l[i]); std::vector<double> r(n_vocab); for (int i = 0; i < n_vocab; ++i) s += std::exp(l[i] - m); s = std::log(s) + m; for (int i = 0; i < n_vocab; ++i) r[i] = l[i] - s; return r; }
struct stat { double kl = 0, kl_max = 0, diff = 0; int n = 0, top = 0; std::vector<double> all;
    void add(const std::vector<float> & x, const float * y) { auto p = logp(x.data()), q = logp(y); double k = 0, d = 0; int a = 0, b = 0; for (int i = 0; i < n_vocab; ++i) { if (p[i] > -40) { k += std::exp(p[i])*(p[i] - q[i]); } if (p[i] > -12) d = std::max(d, std::abs(p[i] - q[i])); if (p[i] > p[a]) a = i; if (q[i] > q[b]) b = i; } kl += k; kl_max = std::max(kl_max, k); diff += d; n++; top += a == b; all.push_back(k); }
    void print(const char * name) { std::sort(all.begin(), all.end()); printf("%-34s %4d tokens: KL mean %.6f median %.6f max %.4f, largest log-probability difference (mean) %.3f, same first choice %.2f%%\n", name, n, kl/n, all[n/2], kl_max, diff/n, 100.0*top/n); } };
int main(int argc, char ** argv) {
    bool timing = !strcmp(argv[1], "time"); if (timing) { ++argv; --argc; }
    llama_log_set([](ggml_log_level l, const char * s, void *) { if (l >= GGML_LOG_LEVEL_WARN || strstr(s, "single-op")) fputs(s, stderr); }, nullptr);
    llama_backend_init(); auto mp = llama_model_default_params(); mp.n_gpu_layers = 99; llama_model * m = llama_model_load_from_file(argv[1], mp); const llama_vocab * v = llama_model_get_vocab(m); n_vocab = llama_vocab_n_tokens(v);
    std::ifstream f(argv[2]); std::stringstream ss; ss << f.rdbuf(); std::string text = ss.str(); int np = atoi(argv[3]), steps = atoi(argv[4]);
    std::vector<llama_token> t(text.size() + 8); t.resize(llama_tokenize(v, text.data(), text.size(), t.data(), t.size(), true, true)); if ((int) t.size() < np + (timing ? 64 : 0)) { fprintf(stderr, "text too short: %zu\n", t.size()); return 1; }
    auto cp = llama_context_default_params(); cp.n_ctx = std::max(8192, (np + 8192)/1024*1024); cp.n_batch = 2048; cp.n_ubatch = 512; cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED; cp.n_rs_seq = getenv("N_RS") ? atoi(getenv("N_RS")) : 4;
    const char * fast[3] = { "0", "8", "0" }; llama_context * c[3]; int nc = timing ? 2 : 3;
    for (int k = 0; k < nc; ++k) { setenv("INKLING2_FAST", fast[k], 1); c[k] = llama_init_from_model(m, cp); if (!c[k]) return 1;
        for (int i = 0; i < np; i += 2048) decode(c[k], std::vector<llama_token>(t.begin() + i, t.begin() + std::min(np, i + 2048)), i, false); llama_synchronize(c[k]); }
    if (timing) {
        for (int n = 1; n <= 5; ++n) for (int k = 0; k < 2; ++k) { setenv("INKLING2_FAST", fast[k], 1); std::vector<double> ms; int pos = np;
            for (int s = 0; s < steps; ++s) { auto a = std::chrono::steady_clock::now(); decode(c[k], std::vector<llama_token>(t.begin() + pos, t.begin() + pos + n), pos, true); llama_synchronize(c[k]); ms.push_back(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - a).count()); if (n > 1) llama_memory_seq_rm(llama_get_memory(c[k]), 0, pos + 1, -1); pos = pos + 1 - np >= 60 ? pos + 1 : pos + 1; if (pos + n >= (int) t.size()) break; }
            llama_memory_seq_rm(llama_get_memory(c[k]), 0, np, -1); std::sort(ms.begin() + ms.size()/4, ms.end()); size_t rest = ms.size() - ms.size()/4; printf("%d tokens, %s: median %.2f ms, best %.2f\n", n, k ? "single ops" : "ordinary  ", ms[ms.size()/4 + rest/2], ms[ms.size()/4]); fflush(stdout);
            // the states can not go back that far, so read the end of the prompt again
            llama_memory_clear(llama_get_memory(c[k]), true); for (int i = 0; i < np; i += 2048) decode(c[k], std::vector<llama_token>(t.begin() + i, t.begin() + std::min(np, i + 2048)), i, false); llama_synchronize(c[k]); }
        return 0;
    }
    std::mt19937 rng(7); stat ab[9], ac, all, wrong; int pos = np, n_back = 0;
    for (int s = 0; s < steps && pos + 8 < (int) t.size(); ++s) {
        int right = 1 + rng() % 3, bad = rng() % 3; if (right + bad > (int) cp.n_rs_seq + 1) bad = cp.n_rs_seq + 1 - right;
        std::vector<llama_token> b(t.begin() + pos, t.begin() + pos + right); for (int i = 0; i < bad; ++i) b.push_back(1000 + rng() % 50000);
        std::vector<std::vector<float>> ref;
        setenv("INKLING2_FAST", "0", 1); decode(c[0], b, pos, true); for (size_t i = 0; i < b.size(); ++i) { const float * l = llama_get_logits_ith(c[0], i); ref.emplace_back(l, l + n_vocab); }
        setenv("INKLING2_FAST", "8", 1); decode(c[1], b, pos, true); for (size_t i = 0; i < b.size(); ++i) { const float * l = llama_get_logits_ith(c[1], i); if ((int) i < right) { ab[b.size()].add(ref[i], l); all.add(ref[i], l); } else wrong.add(ref[i], l); }
        setenv("INKLING2_FAST", "0", 1); for (int i = 0; i < right; ++i) { decode(c[2], { b[i] }, pos + i, true); ac.add(ref[i], llama_get_logits_ith(c[2], 0)); }
        pos += right; if (bad) { ++n_back; for (int k = 0; k < 2; ++k) if (!llama_memory_seq_rm(llama_get_memory(c[k]), 0, pos, -1)) { fprintf(stderr, "seq_rm failed\n"); return 1; } }
    }
    for (int n = 1; n < 9; ++n) if (ab[n].n) ab[n].print(("single ops, steps of " + std::to_string(n)).c_str());
    all.print("single ops, all"); if (wrong.n) wrong.print("  tokens taken back later"); ac.print("ordinary graph one by one"); printf("%d steps ended in tokens that were taken back\n", n_back);
}
