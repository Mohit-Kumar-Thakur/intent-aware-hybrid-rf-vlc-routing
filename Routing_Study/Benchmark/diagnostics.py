from figures import *
from matplotlib.patches import FancyBboxPatch
# Selective intent prediction at a fixed margin.
fig,(a,b)=layout(2,2.92)
sweep=[]
for cutoff in np.arange(0,0.801,.01):
    chosen=(d.margin>=.045)&(d.similarity>=cutoff)
    sweep.append((cutoff,100*chosen.mean(),100*(d.nearest[chosen]==d.intent[chosen]).mean() if chosen.any() else np.nan))
sweep=pd.DataFrame(sweep,columns=['threshold','coverage','conditional'])
sweep.to_csv('sensitivity.csv',index=False)
a.plot(sweep.threshold,sweep.coverage,color=blue,lw=2,label='Coverage')
a.plot(sweep.threshold,sweep.conditional,color=teal,ls='--',lw=2,label='Correct if accepted')
a.axvline(.34,color=rust,ls=':',lw=1.3);a.text(.35,9,'0.34',color=rust)
a.set(xlim=(0,.8),ylim=(0,106),ylabel='Share (%)',xlabel='Minimum cosine similarity')
a.set_title('a   Deferral trade-off',loc='left');a.grid(color=gray,lw=.6);a.legend(loc='lower left',fontsize=7)
for group,c in zip(kinds,[blue,purple,teal]):
    ecdf(b,d[d.kind==group].similarity,c,group)
b.axvline(.34,color=rust,ls=':',lw=1.3);b.set_xlabel('Best cosine similarity');b.legend(loc='upper left',fontsize=7)
b.set_title('b   Score distribution',loc='left')
save(fig,'11_selectivity')
fig,ax=layout(1,2.85)
ax.set_xlim(-.6,7.6);ax.set_ylim(-.52,2.55);ax.axis('off')
def box(x,y,w,h,title,sub,color):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.02,rounding_size=0.06',ec=color,fc=color+'0C',lw=1))
    ax.text(x+w/2,y+h*.68,title,ha='center',va='center',fontsize=9.1,weight='bold',color=color)
    ax.text(x+w/2,y+h*.28,sub,ha='center',va='center',fontsize=8.25)
def arrow(x,y,u,v):
    ax.annotate('',(u,v),(x,y),arrowprops=dict(arrowstyle='-|>',color=slate,lw=1.1,shrinkA=2,shrinkB=2))
box(-.52,1.49,1.98,.84,'English request','Endpoints and service',blue)
box(1.96,1.49,2.8,.84,'MiniLM and rules','Class, relay and numeric limits',blue)
box(5.25,1.49,2.22,.84,'Review','Clarify or confirm',blue)
arrow(1.48,1.91,1.94,1.91);arrow(4.78,1.91,5.23,1.91);arrow(6.36,1.47,6.36,.93)
box(5.25,.02,2.22,.88,'Link filtering','MLP and optical mask',teal)
box(1.96,.02,2.8,.88,'Path search','AHP policy and bounded retry',teal)
box(-.52,.02,1.98,.88,'Route audit','Hops and limits',teal)
arrow(5.23,.46,4.78,.46);arrow(1.94,.46,1.48,.46)
ax.text(-.53,-.34,'Evaluation uses automatic confirmation, without manual corrections.',fontsize=8.4,color=slate)
save(fig,'12_workflow')
