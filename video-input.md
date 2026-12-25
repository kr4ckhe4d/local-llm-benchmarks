# Video input on the router (2026-12-19)

**Newer (2026-12-25):** four clips and 60 answers per model in [picture-test.md](picture-test.md#video): the uncensored Muse Glimmer 1.5
on Radiance got all 60 (the stock one below is no longer installed), Bonsai 52, Gemma 48.

Which router models can watch a video? The user asked ("which models can analyze videos", then "sure test video").
llama.cpp reports `text, image, video` for two presets, Muse Glimmer 1.5 and Ternary Bonsai 2.5; Radiance's Gemma 4 has
a video encoder and its API takes `video_url` parts. The Qwen4, Inkling and Mistral presets take images only, Nemotron
Cascade 3 text only.

The test clip ([benchmarks/video-probe/](benchmarks/video-probe/), `make-clip.sh`) is 8 seconds, 640x360, 10 fps, in
four 2-second parts: the code `VIDEO-5193`, a red square moving left to right, a yellow square on a blue background, and
`7 x 6 = ?`. `video-test.py` sends it as a base64 `video_url` part through the router (temperature 0) and grades five
things: the code, the motion and its direction, the middle part, the sum and the order of the parts.

| Preset | Engine | Effort | Score | Time | Prompt tokens | Misses |
|---|---|---|---:|---:|---:|---|
| `muse-glimmer-1.5-30B-int4-256k` | llama.cpp | low | **5/5** | 6.3 s | 818 | none (calls the one red square "squares") |
| `bonsai2.5-27B-ternary-vision-256k` | llama.cpp | low | 4/5 | 17 s | 1,938 | reads the code as `VIDEO-103` |
| `gemma4-12B-radiance-i8g-256k` | Radiance | none | 4/5 | 0.7 s | 629 | sees no motion ("MOTION: None"): too few frames to catch the square moving |
| `gemma4-12B-radiance-i8g-256k` | Radiance | low | 0/5 | 49 s | 632 | no answer: the thinking repeats "Wait, I think I see it" until the 12,288-token limit |

Glimmer is the one to use for video: it got everything, and fast. Its frame sampling comes from upstream `998b40928`,
on the router since the rebase onto `8f3abefc7` the same evening. Bonsai follows the motion but misreads small text.
Gemma 4 on Radiance encodes few frames, so it reads each scene but misses what happens between them, and at
temperature 0 with thinking on it loops (the preset's own sampling may differ).

One short synthetic clip, one run each: a check that video input works and is read correctly, not a video benchmark.
Clients mostly send images only (Open WebUI, Qwen Code, pi); video needs a client or script that sends `video_url`.
