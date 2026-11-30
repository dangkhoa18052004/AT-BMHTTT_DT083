"""Summarize measured partial runs without exposing private recovery data."""
import argparse
import datetime
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import pandas as pd
from dt083.common import confined, dump_json

ROOT = Path(__file__).resolve().parents[1]


def summarize(run):
    root = confined(ROOT/'runs', run)
    progress = json.loads((root/'results/progress.json').read_text())
    if any(progress.get(s, {}).get('status') != 'DONE' for s in ['prepare','derive','validate','select','evaluate','benchmark','report']):
        raise ValueError('Run is not complete')
    inventory = pd.read_csv(root/'data/manifests/source_inventory.csv')
    config = json.loads((root/'results/config.json').read_text())
    split_counts = []
    for seed in config['seeds']:
        split = pd.read_csv(root/f'data/manifests/splits_{seed}.csv')
        for name, part in split.groupby('split'):
            split_counts.append(dict(seed=seed, split=name, sources=len(part), groups=int(part.source_group_id.nunique())))
    first = datetime.datetime.fromisoformat(progress['prepare']['started'])
    last = datetime.datetime.fromisoformat(progress['report']['finished'])
    audit_path = root/'results/test/segment_leakage_audit.json'
    if not audit_path.exists(): audit_path = root/'results/segment_leakage_audit.json'
    segment_audit = json.loads(audit_path.read_text()) if audit_path.exists() else None
    summary = dict(run=run, source_kind=config['source_kind'], sources=len(inventory),
        groups=int(inventory.source_group_id.nunique()), source_bytes=int(inventory.size_bytes.sum()),
        derived_bytes=sum(p.stat().st_size for p in (root/'data/derived').glob('*.bin')),
        steady_run_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file()),
        stage_compute_seconds={k:v['elapsed_seconds'] for k,v in progress.items()},
        observed_stage_span_seconds=(last-first).total_seconds(), split_counts=split_counts,
        limitation='Stage span includes copies/hash/commit and process scheduling; compute timers exclude workspace copying. No peak storage measurement. Concurrent tests/runs affected wall time.',
        observed_segment_audit=segment_audit,
        full_ready=config['profile']=='partial_full' and (root/'results/full_admission.json').exists(),
        missing=[] if config['profile']=='partial_full' else ['complete independent real-source full admission and evaluation'])
    dump_json(root/'results/resource_summary.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    summarize(parser.parse_args().run)
