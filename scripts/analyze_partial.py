"""Descriptive cohorts and real-read benchmark summaries; never selects rules."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import pandas as pd
from dt083.common import confined, dump_json
from dt083.partial_evaluation import CONTEXT, file_metrics

ROOT = Path(__file__).resolve().parents[1]


def analyze(run):
    root = confined(ROOT/'runs', run)
    folder = root/'results/test'
    frame = pd.read_csv(folder/'file_predictions.csv')
    config = json.loads((root/'results/config.json').read_text())
    rows = []
    for key, part in frame.groupby(CONTEXT):
        margin = 4096 if key[CONTEXT.index('sampler')] == 'legacy_interior' else config['margin_bytes']
        capacity = ((part.size_bytes-2*margin)//(part.segment_kib*1024)).clip(lower=0)
        for label, mask in [('zero_complete_segments',capacity==0), ('one_complete_segment',capacity==1),
                            ('at_least_two_complete_segments',capacity>=2)]:
            if mask.any():
                rows.append({**dict(zip(CONTEXT,key)), 'cohort':label, **file_metrics(part.loc[mask])})
        for base in ['original','gzip','zip','bzip2']:
            subset = part.loc[(part.base_transform==base)&~part.has_simulated_encryption]
            if len(subset):
                rows.append({**dict(zip(CONTEXT,key)), 'cohort':f'negative_{base}', **file_metrics(subset)})
    pd.DataFrame(rows).to_csv(folder/'cohort_metrics.csv', index=False)
    raw = pd.read_csv(folder/'benchmark_raw.csv')
    summary = raw.groupby(CONTEXT).agg(
        n_measured_file_inferences=('elapsed_ms','size'), end_to_end_median_ms=('elapsed_ms','median'),
        end_to_end_p95_ms=('elapsed_ms',lambda s:s.quantile(.95)),
        classifier_prediction_median_ms=('classifier_prediction_ms','median'),
        mean_actual_bytes_read=('actual_bytes_read','mean')).reset_index()
    summary.to_csv(folder/'benchmark_summary.csv', index=False)
    keys = [k for k in CONTEXT if k != 'sampler']
    comparisons = []
    for key, part in frame.groupby(keys):
        fixed = part.loc[part.sampler=='uniform'].set_index('variant_id')
        adaptive = part.loc[part.sampler=='adaptive'].set_index('variant_id')
        if fixed.empty or adaptive.empty: continue
        if set(fixed.index) != set(adaptive.index): raise ValueError('Unequal ablation cohorts')
        adaptive = adaptive.loc[fixed.index]
        differences = (fixed.prediction != adaptive.prediction).sum()
        comparisons.append({**dict(zip(keys,key)), 'ablation':'disable adaptive stopping; use uniform full sequence',
            'paired_files':len(fixed), 'prediction_disagreements':int(differences),
            'mean_bytes_saved':float((fixed.actual_bytes_read-adaptive.actual_bytes_read).mean()),
            'recall_delta':file_metrics(adaptive)['recall']-file_metrics(fixed)['recall']})
    pd.DataFrame(comparisons).to_csv(folder/'stopping_ablation.csv', index=False)
    dump_json(root/'results/analysis_contract.json', dict(run=run,
        selection=False, rules='Uses locked file predictions only; cohorts derived from file size/domain; no threshold or policy tuning',
        latency_source='benchmark_raw.csv real-read shuffled jobs, not evaluation trace timings',
        note='Single-segment cohort reported separately; primary denominator remains all input files'))
    print(f'{run}: {len(rows)} cohort rows, {len(summary)} benchmark summaries, {len(comparisons)} stopping ablations')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    analyze(parser.parse_args().run)
