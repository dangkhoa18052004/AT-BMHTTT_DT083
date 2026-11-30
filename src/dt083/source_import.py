"""Allowlisted, provenance-aware copies; duplicate groups are formed before split."""
import datetime
import io
import json
import re
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from .common import confined, dump_json, sha256
from .partial_corpus import SCHEMA, write_jsonl

REQUIRED = ['source_id', 'source_group_id', 'path', 'sha256', 'size_bytes', 'source_type',
            'source_url', 'license', 'license_url', 'access_date', 'work_id', 'creator', 'encryption_status']
TYPES = {'jpeg', 'png', 'pdf', 'ogg', 'webm', 'txt', 'wav', 'flac'}


def manifest_rows(manifest):
    path = Path(manifest).resolve()
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    if not rows:
        raise ValueError('Empty source manifest')
    ids = set()
    for row in rows:
        if any(k not in row or row[k] == '' for k in REQUIRED):
            raise ValueError('Missing provenance field')
        if not re.fullmatch(r'[A-Za-z0-9_-]+', row['source_id']) or row['source_id'] in ids:
            raise ValueError('Unsafe/duplicate source ID')
        ids.add(row['source_id'])
        if row['source_type'] not in TYPES or not re.fullmatch('[a-f0-9]{64}', row['sha256']):
            raise ValueError('Unsupported format/hash')
        if type(row['size_bytes']) is not int or row['size_bytes'] <= 0:
            raise ValueError('Invalid size')
        if not row['source_url'].startswith('https://') or not row['license_url'].startswith('https://'):
            raise ValueError('Provenance URLs must use HTTPS')
        datetime.date.fromisoformat(row['access_date'][:10])
        if row['encryption_status'] not in ['unknown', 'no_known_encryption', 'known_encrypted']:
            raise ValueError('Unknown encryption status')
        # Manifest-relative paths only; never import personal paths implicitly.
        confined(path.parent, row['path'])
    return rows


def image_fingerprint(raw, kind):
    if kind not in ['jpeg', 'png']:
        return None
    with Image.open(io.BytesIO(raw)) as image:
        if image.format != {'jpeg':'JPEG', 'png':'PNG'}[kind]:
            raise ValueError('Image format differs from manifest')
        image.verify()
    with Image.open(io.BytesIO(raw)) as image:
        small = np.asarray(image.convert('L').resize((9, 8)), dtype=np.int16)
        bits = small[:, 1:] > small[:, :-1]
        return int.from_bytes(np.packbits(bits).tobytes(), 'big')


def import_sources(root, manifest):
    manifest = Path(manifest).resolve()
    rows = manifest_rows(manifest)
    if (root/'data/manifests/source_inventory.csv').exists():
        raise FileExistsError('Source inventory already exists')
    parent = list(range(len(rows)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def union(a, b):
        parent[find(b)] = find(a)
    identities, hashes, chunks, fingerprints = {}, {}, {}, []
    duplicates, exclusions, provenance = [], [], {}
    inventory = []
    for index, row in enumerate(rows):
        raw = confined(manifest.parent, row['path']).read_bytes()
        if sha256(raw) != row['sha256'] or len(raw) != row['size_bytes']:
            raise ValueError(f"Source checksum/size mismatch: {row['source_id']}")
        signatures = {'pdf':b'%PDF-', 'ogg':b'OggS', 'webm':bytes.fromhex('1a45dfa3')}
        if row['source_type'] in signatures and not raw.startswith(signatures[row['source_type']]):
            raise ValueError('File signature differs from manifest')
        if row['encryption_status'] == 'known_encrypted':
            exclusions.append(dict(source_id=row['source_id'], reason='known_natural_encryption'))
            continue
        for identity in [('declared', row['source_group_id']), ('work', row['work_id'])]:
            if identity in identities:
                union(index, identities[identity])
            identities[identity] = index
        if row['sha256'] in hashes:
            other = hashes[row['sha256']]
            union(index, other)
            duplicates.append(dict(source_id=row['source_id'], duplicate_of=rows[other]['source_id'], reason='exact_sha256'))
            continue
        hashes[row['sha256']] = index
        fingerprint = image_fingerprint(raw, row['source_type'])
        if fingerprint is not None:
            for other, previous in fingerprints:
                if (fingerprint ^ previous).bit_count() <= 4:
                    union(index, other)
            fingerprints.append((index, fingerprint))
        # Shared aligned 64 KiB chunks conservatively group reused bytes. No labels/scores.
        for offset in range(0, len(raw)-65536+1, 65536):
            h = sha256(raw[offset:offset+65536])
            if h in chunks:
                union(index, chunks[h])
            chunks[h] = index
        relative = f"data/source/{row['source_id']}.{row['source_type']}"
        destination = confined(root, relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        provenance_id = row['source_id']
        provenance[provenance_id] = {k:v for k,v in row.items() if k != 'path'}
        inventory.append(dict(schema_version=SCHEMA, source_id=row['source_id'], original_index=index,
            source_group_id='', source_sha256=row['sha256'], source_type=row['source_type'],
            size_bytes=len(raw), path=relative, provenance_id=provenance_id,
            source_url=row['source_url'], license=row['license'], acquisition_date=row['access_date'],
            generation_method='imported-real-source', encryption_status=row['encryption_status'],
            redistribution_allowed=row.get('redistribution_allowed', False)))
    members = {}
    for index, row in enumerate(rows):
        members.setdefault(find(index), []).append(row['source_id'])
    for item in inventory:
        item['source_group_id'] = 'real_' + sha256('\n'.join(sorted(members[find(item.pop('original_index'))])).encode())[:16]
    frame = pd.DataFrame(inventory)
    if frame.empty or frame.source_group_id.nunique() < 5:
        raise ValueError('At least five eligible independent source groups required')
    directory = root/'data/manifests'
    directory.mkdir(parents=True, exist_ok=True)
    frame.to_csv(directory/'source_inventory.csv', index=False)
    frame.to_csv(directory/'inventory.csv', index=False)
    dump_json(directory/'provenance.json', provenance)
    dump_json(directory/'import_contract.json', dict(manifest_sha256=sha256(manifest.read_bytes()),
        rule='declared group/work identity; exact SHA dedup; image dHash Hamming<=4; shared aligned 64KiB chunk grouping',
        label_scope='simulated transformation only; unknown natural encryption is not ground truth'))
    write_jsonl(directory/'source_manifest.jsonl', rows)
    pd.DataFrame(duplicates, columns=['source_id', 'duplicate_of', 'reason']).to_csv(directory/'source_duplicates.csv', index=False)
    pd.DataFrame(exclusions, columns=['source_id', 'reason']).to_csv(directory/'source_exclusions.csv', index=False)
    dump_json(directory/'corpus_summary.json', dict(source_files=len(frame), source_groups=int(frame.source_group_id.nunique()),
        bytes=int(frame.size_bytes.sum()), source_types=frame.source_type.value_counts().to_dict(),
        corpus='imported real files; transformation labels only', exact_duplicates_removed=len(duplicates),
        exclusions=len(exclusions), independence_note='Work IDs and conservative duplicate heuristics; semantic independence not guaranteed'))
    return frame
