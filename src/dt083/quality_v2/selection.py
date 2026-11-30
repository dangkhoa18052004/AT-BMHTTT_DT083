"""FPR-constrained file selection. No paths or confirmation loaders accepted."""
import math
import numpy as np
import pandas as pd


def group_balanced_rate(frame, event):
    """Equal groups -> sources -> bases -> layouts; input already has one ratio."""
    if frame.empty:
        raise ValueError('Missing metric cohort')
    data=frame.copy()
    data['_event']=np.asarray(event,dtype=float)
    for keys in [['source_group_id','source_id','base_transform'],['source_group_id','source_id'],['source_group_id']]:
        data=data.groupby(keys,as_index=False)._event.mean()
    return float(data._event.mean())


def metrics(files, alert):
    if len(files)!=len(alert):raise ValueError('Mismatched predictions')
    frame=files.copy();frame['_alert']=np.asarray(alert,dtype=bool)
    result={}
    for ratio in [.05,.1,.25,.5,1.]:
        part=frame.loc[np.isclose(frame.requested_ratio,ratio)]
        result[f'recall_{ratio:g}']=group_balanced_rate(part,part._alert)
    for base in ['original','gzip']:
        part=frame.loc[(frame.base_transform==base)&~frame.has_simulated_encryption]
        result[f'fpr_{base}']=group_balanced_rate(part,part._alert)
    result['primary_recall']=(result['recall_0.05']+result['recall_0.1'])/2
    result['total_recall']=float(np.mean([result[f'recall_{r:g}'] for r in [.05,.1,.25,.5,1.]]))
    result['fpr_joint']=(result['fpr_original']+result['fpr_gzip'])/2
    y=frame.has_simulated_encryption.to_numpy(dtype=bool);p=frame._alert.to_numpy()
    result.update(tp=int((p&y).sum()),fp=int((p&~y).sum()),tn=int((~p&~y).sum()),fn=int((~p&y).sum()),
        files=len(frame),groups=int(frame.source_group_id.nunique()),prevalence=float(y.mean()))
    tp,fp,fn=result['tp'],result['fp'],result['fn']
    result['file_observation_precision']=tp/(tp+fp) if tp+fp else 0.
    result['file_observation_f1']=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.
    return result


def aggregate(files,segments,threshold,k):
    if not math.isfinite(threshold) or k not in [1,2]:raise ValueError('Invalid threshold/k')
    if files.variant_id.duplicated().any():raise ValueError('Duplicate file IDs')
    if not set(segments.variant_id).issubset(files.variant_id):raise ValueError('Unrecognized score ID')
    if not np.isfinite(segments.score.to_numpy()).all():raise ValueError('Nonfinite score')
    counts=segments.loc[segments.score>=threshold].groupby('variant_id').size()
    return files.variant_id.map(counts).fillna(0).to_numpy()>=k


def threshold_grid(model_name,train_scores=None):
    if model_name!='B0':return [round(v,2) for v in np.arange(.30,.951,.05)]+[1.]
    values=np.asarray(train_scores,dtype=float)
    if not len(values) or not np.isfinite(values).all():raise ValueError('B0 needs finite train/development scores')
    if ((values<0)|(values>8+1e-10)).any():raise ValueError('B0 entropy outside domain')
    return sorted(set(np.quantile(values,np.linspace(0,1,101)).tolist()+[float(np.nextafter(values.max(),np.inf))]))


def search(files,segments,model_id,thresholds,targets=(.05,.1)):
    if 'partition' in files and set(files.partition)!={'validation'}:
        raise PermissionError('Candidate selection accepts validation only')
    candidates=[]
    for threshold in thresholds:
        for k in [1,2]:
            alert=aggregate(files,segments,threshold,k)
            candidates.append(dict(candidate_id=f'{model_id}:t={threshold:.17g}:k={k}',model_id=model_id,
                threshold=float(threshold),k=k,**metrics(files,alert)))
    table=pd.DataFrame(candidates)
    selected={}
    for target in targets:
        feasible=table.loc[(table.fpr_original<=target)&(table.fpr_gzip<=target)]
        if feasible.empty:
            selected[str(target)]=dict(status='no_feasible_candidate',target=target)
        else:
            best=feasible.sort_values(['primary_recall','total_recall','fpr_joint','candidate_id'],
                ascending=[False,False,True,True]).iloc[0].to_dict()
            selected[str(target)]=dict(status='selected',target=target,**best)
    return table,selected


def choose_model(selections,target):
    choices=[s[str(target)] for s in selections if s[str(target)]['status']=='selected']
    if not choices:return dict(status='no_feasible_candidate',target=target)
    return sorted(choices,key=lambda c:(-c['primary_recall'],-c['total_recall'],c['fpr_joint'],c['candidate_id']))[0]
