"""Train-only mixed-label bank and source-balanced finite RF ablations."""
import json
from time import perf_counter
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from ..common import confined,dump_json,sha256
from ..partial_corpus import seal_regions,regions_for,restore_regions,write_jsonl
from ..features import MODEL_FEATURES,matrix
from ..benchmark import values_for
from ..sampling import candidate_offsets
from ..transforms import transform


def mixed_label(overlap,cutoff):
    if not 0<=overlap<=1 or cutoff not in [.25,.5]:raise ValueError('Invalid overlap/cutoff')
    if overlap==0:return 0
    return 1 if overlap>=cutoff else None


def group_weights(frame):
    if frame.empty or not set(frame.label).issubset({0,1}):raise ValueError('Missing/invalid training labels')
    result=pd.Series(0.,index=frame.index)
    for _,part in frame.groupby('source_group_id'):
        if part.label.nunique()!=2:raise ValueError('Each training group requires both classes')
        for _,cohort in part.groupby('label'):
            # Sources are equally weighted within group/class, independently of variant count.
            sources=cohort.source_id.nunique()
            for _,source in cohort.groupby('source_id'):
                result.loc[source.index]=.5/sources/len(source)
    return result


def make_bank(root,sources,length=65536):
    if set(sources.partition)!={'train'}:raise ValueError('Training loader accepts only train partition')
    rows=[];recovery=[];used=set();key=AESGCM.generate_key(bit_length=256)
    dump_json(root/'private/training_key.json',dict(key_hex=key.hex(),purpose='local mixed-training round-trip only'))
    overlaps=[0.,.125,.25,.375,.5,.75,1.]
    for source in sources.to_dict('records'):
        raw=confined(root,source['path']).read_bytes()
        if sha256(raw)!=source['source_sha256']:raise ValueError('Training source changed')
        for base in ['original','zip','gzip','bzip2']:
            data=transform(raw,base)[0]
            # Training views may overlap; they are never counted as independent
            # sources and every ablation has the same per-group fitting cap.
            positions=sorted(set(int(v) for v in np.linspace(0,len(data)-length,8))) if len(data)>=length else []
            for offset in positions:
                segment=data[offset:offset+length]
                for overlap in overlaps:
                    identity=f"{source['source_id']}__{base}__{offset}__{overlap:g}"
                    regions=regions_for(length,overlap,'middle',42)
                    sealed,metadata=seal_regions(segment,regions,key,identity,used)
                    if restore_regions(sealed,metadata,key)!=segment:raise ValueError('Training segment round-trip')
                    relative=f'data/training/{identity}.bin'
                    path=confined(root,relative);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(sealed)
                    recovery.append(dict(segment_id=identity,regions=metadata))
                    rows.append(dict(segment_id=identity,source_id=source['source_id'],source_group_id=source['source_group_id'],
                        base_transform=base,offset=offset,length=length,overlap_fraction=sum(n for _,n in regions)/length,
                        partition='train',path=relative,segment_sha256=sha256(sealed),
                        **values_for(sealed,MODEL_FEATURES['M2'],6)))
    write_jsonl(root/'private/training_recovery.jsonl',recovery)
    frame=pd.DataFrame(rows)
    if frame.empty:raise ValueError('No complete training segments')
    frame.to_csv(root/'results/training_segment_bank.csv',index=False)
    return frame


