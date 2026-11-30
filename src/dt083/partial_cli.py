"""Versioned partial-encryption research stages; default is synthetic smoke."""
import argparse
import json
import logging
import os
import shutil
from pathlib import Path
from time import perf_counter, process_time
import joblib
import numpy as np
import pandas as pd
import psutil
from sklearn.ensemble import RandomForestClassifier

from .common import confined, dump_json, environment, now, sha256
from .features import MODEL_FEATURES, matrix, offsets
from .benchmark import values_for
from .learning import scores_for, select_threshold
from .transforms import transform
from .partial_corpus import prepare, derive, verify, read_jsonl, write_jsonl
from .file_inference import infer_file, validate_bundle
from .partial_evaluation import summarize, file_metrics, paired_bootstrap
from .partial_reporting import report
from .sampling import SAMPLERS

PROJECT = Path(__file__).resolve().parents[2]
STAGES = ['prepare', 'derive', 'validate', 'select', 'evaluate', 'benchmark', 'report']


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode())


def validate_config(c):
    if c['schema_version'] != 'partial-v1' or c['profile'] not in ['partial_smoke', 'partial_pilot', 'partial_full']:
        raise ValueError('Unsupported schema/profile')
    if c['source_kind'] not in ['synthetic', 'imported']:
        raise ValueError('Unknown source kind')
    if c['source_kind'] == 'imported':
        from .source_import import manifest_rows
        manifest_rows(c['source_manifest'])
    for key in ['seeds', 'segment_kib', 'budgets_bytes', 'models', 'samplers', 'ratios', 'layouts', 'base_transforms', 'required_positives_grid']:
        if not c[key] or len(c[key]) != len(set(c[key])):
            raise ValueError(f'Empty/duplicate grid: {key}')
    if any(s not in SAMPLERS for s in c['samplers']) or any(m not in MODEL_FEATURES for m in c['models']):
        raise ValueError('Unknown model/sampler')
    if any(k not in [64, 128, 256] for k in c['segment_kib']):
        raise ValueError('Supported research segment sizes: 64/128/256 KiB')
    if any(type(b) is not int or b < max(c['segment_kib'])*1024 for b in c['budgets_bytes']):
        raise ValueError('Every budget must accommodate every configured size')
    if any(not 0 <= r <= 1 for r in c['ratios']) or not {0, 1}.issubset(c['ratios']):
        raise ValueError('Ratios need 0 and 1 controls and must be within [0,1]')
    if not set(c['layouts']).issubset(['head', 'middle', 'scattered']):
        raise ValueError('Unknown region layout')
    if not set(c['base_transforms']).issubset(['original', 'zip', 'gzip', 'bzip2']):
        raise ValueError('Unknown base transform')
    if not set(c['required_positives_grid']).issubset([1, 2]) or c['margin_bytes'] < 0 or c['scattered_regions'] < 1:
        raise ValueError('Invalid decision/domain configuration')
    if c['benchmark_repeats'] < 1 or c['bootstrap_replicates'] < 1:
        raise ValueError('Positive repetition counts required')
    if 'uniform' not in c['samplers']:
        raise ValueError('Selection requires uniform reference')


