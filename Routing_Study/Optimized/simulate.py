"""Generate new routes and rerun the original packet engine on identical case IDs."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'PacketStudy'
APP = HERE.parents[1] / 'Manuscript_Router'
sys.path.insert(0, str(APP))
import adaptive as a
import pandas as pd

p = a.p
S = ['Low', 'Medium', 'High']
C = ['Safety', 'Emergency', 'Infotainment', 'Telemetry']
KEY = ['scenario', 'intent', 'id']
POLICIES = ['deadline', 'air', 'hops', 'focus']


def workload():
    routes = pd.read_csv(OLD/'routing_schedule.csv', keep_default_na=False)
    return routes[(routes.id.between(1,40) & routes.method.isin(
        ['PF','CB','CLGR','AHP','ML','WA6','WG6','CB_RF','CLGR_RF','PF_RF','DPCI_RF','Plus_RF','Hops_RF']))
        | routes.id.between(101,175)].copy()


def request(sc, i, n, src, dst):
    relay = {5:'U1',19:'U2',31:'U3'}.get(n) if i in C[2:] else None
    text = f'{i} from {src} to {dst}' + (f' via {relay}' if relay else '')
    if n>=101:
        text += ' RF only ground only'
    return a.prepare(text, sc, False, True)


def plan(routes):
    table = pd.read_csv(OLD/'table8.csv').set_index('id')
    rows = []
    for (sc,i), group in routes.groupby(KEY[:2],sort=False):
        for n, block in group.groupby('id'):
            if n<=40:
                src, dst = table.loc[n, ['src','dst']]
            else:
                nodes = block.loc[block.method=='Router','path'].item().split('>')
                src, dst = nodes[0], nodes[-1]
            task = request(sc,i,n,src,dst)
            for policy in POLICIES:
                links, reason, count = a.search(task, policy, vehicle=n>=101)
                if links:
                    a.checked(task, links, verify=False)
                path = '>'.join([src]+[x.v for x in links]) if links else ''
                rows.append([sc,i,n,policy,path,'>'.join(x.k for x in links),reason,count])
        print(sc,i,len(rows),'planned',flush=True)
    return pd.DataFrame(rows,columns=KEY+['method','path','links','status','expanded'])


def schedule(routes, temp):
    tables = {sc: {(x.src_id,x.dst_id,x.link_type):x for x in df.itertuples()}
              for sc,df in p.raw.items()}
    jobs = {}
    numbers = []
    with (temp/'events.in').open('w') as f:
        for r in routes.itertuples():
            key = r.scenario,r.intent,r.id,r.path,r.links
            if key not in jobs:
                job = len(jobs)
                jobs[key] = job
                sc, ti = S.index(r.scenario), C.index(r.intent)
                nodes = r.path.split('>') if r.path else []
                links = r.links.split('>') if r.links else []
                assert (not nodes and not links) or len(nodes)==len(links)+1==len(set(nodes))
                print(job,10000*sc+1000*ti+r.id,sc,ti,len(links),0,file=f)
                for u,v,k in zip(nodes,nodes[1:],links):
                    x = tables[r.scenario][u,v,k]
                    print((a.IDS[u]*103+a.IDS[v])*2+int(k=='VLC'),
                          0 if k=='RF' else a.IDS[u]+1,x.capacity_mbps,x.outage_prob,
                          x.ber,x.distance_m/299792.458,file=f)
            numbers.append(jobs[key])
    routes['job'] = numbers
    print(len(jobs),'unique paths and cases x 20 seeds',flush=True)


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def simulate(folder, fresh=True):
    previous = workload().rename(columns={'job':'original_job'})
    if fresh:
        new = plan(previous)
        new.to_csv(folder/'plans.csv',index=False)
    else:
        new = pd.read_csv(folder/'plans.csv',keep_default_na=False)
    assert len(new)==1380*len(POLICIES)
    routes = pd.concat([previous,new],ignore_index=True)
    assert not routes.duplicated(KEY+['method']).any()
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        schedule(routes,temp)
        exe = temp/'sim.exe'
        subprocess.run([os.environ.get('CXX','g++'),'-std=c++14','-O3',str(OLD/'sim.cpp'),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],cwd=temp,check=True)
        counts = pd.read_csv(temp/'sim_counts.csv')
        assert counts.job.nunique()==routes.job.nunique()
        assert (counts.tx==counts.rx+counts.no_route+counts.retry_drop+counts.queue_drop).all()
        assert (counts.groupby('job').size()==20).all() and not counts.duplicated(['job','seed']).any()
        original = pd.read_csv(OLD/'sim_counts.csv')
        assoc = routes.dropna(subset=['original_job'])[['job','original_job']].drop_duplicates().astype(int)
        old = original.merge(assoc.rename(columns={'job':'new_job','original_job':'job'}),on='job')
        chk = old.merge(counts,left_on=['new_job','seed'],right_on=['job','seed'],validate='one_to_one')
        assert len(chk)==20*len(assoc)
        fields = [k for k in original if k not in ('job','seed')]
        identical = all((chk[k+'_x']==chk[k+'_y']).all() for k in fields)
        print('Original route counters identical:',identical,flush=True)
        (folder/'counts.csv.gz').write_bytes(gzip.compress((temp/'sim_counts.csv').read_bytes(),mtime=0))
        routes.drop(columns='original_job').to_csv(folder/'schedule.csv',index=False)
        files = [OLD/'sim.cpp', OLD/'routing_schedule.csv', APP/'adaptive.py', APP/'selective.py',
                 APP/'language.py', APP/'engine.py', APP/'paper.py', APP/'models'/'rebuilt.joblib',
                 *sorted((APP/'data').glob('*.csv')), Path(__file__)]
        manifest = dict(identical_replayed_counters=identical, previous_jobs=len(assoc),
                        jobs=counts.job.nunique(),seeds=20,offered_unique=int(counts.tx.sum()),
                        inputs={f.relative_to(APP.parent).as_posix():digest(f) for f in files})
        (folder/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--saved',action='store_true',help='replay the existing optimized plans')
    parser.add_argument('--output',type=Path,default=HERE/'results')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    simulate(args.output,not args.saved)
