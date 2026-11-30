"""Protocol locking and confirmation; never searches thresholds on held-out data."""
import json
import shutil
from pathlib import Path
from time import perf_counter,process_time
import numpy as np
import pandas as pd
import psutil
from ..common import confined,dump_json,sha256,environment,now
from ..partial_corpus import derive,read_jsonl,write_jsonl
from .data import load_partition
from .inference import infer_rule
from .selection import metrics,aggregate
from .uncertainty import paired_ci,fpr_uncertainty


def lock(root,config):
    from .pipeline import STAGES,PROJECT,code_hash,digest,bundles_for
    if config['mode']!='confirmatory':raise ValueError('Exploratory old-source data cannot produce confirmation lock')
    path=root/'results/locked_protocol.json'
    if path.exists():raise FileExistsError('Protocol already locked')
    progress=json.loads((root/'results/progress.json').read_text())
    for stage in STAGES:
        r=progress.get(stage,{})
        if r.get('status')!='DONE' or r['code_hash']!=code_hash() or r['config_hash']!=digest(config):
            raise ValueError('Development stages/code/config are not complete and consistent')
        for relative,h in r['outputs'].items():
            if sha256(confined(root,relative).read_bytes())!=h:raise ValueError('Changed development output')
    audit=json.loads((root/'results/source_partition_audit.json').read_text())
    for partition in ['validation','confirmation_test']:
        if audit['partition_counts'].get(partition,{}).get('groups',0)<100:raise ValueError('Insufficient independent groups')
    selected=json.loads((root/'results/selected_candidates.json').read_text())
    bundles,info=bundles_for(root,config)
    rules=[]
    for identity,bundle in bundles.items():
        if info[identity]['experiment']=='E1' and info[identity]['seed']==42:
            rules.append(dict(rule_id=identity.replace('E1_','E0_'),experiment='E0',model_id=identity,
                threshold=bundle['threshold'],k=1,target=None,seed=42,role='baseline'))
    for target in config['targets']:
        choices=selected['primary'][str(target)]
        for experiment in ['E1','E2']:
            choice=choices[experiment]
            if choice['status']!='selected':continue
            identity=choice['model_id']
            rules.append(dict(rule_id=f'{experiment}_primary_target{target:g}',experiment=experiment,model_id=identity,
                threshold=choice['threshold'],k=choice['k'],target=target,seed=42,role='primary' if target==.05 else 'secondary'))
            if experiment=='E2':
                for ablation in ['A','B']:
                    alternate=identity.replace('E2_C_','E2_'+ablation+'_')
                    c=selected['all_models'][alternate][str(target)]
                    if c['status']=='selected':
                        rules.append(dict(rule_id=f'E2_{ablation}_target{target:g}',experiment='E2',model_id=alternate,
                            threshold=c['threshold'],k=c['k'],target=target,seed=42,role='ablation'))
            if target==.05:
                for seed in [123,2026]:
                    alternate=identity.replace('_seed42',f'_seed{seed}')
                    c=selected['all_models'][alternate][str(target)]
                    if c['status']=='selected':rules.append(dict(rule_id=f'{experiment}_sensitivity_seed{seed}',
                        experiment=experiment,model_id=alternate,threshold=c['threshold'],k=c['k'],target=target,seed=seed,role='sensitivity'))
    inputs={}
    for folder in ['data','models','private']:
        for p in (root/folder).rglob('*'):
            if p.is_file():inputs[p.relative_to(root).as_posix()]=sha256(p.read_bytes())
    for name in ['candidate_grid.json','validation_candidates.csv','selected_candidates.json','training_group_weights.csv','environment.json']:
        inputs['results/'+name]=sha256((root/'results'/name).read_bytes())
    old=PROJECT/'runs/partial-real-full-01/models'
    baseline={p.relative_to(PROJECT).as_posix():sha256(p.read_bytes()) for p in old.glob('*') if p.is_file()}
    value=dict(schema_version='quality-v2',created_at=now(),config_hash=digest(config),code_hash=code_hash(),
        inputs=inputs,baseline_bundle_hashes=baseline,rules=rules,feature_schema=__import__('dt083.features',fromlist=['MODEL_FEATURES']).MODEL_FEATURES,
        primary_contrast=['E2_primary_target0.05','E1_primary_target0.05'],
        weighting='equal group/source/base/layout; equal mean recall ratio5 and ratio10; equal original/GZIP joint FPR',
        primary_seed=42,bootstrap_replicates=2000,bootstrap_seed=20261130,environment_versions=environment()['versions'],
        confirmation_opened=False,selected_primary=selected['primary'],
        source_partition_sha256=audit['source_partition_sha256'])
    dump_json(path,value)
    dump_json(root/'results/lock_commit.json',dict(sha256=sha256(path.read_bytes()),created_at=now()))
    progress['lock']=dict(status='DONE',finished=now(),code_hash=code_hash(),config_hash=digest(config),
        protocol_sha256=sha256(path.read_bytes()))
    dump_json(root/'results/progress.json',progress)
    print(f'quality-v2 lock: {len(rules)} predeclared rules; confirmation unopened',flush=True)
    return value