def full_preflight(config):
    from .source_import import manifest_rows
    if config['source_kind'] != 'imported':
        raise ValueError('Full requires imported sources')
    rows = manifest_rows(config['source_manifest'])
    groups = {r['source_group_id'] for r in rows}
    families = {'image' if r['source_type'] in ['png','jpeg'] else r['source_type'] for r in rows}
    if len(rows) < 100 or len(groups) < 100 or len(families) < 4:
        raise ValueError('Full requires >=100 sources/groups and >=4 format families')
    pilot = confined(PROJECT/'runs', config['pilot_run'])
    progress = json.loads((pilot/'results/progress.json').read_text())
    if any(progress.get(s, {}).get('status') != 'DONE' for s in STAGES):
        raise ValueError('Pilot not complete')
    pilot_config = json.loads((pilot/'results/config.json').read_text())
    pilot_rows = manifest_rows(pilot_config['source_manifest'])
    for field in ['source_id', 'source_group_id', 'work_id', 'sha256']:
        if {r[field] for r in pilot_rows} & {r[field] for r in rows}:
            raise ValueError('Pilot/full source or group overlap')
    if pilot_config['source_kind'] != 'imported':
        raise ValueError('Full needs a real-source pilot')
    if not set(config['segment_kib']).issubset(pilot_config['segment_kib']):
        raise ValueError('Full segment sizes lack matching pilot')
    audit = json.loads((pilot/'results/test/segment_leakage_audit.json').read_text())
    if audit['cross_split_segment_hash_leakage']:
        raise ValueError('Pilot segment leakage')
    return dict(pilot_run=config['pilot_run'], pilot_config_sha256=digest(pilot_config),
        pilot_lock_sha256=sha256((pilot/'results/locked_protocol.json').read_bytes()),
        sources=len(rows), declared_groups=len(groups), format_families=sorted(families),
        independent_pilot=True)


def code_hash():
    paths = sorted((PROJECT/'src/dt083').glob('*.py'))
    return digest({p.name: sha256(p.read_bytes()) for p in paths})


def snapshot(root):
    files = []
    for folder in ['data/source', 'data/derived', 'data/manifests', 'models']:
        files.extend(p for p in (root/folder).rglob('*') if p.is_file())
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()) for p in sorted(files)}


def lock_inputs(root, config):
    return {'config_sha256': digest(config), 'code_sha256': code_hash(), 'inputs': snapshot(root),
            'feature_schema': MODEL_FEATURES, 'environment_sha256': sha256((root/'results/environment.json').read_bytes())}


def train_models(root, config):
    """Train old compressed/encrypted segment task on the new source split only.

    Partial labels never become training targets. Test sources are not read here.
    """
    inventory = pd.read_csv(root/'data/manifests/source_inventory.csv')
    model_dir = root/'models'
    model_dir.mkdir(exist_ok=True)
    provenance, segment_hashes = {}, []
    for seed in config['seeds']:
        split = pd.read_csv(root/f'data/manifests/splits_{seed}.csv')
        for kib in config['segment_kib']:
            rows = []
            for source in split.loc[split.split != 'test'].to_dict('records'):
                raw = confined(root, source['path']).read_bytes()
                key, nonce = os.urandom(32), os.urandom(12)
                for kind in ['zip', 'gzip', 'bzip2', 'aesgcm']:
                    data, _ = transform(raw, kind, key, nonce)
                    for offset in offsets(len(data), kib*1024, 2, 'interior', 4096):
                        segment = data[offset:offset+kib*1024]
                        h = sha256(segment)
                        values = values_for(segment, MODEL_FEATURES['M2'], 6)
                        rows.append(dict(**values, label=int(kind == 'aesgcm'), split=source['split'],
                                         source_id=source['source_id'], source_group_id=source['source_group_id'], segment_sha256=h))
                        segment_hashes.append(dict(split_seed=seed, split=source['split'], segment_sha256=h))
            frame = pd.DataFrame(rows)
            if frame.empty:
                raise ValueError('No baseline training segments')
            if (frame.groupby('segment_sha256').split.nunique() > 1).any():
                raise ValueError('Baseline segment hash leakage')
            train = frame.loc[frame.split == 'train']
            val = frame.loc[frame.split == 'validation']
            if any(part.label.nunique() != 2 for part in [train, val]):
                raise ValueError('Baseline train/validation requires both classes for each size')
            for name in config['models']:
                features = MODEL_FEATURES[name]
                model = None
                if name == 'B0':
                    candidates = np.unique(np.r_[train.entropy.to_numpy()-1e-12, train.entropy.to_numpy()+1e-12])
                    if len(candidates) > 1000:
                        candidates = np.quantile(candidates, np.linspace(0, 1, 1000))
                    scores = val.entropy
                else:
                    model = RandomForestClassifier(random_state=seed, **config['rf'])
                    model.fit(matrix(train, features), train.label)
                    candidates = config['score_threshold_candidates']
                    scores = model.predict_proba(matrix(val, features))[:, 1]
                threshold, validation = select_threshold(val.label, scores, candidates)
                bundle = dict(model_name=name, model=model, features=features, threshold=threshold,
                              seed=seed, segment_kib=kib, policy='interior', schema_version='partial-v1')
                identity = f'{seed}_{kib}_{name}'
                path = model_dir/f'{identity}.joblib'
                joblib.dump(bundle, path)
                provenance[identity] = dict(sha256=sha256(path.read_bytes()), segment_kib=kib,
                    train_sources=sorted(train.source_id.unique()), validation_sources=sorted(val.source_id.unique()),
                    test_sources=sorted(split.loc[split.split == 'test', 'source_id']),
                    validation_segment_metrics=validation, threshold=threshold)
    dump_json(root/'models/provenance.json', provenance)
    write_jsonl(root/'data/manifests/baseline_segment_hashes.jsonl', segment_hashes)


