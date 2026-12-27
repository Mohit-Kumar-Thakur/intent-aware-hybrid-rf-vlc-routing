"""Local data-plane adaptations. Write forwarding schedules only. Every outcome comes from sim.cpp."""
from proposed import *
import geo,math,networkx as nx,numpy as np
from scipy.spatial.distance import cdist
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from collections import defaultdict
import itertools
nodes=list(p.nodes.index);ids={v:k for k,v in enumerate(nodes)}
xyz=p.nodes[['x','y','z']].to_numpy()
D=cdist(xyz,xyz)
# Connectivity / ETX / progress. Judgments from CLGR sec. 5.2.
matrix=np.array([[1,3,5],[1/3,1,3],[1/5,1/3,1.]])
A=(matrix/matrix.sum(0)).mean(1)
def link_id(a,b,k):return (ids[a]*103+ids[b])*2+(k=='VLC')
def weighted_graph(sc,rf):
    G=nx.DiGraph()
    for a,b,k,x in p.graphs[sc].edges(keys=True,data=True):
        if rf and k!='RF':continue
        # Predict link quality for routing only, before any data traffic.
        success=(1-x['outage_prob'])*(1-x['ber'])**8000
        service=success/(8000/(x['capacity_mbps']*1000)+.05)
        if G.has_edge(a,b) and G[a][b]['service']>=service:continue
        G.add_edge(a,b,kind=k,succ=success,service=service)
    return G
def context(G,d):
    dist={a:D[ids[a],ids[d]] for a in G}
    dc={a:sum(dist[b]<dist[a] for b in G[a]) for a in G}
    return dist,dc
def forward(G,a,b,method,used):
    path=[a]
    dist,dc=context(G,b)
    while a!=b:
        if G.has_edge(a,b):return path+[b]
        opts=[x for x in G[a] if x not in used and x not in path and dist[x]<dist[a] and dc[x]>0]
        if not opts:return []
        if method=='CLGR':
            m=[]
            for x in opts:
                rev=G[x][a]['succ'] if G.has_edge(x,a) else 0.
                m.append([dc[x],1/max(1e-12,G[a][x]['succ']*rev),dist[a]-dist[x]])
            m=np.array(m);normal=m/np.linalg.norm(m,axis=0)*A
            normal[:,1]*=-1
            pos=np.linalg.norm(normal-normal.max(axis=0),axis=1)
            neg=np.linalg.norm(normal-normal.min(axis=0),axis=1)
            z=neg/np.maximum(pos+neg,1e-20)
        else:
            # GPSR-CB adaptation. UAVs form an elevated backbone above the vehicle layer.
            backbone=[x for x in opts if x.startswith('U') and G.has_edge(x,b)]
            target=min(backbone,key=lambda x:dist[x]) if backbone else b
            proximity=np.array([D[ids[x],ids[target]] for x in opts])
            prox=1-proximity/max(1e-12,max(proximity))
            quality=np.array([G[a][x]['succ'] for x in opts])
            ability=np.array([dc[x] for x in opts],float)
            z=(prox+quality+ability/ability.max())/3
        a=opts[int(z.argmax())];path.append(a)
    return path
def via(G,a,b,w,method,dp):
    path=[a]
    for target in ([w,b] if w else [b]):
        source=path[-1]
        avoid=set(path[:-1])|({b} if target!=b else set())
        if method in ('DPCI','Plus'):
            leg=geo.greedy(G,source,target,dp,'DPCI' if method=='DPCI' else 'PlusUniform')
        elif method=='Hops':
            try:leg=nx.shortest_path(G,source,target)
            except nx.NetworkXNoPath:leg=[]
        else:leg=forward(G,source,target,method,avoid)
        if not leg or set(leg)&avoid:return [],[]
        path+=leg[1:]
    return path,[G[u][v]['kind'] for u,v in zip(path,path[1:])]
def write(n,tag,path,links):
    if not path or len(set(path))!=len(path):path,links=[],[]
    if path:
        assert path[0]==a and path[-1]==b and len(links)+1==len(path) and (not w or w in path)
        assert all(p.graphs[sc].has_edge(u,v,l) for u,v,l in zip(path,path[1:],links))
    out.writerow([sc,i,n,tag,'>'.join(path),'>'.join(links),'ok' if path else 'no-route'])
