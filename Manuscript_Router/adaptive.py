"""Deadline and shared-airtime routing over the verified read-only experiment snapshot."""
import functools
import hashlib
import heapq
import itertools
import json
import math
import time
from collections import defaultdict
from typing import NamedTuple

import numpy as np
from scipy.sparse.csgraph import floyd_warshall
from scipy.sparse import csr_matrix
import engine as e

p = e.p
IDS = {n: i for i, n in enumerate(p.nodes.index)}
XYZ = p.nodes[['x', 'y', 'z']].to_numpy(dtype=float)
D = np.linalg.norm(XYZ[:, None] - XYZ[None, :], axis=2)
LOAD = dict(Low=.10, Medium=.35, High=.60)


class Link(NamedTuple):
    u: str
    v: str
    k: str
    idx: int
    dt: float
    throughput: float
    survive: float
    clean: float
    air: float
    failure: float
    slot: int

    @property
    def key(self):
        return self.u, self.v, self.k


def prepare(text, level='High', online=True, floor=False):
    plan = e.prepare(text, level, 'selective' if online else 'direct', floor)
    plan['request']['policy'] = 'airtime-v1'
    return plan


@functools.lru_cache(maxsize=12)
def snapshot(sc, intent):
    # One verified base table per installed model + immutable network snapshot.
    df = p._base_scored_edges(sc, intent)
    adj = defaultdict(list)
    positions = {}
    for x in df.itertuples():
        q = 1 - (1 - x.outage_prob) * (1 - x.ber)**8000
        air = (8 / x.capacity_mbps + .05) * (1 + q + q*q)
        link = Link(x.u, x.v, x.k, x.Index, x.latency_ms, x.achieved_mbps,
                    1-x.outage_prob, 1-x.ber, air, q**3, IDS[x.v])
        adj[x.u].append(link)
        positions[link.key] = link
    assert len(positions) == len(df)
    return {u: tuple(row) for u, row in adj.items()}, positions


@functools.lru_cache(maxsize=64)
def bounds(sc, intent, mode, ground, domain, rate, ber, deadline):
    # Optimistic lower bounds on the unblocked graph. Removing links, tightening
    # limits or adding queue penalties cannot decrease these costs.
    adj, _ = snapshot(sc, intent)
    gap = 1000 / (750 if intent=='Infotainment' else 250)
    mat = np.full((6, len(IDS), len(IDS)), np.inf)
    for u, options in adj.items():
        for x in options:
            if mode not in ('Hybrid', x.k) or (ground and 'U' in (u[0], x.v[0])):
                continue
            if domain and D[IDS[u], x.slot] > 250.000001:
                continue
            if x.throughput < rate or 1-x.clean > ber:
                continue
            price = demand(x.air, gap, LOAD[sc]) + deadline*x.failure
            old = mat[:, IDS[u], x.slot]
            np.minimum(old, [x.dt, -math.log(max(1e-300, x.survive)), x.air, 1, price, x.air if x.k=='RF' else 0.], out=old)
    result = []
    for row in mat:
        # Dense scipy input treats zero and tiny weights as absent. Preserve
        # every exact zero-loss edge by storing it explicitly in CSR form.
        ij = np.nonzero(np.isfinite(row))
        graph = csr_matrix((row[ij], ij), shape=row.shape)
        result.append(floyd_warshall(graph, directed=True).tolist())
    return tuple(result)


@functools.lru_cache(maxsize=128)
def focus(sc, intent, dest):
    # Match the 0.90 focal weight sweep with the proposed hard gates.
    df = p._base_scored_edges(sc, intent)
    col = D[df.v.map(IDS).to_numpy(), IDS[dest]]
    u = df.u.map(IDS).to_numpy()
    lo, hi = np.full(len(IDS), np.inf), np.zeros(len(IDS))
    np.minimum.at(lo, u, col)
    np.maximum.at(hi, u, col)
    progress = np.divide(hi[u]-col, hi[u]-lo[u], out=np.ones(len(u)), where=hi[u]!=lo[u])
    weights = np.array([p.AHP_WEIGHTS[intent][key] for key in p.CRITERIA])
    j = dict(Safety=0, Emergency=0, Infotainment=1, Telemetry=2)[intent]
    weights *= .1 / (1-weights[j])
    weights[j] = .9
    cols = df[['delay_hat','tput_hat','ber_hat','outage_hat','blockage_hat']].to_numpy()
    return np.maximum(0, 1 - cols @ weights[:5] - progress*weights[-1]).tolist()


