"""Read-only post-confirmation audit; writes a separate final-audit directory."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined,dump_json,sha256,now
from dt083.partial_corpus import read_jsonl,restore_regions
from dt083.transforms import transform
from dt083.quality_v2.confirmation import verify_lock,confirm
from dt083.quality_v2.selection import metrics
from dt083.quality_v2.uncertainty import paired_ci,fpr_uncertainty
from dt083.quality_v2.mixed_training import mixed_label
ROOT=Path(__file__).resolve().parents[1]


def audit(run):
    root=confined(ROOT/'runs',run);out=root/'results/final_audit'
    config=json.loads((root/'results/config.json').read_text())
    locked=verify_lock(root,config)
    confirm(root,config,resume=True)  # Check receipt only; no held-out inference/tuning.
    reference=json.loads((ROOT/'runs/quality-v2-development-audit-01/results/baseline_reference.json').read_text())
    for relative,h in reference['checksums'].items():
        assert sha256(confined(ROOT,relative).read_bytes())==h,relative
    sources=pd.read_csv(root/'data/manifests/quality_sources.csv')
    source_bytes={}
    for r in sources.to_dict('records'):
        raw=confined(root,r['path']).read_bytes();assert sha256(raw)==r['source_sha256']
        source_bytes[r['source_id']]=raw
    groups={p:set(f.source_group_id) for p,f in sources.groupby('partition')}
    for a in ['train','validation','confirmation_test']:
        for b in ['train','validation','confirmation_test']:
            if a!=b:assert not groups[a]&groups[b]
    assert len(groups['validation'])>=100 and len(groups['confirmation_test'])>=100
    corpus_variants=0;nonces_by_key={}
    for partition in ['validation','confirmation']:
        sub=root/f'data/{partition}_corpus'
        key=bytes.fromhex(json.loads((sub/'private/partial_key.json').read_text())['key_hex'])
        used=nonces_by_key.setdefault(sha256(key),set())
        recovery={r['variant_id']:r['regions'] for r in read_jsonl(sub/'private/recovery.jsonl')}
        truth={}
        for r in read_jsonl(sub/'data/manifests/regions.jsonl'):truth.setdefault(r['variant_id'],[]).append(r)
        bases={}
        for r in read_jsonl(sub/'data/manifests/variants.jsonl'):
            identity=(r['source_id'],r['base_transform'])
            if identity not in bases:bases[identity]=transform(source_bytes[r['source_id']],r['base_transform'])[0]
            base=bases[identity];raw=confined(sub,r['path']).read_bytes();metadata=recovery[r['variant_id']]
            assert sha256(raw)==r['variant_sha256'] and sha256(base)==r['base_sha256']
            assert len(raw)==len(base)==r['size_bytes']
            assert restore_regions(raw,metadata,key)==base
            assert sum(m['length'] for m in metadata)==int(r['requested_ratio']*len(base))
            cursor=0
            for m,t in zip(metadata,truth.get(r['variant_id'],[]),strict=True):
                o,n=m['offset'],m['length'];assert o>=cursor and n>0 and o+n<=len(raw)
                assert raw[cursor:o]==base[cursor:o]
                assert all(m[k]==t[k] for k in ['region_id','offset','length'])
                assert m['nonce_hex'] not in used;used.add(m['nonce_hex']);cursor=o+n
            assert raw[cursor:]==base[cursor:]
            corpus_variants+=1
    bank=pd.read_csv(root/'results/training_segment_bank.csv',float_precision='round_trip')
    assert set(bank.partition)=={'train'} and set(bank.source_id)<=set(sources.loc[sources.partition=='train','source_id'])
    key=bytes.fromhex(json.loads((root/'private/training_key.json').read_text())['key_hex'])
    used=nonces_by_key.setdefault(sha256(key),set())
    recovery={r['segment_id']:r['regions'] for r in read_jsonl(root/'private/training_recovery.jsonl')}
    bases={}
    for r in bank.to_dict('records'):
        identity=(r['source_id'],r['base_transform'])
        if identity not in bases:bases[identity]=transform(source_bytes[r['source_id']],r['base_transform'])[0]
        segment=bases[identity][r['offset']:r['offset']+r['length']]
        raw=confined(root,r['path']).read_bytes();meta=recovery[r['segment_id']]
        assert sha256(raw)==r['segment_sha256'] and restore_regions(raw,meta,key)==segment
        assert sum(m['length'] for m in meta)/r['length']==r['overlap_fraction']
        for m in meta:assert m['nonce_hex'] not in used;used.add(m['nonce_hex'])
    bank=bank.set_index('segment_id')
    for path in (root/'results').glob('training_ids_*.jsonl'):
        ablation=path.stem.split('_')[2];cutoff=float(path.stem.split('_')[3])
        selected=pd.DataFrame(read_jsonl(path));joined=selected.merge(bank.reset_index(),on=['segment_id','source_id','source_group_id'],validate='one_to_one')
        assert np.allclose(joined.groupby('source_group_id').sample_weight.sum(),1.)
        assert np.allclose(joined.groupby(['source_group_id','label']).sample_weight.sum(),.5)
        assert (joined.groupby('source_group_id').size()==config['training_segments_per_group']).all()
        for r in joined.to_dict('records'):
            assert mixed_label(r['overlap_fraction'],cutoff)==r['label']
            if ablation in ['A','B'] and r['label']==1:assert r['base_transform']=='original' and r['overlap_fraction']==1
            if ablation=='A' and r['label']==0:assert r['base_transform']!='original'
    f=pd.read_csv(root/'results/confirmation_predictions.csv',float_precision='round_trip')
    saved=pd.read_csv(root/'results/confirmation_metrics.csv',float_precision='round_trip').set_index('rule_id')
    trace=pd.DataFrame(read_jsonl(root/'results/confirmation_traces.jsonl'))
    assert not f.duplicated(['rule_id','variant_id']).any()
    assert (f.actual_bytes_read<=262144).all() and (f.actual_bytes_read==f.unique_bytes_read).all()
    known=set(pd.read_csv(root/'results/validation_segment_features.csv').segment_sha256)|set(bank.segment_sha256)
    assert not set(trace.segment_sha256)&known
    reference_ids=None
    for rule in locked['rules']:
        part=f.loc[f.rule_id==rule['rule_id']]
        assert set(part.source_id)==set(sources.loc[sources.partition=='confirmation_test','source_id'])
        if reference_ids is None:reference_ids=set(part.variant_id)
        assert set(part.variant_id)==reference_ids
        t=trace.loc[trace.rule_id==rule['rule_id']]
        counts=t.loc[t.score>=rule['threshold']].groupby('variant_id').size()
        alert=part.variant_id.map(counts).fillna(0)>=rule['k']
        assert np.array_equal(alert,part.prediction=='encrypted_like')
        lengths=t.groupby('variant_id').length.sum();reads=t.groupby('variant_id').size()
        assert np.array_equal(part.variant_id.map(lengths).fillna(0),part.actual_bytes_read)
        assert np.array_equal(part.variant_id.map(reads).fillna(0),part.segments_read)
        m=metrics(part,alert)
        for k,v in m.items():assert np.isclose(saved.loc[rule['rule_id'],k],v,atol=1e-10),k
    a=f.loc[f.rule_id=='E2_primary_target0.05'].set_index('variant_id').sort_index()
    b=f.loc[f.rule_id=='E1_primary_target0.05'].set_index('variant_id').loc[a.index]
    ci=paired_ci(a,a.prediction=='encrypted_like',b.prediction=='encrypted_like')
    pd.testing.assert_frame_equal(ci,pd.read_csv(root/'results/paired_group_ci.csv'),check_dtype=False,atol=1e-10)
    benchmark=pd.read_csv(root/'results/benchmark_raw.csv')
    assert (benchmark.actual_bytes_read<=262144).all()
    paired=benchmark.pivot(index=['rule_id','variant_id','repeat'],columns='adaptive',values='prediction')
    assert (paired[False]==paired[True]).all()
    fixed=benchmark.loc[~benchmark.adaptive].merge(f[['rule_id','variant_id','prediction','actual_bytes_read']],on=['rule_id','variant_id'],suffixes=('_bench','_test'),validate='many_to_one')
    assert (fixed.prediction_bench==fixed.prediction_test).all() and (fixed.actual_bytes_read_bench==fixed.actual_bytes_read_test).all()
    result=dict(run=run,audited_at=now(),confirmation_complete=True,locked_inputs_verified=True,
        confirmation_receipt_verified=True,v1_all_reference_hashes_unchanged=True,
        validation_groups=len(groups['validation']),confirmation_groups=len(groups['confirmation_test']),
        source_files=len(sources),source_hashes_verified=True,whole_file_round_trips=corpus_variants,
        training_segment_round_trips=len(bank),nonces_unique_per_key=True,training_labels_caps_weights_verified=True,
        confirmation_rows=len(f),trace_rows=len(trace),benchmark_rows=len(benchmark),
        metrics_and_paired_ci_recomputed=True,comparison_cohorts_and_budget_verified=True,
        no_observed_development_confirmation_segment_hash_overlap=True,fixed_adaptive_predictions_identical=True,
        primary_recall_delta=float(ci.loc[ci.metric=='primary_recall','estimate'].iloc[0]),
        registered_quality_improvement_confirmed=False,
        limitations=['single Commons collection','near-duplicate heuristic, not semantic independence proof',
            'population FPR target not established','replay verification is validation-only; no new tuning or confirmation inference'])
    dump_json(out/'verification.json',result);print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',default='quality-v2-confirm-02');audit(p.parse_args().run)
