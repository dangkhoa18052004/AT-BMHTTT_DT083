import numpy as np
import pandas as pd
import pytest
from dt083.quality_v2.selection import aggregate,metrics,search,threshold_grid,group_balanced_rate
from dt083.quality_v2.data import load_partition


def dataset():
    rows=[]
    for group in ['a','b']:
        for base in ['original','gzip']:
            for ratio in [0,.05,.1,.25,.5,1.]:
                rows.append(dict(variant_id=f'{group}-{base}-{ratio}',source_id=group,source_group_id=group,
                    base_transform=base,requested_ratio=ratio,has_simulated_encryption=ratio>0))
    files=pd.DataFrame(rows)
    scores=pd.DataFrame([dict(variant_id=r['variant_id'],score=.6 if r['has_simulated_encryption'] else .4) for r in rows])
    return files,scores


def test_constrained_selection_and_one_segment_k2():
    files,scores=dataset()
    table,selected=search(files,scores,'model',[.3,.5,.9])
    choice=selected['0.05']
    assert choice['threshold']==.5 and choice['k']==1 and choice['primary_recall']==1
    assert not aggregate(files,scores,.5,2).any()
    no_alert=table.query('threshold == 0.9 and k==1').iloc[0]
    assert no_alert.primary_recall==0 and no_alert.fn==20


def test_no_feasible_missing_classes_and_extremes():
    files,scores=dataset()
    scores['score']=1.
    scores=pd.concat([scores,scores],ignore_index=True)
    _,selected=search(files,scores,'model',[.3,1.])
    assert selected['0.05']['status']=='no_feasible_candidate'
    with pytest.raises(ValueError):metrics(files.loc[files.has_simulated_encryption],np.zeros(20))
    with pytest.raises(ValueError):threshold_grid('B0',[np.nan])
    grid=threshold_grid('B0',[7.1,7.9,8.])
    assert max(grid)>8 and min(grid)==7.1
    assert max(threshold_grid('M1'))==1.


def test_equal_group_and_source_weight_not_row_weight():
    frame=pd.DataFrame(dict(source_group_id=['a']*20+['b'],source_id=['a']*20+['b'],base_transform=['original']*21))
    assert group_balanced_rate(frame,[1]*20+[0])==.5


def test_confirmation_loader_denied_before_read(tmp_path):
    with pytest.raises(PermissionError,match='Confirmation'):load_partition(tmp_path,'confirmation_test')
    files,scores=dataset();files['partition']='confirmation_test'
    with pytest.raises(PermissionError):search(files,scores,'model',[.5])
