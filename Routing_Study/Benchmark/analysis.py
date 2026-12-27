from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
from sklearn.metrics import precision_recall_fscore_support as prfs
classes=['Safety','Emergency','Infotainment','Telemetry']
methods=['DPCI','PlusUniform','PlusSplit','NWRCA','Router']
labels=['DPCI-GPSR','GPSR+ same','GPSR+ split','NWRCA*','Proposed Framework']
profiles=['Basic','Delivery','Strict','Relay']
kinds=['Class named','Keyword','Paraphrase']
scenes=['Low','Medium','High']
allx=pd.read_csv('prompts.csv').merge(pd.read_csv('scores.csv'),validate='1:1').merge(pd.read_csv('ranking.csv'),validate='1:1')
d=allx.query("group=='valid'").copy()
assert len(allx)==500 and len(d)==400
for k in ['nearest','mini','rules','app']:d[k+'_correct']=(d[k]==d.intent).astype(int)
assert (d.app_correct==d.app_exact).all()
for name in ['mini','app','rules','nearest']:
    d[name+'_accepted']=(d[name]!='Unknown').astype(int)
d['returned']=(d.app_status=='ok').astype(int)
d['completed']=d.app_e2e.astype(int)
d['failure']=np.select([d.app=='Unknown',d.app!=d.intent,d.app_exact==0,d.app_status=='search_limit',d.app_status=='infeasible'],['Clarification','Wrong intent','Field error','Search cap','No path'],default='Success')
assert (d.failure.eq('Success')==d.completed).all()
def bootstrap(frame,fields,cluster):
    cells=frame.groupby(cluster)[fields].mean()
    assert frame.groupby(cluster).size().nunique()==1
    samples=np.random.default_rng(251230).integers(0,len(cells),size=(10000,len(cells)))
    means=cells.to_numpy()[samples].mean(axis=1)
    return pd.DataFrame({'count':frame[fields].sum(),'n':len(frame),'pct':100*frame[fields].mean(),'low':np.percentile(means,2.5,axis=0)*100,'high':np.percentile(means,97.5,axis=0)*100})
fields=['nearest_correct','mini_correct','rules_correct','app_correct','app_exact','rules_e2e','app_e2e','oracle','Original','Delay']
perf=bootstrap(d,fields,'family')
route=pd.read_json('routes.jsonl',lines=True,precise_float=True).merge(d[['id','intent','pair','profile','scenario']])
assert len(route)==2000
def matched(methods):
    small=route[route.method.isin(methods)&route.passed]
    ids=small.groupby('id').size()
    return small[small.id.isin(ids[ids==len(methods)].index)]
common=matched(['Delay','Structured'])
metrics=['delay_ms','throughput_mbps','pdr','hops','jitter_ms','ber']
def language_summary():
    out=[]
    for m in ['nearest','mini','rules','app']:
        a,b,f,n=prfs(d.intent,d[m],labels=classes,zero_division=0)
        for i,c in enumerate(classes):out.append([m,c,a[i],b[i],f[i],n[i]])
        out.append([m,'Macro',a.mean(),b.mean(),f.mean(),sum(n)])
    return pd.DataFrame(out,columns=['model','class','precision','recall','F1','support'])
def load_protocols():
    h=pd.concat([pd.read_csv(f) for f in ['protocols.csv','shorter.csv']],ignore_index=True)
    assert len(h)==4500 and h.groupby(['pair','intent','scenario']).method.nunique().eq(5).all()
    h['band']=pd.cut(h.distance,[0,125,250,1000],labels=['0–125','125–250','>250'])
    h['case']=h.pair.astype(str)+'-'+h.intent+'-'+h.scenario
    h['returned']=h.path.notna().astype(int)
    h['class_ok']=((h.delay_ms<=h.intent.map(dict(zip(classes,[10,20,200,100]))))&(h.ber<=h.intent.map(dict(zip(classes,[1e-6,1e-5,1e-3,1e-4]))))&(h.throughput_mbps>=np.where(h.intent=='Infotainment',5,1))).astype(int)
    assert ((h.class_ok.eq(1)&h.pdr.ge(.9))==h.passed.eq(1)).all()
    return h
def failures():
    b=pd.read_json('blockage.jsonl',lines=True,precise_float=True)
    c=route.query('method=="Structured" and passed')
    x=c.merge(b,on='id',suffixes=('_before',''),validate='1:1')
    assert len(x)==sum('VLC' in k for k in c.links)
    return x
if __name__=='__main__':
    print(perf,language_summary().query('`class`=="Macro"'),sep='\n')
    print(common.groupby('method')[metrics].mean())
    perf.to_csv('performance.csv')
    bootstrap(d,fields,'pair').to_csv('pair_resampling.csv')
    language_summary().to_csv('language_metrics.csv',index=False)
    d.to_csv('per_request.csv',index=False)
    d[d.completed==0].to_csv('failures.csv',index=False)
    common.groupby('method')[metrics].mean().to_csv('matched_routes.csv')
    for k in ['intent','kind','scenario','profile']:
        d.groupby(k)[fields].agg(['sum','count','mean']).to_csv(k+'_metrics.csv')
    h=load_protocols()
    h.groupby(['method','band'],observed=True)[['passed','returned','class_ok']+metrics].agg(['sum','count','mean']).to_csv('protocol_summary.csv')
    print(h.groupby('method')[['passed','returned','class_ok']+metrics].mean().to_string())
    print(h.groupby(['method','band'],observed=True).passed.sum())
    x=failures()
    print(x.groupby('profile').passed.agg(['sum','count']),x.reason.value_counts())
    print(x[x.passed][['pdr_before','pdr','delay_ms_before','delay_ms']].mean())
