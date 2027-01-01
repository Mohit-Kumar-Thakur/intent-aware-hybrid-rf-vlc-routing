"""Flow-level recovery experiment. The pinned model and network are read-only."""
import time
from dataclasses import dataclass
import adaptive as a


@dataclass(frozen=True)
class Backup:
    links: tuple
    source_path: tuple
    request: str
    blocked: tuple
    build_ms: float


def standby(task, primary, failed):
    start = time.perf_counter()
    edges, _, _ = a.search(task, 'air', excluded=(failed,))
    if edges:
        a.checked(task, edges)
    return Backup(edges, tuple(x.key for x in primary), repr((task['request'],task['limits'])),
                  failed, (time.perf_counter()-start)*1000)


def switch(task, primary, failed, reserve=None, *, strategy='adaptive', age_ms=0.,
           elapsed_ms=0., install_ms=.25, max_age=50., budget_ms=12.):
    """On detection, use only the last validated flow, current failure and age."""
    if strategy not in {'backup','interface','patch','replan','adaptive'}:
        raise ValueError('Unsupported recovery strategy')
    start = time.perf_counter()
    keys = tuple(x.key for x in primary)
    ix = keys.index(failed)
    task_id = repr((task['request'],task['limits']))
    r = task['request']
    if r.get('blocked'):
        raise ValueError('This controller supports one newly failed link.')
    block = dict(task,request=dict(r,blocked=list(failed)))
    adj, index = a.snapshot(r['scenario'],r['intent'])
    # Remaining forwarding allowance uses planned per-hop service and the active load.
    forward = sum(x.air for x in primary)/(1-a.LOAD[r['scenario']])
    slack = task['limits']['delay'] - elapsed_ms - install_ms - forward
    stop = start + max(0., min(slack,budget_ms))/1000

    def valid(links):
        if not links or failed in {x.key for x in links}:
            return False
        if len({x.u for x in links} | {links[-1].v}) != len(links)+1:
            return False
        try:
            a.checked(block,links,verify=False)
        except RuntimeError:
            return False
        return True

    def finish(edges, action):
        return edges, action, (time.perf_counter()-start)*1000+install_ms, slack

    if strategy in ('backup','adaptive'):
        if (reserve and 0<=age_ms<=max_age and reserve.request==task_id
                and reserve.blocked==failed and reserve.source_path==keys and valid(reserve.links)):
            return finish(reserve.links,'standby')
        if strategy=='backup':
            return finish((),'absent-or-stale')

    u,v,k = failed
    if strategy in ('interface','patch','adaptive'):
        other = index.get((u,v,'RF' if k=='VLC' else 'VLC'))
        if other:
            edges = primary[:ix]+(other,)+primary[ix+1:]
            if valid(edges):
                return finish(edges,'interface')
        if strategy=='interface':
            return finish((),'unavailable')
        # At most one new relay. Test in increasing incremental airtime.
        if strategy!='adaptive' or time.perf_counter()<stop:
            options = []
            for x in adj.get(u,()):
                if x.v in {h.u for h in primary} or x.v==primary[-1].v:
                    continue
                for mode in ['RF','VLC']:
                    y = index.get((x.v,v,mode))
                    if y:
                        options.append((x.air+y.air,x,y))
            for _,x,y in sorted(options,key=lambda opt:opt[0])[:8]:
                if strategy=='adaptive' and time.perf_counter()>=stop:
                    break
                edges = primary[:ix]+(x,y)+primary[ix+1:]
                if valid(edges):
                    return finish(edges,'patch')
        if strategy=='patch':
            return finish((),'unavailable')
    if strategy=='adaptive' and time.perf_counter()>=stop:
        return finish((),'budget')
    edges, reason, _ = a.search(block,end=stop if strategy=='adaptive' else None)
    if not valid(edges):
        return finish((),reason)
    return finish(edges,'replan')
