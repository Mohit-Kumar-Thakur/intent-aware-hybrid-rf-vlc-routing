"""Replay a locally saved result from its structured plan without calling MiniLM."""
import argparse,json
from pathlib import Path
from adaptive import execute
if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('result',type=Path,help='JSON from Save result')
    record=json.loads(args.parse_args().result.read_text(encoding='utf8'))
    rerun=execute(record)
    for key in ['snapshot','route_id','path','edges','metrics','checks','status']:
        if rerun.get(key)!=record.get(key):raise SystemExit('Replay differs in '+key)
    print('Matched',record['route_id'],' -> '.join(record['path']))
