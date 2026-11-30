import numpy as np
import pandas as pd
from dt083.quality_v2.uncertainty import binomial_interval,paired_ci,fpr_uncertainty


def files():
    return pd.DataFrame([dict(variant_id=f'{g}-{b}-{r}',source_group_id=str(g),source_id=str(g),base_transform=b,requested_ratio=r,has_simulated_encryption=r>0)
        for g in range(5) for b in ['original','gzip'] for r in [0,.05,.1,.25,.5,1]])


def test_zero_false_alerts_have_nonzero_group_upper_bound():
    f=files();a=f.has_simulated_encryption.to_numpy()
    summary=fpr_uncertainty(f,a,100)
    assert (summary.observed_file_fpr==0).all()
    assert (summary.group_binomial_upper_95>0).all()
    assert summary.zero_events_warning.all()
    lo,hi=binomial_interval(0,100)
    assert lo==0 and .03<hi<.04


def test_paired_improvement_keeps_entire_group():
    f=files();a=f.has_simulated_encryption.to_numpy();b=np.zeros(len(f),dtype=bool)
    ci=paired_ci(f,a,b,100)
    row=ci.loc[ci.metric=='primary_recall'].iloc[0]
    assert row.estimate==row.lower_95==row.upper_95==1.
