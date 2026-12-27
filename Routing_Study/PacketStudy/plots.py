"""Publication plots, based only on counter and trace outputs from sim.cpp."""
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch,FancyArrowPatch,Rectangle
from measure import *
out=Path('figures');out.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8.4,'axes.labelsize':8.5,'axes.titlesize':9.3,'axes.titleweight':'bold','axes.edgecolor':'#555555','axes.linewidth':.65,'axes.axisbelow':True,'grid.color':'#dddddd','grid.linewidth':.45,'legend.fontsize':7.5,'xtick.labelsize':8,'ytick.labelsize':8,'pdf.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white'})
C=['#dc6429','#7252a3','#d9a32a','#229773','#2363ae']
M=['CB','CLGR','AHP','ML','PF']
H=['CB','CLGR','PF']
hc=[C[0],C[1],C[-1]]
marks=['o','s','^']
short=['Safety','Emergency','Infotainment','Telemetry']
def save(fig,num,name):
    for ext in ('pdf','png','svg'):fig.savefig(out/f'Fig{num:02}_{name}.{ext}',dpi=400,bbox_inches='tight',pad_inches=.07)
    plt.close(fig)
def panel(n=2,w=7.25,h=2.7):
    fig,axs=plt.subplots(1,n,figsize=(w,h),squeeze=False)
    fig.subplots_adjust(left=.085,right=.992,bottom=.19,top=.8,wspace=.28)
    return fig,axs[0]
def commonlegend(fig,names,cols,bbox=1):
    fig.legend(handles=[Patch(color=c,label=code[k]) for k,c in zip(names,cols)],loc='upper center',bbox_to_anchor=(.5,bbox),ncol=len(names),frameon=False,columnspacing=1.1,handlelength=1.4)
def flowplots():
    z=per[(per.scenario=='High')&per.method.isin(H)]
    fig,axes=panel(h=2.95)
    for a,key,t in zip(axes,['delay','goodput'],['End-to-end delay (ms)','Delivered goodput (Mbps)']):
        for k,col,mark in zip(H,hc,marks):
            v=np.sort(z.loc[z.method==k,key].dropna())
            a.step(v,np.arange(1,len(v)+1)/len(v),where='post',lw=1.35,marker=mark,ms=3.3,markevery=13,color=col,label=code[k])
        a.set_xlabel(t);a.set_xlim(left=0);a.set_ylim(0,1.025);a.grid(ls=':')
    axes[0].set_ylabel('Empirical CDF');fig.legend(*axes[0].get_legend_handles_labels(),ncol=3,frameon=False,loc='upper center')
    save(fig,6,'CDF')
    fig,axes=panel(h=2.95)
    for a,key,t in zip(axes,['delay','goodput'],['End-to-end delay (ms)','Delivered goodput (Mbps)']):
        bp=a.boxplot([z.loc[z.method==k,key].dropna() for k in H],patch_artist=True,widths=.53,medianprops={'color':'black'},flierprops={'marker':'o','markerfacecolor':'none','markersize':3,'markeredgewidth':.65})
        for box,col in zip(bp['boxes'],hc):box.set_facecolor(col);box.set_alpha(.8)
        a.set_xticks([1,2,3],['GPSR-CB','CLGR','Proposed\nFramework'])
        a.grid(axis='y',ls=':');a.set_ylabel(t);a.set_ylim(bottom=0)
    commonlegend(fig,H,hc)
    save(fig,7,'Boxplots')
    z=overall.query('scenario=="High" and method=="PF"').set_index('intent').loc[classes]
    fig,axes=panel(1,5.05,2.95);a=axes[0];r=100-z.optical_attempts.to_numpy()
    a.bar(classes,r,color='#f38b49',width=.66,label='RF');a.bar(classes,100-r,bottom=r,color='#619ee8',width=.66,label='VLC')
    for j,x in enumerate(r):
        for y,val in [(x/2,x),((100+x)/2,100-x)]:
            a.text(j,max(4,min(96,y)),f'{val:.1f}',ha='center',va='center',size=7.5,bbox=dict(fc='white',alpha=.85,ec='none',pad=.45) if val<6 else None)
    a.set_ylim(0,100);a.set_ylabel('Share of hop attempts (%)');a.grid(axis='y',ls=':');fig.legend(loc='upper center',ncol=2,frameon=False)
    save(fig,8,'Technology')
