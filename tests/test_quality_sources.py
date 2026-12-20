import json
import os
from pathlib import Path
import pandas as pd
import pytest
from dt083.common import sha256
from dt083.partial_corpus import write_jsonl
from dt083.quality_v2.data import prepare_sources,load_partition


def test_mislabeled_image_is_excluded_without_rewriting_v1_importer():
    import io
    from PIL import Image
    from dt083.quality_v2.data import new_source_exclusion
    data=io.BytesIO()
    Image.new('RGB',(16,16),(10,20,30)).save(data,format='PNG')
    raw=data.getvalue()
    row=dict(source_id='fixture',source_type='jpeg',sha256=sha256(raw))
    exclusion=new_source_exclusion(raw,row)
    assert exclusion['reason']=='actual_image_format_differs_from_declared_type'
    assert exclusion['actual_format']=='PNG' and exclusion['declared_type']=='jpeg'
    assert row['source_type']=='jpeg'
    assert new_source_exclusion(raw,{**row,'source_type':'png'}) is None


def test_partition_excludes_all_v1_and_exact_alias_before_holdout(tmp_path):
    old=tmp_path/'old';new=tmp_path/'new';old.mkdir();new.mkdir()
    def rows(directory,prefix,count):
        result=[]
        for i in range(count):
            raw=os.urandom(64)
            (directory/f'{i}.txt').write_bytes(raw)
            result.append(dict(source_id=f'{prefix}{i}',source_group_id=f'{prefix}{i}',work_id=f'{prefix}{i}',
                path=f'{i}.txt',sha256=sha256(raw),size_bytes=len(raw),source_type='txt',
                source_url=f'https://example.org/{prefix}{i}',license='CC0',creator='fixture',
                license_url='https://creativecommons.org/publicdomain/zero/1.0/',access_date='2026-11-30',encryption_status='unknown'))
        return result
    original=rows(old,'old',150);fresh=rows(new,'new',201)
    # New identity aliases old content: it must not become confirmation evidence.
    raw=(old/'0.txt').read_bytes();(new/'0.txt').write_bytes(raw);fresh[0]['sha256']=sha256(raw)
    write_jsonl(old/'manifest.jsonl',original);write_jsonl(new/'manifest.jsonl',fresh)
    project=tmp_path/'project';split=project/'runs/partial-real-full-01/data/manifests/splits_42.csv'
    split.parent.mkdir(parents=True)
    pd.DataFrame(dict(source_id=[f'old{i}' for i in range(150)],split=['train']*75+['test']*75)).to_csv(split,index=False)
    config=dict(mode='confirmatory',v1_manifest=str(old/'manifest.jsonl'),new_manifest=str(new/'manifest.jsonl'))
    root=tmp_path/'run'
    frame=prepare_sources(root,config,project)
    counts=frame.groupby('partition').source_group_id.nunique()
    assert counts['train']==75 and counts['validation']==100 and counts['confirmation_test']==100
    assert not frame.loc[frame.partition=='confirmation_test','source_id'].str.startswith('old').any()
    assert 'new0' not in frame.source_id.values
    for name in ['train','validation','confirmation_test']:
        cohort=set(frame.loc[frame.partition==name,'source_group_id'])
        others=set(frame.loc[frame.partition.isin({'train','validation','confirmation_test'}-{name}),'source_group_id'])
        assert not cohort & others
    with pytest.raises(PermissionError):load_partition(root,'confirmation_test')
