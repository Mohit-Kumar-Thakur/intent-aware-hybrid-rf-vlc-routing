import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
import hashlib,joblib,json,threading,time,heapq,itertools
from threadpoolctl import threadpool_limits
import paper as p
from language import parse
threadpool_limits(limits=1)
models=p.DATA.parent/'models'
validation=json.loads((models/'validation.json').read_text())
for f,check in [(p.DATA/k,v) for k,v in validation['files'].items()]+[(models/'rebuilt.joblib',validation['sha256'])]:
    if hashlib.sha256(f.read_bytes()).hexdigest()!=check:raise RuntimeError('Model or data have changed. Check '+str(f))
p.stage1_models,p.stage2_models=joblib.load(models/'rebuilt.joblib')
lock=threading.Lock()
def result(edges):
    return {k:float(v) if k!='hops' else int(v) for k,v in p.aggregate_metrics(edges).items()}
METRICS=dict(delay='delay_ms',throughput='throughput_mbps',ber='ber',pdr='pdr',hops='hops')
def checks(metrics,limits,strict=()):
    out={}
    for k,name in METRICS.items():
        x,v=metrics[name],limits[k]
        out[k]=(x>v if k in ('throughput','pdr') else x<v) or (x==v and k not in strict)
    return out

def path_ok(req,path,edges):
    return (path[0]==req['source'] and path[-1]==req['destination']
        and len(edges)+1==len(path)==len(set(path))
        and (not req['via'] or req['via'] in path[1:-1])
        and (not req['ground'] or all(x.startswith('V') for x in path))
        and (not req.get('both') or {e[2] for e in edges}=={'RF','VLC'})
        and all([a,b,k]!=req.get('blocked') and (a,b)==(u,v) and req['mode'] in ('Hybrid',k)
                for (a,b,k,_),u,v in zip(edges,path,path[1:])))

def search(req,limits):
    """Bounded fallback on the original gated graph. Nonnegative edge costs and monotone resource tests."""
    a,b,w=req['source'],req['destination'],req['via']
    sc,i=req['scenario'],req['intent']
    gs={k:p.score_candidates(sc,i,k) for k in [b]+([w] if w else [])}
    if req.get('blocked'):
        for graph in gs.values():
            if graph.has_edge(*req['blocked']):graph.remove_edge(*req['blocked'])
    # Admissible bounds on remaining delay, log loss and cost prune impossible branches.
    import math
    bounds={}
    for target,H in gs.items():
        rev=p.nx.DiGraph()
        for u,v,k,e in H.edges(keys=True,data=True):
            if req['mode'] not in ('Hybrid',k) or e['achieved_mbps']<limits['throughput']:continue
            if req['ground'] and ('U' in (u[0],v[0])):continue
            if e['ber']>limits['ber']:continue
            prev=rev.get_edge_data(v,u,default={})
            vals={'t':e['latency_ms'],'c':max(0.,e['weight']),'loss':-math.log(max(1e-300,1-e['outage_prob']))}
            rev.add_edge(v,u,**{k:min(prev.get(k,float('inf')),x) for k,x in vals.items()})
        if target not in rev:return None,None,False
        bounds[target]={key:p.nx.single_source_dijkstra_path_length(rev,target,weight=key) for key in ('t','c','loss')}
    def bound(v,t,key):
        return bounds[t][key].get(v,float('inf'))+(bounds[b][key].get(w,float('inf')) if t!=b else 0)
    serial=itertools.count()
    todo=[(0,next(serial),0,[a],[],0.,1.,1.)]
    count=0
    while todo and count<12000:
        _,_,cost,path,edges,ms,ok,delivery=heapq.heappop(todo)
        count+=1
        u=path[-1]
        if u==b and (not w or w in path):
            if path_ok(req,path,edges) and all(checks(result(edges),limits,req.get("strict",())).values()):return (path,edges,False)
            continue
        if len(edges)>=limits['hops']:continue
        target=w if w and w not in path else b
        H=gs[target]
        if u not in H:continue
        for v,options in H[u].items():
            if v in path or (target!=b and v==b) or (req['ground'] and v.startswith('U')):continue
            for k,e in options.items():
                if req['mode'] not in ('Hybrid',k) or e['achieved_mbps']<limits['throughput']:continue
                t=ms+e['latency_ms'];rel=ok*(1-e['ber']);pr=delivery*(1-e['outage_prob'])
                if t>limits['delay'] or 1-rel>limits['ber'] or pr<limits['pdr']:continue
                new=t if req['fast'] else cost+e['weight']
                nxt=b if v==w else target
                if t+bound(v,nxt,'t')>limits['delay']+1e-12 or pr*math.exp(-bound(v,nxt,'loss'))+1e-14<limits['pdr']:continue
                lower=bound(v,nxt,'t' if req['fast'] else 'c')
                heapq.heappush(todo,(new+lower,next(serial),new,path+[v],edges+[(u,v,k,e)],t,rel,pr))
                if len(todo)>60000:return None,None,True
    return None,None,bool(todo)
