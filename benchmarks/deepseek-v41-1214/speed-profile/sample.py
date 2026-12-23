import json,time,urllib.request,sys
def get(): return json.loads(urllib.request.urlopen('http://127.0.0.1:8060/stats',timeout=8).read())
def disk():
    for l in open('/proc/diskstats'):
        f=l.split()
        if f[2]=='nvme0n1': return int(f[3]),int(f[5])*512
    return 0,0
out=open(sys.argv[1],'w'); end=time.time()+float(sys.argv[2])
while time.time()<end:
    s=get(); r=s['link']['ranks']; d=disk()
    out.write(json.dumps(dict(t=time.time(),dec=s['steps_decode'],pre=s['steps_prefill'],ns=s['step_ns_decode'],
      draft=sum(p['reached'] for p in s['draft_positions']),acc=sum(p['accepted'] for p in s['draft_positions']),
      dr=d[0],db=d[1],lr=s['experts']['layer_resident'],
      ranks=[{k:x[k] for k in ('h2d_bytes','d2h_bytes','stream_bytes','promotions','routed','routed_resident','units_vram')} for x in r]))+'\n'); out.flush(); time.sleep(0.8)
