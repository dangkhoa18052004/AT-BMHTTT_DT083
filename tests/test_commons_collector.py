import hashlib
import importlib.util
import json
from pathlib import Path
import pytest


def collector():
    spec=importlib.util.spec_from_file_location('collector_test',Path(__file__).parents[1]/'scripts/collect_commons.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_fetch_checks_plan_hash_size_origin_and_resumes(tmp_path,monkeypatch):
    module=collector()
    raw=b'controlled collector fixture'
    row=dict(source_id='one',path='files/one.bin',download_url='https://upload.wikimedia.org/fixture',
             size_bytes=len(raw),server_sha1=hashlib.sha1(raw).hexdigest())
    module.write_jsonl(tmp_path/'acquisition_plan.jsonl',[row])
    contract=dict(manifest_sha256=module.sha256((tmp_path/'acquisition_plan.jsonl').read_bytes()),planned_files=1)
    module.dump_json(tmp_path/'acquisition_contract.json',contract)
    calls=[]
    monkeypatch.setattr(module,'request',lambda *args:(calls.append(args) or raw))
    module.fetch(tmp_path)
    module.fetch(tmp_path)
    assert len(calls)==1
    assert module.read_jsonl(tmp_path/'manifest.jsonl')[0]['sha256']==module.sha256(raw)
    (tmp_path/'acquisition_plan.jsonl').write_text('{}\n')
    with pytest.raises(ValueError,match='changed'):module.fetch(tmp_path)
