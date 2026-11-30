"""Truth joins and group-level metrics happen strictly after inference."""
import numpy as np
import pandas as pd
from .learning import metrics

CONTEXT = ['split_seed', 'segment_kib', 'model_id', 'sampler', 'budget_bytes']


def file_metrics(frame):
    result = metrics(frame.has_simulated_encryption.astype(int),
                     (frame.prediction == 'encrypted_like').astype(int), frame.source_group_id)
    result['fpr'] = result.pop('fpr_archive')
    result['n_negative'] = result.pop('n_compressed')
    result['n_positive'] = result.pop('n_encrypted')
    result['inconclusive_rate'] = float((frame.prediction == 'inconclusive').mean())
    result['prevalence'] = float(frame.has_simulated_encryption.mean())
    result['mean_bytes_read'] = float(frame.actual_bytes_read.mean())
    result['median_elapsed_ms'] = float(frame.elapsed_ms.median())
    result['p95_elapsed_ms'] = float(frame.elapsed_ms.quantile(.95))
    result['eligible_files'] = int((frame.segments_read > 0).sum())
    result['coverage_rate_positive'] = float(frame.loc[frame.has_simulated_encryption, 'touched_encryption'].mean()) if frame.has_simulated_encryption.any() else None
    return result


def summarize(frame):
    rows, subgroups = [], []
    for key, part in frame.groupby(CONTEXT):
        context = dict(zip(CONTEXT, key))
        rows.append({**context, **file_metrics(part)})
        for field in ['requested_ratio', 'layout', 'source_type', 'base_transform']:
            for value, subset in part.groupby(field):
                subgroups.append({**context, 'grouping': field, 'value': value, **file_metrics(subset)})
        eligible = part.loc[part.segments_read > 0]
        if len(eligible):
            subgroups.append({**context, 'grouping': 'cohort', 'value': 'eligible', **file_metrics(eligible)})
        decided = part.loc[part.prediction != 'inconclusive']
        if len(decided):
            subgroups.append({**context, 'grouping': 'cohort', 'value': 'decided', **file_metrics(decided)})
    return pd.DataFrame(rows), pd.DataFrame(subgroups)


def paired_bootstrap(frame, replicates=1000, seed=2026):
    """Compare adaptive to fixed uniform; retain all variants per sampled group."""
    rows = []
    keys = [k for k in CONTEXT if k != 'sampler']
    for key, part in frame.groupby(keys):
        fixed = part.loc[part.sampler == 'uniform'].set_index('variant_id')
        adaptive = part.loc[part.sampler == 'adaptive'].set_index('variant_id')
        if fixed.empty or adaptive.empty:
            continue
        if set(fixed.index) != set(adaptive.index):
            raise ValueError('Paired cohorts differ')
        adaptive = adaptive.loc[fixed.index]
        groups = sorted(fixed.source_group_id.unique())
        rng = np.random.default_rng(seed)
        observed = {'recall_delta': file_metrics(adaptive)['recall']-file_metrics(fixed)['recall'],
                    'mean_bytes_saved': float((fixed.actual_bytes_read-adaptive.actual_bytes_read).mean())}
        draws = {name: [] for name in observed}
        totals = []
        for group in groups:
            a = adaptive.loc[adaptive.source_group_id == group]
            b = fixed.loc[fixed.source_group_id == group]
            positive = a.has_simulated_encryption.to_numpy(dtype=bool)
            totals.append([int(positive.sum()),
                int(((a.prediction.to_numpy() == 'encrypted_like') & positive).sum())-
                int(((b.prediction.to_numpy() == 'encrypted_like') & positive).sum()),
                float((b.actual_bytes_read.to_numpy()-a.actual_bytes_read.to_numpy()).sum()), len(a)])
        totals = np.asarray(totals)
        for _ in range(replicates):
            sampled = rng.choice(len(groups), len(groups), replace=True)
            n_positive, tp_delta, bytes_saved, n_files = totals[sampled].sum(axis=0)
            if n_positive:
                draws['recall_delta'].append(float(tp_delta/n_positive))
            draws['mean_bytes_saved'].append(float(bytes_saved/n_files))
        for name, values in draws.items():
            rows.append({**dict(zip(keys, key)), 'comparison': 'adaptive-minus-uniform', 'metric': name,
                         'estimate': observed[name], 'lower_95': float(np.quantile(values, .025)) if values else None,
                         'upper_95': float(np.quantile(values, .975)) if values else None,
                         'groups': len(groups), 'replicates': replicates, 'valid_replicates': len(values),
                         'interpretation': 'group bootstrap within each split seed; inspect group count and corpus scope'})
    return pd.DataFrame(rows)