def matrices(df):
    u=df.u.map(ids).to_numpy();v=df.v.map(ids).to_numpy()
    return u,v,df.k.to_numpy(),df[['delay_hat','tput_hat','ber_hat','outage_hat','blockage_hat']].to_numpy(),df.blockage_prob.to_numpy()
def scores(data,d):
    u,v,k,m,block=data
    distances=D[v,ids[d]]
    hi=np.zeros(103);lo=np.full(103,np.inf)
    np.maximum.at(hi,u,distances);np.minimum.at(lo,u,distances)
    norm=np.divide(hi[u]-distances,hi[u]-lo[u],out=np.ones(len(u)),where=hi[u]>lo[u])
    return np.column_stack([m,norm])
def search(data,m,a,d,weights,mask=None):
    u,v,k,_,_=data
    cost=np.ones(len(u)) if weights is None else 1-m@weights
    if mask is not None:cost[~mask]=np.inf
    # Collapse parallel edges, retaining the winning technology for path reconstruction.
    z=np.full((103,103),np.inf);np.minimum.at(z,(u,v),cost)
    hit=np.flatnonzero((cost==z[u,v])&np.isfinite(cost))
    tech=np.zeros((103,103),int);tech[u[hit],v[hit]]=hit
    x,y=np.nonzero(np.isfinite(z))
    graph=csr_matrix((np.maximum(z[x,y],1e-12),(x,y)),shape=(103,103))
    dd,parent=dijkstra(graph,indices=ids[a],return_predecessors=True)
    j=ids[d]
    if not np.isfinite(dd[j]):return [],[]
    steps=[j];links=[]
    while j!=ids[a]:
        prev=parent[j];links.append(k[tech[prev,j]]);steps.append(prev);j=prev
    return [nodes[t] for t in steps[::-1]],links[::-1]
def reroute(data,terms,weights,threshold=None):
    mask=(data[2]=='RF')|(data[-1]<=threshold) if threshold is not None else None
    path=[a];links=[]
    for t in ([w,b] if w else [b]):
        leg,ls=search(data,terms[t],path[-1],t,weights,mask)
        if not leg:return [],[]
        path.extend(leg[1:]);links.extend(ls)
    return path,links
if __name__=='__main__':
    with open('baselines.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['scenario','intent','id','method','path','links','status'])
        for sc in p.SCENARIOS:
            RF=weighted_graph(sc,True);HY=weighted_graph(sc,False)
            dp=geo.make_dp(RF)
            for i in p.INTENTS:
                full=matrices(p._base_scored_edges(sc,i))
                raw=matrices(p._base_scored_edges(sc,i,False,False))
                learned=matrices(p._base_scored_edges(sc,i,True,False))
                weights=np.array([p.AHP_WEIGHTS[i][key] for key in p.CRITERIA])
                focus={'Safety':0,'Emergency':0,'Infotainment':1,'Telemetry':2}[i]
                for n,a,b in pairs+([(41,'V64','V85')] if sc=='High' and i=='Infotainment' else []):
                    w=relay(n,i)
                    for method in ['CB','CLGR','DPCI','Plus','Hops']:
                        write(n,method+'_RF',*via(RF,a,b,w,method,dp))
                        if method in ('CB','CLGR'):write(n,method,*via(HY,a,b,w,method,dp))
                    tf,tr,tl=[{t:scores(data,t) for t in ([w,b] if w else [b])} for data in (full,raw,learned)]
                    write(n,'AHP',*reroute(raw,tr,weights))
                    write(n,'ML',*reroute(learned,tl,None))
                    if n==41:continue
                    for j in range(7):
                        val=.15*j
                        wj=weights*(1-val)/(1-weights[focus]);wj[focus]=val
                        write(n,'WG'+str(j),*reroute(full,tf,wj))
                        write(n,'WA'+str(j),*reroute(raw,tr,wj))
                    if sc=='High':
                        for j,tau in enumerate([.01,.02,.04,.10,.20,.35,.50,.70,1.]):
                            write(n,'TG'+str(j),*reroute(learned,tl,weights,tau))
                print(sc,i,flush=True);f.flush()