def barplots():
    for n,(intent,key,y) in enumerate(zip(classes,['delay','delay','goodput','ber'],['End-to-end delay (ms)']*2+['Delivered goodput (Mbps)','Bit errors per tested bit']),9):
        fig,axes=panel(1,6.65,3.1);a=axes[0];fig.subplots_adjust(left=.125,top=.77,bottom=.15)
        z=overall[overall.intent==intent].pivot(index='scenario',columns='method',values=key).loc[scenes,M]
        mx=z.values.max()
        if key=='ber':
            a.set_yscale('symlog',linthresh=1e-6);a.set_ylim(0,mx*4.5)
            a.set_yticks([0,1e-6,1e-5,1e-4,1e-3],['0','$10^{-6}$','$10^{-5}$','$10^{-4}$','$10^{-3}$'])
        else:a.set_ylim(0,mx*1.23)
        for j,k in enumerate(M):
            x=np.arange(3)+(j-2)*.166
            a.bar(x,z[k],.15,color=C[j],label=code[k])
            for xx,v in zip(x,z[k]):
                label=(f'{v:.1e}'.replace('e-0','e-') if v else '0') if key=='ber' else f'{v:.1f}'
                a.annotate(label,(xx,v),xytext=(0,3+(j%2)*6 if key=='ber' else 3),textcoords='offset points',ha='center',size=6.8,weight='bold')
        a.set_xticks(range(3),['Low ($Q_{max}=20$)','Medium ($Q_{max}=40$)','High ($Q_{max}=50$)']);a.set_ylabel(y);a.set_title(intent,pad=5);a.grid(axis='y',ls=':')
        commonlegend(fig,M,C,1.01)
        save(fig,n,intent)
def sensitivity():
    weights=json.loads(Path('weights.json').read_text())
    for n,(intent,focus) in enumerate(zip(classes,['delay','delay','throughput','ber']),13):
        fig,axes=panel(1,4.95,3.25);a=axes[0];fig.subplots_adjust(top=.78,bottom=.17,left=.13)
        x=np.arange(7)*.15
        for prefix,name,c,m in zip(['WA','ML','WG'],['AHP only','ML only','Proposed Framework (gating stage)'],[C[0],C[3],C[4]],marks):
            y=[];sd=[]
            for j in range(7):
                tag=prefix+str(j) if prefix!='ML' else prefix
                tmp=byseed[(byseed.intent==intent)&(byseed.method==tag)].groupby('seed').ontime.mean()
                y.append(tmp.mean());sd.append(tmp.std())
            a.plot(x,y,label=name,marker=m,ms=3.5,color=c,lw=1.35)
            a.fill_between(x,np.array(y)-sd,np.array(y)+sd,color=c,alpha=.2)
        a.set_title(intent);a.axvline(weights[intent][focus],ls=':',color='#555555',label='Default weight')
        a.set_xticks(x,[f'{v:.2f}' for v in x]);a.set_ylabel('On-time delivery (%)');a.set_xlabel(('BER' if focus=='ber' else focus.title())+' weight')
        a.grid(ls=':');fig.legend(*a.get_legend_handles_labels(),frameon=False,loc='upper center',ncol=2)
        save(fig,n,intent+'_weight')
    fig,axs=panel(3,7.6,2.75);fig.subplots_adjust(left=.064,right=.991,wspace=.32)
    for ax,key,label in zip(axs,['ontime','optical_attempts','delay'],['On-time delivery (%)','VLC attempts (%)','Delay (ms)']):
        for i,c,mark,col in zip(classes,range(4),['o','s','^','D'],[C[4],C[0],C[1],C[3]]):
            t=overall[(overall.intent==i)&overall.method.str.startswith('TG')].sort_values('method')
            ax.semilogx([.01,.02,.04,.10,.20,.35,.50,.70,1.],t[key],color=col,marker=mark,ms=3,label=i,lw=1.1)
            ax.axvline([.02,.04,.35,.1][c],ls=':',lw=.7,c=col)
        ax.set_title(label);ax.set_xlabel('Blockage threshold');ax.grid(ls=':');ax.set_xticks([.01,.1,1],['0.01','0.1','1'])
    fig.legend(*axs[0].get_legend_handles_labels(),frameon=False,loc='upper center',ncol=4)
    save(fig,17,'Blockage')