def verify_lock(root,config):
    from .pipeline import PROJECT,code_hash,digest
    path=root/'results/locked_protocol.json'
    commit=json.loads((root/'results/lock_commit.json').read_text())
    if sha256(path.read_bytes())!=commit['sha256']:raise ValueError('Decision lock checksum mismatch')
    value=json.loads(path.read_text())
    if value['code_hash']!=code_hash() or value['config_hash']!=digest(config):raise ValueError('Lock code/config mismatch')
    if value['environment_versions']!=environment()['versions']:raise ValueError('Lock environment mismatch')
    for relative,h in value['inputs'].items():
        if sha256(confined(root,relative).read_bytes())!=h:raise ValueError('Locked source/model/input changed')
    for relative,h in value['baseline_bundle_hashes'].items():
        if sha256(confined(PROJECT,relative).read_bytes())!=h:raise ValueError('V1 bundle changed')
    return value


def derive_confirmation(root,config):
    sources=load_partition(root,'confirmation_test',allow_confirmation=True)
    sub=root/'data/confirmation_corpus'
    if sub.exists():raise FileExistsError('Confirmation corpus exists; do not rebuild after opening confirmation')
    (sub/'data/manifests').mkdir(parents=True);(sub/'results').mkdir()
    for r in sources.to_dict('records'):
        path=confined(sub,r['path']);path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(confined(root,r['path']),path)
    sources.to_csv(sub/'data/manifests/source_inventory.csv',index=False)
    split=sources.copy();split['split']='confirmation_test';split.to_csv(sub/'data/manifests/splits_42.csv',index=False)
    derive(sub,dict(base_transforms=['original','gzip'],ratios=[0,.05,.1,.25,.5,1.],layouts=['head','middle','scattered'],
        region_seed=314159,scattered_regions=4,seeds=[42]))
    variants=read_jsonl(sub/'data/manifests/variants.jsonl')
    collections=dict(zip(sources.source_id,sources.collection))
    for r in variants:
        r['path']='data/confirmation_corpus/'+r['path'];r['partition']='confirmation_test'
        r['collection']=collections[r['source_id']]
    return pd.DataFrame(variants),read_jsonl(sub/'data/manifests/regions.jsonl')


