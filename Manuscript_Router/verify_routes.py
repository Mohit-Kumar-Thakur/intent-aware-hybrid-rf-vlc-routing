"""Offline regression checks. These are curated examples, not an accuracy benchmark."""
import json,math
from pathlib import Path
import server, tempfile
from server import app
logs=tempfile.TemporaryDirectory()
server.LOG=Path(logs.name)/"verify.jsonl"
from language import parse
client=app.test_client()
def query(s,level='High',floor=False):
    reply=client.post('/route',json={'text':s,'level':level,'floor':floor})
    assert reply.status_code==200,reply.data
    return reply.get_json()
examples=[
 ('Stream video from V64 to V85 via U2 in high congestion.','Infotainment','High',False),
 ('Stream video from V64 to V85 via U2 in high congestion.','Infotainment','High',True),
 ('Send a collision warning from V3 to V47 with PDR ≥ 90%.','Safety','High',False),
 ('Send an ambulance alert from V22 to V99 in high congestion, PDR ≥ 90%.','Emergency','High',False),
 ('Report battery readings from V11 to U3 in light traffic.','Telemetry','Low',False),
 ('Send a safety alert from vehicle 3 to vehicle 47 in medium congestion RF only','Safety','Medium',False),
 ('Find the lowest latency route V03 to V47 for video, latency < 100 ms, throughput >= 100000 bps, hop count <= 12.','Infotainment','High',False)]
results=[]
for k,(s,intent,level,floor) in enumerate(examples):
    ans=query(s,floor=floor)
    assert ans['request']['intent']==intent and ans['request']['scenario']==level, ans
    assert ans['status']=='ok' and all(ans['checks'].values()),ans
    assert len(set(ans['path']))==len(ans['path'])
    m=ans['metrics'];h=ans['edges']
    assert m['hops']==len(h) and all(e['gate']>=0.5 for e in h)
    assert math.isclose(m['delay_ms'],sum(e['delay'] for e in h))
    assert math.isclose(m['throughput_mbps'],min(e['throughput'] for e in h))
    assert math.isclose(m['pdr'],math.prod(1-e['outage'] for e in h))
    assert math.isclose(m['ber'],1-math.prod(1-e['ber'] for e in h))
    if k==0:
        assert ans['path']==['V64','U2','V90','V79','V89','V85']
        assert round(m['delay_ms'],2)==4.06 and round(m['throughput_mbps'],2)==7.40
    if k in [1,2,3]:assert m['pdr']>=.9
    if k==1:assert 'U2' in ans['path']
    if k==5:assert all(e['link']=='RF' for e in h)
    results.append({'prompt':s,'floor':floor,'result':ans})
    print(k,ans['path'],m['pdr'],m['delay_ms'],m['throughput_mbps'])
for s in ['from V1 to V1 for safety','video V1 to V104','from V3 to V5','Emergency or Safety V1 to V2','Telemetry from U1 to V1 ground only']:
    assert client.post('/route',json={'text':s,'level':'Low'}).status_code==400,s
assert query('Video from V3 to V47 with throughput >= 999 Mbps')['status']=='unavailable'
Path(__file__).with_name('verified_examples.json').write_text(json.dumps(results,indent=2),encoding='utf8')
logs.cleanup()
print('7 routes, 5 invalid requests, 1 infeasible request passed.')

