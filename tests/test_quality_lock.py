import json
import pytest
from dt083.common import dump_json,sha256,environment
from dt083.quality_v2.confirmation import lock,verify_lock
from dt083.quality_v2.inference import override_bundle,infer_rule
from dt083.quality_v2.pipeline import validate_config


def test_exploratory_cannot_lock_or_open_confirmation(tmp_path):
    with pytest.raises(ValueError,match='Exploratory'):lock(tmp_path,{'mode':'exploratory'})
    with pytest.raises(FileNotFoundError):verify_lock(tmp_path,{})


def test_rule_override_keeps_old_bundle_and_monotone_equality(tmp_path):
    bundle=dict(model_name='B0',features=['entropy'],threshold=8.,segment_kib=64,model=None)
    overridden=override_bundle(bundle,0.)
    assert bundle['threshold']==8. and overridden['threshold']==0.
    (tmp_path/'sample').write_bytes(bytes(range(256))*2048)
    for k in [1,2]:
        fixed,ftrace=infer_rule(tmp_path,'sample',bundle,0.,k)
        adaptive,atrace=infer_rule(tmp_path,'sample',bundle,0.,k,True)
        assert fixed['prediction']==adaptive['prediction']=='encrypted_like'
        assert len(atrace)==2 and len(ftrace)==4
        assert adaptive['actual_bytes_read']==131072


def test_lock_rejects_rule_and_input_tampering(tmp_path,monkeypatch):
    from dt083.quality_v2 import pipeline
    monkeypatch.setattr(pipeline,'code_hash',lambda:'stable')
    config={'fixture':True}
    (tmp_path/'input').write_bytes(b'original')
    value=dict(code_hash='stable',config_hash=pipeline.digest(config),environment_versions=environment()['versions'],
        inputs={'input':sha256(b'original')},baseline_bundle_hashes={})
    path=tmp_path/'results/locked_protocol.json';dump_json(path,value)
    dump_json(tmp_path/'results/lock_commit.json',dict(sha256=sha256(path.read_bytes())))
    assert verify_lock(tmp_path,config)['code_hash']=='stable'
    (tmp_path/'input').write_bytes(b'changed')
    with pytest.raises(ValueError,match='input changed'):verify_lock(tmp_path,config)
    (tmp_path/'input').write_bytes(b'original')
    value['rules']=[dict(threshold=.1)];dump_json(path,value)
    with pytest.raises(ValueError,match='checksum'):verify_lock(tmp_path,config)