def load_bundle(root, identity, kib):
    provenance = json.loads((root/'models/provenance.json').read_text())
    p = provenance[identity]
    path = confined(root/'models', f'{identity}.joblib')
    if sha256(path.read_bytes()) != p['sha256']:
        raise ValueError('Model checksum mismatch')
    seed = int(identity.split('_')[0])
    split = pd.read_csv(root/f'data/manifests/splits_{seed}.csv')
    for key, name in [('train_sources', 'train'), ('validation_sources', 'validation'), ('test_sources', 'test')]:
        if not set(p[key]).issubset(set(split.loc[split.split == name, 'source_id'])):
            raise ValueError('Model provenance/split mismatch')
    bundle = joblib.load(path)  # Only this run's verified locally generated models.
    validate_bundle(bundle, kib)
    return bundle


def infer_split(root, config, split_name, rules):
    variants = read_jsonl(root/'data/manifests/variants.jsonl')
    # Truth is used only after a file inference call has returned.
    regions = read_jsonl(root/'data/manifests/regions.jsonl')
    truth = {}
    for region in regions:
        truth.setdefault(region['variant_id'], []).append(region)
    predictions, samples, overlaps = [], [], []
    baseline_hashes = read_jsonl(root/'data/manifests/baseline_segment_hashes.jsonl')
    observed = {}
    for r in baseline_hashes:
        observed.setdefault((r['split_seed'], r['segment_sha256']), set()).add(r['split'])
    if split_name == 'test':
        for path in (root/'results/validation').glob('samples_rule_*.jsonl'):
            for r in read_jsonl(path):
                if 'segment_sha256' in r:
                    observed.setdefault((r['split_seed'], r['segment_sha256']), set()).add('validation')
    for seed in config['seeds']:
        split = pd.read_csv(root/f'data/manifests/splits_{seed}.csv')
        ids = set(split.loc[split.split == split_name, 'source_id'])
        for kib in config['segment_kib']:
            for name in config['models']:
                identity = f'{seed}_{kib}_{name}'
                bundle = load_bundle(root, identity, kib)
                for budget in config['budgets_bytes']:
                    required = rules[f'{identity}_{budget}']
                    for variant in variants:
                        if variant['source_id'] not in ids:
                            continue
                        for sampler in config['samplers']:
                            context = dict(run_id=root.name, split_seed=seed, sampling_seed=config['sampling_seed'],
                                           variant_id=variant['variant_id'], segment_kib=kib, model_id=name,
                                           sampler=sampler, budget_bytes=budget)
                            result, trace = infer_file(root, variant['path'], bundle, sampler, budget,
                                config['sampling_seed'], config['margin_bytes'], required)
                            touched = False
                            for row in trace:
                                if 'segment_sha256' in row:
                                    seen = observed.setdefault((seed, row['segment_sha256']), set())
                                    seen.add(split_name)
                                    if len(seen) > 1:
                                        raise ValueError('Segment content leakage across splits')
                                overlap = sum(max(0, min(row['offset']+row['length'], r['offset']+r['length'])-
                                                       max(row['offset'], r['offset'])) for r in truth.get(variant['variant_id'], []))
                                touched |= overlap > 0
                                samples.append({**context, **row})
                                overlaps.append({**context, 'offset': row['offset'], 'length': row['length'],
                                                 'encrypted_bytes_overlap': overlap,
                                                 'overlap_fraction': overlap/row['length'] if row['length'] else 0})
                            predictions.append({**variant, **context, **result, 'required_positives': required,
                                                'touched_encryption': touched})
    return pd.DataFrame(predictions), samples, overlaps


