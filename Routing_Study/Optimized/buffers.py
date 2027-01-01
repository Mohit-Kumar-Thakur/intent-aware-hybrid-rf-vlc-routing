"""Cross background intensity and buffer size without changing plans or seeds."""
import os
from pathlib import Path
import subprocess
import tempfile

from simulate import HERE, OLD, pd, schedule

OUT = HERE / 'results'
POLICIES = ['PF', 'air', 'deadline', 'WA6', 'CB', 'CLGR']
KEY = ['job', 'seed']
COLS = ['tx', 'rx', 'window_rx', 'late', 'queue_drop', 'retry_drop', 'no_route',
        'attempts', 'retries', 'rf_attempts', 'vlc_attempts']


def cross():
    original = pd.read_csv(OUT / 'schedule.csv', keep_default_na=False)
    chosen = original.scenario.eq('High') & original.id.between(1, 40)
    routes = original[chosen & original.method.isin(POLICIES)].copy()
    assert len(routes) == 160 * len(POLICIES)
    routes.rename(columns={'job': 'original_job'}, inplace=True)
    reference = pd.read_csv(OUT / 'counts.csv.gz')
    frames = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        schedule(routes, folder)
        # Pass the background index and capacity to the temporary build.
        # Routing data, link parameters, case IDs and random streams stay fixed.
        src = (OLD / 'sim.cpp').read_text()
        for before, after in [
            ('int main(){', 'int main(int argc, char** argv){assert(argc==3);'),
            ('loads[sc]', "loads[argv[1][0]-'0']"),
            ('Q[sc]', "Q[argv[2][0]-'0']")]:
            assert src.count(before) == 1
            src = src.replace(before, after)
        (folder / 'cross.cpp').write_text(src)
        exe = folder / 'cross.exe'
        subprocess.run([os.environ.get('CXX', 'g++'), '-O3', '-std=c++14',
                        'cross.cpp', '-o', str(exe)], cwd=folder, check=True)
        for i, load in enumerate((10, 35, 60)):
            for j, buffer in enumerate((20, 40, 50)):
                subprocess.run([str(exe), str(i), str(j)], cwd=folder, check=True)
                df = pd.read_csv(folder / 'sim_counts.csv')
                assert not df.duplicated(KEY).any()
                assert df.job.nunique() == routes.job.nunique()
                assert df.groupby('job').seed.nunique().eq(20).all()
                assert df.tx.eq(df.rx + df.retry_drop + df.no_route + df.queue_drop).all()
                assert df.attempts.eq(df.rf_attempts + df.vlc_attempts).all()
                if (load, buffer) == (60, 50):
                    keys = routes[['job', 'original_job']].drop_duplicates()
                    audit = df.merge(keys, on='job', validate='many_to_one')
                    orig = reference.set_index(KEY)[COLS]
                    old = orig.loc[list(zip(audit.original_job, audit.seed))]
                    assert (audit[COLS].to_numpy() == old.to_numpy()).all()
                frames.append(df.assign(background=load, buffer=buffer))
                print('Replayed', load, buffer, flush=True)
    counts = pd.concat(frames, ignore_index=True)
    joined = routes.merge(counts, on='job')
    group = ['background', 'buffer', 'method']
    rows = joined.groupby(group)[COLS + ['delay_sum_ms']].sum()
    assert len(rows) == 9 * len(POLICIES) and rows.tx.eq(1200000).all()
    rows['on_time'] = 100 * (rows.rx - rows.late) / rows.tx
    rows['pdr'] = 100 * rows.rx / rows.tx
    rows['delay'] = rows.delay_sum_ms / rows.rx
    routes.to_csv(OUT / 'buffer_routes.csv', index=False, lineterminator='\n')
    counts.to_csv(OUT / 'buffer_counts.csv.gz', index=False,
                  compression={'method': 'gzip', 'mtime': 0})
    rows.to_csv(OUT / 'buffer_summary.csv', lineterminator='\n')
    (HERE.parents[1] / 'docs' / 'buffers.js').write_text(
        'const bufferStudy=' + rows.reset_index().to_json(orient='records') + ';\n', newline='\n')
    print(rows.on_time.unstack().round(3))


if __name__ == '__main__':
    cross()