def demand(work, gap, load):
    # A ranking penalty in milliseconds, never reported as simulated delay.
    utilization = load + work / gap
    return work / max(.08, 1-utilization) + 20*gap*max(0., utilization-.92)


def search(plan, policy='deadline', vehicle=False, excluded=(), cap=12000, end=None):
    budget = min(256,cap) if plan['request']['via'] and policy=='deadline' and not plan['request']['fast'] else cap
    path, reason, count = _search(plan, policy, vehicle, excluded, budget, end)
    if reason == 'search_limit' and policy != 'air' and not plan['request']['fast'] and end is None:
        # Keep a cheap feasible alternative on hard instances, without lowering the floor.
        alt, result, extra = _search(plan, 'air', vehicle, excluded, min(1000,cap), end)
        return alt, 'air_fallback' if alt else result, count + extra
    return path, reason, count


def _search(plan, policy, vehicle, excluded, cap, end):
    r, lim = plan['request'], plan['limits']
    sc, i = r['scenario'], r['intent']
    src, dst, via = r['source'], r['destination'], r['via']
    mode, ground = r['mode'], r['ground']
    if vehicle:
        assert mode == 'RF' and ground
    if r['fast']:
        policy = 'delay'
    if policy not in ('delay','air','hops','deadline','focus'):
        raise ValueError('Unknown policy')
    blocked = set(excluded)
    if r.get('blocked'):
        blocked.add(tuple(r['blocked']))
    adj, _ = snapshot(sc, i)
    delay, loss, air, hops, prices, rf_air = bounds(sc, i, mode, ground, vehicle,
                                          lim['throughput'],lim['ber'],lim['delay'])
    lower = dict(delay=delay, air=air, hops=hops, deadline=prices).get(policy)
    fcost = {t: focus(sc, i, t) for t in (dst, via) if t} if policy=='focus' else {}
    gap = 1000 / (750 if i=='Infotainment' else 250)
    load = LOAD[sc]
    targets = {t: IDS[t] for t in (dst, via) if t}
    finish = IDS[dst]
    tail = {t: tuple(m[j][finish] if m is not None else 0.
                     for m in (delay, loss, hops, lower)) for t, j in targets.items()}
    counter = itertools.count()
    labels = defaultdict(list)
    work = [(0., next(counter), 0., (src,), (), 0., 1., 1., 0., via or dst)]
    expanded = 0
    while work:
        if expanded >= cap or len(work)>60000 or (end is not None and time.perf_counter() >= end):
            return (), 'search_limit', expanded
        _, _, cost, path, edges, dt, clean, pr, radio, target = heapq.heappop(work)
        expanded += 1
        u = path[-1]
        if not r.get('both') and (not via or target==dst):
            # With nonnegative, monotone resources a cycle is never necessary.
            state = (cost, dt, -clean, -pr, radio, len(edges))
            if any(all(a <= b for a, b in zip(old,state)) and (not via or seen.issubset(path))
                   for old,seen in labels[u]):
                continue
            labels[u].append((state, frozenset(path) if via else None))
        if u == dst:
            if r.get('both') and len({x.k for x in edges}) < 2:
                continue
            measured = dict(delay_ms=dt, throughput_mbps=min(x.throughput for x in edges),
                            ber=1-clean, pdr=pr, hops=len(edges))
            if all(e.checks(measured,lim,r['strict']).values()):
                return edges, 'ok', expanded
            continue
        if len(edges) >= lim['hops']:
            continue
        for x in adj.get(u, ()):
            v, j = x.v, x.slot
            if mode not in ('Hybrid',x.k) or (ground and v.startswith('U')) or v in path:
                continue
            if (v == dst and target != dst) or x.key in blocked or x.throughput < lim['throughput']:
                continue
            if vehicle and D[IDS[u],j] > 250.000001:
                continue
            t, prob, rel = dt+x.dt, pr*x.survive, clean*x.clean
            if 1-rel > lim['ber'] or prob < lim['pdr'] or t > lim['delay']:
                continue
            nxt = dst if v == via else target
            b = targets[nxt]
            extra_t, extra_loss, extra_hops, extra_cost = tail[nxt]
            if t + delay[j][b] + extra_t > lim['delay'] + 1e-10:
                continue
            if lim['pdr'] and prob*math.exp(-loss[j][b] - extra_loss)+1e-14 < lim['pdr']:
                continue
            if len(edges)+1+hops[j][b]+extra_hops > lim['hops']:
                continue
            rf = radio + x.air if x.k=='RF' else radio
            if policy == 'deadline':
                before = radio if x.k=='RF' else 0.
                increment = demand(before+x.air,gap,load) - demand(before,gap,load)
                increment += lim['delay'] * x.failure
            elif policy=='focus':
                increment = fcost[target][x.idx]
            else:
                increment = 1. if policy=='hops' else x.dt if policy=='delay' else x.air
            c = cost + increment
            estimate = c + extra_cost + (lower[j][b] if lower is not None else 0.)
            if policy=='deadline':
                # Even on a mixed path some RF service can be unavoidable.
                remaining = rf_air[j][b] + rf_air[b][finish]
                estimate = max(estimate, c + demand(rf+remaining,gap,load)-demand(rf,gap,load))
            heapq.heappush(work, (estimate,next(counter),c,path+(v,),edges+(x,),t,rel,prob,rf,nxt))
    return (), 'infeasible', expanded