def prepare(text,level='High',online=False,floor=False):
    start=time.perf_counter()
    req=parse(text,level,online)
    i,sc=req['intent'],req['scenario']
    q=p.QOS[i]
    limits=dict(delay=q['max_delay_ms'],throughput=q['min_tput_mbps'],ber=q['max_ber'],pdr=0.,hops=len(p.nodes)-1)
    for k,v in req['limits'].items():
        limits[k]=(max if k in ('throughput','pdr') else min)(limits[k],v)
    if floor:limits['pdr']=max(limits['pdr'],0.9)
    req['strict']=[k for k,op in req['operators'].items() if op in ('<','>') and limits[k]==req['limits'][k]]
    if ('pdr' in req['strict'] and limits['pdr']==1) or ('hops' in req['strict'] and limits['hops']<=(2 if req['via'] or req['both'] else 1)):
        raise ValueError('This strict limit is impossible. Check the requested delivery or hop count.')
    return dict(request=req,limits=limits,parse_ms=round(1000*(time.perf_counter()-start),2))

def solve(text,level='High',online=False,floor=False):
    return execute(prepare(text,level,online,floor))

def execute(plan):
    start=time.perf_counter()
    ans=_route(plan['request'],plan['limits'])
    ans['parse_ms']=plan['parse_ms']
    ans['compute_ms']=round(1000*(time.perf_counter()-start),2)
    ans['snapshot']=hashlib.sha256(json.dumps(validation,sort_keys=True).encode()).hexdigest()
    identity=[ans['snapshot'],plan['request'],plan['limits'],ans['path'],ans['edges']]
    ans['route_id']=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:16]
    return ans

def _route(req,limits):
    i,sc=req['intent'],req['scenario']
    ans=dict(request=req,limits=limits,status='unavailable',path=[],edges=[])
    a,b,w=req['source'],req['destination'],req['via']
    with lock:
        custom=req['mode']!='Hybrid' or req['ground'] or req['fast'] or req.get('both') or req.get('blocked')
        path,edges=None,None
        if not custom:
            if i in ('Emergency','Safety') and not w:
                path,edges=p.route_proposed_low_latency_first(sc,i,a,b)
                alg='Manuscript · low latency first'
            else:
                path,edges=p.route_proposed(sc,i,a,b,uav_waypoint=w)
                alg='Manuscript · gated AHP and Dijkstra'
        if not edges or not path_ok(req,path,edges) or not all(checks(result(edges),limits,req["strict"]).values()):
            if edges:ans['initial']={'metrics':result(edges),'path':path,'checks':checks(result(edges),limits,req["strict"])}
            path,edges,capped=search(req,limits)
            alg='Constrained search · '+('minimum delay' if req['fast'] else 'gated AHP cost')
            if not edges:
                ans['reason']='search_limit' if capped else 'infeasible'
                ans['message']='Search limit reached. No compliant route was confirmed.' if capped else 'No route met all limits on this gated graph. Try another congestion level or different endpoints.'
                return ans
        if not path_ok(req,path,edges):raise RuntimeError('Route structure mismatch')
        m=result(edges)
        if not all(checks(m,limits,req['strict']).values()):raise RuntimeError('Limit mismatch')
        m['utility']=p.utility_of_path(sc,i,edges)
        df=p._base_scored_edges(sc,i)
        for u,v,k,e in edges:
            row=df[(df.u==u)&(df.v==v)&(df.k==k)]
            prob=float(p.stage2_models[sc][i].predict_proba(row[p.STAGE2_NUM+p.STAGE2_CAT])[0,1])
            if len(row)!=1 or prob<.5 or (k=='VLC' and float(row.iloc[0]['blockage_prob'])>p.BLOCKAGE_GATE[i]):
                raise RuntimeError('Link validation failed')
            for field in ('latency_ms','achieved_mbps','outage_prob','ber'):
                if float(e[field])!=float(row.iloc[0][field]):raise RuntimeError('Link metric mismatch')
            ans['edges'].append(dict(u=u,v=v,link=k,delay=float(e['latency_ms']),throughput=float(e['achieved_mbps']),
                ber=float(e['ber']),outage=float(e['outage_prob']),gate=prob,blockage=float(row.iloc[0]['blockage_prob'])))
        ans.update(status='ok',path=path,method=alg,checks=checks(m,limits,req["strict"]),metrics=m)
    return ans

