"""Paired group bootstrap and explicit zero-event uncertainty."""
import numpy as np
import pandas as pd
from scipy.stats import beta
from .selection import metrics,group_balanced_rate


def binomial_interval(successes,total,alpha=.05):
    if not 0<=successes<=total or total<=0:raise ValueError('Invalid binomial counts')
    lower=0. if successes==0 else float(beta.ppf(alpha/2,successes,total-successes+1))
    upper=1. if successes==total else float(beta.ppf(1-alpha/2,successes+1,total-successes))
    return lower,upper


def group_vectors(files,alert):
    """One row per group; same source/base/layout weighting as selection."""
    frame=files.copy();frame['_alert']=np.asarray(alert,dtype=bool)
    vectors=[]
    for group,part in frame.groupby('source_group_id'):
        row=dict(source_group_id=group)
        for ratio in [.05,.1,.25,.5,1.]:
            subset=part.loc[np.isclose(part.requested_ratio,ratio)]
            row[f'recall_{ratio:g}']=group_balanced_rate(subset,subset._alert)
        for base in ['original','gzip']:
            subset=part.loc[(part.base_transform==base)&~part.has_simulated_encryption]
            row[f'fpr_{base}']=group_balanced_rate(subset,subset._alert)
        row['primary_recall']=(row['recall_0.05']+row['recall_0.1'])/2
        row['fpr_joint']=(row['fpr_original']+row['fpr_gzip'])/2
        vectors.append(row)
    return pd.DataFrame(vectors).set_index('source_group_id')


def paired_ci(files,first,second,replicates=2000,seed=20261130):
    a=group_vectors(files,first);b=group_vectors(files,second).loc[a.index]
    rng=np.random.default_rng(seed);draws=rng.integers(0,len(a),(replicates,len(a)))
    rows=[]
    for metric in ['primary_recall','fpr_original','fpr_gzip','fpr_joint']:
        delta=a[metric].to_numpy()-b[metric].to_numpy()
        samples=delta[draws].mean(axis=1)
        rows.append(dict(metric=metric,estimate=float(delta.mean()),lower_95=float(np.quantile(samples,.025)),
            upper_95=float(np.quantile(samples,.975)),groups=len(a),replicates=replicates,valid_replicates=replicates))
    return pd.DataFrame(rows)


def fpr_uncertainty(files,alert,replicates=2000,seed=20261130):
    vectors=group_vectors(files,alert)
    rng=np.random.default_rng(seed);draws=rng.integers(0,len(vectors),(replicates,len(vectors)))
    frame=files.copy();frame['_alert']=np.asarray(alert,dtype=bool)
    rows=[]
    for base in ['original','gzip']:
        values=vectors[f'fpr_{base}'].to_numpy();samples=values[draws].mean(axis=1)
        controls=frame.loc[(frame.base_transform==base)&~frame.has_simulated_encryption]
        events=controls.groupby('source_group_id')._alert.any()
        count=int(events.sum());lo,hi=binomial_interval(count,len(events))
        rows.append(dict(control=base,observed_file_fpr=float(values.mean()),
            bootstrap_file_lower_95=float(np.quantile(samples,.025)),bootstrap_file_upper_95=float(np.quantile(samples,.975)),
            group_any_false_alert=count/len(events),groups_with_false_alert=count,groups=len(events),
            group_binomial_lower_95=lo,group_binomial_upper_95=hi,
            zero_events_warning=count==0,
            interpretation='Group binomial interval concerns at-least-one alert per group, not file-FPR CI; bootstrap zero events may degenerate'))
    return pd.DataFrame(rows)
