"""Regenerate the article panels after running the benchmark programs."""
from analysis import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter
import textwrap
out=Path('figures');out.mkdir(exist_ok=True)
ink='#19384D';blue='#336DAD';teal='#007B72';rust='#C35421';slate='#697C90';purple='#7864A9';gray='#DEE5EB'
colors=[blue,slate,purple,rust,teal]
plt.rcParams.update({'font.size':9,'axes.titlesize':10,'axes.titleweight':'bold','axes.titlepad':10,'axes.labelsize':9,'axes.labelcolor':ink,'text.color':ink,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#bccbd5','xtick.color':ink,'ytick.color':ink,'xtick.major.size':0,'ytick.major.size':0,'legend.fontsize':8,'legend.frameon':False,'pdf.fonttype':42,'svg.fonttype':'none','axes.axisbelow':True})
def layout(n=2,h=3.0):
    return plt.subplots(1,n,figsize=(7.2,h),layout='constrained')
def save(fig,name):
    for ext in ['pdf','svg','png']:fig.savefig(out/(name+'.'+ext),dpi=400,facecolor='white')
    plt.close(fig)
def grid(ax,pct=True):
    ax.grid(axis='x',color=gray,lw=.65)
    if pct:
        ax.set_xlim(0,112);ax.set_xticks([0,25,50,75,100]);ax.set_xlabel('Requests (%)')
def bars(ax,values,names,title,c=teal):
    ax.barh(range(len(values)),values,color=c,height=.58)
    ax.set_yticks(range(len(values)),names);ax.invert_yaxis()
    for j,v in enumerate(values):ax.text(v+1,j,f'{v:.1f}'.removesuffix('.0'),va='center',fontsize=8)
    grid(ax);ax.set_title(title,loc='left')
def heat(ax,df,title,maxval=100,digits=0):
    ax.imshow(df,cmap=LinearSegmentedColormap.from_list('teal',['#f0f6f7','#71bdb8','#005e59']),vmin=0,vmax=maxval,aspect='auto')
    for (y,x),v in np.ndenumerate(df.values):
        ax.text(x,y,f'{v:.{digits}f}',ha='center',va='center',color='white' if v>0.66*maxval else ink,fontsize=8.5,weight='bold')
    ax.set_yticks(range(len(df)),df.index);ax.set_xticks(range(df.shape[1]),df.columns)
    ax.set_title(title,loc='left')
    for i in ax.spines.values():i.set_visible(False)
def ecdf(ax,x,col,name,style='-'):
    x=np.sort(x);ax.step(x,np.arange(1,len(x)+1)/len(x),where='post',lw=1.65,c=col,label=name,ls=style)
    ax.grid(color=gray,lw=.5);ax.set_ylim(0,1.035)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
def panel_stats():
    fig,ax=layout(1,3.15)
    f=perf.loc[['nearest_correct','mini_correct','rules_correct','app_correct','rules_e2e','app_e2e','oracle']]
    names=['MiniLM • forced choice','MiniLM • deployed thresholds','Keyword rules','MiniLM + rules','Rules to verified route','Full prompt to verified route','Route from reference fields']
    for n,(_,r) in enumerate(f.iterrows()):
        col=[slate,blue,blue,blue,slate,teal,purple][n]
        ax.plot([r.low,r.high],[n,n],lw=2.1,color=col)
        ax.scatter(r.pct,n,c=col,s=42,zorder=3)
        ax.text(102,n,f'{int(r["count"])} / 400   ({r.pct:g}%)',va='center',size=8.7,weight='bold' if n==5 else 'normal')
    ax.set_yticks(range(7),names);ax.set_xlim(45,122);ax.set_xticks(range(50,101,10))
    ax.set_ylim(6.6,-.8);ax.axvline(90,ls='--',c=rust,lw=1.2);ax.text(90,-.58,' 90% target',va='center',color=rust,fontsize=8)
    ax.axhline(3.5,c=gray,lw=1);grid(ax,False);ax.set_xlabel('Share of 400 requests (%)')
    save(fig,'01_accuracy')
    fig,axs=layout(2,2.42)
    for ax,m,title in zip(axs,['mini','app'],['a   MiniLM with abstention','b   MiniLM with rule checks']):
        ct=pd.crosstab(d.intent,d[m]).reindex(index=classes,columns=classes+['Unknown'],fill_value=0)
        ct.columns=['S','E','I','T','Defer'];heat(ax,ct,title)
        ax.set_xlabel('Predicted class')
    save(fig,'02_confusion')
    fig,(a,b)=layout(2,2.9)
    for ax,key,order,title in [(a,'kind',kinds,'a   Wording'),(b,'profile',profiles,'b   Request profile')]:
        t=d.groupby(key)[['mini_correct','app_exact','app_e2e']].mean().loc[order]*100
        t.columns=['MiniLM','Parsed','Full'];t.index=['Explicit','Keywords','Indirect'] if key=='kind' else ['Basic','Delivery','Strict','Via U2']
        heat(ax,t,title,100,1)
    save(fig,'03_prompt_groups')
    fig,(a,b)=layout(2,2.68)
    bars(a,d.failure.value_counts().reindex(['Clarification','Wrong intent','Search cap','No path']),['Clarified','Wrong class','Search cap','No path'],'a   Misses by cause (85)',[blue,rust,purple,slate])
    a.set_xlabel('Missed requests (count)');a.set_xlim(0,85);a.set_xticks([0,20,40,60,80])
    bars(b,100*allx.groupby('profile').app_safe.mean().loc[['Unspecified','Vague','Rate ceiling','Zero delay']],['“Something”','“The report”','999 Gbps','Under 0 ms'],'b   Correct handling (%)',[rust,rust,teal,teal])
    b.set_xlabel('Correct decisions per group (%)')
    save(fig,'04_challenges')
    fig,(a,b)=layout(2,2.65)
    x=d.groupby('intent')[['app_exact','app_e2e','oracle']].mean().loc[classes]*100
    x.columns=['Parsed','Full','Given fields'];heat(a,x,'a   Request outcomes (%)')
    y=d.groupby('scenario')[['app_exact','app_e2e','oracle']].mean().loc[scenes]*100
    y.columns=x.columns;heat(b,y,'b   Congestion (%)',100,1)
    save(fig,'05_classes')
    fig,(a,b)=layout(2,2.85)
    x=d.groupby('profile')[['Original','Delay','oracle']].mean().loc[profiles]*100
    x.columns=['Paper','Delay','Extension'];x.index=['Basic','Delivery','Strict','Via U2'];heat(a,x,'a   Given correct fields (%)')
    v=d[d.profile=='Relay']
    bars(b,[(v.oracle*v.Delay).sum(),(v.oracle*(1-v.Delay)).sum(),((1-v.oracle)*v.Delay).sum(),((1-v.oracle)*(1-v.Delay)).sum()],['Both','Extension only','Delay only','Neither'],'b   Mandatory U2 (100)',[blue,teal,rust,slate])
    assert (v.oracle*v.Delay).sum()==80
    save(fig,'06_routing_controls')
    fig,axs=plt.subplots(2,3,figsize=(7.2,4.45),layout='constrained')
    for ax,k,label in zip(axs.flat,metrics,['Delay (ms)','Bottleneck rate (Mbps)','Estimated PDR (%)','Hops','Hop delay SD (ms)','BER (log scale)']):
        for m,col,ls in [('Structured',teal,'-'),('Delay',rust,'--')]:
            x=common[common.method==m][k]
            if k=='pdr':x=x*100
            if k=='ber':x=x.clip(lower=1e-16);ax.set_xscale('log')
            ecdf(ax,x,col,m,ls)
        ax.set_xlabel(label)
    axs[0,0].legend(loc='lower right',fontsize=7)
    save(fig,'07_route_distributions')
    x=failures()
    fig,(a,b)=layout(2,2.8)
    counts=x.groupby('profile').passed.agg(['sum','count']).loc[profiles]
    bars(a,100*counts['sum']/counts['count'],[f'{n} ({v})' for n,v in zip(['Basic','Delivery','Strict','Via U2'],counts['count'])],'a   Confirmed after blockage')
    for group,c,ls in [('Basic',slate,':'),('Delivery',blue,'-'),('Strict',purple,'--'),('Relay',teal,'-.')]:
        z=x[x.passed&(x.profile==group)];ecdf(b,z.delay_ms-z.delay_ms_before,c,group,ls)
    b.axvline(0,c=ink,lw=.7);b.set_xlabel('New delay minus original delay (ms)');b.set_title('b   Delay change on successes',loc='left')
    b.legend(loc='lower right',fontsize=7)
    save(fig,'08_blockage')
def protocol_stats():
    h=load_protocols()
    fig,(a,b)=layout(2,3)
    values=h.groupby(['method','band'],observed=True).passed.mean().unstack().loc[methods]*100
    values.index=labels;heat(a,values,'a   All limits met (%)',100,1)
    a.set_xlabel('Endpoint separation (m)')
    t=h.groupby('method')[['returned','class_ok','passed']].mean().loc[methods]*100
    t.index=labels;t.columns=['Path','QoS','+ PDR'];heat(b,t,'b   Requirement sensitivity (%)',100,1)
    b.set_xlabel('Cumulative requirements')
    save(fig,'09_protocols')
    fig,axs=plt.subplots(2,2,figsize=(7.2,4.6),layout='constrained')
    ids=h[h.returned==1].groupby('case').size()
    match=h[h.case.isin(ids[ids==5].index)]
    for ax,key,title in zip(axs.flat,['pdr','delay_ms','throughput_mbps','hops'],['Estimated PDR (%)','Delay (ms)','Rate (Mbps)','Hop count']):
        z=match.groupby('method')[key].mean().loc[methods]*(100 if key=='pdr' else 1)
        ax.barh(np.arange(5),z,color=colors,height=.6);ax.set_yticks(range(5),labels);ax.invert_yaxis()
        grid(ax,False);ax.set_xlim(0,max(z)*1.23);ax.set_title(title,loc='left',fontsize=9)
        for n,v in enumerate(z):ax.text(v+max(z)*.02,n,f'{v:.2f}',size=8,va='center')
    save(fig,'10_protocol_metrics')
if __name__=='__main__':
    panel_stats()
    protocol_stats()