def confirm(root,config,resume=False):
    from .pipeline import bundles_for
    locked=verify_lock(root,config)
    output=root/'results/confirmation_predictions.csv';receipt=root/'results/confirmation_commit.json'
    if output.exists() or (root/'results/confirmation_opened.json').exists():
        if not resume or not receipt.exists():raise ValueError('Confirmation already opened/incomplete; preserve results; no silent rerun')
        saved=json.loads(receipt.read_text())
        for relative,h in saved['outputs'].items():
            if sha256(confined(root,relative).read_bytes())!=h:raise ValueError('Saved confirmation output mismatch')
        return
    dump_json(root/'results/confirmation_opened.json',dict(time=now(),lock_sha256=sha256((root/'results/locked_protocol.json').read_bytes())))
    progress=json.loads((root/'results/progress.json').read_text())
    progress['confirmation']=dict(status='DOING',started=now(),lock_sha256=sha256((root/'results/locked_protocol.json').read_bytes()))
    dump_json(root/'results/progress.json',progress)
    files,regions=derive_confirmation(root,config)
    truth={}
    for r in regions:truth.setdefault(r['variant_id'],[]).append(r)
    bundles,_=bundles_for(root,config)
    records=[];traces=[];all_metrics=[];subgroups=[];uncertainty=[];decided=[]
    # Hash audit compares actual observed bytes; truth joins only after inference.
    development=pd.read_csv(root/'results/validation_segment_features.csv')
    training=pd.read_csv(root/'results/training_segment_bank.csv')
    known=set(development.segment_sha256)|set(training.segment_sha256)
    for rule in locked['rules']:
        start=perf_counter()
        for r in files.to_dict('records'):
            result,trace=infer_rule(root,r['path'],bundles[rule['model_id']],rule['threshold'],rule['k'])
            for segment in trace:
                if segment.get('segment_sha256') in known:raise ValueError('Confirmation segment hash seen in development')
                overlap=sum(max(0,min(segment['offset']+segment['length'],t['offset']+t['length'])-max(segment['offset'],t['offset'])) for t in truth.get(r['variant_id'],[]))
                traces.append(dict(rule_id=rule['rule_id'],variant_id=r['variant_id'],**segment,
                    encrypted_bytes_overlap=overlap,overlap_fraction=overlap/segment['length'] if segment['length'] else 0))
            records.append({**r,**rule,**result})
        part=pd.DataFrame([r for r in records if r['rule_id']==rule['rule_id']])
        alert=part.prediction=='encrypted_like'
        all_metrics.append({**rule,**metrics(part,alert),'inconclusive_rate':float((part.prediction=='inconclusive').mean())})
        conditional=part.loc[part.prediction!='inconclusive']
        try:
            decided.append(dict(rule_id=rule['rule_id'],excluded_inconclusive=len(part)-len(conditional),
                status='available',**metrics(conditional,conditional.prediction=='encrypted_like')))
        except ValueError:
            decided.append(dict(rule_id=rule['rule_id'],excluded_inconclusive=len(part)-len(conditional),
                status='missing_required_ratio_or_control_after_conditioning'))
        u=fpr_uncertainty(part,alert)
        u['rule_id']=rule['rule_id'];uncertainty.append(u)
        for field in ['requested_ratio','layout','source_type','base_transform','collection']:
            if field not in part:continue
            for value,cohort in part.groupby(field):
                positive=cohort.has_simulated_encryption
                subgroups.append(dict(rule_id=rule['rule_id'],field=field,value=value,files=len(cohort),
                    groups=cohort.source_group_id.nunique(),positive_files=int(positive.sum()),
                    alerts=int((cohort.prediction=='encrypted_like').sum()),
                    recall=float((cohort.loc[positive,'prediction']=='encrypted_like').mean()) if positive.any() else None,
                    fpr=float((cohort.loc[~positive,'prediction']=='encrypted_like').mean()) if (~positive).any() else None,
                    weighting='descriptive file observations; primary metrics use group/source/base/layout weighting'))
        print(f"confirmation {rule['rule_id']}: {len(part)} files, {perf_counter()-start:.2f}s",flush=True)
    predictions=pd.DataFrame(records)
    predictions.to_csv(output,index=False);write_jsonl(root/'results/confirmation_traces.jsonl',traces)
    pd.DataFrame(all_metrics).to_csv(root/'results/confirmation_metrics.csv',index=False)
    pd.DataFrame(subgroups).to_csv(root/'results/confirmation_subgroups.csv',index=False)
    pd.DataFrame(decided).to_csv(root/'results/confirmation_decided_metrics.csv',index=False)
    touches=pd.DataFrame(traces).groupby(['rule_id','variant_id']).encrypted_bytes_overlap.sum()
    errors=predictions.loc[(predictions.prediction=='encrypted_like')!=predictions.has_simulated_encryption].copy()
    errors['touched_encryption']=[touches.get((r.rule_id,r.variant_id),0)>0 for r in errors.itertuples()]
    errors['diagnostic']=np.where(~errors.has_simulated_encryption,'false_alert',
        np.where(errors.touched_encryption,'mixed_or_classifier_miss','sampling_miss'))
    errors.to_csv(root/'results/confirmation_error_cases.csv',index=False)
    pd.concat(uncertainty,ignore_index=True).to_csv(root/'results/fpr_uncertainty.csv',index=False)
    candidates={r['rule_id']:r for r in locked['rules']}
    e2,e1=locked['primary_contrast']
    if all(k in candidates for k in [e1,e2]):
        a=predictions.loc[predictions.rule_id==e2].set_index('variant_id').sort_index()
        b=predictions.loc[predictions.rule_id==e1].set_index('variant_id').loc[a.index]
        ci=paired_ci(a,a.prediction=='encrypted_like',b.prediction=='encrypted_like')
        ci.to_csv(root/'results/paired_group_ci.csv',index=False)
    else:dump_json(root/'results/no_primary_contrast.json',dict(reason='No feasible validation candidate; no invented contrast'))
    scenarios=[]
    for r in all_metrics:
        for prevalence in [.01,.05,.1]:
            tpr,fpr=r['primary_recall'],r['fpr_joint'];den=tpr*prevalence+fpr*(1-prevalence)
            scenarios.append(dict(rule_id=r['rule_id'],assumed_prevalence=prevalence,
                expected_precision=tpr*prevalence/den if den else None,observed_fpr_zero=fpr==0,
                interpretation='Bayes scenario only; zero observed FPR is not a 100% precision guarantee'))
    pd.DataFrame(scenarios).to_csv(root/'results/prevalence_scenarios.csv',index=False)
    benchmark(root,config,locked,files,bundles)
    final_report(root,config,locked)
    progress['confirmation'].update(status='DONE',finished=now())
    dump_json(root/'results/progress.json',progress)
    outputs={p.relative_to(root).as_posix():sha256(p.read_bytes()) for p in (root/'results').glob('*') if p.is_file() and p.name!='confirmation_commit.json'}
    dump_json(receipt,dict(time=now(),outputs=outputs,confirmation_opened=True,lock_sha256=sha256((root/'results/locked_protocol.json').read_bytes())))


