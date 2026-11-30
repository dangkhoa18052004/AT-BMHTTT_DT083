"""Audit observed segment hashes across baseline and partial validation/test."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined, dump_json
from dt083.partial_corpus import read_jsonl

ROOT = Path(__file__).resolve().parents[1]


def audit(run):
    root = confined(ROOT/'runs', run)
    seen = {}
    observations = 0
    def register(seed, checksum, split):
        nonlocal observations
        observations += 1
        assigned = seen.setdefault((seed, checksum), set())
        assigned.add(split)
        if len(assigned) > 1:
            raise ValueError(f'Segment leakage: seed={seed} hash={checksum} splits={sorted(assigned)}')
    for row in read_jsonl(root/'data/manifests/baseline_segment_hashes.jsonl'):
        register(row['split_seed'], row['segment_sha256'], row['split'])
    for split in ['validation', 'test']:
        paths = sorted((root/f'results/{split}').glob('samples*.jsonl'))
        if not paths:
            raise ValueError(f'Missing {split} traces')
        for path in paths:
            for row in read_jsonl(path):
                if 'segment_sha256' in row:
                    register(row['split_seed'], row['segment_sha256'], split)
    result = dict(run=run, observed_segment_rows=observations, unique_seed_hash_pairs=len(seen),
                  cross_split_segment_hash_leakage=False,
                  scope='Observed baseline training/validation and all saved partial validation candidate/test reads; not unseen offsets')
    dump_json(root/'results/segment_leakage_audit.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    audit(parser.parse_args().run)