def select(root, config):
    candidates, all_predictions = [], []
    chosen = {}
    destination = root/'results/validation'
    destination.mkdir(parents=True, exist_ok=True)
    for required in config['required_positives_grid']:
        rules = {f'{seed}_{kib}_{name}_{budget}': required for seed in config['seeds']
                 for kib in config['segment_kib'] for name in config['models'] for budget in config['budgets_bytes']}
        frame, samples, overlaps = infer_split(root, config, 'validation', rules)
        frame['candidate'] = required
        all_predictions.append(frame)
        write_jsonl(destination/f'samples_rule_{required}.jsonl', samples)
        write_jsonl(destination/f'sample_truth_rule_{required}.jsonl', overlaps)
        # Uniform is the fixed reference; selection is shared by all policies.
        for (seed, kib, name, budget), part in frame.loc[frame.sampler == 'uniform'].groupby(['split_seed', 'segment_kib', 'model_id', 'budget_bytes']):
            score = file_metrics(part)
            identity = f'{seed}_{kib}_{name}_{budget}'
            candidates.append(dict(config_id=identity, required_positives=required, **score))
    if not candidates:
        raise ValueError('Selection requires uniform fixed reference')
    for identity in sorted({c['config_id'] for c in candidates}):
        options = [c for c in candidates if c['config_id'] == identity]
        best = min(options, key=lambda c: (-c['f1'], c['fpr'] if c['fpr'] is not None else 1,
                                           c['mean_bytes_read'], c['required_positives']))
        chosen[identity] = best['required_positives']
    pd.concat(all_predictions).to_csv(destination/'file_predictions.csv', index=False)
    pd.DataFrame(candidates).to_csv(destination/'candidates.csv', index=False)
    lock = {**lock_inputs(root, config), 'rules': chosen, 'created_at': now(),
            'selection': 'validation uniform file F1, lower FPR, lower mean bytes, stable rule ID',
            'evaluation_kind': config.get('evaluation_kind', 'exploratory synthetic')}
    dump_json(root/'results/locked_protocol.json', lock)


def check_lock(root, config):
    lock = json.loads((root/'results/locked_protocol.json').read_text())
    current = lock_inputs(root, config)
    if any(lock[k] != value for k, value in current.items()):
        raise ValueError('Locked protocol/input/code mismatch; use a new run')
    progress = json.loads((root/'results/progress.json').read_text())
    expected = progress.get('select', {}).get('outputs', {}).get('results/locked_protocol.json')
    if expected and sha256((root/'results/locked_protocol.json').read_bytes()) != expected:
        raise ValueError('Locked decision rule checksum mismatch')
    saved_environment = json.loads((root/'results/environment.json').read_text())
    if environment()['versions'] != saved_environment['versions']:
        raise ValueError('Dependency versions differ from protocol lock')
    return lock