def benchmark(root,config,locked,files,bundles):
    rules=[r for r in locked['rules'] if r['rule_id'] in locked['primary_contrast']]
    jobs=[(r,f,adaptive) for r in rules for f in files.to_dict('records') for adaptive in [False,True]]
    if not jobs:return
    for r,f,a in jobs[:2]:infer_rule(root,f['path'],bundles[r['model_id']],r['threshold'],r['k'],a)
    cpu=process_time();process=psutil.Process();rss=process.memory_info().rss;rows=[]
    rng=np.random.default_rng(20261130)
    for repeat in range(config['benchmark_repeats']):
        for index in rng.permutation(len(jobs)):
            r,f,a=jobs[index]
            result,_=infer_rule(root,f['path'],bundles[r['model_id']],r['threshold'],r['k'],a)
            rows.append(dict(rule_id=r['rule_id'],variant_id=f['variant_id'],adaptive=a,repeat=repeat,**result))
    frame=pd.DataFrame(rows)
    if (frame.actual_bytes_read>262144).any():raise ValueError('Benchmark read budget exceeded')
    for (_,_,_),part in frame.groupby(['rule_id','variant_id','repeat']):
        if part.prediction.nunique()!=1:raise ValueError('Monotone fixed/adaptive predictions differ')
    frame.to_csv(root/'results/benchmark_raw.csv',index=False)
    fixed=pd.read_csv(root/'results/confirmation_predictions.csv')[['rule_id','variant_id','prediction','actual_bytes_read']]
    matched=frame.loc[~frame.adaptive].merge(fixed,on=['rule_id','variant_id'],suffixes=('_benchmark','_confirmation'),validate='many_to_one')
    if not (matched.prediction_benchmark==matched.prediction_confirmation).all() or not (matched.actual_bytes_read_benchmark==matched.actual_bytes_read_confirmation).all():
        raise ValueError('Benchmark replay differs from locked confirmation')
    dump_json(root/'results/benchmark_protocol.json',dict(environment=environment(),repeats=config['benchmark_repeats'],
        warmup_files=2,order='seeded shuffle',cache='OS cache uncontrolled; no feature cache; actual byte reads each call',
        timing='open/stat/sampling/read/features/predict/stopping included; model load and input integrity audits excluded',
        cpu_seconds=process_time()-cpu,rss_before=rss,rss_after=process.memory_info().rss,rss_is_peak=False,
        io_threads=1,feature_threads=1,rf_threads=config['rf']['n_jobs']))


