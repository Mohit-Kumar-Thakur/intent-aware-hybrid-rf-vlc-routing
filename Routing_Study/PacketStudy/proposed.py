"""Precompute the actual proposed routing policy, not synthetic KPIs."""
from pathlib import Path
import functools,sys,csv
sys.path.insert(0,str(Path('../../Manuscript_Router').resolve()))
import engine as e
p=e.p
pairs=[(int(r['id']),r['src'],r['dst']) for r in csv.DictReader(open('table8.csv'))]
def relay(ix,intent):
    if ix==41:return 'U2'
    if intent in ['Safety','Emergency']:return None
    return {5:'U1',19:'U2',31:'U3'}.get(ix)
def plan(sc,i,n,a,b,rf=False):
    w=relay(n,i)
    text=i+' from '+a+' to '+b+(' via '+w if w else '')+(' RF only' if rf else '')
    return e.prepare(text,sc,False,n!=41)
def main():
    p.score_candidates=functools.lru_cache(maxsize=4)(p.score_candidates)
    with open('proposed.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['scenario','intent','id','method','path','links','status'])
        for sc in p.SCENARIOS:
            for i in p.INTENTS:
                for n,a,b in pairs+([(41,'V64','V85')] if sc=='High' and i=='Infotainment' else []):
                    for rf in [False,True]:
                        record=e.execute(plan(sc,i,n,a,b,rf))
                        out.writerow([sc,i,n,'PF_RF' if rf else 'PF','>'.join(record['path']),'>'.join(x['link'] for x in record['edges']),record.get('reason','ok')])
                print(sc,i,flush=True);f.flush()
if __name__=='__main__':main()