def evaluate(root, config):
    lock = check_lock(root, config)
    frame, samples, overlaps = infer_split(root, config, 'test', lock['rules'])
    destination = root/'results/test'
    destination.mkdir(parents=True, exist_ok=True)
    frame.to_csv(destination/'file_predictions.csv', index=False)
    write_jsonl(destination/'samples.jsonl', samples)
    write_jsonl(destination/'sample_truth.jsonl', overlaps)
    audit_observed_segments(root)
    summary, subgroups = summarize(frame)
    summary.to_csv(destination/'file_metrics.csv', index=False)
    subgroups.to_csv(destination/'subgroup_metrics.csv', index=False)
    paired = paired_bootstrap(frame, config['bootstrap_replicates'])
    paired.to_csv(destination/'confidence_intervals.csv', index=False)
    paired.to_csv(destination/'paired_comparisons.csv', index=False)
    errors = frame.loc[(frame.prediction == 'encrypted_like') != frame.has_simulated_encryption].copy()
    errors['diagnostic'] = np.where(~errors.has_simulated_encryption, 'false_alert',
                                    np.where(errors.touched_encryption, 'classifier_miss', 'sampling_miss'))
    errors.to_csv(destination/'error_cases.csv', index=False)


def audit_observed_segments(root):
    observed, count = {}, 0
    def register(seed, checksum, split):
        nonlocal count
        count += 1
        seen = observed.setdefault((seed, checksum), set())
        seen.add(split)
        if len(seen) > 1:
            raise ValueError('Observed cross-split segment leakage')
    for row in read_jsonl(root/'data/manifests/baseline_segment_hashes.jsonl'):
        register(row['split_seed'], row['segment_sha256'], row['split'])
    for split in ['validation', 'test']:
        for path in (root/f'results/{split}').glob('samples*.jsonl'):
            for row in read_jsonl(path):
                if 'segment_sha256' in row:
                    register(row['split_seed'], row['segment_sha256'], split)
    dump_json(root/'results/test/segment_leakage_audit.json', dict(observed_rows=count,
        unique_seed_hash_pairs=len(observed), cross_split_segment_hash_leakage=False,
        scope='All observed baseline and partial validation/test reads; excludes unobserved offsets'))


def benchmark(root, config):
    lock = check_lock(root, config)
    frame = pd.read_csv(root/'results/test/file_predictions.csv')
    jobs = frame.to_dict('records')
    rng = np.random.default_rng(config['sampling_seed'])
    rows = []
    bundles = {}
    for r in jobs:
        identity = f"{r['split_seed']}_{r['segment_kib']}_{r['model_id']}"
        if identity not in bundles:
            bundles[identity] = load_bundle(root, identity, r['segment_kib'])
    def run(r):
        identity = f"{r['split_seed']}_{r['segment_kib']}_{r['model_id']}"
        return infer_file(root, r['path'], bundles[identity], r['sampler'], r['budget_bytes'],
                          config['sampling_seed'], config['margin_bytes'],
                          lock['rules'][f"{identity}_{r['budget_bytes']}"])[0]
    for r in jobs[:config['benchmark_warmup']]:
        run(r)
    cpu = process_time()
    rss_before = psutil.Process().memory_info().rss
    for repeat in range(config['benchmark_repeats']):
        for index in rng.permutation(len(jobs)):
            r = jobs[index]
            rows.append({**{k:r[k] for k in ['variant_id', 'split_seed', 'segment_kib', 'model_id', 'sampler', 'budget_bytes']},
                         'repeat': repeat, **run(r)})
    pd.DataFrame(rows).to_csv(root/'results/test/benchmark_raw.csv', index=False)
    dump_json(root/'results/test/benchmark_protocol.json', dict(
        repeats=config['benchmark_repeats'], warmup_files=config['benchmark_warmup'],
        order='seeded shuffle of all file/model/policy jobs each repeat',
        io_threads=1, feature_threads=1, rf_threads=config['rf']['n_jobs'],
        cache='OS cache uncontrolled, likely warm; no feature cache; bytes read anew for every inference',
        clock='perf_counter; end-to-end includes opening/stat/sampling/read/features/prediction/stopping',
        classifier_prediction_time='predict_proba only; B0 entropy extraction counted in features',
        cpu_seconds=process_time()-cpu, rss_before_bytes=rss_before,
        rss_after_bytes=psutil.Process().memory_info().rss,
        rss_measurement='process RSS before/after benchmark, not peak', environment=environment()))


