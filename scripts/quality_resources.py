"""Measured development resources; no confirmation feature/prediction access."""
import argparse
import json
import shutil
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pandas as pd
from dt083.common import confined,dump_json,now
ROOT=Path(__file__).resolve().parents[1]


def summarize(run):
    root=confined(ROOT/'runs',run)
    progress=json.loads((root/'results/progress.json').read_text())
    if any(progress.get(s,{}).get('status')!='DONE' for s in ['prepare','derive_validation','baseline_select','train','select','report']):raise ValueError('Development incomplete')
    inventory=pd.read_csv(root/'data/manifests/quality_sources.csv')
    bank=pd.read_csv(root/'results/training_segment_bank.csv')
    fit=pd.read_csv(root/'results/fit_timings.csv')
    summary=dict(run=run,as_of=now(),stage_seconds={s:r.get('seconds') for s,r in progress.items()},
        partitions=inventory.groupby('partition').agg(sources=('source_id','size'),groups=('source_group_id','nunique')).to_dict('index'),
        training_bank_segments=len(bank),fit_models=len(fit),total_fit_seconds=float(fit.fit_seconds.sum()),
        steady_run_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file()),free_disk_bytes=shutil.disk_usage(ROOT).free,
        e1_cost=json.loads((root/'results/development_e1_cost.json').read_text()),
        e2_cost=json.loads((root/'results/development_e2_cost.json').read_text()),
        confirmation_accessed=False,note='Measured development stage and fit/score/search costs. No inference-latency claim. Confirmation budget requires separate actual reads.')
    dump_json(root/'results/resource_summary.json',summary);print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);summarize(p.parse_args().run)
