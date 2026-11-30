"""Versioned rule overrides without changing a v1 model object."""
from time import perf_counter
import pandas as pd
from ..file_inference import infer_file
from ..features import MODEL_FEATURES,matrix
from ..benchmark import values_for
from ..common import confined,sha256
from ..sampling import candidate_offsets


def override_bundle(bundle,threshold):
    return {**bundle,'threshold':float(threshold)}


def infer_rule(root,path,bundle,threshold,k,adaptive=False):
    return infer_file(root,path,override_bundle(bundle,threshold),'adaptive' if adaptive else 'uniform',262144,
                      sampling_seed=271828,margin_bytes=0,required_positives=k)


def score_segments(root,files,bundles):
    """Development score cache; not a latency measurement. Batches predict_proba."""
    if set(files.partition)!= {'validation'}:raise PermissionError('Selection score cache accepts validation only')
    rows=[]
    for file in files.to_dict('records'):
        path=confined(root,file['path'])
        for offset in candidate_offsets(path.stat().st_size,65536,262144,'uniform'):
            with path.open('rb') as handle:handle.seek(offset);raw=handle.read(65536)
            if len(raw)!=65536:raise ValueError('Short development segment')
            rows.append(dict(variant_id=file['variant_id'],offset=offset,length=65536,
                segment_sha256=sha256(raw),**values_for(raw,MODEL_FEATURES['M2'],6)))
    features=pd.DataFrame(rows)
    if features.empty:raise ValueError('No development segments')
    scores=[]
    for identity,bundle in bundles.items():
        x=matrix(features,bundle['features'])
        values=x[:,0] if bundle['model_name']=='B0' else bundle['model'].predict_proba(x)[:,1]
        for r,score in zip(features[['variant_id','offset','length','segment_sha256']].to_dict('records'),values):
            scores.append(dict(**r,model_id=identity,score=float(score)))
    return features,pd.DataFrame(scores)
