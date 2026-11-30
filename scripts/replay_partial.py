"""Read the locked corpus again and compare semantic predictions and scores."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import pandas as pd
import numpy as np
from dt083.common import confined, dump_json, sha256
from dt083.partial_cli import check_lock, infer_split
from dt083.partial_corpus import read_jsonl

ROOT = Path(__file__).resolve().parents[1]


def replay(run):
    root = confined(ROOT/'runs', run)
    config = json.loads((root/'results/config.json').read_text())
    lock = check_lock(root, config)
    predicted, samples, _ = infer_split(root, config, 'test', lock['rules'])
    saved = pd.read_csv(root/'results/test/file_predictions.csv')
    keys = ['variant_id','split_seed','segment_kib','model_id','sampler','budget_bytes']
    fields = keys+['prediction','stop_reason','segments_read','actual_bytes_read','unique_bytes_read']
    a = saved[fields].sort_values(keys).reset_index(drop=True)
    b = predicted[fields].sort_values(keys).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b, check_dtype=False)
    trace_keys = keys+['step','offset','length']
    old = pd.DataFrame(read_jsonl(root/'results/test/samples.jsonl')).sort_values(trace_keys).reset_index(drop=True)
    new = pd.DataFrame(samples).sort_values(trace_keys).reset_index(drop=True)
    pd.testing.assert_frame_equal(old[trace_keys], new[trace_keys], check_dtype=False)
    if not np.allclose(old.score, new.score, atol=1e-12, rtol=0, equal_nan=True):
        raise ValueError('Replay scores differ')
    result = dict(run=run, locked_inputs=True, file_predictions=len(a), segments=len(old),
                  semantic_predictions_identical=True, scores_identical_within_absolute_tolerance=1e-12,
                  semantic_predictions_sha256=sha256(a.to_csv(index=False).encode()),
                  note='Reads locked saved corpus; excludes elapsed timing from equality check. Rebuild ciphertext differs.')
    dump_json(root/'results/replay_verification.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    replay(parser.parse_args().run)
