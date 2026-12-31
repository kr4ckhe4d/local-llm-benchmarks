"""Time MiniMax H3 clips on a running ComfyUI. Runs inside the container:
  docker exec comfyui python /bench/h3-bench.py PROMPT WxH STEPS SEED [seconds]
STEPS 8 uses the turbo LoRA, 20 the model as released. Prints one JSON line."""
import asyncio, glob, json, sys, threading, time, uuid
import aiohttp
name, size, steps, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
secs = float(sys.argv[5]) if len(sys.argv) > 5 else 5
w, h = map(int, size.split('x'))
n = max(5, round(secs * 24)); frames = n + (5 - n % 17) % 17
P = json.load(open('/bench/prompts.json'))[name]
turbo = steps <= 8
model = ['lora', 0] if turbo else ['unet', 0]
node = lambda c, **i: {'class_type': c, 'inputs': i}
g = {
 'unet': node('UNETLoader', unet_name='minimax_h3_fl2va_pruned_int8_convrot.safetensors', weight_dtype='default'),
 'clip': node('CLIPLoader', clip_name='qwen3vl_32b_minimax_h3_int8_convrot.safetensors', type='minimax', device='default'),
 'vvae': node('VAELoader', vae_name='minimax_h3_video_vae_int8_convrot.safetensors'),
 'avae': node('VAELoader', vae_name='minimax_h3_audio_vae_fp32.safetensors'),
 'cond': node('MiniMaxH3ImageToVideo', prompt=P, width=w, height=h, length=frames, clip=['clip', 0], vae=['vvae', 0]),
 'sched': node('BasicScheduler', scheduler='simple', steps=steps, denoise=1, model=model),
 'samp': node('KSamplerSelect', sampler_name='res_multistep'),
 'noise': node('RandomNoise', noise_seed=seed),
 'guide': node('BasicGuider', model=model, conditioning=['cond', 0]),
 'sample': node('SamplerCustomAdvanced', noise=['noise', 0], guider=['guide', 0], sampler=['samp', 0], sigmas=['sched', 0], latent_image=['cond', 1]),
 'vdec': node('VAEDecode', samples=['sample', 0], vae=['vvae', 0]),
 'adec': node('VAEDecodeAudio', samples=['sample', 0], vae=['avae', 0]),
 'vid': node('CreateVideo', fps=24, bit_depth=8, color_space='sRGB', codec='none', images=['vdec', 0], audio=['adec', 0]),
 'save': node('SaveVideo', filename_prefix=f'h3/{name}-{size}-{steps}st-s{seed}', format='auto', **{'format.codec': 'auto'}, codec='auto', video=['vid', 0]),
}
if turbo:
    g['lora'] = node('LoraLoaderModelOnly', lora_name='minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors', strength_model=1, model=['unet', 0])
vram = [f for f in glob.glob('/sys/class/drm/card*/device/mem_info_vram_used') if open(f.replace('mem_info_vram_used', 'device')).read().strip() == '0x7551'][0]
peak, stop = 0, False
def watch():
    global peak
    while not stop:
        peak = max(peak, int(open(vram).read())); time.sleep(.2)
async def main():
    global stop
    cid = uuid.uuid4().hex; spent = {}; cur = None; ticks = []; out = None; err = None
    async with aiohttp.ClientSession('http://127.0.0.1:8188') as s, s.ws_connect('/ws?clientId=' + cid, max_msg_size=0) as ws:
        async with s.post('/prompt', json={'prompt': g, 'client_id': cid}) as r:
            a = await r.json()
            if r.status != 200: print(json.dumps(a)[:3000]); sys.exit(1)
        t0 = t = time.time()
        async for m in ws:
            if m.type != aiohttp.WSMsgType.TEXT: continue
            m = json.loads(m.data); d = m.get('data', {})
            if d.get('prompt_id') not in (None, a['prompt_id']): continue
            if m['type'] == 'progress' and d.get('node') == 'sample': ticks.append(time.time())
            if m['type'] == 'executed' and d.get('node') == 'save': out = d.get('output')
            if m['type'] == 'execution_error': err = d.get('exception_message'); break
            if m['type'] == 'executing':
                now = time.time()
                if cur: spent[cur] = spent.get(cur, 0) + now - t
                cur, t = d.get('node'), now
                if cur is None: break
    stop = True
    steps_s = [b - a for a, b in zip(ticks, ticks[1:])]
    print(json.dumps(dict(prompt=name, size=size, frames=frames, clip_s=round(frames / 24, 2), steps=steps, turbo=turbo, seed=seed,
        total_s=round(time.time() - t0, 1), step_s=round(sum(steps_s) / len(steps_s), 2) if steps_s else None,
        nodes={k: round(v, 1) for k, v in spent.items() if v >= .1}, peak_vram_gib=round(peak / 2**30, 1), out=out, error=err)))
threading.Thread(target=watch, daemon=True).start()
asyncio.run(main())
