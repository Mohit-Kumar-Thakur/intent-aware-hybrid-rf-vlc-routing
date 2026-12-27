"""From the repository root, run python Routing_Study/Pilot/via_u2.py. Expects Manuscript_Router/ in that folder.
Read-only with respect to the model and source data. Writes ./via_u2.csv beside this script.
"""
from pathlib import Path
import sys,random,csv,functools,collections,hashlib,json
root=Path.cwd()/'Manuscript_Router'
sys.path.insert(0,str(root))
import engine as e
p=e.p
base=Path(__file__).parent
seed=20261225
ids=random.Random(seed).sample(range(1,101),40)
pairs=[('V'+str(x),'V'+str(y)) for x,y in zip(ids[::2],ids[1::2])]
# Reuse only an identical immutable graph during a paired comparison.
p.score_candidates=functools.lru_cache(maxsize=4)(p.score_candidates)
fields=['src','dst','scenario','intent','method','status','pass_all','path','links','delay_ms','throughput_mbps','ber','pdr','hops','jitter_ms']
counts=collections.Counter()
with (base/'via_u2.csv').open('w',encoding='utf-8',newline='') as f:
 out=csv.DictWriter(f,fieldnames=fields);out.writeheader()
 for sc in p.SCENARIOS:
  for i in ['Infotainment','Telemetry']:
   q=p.QOS[i]
   limits=dict(delay=q['max_delay_ms'],throughput=q['min_tput_mbps'],ber=q['max_ber'],pdr=.9,hops=len(p.nodes)-1)
   for a,b in pairs:
    req=dict(source=a,destination=b,via='U2',scenario=sc,intent=i,mode='Hybrid',ground=False,fast=False)
    def record(name,path,edges,cap=False):
     m=e.result(edges) if edges else {}
     if edges:
      assert path[0]==a and path[-1]==b and "U2" in path
      assert all(x==u and y==v for (x,y,k,d),u,v in zip(edges,path,path[1:]))
     ok=bool(edges) and len(set(path))==len(path) and all(e.checks(m,limits).values())
     status='pass' if ok else ('violated' if edges else 'limit' if cap else 'no path')
     counts[name,status]+=1
     out.writerow(dict(src=a,dst=b,scenario=sc,intent=i,method=name,status=status,pass_all=int(ok),path='>'.join(path or []),links='>'.join(x[2] for x in (edges or [])),**m))
     return ok
    route=p.route_proposed_low_latency_first if i in ('Safety','Emergency') else p.route_proposed
    record('AHP only',*route(sc,i,a,b,uav_waypoint="U2",stage2_filter=False,blockage_filter=False))
    x,y=route(sc,i,a,b,uav_waypoint="U2")
    ok=record('Manuscript',x,y)
    record('Extension',* ((x,y,False) if ok else e.search(req,limits)))
    record('Min delay',*e.search(dict(req,fast=True),limits))
    p.score_candidates.cache_clear()
   print(sc,i,counts,flush=True);f.flush()
(base/'u2_versions.json').write_text(json.dumps(dict(seed=seed,python=sys.version,source_sha256={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ['engine.py','paper.py']},inputs=e.validation),indent=2))

