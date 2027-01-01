"""Test the complete request path and count real MiniLM input tokens."""
import json
import time
from unittest.mock import patch
from simulate import a, APP, HERE
import pandas as pd
import local_model as lm
import selective

BENCH = HERE.parent/'Benchmark'
OUT = HERE/'results'


def gold(row,plan):
    r = plan['request']
    return (all((r[k] or '')==getattr(row,k) for k in ['source','destination','via','scenario','intent'])
            and r['mode']=='Hybrid' and not (r['ground'] or r['both'] or r['fast'])
            and r['limits']==json.loads(row.limits) and r['operators']==json.loads(row.ops))


def evaluate():
    OUT.mkdir(exist_ok=True)
    data = pd.read_csv(BENCH/'prompts.csv',keep_default_na=False)
    old = pd.read_csv(BENCH/'per_request.csv').set_index('id')
    encode, refs = lm.load()
    _, labels, expanded = selective.bank()
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(lm.DIR,local_files_only=True)
    raw_tokens = []
    plans, records = {}, []

    def track(items):
        raw_tokens.extend(items)
        return encode(items)

    with patch.object(lm,'load',lambda: (track,refs)), patch.object(selective,'bank',lambda:(track,labels,expanded)):
        for row in data.itertuples():
            for name, fn in [('original',a.e.prepare),('optimized',a.prepare)]:
                raw_tokens.clear()
                t = time.perf_counter()
                try:
                    plan = fn(row.text,'High',True)
                except ValueError:
                    plan = None
                parse_ms = (time.perf_counter()-t)*1000
                tokens = sum(tokenizer(raw_tokens,return_length=True)['length']) if raw_tokens else 0
                r = plan['request'] if plan else {}
                record = dict(id=row.id,group=row.group,kind=row.kind,method=name,
                              service=r.get('intent',''),branch=r.get('backend','clarify'),
                              tokens=tokens,calls=len(raw_tokens),parse_ms=round(parse_ms,4))
                if row.group!='valid':
                    status = a.execute(plan)['status'] if plan else 'clarify'
                    record.update(status=status)
                else:
                    valid = bool(plan and gold(row,plan))
                    if name=='original':
                        assert valid==bool(old.loc[row.id,'app_exact'])
                    if plan:
                        plans[(row.id,name)] = plan
                    record.update(exact=int(valid),label=int(row.intent==r.get('intent')))
                records.append(record)
    print('Parsing finished',flush=True)
    routes = {}
    for line in (BENCH/'routes.jsonl').read_text(encoding='utf8').splitlines():
        obj = json.loads(line)
        if obj['method']=='app':
            routes[obj['id']] = obj
    for rec in records:
        if rec['group']!='valid':
            continue
        key = rec['id']
        plan = plans.get((key,rec['method']))
        if rec['method']=='original':
            result = routes.get(key,{})
            ok = bool(old.loc[key,'app_e2e'])
            path, links = result.get('path',[]),result.get('links',[])
            status = old.loc[key,'app_status']
        elif plan:
            result = a.execute(plan)
            path, links = result['path'],[x['link'] for x in result['edges']]
            status = result.get('reason',result['status'])
            ok = bool(rec['exact'] and result['status']=='ok' and all(result['checks'].values()))
        else:
            path, links, status, ok = [], [], 'clarify', False
        rec.update(path='>'.join(path),links='>'.join(links),status=status,completed=int(ok))
        assert not ok or (path and len(links)==len(path)-1)
    df = pd.DataFrame(records)
    df.to_csv(OUT/'prompts.csv',index=False)
    print(df[df.group=='valid'].groupby('method')[['exact','label','completed','calls','tokens']].sum())
    print(df[df.group!='valid'].groupby(['group','method','status']).size(),flush=True)
    return plans


def time_routes(plans):
    ids = json.loads((APP.parent/'docs'/'profile.json').read_text())['routing']['ids']
    results = []
    for key in ids:
        for method in ['original','optimized']:
            plan = plans.get((key,method))
            if plan:
                r = plan['request']
                a.p._base_scored_edges(r['scenario'],r['intent'])
                a.p._base_scored_edges(r['scenario'],r['intent'],False,False)
                a.search(plan)
    for rep in range(3):
        import random
        batch = list(ids)
        random.Random(2027+rep).shuffle(batch)
        for index,key in enumerate(batch):
            plan = plans[(key,'original')]
            methods = [('original',a.e.execute),('optimized',a.execute)]
            for method,fn in methods[::1 if (rep+index)%2 else -1]:
                task = dict(plan,request=dict(plan['request']))
                if method=='optimized':
                    task['request']['policy']='airtime-v1'
                start = time.perf_counter()
                answer = fn(task)
                results.append(dict(id=key,rep=rep,method=method,status=answer['status'],
                                    elapsed_ms=round(1000*(time.perf_counter()-start),4)))
        print('Timing pass',rep+1,flush=True)
    data = pd.DataFrame(results)
    data.to_csv(OUT/'timing.csv',index=False)
    print(data.groupby('method').elapsed_ms.quantile([.5,.95,.99]))


if __name__=='__main__':
    time_routes(evaluate())
