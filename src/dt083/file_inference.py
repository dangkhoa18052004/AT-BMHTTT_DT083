"""File inference with on-demand feature extraction and fully counted reads."""
from time import perf_counter
import math
import pandas as pd
from .benchmark import values_for
from .common import confined, sha256
from .features import MODEL_FEATURES, matrix
from .sampling import candidate_offsets


def validate_bundle(bundle, segment_kib):
    name = bundle['model_name']
    if name not in MODEL_FEATURES or bundle['features'] != MODEL_FEATURES[name]:
        raise ValueError('Model feature schema mismatch')
    if bundle['segment_kib'] != segment_kib or not math.isfinite(bundle['threshold']):
        raise ValueError('Model size/threshold mismatch')


def infer_file(root, relative_path, bundle, sampler, budget_bytes, sampling_seed=42,
               margin_bytes=0, required_positives=1, reader=None):
    validate_bundle(bundle, bundle['segment_kib'])
    if required_positives not in [1, 2]:
        raise ValueError('Unsupported decision rule')
    started = perf_counter()
    trace, read_bytes, positives, predict_ms = [], 0, 0, 0.0
    reason, prediction = 'positions_exhausted', 'no_evidence'
    length = bundle['segment_kib'] * 1024
    try:
        path = confined(root, relative_path)
        size = path.stat().st_size
        positions = candidate_offsets(size, length, budget_bytes, sampler, sampling_seed, margin_bytes)
        if not positions:
            prediction = 'inconclusive'
            reason = 'budget_too_small' if budget_bytes < length else 'too_small'
        else:
            with path.open('rb') as handle:
                for step, offset in enumerate(positions, 1):
                    t = perf_counter()
                    if reader is None:
                        handle.seek(offset)
                        raw = handle.read(length)
                    else:
                        raw = reader(handle, offset, length)
                    read_bytes += len(raw)
                    if len(raw) != length:
                        trace.append(dict(step=step, offset=offset, length=len(raw), score=None,
                                          bytes_read=read_bytes, elapsed_ms=(perf_counter()-t)*1000))
                        prediction, reason = 'inconclusive', 'short_read'
                        break
                    values = values_for(raw, bundle['features'], 6)
                    x = matrix(pd.DataFrame([values]), bundle['features'])
                    t_predict = perf_counter()
                    score = float(x[0, 0]) if bundle['model_name'] == 'B0' else float(bundle['model'].predict_proba(x)[0, 1])
                    predict_ms += (perf_counter()-t_predict)*1000
                    positives += score >= bundle['threshold']
                    trace.append(dict(step=step, offset=offset, length=length, score=score,
                                      bytes_read=read_bytes, segment_sha256=sha256(raw),
                                      elapsed_ms=(perf_counter()-t)*1000))
                    if sampler == 'adaptive' and step >= 2 and positives >= required_positives:
                        prediction, reason = 'encrypted_like', 'positive_early_stop'
                        break
                else:
                    prediction = 'encrypted_like' if positives >= required_positives else 'no_evidence'
                    reason = 'budget_exhausted' if len(positions)*length == budget_bytes else 'positions_exhausted'
    except OSError as exc:
        prediction, reason = 'inconclusive', f'read_error:{type(exc).__name__}'
    for row in trace:
        row['stop_reason'] = reason
    return dict(prediction=prediction, stop_reason=reason, segments_read=len(trace),
                actual_bytes_read=read_bytes, unique_bytes_read=read_bytes,
                elapsed_ms=(perf_counter()-started)*1000, classifier_prediction_ms=predict_ms), trace
