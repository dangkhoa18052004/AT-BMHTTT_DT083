"""Independent artifact checks for final handoff; no fitting or rule selection."""
import argparse
import json
import shutil
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined, dump_json, sha256, now
from dt083.partial_cli import check_lock
from dt083.partial_corpus import read_jsonl, restore_regions
from dt083.partial_evaluation import CONTEXT, file_metrics, paired_bootstrap
from dt083.transforms import transform

ROOT = Path(__file__).resolve().parents[1]


def review(run):
    root = confined(ROOT/'runs', run)
    config = json.loads((root/'results/config.json').read_text())
    lock = check_lock(root, config)
    progress = json.loads((root/'results/progress.json').read_text())
    for stage, state in progress.items():
        assert state['status'] == 'DONE', stage
        for relative, expected in state['outputs'].items():
            assert sha256(confined(root, relative).read_bytes()) == expected, relative
    inventory = pd.read_csv(root/'data/manifests/source_inventory.csv')
    sources = {}
    for r in inventory.to_dict('records'):
        data = confined(root, r['path']).read_bytes()
        assert sha256(data) == r['source_sha256']
        sources[r['source_id']] = data
    crypto = json.loads((root/'private/partial_key.json').read_text())
    key = bytes.fromhex(crypto['key_hex'])
    recoveries = {r['variant_id']:r['regions'] for r in read_jsonl(root/'private/recovery.jsonl')}
    variants = read_jsonl(root/'data/manifests/variants.jsonl')
    regions = {}
    for r in read_jsonl(root/'data/manifests/regions.jsonl'):
        regions.setdefault(r['variant_id'], []).append(r)
    bases, nonces = {}, set()
    for r in variants:
        identity = (r['source_id'], r['base_transform'])
        if identity not in bases:
            bases[identity] = transform(sources[r['source_id']], r['base_transform'])[0]
        base = bases[identity]
        data = confined(root, r['path']).read_bytes()
        assert len(data) == r['size_bytes'] == len(base)
        assert sha256(data) == r['variant_sha256'] and sha256(base) == r['base_sha256']
        metadata = recoveries[r['variant_id']]
        assert restore_regions(data, metadata, key) == base
        assert sum(m['length'] for m in metadata) == int(r['requested_ratio']*len(base))
        assert r['has_simulated_encryption'] == bool(metadata)
        cursor = 0
        for m, truth in zip(metadata, regions.get(r['variant_id'], []), strict=True):
            o, n = m['offset'], m['length']
            assert o >= cursor and n > 0 and o+n <= len(base)
            assert data[cursor:o] == base[cursor:o]
            assert all(m[k] == truth[k] for k in ['region_id','offset','length'])
            assert json.loads(m['aad']) == ['partial-v1',r['variant_id'],o,n]
            assert m['nonce_hex'] not in nonces
            nonces.add(m['nonce_hex'])
            cursor = o+n
        assert data[cursor:] == base[cursor:]
    frame = pd.read_csv(root/'results/test/file_predictions.csv')
    keys = CONTEXT+['variant_id']
    assert not frame.duplicated(keys).any()
    metrics = pd.read_csv(root/'results/test/file_metrics.csv')
    assert (frame.actual_bytes_read <= frame.budget_bytes).all()
    assert (frame.unique_bytes_read == frame.actual_bytes_read).all()
    for context, part in frame.groupby(CONTEXT):
        mask = np.ones(len(metrics), dtype=bool)
        for k, v in zip(CONTEXT, context): mask &= metrics[k] == v
        saved = metrics.loc[mask]
        assert len(saved) == 1
        actual = file_metrics(part)
        for k, v in actual.items():
            if v is not None: assert np.isclose(saved.iloc[0][k], v, atol=1e-10), (context,k)
    # Identical cohorts across every model and policy within a split/size/budget.
    for _, part in frame.groupby(['split_seed','segment_kib','budget_bytes']):
        reference = None
        for _, cohort in part.groupby(['model_id','sampler']):
            ids = set(cohort.variant_id)
            if reference is None: reference = ids
            assert ids == reference
    samples = pd.DataFrame(read_jsonl(root/'results/test/samples.jsonl'))
    counts = samples.groupby(keys).agg(reads=('step','size'), bytes_read=('length','sum')).reset_index()
    joined = frame.merge(counts,on=keys,how='left',validate='one_to_one').fillna({'reads':0,'bytes_read':0})
    assert (joined.reads == joined.segments_read).all()
    assert (joined.bytes_read == joined.actual_bytes_read).all()
    ci = paired_bootstrap(frame, config['bootstrap_replicates'])
    saved_ci = pd.read_csv(root/'results/test/confidence_intervals.csv')
    pd.testing.assert_frame_equal(ci,saved_ci,check_dtype=False,atol=1e-9,rtol=1e-10)
    benchmark = pd.read_csv(root/'results/test/benchmark_raw.csv')
    assert len(benchmark) == len(frame)*config['benchmark_repeats']
    assert not benchmark.duplicated(keys+['repeat']).any()
    compared = benchmark.merge(frame[keys+['prediction','actual_bytes_read']],on=keys,suffixes=('_bench','_test'),validate='many_to_one')
    assert (compared.prediction_bench == compared.prediction_test).all()
    assert (compared.actual_bytes_read_bench == compared.actual_bytes_read_test).all()
    ablation = pd.read_csv(root/'results/test/stopping_ablation.csv')
    assert (ablation.prediction_disagreements == 0).all()
    assert (ablation.recall_delta == 0).all()
    # Snapshot executable project source so replay remains possible after edits.
    snapshot = root/'results/final_review/source_snapshot'
    source_files = list((ROOT/'src/dt083').glob('*.py'))+list((ROOT/'scripts').glob('*.py'))
    source_files += [ROOT/'requirements-lock.txt', ROOT/'requirements.in', ROOT/'pyproject.toml']
    manifest = {}
    for p in source_files:
        relative = p.relative_to(ROOT)
        destination = confined(snapshot,relative)
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,destination)
        manifest[relative.as_posix()] = sha256(p.read_bytes())
    dump_json(root/'results/final_review/source_snapshot_sha256.json',manifest)
    result = dict(run=run,reviewed_at=now(),all_stages_and_recorded_outputs_verified=True,
        protocol_and_model_inputs_match_lock=True,source_files=len(sources),variants=len(variants),
        whole_file_round_trips=True,clear_bytes_unchanged=True,unique_nonces=len(nonces),
        metrics_recomputed=True,paired_group_ci_recomputed=True,identical_comparison_cohorts=True,
        prediction_rows=len(frame),sample_rows=len(samples),benchmark_rows=len(benchmark),
        benchmark_decisions_and_bytes_match_test=True,adaptive_fixed_prediction_disagreements=0,
        budget_and_trace_counts_verified=True,source_snapshot_files=len(manifest),
        lock_sha256=sha256((root/'results/locked_protocol.json').read_bytes()))
    dump_json(root/'results/final_review/verification.json',result)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True)
    review(p.parse_args().run)
