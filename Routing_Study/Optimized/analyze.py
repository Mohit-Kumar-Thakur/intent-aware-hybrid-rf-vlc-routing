"""Audit and summarize simulated receipts, time, and prompt outcomes."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent/'results'
DOCS = ROOT/'docs'
FIELDS = ['tx','rx','late','no_route','queue_drop','retry_drop','window_rx','delay_sum_ms',
          'attempts','rf_attempts','vlc_attempts','retries','error_bits','decoded_bits']
LABEL = dict(PF='Previous framework',Router='Previous framework',deadline='Optimized framework',
             air='Minimum airtime',hops='Minimum hops',focus='AHP 0.90 · constrained',
             WA6='AHP 0.90 · sweep',WG6='Gated AHP 0.90 · sweep',AHP='AHP only',ML='ML only',
             DPCI='DPCI-GPSR',PlusSplit='VANET-GPSR+ · split', PlusUniform='VANET-GPSR+ · uniform',
             NWRCA='NWRCA*', CB='GPSR-CB', CLGR='CLGR · AHP–TOPSIS',
             task='Service metric control',directionQ='Direction & Q control',
             bottleneck='Queue bottleneck control',defaultRF='Optimized · no default floor',
             rfFirst='RF-first unicast',interface='Same-hop RF switch',patch='One-relay repair',backup='Standby only',
             stale='Recovery · stale backup',adaptive='Deadline recovery',replan='Fresh search',
             original='Previous framework',optimized='Optimized framework')
CONTROLS = ['directionQ','task','bottleneck']


def read(name):
    route = pd.read_csv(OUT/(name+'.csv'),keep_default_na=False)
    cnt = pd.read_csv(OUT/(('counts' if name=='schedule' else name)+'.csv.gz'))
    assert not cnt.duplicated(['job','seed']).any()
    assert set(cnt.job)==set(route.job) and (cnt.groupby('job').size()==20).all()
    assert (cnt.tx==cnt.rx+cnt.queue_drop+cnt.retry_drop+cnt.no_route).all()
    assert (cnt.late<=cnt.rx).all() and (cnt.window_rx<=cnt.rx).all()
    assert (cnt.attempts==cnt.rf_attempts+cnt.vlc_attempts).all()
    assert (cnt.decoded_bits==8000*(cnt.attempts-cnt.outages)).all()
    assert set(cnt.seed)==set(range(20261227,20261247))
    cnt['runs']=1
    if 'first_timely' not in cnt:
        cnt['first_timely']=0
    keep = FIELDS+['first_timely','runs']
    block = route.merge(cnt.groupby('job')[keep].sum(),on='job',validate='many_to_one')
    assert not block.duplicated(['method','scenario','intent','id']).any()
    return block


def summarize(df,keys):
    g = df.groupby(keys)[FIELDS+['first_timely','runs']].sum()
    g['cases'] = g.runs//20
    g['pdr'] = 100*g.rx/g.tx
    g['on_time'] = 100*(g.rx-g.late)/g.tx
    g['delay'] = g.delay_sum_ms/g.rx
    g['goodput'] = .008*g.window_rx/g.runs
    g['ber'] = g.error_bits/g.decoded_bits
    g['retry_pct'] = 100*g.retries/g.attempts
    g['first_pct'] = 100*g.first_timely/g.runs
    return g.reset_index()


def paired(data):
    # Resample whole endpoint pairs, keeping loads, services and seeds together.
    records = []
    for track,block in data.groupby('track'):
        if track not in ('Hybrid','RF'):
            continue
        rng = np.random.default_rng(20270101)
        for metric in ['pdr','on_time']:
            scores = block.pivot(index=['id','scenario','intent'],columns='method',values=metric)
            assert scores.notna().all().all()
            pair = scores.groupby(level='id').mean()
            samples = rng.integers(len(pair),size=(5000,len(pair)))
            for name in pair:
                if name=='deadline':
                    continue
                diff = (pair.deadline-pair[name]).to_numpy()
                lo,hi = np.quantile(diff[samples].mean(axis=1),[.025,.975])
                records.append([track,metric,name,len(diff),diff.mean(),lo,hi])
    pd.DataFrame(records,columns=['track','metric','comparator','pairs','macro_gap_pp','lo','hi']).to_csv(
        OUT/'paired.csv',index=False)


def collect():
    primary = pd.concat([read(k) for k in ['schedule','mechanisms','sensitivity']],ignore_index=True)
    primary['track'] = np.where(primary.id>=101,'RF','Hybrid')
    primary.loc[primary.method.str.endswith('_RF'),'track']='Restricted RF'
    primary['pdr'] = 100*primary.rx/primary.tx
    primary['on_time'] = 100*(primary.rx-primary.late)/primary.tx
    paired(primary)
    extra = []
    for fname,track in [('failures','Recovery'),('stale','Recovery'),('language','Requests')]:
        frame = read(fname)
        frame['track'] = track
        extra.append(frame)
    em = primary.query("track=='Hybrid' and intent=='Emergency' and method in ['PF','deadline','CB','CLGR']").copy()
    em = pd.concat([em,read('emergency')],ignore_index=True)
    em['track'] = 'Emergency'
    df = pd.concat([primary,*extra,em],ignore_index=True)
    keys = ['track','method']
    cells = summarize(df,keys+['scenario','intent'])
    summary = summarize(df,keys)
    summary = summary.merge(cells.groupby(keys).on_time.mean().rename('macro_on_time').reset_index(),on=keys)
    summary.loc[~summary.track.isin(['Recovery','Requests']),'first_pct']=np.nan
    summary['label'] = summary.method.map(LABEL).fillna(summary.method)
    summary.to_csv(OUT/'summary.csv',index=False)
    cells.drop(columns='first_pct').to_csv(OUT/'service.csv',index=False)
    detail = []
    for sc in ['All','Low','Medium','High']:
        for intent in ['All','Safety','Emergency','Telemetry','Infotainment']:
            sub = df
            if sc!='All':
                sub = sub[sub.scenario==sc]
            if intent!='All':
                sub = sub[sub.intent==intent]
            g = summarize(sub,keys)
            g['scenario'],g['intent'] = sc,intent
            detail.append(g[['track','method','scenario','intent','cases','tx','rx','on_time','pdr','delay','goodput','queue_drop','no_route']])
    return summary,pd.concat(detail,ignore_index=True),cells


def language():
    lang = pd.read_csv(OUT/'prompts.csv')
    valid = lang[lang.group=='valid']
    g = valid.groupby('method')[['label','exact','completed','calls','tokens']].sum().astype(int)
    g['vague_accepted'] = lang[(lang.group=='ambiguous') & (lang.status=='ok')].groupby('method').size().reindex(g.index,fill_value=0)
    g['impossible_accepted'] = lang[(lang.group=='impossible') & (lang.status=='ok')].groupby('method').size().reindex(g.index,fill_value=0)
    g['parse_p50'] = valid.groupby('method').parse_ms.median()
    g['parse_p95'] = valid.groupby('method').parse_ms.quantile(.95)
    times = pd.read_csv(OUT/'timing.csv')
    assert len(times)==288 and not times.duplicated(['method','rep','id']).any()
    for k in [50,95,99]:
        g['route_p'+str(k)] = times.groupby('method').elapsed_ms.quantile(k/100)
    g['timed_ok'] = times[times.status=='ok'].groupby('method').size()
    # Four requests share each wording family. Resample whole families.
    families = pd.read_csv(ROOT/'Routing_Study'/'Benchmark'/'prompts.csv')[['id','family']]
    scores = valid.merge(families,on='id').groupby(['family','method']).completed.mean().unstack()
    assert len(scores)==100 and scores.notna().all().all()
    sample = np.random.default_rng(20270101).integers(len(scores),size=(5000,len(scores)))
    for m in scores:
        lo,hi = np.quantile(scores[m].to_numpy()[sample].mean(axis=1),[.025,.975])
        g.loc[m,['completion_lo','completion_hi']] = [lo,hi]
    g.to_csv(OUT/'language_summary.csv')
    return g


def compliance():
    """Audit route identity and model limits before looking at simulation outcomes."""
    routes = pd.concat([read(f) for f in ('schedule','mechanisms','sensitivity','emergency')])
    edges = {sc:{(x.src_id,x.dst_id,x.link_type):x for x in pd.read_csv(
        ROOT/'Manuscript_Router'/'data'/(sc.lower()+'_congestion_dataset.csv')).itertuples()}
        for sc in ('Low','Medium','High')}
    QoS = dict(Safety=(10,1,1e-6),Emergency=(20,1,1e-5),Telemetry=(100,1,1e-4),Infotainment=(200,5,1e-3))
    endpoints = pd.read_csv(ROOT/'Routing_Study'/'PacketStudy'/'table8.csv').set_index('id')
    pairs = {r.id:(r.path.split('>')[0],r.path.split('>')[-1]) for r in routes.query("method=='Router'").itertuples()}
    import math
    audit = []
    for r in routes.itertuples():
        path = r.path.split('>') if r.path else []
        if path:
            endpoints_ref = pairs[r.id] if r.id>=101 else tuple(endpoints.loc[r.id,['src','dst']])
            assert (path[0],path[-1])==endpoints_ref
            if r.intent in ['Telemetry','Infotainment'] and r.id in [5,19,31]:
                assert {5:'U1',19:'U2',31:'U3'}[r.id] in path
            assert len(path)==len(set(path))==len(r.links.split('>'))+1
            if r.id>=101:
                assert all(v.startswith('V') for v in path) and 'VLC' not in r.links
            links = [edges[r.scenario][u,v,k] for u,v,k in zip(path,path[1:],r.links.split('>'))]
            delay,rate,ber = QoS[r.intent]
            basic = (sum(x.latency_ms for x in links)<=delay and
                     min(x.capacity_mbps*(1-min(.9,max(0,x.queue/x.qmax))) for x in links)>=rate and
                     1-math.prod(1-x.ber for x in links)<=ber)
            ok = basic and math.prod(1-x.outage_prob for x in links)>=.9
        else:
            ok = basic = False
        if r.method in ['PF','Router','deadline','air','hops','focus'] and path:
            assert ok,(r.id,r.method)
        if r.method=='defaultRF' and path:
            assert basic
        audit.append(('Hybrid' if r.id<=40 else 'RF',r.method,int(bool(path)),int(basic),int(ok)))
    q = pd.DataFrame(audit,columns=['track','method','returned','class_pass','floor_pass'])
    q['cases']=1
    return q.groupby(['track','method']).sum().reset_index()


def plots(summary,cells):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.spines.left':False,'axes.spines.bottom':False,
                         'pdf.fonttype':42,'text.color':'#172e43','axes.labelcolor':'#354e64'})
    teal,navy,orange = '#037967','#234d73','#b85b2b'
    for track in ('Hybrid','RF'):
        block = summary[summary.track==track].sort_values('on_time')
        m = block.method.tolist()
        colors = [teal if k=='deadline' else orange if k in ('PF','Router') else
                  '#86749e' if k in CONTROLS else navy for k in m]
        fig,axs = plt.subplots(1,3,figsize=(12.4,6),sharey=True)
        fig.subplots_adjust(left=.226,right=.983,top=.80,bottom=.13,wspace=.20)
        fig.text(.024,.92,('Hybrid RF/VLC' if track=='Hybrid' else 'Vehicle RF only')+'   /   Packet simulation',weight='bold',size=17)
        fig.text(.024,.86,'20 paired seeds per case    •    Teal = optimized    •    Orange = previous    •    Purple = mechanism controls',size=10)
        for x,metric,title in zip(axs,['on_time','pdr','delay'],['On time (%)','Delivered (%)','Mean delay (ms)']):
            bars=x.barh(range(len(m)),block[metric],color=colors,height=.62)
            x.bar_label(bars,fmt='%.2f',padding=3,size=8.7)
            x.set_xlim(0,117 if metric!='delay' else block.delay.max()*1.24)
            x.set_title(title,loc='left',size=11,color=navy,weight='bold')
            x.tick_params(length=0,pad=5)
            x.grid(axis='x',color='#dfe5eb')
            x.set_axisbelow(True)
        axs[0].set_yticks(range(len(m)),[LABEL[k] for k in m])
        fig.text(.024,.022,'All offered packets count. Delay covers received packets. Adaptations share the simulator and have different forwarding constraints.',size=9)
        for fmt in ['png','pdf']:
            fig.savefig(OUT/(track+'.'+fmt),dpi=155)
        plt.close(fig)
    fig,axs = plt.subplots(2,2,figsize=(10,6.8),sharey=True)
    fig.subplots_adjust(hspace=.52,wspace=.20,left=.09,right=.98,bottom=.15,top=.86)
    fig.text(.045,.935,'Hybrid RF/VLC   /   On-time delivery by service (%)',weight='bold',size=16)
    seq = ['Low','Medium','High']
    for ax,intent in zip(axs.flat,['Safety','Emergency','Telemetry','Infotainment']):
        part = cells[(cells.track=='Hybrid') & (cells.intent==intent)]
        for method,color,style in [('PF',orange,'s--'),('deadline',teal,'o-'),('air',navy,'x:'),('WA6','#8a65a2','^-.')]:
            line = part[part.method==method].set_index('scenario').loc[seq]
            ax.plot(seq,line.on_time,style,color=color,label=LABEL[method],lw=2)
        ax.set_ylim(40,103)
        ax.set_title(intent,weight='bold',loc='left')
        ax.grid(axis='y',color='#dae3e9')
    handles,labels = axs[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncols=4,frameon=False,fontsize=9)
    for fmt in ['png','pdf']:
        fig.savefig(OUT/('services.'+fmt),dpi=155)
    plt.close(fig)


if __name__=='__main__':
    summary,detail,cells = collect()
    lang = language()
    audit = compliance()
    audit.to_csv(OUT/'compliance.csv',index=False)
    plots(summary,cells)
    bundle = dict(labels=LABEL,results=detail.round(5).to_dict('records'),
                  language=lang.round(4).to_dict('index'))
    (DOCS/'optimized.js').write_text('const studyV2='+json.dumps(bundle,allow_nan=False,separators=(',',':'))+';\n',encoding='utf8')
    print(summary[['track','method','pdr','on_time','delay','goodput','first_pct']].round(2).to_string(index=False))
    print(lang.round(2).to_string())