def checked(plan, links, verify=True):
    """Recheck the full path against the pinned rows before installing it."""
    r = plan['request']
    sc, i = r['scenario'], r['intent']
    df = p._base_scored_edges(sc,i)
    rows = df.iloc[[x.idx for x in links]]
    path = [r['source']] + [x.v for x in links]
    edges = [(x.u,x.v,x.k,x._asdict()) for x in rows.itertuples()]
    if any(x.key != y[:3] for x,y in zip(links,edges)) or not e.path_ok(r,path,edges):
        raise RuntimeError('Route structure mismatch')
    metrics = e.result(edges)
    checks = e.checks(metrics,plan['limits'],r['strict'])
    if not all(checks.values()):
        raise RuntimeError('Route violates a hard constraint')
    if not verify:
        return metrics
    metrics['utility'] = p.utility_of_path(sc,i,edges)
    scores = p.stage2_models[sc][i].predict_proba(rows[p.STAGE2_NUM+p.STAGE2_CAT])[:,1]
    records = []
    for (u,v,k,data), score in zip(edges,scores):
        if score < .5 or (k=='VLC' and data['blockage_prob']>p.BLOCKAGE_GATE[i]):
            raise RuntimeError('Reliability gate failed')
        records.append(dict(u=u,v=v,link=k,delay=data['latency_ms'],throughput=data['achieved_mbps'],
                            ber=data['ber'],outage=data['outage_prob'],gate=float(score),
                            blockage=data['blockage_prob']))
    return dict(path=path, edges=records, checks=checks, metrics=metrics)


def execute(plan):
    if plan['request'].get('policy')!='airtime-v1':
        return e.execute(plan)
    start = time.perf_counter()
    links, status, expanded = search(plan)
    ans = dict(request=plan['request'],limits=plan['limits'],status='unavailable',
               path=[],edges=[],expanded=expanded,parse_ms=plan['parse_ms'])
    if links:
        ans.update(checked(plan, links))
        ans.update(status='ok',search_result=status,method='Minimum delay' if plan['request']['fast']
                   else 'Proposed Framework · deadline and shared airtime')
    else:
        ans.update(reason=status,message=('Search budget exhausted.' if status=='search_limit'
                   else 'No path met the requested constraints on this graph.'))
    ans['compute_ms'] = round(1000*(time.perf_counter()-start),2)
    ans['snapshot'] = hashlib.sha256(json.dumps(e.validation,sort_keys=True).encode()).hexdigest()
    identity = [ans[k] for k in ('snapshot','request','limits','path','edges')]
    ans['route_id'] = hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:16]
    return ans