def schematic():
    f,a=plt.subplots(figsize=(7.2,2.98));a.set_xlim(-.45,6.6);a.set_ylim(-.55,3.4);a.axis('off')
    a.axhspan(1.35,3.4,color='#e5f1fa');a.axhspan(-.55,1.35,color='#eef5eb')
    a.axhspan(.04,.86,color='#5b636e');a.axhline(.45,color='white',ls='--',lw=.7)
    coords={'V64':(6,.5),'U2':(3.7,2.61),'V90':(3.45,.37),'V79':(2.44,.67),'V89':(1.44,.31),'V85':(.26,.53)}
    z=schedule.query('id==41').set_index('method')
    assert z.loc['CB','path']==z.loc['CLGR','path']=='V64>U2>V85'
    for tag,offset,color in [('CB',.13,C[0]),('CLGR',-.13,C[1]),('PF',0,C[-1])]:
        ordered=z.loc[tag,'path'].split('>')
        for u,v,l in zip(ordered,ordered[1:],z.loc[tag,'links'].split('>')):
            a.add_patch(FancyArrowPatch(coords[u],coords[v],connectionstyle=f'arc3,rad={offset}',lw=2,linestyle='--' if l=='VLC' else '-',arrowstyle='-|>',mutation_scale=9,shrinkA=6,shrinkB=7,color=color,zorder=3))
    for node,(x,y) in coords.items():
        a.scatter(x,y,s=105,c=['#e6a345' if node=='U2' else '#5ab88b' if node=='V64' else '#b986cb' if node=='V85' else '#c9d9eb'],marker='s' if node=='U2' else 'o',ec='#18374d',zorder=4)
        a.text(x,3.03 if y>1 else 1.01 if node in ['V64','V79','V85'] else -.34,node,ha='center',weight='bold')
    a.text(-.25,3.04,'UAV relay',color='#34546a',size=8);a.text(6.36,-.36,'Schematic',ha='right',size=7)
    f.legend(handles=[Line2D([0],[0],color=c,lw=2,label=code[k]) for k,c in zip(H,hc)]+[Line2D([0],[0],color='k',ls='--',label='VLC')],loc='upper center',ncol=4,frameon=False)
    save(f,18,'Route')
def comparisons():
    fig,axs=panel(2,7.3,3.2);fig.subplots_adjust(top=.77)
    for a,key,label in zip(axs,['pdr','ontime'],['Packet delivery (%)','On-time delivery (%)']):
        t=summary(main[main.method.isin(H)],['method','scenario']).pivot(index='scenario',columns='method',values=key).loc[scenes,H]
        for j,k in enumerate(H):
            x=np.arange(3)+(j-1)*.24;a.bar(x,t[k],.222,color=hc[j])
            for xx,v in zip(x,t[k]):a.text(xx,v+1.5,f'{v:.1f}',ha='center',size=6.9)
        a.set_xticks(range(3),scenes);a.set_ylim(0,108);a.set_title(label);a.grid(axis='y',ls=':')
    commonlegend(fig,H,hc);save(fig,19,'Delivery')
    fig,axs=panel(2,7.35,3.5);fig.subplots_adjust(left=.21,wspace=.19,top=.82)
    order=['CB','CLGR','DPCI','PlusUniform','PlusSplit','NWRCA','Router']
    for i,(ax,key,lab) in enumerate(zip(axs,['pdr','delay'],['Packet delivery (%)','Delay (ms)'])):
        for j,band in enumerate(['0–125','125–250','>250']):
            t=summary(extra[extra.band==band],['method']).set_index('method').loc[order]
            ax.barh(np.arange(7)+(j-1)*.245,t[key],.23,color=[C[0],C[1],C[4]][j],label=band+' m')
        ax.set_yticks(range(7),[code[x] for x in order] if i==0 else ['']*7);ax.invert_yaxis();ax.set_title(lab);ax.grid(axis='x',ls=':')
    fig.legend(*axs[0].get_legend_handles_labels(),frameon=False,ncol=3,loc='upper center')
    save(fig,20,'RF')
if __name__=='__main__':
    flowplots();barplots();sensitivity();schematic();comparisons()
