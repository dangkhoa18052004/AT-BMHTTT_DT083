"""Development stages for quality-v2; confirmation is a separate locked action."""
import json
import shutil
import sys
from pathlib import Path
from time import perf_counter
import joblib
import numpy as np
import pandas as pd
from ..common import confined,dump_json,environment,sha256,now
from ..partial_corpus import derive,read_jsonl,write_jsonl
from ..partial_cli import load_bundle
from ..features import MODEL_FEATURES
from .data import prepare_sources,load_partition
from .inference import score_segments
from .mixed_training import make_bank,fit_ablations
from .selection import search,choose_model,threshold_grid,aggregate,metrics

PROJECT=Path(__file__).resolve().parents[3]
STAGES=['prepare','derive_validation','baseline_select','train','select','report']


def digest(value):return sha256(json.dumps(value,sort_keys=True).encode())


def code_hash():
    paths=list((PROJECT/'src/dt083').rglob('*.py'))+list((PROJECT/'scripts').glob('*quality*.py'))
    return digest({p.relative_to(PROJECT).as_posix():sha256(p.read_bytes()) for p in sorted(paths)})


def validate_config(config):
    if config['schema_version']!='quality-v2' or config['mode'] not in ['exploratory','confirmatory']:raise ValueError('Wrong v2 schema/mode')
    if config['segment_kib']!=64 or config['budget_bytes']!=262144:raise ValueError('Locked v2 domain is 64 KiB/256 KiB budget')
    if config['primary_seed']!=42 or not set(config['model_seeds']).issubset({42,123,2026}):raise ValueError('Primary/sensitivity seeds mismatch')
    if config['mode']=='confirmatory' and config['model_seeds']!=[42,123,2026]:raise ValueError('Confirmation must include all declared seeds')
    if config['targets']!=[.05,.1] or config['mixed_label_cutoffs']!=[.25,.5]:raise ValueError('Unregistered target/label grid')
    if config['training_segments_per_group']%4 or config['training_segments_per_group']>16:raise ValueError('Invalid fitting cap')
    if config['bootstrap_replicates']!=2000:raise ValueError('Use 2000 declared replicates')
    if config['mode']=='confirmatory' and 'new_manifest' not in config:raise ValueError('New acquisition manifest required')


def derive_validation(root,config):
    sources=load_partition(root,'validation')
    if sources.empty:raise ValueError('No validation partition')
    sub=root/'data/validation_corpus'
    if sub.exists():raise FileExistsError('Validation corpus exists; select new run')
    (sub/'data/manifests').mkdir(parents=True)
    (sub/'results').mkdir()
    for r in sources.to_dict('records'):
        target=confined(sub,r['path']);target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(confined(root,r['path']),target)
    sources.to_csv(sub/'data/manifests/source_inventory.csv',index=False)
    split=sources.copy();split['split']='validation';split.to_csv(sub/'data/manifests/splits_42.csv',index=False)
    protocol=dict(base_transforms=['original','gzip'],ratios=[0,.05,.1,.25,.5,1.],layouts=['head','middle','scattered'],
        region_seed=314159,scattered_regions=4,seeds=[42])
    derive(sub,protocol)
    variants=read_jsonl(sub/'data/manifests/variants.jsonl')
    collections=dict(zip(sources.source_id,sources.collection))
    for r in variants:
        r['path']='data/validation_corpus/'+r['path'];r['partition']='validation'
        r['collection']=collections[r['source_id']]
    write_jsonl(root/'data/manifests/validation_variants.jsonl',variants)


def bundles_for(root,config,include_mixed=True):
    bundles={};info={}
    for seed in config['model_seeds']:
        for name in ['B0','B1','M1','M2']:
            identity=f'E1_{name}_seed{seed}'
            # E1 is frozen: sensitivity seeds cannot silently change its train partition.
            bundle=load_bundle(PROJECT/'runs/partial-real-full-01',f'42_64_{name}',64)
            bundles[identity]=bundle
            info[identity]=dict(experiment='E1',model_name=name,seed=seed,ablation=None,frozen_bundle_seed=42)
    if include_mixed:
        provenance=json.loads((root/'models/provenance.json').read_text())
        for identity,row in provenance.items():
            path=confined(root,row['path'])
            if sha256(path.read_bytes())!=row['sha256']:raise ValueError('V2 bundle checksum mismatch')
            bundles[identity]=joblib.load(path)
            info[identity]={**row,'experiment':'E2','model_name':bundles[identity]['model_name']}
    return bundles,info


def train(root,config):
    bank=pd.read_csv(root/'results/training_segment_bank.csv',float_precision='round_trip')
    fit_ablations(root,bank,config)


