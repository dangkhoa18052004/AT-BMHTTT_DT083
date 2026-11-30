"""Read-only v1 preservation check and post-hoc error/overlap analysis."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined, dump_json, sha256, now
from dt083.partial_cli import check_lock
from dt083.partial_corpus import read_jsonl
from dt083.benchmark import values_for
from dt083.features import MODEL_FEATURES

ROOT=Path(__file__).resolve().parents[1]


def reference(destination):
    old=ROOT/'runs/partial-real-full-01'
    config=json.loads((old/'results/config.json').read_text())
    check_lock(old,config)
    paths=[p for p in old.rglob('*') if p.is_file()]
    paths += [ROOT/'results/DT083_submission.zip',ROOT/'results/submission_sha256.txt']
    hashes={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()) for p in sorted(paths)}
    path=destination/'results/baseline_reference.json'
    value=dict(created_at=now(),run='partial-real-full-01',checksums=hashes,
        note='Read-only preservation; old test is development/exploratory in v2, never confirmation')
    if path.exists():
        previous=json.loads(path.read_text())
        if previous['checksums']!=hashes: raise ValueError('V1 preservation mismatch')
    else: dump_json(path,value)
    return old


def analyze(destination,old):
    out=destination/'results'
    pred=pd.read_csv(old/'results/test/file_predictions.csv').query("sampler=='uniform'")
    samples=pd.DataFrame(read_jsonl(old/'results/test/samples.jsonl')).query("sampler=='uniform'")
    truth=pd.DataFrame(read_jsonl(old/'results/test/sample_truth.jsonl')).query("sampler=='uniform'")
    keys=['split_seed','variant_id','model_id','sampler','budget_bytes','offset','length']
    trace=samples.merge(truth[keys+['overlap_fraction']],on=keys,validate='one_to_one')
    context=['split_seed','variant_id','model_id']
    columns=context+['source_id','source_group_id','path','source_type','base_transform','requested_ratio','layout','has_simulated_encryption','prediction']
    trace=trace.merge(pred[columns],on=context,validate='many_to_one')
    cache={}
    for r in trace[['path','offset','length','segment_sha256']].drop_duplicates('segment_sha256').to_dict('records'):
        with confined(old,r['path']).open('rb') as handle:
            handle.seek(r['offset']);raw=handle.read(r['length'])
        if sha256(raw)!=r['segment_sha256']:raise ValueError('Changed old sample bytes')
        cache[r['segment_sha256']]=values_for(raw,MODEL_FEATURES['M2'],6)
    features=pd.DataFrame([dict(segment_sha256=h,**v) for h,v in cache.items()])
    trace=trace.merge(features,on='segment_sha256',validate='many_to_one')
    label=trace.has_simulated_encryption
    alert=trace.prediction=='encrypted_like'
    trace['outcome']=np.select([label&alert,~label&alert,label&~alert],['TP','FP','FN'],default='TN')
    trace['overlap_bin']=pd.cut(trace.overlap_fraction,[-1e-12,0,.25-1e-12,.5-1e-12,1-1e-12,1],
        labels=['zero','positive_below_25','25_to_below_50','50_to_below_100','full'])
    trace.to_csv(out/'development_segment_analysis.csv',index=False)
    distribution=trace.groupby(['model_id','outcome','base_transform','source_type'],observed=True)[MODEL_FEATURES['M2']].agg(['count','mean','median','std'])
    distribution.columns=['_'.join(c) for c in distribution.columns]
    distribution.to_csv(out/'development_feature_distributions.csv')
    summaries=[]
    examples=[]
    old_lock=json.loads((old/'results/locked_protocol.json').read_text())
    provenance=json.loads((old/'models/provenance.json').read_text())
    for key,part in trace.groupby(context):
        seed,variant,model=key
        threshold=provenance[f'{seed}_64_{model}']['threshold']
        n_positive=int((part.score>=threshold).sum())
        r=part.iloc[0]
        touched=part.overlap_fraction.max()>0
        diagnostic='false_alert' if not r.has_simulated_encryption and r.prediction=='encrypted_like' else (
            'sampling_miss' if r.has_simulated_encryption and r.prediction!='encrypted_like' and not touched else (
            'mixed_or_classifier_miss' if r.has_simulated_encryption and r.prediction!='encrypted_like' else 'correct'))
        summaries.append(dict(split_seed=seed,variant_id=variant,model_id=model,source_group_id=r.source_group_id,
            source_type=r.source_type,base_transform=r.base_transform,ratio=r.requested_ratio,layout=r.layout,
            diagnostic=diagnostic,max_overlap=part.overlap_fraction.max(),segments=len(part),positive_segments=n_positive,
            k1_alert=n_positive>=1,k2_alert=n_positive>=2,only_one_segment=len(part)==1))
        if diagnostic!='correct':
            for segment in part.to_dict('records'):
                examples.append({k:segment[k] for k in ['split_seed','source_group_id','variant_id','model_id','offset','length','score','overlap_fraction','segment_sha256','outcome']})
    summary=pd.DataFrame(summaries)
    summary.to_csv(out/'development_error_analysis.csv',index=False)
    pd.DataFrame(examples).groupby(['model_id','outcome']).head(12).to_csv(out/'development_error_examples.csv',index=False)
    trace.groupby(['model_id','overlap_bin','outcome'],observed=True).size().rename('segment_observations').to_csv(out/'development_overlap_counts.csv')
    dump_json(out/'verification.json',dict(analysis_kind='post-hoc v1 development only',confirmation_opened=False,
        observed_segment_bytes_rechecked=len(cache),uniform_file_observations=len(summary),v1_artifacts_modified=False))
    (out/'RESULTS.md').write_text('''# R02: post-hoc development hypotheses

These are previously viewed v1 test observations; they cannot confirm v2 improvement.
Feature distributions and error traces join truth after inference. All unique observed bytes are re-read and hashed.
`mixed_or_classifier_miss` combines low-overlap evidence and classifier limitations, not a proven cause in isolation.
Hypotheses: high-entropy compressed controls inflate false alerts; increasing k/threshold may reduce FPR and low-ratio recall;
mixed positives may help partially encrypted segments, while original-negative enrichment must be separated by ablation.
`k2_alert` includes one-segment files as non-alerts; none are removed from denominators.
Use new validation sources for final selection, and source-disjoint confirmation only after locking.
''',encoding='utf-8')
    print(f'R01/R02: {len(summary)} file observations; {len(cache)} unique segments hashed; confirmation unopened')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',default='quality-v2-development-audit-01')
    a=p.parse_args();root=confined(ROOT/'runs',a.run)
    if not root.name.startswith('quality-v2-'):p.error('v2 run prefix required')
    analyze(root,reference(root))
