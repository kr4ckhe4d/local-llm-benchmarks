# Making video on this machine: MiniMax H3 on the R9700 (2026-12-31)

First try at video generation here. **It works well: a 5-second clip with sound takes 1 minute at 480p and just over 3 minutes at
768p**, on the R9700 alone, with the 8-step add-on. In the frames looked at, that quick version held up as well as the full one,
which takes more than twice as long.

| clip, with stereo sound | steps | time to make | a step |
|---|---:|---:|---:|
| 5 s, 864x480 | 8 | 56 to 63 s | 5.5 s |
| 5 s, 864x480 | 20 | 126 s | 5.5 s |
| 5 s, 1344x768 | 8 | 188 to 191 s | 20.2 s |
| 5 s, 1344x768 | 20 | 429 s | 20.2 s |
| 10 s, 1344x768 | 8 | 529 s | 60.1 s |

Ten clips, all without an error. The 8-step rows at 5 s are four runs at 480p and three at 768p, over three scenes; the others are one
run each. Times are from sending the prompt to the finished file, with ComfyUI already running and the model files in RAM or on the
NVMe. "5 s" is 124 frames at 24 a second (5.2 s), "10 s" is 243 (10.1 s).

- **The scene hardly matters**: a dog on a beach, a woman speaking and a rooftop chase with four cuts were within 2 s of each other
  at 480p and 3 s at 768p.
- **Size and length cost more than their share.** 2.5 times the pixels take 3.7 times as long a step, and twice the length 3 times.
  Two 5-second clips are quicker to make than one of 10 seconds (6.3 against 8.8 minutes).
- **AMD's own figure** for this model on this card is [174 s](https://www.amd.com/en/blogs/2026/generative-ai-comfyui-84-faster-radeon-ai-pro-r9700.html),
  without saying how long or large the clip was.
- The card runs at its 300 W limit throughout, at most 94 °C at the hot spot and 79 °C at the memory. No GPU resets.

## The clips

**All of these are AI-made, picture and sound: generated with MiniMax H3. None of it is real footage, and the people do not exist.**
They have sound.

| AI-made with MiniMax H3 | AI-made with MiniMax H3 |
|---|---|
| [![AI-made video: a woman in a bakery speaks and puts a tray in the oven](benchmarks/video-gen/clips/bakery-768p-fast.jpg)](benchmarks/video-gen/clips/bakery-768p-fast.mp4) Bakery, 768p, 8 steps: 3 min 8 s to make | [![AI-made video: a woman in a bakery speaks and puts a tray in the oven](benchmarks/video-gen/clips/bakery-768p-full.jpg)](benchmarks/video-gen/clips/bakery-768p-full.mp4) Bakery, 768p, 20 steps: 7 min 9 s |
| [![AI-made video: a man is chased over rooftops](benchmarks/video-gen/clips/chase-768p-fast.jpg)](benchmarks/video-gen/clips/chase-768p-fast.mp4) Chase, 768p, 8 steps: 3 min 11 s | [![AI-made video: a dog runs out of the sea and drops a ball](benchmarks/video-gen/clips/dog-768p-10s-fast.jpg)](benchmarks/video-gen/clips/dog-768p-10s-fast.mp4) Dog, 10 seconds, 768p, 8 steps: 8 min 49 s |
| [![AI-made video: a dog runs out of the sea and drops a ball](benchmarks/video-gen/clips/dog-768p-fast.jpg)](benchmarks/video-gen/clips/dog-768p-fast.mp4) Dog, 768p, 8 steps: 3 min 8 s | [![AI-made video: a dog runs out of the sea and drops a ball](benchmarks/video-gen/clips/dog-480p-fast.jpg)](benchmarks/video-gen/clips/dog-480p-fast.mp4) Dog, 480p, 8 steps: 61 s |
| [![AI-made video: a woman in a bakery speaks and puts a tray in the oven](benchmarks/video-gen/clips/bakery-480p-fast.jpg)](benchmarks/video-gen/clips/bakery-480p-fast.mp4) Bakery, 480p, 8 steps: 62 s | [![AI-made video: a woman in a bakery speaks and puts a tray in the oven](benchmarks/video-gen/clips/bakery-480p-full.jpg)](benchmarks/video-gen/clips/bakery-480p-full.mp4) Bakery, 480p, 20 steps: 2 min 6 s |
| [![AI-made video: a man is chased over rooftops](benchmarks/video-gen/clips/chase-480p-fast.jpg)](benchmarks/video-gen/clips/chase-480p-fast.mp4) Chase, 480p, 8 steps: 63 s | [![AI-made video: a dog runs out of the sea and drops a ball](benchmarks/video-gen/clips/dog-480p-fast-seed2.jpg)](benchmarks/video-gen/clips/dog-480p-fast-seed2.mp4) Dog, 480p, 8 steps, another seed: 56 s |
| [![AI-made video: a dog runs out of the sea and drops a ball](benchmarks/video-gen/clips/dog-480p-2s-first-test.jpg)](benchmarks/video-gen/clips/dog-480p-2s-first-test.mp4) The first test: 2.3 seconds, 480p, 8 steps: 32 s, loading the model included |  |

