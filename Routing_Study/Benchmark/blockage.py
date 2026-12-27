"""One directed optical outage per successful structured route using VLC."""
from evaluate import *
items={r['id']:r for r in rows}
with open('blockage.jsonl','w') as f:
    for s in open('routes.jsonl'):
        rec=json.loads(s)
        if rec['method']!='Structured' or not rec['passed'] or 'VLC' not in rec['links']:continue
        k=rec['links'].index('VLC')
        a,b=rec['path'][k:k+2]
        r=items[rec['id']]
        plan=gold(r)
        plan['request']['blocked']=[a,b,'VLC']
        path,links,m,status=routeplan(plan)
        assert (a,b,'VLC') not in zip(path,path[1:],links)
        ok=audit(r,path,links,m) if links else False
        f.write(json.dumps(dict(id=r['id'],blocked=[a,b,'VLC'],path=path,links=links,passed=ok,reason=status,**m))+'\n')
        f.flush()
print("Blockage check done")
