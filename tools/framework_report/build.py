"""Build the formula and evaluation report from the recorded optimized experiments."""
from pathlib import Path
import csv
import os
from datetime import datetime, timezone
import gzip
import math
from collections import Counter
from statistics import median

import matplotlib as mpl
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit, ImageReader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'Routing_Study/Optimized/results'
PDF = ROOT / 'docs/framework-report.pdf'
REV = 'ccaedc3f1069b270fe30fc84175a360f385bf49d'
BASE = 'https://github.com/Mohit-Kumar-Thakur/intent-aware-hybrid-rf-vlc-routing/'
TREE = BASE + 'tree/' + REV + '/'
STUDY = TREE + 'Routing_Study/Optimized/'
APP = TREE + 'Manuscript_Router/'
EXPLORER = 'https://mohit-kumar-thakur.github.io/intent-aware-hybrid-rf-vlc-routing/optimized.html'
W, H, L, R = 595.28, 841.89, 40, 555.28
CONTENT = R - L
ink, muted, green, teal = '#122F47', '#415E70', '#00675D', '#007D71'
sand, mint, line, gray = '#FFF2E5', '#E6F5F0', '#CFDFE2', '#F2F6F8'
orange, purple, white = '#B74C1C', '#59468A', '#FFFFFF'
for code, font in [('B','DejaVuSans-Bold'),('N','DejaVuSans'),('T','DejaVuSerif')]:
    pdfmetrics.registerFont(TTFont(code, str(Path(mpl.get_data_path())/'fonts/ttf'/(font+'.ttf'))))
mpl.rcParams['mathtext.fontset'] = 'stix'
os.environ['SOURCE_DATE_EPOCH']=str(int(datetime(2027,1,1,tzinfo=timezone.utc).timestamp()))
c = canvas.Canvas(str(PDF), pagesize=(W, H), pageCompression=1, invariant=1)
c.setTitle('Intent-aware routing in hybrid RF/VLC networks | Technical report')
c.setAuthor('')
c.setSubject('Proposed Framework • Methods, formulas and packet simulation results')
c.setCreator('Routing study')

