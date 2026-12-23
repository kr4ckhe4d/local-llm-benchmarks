import json,sys
import numpy as np
R=[json.loads(l) for f in sys.argv[1:] for l in open(f)]
X=[];Y=[];rows=[]
for a,b in zip(R,R[1:]):
    n=b['dec']-a['dec']
    if n<8 or b['pre']!=a['pre'] or b['t']-a['t']>5: continue
    ms=(b['ns']-a['ns'])/n/1e6
    q=[]
    for i in (0,1):
        d={k:b['ranks'][i][k]-a['ranks'][i][k] for k in a['ranks'][i]}
        q.append((d['stream_bytes']/n/1e6,d['h2d_bytes']/n/1e6,d['d2h_bytes']/n/1e6,d['promotions']/n,d['routed']/n,100*d['routed_resident']/max(1,d['routed'])))
    rows.append((ms,q,(b['draft']-a['draft'])/n,(b['acc']-a['acc'])/n,(b['dr']-a['dr'])/n,(b['db']-a['db'])/n/1e3,n))
w=np.array([r[6] for r in rows],float); W=lambda v: float((np.array(v)*w).sum()/w.sum())
print('samples',len(rows),'steps',int(w.sum()),'ms/step %.1f'%W([r[0] for r in rows]))
for i,nm in ((0,'9070XT'),(1,'R9700')):
    m=[W([r[1][i][k] for r in rows]) for k in range(6)]
    print(f"{nm}: read in place {m[0]:.0f} MB/step, swapped in {m[1]:.0f} MB, swapped out {m[2]:.0f} MB, promotions {m[3]:.1f}, routed {m[4]:.0f}, hit {m[5]:.1f}%  -> inbound {m[0]+m[1]:.0f} MB = {(m[0]+m[1])/W([r[0] for r in rows]):.1f} GB/s average over the step")
print('disk reads/step %.1f, %.0f KB/step'%(W([r[4] for r in rows]),W([r[5] for r in rows])), '| tokens/step %.2f'%(1+W([r[3] for r in rows])))
Y=np.array([r[0] for r in rows]); 
for nm,cols in (('9070XT inbound',[[r[1][0][0]+r[1][0][1] for r in rows]]),('R9700 inbound',[[r[1][1][0]+r[1][1][1] for r in rows]]),('both',[[r[1][0][0]+r[1][0][1] for r in rows],[r[1][1][0]+r[1][1][1] for r in rows]])):
    A=np.array(cols+[np.ones(len(Y))]).T; s=np.sqrt(w); c,*_=np.linalg.lstsq(A*s[:,None],Y*s,rcond=None); p=A@c
    r2=1-((w*(Y-p)**2).sum())/((w*(Y-(w*Y).sum()/w.sum())**2).sum())
    print(f'{nm}: ms = '+' + '.join(f'{x*1000:.1f}/GB' for x in c[:-1])+f' + {c[-1]:.1f} fixed, r2 {r2:.2f}, => '+', '.join(f'{1/x:.0f} GB/s' if x>0 else 'n/a' for x in c[:-1]))