def final_report(root,config,locked):
    summary=pd.read_csv(root/'results/confirmation_metrics.csv')
    lines=['# Quality v2 confirmation results','',
        'Sources are new to development, but collection is Commons-only; no independent second collection domain.',
        'Primary seed 42; target 5%; target10 and sensitivity/ablations are secondary. All thresholds/rules were locked before confirmation.',
        '', '| rule | primary recall 5/10 | FPR original | FPR GZIP | status |', '| --- | --- | --- | --- | --- |']
    for r in summary.to_dict('records'):
        target=r.get('target');registered=pd.notna(target)
        feasible=registered and r['fpr_original']<=target and r['fpr_gzip']<=target
        status=(f'observed target {target:g} met' if feasible else f'observed target {target:g} not met') if registered else 'unconstrained E0 baseline'
        lines.append(f"| {r['rule_id']} | {r['primary_recall']:.4f} | {r['fpr_original']:.4f} | {r['fpr_gzip']:.4f} | {status} |")
    ci_path=root/'results/paired_group_ci.csv'
    if ci_path.exists():
        ci=pd.read_csv(ci_path);primary=ci.loc[ci.metric=='primary_recall'].iloc[0]
        e2=summary.loc[summary.rule_id=='E2_primary_target0.05'].iloc[0]
        met=e2.fpr_original<=.05 and e2.fpr_gzip<=.05
        supported=primary.lower_95>0 and met
        lines+=['',f'Primary E2-E1 recall delta: {primary.estimate:.4f}, paired group CI95% [{primary.lower_95:.4f}, {primary.upper_95:.4f}].',
            'Observed quality-improvement criterion met; population FPR control still requires inspecting uncertainty.' if supported else 'Quality improvement NOT confirmed under the registered criterion; report this negative/trade-off result.',
            'All paired FPR delta intervals are in paired_group_ci.csv. Group-any-alert binomial intervals are not file-FPR intervals.']
    else:lines+=['','No feasible primary pair was available from validation; no improvement claim.']
    lines+=['','See fpr_uncertainty.csv: a zero-event bootstrap interval is not proof that population FPR is zero.',
        'Prevalence scenarios are hypothetical Bayes calculations, not deployment precision measurements.',
        'Validation score caches are not latency measurements; only benchmark_raw.csv uses fresh real reads.',
        'Mixed labeling is a surrogate segment task; overlap below the fitting cutoff is excluded, not labeled negative.',
        'No threshold/model/source changes after confirmation. Further tuning requires a new independent holdout.']
    from sklearn.metrics import roc_curve,precision_recall_curve
    predictions=pd.read_csv(root/'results/confirmation_predictions.csv')
    trace=pd.DataFrame(read_jsonl(root/'results/confirmation_traces.jsonl'))
    curves=[]
    for rule in locked['rules']:
        if rule['rule_id'] not in locked['primary_contrast']:continue
        files=predictions.loc[predictions.rule_id==rule['rule_id']]
        part=trace.loc[trace.rule_id==rule['rule_id']]
        order=part.groupby('variant_id').score.apply(lambda v:sorted(v,reverse=True)[rule['k']-1] if len(v)>=rule['k'] else -1.)
        scores=files.variant_id.map(order).fillna(-1.)
        y=files.has_simulated_encryption.astype(int)
        fpr,tpr,thresholds=roc_curve(y,scores)
        for f,t,s in zip(fpr,tpr,thresholds):
            curves.append(dict(rule_id=rule['rule_id'],curve='ROC',x=float(f),y=float(t),score_threshold=float(s) if np.isfinite(s) else None))
        precision,recall,thresholds=precision_recall_curve(y,scores)
        for i,(p,r) in enumerate(zip(precision,recall)):
            curves.append(dict(rule_id=rule['rule_id'],curve='PR',x=float(r),y=float(p),score_threshold=float(thresholds[i]) if i<len(thresholds) else None))
    pd.DataFrame(curves).to_csv(root/'results/secondary_curve_points.csv',index=False)
    lines+=['','secondary_curve_points.csv: unweighted file-level ROC/PR descriptions; primary results remain group-balanced.',
        'These curves are generated after confirmation and MUST NOT be used to select new reported thresholds.']
    (root/'results/CONFIRMATION_RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
