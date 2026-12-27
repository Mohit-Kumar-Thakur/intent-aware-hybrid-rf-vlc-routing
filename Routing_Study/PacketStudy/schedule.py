from pathlib import Path
import csv,math,hashlib,json,sys
import pandas as pd
base=Path('../../Manuscript_Router/data')
ids={v:i for i,v in enumerate(pd.read_csv(base/'node_positions.csv').node_id)}
scenes=['Low','Medium','High'];classes=['Safety','Emergency','Infotainment','Telemetry']
src=['baselines.csv','proposed.csv','matched.csv']
routes=pd.concat([pd.read_csv(f,keep_default_na=False) for f in src],ignore_index=True)
assert len(routes.query("id<=40 and method=='PF'"))==480 and len(routes.query('id>=101'))==6300
assert not routes.duplicated(['scenario','intent','id','method']).any()
tables={sc:{(x.src_id,x.dst_id,x.link_type):x for x in pd.read_csv(base/(sc.lower()+'_congestion_dataset.csv')).itertuples()} for sc in scenes}
cases=pd.read_csv('table8.csv').set_index('id')
jobs={};indices=[]
with open('events.in','w') as f:
    for r in routes.itertuples():
        key=(r.scenario,r.intent,r.id,r.path,r.links)
        if key in jobs:indices.append(jobs[key]);continue
        job=len(jobs);jobs[key]=job;indices.append(job)
        sc=scenes.index(r.scenario);ti=classes.index(r.intent)
        nodes=r.path.split('>') if r.path else []
        links=r.links.split('>') if r.links else []
        assert (not nodes and not links) or len(nodes)==len(links)+1==len(set(nodes))
        if nodes and r.id<=40:
            assert nodes[0]==cases.loc[r.id,'src'] and nodes[-1]==cases.loc[r.id,'dst']
            if ti>=2 and r.id in [5,19,31]:assert {5:'U1',19:'U2',31:'U3'}[r.id] in nodes
        if nodes and r.id==41:assert nodes[0]=='V64' and nodes[-1]=='V85' and 'U2' in nodes
        params=[job,10000*sc+1000*ti+r.id,sc,ti,len(links),int(r.id==41)]
        print(*params,file=f)
        for a,b,k in zip(nodes,nodes[1:],links):
            x=tables[r.scenario][a,b,k]
            assert math.isfinite(x.capacity_mbps) and x.capacity_mbps>0
            print((ids[a]*103+ids[b])*2+int(k=='VLC'),0 if k=='RF' else ids[a]+1,x.capacity_mbps,x.outage_prob,x.ber,x.distance_m/299792.458,file=f)
routes['job']=indices
routes.to_csv('routing_schedule.csv',index=False)
print(len(jobs),'unique simulations x 20 seeds',len(routes),'route entries',flush=True)
files=src+[Path(x) for x in ['table8.csv','events.in','routing_schedule.csv','sim.cpp','proposed.py','baselines.py','matched.py','schedule.py','geo.py']]+list(base.glob('*.csv'))+[base.parent/'models/rebuilt.joblib',base.parent/'engine.py',base.parent/'paper.py']
Path('inputs.json').write_text(json.dumps({Path(f).as_posix():hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files},indent=2))
