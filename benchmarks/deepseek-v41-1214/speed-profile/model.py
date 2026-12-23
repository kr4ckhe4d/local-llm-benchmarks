import json,numpy as np
d=json.load(open('/mnt/fast/radiance-models/deepseek-v41-1214/ds41-1214-live-expert-profile-43l.json'))
p=np.array([d['counts']['decode'][L][:384] for L in range(40)],float); p/=p.sum(1,keepdims=True)
tot=40.0
# experts are dealt over the ranks by heat, so each rank's slice is a fair sample: rank r holds n_r of 384 with the same heat mix
allsorted=np.sort(p.ravel())[::-1]; cum=np.concatenate([[0],np.cumsum(allsorted)])/tot
def miss(frac,res):   # rank with `frac` of the experts and `res` resident units: missed share of ALL routings
    n=15360*frac; return frac*(1-np.interp(res/n*15360,np.arange(15361),cum))
# measured now: 9070XT 144/384, R9700 240/384
T=8.27; D=19.0
v0=7.90e3; dr0=161*D; dr1=min(192,190)*D
tr0=(v0-dr0)/T; v1=2864*8.6; tr1=(v1-dr1)/T
in0,in1=647.,483.; a,b,f=35.5/1000,14.6/1000,17.0
m0=miss(.375,tr0); m1=miss(.625,tr1)
print('resident trunk experts now: 9070XT %.0f, R9700 %.0f; missed share %.1f%% / %.1f%%'%(tr0,tr1,100*m0,100*m1))
base=a*in0+b*in1+f; tk=1.99; print('step now %.1f ms -> %.1f tok/s'%(base,1000*tk/base))
def step(split0,add0,add1,name,fx=f):
    x0=miss(split0/384,tr0+add0/T); x1=miss(1-split0/384,tr1+add1/T)
    i0=in0*x0/m0; i1=in1*x1/m1
    # a layer waits for the slower card: charge the larger transfer at the 9070XT's slope, the smaller at the R9700's
    hi,lo=max(i0,i1),min(i0,i1); s=a*hi+b*lo+fx
    print(f'{name:58} in {i0:4.0f}/{i1:4.0f} MB  {s:5.1f} ms  {1000*tk/s:5.1f} tok/s  {100*(base/s-1):+.0f}%'); return s
step(144,0,0,'now'); step(136,0,0,'split 136/248'); step(128,0,0,'split 128/256'); step(120,0,0,'split 120/264')
step(144,600,0,'screen on the motherboard output (+0.6 GB on 9070XT)')
step(144,400,400,'headroom 512 -> 128 MiB on both')
step(136,1000,400,'both of those, split 136/248')
step(144,48*3*D*.84,-48*3*D,'drafter 16/112 (patch)'); step(144,32*3*D*.84,-32*3*D,'drafter 32/96 (patch)')
step(136,1000+32*3*D*.84,400-32*3*D,'all three, split 136/248'); step(144,1000+32*3*D*.84,400-32*3*D,'all three, split 144/240')
r=(22.8*1073.74-dr1/1)/T; print('2 x R9700 (author: 22.8 GiB of experts a card): trunk resident a card %.0f'%r)
step(192,(r-tr0)*T,(r-tr1)*T,'second R9700 instead of the 9070XT, 192/192')
