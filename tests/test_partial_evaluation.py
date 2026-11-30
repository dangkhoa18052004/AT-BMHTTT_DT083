import pandas as pd
from dt083.partial_evaluation import file_metrics, paired_bootstrap


def test_inconclusive_positive_counts_as_miss():
    frame = pd.DataFrame(dict(has_simulated_encryption=[True, True, False],
        prediction=['encrypted_like', 'inconclusive', 'no_evidence'],
        source_group_id=['a', 'b', 'c'], actual_bytes_read=[64, 0, 64],
        elapsed_ms=[1., 0., 1.], segments_read=[1, 0, 1], touched_encryption=[True, False, False]))
    result = file_metrics(frame)
    assert result['recall'] == .5 and result['fn'] == 1 and result['n_samples'] == 3
    assert result['eligible_files'] == 2 and result['inconclusive_rate'] == 1/3


def test_paired_identical_predictions_keep_recall():
    records = []
    for sampler, bytes_read in [('uniform', 256), ('adaptive', 128)]:
        for i in range(4):
            records.append(dict(split_seed=42, segment_kib=64, model_id='B0', sampler=sampler,
                budget_bytes=256, variant_id=str(i), source_group_id=f'g{i//2}',
                has_simulated_encryption=bool(i%2), prediction='encrypted_like' if i%2 else 'no_evidence',
                actual_bytes_read=bytes_read, elapsed_ms=1., segments_read=2, touched_encryption=bool(i%2)))
    result = paired_bootstrap(pd.DataFrame(records), 10)
    recall = result.loc[result.metric == 'recall_delta'].iloc[0]
    assert recall.estimate == recall.lower_95 == recall.upper_95 == 0
    saved = result.loc[result.metric == 'mean_bytes_saved'].iloc[0]
    assert saved.estimate == saved.lower_95 == saved.upper_95 == 128
