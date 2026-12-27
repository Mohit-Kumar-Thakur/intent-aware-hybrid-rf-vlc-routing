"""Measured packet counters only. No expectations over link probabilities."""
import pandas as pd,numpy as np
from pathlib import Path
import json,hashlib
scenes=['Low','Medium','High']
classes=['Safety','Emergency','Infotainment','Telemetry']
code={'PF':'Proposed Framework','CB':'GPSR-CB','CLGR':'CLGR (AHP–TOPSIS)','AHP':'AHP only','ML':'ML only','Hops_RF':'Min. hops (RF)','PF_RF':'Proposed Framework (RF)','CB_RF':'GPSR-CB (RF)','CLGR_RF':'CLGR (RF)','DPCI_RF':'DPCI-GPSR (RF)','Plus_RF':'VANET-GPSR+ (RF)','Router':'Proposed Framework','DPCI':'DPCI-GPSR','PlusUniform':'VANET-GPSR+ (same)','PlusSplit':'VANET-GPSR+ (split)','NWRCA':'NWRCA*'}
schedule=pd.read_csv('routing_schedule.csv',keep_default_na=False)
counts=pd.read_csv('sim_counts.csv')
assert counts.job.nunique()==schedule.job.nunique() and set(counts.job)==set(schedule.job)
assert counts.groupby('job').seed.nunique().eq(20).all() and not counts.duplicated(['job','seed']).any()
assert (counts.tx==counts.rx+counts.queue_drop+counts.retry_drop+counts.no_route).all()
assert (counts.rx>=counts.window_rx).all() and (counts.late<=counts.rx).all()
assert (counts.attempts==counts.rf_attempts+counts.vlc_attempts).all()
assert (counts.decoded_bits==8000*(counts.attempts-counts.outages)).all()
assert (counts.error_bits<=counts.decoded_bits).all()
trace=pd.read_csv('trace.csv')
for j,g in trace.groupby('job'):
    q=counts.query('job==@j').iloc[0]
    delivered=g.query("outcome=='received'")
    assert len(delivered)==q.rx and len(g[g.finish_ms>=0])==q.attempts and g.bit_errors.sum()==q.error_bits
    assert np.isclose((delivered.finish_ms-delivered.packet*1000/750).sum(),q.delay_sum_ms)
    assert len(delivered[delivered.finish_ms<=1000])==q.window_rx
    assert g.packet.nunique()==750
runs=schedule.merge(counts,on='job',validate='m:m')
runs['duration']=1.
runs['hops']=runs.links.map(lambda x:len(x.split('>')) if x else 0)
runs['vlc']=runs.links.str.count('VLC')
runs['served']=(runs.rx>0).astype(int)
def summary(df,keys):
    metrics=['tx','rx','window_rx','queue_drop','retry_drop','no_route','delay_sum_ms','late','error_bits','decoded_bits','vlc','hops','attempts','retries','rf_attempts','vlc_attempts','duration','served']
    s=df.groupby(keys)[metrics].sum().reset_index()
    s['pdr']=s.rx/s.tx*100
    s['ontime']=(s.rx-s.late)/s.tx*100
    s['delay']=s.delay_sum_ms/s.rx
    s['goodput']=s.window_rx*.008/s.duration
    s['ber']=s.error_bits/s.decoded_bits
    s['optical']=100*s.vlc/s.hops
    s['retry_pct']=100*s.retries/s.attempts
    s['optical_attempts']=100*s.vlc_attempts/s.attempts
    return s
main=runs.query('id<=40').copy()
extra=runs.query('id>=101').copy()
extra['band']=np.select([extra.id<126,extra.id<151],['>250','0–125'],default='125–250')
demo=runs.query('id==41')
per=summary(main,['method','scenario','intent','id'])
overall=summary(main,['method','scenario','intent'])
byseed=summary(main,['method','scenario','intent','seed'])
if __name__=='__main__':
    for name,h in json.loads(Path('inputs.json').read_text()).items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h
    assert len(extra)==900*7*20 and len(main[main.method=='PF'])==480*20
    for key,v in [('per_flow',per),('service_results',overall),('replications',byseed),('rf_distance',summary(extra,['method','band'])),('rf_summary',summary(extra,['method'])),('example',summary(demo,['method'])),('main_summary',summary(main,['method']))]:
        v.insert(1,'label',v.method.map(code).fillna(v.method))
        v.to_csv(key+'.csv',index=False)
    print('Simulation jobs:',len(counts),'offered packets on distinct jobs:',counts.tx.sum(),'attempts:',counts.attempts.sum())
    m=summary(main[main.method.isin(code)],['method'])
    print(m[['method','tx','rx','pdr','ontime','goodput','delay','ber','vlc','hops']].round(5).to_string(index=False))
    print(summary(extra,['method'])[['method','tx','rx','pdr','ontime','goodput','delay']].round(4).to_string(index=False))
    print(overall.query('intent=="Telemetry" and method in ["PF","CB","CLGR","AHP","ML"]').loc[:,['scenario','method','error_bits','ber']])
    print('All audits passed.')
