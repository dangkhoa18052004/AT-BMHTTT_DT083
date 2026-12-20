"""Source isolation and partition-specific loading for quality-v2."""
import json
import io
import shutil
from pathlib import Path
import pandas as pd
from PIL import Image
from ..common import confined,dump_json,sha256
from ..partial_corpus import read_jsonl,write_jsonl
from ..source_import import import_sources,manifest_rows


def new_source_exclusion(raw,row):
    """Apply declared content-format eligibility before any model/test access."""
    kind=row['source_type']
    if kind in ['jpeg','png']:
        try:
            with Image.open(io.BytesIO(raw)) as image:
                actual=image.format
                expected={'jpeg':'JPEG','png':'PNG'}[kind]
                if actual!=expected:
                    return dict(source_id=row['source_id'],reason='actual_image_format_differs_from_declared_type',
                        declared_type=kind,actual_format=actual,sha256=row['sha256'])
                image.verify()
        except (OSError,ValueError,SyntaxError) as exc:
            return dict(source_id=row['source_id'],reason='unreadable_image',declared_type=kind,error=type(exc).__name__,sha256=row['sha256'])
    signatures={'pdf':b'%PDF-','ogg':b'OggS','webm':bytes.fromhex('1a45dfa3')}
    if kind in signatures and not raw.startswith(signatures[kind]):
        return dict(source_id=row['source_id'],reason='file_signature_differs_from_declared_type',declared_type=kind,sha256=row['sha256'])
    return None


def prepare_sources(root,config,project):
    old_manifest=Path(config['v1_manifest']).resolve()
    old=manifest_rows(old_manifest)
    if len(old)!=150:raise ValueError('Must audit all 150 v1 sources')
    new=[]
    if config['mode']=='confirmatory':
        new_manifest=Path(config['new_manifest']).resolve()
        new=manifest_rows(new_manifest)
    else:new_manifest=None
    input_dir=root/'data/import_input';input_dir.mkdir(parents=True,exist_ok=True)
    combined=[];origins={};exclusions=[]
    for kind,manifest,rows in [('v1',old_manifest,old),('new',new_manifest,new)]:
        for r in rows:
            if r['source_id'] in origins:raise ValueError('Cross-generation source identity')
            origins[r['source_id']]=kind
            raw=confined(manifest.parent,r['path']).read_bytes()
            if sha256(raw)!=r['sha256']:raise ValueError('Acquisition bytes changed')
            if kind=='new':
                reason=new_source_exclusion(raw,r)
                if reason is not None:
                    exclusions.append(reason)
                    continue
            relative=f"files/{r['source_id']}.{r['source_type']}"
            destination=confined(input_dir,relative);destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(raw)
            combined.append({**r,'path':relative})
    write_jsonl(input_dir/'manifest.jsonl',combined)
    write_jsonl(root/'results/source_content_exclusions.jsonl',exclusions)
    inventory=import_sources(root,input_dir/'manifest.jsonl')
    inventory['generation']=inventory.source_id.map(origins)
    old_groups=set(inventory.loc[inventory.generation=='v1','source_group_id'])
    inventory['partition']='excluded'
    old_training=pd.read_csv(project/'runs/partial-real-full-01/data/manifests/splits_42.csv')
    train_ids=set(old_training.loc[old_training.split=='train','source_id'])
    inventory.loc[inventory.generation=='v1','partition']='unused_v1'
    inventory.loc[inventory.source_id.isin(train_ids),'partition']='train'
    for r in inventory.loc[(inventory.generation=='new')&inventory.source_group_id.isin(old_groups)].to_dict('records'):
        exclusions.append(dict(source_id=r['source_id'],reason='near_duplicate_with_v1'))
    eligible=inventory.loc[(inventory.generation=='new')&~inventory.source_group_id.isin(old_groups)]
    if config['mode']=='confirmatory':
        groups=eligible[['source_group_id','source_type']].drop_duplicates('source_group_id').copy()
        if len(groups)<200:raise ValueError(f'Need >=200 new groups after old-source near-duplicate audit; got {len(groups)}')
        validation=set()
        for kind,part in groups.groupby('source_type'):
            ids=sorted(part.source_group_id,key=lambda g:sha256(('quality-v2-partition-20261130:'+g).encode()))
            validation.update(ids[:len(ids)//2])
        confirmation=set(groups.source_group_id)-validation
        if min(len(validation),len(confirmation))<100:raise ValueError('Need >=100 validation and >=100 confirmation groups')
        inventory.loc[eligible.index,'partition']=eligible.source_group_id.map(lambda g:'validation' if g in validation else 'confirmation_test')
    else:
        # Old sources may be reused only as explicitly exploratory development.
        selected=[]
        for _,part in inventory.groupby('source_type'):
            selected.extend(part.sort_values('source_id').head(config['smoke_sources_per_type']).index)
        inventory['partition']='unused_v1'
        chosen=inventory.loc[selected]
        for _,part in chosen.groupby('source_type'):
            ids=part.sort_values('source_id').index.tolist()
            n=max(1,len(ids)//3)
            inventory.loc[ids[:n],'partition']='validation'
            inventory.loc[ids[n:],'partition']='train'
    inventory['collection']=inventory.generation.map({'v1':'Commons-v1','new':'Commons-new-v2'})
    inventory.to_csv(root/'data/manifests/quality_sources.csv',index=False)
    write_jsonl(root/'results/source_exclusions.jsonl',exclusions)
    audit=dict(mode=config['mode'],all_v1_sources_checked=len(old),new_sources_supplied=len(new),
        content_format_exclusions=len([r for r in exclusions if r['reason']!='near_duplicate_with_v1']),
        partition_counts=inventory.groupby('partition').agg(sources=('source_id','size'),groups=('source_group_id','nunique')).to_dict('index'),
        confirmation_opened=False,primary_seed=42,source_kind='real-public',
        source_domains=['Commons'],domain_shift_other_collection_available=False,
        near_duplicate_heuristic='work/group identity, SHA256, image dHash<=4, shared aligned 64KiB chunks; not semantic proof',
        source_partition_sha256=sha256((root/'data/manifests/quality_sources.csv').read_bytes()),
        exploratory=config['mode']!='confirmatory')
    for field in ['source_id','source_group_id','source_sha256']:
        parts=[set(p[field]) for _,p in inventory.loc[inventory.partition.isin(['train','validation','confirmation_test'])].groupby('partition')]
        if any(a&b for i,a in enumerate(parts) for b in parts[i+1:]):raise ValueError('Cross-partition source/group/hash leakage')
    dump_json(root/'results/source_partition_audit.json',audit)
    return inventory


def load_partition(root,partition,allow_confirmation=False):
    if partition=='confirmation_test' and not allow_confirmation:
        raise PermissionError('Confirmation loader requires verified protocol lock')
    if partition not in ['train','validation','confirmation_test']:raise ValueError('Unknown partition')
    inventory=pd.read_csv(root/'data/manifests/quality_sources.csv')
    return inventory.loc[inventory.partition==partition].copy()
