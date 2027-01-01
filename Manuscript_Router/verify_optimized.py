"""Local request, isolation, replay and recovery regression tests."""
from pathlib import Path
import tempfile
from concurrent.futures import ThreadPoolExecutor

import adaptive as a
import recovery
import server


def run():
    for text in ['send something', 'No emergency traffic', 'avoid telemetry',
                 'send "safety"', 'forward video and telemetry', 'route the report']:
        try:
            a.prepare(text+' from V3 to V42')
        except ValueError:
            continue
        raise AssertionError(text)
    text = 'Send telemetry from V3 to V42 in high traffic with delay under 0.01 seconds and PDR above 90%.'
    task = a.prepare(text)
    assert task['request']['model'] is None and set(task['request']['strict'])=={'delay','pdr'}
    assert task['limits']['delay']==10 and task['limits']['pdr']==.9
    task = a.prepare('Send safety from V3 to V42, RF only, ground only.')
    path = a.execute(task)
    assert path['status']=='ok' and all(x['link']=='RF' for x in path['edges'])
    with tempfile.TemporaryDirectory() as tmp:
        server.LOG = Path(tmp)/'test.jsonl'
        client = server.app.test_client()
        payload = dict(text='Stream video from V64 to V85 via U2 in high congestion.',floor=True,
                       optimized=True,model=True)
        preview = client.post('/preview',json=payload).get_json()
        ticket = preview['ticket']
        current = client.post('/route',json=dict(ticket=ticket)).get_json()
        assert 'U2' in current['path'] and all(current['checks'].values())
        assert current['request']['policy']=='airtime-v1'
        assert a.execute(current)['route_id']==current['route_id']
        primary = a.search(preview)[0]
        failed = next(x.key for x in primary if x.k=='VLC')
        bad = dict(ticket=ticket,block=['V1','V1','VLC'])
        assert client.post('/route',json=bad).status_code==400
        repair = client.post('/route',json=dict(ticket=ticket,block=list(failed))).get_json()
        assert repair['status']=='ok' and failed not in [(x['u'],x['v'],x['link']) for x in repair['edges']]
        assert a.execute(repair)['route_id']==repair['route_id']
        standby = recovery.standby(preview,primary,failed)
        assert recovery.switch(preview,primary,failed,standby,age_ms=51,strategy='backup')[0]==()
        variants = [preview,repair]*4
        with ThreadPoolExecutor(4) as pool:
            ids = list(pool.map(lambda t:a.execute(t)['route_id'],variants))
        assert ids==[current['route_id'],repair['route_id']]*4
    print('Passed explicit and vague services, constraints, replay, blocked hop, stale backup and isolated requests.')


if __name__=='__main__':
    run()