def dry_run(config):
    variants_per_source = len(config['base_transforms'])*sum(1 if r in [0, 1] else len(config['layouts']) for r in config['ratios'])
    source_bytes = None
    if config['source_kind'] == 'imported':
        from .source_import import manifest_rows
        rows = manifest_rows(config['source_manifest'])
        sources = len(rows)
        source_bytes = sum(r['size_bytes'] for r in rows)
    else:
        sources = len(config['corpus'].get('families', range(12)))*config['corpus']['variants_per_family']*5
    variants = sources*variants_per_source
    jobs = variants*len(config['seeds'])*len(config['segment_kib'])*len(config['models'])*len(config['samplers'])*len(config['budgets_bytes'])
    estimate = None
    pilot_evidence = None
    if config.get('pilot_run'):
        pilot = confined(PROJECT/'runs', config['pilot_run'])
        path = pilot/'results/progress.json'
        if path.exists():
            progress = json.loads(path.read_text())
            pc = json.loads((pilot/'results/config.json').read_text())
            if all(progress.get(s, {}).get('status') == 'DONE' for s in STAGES):
                p_sources = len(pd.read_csv(pilot/'data/manifests/source_inventory.csv'))
                p_variants = p_sources*len(pc['base_transforms'])*sum(1 if r in [0,1] else len(pc['layouts']) for r in pc['ratios'])
                p_jobs = p_variants*len(pc['seeds'])*len(pc['segment_kib'])*len(pc['models'])*len(pc['samplers'])*len(pc['budgets_bytes'])
                estimate = sum(p['elapsed_seconds'] for p in progress.values())*jobs/p_jobs
                pilot_evidence = dict(run=config['pilot_run'], config_sha256=digest(pc), method='pilot stage compute sum scaled by upper-bound job ratio; excludes workspace copying; assumes comparable sizes and throughput')
    storage = int(source_bytes*(1+1.02*variants_per_source)) if source_bytes else None
    return dict(source_kind=config['source_kind'], expected_source_upper_bound=sources,
        expected_variants_upper_bound=variants,
        inference_jobs_upper_bound=jobs, source_bytes=source_bytes,
        estimated_seconds=estimate, pilot_evidence=pilot_evidence,
        estimated_storage_bytes=storage,
        workspace_storage_allowance_bytes=int(storage*2.2) if storage else None,
        note='No corpus byte reads or test access. Storage allowance assumes compressed bases <=1.02x original, one stage copy, no failed-workspace archives; traces/models extra. Time is a pilot-based planning estimate, not a guarantee.',
        full_ready=False, reason='Full requires verified source inventory and measured pilot approval contract')


