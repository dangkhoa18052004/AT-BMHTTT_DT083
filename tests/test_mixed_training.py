import numpy as np
import pandas as pd
import pytest
from dt083.quality_v2.mixed_training import mixed_label,group_weights,fit_ablations


@pytest.mark.parametrize('cutoff',[.25,.5])
def test_mixed_boundaries(cutoff):
    assert mixed_label(0,cutoff)==0
    assert mixed_label(np.nextafter(cutoff,0),cutoff) is None
    assert mixed_label(cutoff,cutoff)==1 and mixed_label(1,cutoff)==1
    with pytest.raises(ValueError):mixed_label(-1,cutoff)


def test_group_class_weights_ignore_variant_count():
    frame=pd.DataFrame(dict(source_group_id=['a']*5+['b']*2,source_id=['s1','s1','s1','s2','s2','s3','s3'],label=[0,0,1,0,1,0,1]))
    frame['weight']=group_weights(frame)
    assert np.allclose(frame.groupby('source_group_id').weight.sum(),1)
    assert np.allclose(frame.groupby(['source_group_id','label']).weight.sum(),.5)
    assert frame.loc[0,'weight']==frame.loc[1,'weight']==.125


def test_ablations_matched_groups_caps_and_audits(tmp_path):
    rows=[]
    for g in ['a','b']:
        for base in ['original','gzip']:
            for i in range(8):
                for overlap in [0,.125,.25,.375,.5,.75,1]:
                    rows.append(dict(segment_id=f'{g}-{base}-{i}-{overlap}',source_id=g,source_group_id=g,partition='train',base_transform=base,
                        overlap_fraction=overlap,entropy=7+overlap,chi_square=200.,serial_correlation=0.,bit_one_ratio=.5,runs_z=0.,recompress_ratio=1.))
    bank=pd.DataFrame(rows)
    cfg=dict(training_segments_per_group=16,mixed_label_cutoffs=[.25,.5],model_seeds=[42],rf=dict(n_estimators=3,max_depth=2,n_jobs=1))
    models=fit_ablations(tmp_path,bank,cfg)
    assert len(models)==12
    counts=pd.read_csv(tmp_path/'results/training_label_counts.csv')
    assert set(counts.fit_total)=={32} and set(counts.groups)=={2}
    weights=pd.read_csv(tmp_path/'results/training_group_weights.csv')
    assert np.allclose(weights.groupby(['ablation','cutoff','source_group_id']).total_weight.sum(),1.)
    bank['partition']='confirmation_test'
    with pytest.raises(ValueError):fit_ablations(tmp_path,bank,cfg)