The files are in [benchmarks/video-gen/clips/](benchmarks/video-gen/clips/), the prompts in [prompts.json](benchmarks/video-gen/prompts.json).

## How good are the clips?

Judged from still frames, a transcript of the speech, and by watching them for the sound. How smooth they move has not been scored.

- **Sound and picture are well in sync in all 11 clips** (the ten above and a 2-second first test), watched by a person.
- **Speech:** the woman was to say "You are early today. The bread needs ten more minutes." Whisper (base) heard exactly that in all
  four clips, at both sizes, 8 and 20 steps.
- **8 against 20 steps:** one scene at both sizes, compared in frames at 768p. The face, hands and room are as clean with 8.
- **Cuts:** the chase has the shots the prompt lists, with the same man and skyline from one to the next.
- **What goes wrong:** an oven door that opens by itself, smudged small things in the background at 480p, and in 5 seconds the dog
  drops its ball but does not get to shaking off the water, the last thing asked for. In the 10-second clip it does shake its head.
- **The seed does not carry over between sizes.** The same prompt and seed at 480p and 768p are two different scenes, so a clip
  cannot be tried small and then made large.

## Setup

ComfyUI 0.50.0 in a container ([Dockerfile](benchmarks/video-gen/Dockerfile)) with PyTorch 2.16.0 for ROCm 10.2, on the R9700 only,
with `--use-ck-attention`. Model files (54 GB) from [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3), all at 8 bits except the add-on and
the sound decoder: the pruned text and first/last-frame model (21 GB), its Qwen3-VL 32B text encoder (27 GB), the video and audio
decoders and the 8-step turbo LoRA v1.0. The settings are those of ComfyUI's own H3 benchmark workflow.

**Deleted from this PC on 2026-12-31**, after the test (about 70 GB: models, container image, installer files). To set it up again:

```bash
R=/mnt/fast/comfyui; mkdir -p $R/{models,output,input,user}
hf download Comfy-Org/MiniMax-H3 --local-dir $R/models \
  diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors \
  vae/minimax_h3_video_vae_int8_convrot.safetensors vae/minimax_h3_audio_vae_fp32.safetensors \
  loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors
cd benchmarks/video-gen && ./get-wheels.sh && docker build -t comfyui:rocm10.2 --build-context wheels=$R/wheels .
```

Then, to make a clip:

```bash
switch-model.sh stop                       # the router has to be down
benchmarks/video-gen/comfy.sh up           # http://127.0.0.1:8188
docker exec comfyui python /bench/h3-bench.py dog 1344x768 8 1
benchmarks/video-gen/comfy.sh down && switch-model.sh start
```

- **The router must be down.** H3 fills the card (31.6 GiB at the peak; ComfyUI moves the two large models in and out of RAM), and
  another R9700 owner had [the GPU hang](https://www.dusanjov.com/scratchpad-r9700-local-ai-stack.html) with Radiance and ComfyUI on one card. `comfy.sh` refuses to start while it runs.
- **PyTorch's ROCm must be 10.1 or newer**: the same owner got noise or black frames with 10.0.
- **Building the image:** uv refuses AMD's `rocm-sdk-core` 10.2.0 because of a command named `amdclang++`; pip takes it. PyTorch asks
  for the libraries of every AMD GPU; [get-wheels.sh](benchmarks/video-gen/get-wheels.sh) fetches those of RDNA 4 only, 2.6 GB. There is no torchvision for ROCm 10.2, and
  the CPU build does.
- **[Licence](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE):** H3 may not be used in the US, the UK, the EU or South Korea, and what it makes may not be distributed or
  displayed there either (section V.4). Using it in Australia is fine. Clips shown in public have to be marked as machine-made.

## Not tried

A first picture to start from, reference pictures or voices, clips up to 15 s, the 4-step add-on, the RX 9070 XT (someone else gets
[just under 3 minutes](https://note.com/mootanto/n/n128c85808bd4?hl=en) for 5 s at 480p with a 4-bit version), and LTX-2.5, the other open model that fits.

Every run: [h3-r9700.jsonl](benchmarks/video-gen/results/h3-r9700.jsonl), made by [h3-bench.py](benchmarks/video-gen/h3-bench.py) and [h3-matrix.sh](benchmarks/video-gen/h3-matrix.sh); the prompts are in [prompts.json](benchmarks/video-gen/prompts.json).
