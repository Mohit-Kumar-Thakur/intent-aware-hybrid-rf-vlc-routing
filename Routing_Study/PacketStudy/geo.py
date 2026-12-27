import math,networkx as nx
import paper as p
xy={i:(r.x,r.y) for i,r in p.nodes.iterrows()}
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
