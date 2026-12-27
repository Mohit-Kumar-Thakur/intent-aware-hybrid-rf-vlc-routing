"""Paired comparisons of local forwarding/search adaptations. Run from Benchmark."""
import networkx as nx,math,random,itertools,heapq
from evaluate import *
from collections import defaultdict
xy={i:(r.x,r.y) for i,r in p.nodes.iterrows() if i.startswith('V')}
def dist(a,b):return math.dist(xy[a],xy[b])
def v(a,b):return complex(*xy[b])-complex(*xy[a])
def sector(a,b):return int((math.atan2(v(a,b).imag,v(a,b).real)/(math.pi/4)+.5)//1)%8
def lq(d):
    if d<30:return d/30
    if d<=200:return 1.
    if d<=220:return 1-.5*(d-200)/20
    return max(0,.5*(1-(d-220)/30))
def make_dp(G):
    dp={}
    for a in G:
        w=[[] for _ in range(8)]
        for b in G[a]:w[sector(a,b)].append(min(1,dist(a,b)/250))
        dp[a]=[]
        for row in w:
            m=max(row,default=0)
            dp[a].append(1-(1-m)*math.exp(-2*(sum(row)-m)))
    return dp
def greedy(G,a,b,dp,method):
    # The common loop guard excludes previously visited neighbors.
    path=[a]
    while a!=b:
        if b in G[a]:return path+[b]
        if method=='DPCI':
            u={x:(dist(a,b)-dist(x,b))*lq(dist(a,x)) for x in G[a] if x not in path and dist(x,b)<dist(a,b)}
            if not u:return []
            threshold=.55*max(u.values())
            k=sector(a,b)
            def score(x):
                forward=(dp[x][k]+(dp[x][(k+1)%8]+dp[x][k-1])*2**-.5)/(1+2**.5)
                return u[x]/250+(forward if u[x]>=threshold else 0)
            a=max(u,key=score)
        else:
            def same(x):return method=='PlusUniform' or (xy[x][1]>=3.5)==(xy[a][1]>=3.5)
            def alignment(x):return (v(a,x).conjugate()*v(a,b)).real/(dist(a,b)*dist(a,x))
            cand=[x for x in G[a] if x not in path and alignment(x)>=0]
            if not cand:return []
            a=max(cand,key=lambda x:(same(x),alignment(x),-dist(x,b)))
        path.append(a)
    return path
def nwrc(G,a,b,B):
    # Nonnegative version, stop at first feasible min-delay destination.
    h=[nx.single_source_dijkstra_path_length(G.reverse(copy=False),b,weight=k) for k in ('latency_ms','loss','err')]
    if a not in h[0]:return []
    cap=(B['delay'],-math.log(.9),-math.log1p(-B['ber']))
    front=defaultdict(list)
    todo=[((0.,0.,0.),(0.,0.,0.),[a])]
    while todo:
        _,cost,path=heapq.heappop(todo)
        u=path[-1]
        if any(all(x<=y for x,y in zip(old,cost)) for old in front[u]):continue
        front[u].append(cost)
        if u==b:return path
        for j,t in G[u].items():
            if j not in h[0] or t['achieved_mbps']<B['throughput']:continue
            q=(cost[0]+t['latency_ms'],cost[1]+t['loss'],cost[2]+t['err'])
            f=tuple(x+z[j] for x,z in zip(q,h))
            if all(x<=y+1e-14 for x,y in zip(f,cap)):heapq.heappush(todo,(f,q,path+[j]))
    return []
def build(sc,i):
    G=nx.DiGraph()
    G.add_nodes_from(xy)
    for x in p._base_scored_edges(sc,i).itertuples():
        if x.k=='RF' and x.u in xy and x.v in xy and dist(x.u,x.v)<=250+1e-8:
            G.add_edge(x.u,x.v,latency_ms=x.latency_ms,ber=x.ber,achieved_mbps=x.achieved_mbps,outage_prob=x.outage_prob,loss=-math.log(max(1e-300,1-x.outage_prob)),err=-math.log(max(1e-300,1-x.ber)))
    return G
def main(shorter=False):
    assert all(dist(u,v)<=250.000001 for (u,v,k),x in raw['High'].items() if k=='RF' and u in xy and v in xy)
    pairs=random.Random(251227).sample([(u,v) for u in xy for v in xy if dist(u,v)>250],25)
    if shorter:
        pairs=[]
        for lo,hi,seed in [(0,125,251228),(125,250,251229)]:
            pairs.extend(random.Random(seed).sample([(u,v) for u in xy for v in xy if lo<dist(u,v)<=hi],25))
    p.score_candidates=functools.lru_cache(maxsize=2)(p.score_candidates)
    with open('shorter.csv' if shorter else 'protocols.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames='pair source destination distance scenario intent method path passed reason delay_ms throughput_mbps ber pdr hops jitter_ms utility'.split())
        w.writeheader()
        for sc,i in itertools.product(['Low','Medium','High'],budgets):
            G=build(sc,i)
            dp=make_dp(G)
            for ix,(a,b) in enumerate(pairs,start=25 if shorter else 0):
                r=dict(source=a,destination=b,scenario=sc,intent=i,via='',profile='Delivery',limits='{"pdr":0.9}',ops='{"pdr":">="}')
                plan=gold(r)
                plan['request'].update(mode='RF',ground=True)
                solved=[]
                for name in ('DPCI','PlusUniform','PlusSplit','NWRCA','Router'):
                    reason=''
                    if name=='Router':
                        path,links,met,reason=routeplan(plan)
                        assert all(k=='RF' for k in links)
                    else:
                        path=nwrc(G,a,b,plan['limits']) if name=='NWRCA' else greedy(G,a,b,dp,name)
                        links=['RF']*(len(path)-1)
                        met=e.result([(x,y,'RF',G[x][y]) for x,y in zip(path,path[1:])]) if path else {}
                    assert all(G.has_edge(x,y) for x,y in zip(path,path[1:]))
                    ok=audit(r,path,links,met)
                    if name=='NWRCA':optimal=met.get('delay_ms',math.inf)
                    if ok:solved.append(met['delay_ms'])
                    w.writerow(dict(pair=ix,source=a,destination=b,distance=dist(a,b),scenario=sc,intent=i,method=name,path='>'.join(path),passed=int(ok),reason='pass' if ok else ('limits' if path else reason or 'no path'),**met))
                assert not solved or min(solved)>=optimal-1e-10
            f.flush();print(sc,i,flush=True)
if __name__=='__main__':main()

