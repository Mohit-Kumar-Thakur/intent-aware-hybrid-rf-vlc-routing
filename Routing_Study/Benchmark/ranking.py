"""Diagnostic only. Capture all cosine scores at the production encoder output."""
from pathlib import Path
import re,sys,csv,json
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'Manuscript_Router'))
import local_model as lm
encoder,bank=lm.load()
def observe(text):
    global scores
    z=encoder(text)
    scores=(bank@z[0]).reshape(4,-1).max(dim=1).values.tolist()
    return z
lm.load=lambda:(observe,bank)
previous={r['id']:r for r in csv.DictReader(open('scores.csv'))}
with open('ranking.csv','w',newline='') as f:
    out=csv.writer(f);out.writerow(['id','nearest','margin',*lm.EXAMPLES])
    for row in csv.DictReader(open('prompts.csv')):
        text=re.sub(r'\bvehicle (\d+)\b',r'v\1',row['text'].lower())
        prediction,similarity=lm.classify(text)
        assert prediction==previous[row['id']]['mini']
        order=sorted(scores,reverse=True)
        out.writerow([row['id'],list(lm.EXAMPLES)[scores.index(max(scores))],order[0]-order[1],*scores])
print('500 classifications replayed')
