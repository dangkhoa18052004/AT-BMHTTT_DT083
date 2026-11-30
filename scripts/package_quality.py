"""Separate v2 package; never replaces the accepted v1 ZIP."""
import argparse
import json
import zipfile
import sys
import shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined,dump_json,sha256
ROOT=Path(__file__).resolve().parents[1]


def package(run):
    root=confined(ROOT/'runs',run)
    if not root.name.startswith('quality-v2-'):raise ValueError('V2 prefix required')
    oldzip=ROOT/'results/DT083_submission.zip';oldhash=sha256(oldzip.read_bytes())
    reference=json.loads((ROOT/'runs/quality-v2-development-audit-01/results/baseline_reference.json').read_text())
    if oldhash!=reference['checksums']['results/DT083_submission.zip']:raise ValueError('Accepted v1 ZIP changed')
    snapshot=root/'results/source_snapshot'
    source_index={}
    for directory in ['src','scripts']:
        for p in (ROOT/directory).rglob('*.py'):
            if '__pycache__' in p.parts:continue
            relative=p.relative_to(ROOT);target=confined(snapshot,relative)
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
            source_index[relative.as_posix()]=sha256(p.read_bytes())
    dump_json(root/'results/source_snapshot_sha256.json',source_index)
    candidates=[]
    for folder in ['src','scripts','configs','tests','docs']:
        candidates += [p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    candidates += [ROOT/name for name in ['README.md','pyproject.toml','requirements-lock.txt','requirements.in']]
    for folder in ['results','models','data/manifests']:
        candidates += [p for p in (root/folder).rglob('*') if p.is_file()]
    candidates += list((ROOT/'runs/quality-v2-development-audit-01/results').glob('*'))
    candidates += [p for p in (ROOT/'results').glob('tests-quality*.xml') if p.is_file()]
    oldmodels=ROOT/'runs/partial-real-full-01/models'
    oldproof=json.loads((oldmodels/'provenance.json').read_text())
    candidates += [oldmodels/'provenance.json']+[oldmodels/f'42_64_{name}.joblib' for name in ['B0','B1','M1','M2']]
    candidates += [ROOT/'runs/partial-real-full-01/data/manifests/splits_42.csv']
    index=[]
    provenance=json.loads((root/'models/provenance.json').read_text())
    for p in sorted(set(candidates)):
        if not p.is_file():continue
        relative=p.relative_to(ROOT)
        if any(k in relative.parts for k in ['private','.stage-work','.stage-failed']):continue
        if any(k in p.name.lower() for k in ['key','secret','recovery']):continue
        if p.suffix in ['.json','.jsonl'] and any(k in p.read_text(encoding='utf-8').lower() for k in ['"key_hex"','"private_key"','"secret_key"']):continue
        proof=oldproof if p.parent==oldmodels else provenance
        if p.suffix=='.joblib' and proof[p.stem]['sha256']!=sha256(p.read_bytes()):raise ValueError('Unproven model bundle')
        raw=p.read_bytes();index.append(dict(path=relative.as_posix(),sha256=sha256(raw),size_bytes=len(raw)))
    output=ROOT/'results'/f'DT083_quality_v2_{root.name}.zip'
    temp=output.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for row in index:z.write(ROOT/row['path'],arcname='DT083/'+row['path'])
        z.writestr('DT083/quality_v2_inventory.json',json.dumps(index,indent=2))
    temp.replace(output)
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        for row in index:
            assert sha256(z.read('DT083/'+row['path']))==row['sha256']
            assert not any(s in row['path'] for s in ['/data/source/','/data/training/','/data/derived/','/private/'])
    assert sha256(oldzip.read_bytes())==oldhash
    result=dict(archive=output.name,sha256=sha256(output.read_bytes()),files=len(index),bytes=output.stat().st_size,
        v1_archive_unchanged=True,keys_and_raw_corpus_excluded=True,all_entry_hashes_and_crc_verified=True,
        mode=json.loads((root/'results/config.json').read_text())['mode'])
    dump_json(ROOT/'results'/f'{root.name}_package_verification.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);package(p.parse_args().run)
