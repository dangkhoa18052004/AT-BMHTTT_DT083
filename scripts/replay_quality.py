"""Replay v2 validation scores/selected decisions and check v1 preservation."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined,dump_json,sha256
from dt083.quality_v2.pipeline import bundles_for,code_hash,digest
from dt083.quality_v2.inference import score_segments
from dt083.quality_v2.selection import aggregate,metrics
from dt083.partial_corpus import read_jsonl
ROOT=Path(__file__).resolve().parents[1]


def replay(run):
    root=confined(ROOT/'runs',run);config=json.loads((root/'results/config.json').read_text())
    progress=json.loads((root/'results/progress.json').read_text())
    for stage in ['prepare','derive_validation','baseline_select','train','select','report']:
        r=progress[stage]
        if r['status']!='DONE' or r['code_hash']!=code_hash() or r['config_hash']!=digest(config):raise ValueError('Replay revision/config/stage mismatch')
        for relative,h in r['outputs'].items():
            if sha256(confined(root,relative).read_bytes())!=h:raise ValueError('Stage output changed')
    reference=json.loads((ROOT/'runs/quality-v2-development-audit-01/results/baseline_reference.json').read_text())
    for relative,h in reference['checksums'].items():
        if sha256(confined(ROOT,relative).read_bytes())!=h:raise ValueError('V1 artifact changed during v2')
    files=pd.DataFrame(read_jsonl(root/'data/manifests/validation_variants.jsonl'))
    bundles,_=bundles_for(root,config)
    features,scores=score_segments(root,files,bundles)
    saved=pd.read_csv(root/'results/validation_scores.csv',float_precision='round_trip')
    keys=['model_id','variant_id','offset','length']
    a=saved.sort_values(keys).reset_index(drop=True);b=scores.sort_values(keys).reset_index(drop=True)
    pd.testing.assert_frame_equal(a[keys],b[keys],check_dtype=False)
    if not np.allclose(a.score,b.score,atol=1e-12,rtol=0):raise ValueError('Validation score replay differs')
    selected=json.loads((root/'results/selected_candidates.json').read_text())
    checks=0
    for identity,targets in selected['all_models'].items():
        for c in targets.values():
            if c['status']!='selected':continue
            old=aggregate(files,saved.loc[saved.model_id==identity],c['threshold'],c['k'])
            new=aggregate(files,scores.loc[scores.model_id==identity],c['threshold'],c['k'])
            if not np.array_equal(old,new):raise ValueError('Decision replay differs')
            checks+=1
    result=dict(run=run,partition='validation only',confirmation_opened=False,score_rows=len(scores),
        selected_decision_checks=checks,absolute_score_tolerance=1e-12,v1_all_reference_hashes_unchanged=True,
        note='Actual validation bytes/features/predictions replay; not cached-feature latency')
    dump_json(root/'results/replay_verification.json',result);print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);replay(p.parse_args().run)
