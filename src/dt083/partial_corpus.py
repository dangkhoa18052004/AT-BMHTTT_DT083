"""Controlled, length-preserving partial encryption of managed copies only."""
import json
import math
import os
import random
from pathlib import Path

import pandas as pd
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .common import confined, dump_json, sha256
from .corpus import generate, validate_inventory
from .splits import make_splits, assert_no_leakage
from .transforms import transform

SCHEMA = 'partial-v1'


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w', encoding='utf-8') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
    temporary.replace(path)


def read_jsonl(path):
    with Path(path).open(encoding='utf-8') as handle:
        return [json.loads(line) for line in handle if line.strip()]


def regions_for(size, ratio, layout, seed, scattered_regions=4):
    if size < 0 or not 0 <= ratio <= 1 or scattered_regions < 1:
        raise ValueError('Invalid region configuration')
    target = math.floor(ratio * size)
    if ratio > 0 and target == 0:
        raise ValueError('positive_ratio_rounds_to_zero')
    if target == 0:
        return []
    if target == size:
        return [(0, size)]
    if layout == 'head':
        return [(0, target)]
    if layout == 'middle':
        return [((size - target) // 2, target)]
    if layout != 'scattered':
        raise ValueError('Unknown layout')
    # Locked adjustment: use min(configured count, encrypted byte count).
    count = min(scattered_regions, target)
    lengths = [target // count + (i < target % count) for i in range(count)]
    rng = random.Random(seed)
    # Weak composition of clear bytes; zero gaps are legal (adjacent regions).
    cuts = sorted(rng.randrange(size - target + 1) for _ in range(count))
    gaps = [b - a for a, b in zip([0] + cuts, cuts + [size - target])]
    position = gaps[0]
    result = []
    for i, length in enumerate(lengths):
        result.append((position, length))
        position += length + gaps[i + 1]
    return result


def seal_regions(raw, regions, key, variant_id, used_nonces):
    output = bytearray(raw)
    metadata = []
    end = 0
    for index, (offset, length) in enumerate(regions):
        if offset < end or length <= 0 or offset + length > len(raw):
            raise ValueError('Overlapping or out-of-bounds region')
        nonce = os.urandom(12)
        while nonce in used_nonces:
            nonce = os.urandom(12)
        used_nonces.add(nonce)
        aad = json.dumps([SCHEMA, variant_id, offset, length], separators=(',', ':'))
        sealed = AESGCM(key).encrypt(nonce, raw[offset:offset + length], aad.encode())
        output[offset:offset + length] = sealed[:-16]
        metadata.append(dict(region_id=index, offset=offset, length=length,
                             nonce_hex=nonce.hex(), tag_hex=sealed[-16:].hex(), aad=aad))
        end = offset + length
    return bytes(output), metadata


def restore_regions(raw, metadata, key):
    output = bytearray(raw)
    for region in metadata:
        start, length = region['offset'], region['length']
        output[start:start + length] = AESGCM(key).decrypt(
            bytes.fromhex(region['nonce_hex']),
            raw[start:start + length] + bytes.fromhex(region['tag_hex']), region['aad'].encode())
    return bytes(output)


def prepare(root, config):
    if config['source_kind'] == 'imported':
        from .source_import import import_sources
        inventory = import_sources(root, config['source_manifest'])
    else:
        inventory = generate(root, config['corpus'])
        inventory['schema_version'] = SCHEMA
        inventory['provenance_id'] = 'synthetic-v1'
        inventory.to_csv(root/'data/manifests/source_inventory.csv', index=False)
        dump_json(root/'data/manifests/provenance.json', {
            'synthetic-v1': {'kind': 'synthetic', 'license': 'CC0-1.0',
                             'limitation': 'procedural families; not independent real documents'}})
    for seed in config['seeds']:
        split = make_splits(inventory, seed)
        split['split_seed'] = seed
        split.to_csv(root/f'data/manifests/splits_{seed}.csv', index=False)
    return inventory


def derive(root, config):
    manifest = root/'data/manifests/variants.jsonl'
    if manifest.exists():
        raise FileExistsError('Partial corpus exists; use another run')
    inventory = pd.read_csv(root/'data/manifests/source_inventory.csv', keep_default_na=False)
    validate_inventory(root, inventory)
    key = AESGCM.generate_key(bit_length=256)
    dump_json(root/'private/partial_key.json', {'key_hex': key.hex(), 'schema_version': SCHEMA})
    (root/'data/derived').mkdir(parents=True, exist_ok=True)
    variants, truth, recovery, exclusions = [], [], [], []
    nonces = set()
    for source in inventory.to_dict('records'):
        original = confined(root, source['path']).read_bytes()
        for base in config['base_transforms']:
            raw, _ = transform(original, base)
            for ratio in config['ratios']:
                layouts = ['control'] if ratio == 0 else ['full'] if ratio == 1 else config['layouts']
                for layout in layouts:
                    identity = f"{source['source_id']}__{base}__{ratio:g}__{layout}"
                    region_seed = int(sha256(f"{config['region_seed']}:{identity}".encode())[:16], 16)
                    try:
                        regions = regions_for(len(raw), ratio, layout, region_seed, config['scattered_regions'])
                    except ValueError as exc:
                        exclusions.append(dict(source_id=source['source_id'], variant_id=identity, reason=str(exc)))
                        continue
                    data, metadata = seal_regions(raw, regions, key, identity, nonces)
                    if restore_regions(data, metadata, key) != raw:
                        raise ValueError('Partial round-trip failed')
                    cursor = 0
                    for offset, length in regions:
                        if data[cursor:offset] != raw[cursor:offset]:
                            raise ValueError('Clear bytes changed')
                        cursor = offset + length
                    if data[cursor:] != raw[cursor:] or len(data) != len(raw):
                        raise ValueError('Length/clear-byte invariant failed')
                    path = f'data/derived/{identity}.bin'
                    confined(root, path).write_bytes(data)
                    variants.append(dict(schema_version=SCHEMA, variant_id=identity,
                        **{k: source[k] for k in ['source_id', 'source_group_id', 'source_type']},
                        base_transform=base, base_sha256=sha256(raw), variant_sha256=sha256(data),
                        size_bytes=len(data), path=path, requested_ratio=ratio,
                        actual_ratio=sum(length for _, length in regions)/len(raw) if raw else 0,
                        layout=layout, has_simulated_encryption=bool(regions),
                        actual_regions=len(regions)))
                    truth.extend(dict(variant_id=identity, region_id=i, offset=o, length=n)
                                 for i, (o, n) in enumerate(regions))
                    recovery.append(dict(variant_id=identity, regions=metadata))
    write_jsonl(manifest, variants)
    write_jsonl(root/'data/manifests/regions.jsonl', truth)
    write_jsonl(root/'private/recovery.jsonl', recovery)
    pd.DataFrame(exclusions, columns=['source_id', 'variant_id', 'reason']).to_csv(root/'results/exclusions.csv', index=False)
    validate_inventory(root, inventory)
    return verify(root, config)


def verify(root, config):
    inventory = pd.read_csv(root/'data/manifests/source_inventory.csv', keep_default_na=False)
    validate_inventory(root, inventory)
    variants = read_jsonl(root/'data/manifests/variants.jsonl')
    truth = read_jsonl(root/'data/manifests/regions.jsonl')
    recovery = {r['variant_id']: r['regions'] for r in read_jsonl(root/'private/recovery.jsonl')}
    key = bytes.fromhex(json.loads((root/'private/partial_key.json').read_text())['key_hex'])
    nonce_list = []
    for row in variants:
        data = confined(root, row['path']).read_bytes()
        if len(data) != row['size_bytes'] or sha256(data) != row['variant_sha256']:
            raise ValueError('Variant changed')
        metadata = recovery[row['variant_id']]
        public = [dict(variant_id=row['variant_id'], **{k:r[k] for k in ['region_id', 'offset', 'length']}) for r in metadata]
        if public != [r for r in truth if r['variant_id'] == row['variant_id']]:
            raise ValueError('Region truth/recovery mismatch')
        expected = math.floor(row['requested_ratio']*row['size_bytes'])
        if sum(r['length'] for r in metadata) != expected or bool(metadata) != row['has_simulated_encryption']:
            raise ValueError('Region size/label mismatch')
        if sha256(restore_regions(data, metadata, key)) != row['base_sha256']:
            raise ValueError('Recovery failed')
        nonce_list.extend(r['nonce_hex'] for r in metadata)
    if len(nonce_list) != len(set(nonce_list)):
        raise ValueError('Nonce reuse')
    for seed in config['seeds']:
        split = pd.read_csv(root/f'data/manifests/splits_{seed}.csv')
        assert_no_leakage(split)
        assigned = pd.DataFrame(variants).merge(split[['source_id', 'split']], on='source_id', validate='many_to_one')
        if (assigned.groupby('variant_sha256').split.nunique() > 1).any():
            raise ValueError('Variant hash leakage')
    result = dict(sources=len(inventory), groups=int(inventory.source_group_id.nunique()),
                  variants=len(variants), round_trip=True, sources_unchanged=True,
                  unique_nonces=len(nonce_list), no_group_or_hash_leakage=True)
    dump_json(root/'results/verification.json', result)
    return result
