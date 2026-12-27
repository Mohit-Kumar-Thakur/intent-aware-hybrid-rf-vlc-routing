"""Local regression checks for the natural-language interface. No training or public calls."""
from pathlib import Path
import tempfile,json,hashlib
from unittest.mock import patch
import server
from engine import p,prepare,checks,validation,execute
import numpy as np
from language import parse
from constraints import parse_limits

def run():
    for sc,count in zip(['Low','Medium','High'],[657,652,646]):
        _,a=p.group_split(p.add_observation_noise(p.raw[sc],np.random.default_rng(p.SEED)))
        _,b=p.group_split(p.add_observation_noise(p.raw[sc],np.random.default_rng(p.SEED+1)),seed=p.SEED+1)
        test=b[b.pair_id.isin(a.pair_id)]
        pred=p.stage1_models[sc].predict(test[p.STAGE1_NUM+p.STAGE1_CAT])
        gate=np.zeros(len(test),dtype=int)
        for i in p.INTENTS:
            idx=pred==i
            gate[idx]=p.stage2_models[sc][i].predict_proba(test.loc[idx,p.STAGE2_NUM+p.STAGE2_CAT])[:,1]>=.5
        joint=int(((pred==test.intent)&(gate==test.label)).sum())
        assert joint==count and len(test)==704 and test.pair_id.nunique()==359
        print(sc,joint,len(test))
    for s in ['loss below 1%','less than 1% packet loss','packet loss < 1 percent','PDR > 99%']:
        v,op,_=parse_limits(s)
        assert v=={'pdr':.99} and op['pdr']=='>',s
    assert parse_limits('at most 0.01 seconds and at least 7000 kbps')[0]==dict(delay=10,throughput=7)
    assert parse_limits('BER < 1e-6 and at most 3 hops')[0]==dict(ber=1e-6,hops=3)
    assert parse_limits('packet loss at most 1%')[1]==dict(pdr='>=')
    a=prepare('Send telemetry from V3 to V47 with loss below 1% and delay under 0.01 seconds')
    assert a['limits']['pdr']==.99 and a['limits']['delay']==10
    m=dict(delay_ms=10,throughput_mbps=3,pdr=.99,ber=0,hops=1)
    assert all(checks(m,a['limits']).values())
    assert {k for k,v in checks(m,a['limits'],a['request']['strict']).items() if not v}=={'delay','pdr'}
    assert parse('Send video to V2 from V5')['source']=='V5'
    for s in ['delay above 20 ms','under 5 Mbps','loss under 110%','PDR 0.9','under 10 ms and over 2 ms','via U1 ground only','use both RF and VLC, RF only','via U3 with at most 1 hop','-3 ms','1.5 hops','5 minutes','jitter below 2 ms','without V8','PDR > 100%']:
        try:prepare('Send video V1 to V2 '+s)
        except ValueError:continue
        raise AssertionError(s)
    with tempfile.TemporaryDirectory() as d,patch.object(server,'LOG',Path(d)/'runs.jsonl'):
        c=server.app.test_client()
        def preview(text):
            r=c.post('/preview',json=dict(text=text,model=True))
            assert r.status_code==200,r.data
            return r.get_json()
        for msg,i in [('play a podcast','Infotainment'),('transmit tire pressure','Telemetry'),('warn everyone about ice ahead','Safety'),('request urgent help','Emergency')]:
            q=preview(msg+' from V3 to V47')['request']
            assert q['intent']==i and not q['model']['fallback'],q
            print(msg,i,q['backend'])
        t=preview('Stream video from V64 to V85 via U2 using both RF and VLC')['ticket']
        def route(**extra):
            ans=c.post('/route',json=dict(ticket=t,**extra)).get_json()
            assert ans['status']=='ok',ans
            assert {'RF','VLC'}=={e['link'] for e in ans['edges']}
            return ans
        with patch('local_model.classify',side_effect=AssertionError):
            first=route()
            e=next(e for e in first['edges'] if e['link']=='VLC')
            blocked=[e['u'],e['v'],'VLC']
            alt=route(block=blocked)
            assert all([e['u'],e['v'],e['link']]!=blocked for e in alt['edges'])
            assert route()['route_id']==first['route_id']
            assert c.post('/route',json=dict(ticket=t,block=['V1','V2','RF'])).status_code==400
            assert c.post('/route',json=dict(ticket='fake')).status_code==400
            for row in server.LOG.read_text().splitlines():
                record=json.loads(row)
                replay=execute(record)
                assert replay['metrics']==record['metrics'] and replay['route_id']==record['route_id']
    print('Verified frozen MLPs, language bounds, offline classification, dual links, blockage and replay.')
if __name__=='__main__':run()