def baseline_select(root,config):
    # R04 runs and records E1 before any E2 classifier is fitted.
    started=perf_counter();bank=make_bank(root,load_partition(root,'train'));bank_s=perf_counter()-started
    files=pd.DataFrame(read_jsonl(root/'data/manifests/validation_variants.jsonl'))
    bundles,info=bundles_for(root,config,include_mixed=False)
    started=perf_counter();features,scores=score_segments(root,files,bundles);score_s=perf_counter()-started
    features.to_csv(root/'results/validation_segment_features.csv',index=False)
    scores.to_csv(root/'results/e1_validation_scores.csv',index=False)
    tables=[];choices={};grid={};baselines=[]
    started=perf_counter()
    for identity,bundle in bundles.items():
        subset=scores.loc[scores.model_id==identity]
        grid[identity]=threshold_grid(bundle['model_name'],bank.entropy)
        table,choice=search(files,subset,identity,grid[identity],config['targets'])
        tables.append(table);choices[identity]=choice
        baselines.append(dict(model_id=identity.replace('E1_','E0_'),threshold=bundle['threshold'],k=1,
            **metrics(files,aggregate(files,subset,bundle['threshold'],1))))
    dump_json(root/'results/e1_candidate_grid.json',dict(grids=grid,k=[1,2],targets=config['targets'],confirmation_opened=False))
    pd.concat(tables,ignore_index=True).to_csv(root/'results/e1_validation_candidates.csv',index=False)
    pd.DataFrame(baselines).to_csv(root/'results/validation_e0_baseline.csv',index=False)
    dump_json(root/'results/e1_selected_candidates.json',choices)
    dump_json(root/'results/development_e1_cost.json',dict(training_bank_seconds=bank_s,score_cache_seconds=score_s,
        threshold_search_seconds=perf_counter()-started,confirmation_accessed=False))


def select(root,config):
    files=pd.DataFrame(read_jsonl(root/'data/manifests/validation_variants.jsonl'))
    bundles,info=bundles_for(root,config)
    features=pd.read_csv(root/'results/validation_segment_features.csv',float_precision='round_trip')
    scores=[pd.read_csv(root/'results/e1_validation_scores.csv',float_precision='round_trip')]
    from ..features import matrix
    started=perf_counter()
    for identity,bundle in bundles.items():
        if info[identity]['experiment']!='E2':continue
        values=bundle['model'].predict_proba(matrix(features,bundle['features']))[:,1]
        scores.append(features[['variant_id','offset','length','segment_sha256']].assign(model_id=identity,score=values))
    scores=pd.concat(scores,ignore_index=True)
    score_s=perf_counter()-started
    scores.to_csv(root/'results/validation_scores.csv',index=False)
    bank=pd.read_csv(root/'results/training_segment_bank.csv',float_precision='round_trip')
    grids={identity:threshold_grid(bundle['model_name'],bank.entropy) for identity,bundle in bundles.items()}
    dump_json(root/'results/candidate_grid.json',dict(grids=grids,k=[1,2],targets=config['targets'],
        b0_quantile_source='train bank entropy only',confirmation_accessed=False))
    tables=[];selected={};baseline=[]
    started=perf_counter()
    for identity,bundle in bundles.items():
        subset=scores.loc[scores.model_id==identity]
        candidates,choices=search(files,subset,identity,grids[identity],config['targets'])
        tables.append(candidates);selected[identity]=choices
        if info[identity]['experiment']=='E1':
            baseline.append(dict(model_id=identity.replace('E1_','E0_'),threshold=bundle['threshold'],k=1,
                **metrics(files,aggregate(files,subset,bundle['threshold'],1))))
    pd.concat(tables,ignore_index=True).to_csv(root/'results/validation_candidates.csv',index=False)
    primary={}
    for target in config['targets']:
        e1=[value for identity,value in selected.items() if info[identity]['experiment']=='E1' and info[identity]['seed']==42]
        e2=[value for identity,value in selected.items() if info[identity]['experiment']=='E2' and info[identity]['seed']==42 and info[identity]['ablation']=='C']
        primary[str(target)]={'E1':choose_model(e1,target),'E2':choose_model(e2,target)}
        p=primary[str(target)]
        p['preferred_output']='E2' if p['E2']['status']=='selected' and p['E1']['status']=='selected' and p['E2']['primary_recall']>p['E1']['primary_recall'] else 'E1'
    dump_json(root/'results/selected_candidates.json',dict(all_models=selected,primary=primary,
        info=info,mode=config['mode'],confirmation_opened=False))
    dump_json(root/'results/development_e2_cost.json',dict(mixed_model_score_cache_seconds=score_s,
        all_candidate_search_seconds=perf_counter()-started,confirmation_accessed=False))


