"""Synthetic fixtures test confirmation plumbing, never research claims."""
import json
from pathlib import Path
import pandas as pd
from dt083.common import dump_json,sha256
from dt083.quality_v2 import pipeline,confirmation


def test_confirmation_exports_metrics_ci_benchmark_and_resumes(tmp_path,monkeypatch):
    rules=[dict(rule_id=f'{e}_primary_target0.05',experiment=e,model_id=e,threshold=t,k=1,target=.05,seed=42,role='primary')
           for e,t in [('E1',8.1),('E2',7.)]]
    locked=dict(rules=rules,primary_contrast=[r['rule_id'] for r in rules[::-1]])
    dump_json(tmp_path/'results/locked_protocol.json',locked)
    dump_json(tmp_path/'results/progress.json',{'report':{'status':'DONE'}})
    pd.DataFrame(columns=['segment_sha256']).to_csv(tmp_path/'results/validation_segment_features.csv',index=False)
    pd.DataFrame(columns=['segment_sha256']).to_csv(tmp_path/'results/training_segment_bank.csv',index=False)
    records=[];regions=[]
    for group in ['a','b']:
        for base in ['original','gzip']:
            for ratio in [0,.05,.1,.25,.5,1.]:
                identity=f'{group}-{base}-{ratio}'
                raw=b'a'*65536 if ratio==0 else bytes(range(256))*256
                relative=f'data/fixture/{identity}.bin'
                path=tmp_path/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
                records.append(dict(variant_id=identity,source_id=group,source_group_id=group,source_type='txt',
                    base_transform=base,requested_ratio=ratio,layout='fixture',has_simulated_encryption=ratio>0,
                    size_bytes=len(raw),path=relative,partition='confirmation_test',collection='synthetic-unit-fixture'))
                if ratio>0:regions.append(dict(variant_id=identity,offset=0,length=65536))
    bundle=dict(model_name='B0',features=['entropy'],model=None,threshold=0.,segment_kib=64)
    monkeypatch.setattr(confirmation,'verify_lock',lambda *args:locked)
    monkeypatch.setattr(confirmation,'derive_confirmation',lambda *args:(pd.DataFrame(records),regions))
    monkeypatch.setattr(pipeline,'bundles_for',lambda *args:({'E1':bundle,'E2':bundle},{}))
    config={'benchmark_repeats':1,'rf':{'n_jobs':1}}
    confirmation.confirm(tmp_path,config)
    metrics=pd.read_csv(tmp_path/'results/confirmation_metrics.csv')
    assert list(metrics.primary_recall)==[0.,1.]
    assert (metrics.fpr_joint==0).all()
    ci=pd.read_csv(tmp_path/'results/paired_group_ci.csv')
    assert ci.loc[ci.metric=='primary_recall','estimate'].iloc[0]==1.
    uncertainty=pd.read_csv(tmp_path/'results/fpr_uncertainty.csv')
    assert (uncertainty.group_binomial_upper_95>0).all()
    before=sha256((tmp_path/'results/confirmation_predictions.csv').read_bytes())
    confirmation.confirm(tmp_path,config,resume=True)
    assert before==sha256((tmp_path/'results/confirmation_predictions.csv').read_bytes())
