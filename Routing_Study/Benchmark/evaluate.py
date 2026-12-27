"""Run in Benchmark. Shares immutable scored graphs within destination groups only."""
from pathlib import Path
import sys,re,hashlib,json,time,functools,csv,math,statistics,platform
root=Path(__file__).resolve().parents[2]/'Manuscript_Router'
sys.path.insert(0,str(root))
import engine as e,local_model as lm
p=e.p
import numpy as np
assert hashlib.sha256(Path('prompts.csv').read_bytes()).hexdigest()=='03ff4c2f68bf73a943d481a415a5e3b306c16273c571eb3e1d68c0839118469c'
rows=list(csv.DictReader(open('prompts.csv',encoding='utf8')))
# Construct gold plans from preassigned fields, without calling the parser.
budgets={'Safety':(10,1,1e-6),'Emergency':(20,1,1e-5),'Infotainment':(200,5,1e-3),'Telemetry':(100,1,1e-4)}
def gold(r):
    g={k:r[k] for k in ('source','destination','scenario','intent')}
    g.update(via=r['via'] or None,ground=False,both=False,mode='Hybrid',fast=False,limits=json.loads(r['limits']),operators=json.loads(r['ops']))
    g['strict']=[k for k,x in g['operators'].items() if len(x)==1]
    d,b,t=budgets[g['intent']]
    limits=dict(delay=min(d,g['limits'].get('delay',d)),ber=t,throughput=b,pdr=g['limits'].get('pdr',0),hops=102)
    return dict(request=g,limits=limits,parse_ms=0)
def exact(plan,r):
    if not plan:return False
    G=gold(r)
    return all(plan['request'][k]==v for k,v in G['request'].items()) and plan['limits']==G['limits']
raw={sc:{(x.src_id,x.dst_id,x.link_type):x for x in df.itertuples()} for sc,df in p.raw.items()}
def audit(r,nodes,links,metrics):
    if not links:return False
    assert len(nodes)==len(links)+1
    edges=[raw[r['scenario']][a,b,k] for a,b,k in zip(nodes,nodes[1:],links)]
    times=[x.latency_ms for x in edges]
    d=sum(times);b=min(x.capacity_mbps*(1-min(.9,max(0,x.queue/x.qmax))) for x in edges)
    t=1-math.prod(1-x.ber for x in edges);q=math.prod(1-x.outage_prob for x in edges)
    actual=dict(delay_ms=d,throughput_mbps=b,ber=t,pdr=q,hops=len(links),jitter_ms=statistics.pstdev(times))
    assert all(math.isclose(x,metrics[k],abs_tol=1e-13,rel_tol=1e-9) for k,x in actual.items())
    D,B,T=budgets[r['intent']]
    return bool(nodes[0]==r['source'] and nodes[-1]==r['destination'] and len(nodes)==len(set(nodes)) and (not r['via'] or r['via'] in nodes[1:-1]) and d<=D and b>=B and t<=T and (r['profile']=='Basic' or q>=.9) and (r['profile']!='Strict' or (d<10 and q>.9)))
def parse(r,model):
    try:return e.prepare(r['text'],'High',model), ''
    except ValueError as err:return None,str(err)
def routeplan(plan):
    a=e.execute(plan)
    return a['path'],[x['link'] for x in a['edges']],a.get('metrics',{}),a.get('reason','ok')
def log_route(r,method,path,links,metrics,reason):
    ok=audit(r,path,links,metrics) if links else False
    routefile.write(json.dumps(dict(id=r['id'],method=method,path=path,links=links,passed=ok,reason=reason,**metrics))+'\n')
    return int(ok)
def classify(r):
    # Match the production node normalizer. Call MiniLM directly even on rejected requests.
    s=re.sub(r'\bvehicle (\d+)\b',r'v\1',r['text'].lower())
    guess,score=lm.classify(s)
    out=dict(id=r['id'],mini=guess,similarity=score)
    for name,use in [('rules',False),('app',True)]:
        plan,msg=parse(r,use)
        req=plan['request'] if plan else {}
        if req.get('model'):assert req['model']['prediction']==guess
        out[name]=req.get('intent','Unknown')
        out[name+'_error']=msg
        out[name+'_plan']=plan
    return out
if __name__=='__main__':
    p.score_candidates=functools.lru_cache(maxsize=4)(p.score_candidates)
    lm.load()
    import torch,transformers
    Path('manifest.json').write_text(json.dumps(dict(python=sys.version,torch=torch.__version__,transformers=transformers.__version__,model=lm.MODEL,revision=lm.REVISION,weights=lm.SHA,inputs=e.validation,files={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [*root.glob('*.py'),Path('prompts.csv'),Path(__file__)]}),indent=2))
    results={}
    with open('interpretations.jsonl','w') as f:
        for idx,r in enumerate(rows):
            o=classify(r);results[r['id']]=o;f.write(json.dumps(o)+'\n')
            if idx%100==99:print('Parsed',idx+1,flush=True);f.flush()
    valid=[r for r in rows if r['group']=='valid']
    print('accuracy counts',[(m,sum(results[r['id']][m]==r['intent'] for r in valid)) for m in ('mini','rules','app')],flush=True)
    with open('routes.jsonl','w') as routefile,open('scores.csv','w',newline='') as stream:
        for idx,r in enumerate(sorted(rows,key=lambda r:(r['scenario'],r['intent'],r['destination']))):
            o=results[r['id']]
            line={k:o[k] for k in ['id','mini','similarity','rules','app','app_error','rules_error']}
            line['backend']=o['app_plan']['request']['backend'] if o['app_plan'] else 'Clarify'
            if r['group']!='valid':
                for name in ('app','rules'):
                    plan=o[name+'_plan']
                    status=routeplan(plan)[3] if plan else 'clarify'
                    line[name+'_status']=status
                    line[name+'_safe']=int(status=='clarify' if r['group']=='ambiguous' else status in ('clarify','infeasible'))
            else:
                g=gold(r)
                output=routeplan(g)
                line['oracle']=log_route(r,'Structured',*output)
                for name in ('app','rules'):
                    plan=o[name+'_plan']
                    match=exact(plan,r)
                    # Reuse the production result for an identical rules-only plan.
                    route=routeplan(plan) if plan and (name=='app' or not match) else output if match else ([],[],{},'clarify')
                    if match:assert output==route
                    ok=log_route(r,name,*route)
                    line[name+'_status']=route[3]
                    line[name+'_exact']=int(match)
                    line[name+'_e2e']=int(match and ok)
                req=g['request']
                args=[req[k] for k in ('scenario','intent','source','destination')]
                path,edges=p.route_proposed(*args,uav_waypoint=req['via']) if req['via'] or r['intent'] not in ('Safety','Emergency') else p.route_proposed_low_latency_first(*args)
                for method in ['Original','Delay']:
                    cap=False
                    if method=='Delay':path,edges,cap=e.search(dict(req,fast=True),g['limits'])
                    line[method]=log_route(r,method,path or [],[x[2] for x in (edges or [])],e.result(edges) if edges else {},'ok' if edges else 'search_limit' if cap else 'infeasible')
            if idx==0:
                writer=csv.DictWriter(stream,fieldnames=list(line)+['oracle','app_exact','app_e2e','rules_exact','rules_e2e','Original','Delay']);writer.writeheader()
            writer.writerow(line)
            if idx%25==24:print('Routed',idx+1,flush=True);stream.flush();routefile.flush()
    print('Done',flush=True)
