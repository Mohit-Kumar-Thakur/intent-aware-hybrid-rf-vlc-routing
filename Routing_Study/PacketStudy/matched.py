"""Use only hop identities from the frozen 900-case RF comparison. Ignore all its numeric outcomes."""
from baselines import *
import pandas as pd
data=pd.concat([pd.read_csv('../Benchmark/'+f,keep_default_na=False) for f in ['protocols.csv','shorter.csv']])
with open('matched.csv','w',newline='') as f:
    out=csv.writer(f);out.writerow(['scenario','intent','id','method','path','links','status'])
    for sc,i in itertools.product(p.SCENARIOS,p.INTENTS):
        G=weighted_graph(sc,True)
        valid={(x.u,x.v) for x in p._base_scored_edges(sc,i).itertuples() if x.k=='RF' and x.u.startswith('V') and x.v.startswith('V') and D[ids[x.u],ids[x.v]]<=250.000001}
        G.remove_edges_from(set(G.edges())-valid)
        for (pair,g) in data[(data.scenario==sc)&(data.intent==i)].groupby('pair'):
            a,b=g.iloc[0][['source','destination']]
            for tag,path in [(r.method,r.path.split('>') if r.path else []) for r in g.itertuples()]+[(tag,forward(G,a,b,tag,set())) for tag in ['CB','CLGR']]:
                assert not path or path[0]==a and path[-1]==b and all(G.has_edge(u,v) for u,v in zip(path,path[1:]))
                out.writerow([sc,i,101+int(pair),tag,'>'.join(path),'>'.join(['RF']*(len(path)-1)),'ok' if path else 'no-route'])
        print(sc,i,flush=True)

