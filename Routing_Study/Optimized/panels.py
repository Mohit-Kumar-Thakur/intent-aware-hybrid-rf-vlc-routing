"""Vector panels generated from the main and supplemental simulation results."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = Path(__file__).resolve().parent/'results'
DOCS = R.parents[2]/'docs'
navy, orange, teal, purple = '#17466e', '#b04825', '#00796b', '#694895'
plt.rcParams.update({'font.size':8,'axes.labelsize':8,'axes.spines.right':False,
                     'axes.spines.top':False,'axes.titlesize':9,'legend.fontsize':7.4,
                     'axes.titleweight':'bold','pdf.fonttype':42,'lines.linewidth':1.5})


def finish(fig, name):
    for ax in fig.axes:
        ax.tick_params(length=2)
        ax.set_axisbelow(True)
        ax.grid(axis='y',lw=.5,color='#dce3e7')
    fig.savefig(R/(name+'.pdf'),bbox_inches='tight',pad_inches=.035)
    plt.close(fig)


cells = pd.read_csv(R/'service.csv')
pools = pd.read_csv(R/'optical_summary.csv')
(DOCS/'optical.js').write_text('const opticalStudy='+pools.round(5).to_json(orient='records')+';\n')
order = ['Low','Medium','High']
methods = [('PF','Previous',orange,'s--'),('deadline','Proposed',teal,'o-'),
           ('air','Min. airtime',navy,'x:'),('WA6','AHP sweep',purple,'^-.')]
fig,axs = plt.subplots(1,4,figsize=(7.1,2.33),sharey=True)
fig.subplots_adjust(wspace=.13,bottom=.29,top=.85)
for ax,service in zip(axs,['Safety','Emergency','Telemetry','Infotainment']):
    block = cells[(cells.track=='Hybrid')&(cells.intent==service)]
    for method,label,color,style in methods:
        x = block[block.method==method].set_index('scenario').loc[order]
        ax.plot(order,x.on_time,style,color=color,label=label,markersize=4)
    ax.set_title(service)
    ax.set_xticks(range(3),['Low','Med.','High'])
    ax.set_xlim(-.19,2.19)
    ax.set_ylim(50,104)
axs[0].set_ylabel('On time (%)')
fig.legend(*axs[0].get_legend_handles_labels(),loc='lower center',ncol=4,frameon=False)
finish(fig,'by_service')

fig,axs = plt.subplots(1,2,figsize=(6.8,2.46))
fig.subplots_adjust(wspace=.34,bottom=.33,top=.87)
for method,label,color,style in methods:
    x = pools[pools.method==method].sort_values('pools')
    for ax,col in zip(axs,['on_time','delay']):
        ax.plot(range(4),x[col],style,color=color,label=label,markersize=4)
        ax.set_xticks(range(4),['1','2','8','103'])
        ax.set_xlabel('Optical queues')
axs[0].set_ylabel('On time (%)')
axs[1].set_ylabel('Mean delay (ms)')
axs[0].set_title('(a) Deadline delivery')
axs[1].set_title('(b) Received packets')
fig.legend(*axs[0].get_legend_handles_labels(),loc='lower center',ncol=4,frameon=False)
finish(fig,'contention')

pair = pd.read_csv(R/'paired.csv')
fig,axs=plt.subplots(1,2,figsize=(7.05,2.50))
fig.subplots_adjust(left=.17,right=.98,wspace=.69,bottom=.22,top=.83)
for ax,track,names in [(axs[0],'Hybrid',['PF','CB','CLGR','WA6','focus','air']),
                       (axs[1],'RF',['Router','DPCI','CB','CLGR','PlusUniform','NWRCA'])]:
    part = pair[(pair.track==track)&(pair.metric=='on_time')].set_index('comparator').loc[names]
    for j,x in enumerate(part.itertuples()):
        color=teal if x.lo>0 else orange if x.hi<0 else navy
        ax.plot([x.lo,x.hi],[j,j],lw=1.8,color=color)
        ax.plot(x.macro_gap_pp,j,'o',ms=4,color=color)
    ax.axvline(0,c='#415367',ls='--',lw=.75)
    ax.set_yticks(range(len(names)),[{'Router':'Previous','PF':'Previous','DPCI':'DPCI-GPSR',
        'CB':'GPSR-CB','CLGR':'CLGR','WA6':'AHP sweep','focus':'AHP constrained',
        'air':'Min. airtime','PlusUniform':'GPSR+ uniform','NWRCA':'NWRCA*'}[k] for k in names])
    ax.set_ylim(5.6,-.6)
    ax.set_xlabel('Difference (percentage points)')
    ax.set_title('(a) Hybrid' if track=='Hybrid' else '(b) Vehicle RF')
finish(fig,'paired')

fig,axs=plt.subplots(1,2,figsize=(6.8,2.52))
fig.subplots_adjust(wspace=.39,bottom=.31,top=.85)
t = pd.read_csv(R/'timing.csv')
q = pd.read_csv(R/'prompts.csv').query("group=='valid'")
for name,label,color,style in [('original','Previous',orange,'s--'),('optimized','Proposed',teal,'o-')]:
    series = q[q.method==name].groupby('kind').completed.mean().loc[['Class named','Keyword','Paraphrase']]
    axs[0].plot(range(3),100*series,style,color=color,label=label,markersize=4)
    s = np.sort(t[t.method==name].elapsed_ms)
    axs[1].step(s,100*np.arange(1,len(s)+1)/len(s),color=color,linestyle=style[1:],where='post')
axs[0].set_xticks(range(3),['Named','Keyword','Indirect'])
axs[0].set_ylabel('Correct routes (%)')
axs[0].set_ylim(40,104)
axs[0].set_title('(a) Wording')
axs[1].set_title('(b) Route execution')
axs[1].set_ylabel('Cumulative share (%)')
axs[1].set_xlabel('Warm wall time (ms, log scale)')
axs[1].set_xscale('log')
fig.legend(*axs[0].get_legend_handles_labels(),loc='lower center',ncol=2,frameon=False)
finish(fig,'language_time')