def fit_ablations(root,bank,config):
    if set(bank.partition)!={'train'}:raise ValueError('Attempt to fit outside train')
    (root/'results').mkdir(parents=True,exist_ok=True)
    models={};counts=[];weights=[];timings=[]
    cap=config['training_segments_per_group']
    if cap%4:raise ValueError('Ablation cap must be divisible by four')
    eligible=[];exclusions=[]
    for group,part in bank.groupby('source_group_id'):
        enough=(len(part.loc[(part.overlap_fraction==0)&(part.base_transform!='original')])>=cap//2 and
                len(part.loc[(part.overlap_fraction==1)&(part.base_transform=='original')])>=cap//2 and
                len(part.loc[(part.overlap_fraction==0)&(part.base_transform=='original')])>=cap//4 and
                len(part.loc[(part.overlap_fraction>=max(config['mixed_label_cutoffs']))&(part.overlap_fraction<1)])>=cap//4)
        if enough:eligible.append(group)
        else:exclusions.append(dict(source_group_id=group,reason='insufficient_matched_complete_segment_bank_for_all_ablations'))
    pd.DataFrame(exclusions,columns=['source_group_id','reason']).to_csv(root/'results/training_exclusions.csv',index=False)
    bank=bank.loc[bank.source_group_id.isin(eligible)].copy()
    if not len(eligible):raise ValueError('No matched eligible training groups')
    group_set=set(eligible)
    for cutoff in config['mixed_label_cutoffs']:
        labeled=bank.copy();labeled['label']=[mixed_label(v,cutoff) for v in labeled.overlap_fraction]
        for ablation in ['A','B','C']:
            selected=[]
            for group,part in labeled.groupby('source_group_id'):
                negatives=part.loc[(part.overlap_fraction==0)&((part.base_transform!='original') if ablation=='A' else True)]
                positives=part.loc[((part.overlap_fraction==1)&(part.base_transform=='original')) if ablation in ['A','B'] else (part.label==1)]
                if ablation=='C':
                    mixed=positives.loc[positives.overlap_fraction<1]
                    full=positives.loc[(positives.overlap_fraction==1)&(positives.base_transform=='original')]
                    buckets=[(negatives,cap//2),(mixed,cap//4),(full,cap//4)]
                else:buckets=[(negatives,cap//2),(positives,cap//2)]
                if ablation in ['B','C']:
                    buckets=[(negatives.loc[negatives.base_transform=='original'],cap//4),
                             (negatives.loc[negatives.base_transform!='original'],cap//4)]+buckets[1:]
                for bucket,n in buckets:
                    if len(bucket)<n:raise ValueError(f'Insufficient matched ablation samples in {group}/{ablation}')
                    # Hash ordering balances origins without choosing by feature values or scores.
                    bucket=bucket.assign(_order=bucket.segment_id.map(lambda s:sha256(('quality-v2-fit:'+s).encode())))
                    chosen=bucket.sort_values('_order').head(n)
                    selected.append(chosen)
            train=pd.concat(selected,ignore_index=True)
            if set(train.source_group_id)!=group_set:raise ValueError('Ablation group mismatch')
            train['label']=train.label.astype(int)
            train['sample_weight']=group_weights(train)
            if not np.allclose(train.groupby('source_group_id').sample_weight.sum(),1.):raise ValueError('Unbalanced group weights')
            if (train.groupby('source_id').size()>cap).any():raise ValueError('Per-source segment cap exceeded')
            for name in ['M1','M2']:
                for seed in config['model_seeds']:
                    model=RandomForestClassifier(random_state=seed,**{**config['rf'],'class_weight':None})
                    started=perf_counter()
                    model.fit(matrix(train,MODEL_FEATURES[name]),train.label,sample_weight=train.sample_weight)
                    identity=f'E2_{ablation}_{name}_overlap{cutoff:g}_seed{seed}'
                    bundle=dict(schema_version='quality-v2',task='mixed_simulated_encryption_segment',model_name=name,
                        model=model,features=MODEL_FEATURES[name],segment_kib=64,seed=seed,cutoff=cutoff,ablation=ablation)
                    path=root/f'models/{identity}.joblib';path.parent.mkdir(exist_ok=True);joblib.dump(bundle,path)
                    models[identity]=dict(path=path.relative_to(root).as_posix(),sha256=sha256(path.read_bytes()),
                        features=MODEL_FEATURES[name],seed=seed,cutoff=cutoff,ablation=ablation,task=bundle['task'],
                        training_sources=sorted(train.source_id.unique()),training_source_groups=sorted(group_set))
                    models[identity]['effective_class_weight']=None
                    timings.append(dict(model_id=identity,fit_seconds=perf_counter()-started,segments=len(train),groups=len(group_set)))
            for (group,label),part in train.groupby(['source_group_id','label']):
                weights.append(dict(ablation=ablation,cutoff=cutoff,source_group_id=group,label=label,samples=len(part),total_weight=float(part.sample_weight.sum())))
            for label,part in train.groupby('label'):
                counts.append(dict(ablation=ablation,cutoff=cutoff,label=label,samples=len(part),groups=part.source_group_id.nunique(),
                    excluded_low_overlap=int(((labeled.overlap_fraction>0)&(labeled.overlap_fraction<cutoff)).sum()),
                    total_bank=len(labeled),fit_total=len(train)))
            write_jsonl(root/f'results/training_ids_{ablation}_{cutoff:g}.jsonl',train[['segment_id','source_id','source_group_id','label','sample_weight']].to_dict('records'))
    pd.DataFrame(counts).to_csv(root/'results/training_label_counts.csv',index=False)
    pd.DataFrame(weights).to_csv(root/'results/training_group_weights.csv',index=False)
    pd.DataFrame(timings).to_csv(root/'results/fit_timings.csv',index=False)
    dump_json(root/'models/provenance.json',models)
    return models