def read(file):
    path = OUT/file
    op = gzip.open if path.suffix == '.gz' else open
    with op(path, 'rt', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def index(file, *cols):
    rows = read(file)
    result = {tuple(r[k] for k in cols): r for r in rows}
    assert len(rows)==len(result)
    return result

S = index('summary.csv','track','method')
C = index('compliance.csv','track','method')
Lang = {r['method']:r for r in read('language_summary.csv')}
service = index('service.csv','track','method','scenario','intent')
paired = index('paired.csv','track','metric','comparator')
pools = index('optical_summary.csv','pools','method')
sweep = index('buffer_summary.csv','background','buffer','method')
def pct(a): return f'{float(a):.2f}'
def howmany(a): return f'{int(a):,}'
def timely(row): return int(row['rx'])-int(row['late'])
for (track,m),r in S.items():
    assert sum(int(r[k]) for k in ['rx','no_route','queue_drop','retry_drop']) == int(r['tx'])
    assert abs(100*timely(r)/int(r['tx']) - float(r['on_time'])) < 1e-7
    assert abs(float(r['delay_sum_ms'])/int(r['rx'])-float(r['delay'])) < 1e-7
for r in [*sweep.values(),*pools.values()]:
    assert abs(100*timely(r)/int(r['tx']) - float(r['on_time'])) < 1e-7
a, b, air = [S['Hybrid',m] for m in ('PF','deadline','air')]
assert timely(b)-timely(a)==342731 and timely(b)-timely(air)==654
assert [Lang[m]['completed'] for m in ['original','optimized']]==['315','367']
cases = [r for r in read('language.csv') if r['prompt']=='0-15-3']
assert len(cases)==2 and cases[1]['path']=='V88>V66>U2>V2'
jobs = read('language.csv.gz')
def example(r):
    group = [row for row in jobs if row['job']==r['job']]
    assert len(group)==20
    total = lambda k: sum(float(z[k]) for z in group)
    assert total('tx')==5000
    return [r['tokens'],str(len(r['links'].split('>'))),howmany(total('rx')),
            howmany(total('rx')-total('late')),pct(total('delay_sum_ms')/total('rx'))]
illustration = [example(r) for r in cases]
assert illustration[1]==['7','3','5,000','5,000','2.54']
with (ROOT/'Manuscript_Router/data/low_congestion_dataset.csv').open(encoding='utf-8-sig') as f:
    edges = {(r['src_id'],r['dst_id'],r['link_type']):r for r in csv.DictReader(f)}
route = [('V88','V66','VLC'),('V66','U2','RF'),('U2','V2','RF')]
links=[]
for u,v,k in route:
    z=edges[u,v,k]
    cap,ber,out,delay,qu,buf = [float(z[s]) for s in
        ('capacity_mbps','ber','outage_prob','latency_ms','queue','qmax')]
    q=1-(1-out)*(1-ber)**8000
    at=(8/cap+.05)*(1+q+q*q)
    links.append((u+' → '+v,k,cap,delay,cap*(1-min(.9,qu/buf)),out,q,at))
ar = sum(x[-1] for x in links if x[1]=='RF')
av = links[0][-1]
def price(w): return w/max(.08,1-(.10+w/4))+80*max(0,.10+w/4-.92)
J = price(ar)+price(av)+10*sum(x[-2]**3 for x in links)
assert abs(J-5.88583322)<1e-6 and pct(math.prod(1-x[5] for x in links)*100)=='94.57'
assert pct(sum(x[3] for x in links))=='5.20' and pct(min(x[4] for x in links))=='3.70'

# The narrative is specific to this archived experiment. Guard against accidental reuse.
assert [int(a[k])-int(b[k]) for k in ['late','queue_drop','no_route','retry_drop']]==[225779,66530,50000,422]
assert [pct(S['RF',m]['on_time']) for m in ('Router','deadline','DPCI','defaultRF')]==['56.19','58.05','77.54','74.13']
assert [pct(S['Requests',m]['on_time']) for m in ('original','optimized')]==['68.23','91.31']
assert [pct(S['Recovery',m]['first_pct']) for m in ('adaptive','replan')]==['99.06','84.49']
failures=[r for r in read('failures.csv') if r['method']=='adaptive']
assert Counter(r['action'] for r in failures)=={'standby':467,'interface':2}
assert pct(median(float(r['standby_ms']) for r in failures))=='38.44'
assert [round(float(paired['Hybrid','on_time','air'][k]),3) for k in ('macro_gap_pp','lo','hi')]==[.008,-.035,.05]
assert [round(float(paired['Hybrid','on_time','PF'][k]),2) for k in ('macro_gap_pp','lo','hi')]==[12.82,7.59,18.74]
assert [Lang[m]['tokens'] for m in ('original','optimized')]==['6628','880']
assert [pct(Lang[m]['route_p50']) for m in ('original','optimized')]==['489.77','43.48']

def width(s,size,font='N'):
    return pdfmetrics.stringWidth(str(s),font,size)
def rect(x,y,w,h,color,r=0):
    c.setFillColor(HexColor(color))
    c.roundRect(x,H-y-h,w,h,r,fill=1,stroke=0)
def rule(x,y,x2,y2,color=line,w=.7):
    c.setLineWidth(w); c.setStrokeColor(HexColor(color))
    c.line(x,H-y,x2,H-y2)
def txt(x,y,s,size=10,font='N',color=ink,align='left',limit=None):
    s=str(s)
    actual=width(s,size,font)
    if limit and actual>limit+.4: print('WIDTH',pn,round(actual,1),round(limit,1),s)
    x-=actual*{'left':0,'right':1,'center':.5}[align]
    c.setFillColor(HexColor(color));c.setFont(font,size)
    c.drawString(x,H-y-size,s)
def para(y,s,x=L,w=CONTENT,size=10.4,lead=15.2,color=ink,font='N',end=None):
    for part in simpleSplit(s,font,size,w):
        txt(x,y,part,size,font,color,limit=w)
        y+=lead
    if end and y>end+.5: print('HEIGHT',pn,round(y,1),end,s[:32])
    return y
def url(x,y,label,target,size=9,align='left',color=green):
    txt(x,y,label,size,'B',color,align)
    dx=width(label,size,'B')
    if align=='right':x-=dx
    if target.startswith(TREE) and not target.endswith('/'):
        target=target.replace('/tree/','/blob/',1)
    c.linkURL(target,(x,H-y-size-3,x+dx,H-y+2),relative=0,thickness=0)
def heading(y,label):
    txt(L,y,label,13.3,'B',limit=CONTENT)
def page(n,tag,title,subtitle,src,href=STUDY):
    global pn
    pn=n
    if n>1:c.showPage()
    c.bookmarkPage(f'p{n}');c.addOutlineEntry(title,f'p{n}',0)
    rect(L,28,14,4,teal)
    txt(L+22,24,'PROPOSED FRAMEWORK     /     '+tag.upper(),8.2,'B',green)
    txt(R,24,'01 JAN 2027',8.2,'B',muted,'right')
    rule(L,46,R,46)
    txt(L,62,title,22,'B',limit=CONTENT)
    para(97,subtitle,size=10.6,lead=15.2,color=muted,end=145)
    rule(L,796,R,796)
    url(L,806,src+'  ↗',href,8.1)
    txt(R,805,f'{n:02}   /   13',8.7,'B',muted,'right')
def note(y,title,body,h=72,accent=False):
    col=orange if accent else green
    rect(L,y,CONTENT,h,sand if accent else mint,5);rect(L,y,3,h,col)
    txt(L+13,y+9,title,10,'B',col,limit=CONTENT-25)
    para(y+26,body,L+13,CONTENT-27,9.5,13.6,ink,end=y+h-3)
def table(y,headers,rows,widths,hh=23,fs=9,hi=(),left=(0,),sub=()):
    assert len(headers)==len(widths) and abs(sum(widths)-515)<1.0
    for j,row in enumerate([headers]+rows):
        assert len(row)==len(widths)
        sel=j-1 in hi
        rect(L,y,CONTENT,hh,ink if not j else mint if sel else sand if j-1 in sub else gray if j%2==0 else white)
        x=L
        for i,(val,w) in enumerate(zip(row,widths)):
            txt(x+7 if i in left else x+w-7,y+(hh-fs)/2-1,val,fs if j else fs-.4,
                'B' if sel or not j else 'N',white if not j else green if sel else ink,
                'left' if i in left else 'right',w-13)
            x+=w
        y+=hh
    rule(L,y,R,y)
    return y

def formula(y,expr,height=41,sz=15.3):
    # Draw mathematics as resolution-independent outlines using STIX.
    t=TextPath((0,0),'$'+expr+'$',size=sz,usetex=False)
    box=t.get_extents()
    f=min(1,(CONTENT-26)/box.width,(height-8)/box.height)
    rect(L,y,CONTENT,height,gray,4)
    c.saveState()
    c.translate(L+(CONTENT-f*box.width)/2-box.x0*f,H-y-height/2-(box.y0+box.height/2)*f)
    c.scale(f,f)
    p=c.beginPath()
    for v,k in t.iter_segments(curves=True,simplify=False):
        if k==MPath.MOVETO:p.moveTo(*v); last=v
        elif k==MPath.LINETO:p.lineTo(*v); last=v
        elif k==MPath.CURVE3:
            x0,y0=last;u,h,x1,y1=v
            p.curveTo((x0+2*u)/3,(y0+2*h)/3,(x1+2*u)/3,(y1+2*h)/3,x1,y1)
            last=x1,y1
        elif k==MPath.CURVE4:p.curveTo(*v); last=v[4:]
        elif k==MPath.CLOSEPOLY:p.close()
    c.setFillColor(HexColor(ink));c.drawPath(p,fill=1,stroke=0,fillMode=1)
    c.restoreState()
def screenshot(y,name,maxh):
    img=ImageReader(str(HERE/(name+'.png')))
    w,h=img.getSize(); ratio=min((CONTENT-2)/w,maxh/h)
    w,h=w*ratio,h*ratio
    rect((W-w)/2-1,y-1,w+2,h+2,line)
    c.drawImage(img,(W-w)/2,H-y-h,w,h)
    return y+h
def key(y,keys,x=L):
    for label,col in keys:
        rect(x,y+3,9,6,col,1)
        txt(x+14,y,label,8.5,'B',muted)
        x+=width(label,8.5,'B')+34
def bars(y,rows,left=153,d=48):
    w=CONTENT-left-53
    for j,(text,pr,now) in enumerate(rows):
        top=y+j*d
        txt(L,top+6,text,9.6,'B',ink,limit=left-8)
        for i,(value,col) in enumerate([(pr,orange),(now,teal)]):
            rect(L+left,top+i*14,w,8,'#E9EFF1',2)
            rect(L+left,top+i*14,w*value/100,8,col,2)
            txt(R,top+i*14-2,f'{value:.2f}%',8.6,'B',col,'right')

# 1 • Executive summary
page(1,'Technical report','Intent-aware hybrid RF/VLC routing',
     'A natural-language controller for vehicles and unmanned aerial vehicles (UAVs). The system combines radio frequency (RF) and visible light communication (VLC) links.',
     'Explore the recorded experiments',EXPLORER)
rect(L,148,CONTENT,114,ink,7)
txt(L+17,162,'342,731 more packets arrived on time',19.4,'B',white)
para(197,'On the same hybrid workload, the proposed policy delivered 3,514,060 of 3.6 million packets by their deadline. The previous framework delivered 3,171,329. Fewer late arrivals account for about two thirds of the gain.',L+17,CONTENT-34,10.1,15,white,end=257)
heading(286,'What changed in the experiments')
key(313,[('Previous framework',orange),('Proposed framework',teal)])
bars(340,[('First correct route',float(Lang['original']['completed'])/4,float(Lang['optimized']['completed'])/4),('On time from prompts',float(S['Requests','original']['on_time']),float(S['Requests','optimized']['on_time'])),
          ('On time, hybrid',float(a['on_time']),float(b['on_time'])),
          ('On time, RF only',float(S['RF','Router']['on_time']),float(S['RF','deadline']['on_time']))],146,41)
para(506,'Each pair uses the same workload. The first row counts 400 requests. The next three count 3.00, 3.60 and 6.75 million offered packets per policy, respectively. The bars use a common 0–100% scale.',size=9.2,lead=13.4,color=muted,end=553)
heading(566,'What the results support')
para(591,'The new interpreter used 86.72% fewer online input tokens. Median warm route computation fell from 489.77 to 43.48 ms. Those savings help set up a flow, but even the new median exceeds the 10 ms Safety deadline. Forwarding state must be ready before urgent traffic starts.',end=660)
note(670,'Recommendation for the next study',
     'Retain the selective interpreter and verified path checks. Test the simpler minimum-airtime policy alongside the proposed score under mobility. They were nearly tied on the hybrid graph, and a geographic method led on RF alone.',85)
txt(L,772,'Methods and example   02–07      •      Simulation results   08–12      •      Conclusions   13',8.7,'B',muted)

# 2 • Control flow
page(2,'System design','How a request becomes a route',
     'Rules and MiniLM identify the requested service. A separate search chooses the links, and a final check enforces the request before the interface returns a route.',
     'Source code for the controller',APP)
def arrow(x,y,xx,yy):
    rule(x,y,xx,yy,muted,1.15)
    angle=math.atan2(yy-y,xx-x)
    for sign in [-1,1]:
        rule(xx,yy,xx-5*math.cos(angle+sign*.56),yy-5*math.sin(angle+sign*.56),muted,1.15)
def step(x,y,w,t,s,fill=mint):
    rect(x,y,w,60,fill,5)
    txt(x+11,y+8,t,10.4,'B',green if fill==mint else ink,limit=w-20)
    para(y+25,s,x+11,w-21,8.8,12,ink,end=y+58)
step(40,148,242,'1   Read the full request','Keep endpoints, relay, media, congestion, quantities and strict inequalities.',gray)
step(313,148,242,'2   Check the service wording','Use a single clear service or keyword directly. Ask about conflicting instructions.',gray)
arrow(283,178,311,178)
step(313,243,242,'3   Use MiniLM when needed','Compare an indirect phrase with 16 examples per class. Defer weak or conflicting matches.')
step(40,243,242,'4   Review the structured request','Confirm class, endpoints, relay and limits. A missing field can be corrected before search.')
arrow(434,208,434,241);txt(442,218,'Indirect',8.2,'B',muted)
arrow(312,273,284,273)
rule(356,208,356,224,muted,1.15);rule(356,224,161,224,muted,1.15);arrow(161,224,161,241)
txt(201,211,'Direct service',8.3,'B',muted)
step(40,325,242,'5   Screen RF and VLC links','Apply the service-specific neural gate, optical blockage rule and requested restrictions.',gray)
step(313,325,242,'6   Search eligible paths','Account for retries and shared radio demand. Exclude loops and honor the required UAV.',gray)
arrow(161,303,161,323);arrow(282,355,311,355)
step(313,407,242,'7   Verify the entire path','Check delay, rate, bit errors and reliability. Report an unresolved search if capped.')
step(40,407,242,'8   Return route and metrics','Show every hop and interface. The displayed values describe the planning model.')
arrow(434,385,434,405);arrow(313,437,284,437)
heading(491,'How this differs from the previous framework')
table(518,['Decision','Previous implementation','Proposed framework'],[
 ['Service','Encode each valid request','Skip clear cases, encode the rest'],
 ['Path choice','Weighted AHP link utilities','Cost of service on shared resources'],
 ['Computation','Rebuild route-specific graphs','Reuse graph and lower bounds'],
 ['Optical failure','Search for another route','Also test prepared and local repairs']
 ],[108,190,217],24,8.85,left=(0,1,2))
para(655,'AHP means analytic hierarchy process. The previous mode remains available for comparison. Both versions use the same reconstructed link classifiers. The original serialized weights were unavailable.',size=9.7,lead=14,end=703)
note(711,'Where the experiments start','The app can reroute after one selected optical blockage. Timed standby recovery and packet delivery are evaluated separately in the simulator.',66)

# 3 • Interface
page(3,'Worked example','A request that requires a UAV relay',
     'Case 0-15-3 asks for a warning from V88 to V2 through UAV U2. The service is implied by the event. The request specifies low traffic and at least 90% delivery.',
     'Public benchmark prompts',TREE+'Routing_Study/Benchmark/prompts.csv')
txt(L,141,'A    REQUEST AND INTERPRETATION',8.7,'B',green)
screenshot(161,'request',276)
txt(L,451,'B    RETURNED ROUTE AND LINK CHECKS',8.7,'B',green)
screenshot(471,'route',275)
para(759,'Live local interface, Optimized mode. The timings describe this single warm run. Page 5 compares its planning values with recorded packet outcomes.',size=8.9,lead=12.6,color=muted,end=792)

# 4 • Natural language
page(4,'Interpretation and timing','When does MiniLM need to run?',
     'A local all-MiniLM-L6-v2 sentence encoder handles indirect descriptions. Its 384-value embedding represents short text without generating a route or sending requests to a remote service.',
     'Interpreter and acceptance rules',APP+'selective.py')
heading(151,'The service score combines one close match with local agreement')
formula(179,r's_{ij}=\hat{u}^{\mathsf{T}}\,\hat{v}_{ij},\qquad z_i=0.75\,s_{i1}+0.25\,\frac{s_{i1}+s_{i2}+s_{i3}}{3}',50,16)
para(240,'The unit vectors represent the service phrase and stored examples. For each class i, sort cosine similarities from highest to lowest. The closest example carries the most weight. Averaging the top three reduces reliance on a single accidental match.',end=308)
para(312,'Accept the highest score only if its nearest similarity is at least 0.33 and it leads the runner-up by at least 0.025. These thresholds were chosen during development. They do not represent probabilities.',size=10.1,lead=14.8,end=372)
lo,hi=Lang['original'],Lang['optimized']
trows=[]
for label,k,mode in [('All fields correct, of 400','exact','n'),('Correct first route, of 400','completed','n'),
   ('Encoder calls','calls','n'),('Online input wordpieces','tokens','n'),
   ('Median interpretation (ms)','parse_p50','t'),('Median route execution (ms)','route_p50','t'),
   ('95th percentile route time (ms)','route_p95','t')]:
    fmt=howmany if mode=='n' else lambda x:f'{float(x):,.2f}'
    trows.append([label,fmt(lo[k]),fmt(hi[k])])
table(380,['Valid-request benchmark','Previous','Proposed'],trows,[296,108,111],22,9.4,hi=(1,3,5))
para(570,'Clear cues resolved 240 requests. MiniLM ran on 152, including 16 later deferred. Eight deferred requests needed no encoder. On indirect wording, completion rose from 83 to 134 of 160. Of 400 valid requests, 24 were deferred and nine more reached the search limit. Separately, the new app deferred all 50 vague cases. The earlier app routed 25 as emergencies.',size=9.5,lead=13.4,end=651)
para(651,'Token saving = 100 × (1 − 880 / 6,628) = 86.72%. Counts exclude loading and reference encoding. Warm route times use 48 matched plans, three passes each, on a shared Ryzen 5 5600H CPU. They exclude interpretation and human review.',size=9.1,lead=13.2,color=muted,end=708)
note(713,'What 91.75% means','367 of 400 constructed requests produced the correct verified first route. Resampling the 100 wording families gives 86.5–96.0%. Independent writers are still needed.',66,True)


# 5 • Constraints
page(5,'Path verification','Which routes can the app accept?',
     'Each service has a delay ceiling, minimum rate, maximum bit error rate (BER) and optical blockage limit. Explicitly tighter user requirements take precedence.',
     'Link gates and service parameters',APP+'paper.py')
table(146,['Service','Delay','Min. rate','Max. BER','VLC blockage'],
    [['Safety','10 ms','1 Mb/s','0.000001','2%'],['Emergency','20 ms','1 Mb/s','0.00001','4%'],
     ['Telemetry','100 ms','1 Mb/s','0.0001','10%'],['Infotainment','200 ms','5 Mb/s','0.001','35%']],
     [130,84,92,93,116],21,9.2,hi=(0,))
para(266,'A multilayer perceptron (MLP) with hidden layers of 128 and 64 units screens each link using distance, queues, signal quality and other features. The service and load select the model. A link needs a score of at least 0.5. The separate blockage threshold rejects unreliable optical choices even when their MLP score is high.',size=10,lead=14,end=334)
heading(337,'From candidate links to end-to-end requirements')
formula(364,r'T(P)=\sum_{e\in P}t_e,\qquad R(P)=\min_{e\in P}\left\{C_e\left[1-\min(0.9,Q_e/B_e)\right]\right\}',45,16)
para(420,'For path P, stored hop delays t add because a packet traverses the hops in sequence. Rate is limited by the slowest link after adjusting capacity C for queue occupancy Q divided by buffer size B. The 0.9 cap limits this planning adjustment.',size=9.9,lead=14,end=474)
formula(482,r'E(P)=1-\prod_{e\in P}(1-b_e),\qquad A(P)=\prod_{e\in P}(1-o_e)',43,16)
para(535,'With independent per-link bit error b and outage o, multiplying survival probabilities captures risk along a chain. The app checks E against the BER limit and A against any delivery floor. It also enforces strict inequalities, the required waypoint, media, hop limit and absence of loops.',size=9.8,lead=14,end=602)
heading(609,'The same request under two routing policies')
table(635,['Case 0-15-3','Tokens','Hops','Delivered','On time','Delay (ms)'],
    [[k]+r for k,r in zip(['Previous','Proposed'],illustration)],
    [110,67,55,97,90,96],21,9.2,hi=(1,))
para(709,'The app predicted 5.20 ms, a 3.70 Mb/s bottleneck and 94.57% outage survival. The simulator delivered all 5,000 packets on time over 20 seeds, with a 2.54 ms mean. The app uses stored delays for a 12,000-bit frame. The packet engine models 8,000 bits, queues and retries. This one example cannot establish a delivery guarantee.',size=9.4,lead=13.2,end=786)

# 6 • Objective
page(6,'Path selection','How the router prices shared airtime',
     'Two radio hops on the same path compete for one channel. Scoring the hops independently can underestimate that demand. The proposed policy first groups airtime by the resource that must provide it.',
     'Airtime, search and verification code',APP+'adaptive.py')
heading(154,'1    Account for errors and retries')
formula(180,r'q_e=1-(1-o_e)(1-b_e)^{8000},\qquad a_e=\left(\frac{8}{C_e}+0.05\right)(1+q_e+q_e^2)',49,16)
para(240,'A frame fails with probability q if the link is down or any bit is corrupted. With at most three independent attempts, the second is needed with probability q and the third with probability q². Multiplying by the service time per attempt gives expected airtime a in ms. Capacity C is in Mb/s. The 0.05 ms term is fixed overhead.',size=9.9,lead=14.1,end=313)
heading(319,'2    Group transmissions that must wait for one another')
formula(345,r'w_r=\sum_{e:g(e)=r}a_e,\qquad x_r=\rho+\frac{w_r}{\Delta},\qquad [z]_+=\max(0,z)',46)
para(401,'All radio hops share one resource. In the default simulation each optical transmitter has its own queue. The utilization estimate x adds background load ρ to the fraction of each packet interval Δ spent serving this flow. Δ is 4 ms for three services and 1.333 ms for video.',size=9.8,lead=14,end=462)
heading(468,'3    Penalize near-saturation and exhausted retries')
formula(494,r'F(w_r)=\frac{w_r}{\max(0.08,1-x_r)}+20\Delta[x_r-0.92]_+,\quad J(P)=\sum_r F(w_r)+D\sum_e q_e^3',51,15.6)
para(555,'Higher utilization leaves less spare time. The denominator stops shrinking at 0.08, and a further penalty starts at 92% utilization. The deadline D scales the residual three-attempt loss term. These constants are heuristic. Lower J ranks eligible paths ahead of more expensive ones. It does not predict delay.',size=9.7,lead=13.8,end=622)
table(626,['Example hop','Link','Capacity (Mb/s)','Failure per try','Airtime (ms)'],
    [[u,k,pct(cap),f'{q*100:.2f}%',f'{at:.3f}'] for u,k,cap,dt,adj,out,q,at in links],
    [119,64,119,107,106],19,8.9,left=(0,1))
para(714,f'For the Safety example, the RF hops use {ar:.3f} ms together. At 10% background load their combined utilization reaches {100*(.1+ar/4):.2f}%. The optical hop uses {av:.3f} ms separately. The resulting score is {J:.3f}. The simpler control ranks by total airtime alone, {ar+av:.3f} ms here.',size=9.6,lead=13.7,end=784)


# Numerical example and search behavior
page(7,'Calculation walkthrough','Why two radio hops cost more together',
     'Follow the route on page 3. The first hop uses an optical link. The last two use the same radio channel. All inputs below come from the low-load link table.',
     'Low-load link inputs',APP+'data/low_congestion_dataset.csv')
heading(146,'A    Check the path before comparing scores')
formula(173,r'A(P)=1(1-0.022199)(1-0.032871)=0.94566,\quad R(P)=8.22\left(1-\frac{11}{20}\right)=3.699')
para(225,'Every hop must carry the same stream. The last hop has 11 of 20 buffer positions occupied and sets the rate limit. Both the 90% survival floor and 1 Mb/s minimum pass. The three stored delays sum to 5.205 ms, within the 10 ms Safety limit.',size=9.9,lead=14.2,end=282)
heading(289,'B    Account for the two radio transmissions')
formula(316,r'w_{\mathrm{RF}}=1.046455+1.057976=2.104431,\qquad x_{\mathrm{RF}}=0.10+\frac{2.104431}{4}=0.6261',45,15.8)
para(374,'The traffic source generates one packet every 4 ms. The two radio hops consume about 52.61% of that interval before background traffic. Counting them separately would understate how much of the channel they occupy together.',size=9.9,lead=14.2,end=425)
formula(433,r'F(w_{\mathrm{RF}})\approx 5.62845,\quad F(w_{\mathrm{VLC}})\approx 0.25692,\quad 10\sum_e q_e^3\approx 0.00046',43,15.3)
sep=sum(price(x[7]) for x in links if x[1]=='RF')
para(487,f'If the two radio hops had independent queues, their separate prices would total {sep:.3f}. Grouping them gives {price(ar):.3f}. Adding the optical and retry terms gives J = {J:.3f}. This score compares candidate paths. The packet engine measured 2.54 ms mean delay for the selected path.',size=9.9,lead=14.2,end=547)
heading(555,'C    What changed in the search?')
formula(582,r'U_e=\sum_{j=1}^{6}\alpha_j\,h_{ej},\quad c_e^{\mathrm{AHP}}=1-U_e,\qquad \Delta J_e=F(w+a_e)-F(w)+Dq_e^3',45,15.5)
para(639,'The previous policy weights six normalized criteria h using AHP weights α. They cover delay, rate, bit error, outage, blockage and geographic progress. The proposed search charges each new hop for the increase in its resource price. For an unused resource, w starts at zero. AHP utility is still displayed for comparison.',size=9.7,lead=13.6,end=703)
note(710,'Why the search can finish earlier',
     'The controller reuses graph indexes and lower bounds to skip unworkable paths. It caps search effort and can retry with minimum airtime while preserving hard constraints. A capped search cannot certify a global optimum.',71)

# 7 • Test conditions
page(8,'Experimental design','How performance was measured',
     'All comparisons below use recorded discrete-event simulation outcomes. The same case and seed identify matching traffic conditions. Controller times are separate measurements on the host CPU.',
     'Packet event engine',TREE+'Routing_Study/PacketStudy/sim.cpp')
heading(148,'Workloads and denominators')
table(174,['Workload','Cases','Packets per policy','What changes'],
    [['Hybrid','480','3,600,000','40 pairs × 4 services × 3 loads'],
     ['Vehicles, RF only','900','6,750,000','75 pairs × 4 services × 3 loads'],
     ['From English requests','400','3,000,000','Interpretation and route selection'],
     ['Optical failure','469','3,515,000','First optical link blocked']],
    [128,55,125,207],22,8.9,left=(0,3))
para(296,'One fixed topology contains 100 vehicles and three UAVs. Each run injects one foreground flow for one second, then drains the queues. Each case has 20 seeds. Video sends 750 packets per second and other services send 250. Poisson background traffic occupies 10%, 35% or 60% of each active resource on average.',size=9.9,lead=14.1,end=365)
heading(375,'Why count late packets separately?')
formula(400,r'\mathrm{PDR}=100\,\frac{N_R}{N},\qquad \mathrm{On\ time}=100\,\frac{N_R-N_L}{N},\qquad \bar{d}=\frac{\sum_{j\in R}(t_j^{\mathrm{rx}}-t_j^{\mathrm{gen}})}{N_R}',51,15.8)
para(461,'N counts all offered packets, including those without a path. Subscripts R and L denote receipts and late receipts. Packet delivery ratio (PDR) credits late arrivals. On-time delivery excludes them. Mean delay uses receipts only, so drops must be shown alongside it.',size=9.8,lead=14,end=523)
formula(531,r'G=\frac{8000\,N_W}{10^6\,T_{\mathrm{obs}}},\qquad \mathrm{Macro\ on\ time}=\frac{1}{12}\sum_{i=1}^4\sum_{\ell=1}^3 \mathrm{On\ time}_{i,\ell}',48,15.6)
para(590,'Goodput G divides useful payload bits received during the injection windows by the windows’ combined duration, then converts to Mb/s. The pooled on-time fraction gives video half the weight. The macro average gives each service and load combination equal weight.',size=9.8,lead=14,end=653)
note(662,'How uncertainty was assessed',
     'The analysis resampled endpoint pairs 5,000 times, keeping their loads, services and seeds together. Prompt intervals resampled families of related wording. The resulting 95% intervals describe this workload. Repeated random seeds cannot substitute for independent roads, flights or authors.',95)
para(766,'All 5,341 distinct historical jobs in the main rerun reproduced the archived packet counters.',size=8.8,lead=12,color=muted,end=791)

# 8 • Hybrid comparison
names={'PF':'Previous gated AHP','Router':'Previous gated AHP','deadline':'Proposed framework',
       'air':'Minimum airtime','hops':'Minimum hops','focus':'Constrained AHP, 0.90',
       'CB':'GPSR-CB','CLGR':'CLGR (AHP–TOPSIS)','AHP':'AHP only','ML':'MLP only',
       'WA6':'AHP sweep, ungated','WG6':'AHP sweep, gated','task':'Service-specific cost',
       'bottleneck':'Queue bottleneck','directionQ':'Directional value updates',
       'NWRCA':'NWRCA*','DPCI':'DPCI-GPSR','PlusUniform':'VANET-GPSR+ uniform',
       'PlusSplit':'VANET-GPSR+ split','defaultRF':'Proposed, no default floor'}
def compare(t,methods):
    assert len(methods)==len([k for k in S if k[0]==t])
    rows=[]
    for m in methods:
        row=S[t,m]
        end=pct(row['macro_on_time']) if t=='Hybrid' else C[t,m]['floor_pass']
        rows.append([names[m]]+[pct(row[v]) for v in ['pdr','on_time','delay','goodput']]+[end])
    return rows
page(9,'Hybrid comparison','Why hybrid delivery improved',
     'The proposed policy delivered 97.61% of packets by deadline, up from 88.09%. This comparison supplies the correct service to every method so that differences reflect routing.',
     'All measured outcomes by policy',STUDY+'results/summary.csv')
hy='PF deadline air hops focus CB CLGR AHP ML WA6 WG6 task bottleneck directionQ'.split()
table(143,['Hybrid policy','PDR (%)','On time (%)','Delay (ms)','G (Mb/s)','Macro (%)'],
      compare('Hybrid',hy),[165,64,76,74,67,69],18.7,8.7,hi=(1,),sub=(2,))
para(433,'G denotes goodput. Macro is the unweighted mean of 12 on-time percentages. GPSR-CB and CLGR are local forwarding adaptations. The final three rows are mechanism controls. The two AHP sweeps use an exploratory focal weight of 0.90.',size=9,lead=12.8,color=muted,end=476)
heading(485,'Where the 342,731 extra on-time receipts came from')
changes=[('Late arrivals','late'),('Full queues','queue_drop'),('No selected route','no_route'),('Retry limit','retry_drop')]
diff=[int(a[k])-int(b[k]) for label,k in changes]
assert sum(diff)==timely(b)-timely(a)
for j,((label,k),v) in enumerate(zip(changes,diff)):
    y=514+j*22
    txt(L,y,label,9.4,'B')
    rect(160,y+3,294,8,gray,2); rect(160,y+3,294*v/max(diff),8,teal)
    txt(R,y-1,f'{v:,} fewer',9.3,'B',green,'right')
para(611,'Radio attempts fell from 2.77 million to 0.24 million. Optical attempts rose from 8.98 million to 11.53 million. More traffic could use separate optical queues. The gain is consistent with less contention on the shared radio, even though total attempts increased.',size=9.9,lead=14.1,end=675)
note(683,'Does the extra scoring complexity pay off?',
     'The macro gain over the previous policy was 12.82 percentage points (95% interval 7.59 to 18.74). Against minimum airtime, it was 0.008 points (−0.035 to 0.050). Only 654 extra packets arrived on time. This workload does not establish an advantage over the simpler control.',92,True)


# 9 • Sensitivity
page(10,'Load and contention','When queue capacity changes the result',
     'The main scenarios change both background traffic and buffer size. Two additional experiments keep the chosen routes fixed and change the conditions under which packets are served.',
     'Buffer-size experiment',STUDY+'results/buffer_summary.csv')
heading(145,'At high load, urgent traffic gained the most')
key(173,[('Previous framework',orange),('Proposed framework',teal)])
svc=['Safety','Emergency','Telemetry','Infotainment']
bars(202,[(s,*(float(service['Hybrid',m,'High',s]['on_time']) for m in ['PF','deadline'])) for s in svc],130,36)
para(350,'On-time delivery at 60% background load. Safety improved by 39.02 percentage points. The Emergency value rounds to 100.00% because one of 200,000 packets arrived late. The model permits aligned optical links with zero outage once they pass the gate.',size=9.4,lead=13.4,color=muted,end=410)
heading(414,'A larger buffer can trade drops for missed deadlines')
para(440,'The study crossed three background loads with capacities of 20, 40 and 50 frames. At 60% load, expanding the previous buffer from 20 to 50 prevented 5,185 queue drops. It also added 29,252 late arrivals. Admitting more traffic increased waiting time.',size=9.8,lead=14,end=495)
r9=[]
for m in ['PF','deadline']:
    for size in ['20','50']:
        r=sweep['60',size,m]
        r9.append([names[m],size,howmany(r['queue_drop']),howmany(r['late']),pct(r['pdr']),pct(r['on_time'])])
table(500,['Policy','Frames','Queue drops','Late','PDR (%)','On time (%)'],r9,
    [141,64,90,66,72,82],19.2,8.9,hi=(3,))
heading(613,'What if optical transmitters also share a queue?')
table(642,['On-time delivery (%)','103 queues','8 queues','2 queues','1 queue'],
    [[names[m]]+[pct(pools[k,m]['on_time']) for k in ('103','8','2','1')] for m in ('PF','deadline','air')],
    [153,97,90,89,86],19.5,9,hi=(1,))
para(733,'Minimum airtime leads when only one or two optical queues remain. Pooling changes both the number of independent queues and the background traffic sources. This tests queue sharing. Physical optical interference is outside the model.',size=9.3,lead=13.3,end=783)

# 10 • RF
page(11,'Vehicle-only comparison','DPCI-GPSR leads on RF-only delivery',
     'With optical links removed, every transmission uses the same radio queue. DPCI-GPSR delivered 77.54% of packets by deadline, compared with 58.05% for the proposed policy.',
     'Audit of returned paths and service limits',STUDY+'results/compliance.csv')
rf='Router deadline air hops focus NWRCA DPCI PlusUniform PlusSplit CB CLGR defaultRF task bottleneck directionQ'.split()
table(147,['Vehicle RF policy','PDR (%)','On time (%)','Delay (ms)','G (Mb/s)','Pass / 900'],
    compare('RF',rf),[168,62,73,74,66,72],18.8,8.6,hi=(1,),sub=(6,))
para(460,'Pass counts paths that met the service limits and the 90% modeled delivery floor. Geographic methods were audited afterward. They did not have to enforce the floor during selection. All results use a common vehicle graph with RF hops limited to 250 m.',size=9.4,lead=13.6,color=muted,end=513)
heading(520,'Fewer transmissions left more room for other packets')
para(546,'The DPCI-GPSR adaptation used 9.00 million radio attempts and lost 1.01 million packets to full queues. The proposed policy used 11.14 million attempts and lost 1.86 million to queues. DPCI-GPSR exhausted more retries, but its shorter paths reduced queue losses enough to offset that cost.',size=9.95,lead=14.3,end=614)
para(620,'Removing only the optional 90% floor raised proposed on-time delivery to 74.13%. Only 349 paths then met the original floor. The trade-off is real. User-specified minimums remain binding in the interface.',size=9.95,lead=14.3,end=685)
note(692,'Why there is no universal winner',
    'Every RF path uses a single server, so pricing total RF airtime more steeply often preserves the same ranking. The proposed search and minimum airtime selected identical paths in all 900 cases. The floor and hop count matter more in this workload.',86,True)

# 11 • Recovery
page(12,'Failure recovery','A standby helps the first packet most',
     'In 469 hybrid cases the selected path contained an optical hop. The simulator removed the first such hop before sending traffic. Packets waiting for a route accumulated delay from generation.',
     'Recovery controller and budget',APP+'recovery.py')
heading(149,'How long can the controller spend repairing the path?')
formula(178,r'B=\min\left(12,\ \max\left(0,\ D-t_{\mathrm{used}}-t_{\mathrm{install}}-\frac{\sum_{e\in P}a_e}{1-\rho}\right)\right)\ \mathrm{ms}',55,16.4)
para(244,'All times are in milliseconds. Subtract elapsed time, installation time (0.25 ms) and a forwarding reserve from deadline D. The reserve increases with background load ρ. Limit additional search to 12 ms and allow no negative budget. The simulator charges measured controller time, including overruns.',size=9.85,lead=14.2,end=310)
para(316,'Reuse a verified backup only when its request, path and failure match and it is at most 50 ms old. The expired case uses 100 ms. Otherwise try a radio substitution, then up to eight one-relay alternatives and finally a wider search if time remains.',size=9.85,lead=14.2,end=375)
actions=['interface','patch','replan','backup','adaptive','stale']
strategies=['Same-hop RF switch','Local repair','Full search','Standby only','Adaptive, fresh standby','Adaptive, expired standby']
rows=[]
for m,s in zip(actions,strategies):
    row=S['Recovery',m]
    rows.append([s]+[pct(row[k]) for k in ['first_pct','on_time','delay']])
table(380,['Recovery action','First on time (%)','Burst on time (%)','Delay (ms)'],
    rows,[184,115,122,94],22.1,9.1,hi=(4,),sub=(2,))
para(548,'First counts one initial packet in each of 9,380 case and seed combinations. Burst counts all 3,515,000 offered packets per strategy. Delay averages only received packets.',size=9.1,lead=13.2,color=muted,end=590)
heading(598,'Which strategy serves the application?')
para(624,'A fresh standby improved first-packet timeliness by 14.57 points over full search. Across the burst, full search led by 0.27 points. An alert benefits from immediate forwarding. A longer transfer can recover the initial waiting cost if a new search finds a path with better sustained service.',size=9.85,lead=14,end=694)
note(699,'Preparation costs and evidence limits',
     'A standby took 38.44 ms to prepare at the median. The fresh controller used one in 467 cases and switched interfaces in two. This test excludes failure detection and refresh traffic. It provides little evidence about the wider-search branch.',81)

# 12 • Evidence map
page(13,'Interpretation and next steps','What the evidence supports',
     'The strongest finding is that accounting for transmission work and enforcing deadlines improved this hybrid workload. The best choice changed with radio availability, queue sharing and standby age.',
     'Experiment files and reproduction instructions',STUDY)
heading(149,'From language input to packet delivery')
rq=[S['Requests',m] for m in ['original','optimized']]
table(177,['English requests','No path¹','PDR (%)','On time (%)','Delay (ms)'],
      [[lab,howmany(r['no_route']),pct(r['pdr']),pct(r['on_time']),pct(r['delay'])] for lab,r in zip(['Previous','Proposed'],rq)],
      [136,103,87,97,92],22,9.3,hi=(1,))
para(254,'¹ Offered packets without a correct, accepted route. The count fell from 575,000 to 165,000. All 400 valid requests were included. Packet generation starts after setup. Video requests send three times as many packets as other services, so 91.31% timely delivery differs from 91.75% first-route completion.',size=9.6,lead=13.9,end=315)
heading(323,'Which published methods were represented?')
para(348,'The comparison uses local adaptations on the same snapshot. The linked papers below describe the original methods. Their published results were never substituted for simulated packet counts.',size=9.7,lead=14,end=403)
papers=[
 ('GPSR-CB','10.1016/j.adhoc.2025.103828','Static UAV backbone preference. No live power control.'),
 ('CLGR / AHP–TOPSIS','10.1007/s12083-024-01879-5','Rank connectivity, transmission count and progress.'),
 ('DPCI-GPSR','10.3390/electronics15102172','Directional sectors. No live beacons or perimeter repair.'),
 ('VANET-GPSR+','10.3390/s26082525','Uniform and split headings in the absence of measured motion.'),
 ('NWRCA*','10.48550/arXiv.2503.11037','Constrained delay search with nonnegative resources. Preprint.')]
for j,(label,doi,description) in enumerate(papers):
    y=406+j*25
    if j%2==0:rect(L,y,CONTENT,25,gray)
    url(L+7,y+7,label+'  ↗','https://doi.org/'+doi,8.7)
    txt(L+150,y+7,description,8.95,'N',ink,limit=CONTENT-156)
para(543,'The service, bottleneck and directional controls isolate ideas from ICRT, PTAR-DSDV and Traj-Q-GPSR. Full training, mobility and protocol signaling were outside the experiment.',size=9.25,lead=13.4,color=muted,end=587)
heading(598,'Recommended validation before broader claims')
for j,(title,body) in enumerate([
    ('Language','Freeze acceptance thresholds. Test new writers, paraphrases, negation and conflicts.'),
    ('Mobility','Resolve the 17.25 m mean distance discrepancy on vehicle RF links, then test concurrent flows on independent road and flight traces.'),
    ('Operations','Measure signaling, optical misalignment, standby refresh and controller load. Compare with minimum airtime and complete dynamic protocols.')]):
    y=627+46*j
    txt(L,y,title,9.8,'B',green)
    para(y,body,L+91,CONTENT-91,9.45,13.1,end=y+42)
url(L,767,'Open the interactive results  ↗',EXPLORER,9)
txt(R,767,'Experiment revision   ccaedc3',8.7,'B',muted,'right')

c.save()
