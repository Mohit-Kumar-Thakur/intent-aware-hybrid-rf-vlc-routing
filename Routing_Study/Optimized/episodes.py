"""Delivery after optical failure, after interpreting requests, and RF floor sensitivity."""
import argparse
import gzip
from pathlib import Path
import os
import subprocess
import tempfile

from simulate import a, pd, OLD, HERE, KEY, request, schedule, workload
from recovery import standby, switch

OUT = HERE/'results'


def row(sc,service,n,method,links,**data):
    path = [links[0].u]+[x.v for x in links] if links else []
    return dict(scenario=sc,intent=service,id=n,method=method,path='>'.join(path),
                links='>'.join(x.k for x in links),**data)


def failures(stale=False):
    data = []
    table = pd.read_csv(OLD/'table8.csv').set_index('id')
    for (sc,i,n), _ in workload().query('id<=40').groupby(KEY):
        src,dst = table.loc[n,['src','dst']]
        plan = request(sc,i,n,src,dst)
        primary, _, _ = a.search(plan)
        bad = next((x.key for x in primary if x.k=='VLC'),None)
        if bad is None:
            continue
        reserve = standby(plan,primary,bad)
        strategies = ['stale'] if stale else ['interface','patch','replan','backup','adaptive']
        for strategy in strategies:
            links,action,ms,slack = switch(plan,primary,bad,reserve,
                strategy='adaptive' if stale else strategy,age_ms=100 if stale else 0)
            if links:
                assert bad not in [x.key for x in links]
                a.checked(plan,links,verify=False)
            data.append(row(sc,i,n,strategy,links,action=action,release=ms,
                            budget=slack,blocked='>'.join(bad),standby_ms=reserve.build_ms))
    return pd.DataFrame(data)


def sensitivity():
    data = []
    for x in workload().query("method=='Router'").itertuples():
        src, *_, dst = x.path.split('>')
        plan = a.prepare(f'{x.intent} from {src} to {dst} RF only ground only',x.scenario,False,False)
        path,reason,_ = a.search(plan,vehicle=True)
        if path:
            a.checked(plan,path,verify=False)
        data.append(row(x.scenario,x.intent,x.id,'defaultRF',path,release=0.,status=reason))
    return pd.DataFrame(data)


def emergency():
    """Common unicast subset of an RF-first emergency dissemination idea."""
    import networkx as nx
    rows = []
    table = pd.read_csv(OLD/'table8.csv').set_index('id')
    for sc in a.p.SCENARIOS:
        adj,_ = a.snapshot(sc,'Emergency')
        G = nx.DiGraph()
        for u,options in adj.items():
            for x in options:
                # Prefer local optical relays after broad RF coverage.
                cost = x.air * (1.0 if x.k=='VLC' else 1.5)
                if not G.has_edge(u,x.v) or cost<G[u][x.v]['cost']:
                    G.add_edge(u,x.v,cost=cost,link=x)
        for n,r in table.iterrows():
            cost, paths = nx.single_source_dijkstra(G.reverse(copy=False),r.dst,weight='cost')
            first = [x for x in adj[r.src] if x.k=='RF' and x.v in paths and r.src not in paths[x.v]]
            links = []
            if first:
                x = min(first,key=lambda h: h.air+cost[h.v])
                nodes = paths[x.v][::-1]
                links = [x]+[G[u][v]['link'] for u,v in zip(nodes,nodes[1:])]
            rows.append(row(sc,'Emergency',n,'rfFirst',links,release=0.))
    return pd.DataFrame(rows)


def language():
    scores = pd.read_csv(OUT/'prompts.csv',keep_default_na=False).query("group=='valid'")
    ref = pd.read_csv(HERE.parent/'Benchmark'/'prompts.csv').query("group=='valid'").copy()
    ref['index'] = range(201,601)
    ref = ref[['id','scenario','intent','index','profile']]
    data = scores.merge(ref,on='id',validate='many_to_one').rename(columns={'id':'prompt','index':'id'})
    # For service-correct delivery the request must pass all structural checks.
    data.loc[data.completed.astype(float)==0,['path','links']] = ''
    data['release'] = 0.
    return data


def simulate(name,routes):
    """Reuse sim.cpp unchanged except for first release time and the per-request deadline."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        # Give otherwise equal paths distinct release times without changing paired seeds.
        routes = routes.copy().reset_index(drop=True)
        orig = routes['id'].copy()
        routes['id'] = routes.index+1
        schedule(routes,folder)
        routes['id'] = orig
        lines = iter((folder/'events.in').read_text().splitlines())
        with (folder/'events.in').open('w') as f:
            for r in routes.itertuples():
                job,_,sc,ti,nh,detail = map(int,next(lines).split())
                assert job==r.job
                strict = int(getattr(r,'profile','')=='Strict')
                ms = 10 if strict else [10,20,200,100][ti]
                print(job,10000*sc+1000*ti+r.id,sc,ti,nh,detail,r.release,ms,strict,file=f)
                for _ in range(nh):
                    print(next(lines),file=f)
        source = (OLD/'sim.cpp').read_text()
        changes = [('int job,case_id','double release,deadline; int strict; int job,case_id'),
                   ('>>n>>detail)', '>>n>>detail>>release>>deadline>>strict)'),
                   ('pq.push({j*1000./sent,j,0,0});','pq.push({max(release,j*1000./sent),j,0,0});'),
                   ('double delay=0,last=0;', 'int first=0; double delay=0,last=0;'),
                   ('late+=dt>deadlines[traffic];','bool missed=strict?dt>=deadline:dt>deadline;late+=missed;first+=(ev.packet==0&&!missed);'),
                   ('arrival_span_ms', 'arrival_span_ms,first_timely'),
                   ("<<last<<", "<<last<<','<<first<<")]
        for old,new in changes:
            assert source.count(old)==1,old
            source = source.replace(old,new)
        (folder/'experiment.cpp').write_text(source)
        exe = folder/'sim.exe'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++14','experiment.cpp','-o',str(exe)],
                       cwd=folder,check=True)
        subprocess.run([str(exe)],cwd=folder,check=True)
        data = pd.read_csv(folder/'sim_counts.csv')
        assert len(data)==len(routes)*20 and data.job.nunique()==len(routes)
        assert (data.tx==data.rx+data.no_route+data.queue_drop+data.retry_drop).all()
        routes.to_csv(OUT/(name+'.csv'),index=False)
        (OUT/(name+'.csv.gz')).write_bytes(gzip.compress((folder/'sim_counts.csv').read_bytes(),mtime=0))
        print(name,len(routes),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('studies',nargs='*',default=['failures','sensitivity','language','emergency','stale'])
    parser.add_argument('--saved',action='store_true',help='reuse measured controller release times')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    for name in args.studies:
        generator = dict(stale=lambda: failures(True),sensitivity=sensitivity,failures=failures,language=language,emergency=emergency)[name]
        rows = pd.read_csv(OUT/(name+'.csv'),keep_default_na=False) if args.saved else generator()
        simulate(name, rows)
