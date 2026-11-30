"""Package original project code/artifacts; omit upstream copies, keys and corpus bytes."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def distributable(path):
    """Deny private recovery material regardless of the simulation key name."""
    relative=path.relative_to(ROOT)
    if 'private' in relative.parts:
        return False
    if any(token in path.name.lower() for token in ['key', 'recovery', 'secret']):
        return False
    if path.suffix.lower() in ['.json','.jsonl']:
        raw=path.read_text(encoding='utf-8').lower()
        if any(token in raw for token in ['"key_hex"','"private_key"','"secret_key"']):
            return False
    return True

def main():
    output=ROOT/'results'; output.mkdir(exist_ok=True)
    archive=output/'DT083_submission.zip'
    temporary_archive=archive.with_suffix('.zip.tmp')
    candidates=[]
    for folder in ['src','scripts','tests','configs','docs']:
        candidates.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for filename in ['README.md','requirements-lock.txt','requirements.in','pyproject.toml','.gitignore']:
        candidates.append(ROOT/filename)
    for relative in ['references/downloads.json','references/schema_audit.json','references/commit.json']:
        candidates.append(ROOT/relative)
    for run in ['smoke','full']:
        for folder in ['results','models','data/manifests','data/features']:
            candidates.extend(p for p in (ROOT/'runs'/run/folder).glob('*') if p.is_file() and p.name!='simulation_key.json')
    candidates.extend(p for p in (output/'author_reference').glob('*') if p.is_file())
    candidates.extend(p for p in output.glob('*') if p.is_file() and p.name in ['tests.xml','tests-fresh.xml','tests-partial.xml','tests-partial-fresh.xml','tests-real-import.xml','tests-real-import-fresh.xml','tests-real-import-additional.xml','tests-collector.xml','tests-final.xml','tests-final-fresh.xml','final_environment.json','fresh_environment.json','hardware.json','verification.json'])
    for run in (ROOT/'runs').glob('partial-*'):
        progress=run/'results/progress.json'
        if not progress.exists(): continue
        stages=json.loads(progress.read_text(encoding='utf-8'))
        if any(stages.get(stage,{}).get('status')!='DONE' for stage in ['prepare','derive','validate','select','evaluate','benchmark','report']): continue
        for folder in ['results','models','data/manifests']:
            candidates.extend(p for p in (run/folder).rglob('*') if p.is_file() and not p.name.endswith('.tmp'))
    acquisition=ROOT/'runs/partial-acquisition-20261130'
    for name in ['acquisition_plan.jsonl','acquisition_contract.json','manifest.jsonl','download_errors.jsonl','partition_contract.json','pilot_manifest.jsonl','full_manifest.jsonl','acquisition_status.json']:
        candidates.append(acquisition/name)
    candidates.extend(p for p in (acquisition/'metadata').glob('*.json') if p.is_file())
    check=ROOT/'runs/partial-real-import-check-01'
    for folder in ['results','data/manifests']:
        candidates.extend(p for p in (check/folder).rglob('*') if p.is_file())
    index=[]
    for path in sorted(set(candidates)):
        if not path.exists(): continue
        if not distributable(path): continue
        raw=path.read_bytes()
        index.append({'path':path.relative_to(ROOT).as_posix(),'size_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    (output/'submission_inventory.json').write_text(json.dumps(index,indent=2),encoding='utf-8')
    with zipfile.ZipFile(temporary_archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as handle:
        for entry in index: handle.write(ROOT/entry['path'],arcname='DT083/'+entry['path'])
        handle.write(output/'submission_inventory.json',arcname='DT083/results/submission_inventory.json')
    temporary_archive.replace(archive)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    (output/'submission_sha256.txt').write_text(f'{digest}  DT083_submission.zip\n',encoding='ascii')
    print(f'Packaged {len(index)} files; {archive.stat().st_size} bytes; sha256={digest}')

if __name__=='__main__': main()