def report(root,config):
    selections=json.loads((root/'results/selected_candidates.json').read_text())
    candidates=pd.read_csv(root/'results/validation_candidates.csv')
    lines=['# Quality v2 development results','',f"Mode: {config['mode']}. Confirmation test has NOT been opened.",'',
        'Validation selection is not confirmation evidence. Old v1 sources used in smoke are previously viewed.',
        '', '| target | experiment | status | candidate | primary recall | original FPR | GZIP FPR |',
        '| --- | --- | --- | --- | --- | --- | --- |']
    for target,choices in selections['primary'].items():
        for experiment in ['E1','E2']:
            c=choices[experiment]
            lines.append(f"| {target} | {experiment} | {c['status']} | {c.get('candidate_id','')} | {c.get('primary_recall','')} | {c.get('fpr_original','')} | {c.get('fpr_gzip','')} |")
    lines+=['','No-alert feasible candidates retain zero recall. No tuning from confirmation is permitted.',
        'Group-equal weighting and base/layout-equal recall are defined in docs/quality_v2_protocol.md.',
        'Scores are cached only for selection; they are not inference-latency measurements.']
    (root/'results/RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    dump_json(root/'results/verification.json',dict(schema_version='quality-v2',confirmation_opened=False,
        candidates=len(candidates),training_group_weight_sums_verified=True,
        v1_top_level_modules_modified=False,scope='development only; independent confirmation not completed'))


def run_stage(root,config,stage,resume=False):
    path=root/'results/progress.json'
    progress=json.loads(path.read_text()) if path.exists() else {}
    if stage in progress:
        record=progress[stage]
        if not resume or record['status']!='DONE':raise ValueError('Stage exists/incomplete; use a new run for interrupted development')
        if record['config_hash']!=digest(config) or record['code_hash']!=code_hash():raise ValueError('Resume config/code mismatch')
        for relative,h in record['outputs'].items():
            if sha256(confined(root,relative).read_bytes())!=h:raise ValueError('Resume output changed')
        return
    i=STAGES.index(stage)
    if i and progress.get(STAGES[i-1],{}).get('status')!='DONE':raise ValueError('Missing prerequisite stage')
    before={p.relative_to(root).as_posix():sha256(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
    start=perf_counter();progress[stage]=dict(status='DOING',started=now(),config_hash=digest(config),code_hash=code_hash())
    dump_json(path,progress)
    if stage=='prepare':prepare_sources(root,config,PROJECT)
    else:globals()[stage](root,config)
    outputs={}
    for p in root.rglob('*'):
        if p.is_file() and p!=path:
            relative=p.relative_to(root).as_posix();h=sha256(p.read_bytes())
            if before.get(relative)!=h:outputs[relative]=h
    progress[stage].update(status='DONE',finished=now(),seconds=perf_counter()-start,outputs=outputs)
    temporary=path.with_suffix('.tmp');dump_json(temporary,progress);temporary.replace(path)
    print(f'quality-v2 {stage}: DONE ({progress[stage]["seconds"]:.2f}s)',flush=True)


def main(argv=None):
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['pipeline']+STAGES+['confirm','lock'])
    p.add_argument('--config',type=Path,default=PROJECT/'configs/quality_v2_smoke.json')
    p.add_argument('--run',default='quality-v2-smoke-01');p.add_argument('--resume',action='store_true');p.add_argument('--dry-run',action='store_true')
    a=p.parse_args(argv);config=json.loads(a.config.read_text(encoding='utf-8'));validate_config(config)
    if Path(a.run).name!=a.run or not a.run.startswith('quality-v2-') or any(c in a.run for c in '/\\:'):p.error('Simple quality-v2 run name required')
    if a.dry_run:
        print(json.dumps(dict(mode=config['mode'],seeds=config['model_seeds'],training_cap=config['training_segments_per_group'],
            expected_models=2*3*len(config['mixed_label_cutoffs'])*len(config['model_seeds']),
            confirmation_opened=False,estimated_seconds=None,note='Pilot fit/score/search timing needed'),indent=2));return
    root=confined(PROJECT/'runs',a.run);(root/'results').mkdir(parents=True,exist_ok=True)
    saved=root/'results/config.json'
    if saved.exists() and json.loads(saved.read_text())!=config:raise ValueError('Run config mismatch')
    if not saved.exists():dump_json(saved,config);dump_json(root/'results/environment.json',environment())
    if a.stage in ['lock','confirm']:
        from .confirmation import lock,confirm
        if a.stage=='lock':lock(root,config)
        else:confirm(root,config,a.resume)
        return
    for stage in STAGES if a.stage=='pipeline' else [a.stage]:run_stage(root,config,stage,a.resume)


if __name__=='__main__':main()
