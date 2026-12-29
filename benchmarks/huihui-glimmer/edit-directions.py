"""edit-directions.py LORA.gguf: which direction did each uncensoring edit remove? huihui's = its BF16 weights, rebuilt as a Hugging Face checkpoint (radiance/convert.sh; since deleted, it takes a
minute to make again), minus Meta's, read from Hugging Face by byte range; AtomicChat's = Muse-Glimmer-1.5-30B-Uncensored-LoRA.gguf from its repository. Also counts how many tensors huihui left alone."""
import json, struct, sys, urllib.request, numpy as np
sys.path.insert(0, '/home/nipuna/llama.cpp/gguf-py'); import gguf
H='/mnt/fast/huihui-glimmer-src/hf/'; M='/home/nipuna/hf-src/glimmer-1.5-meta/'; U='https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B/resolve/main/'
hi=json.load(open(H+'model.safetensors.index.json'))['weight_map']; mi=json.load(open(M+'model.safetensors.index.json'))['weight_map']; hdr={}
f32=lambda b,sh:(np.frombuffer(b,np.uint16).astype(np.uint32)<<16).view(np.float32).reshape(sh)
def local(d,f,n):
    with open(d+f,'rb') as h:
        k=struct.unpack('<Q',h.read(8))[0]; i=json.loads(h.read(k))[n]; a,b=i['data_offsets']; h.seek(8+k+a); return h.read(b-a),i['shape']
def rng(f,a,b): return urllib.request.urlopen(urllib.request.Request(U+f,headers={'Range':f'bytes={a}-{b-1}'}),timeout=120).read()
def meta(n):
    f=mi[n]
    if f.startswith('model-00012-'): return local(M,f,n)
    if f not in hdr: k=struct.unpack('<Q',rng(f,0,8))[0]; hdr[f]=(k,json.loads(rng(f,8,8+k)))
    k,j=hdr[f]; a,b=j[n]['data_offsets']; return rng(f,8+k+a,8+k+b),j[n]['shape']
L='model.language_model.layers.'
same=[n for n in mi if mi[n].startswith('model-00012-') and 'vision' not in n and 'o_proj' not in n and 'down_proj' not in n]
print('unedited tensors of layers 50-51 identical to Meta\'s:',sum(local(H,hi[n],n)==local(M,mi[n],n) for n in same),'of',len(same),flush=True)
for n in same:
    (a,sh),(b,_)=local(H,hi[n],n),local(M,mi[n],n)
    if a!=b: d=np.abs(f32(a,sh)-f32(b,sh)); print('  not identical:',n,int((d>0).sum()),'value(s), by at most',float(d.max()),flush=True)
lo={t.name:np.array(t.data).ravel() for t in gguf.GGUFReader(sys.argv[1]).tensors}; un=lambda v:v/np.linalg.norm(v)
B=np.stack([un(lo[f'blk.{l}.attn_output.weight.lora_b']) for l in range(52)]); print('AtomicChat: one direction in every layer? smallest |cos| with layer 26:',round(float(abs(B@B[26]).min()),4)); ra=B[26]
for l,p,g in [(3,'self_attn.o_proj','attn_output'),(12,'self_attn.o_proj','attn_output'),(20,'self_attn.o_proj','attn_output'),(26,'self_attn.o_proj','attn_output'),(26,'mlp.down_proj','ffn_down'),(33,'self_attn.o_proj','attn_output'),(40,'self_attn.o_proj','attn_output'),(47,'self_attn.o_proj','attn_output'),(51,'self_attn.o_proj','attn_output'),(51,'mlp.down_proj','ffn_down')]:
    n=f'{L}{l}.{p}.weight'; b,sh=meta(n); W=f32(b,sh); D=f32(*local(H,hi[n],n))-W; fro=np.linalg.norm(D)
    if fro==0: print(f'layer {l:2} {p:17} not edited',flush=True); continue
    u=np.random.default_rng(0).standard_normal((sh[0],4)).astype(np.float32)
    for _ in range(12): u,_r=np.linalg.qr(D@(D.T@u))
    s=np.linalg.norm(D.T@u,axis=0); r=u[:,0]; A=np.outer(lo[f'blk.{l}.{g}.weight.lora_b'],lo[f'blk.{l}.{g}.weight.lora_a'])
    print(f"layer {l:2} {p:17} huihui's edit {100*fro/np.linalg.norm(W):.2f}% of the weights, {100*s[0]**2/fro**2:.0f}% of it one direction (next {100*s[1]**2/fro**2:.0f}%); |cos| with AtomicChat's {abs(float(r@ra)):.3f}; "
          f"along that direction the matrix keeps {np.linalg.norm((W+D).T@r)/np.linalg.norm(W.T@r):.2f}; AtomicChat's edit {100*np.linalg.norm(A)/np.linalg.norm(W):.2f}%; huihui's model along AtomicChat's direction {np.linalg.norm((W+D).T@ra)/np.linalg.norm(W.T@ra):.2f}",flush=True)
