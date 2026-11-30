import json
import os
import pytest
from dt083.common import sha256
from dt083.source_import import import_sources


def manifest(tmp_path, duplicate=False):
    originals = tmp_path/'inputs'
    originals.mkdir()
    rows = []
    for i in range(7):
        raw = os.urandom(160000)
        (originals/f'{i}.txt').write_bytes(raw)
        rows.append(dict(source_id=f'id{i}', source_group_id=f'group{i}', path=f'{i}.txt',
            sha256=sha256(raw), size_bytes=len(raw), source_type='txt', source_url=f'https://example.org/{i}',
            license='CC0', license_url='https://creativecommons.org/publicdomain/zero/1.0/',
            access_date='2026-11-30', work_id=f'work{i}', creator=f'author{i}', encryption_status='unknown'))
    if duplicate:
        rows.append({**rows[0], 'source_id':'duplicate', 'source_group_id':'group1', 'work_id':'duplicate-work'})
    path = originals/'manifest.jsonl'
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    return path, rows


def test_import_preserves_sources_and_groups_transitive_duplicates(tmp_path):
    path, rows = manifest(tmp_path, duplicate=True)
    root = tmp_path/'run'
    frame = import_sources(root, path)
    assert len(frame) == 7 and frame.source_group_id.nunique() == 6
    assert frame.set_index('source_id').loc['id0','source_group_id'] == frame.set_index('source_id').loc['id1','source_group_id']
    for row in frame.to_dict('records'):
        assert sha256((root/row['path']).read_bytes()) == row['source_sha256']
    assert (root/'data/manifests/source_duplicates.csv').read_text().count('exact_sha256') == 1


def test_reject_tampered_and_outside_manifest(tmp_path):
    path, rows = manifest(tmp_path)
    (path.parent/'0.txt').write_bytes(b'changed')
    with pytest.raises(ValueError, match='checksum'): import_sources(tmp_path/'run', path)
    rows[0]['path'] = '../outside'
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    with pytest.raises(ValueError, match='outside'): import_sources(tmp_path/'other', path)


def test_imported_pipeline_and_locked_truth_audit(tmp_path):
    from pathlib import Path
    from dt083.partial_cli import validate_config, run_stage, STAGES
    from dt083.common import dump_json, environment
    path, _ = manifest(tmp_path)
    config = json.loads((Path(__file__).parents[1]/'configs/partial_smoke.json').read_text())
    config.update(source_kind='imported', source_manifest=str(path), models=['B0'],
                  benchmark_repeats=1, bootstrap_replicates=10)
    validate_config(config)
    root = tmp_path/'run'
    dump_json(root/'results/environment.json', environment())
    for stage in STAGES:
        run_stage(root, config, stage)
    audit = json.loads((root/'results/test/segment_leakage_audit.json').read_text())
    assert not audit['cross_split_segment_hash_leakage']
    assert 'Imported public files' in (root/'results/RESULTS.md').read_text()
    for stage in STAGES:
        run_stage(root, config, stage, resume=True)


def test_full_admission_rejects_small_or_synthetic_corpus(tmp_path):
    from dt083.partial_cli import full_preflight
    with pytest.raises(ValueError, match='imported'):
        full_preflight({'source_kind':'synthetic'})
    path, _ = manifest(tmp_path)
    with pytest.raises(ValueError, match='100'):
        full_preflight({'source_kind':'imported', 'source_manifest':str(path)})


def test_natural_encryption_is_excluded_and_near_images_grouped(tmp_path):
    import io
    import numpy as np
    from PIL import Image, PngImagePlugin
    path, rows = manifest(tmp_path)
    rows[6]['encryption_status'] = 'known_encrypted'
    rng = np.random.default_rng(4)
    image = Image.fromarray(rng.integers(0, 256, (128,128,3), dtype=np.uint8))
    for index in range(2):
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text('revision', str(index))
        output = io.BytesIO()
        image.save(output, format='PNG', pnginfo=metadata)
        raw = output.getvalue()
        (path.parent/f'image{index}.png').write_bytes(raw)
        rows.append({**rows[0], 'source_id':f'image{index}', 'source_group_id':f'image{index}',
            'work_id':f'image{index}', 'path':f'image{index}.png', 'source_type':'png',
            'sha256':sha256(raw), 'size_bytes':len(raw)})
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    frame = import_sources(tmp_path/'run', path).set_index('source_id')
    assert 'id6' not in frame.index
    assert frame.loc['image0','source_group_id'] == frame.loc['image1','source_group_id']
