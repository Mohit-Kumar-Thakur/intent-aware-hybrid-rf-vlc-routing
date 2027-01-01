"""Vary the number of optical FIFO servers while keeping every route fixed."""
from pathlib import Path
import os
import subprocess
import tempfile
from simulate import HERE, OLD, schedule, pd

OUT = HERE/'results'
methods = ['PF','deadline','air','WA6']
routes = pd.read_csv(OUT/'schedule.csv',keep_default_na=False)
routes = routes[(routes.id<=40)&routes.method.isin(methods)].copy()
assert len(routes)==480*len(methods)
records = []
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    schedule(routes,folder)
    routes.to_csv(OUT/'optical_routes.csv',index=False)
    lines = (folder/'events.in').read_text().splitlines()
    exe = folder/'sim.exe'
    subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++14',str(OLD/'sim.cpp'),'-o',str(exe)],check=True)
    for pools in (103,8,2,1):
        src = iter(lines)
        with (folder/'events.in').open('w') as f:
            for header in src:
                print(header,file=f)
                for _ in range(int(header.split()[4])):
                    link = next(src).split()
                    # Resource 0 remains the same RF channel throughout.
                    u = int(link[1])
                    if u:
                        link[1] = str(1+(u-1)%pools)
                    print(*link,file=f)
        subprocess.run([str(exe)],cwd=folder,check=True)
        frame = pd.read_csv(folder/'sim_counts.csv')
        assert frame.groupby('job').seed.nunique().eq(20).all()
        assert (frame.tx==frame.rx+frame.retry_drop+frame.queue_drop+frame.no_route).all()
        frame['pools']=pools
        records.append(frame)
        print(pools,flush=True)
counts = pd.concat(records)
counts.to_csv(OUT/'optical_counts.csv.gz',index=False,compression={'method':'gzip','mtime':0})
joined = routes.merge(counts,on='job')
rows = joined.groupby(['pools','method'])[['tx','rx','window_rx','queue_drop','retry_drop','no_route','late','delay_sum_ms']].sum()
assert rows.tx.eq(3600000).all()
reference = pd.read_csv(OUT/'summary.csv').query("track=='Hybrid'").set_index('method')
assert rows.loc[103,['tx','rx','queue_drop','late']].eq(reference.loc[sorted(methods),['tx','rx','queue_drop','late']]).all().all()
rows['on_time'] = 100*(rows.rx-rows.late)/rows.tx
rows['pdr'] = 100*rows.rx/rows.tx
rows['delay'] = rows.delay_sum_ms/rows.rx
rows.to_csv(OUT/'optical_summary.csv')
print(rows.on_time.unstack().round(2))
