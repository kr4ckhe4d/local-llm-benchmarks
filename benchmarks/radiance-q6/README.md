# Radiance vs llama.cpp, Qwen4-35B-A3B at ~6 bits, one R9700 (2026-12-10)

Write-up and results: [radiance-qwen4.md](../../radiance-qwen4.md).

- `compare.sh`: stops the router, runs the arms (`ARMS=radiance2|radiance6|branch`, `LLAMA_CTX`, `RAD_CTX`), restarts it.
- `engine-bench.py`: client-timed decode, prefill, decode at depth and 1/2/4 streams over the OpenAI chat API
  (the 2026-12-07 IQ4 run's script, plus saved reply samples).
- `run-20261210-1637/`: JSON per arm, server logs, Radiance yaml per arm, `table.md`.
  `server-branch-np1-131072-failed.log` is llama.cpp at 128K failing to fit the MTP context on the R9700 alone.

The Radiance model file is not in the repo: `~/radiance-models/iq6r/qwen4-35b-a3b-iq6r-mtp-ple8.rad`
(gostar77/qwen4-35b-a3b-iq6r-radiance, sha256 a206fe7e...7c11).