def run_stage(root, config, stage, resume=False):
    progress_path = root/'results/progress.json'
    progress = json.loads(progress_path.read_text()) if progress_path.exists() else {}
    if stage in progress and progress[stage]['status'] == 'DONE':
        if not resume:
            raise FileExistsError(f'Stage {stage} exists; use --resume or a new run')
        for relative, expected in progress[stage]['outputs'].items():
            if sha256(confined(root, relative).read_bytes()) != expected:
                raise ValueError(f'Resume output changed: {relative}')
        if progress[stage]['config_sha256'] != digest(config) or progress[stage]['code_sha256'] != code_hash():
            raise ValueError('Resume config/code mismatch')
        return
    if stage in progress and not resume:
        raise ValueError('Interrupted stage; use --resume to retry its isolated workspace')
    # A stage computes in an isolated copy. Its outputs become visible only after
    # success; a prepared commit can be finished after an interruption.
    work_parent = confined(root, f'.stage-work/{stage}')
    work = confined(work_parent, root.name)
    def commit(entry):
        for relative, expected in entry['outputs'].items():
            destination = confined(root, relative)
            source = confined(work, relative)
            if source.exists():
                if sha256(source.read_bytes()) != expected:
                    raise ValueError('Prepared stage output changed')
                destination.parent.mkdir(parents=True, exist_ok=True)
                source.replace(destination)
            elif not destination.exists() or sha256(destination.read_bytes()) != expected:
                raise ValueError('Incomplete prepared commit')
        entry.update(status='DONE', finished=now())
        temporary = progress_path.with_suffix('.tmp')
        dump_json(temporary, progress)
        temporary.replace(progress_path)
        if work_parent.exists():
            shutil.rmtree(confined(root/'.stage-work', stage))
    if stage in progress and progress[stage]['status'] == 'PREPARED':
        commit(progress[stage])
        return
    index = STAGES.index(stage)
    if index and (STAGES[index-1] not in progress or progress[STAGES[index-1]]['status'] != 'DONE'):
        raise ValueError(f'Prerequisite {STAGES[index-1]} not completed')
    if work_parent.exists():
        archive = confined(root, f'.stage-failed/{stage}-{now().replace(":", "-")}')
        archive.parent.mkdir(parents=True, exist_ok=True)
        work_parent.replace(archive)
    work.mkdir(parents=True)
    for folder in ['data', 'models', 'private', 'results']:
        if (root/folder).exists():
            shutil.copytree(root/folder, work/folder)
    before = {p.relative_to(work).as_posix(): sha256(p.read_bytes()) for p in work.rglob('*') if p.is_file()}
    progress[stage] = dict(status='DOING', started=now(), config_sha256=digest(config), code_sha256=code_hash())
    dump_json(progress_path, progress)
    t = perf_counter()
    if stage == 'prepare': prepare(work, config)
    elif stage == 'derive': derive(work, config)
    elif stage == 'validate':
        verify(work, config)
        train_models(work, config)
    elif stage == 'select': select(work, config)
    elif stage == 'evaluate': evaluate(work, config)
    elif stage == 'benchmark': benchmark(work, config)
    elif stage == 'report': report(work, config)
    outputs = {}
    for p in work.rglob('*'):
        if p.is_file() and p != work/'results/progress.json':
            relative = p.relative_to(work).as_posix()
            checksum = sha256(p.read_bytes())
            if before.get(relative) != checksum:
                outputs[relative] = checksum
    progress[stage].update(status='PREPARED', elapsed_seconds=perf_counter()-t, outputs=outputs)
    temporary = progress_path.with_suffix('.tmp')
    dump_json(temporary, progress)
    temporary.replace(progress_path)
    commit(progress[stage])
    logging.info('Completed %s in %.3fs', stage, progress[stage]['elapsed_seconds'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['pipeline']+STAGES)
    parser.add_argument('--config', type=Path, default=PROJECT/'configs/partial_smoke.json')
    parser.add_argument('--run', default='partial-smoke-01')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    if not args.run or Path(args.run).name != args.run or args.run in ['.', '..'] or any(c in args.run for c in ':\\/'):
        parser.error('--run must be a simple directory name')
    config = json.loads(args.config.read_text(encoding='utf-8'))
    validate_config(config)
    if args.dry_run:
        print(json.dumps(dry_run(config), indent=2))
        return
    full_contract = full_preflight(config) if config['profile'] == 'partial_full' else None
    root = confined(PROJECT/'runs', args.run)
    (root/'results').mkdir(parents=True, exist_ok=True)
    saved = root/'results/config.json'
    if saved.exists() and json.loads(saved.read_text()) != config:
        raise ValueError('Run config mismatch')
    if not saved.exists():
        dump_json(saved, config)
        dump_json(root/'results/environment.json', environment())
        dump_json(root/'results/preflight.json', dry_run(config))
        if full_contract:
            dump_json(root/'results/full_admission.json', full_contract)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', force=True)
    for stage in STAGES if args.stage == 'pipeline' else [args.stage]:
        run_stage(root, config, stage, args.resume)


if __name__ == '__main__': main()
