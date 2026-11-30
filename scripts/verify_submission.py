"""Verify ZIP inventory hashes and exclude keys, corpus bytes and workspaces."""
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]


def verify():
    output=ROOT/'results'
    archive=output/'DT083_submission.zip'
    actual=hashlib.sha256(archive.read_bytes()).hexdigest()
    assert actual==(output/'submission_sha256.txt').read_text().split()[0], 'Archive checksum mismatch'
    with zipfile.ZipFile(archive) as handle:
        assert handle.testzip() is None, 'CRC failure'
        entries=handle.namelist()
        assert len(entries)==len(set(entries)), 'Duplicate ZIP entries'
        inventory=json.loads(handle.read('DT083/results/submission_inventory.json'))
        assert {e['path'] for e in inventory}=={n.removeprefix('DT083/') for n in entries if n!='DT083/results/submission_inventory.json'}
        for entry in inventory:
            path=PurePosixPath(entry['path'])
            assert not path.is_absolute() and '..' not in path.parts
            assert not any(p in path.parts for p in ['private','.stage-work','.stage-failed'])
            assert not any(t in path.name.lower() for t in ['key','recovery','secret'])
            assert '/data/source/' not in '/'+str(path) and '/data/derived/' not in '/'+str(path)
            assert not (str(path).startswith('runs/partial-acquisition-20261130/files/'))
            assert not str(path).startswith('references/') or path.name in ['downloads.json','schema_audit.json','commit.json']
            raw=handle.read('DT083/'+str(path))
            assert len(raw)==entry['size_bytes']
            assert hashlib.sha256(raw).hexdigest()==entry['sha256'], str(path)
            if path.suffix in ['.json','.jsonl']:
                text=raw.decode('utf-8').lower()
                assert not any(k in text for k in ['"key_hex"','"private_key"','"secret_key"']),str(path)
        required=['docs/partial_final_report.md','docs/partial_handoff.md',
            'runs/partial-real-full-01/results/final_review/verification.json',
            'runs/partial-real-full-01/results/final_review/FINAL_REPORT.md',
            'runs/partial-real-pilot-01/results/replay_verification.json',
            'results/tests-final.xml','results/tests-final-fresh.xml','results/final_environment.json']
        assert all('DT083/'+p in entries for p in required), 'Missing final deliverable'
        # Every included partial bundle must have its locally generated provenance hash.
        models=0
        for entry in inventory:
            path=PurePosixPath(entry['path'])
            if str(path).startswith('runs/partial-') and path.suffix=='.joblib':
                provenance=json.loads(handle.read('DT083/'+str(path.parent/'provenance.json')))
                assert provenance[path.stem]['sha256']==entry['sha256'], str(path)
                models+=1
    result=dict(archive=archive.name,sha256=actual,entries=len(entries),
        bytes=archive.stat().st_size,crc_and_all_entry_hashes_verified=True,
        required_deliverables_present=True,private_keys_excluded=True,
        third_party_corpus_bytes_excluded=True,partial_model_provenance_checks=models)
    (output/'submission_verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':verify()
