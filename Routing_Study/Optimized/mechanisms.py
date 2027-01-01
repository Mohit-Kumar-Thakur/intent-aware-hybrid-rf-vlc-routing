"""Mechanism controls, NOT reproductions of the named papers. See README."""
import os
import gzip
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from scipy.sparse.csgraph import dijkstra
from simulate import HERE, OLD, a, pd, request, workload, schedule

OUT = HERE/'results'
N = len(a.IDS)
names = list(a.IDS)
heading = pd.read_csv(HERE/'headings.csv').query("second==4").set_index('node')
vx = np.array([np.sign(np.sin(np.deg2rad(heading.loc[u,'angle']))) if u in heading else 0 for u in names])


class Controls:
    def __init__(self, sc, service, vehicle):
        df = a.p._base_scored_edges(sc, service)
        if vehicle:
            df = df[(df.k=='RF') & df.u.str.startswith('V') & df.v.str.startswith('V')]
        # Collapse parallel links by estimated successful frames per ms.
        perf = (1-df.outage_prob)*(1-df.ber)**8000/(8/df.capacity_mbps+.05)
        df = df.loc[perf.groupby([df.u,df.v]).idxmax().to_numpy()]
        self.u, self.v = df.u.map(a.IDS).to_numpy(), df.v.map(a.IDS).to_numpy()
        self.medium = {(a.IDS[x.u],a.IDS[x.v]):x.k for x in df.itertuples()}
        self.service = service
        self.sc = sc
        self.occ = df.queue.to_numpy()/a.p.QMAX_OF[sc]
        # The intent control uses separate metrics for each named traffic type.
        self.price = dict(Safety=df.latency_ms,Emergency=df.latency_ms,
                          Infotainment=1/df.achieved_mbps,
                          Telemetry=-np.log((1-df.outage_prob).clip(lower=1e-10))+.01)[service].to_numpy()
        self.distance = a.D[self.u,self.v]
        self.allowed = (self.distance<=250.000001) if vehicle else np.ones(len(df),dtype=bool)
        self.lookup = {}

    def leg(self, key, src, dst, forbidden):
        token = (key,dst if key=='directionQ' else None)
        if token not in self.lookup:
            if key=='directionQ':
                u,v = self.u,self.v
                d = a.D[:,dst]
                progress = (d[u]-d[v])/np.maximum(d[u],.001)
                velocity = vx[v]*(a.XYZ[dst,0]-a.XYZ[v,0])/np.maximum(.001,d[v])
                reward = .55*progress+.25*(1-self.occ)+.2*velocity
                mask = self.allowed & (d[u]>d[v])
                reward = np.where(v==dst,2.,reward)
                q = np.zeros(len(u))
                for _ in range(6):
                    future = np.zeros(N)
                    np.maximum.at(future,u[mask],q[mask])
                    q += .5*(reward+.55*future[v]-q)
                mat = np.full((N,N),-np.inf)
                mat[u[mask],v[mask]] = q[mask]
            else:
                mat = np.full((N,N),np.inf)
                ok = self.allowed if key=='task' else self.allowed & (self.occ<=key)
                mat[self.u[ok],self.v[ok]] = self.price[ok] if key=='task' else 1.
            self.lookup[token] = mat
        m = self.lookup[token].copy()
        if key=='directionQ':
            m[:,list(forbidden)] = -np.inf
            path = [src]
            while path[-1]!=dst:
                scores = m[path[-1]]
                if not np.isfinite(scores.max()):
                    return []
                path.append(int(scores.argmax()))
            return path
        m[:,list(forbidden)] = np.inf
        _, prev = dijkstra(m,indices=src,return_predecessors=True)
        path = [dst]
        while path[0]!=src:
            n = int(prev[path[0]])
            if n<0:
                return []
            path.insert(0,n)
        return path

    def route(self, method, src, dst, via):
        best, score = [], np.inf
        # Fixed queue persistence (one-step forecast equals current observation).
        for key in ([.4,.6,.75,.85,.95,1.] if method=='bottleneck' else [method]):
            path = [a.IDS[src]]
            for target in ([via,dst] if via else [dst]):
                ban = set(path[:-1]) | ({a.IDS[dst]} if target!=dst else set())
                leg = self.leg(key,path[-1],a.IDS[target],ban)
                if not leg:
                    path = []
                    break
                path.extend(leg[1:])
            if not path:
                continue
            value = ((len(path)-1)/10 + key) if method=='bottleneck' else 0
            if value < score:
                best, score = path,value
        kinds = [self.medium[x,y] for x,y in zip(best,best[1:])]
        assert len(best)==len(set(best))
        return '>'.join(names[j] for j in best),'>'.join(kinds)


def run():
    old = workload()
    endpoints = pd.read_csv(OLD/'table8.csv').set_index('id')
    rows = []
    for (sc,i),group in old.groupby(['scenario','intent']):
        for vehicle in (False,True):
            controls = Controls(sc,i,vehicle)
            for n,g in group[(group.id>=101)==vehicle].groupby('id'):
                if vehicle:
                    nodes = g.loc[g.method=='Router','path'].item().split('>')
                    src,dst = nodes[0],nodes[-1]
                else:
                    src,dst = endpoints.loc[n,['src','dst']]
                req = request(sc,i,n,src,dst)['request']
                for method in ['directionQ','task','bottleneck']:
                    path,links = controls.route(method,src,dst,req['via'])
                    rows.append([sc,i,n,method,path,links,'ok' if path else 'no-route'])
        print(sc,i,len(rows),flush=True)
    routes = pd.DataFrame(rows,columns=['scenario','intent','id','method','path','links','status'])
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        schedule(routes,folder)
        exe = folder/'sim.exe'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++14',str(OLD/'sim.cpp'),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],cwd=folder,check=True)
        routes.to_csv(OUT/'mechanisms.csv',index=False)
        (OUT/'mechanisms.csv.gz').write_bytes(gzip.compress((folder/'sim_counts.csv').read_bytes(),mtime=0))


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    run()
