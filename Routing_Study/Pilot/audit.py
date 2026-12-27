"""Check saved runs against the CSV link records. Invoke from the repository root."""
from pathlib import Path
from collections import Counter
from math import isclose,prod
import csv
p=Path(__file__).parent
tables={}
for s in ('Low','Medium','High'):
 with open('Manuscript_Router/data/'+s.lower()+'_congestion_dataset.csv') as f:
  tables[s]={(r['src_id'],r['dst_id'],r['link_type']):r for r in csv.DictReader(f)}
for file,n in [('paired_routes.csv',960),('via_u2.csv',480)]:
 rows=list(csv.DictReader((p/file).open()))
 assert n==len(rows)
 groups=Counter();summary=Counter()
 for r in rows:
  a=r['src'];b=r['dst'];t=r['intent'];s=r['scenario']
  groups[a,b,t,s]+=1
  summary[r['method'],r['status']]+=1
  if not r['path']:
   assert r['status']=='limit' and int(r['pass_all'])==0
   continue
  path=r['path'].split('>');tech=r['links'].split('>')
  assert path[0]==a and path[-1]==b and len(path)==len(tech)+1 and len(tech)==int(r['hops'])
  if file=='via_u2.csv':assert 'U2' in path
  edges=[tables[s][x,y,k] for x,y,k in zip(path,path[1:],tech)]
  ms=sum(float(e['latency_ms']) for e in edges)
  rate=min(float(e['capacity_mbps'])*(1-min(.90,float(e['queue'])/float(e['qmax']))) for e in edges)
  pdr=prod(1-float(e['outage_prob']) for e in edges)
  ber=1-prod(1-float(e['ber']) for e in edges)
  for k,v in [('delay_ms',ms),('throughput_mbps',rate),('ber',ber),('pdr',pdr)]:
   assert isclose(float(r[k]),v,abs_tol=1e-13), (r,k,v)
  d,u,c={'Safety':(10,1,1e-6),'Emergency':(20,1,1e-5),'Infotainment':(200,5,1e-3),'Telemetry':(100,1,1e-4)}[t]
  passed=ms<=d and rate>=u and ber<=c and pdr>=.90 and len(set(path))==len(path)
  assert passed==bool(int(r['pass_all']))==(r['status']=='pass')
 assert set(groups.values())=={4}
 print(file,n,summary)

