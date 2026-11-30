"""Bounded, explicitly planned Commons acquisition; no raw dataset archives."""
import argparse
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined, dump_json, now, sha256
from dt083.partial_corpus import read_jsonl, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
MIMES = {'jpeg':'image/jpeg', 'png':'image/png', 'pdf':'application/pdf', 'ogg':'application/ogg', 'webm':'video/webm'}
HEADERS = {'User-Agent':'DT083-Research/1.0 (controlled partial-encryption sampling; local academic study)'}
MAX_BYTES = 1024*1024


def request(url, maximum=4*1024*1024):
    for attempt in range(4):
        try:
            time.sleep(5)
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=45) as response:
                raw = response.read(maximum+1)
                if len(raw) > maximum:
                    raise ValueError('Download exceeds bound')
                return raw
        except urllib.error.HTTPError as exc:
            if attempt == 3: raise
            delay = int(exc.headers.get('Retry-After', '30')) if exc.code == 429 else 3*(attempt+1)
            print(f'HTTP {exc.code}; backing off {delay}s', flush=True)
            time.sleep(delay)
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2*(attempt+1))


def plain(value):
    return html.unescape(re.sub('<[^>]*>', '', value)).strip()


def discover(destination, per_type):
    path = destination/'acquisition_plan.jsonl'
    if path.exists():
        raise FileExistsError('Plan exists; use fetch or another destination')
    planned, rejected = [], []
    for kind, mime in MIMES.items():
        count = 0
        for offset in range(0, 500, 5):
            query = f'filemime:"{mime}" filesize:300,1024'
            if kind == 'ogg': query += ' filetype:audio'
            params = dict(action='query', format='json', generator='search', gsrsearch=query,
                gsrnamespace=6, gsrlimit=5, gsroffset=offset, prop='imageinfo',
                iiprop='url|size|sha1|mime|mediatype|extmetadata|timestamp')
            url = 'https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)
            cached = destination/f'metadata/{kind}_{offset}.json'
            result = json.loads(cached.read_text()) if cached.exists() else json.loads(request(url))
            if 'error' in result:
                raise ValueError(result['error'])
            pages = list(result.get('query', {}).get('pages', {}).values())
            if not pages:
                break
            dump_json(destination/f'metadata/{kind}_{offset}.json', result)
            for page in sorted(pages, key=lambda p:p.get('index', 0)):
                info = page.get('imageinfo', [{}])[0]
                metadata = info.get('extmetadata', {})
                def value(key): return plain(metadata.get(key, {}).get('value', ''))
                license_name = value('LicenseShortName')
                license_url = value('LicenseUrl')
                if license_url.startswith('//'): license_url = 'https:'+license_url
                if license_url.startswith('http://'): license_url = 'https://'+license_url[7:]
                if license_name == 'Public domain' and not license_url:
                    license_url = 'https://commons.wikimedia.org/wiki/Commons:Public_domain'
                allowed = (license_name == 'Public domain' or license_name == 'CC0' or
                           license_name.startswith(('CC BY ', 'CC BY-SA ')))
                creator = value('Artist') or value('Author')
                if not allowed or not creator or not license_url or info.get('mime') != mime or not 300*1024 <= info.get('size', 0) <= MAX_BYTES:
                    rejected.append(dict(title=page['title'], license=license_name, reason='license/creator/mime/size filter'))
                    continue
                source_id = f"commons_{page['pageid']}"
                if any(r['source_id'] == source_id for r in planned): continue
                # Avoid multiple volumes/pages/derivatives of one named work.
                work_title = re.sub(r'(?i)(?:[ _-](?:page|vol(?:ume)?|v|p)[ ._-]*\d+).*', '', page['title'])
                work_id = sha256(work_title.casefold().encode())[:24]
                if any(r['work_id'] == work_id for r in planned): continue
                planned.append(dict(source_id=source_id, source_group_id='commons_work_'+work_id,
                    path=f'files/{source_id}.{kind}', sha256='pending', size_bytes=info['size'],
                    source_type=kind, source_url=info['descriptionurl'], download_url=info['url'],
                    server_sha1=info['sha1'], license=license_name, license_url=license_url,
                    access_date=now()[:10], work_id=work_id, creator=creator,
                    attribution_html=metadata.get('Artist', {}).get('value', ''),
                    upload_timestamp=info.get('timestamp'), query=query,
                    encryption_status='unknown', redistribution_allowed=False,
                    permission_scope='local research copies; do not package third-party bytes'))
                count += 1
                if count == per_type: break
            print(f'plan {kind}: {count}/{per_type}', flush=True)
            if count == per_type: break
        if count < per_type:
            raise ValueError(f'Insufficient licensed {kind} sources: {count}')
    write_jsonl(path, planned)
    write_jsonl(destination/'discovery_exclusions.jsonl', rejected)
    dump_json(destination/'acquisition_contract.json', dict(planned_files=len(planned), max_bytes_per_file=MAX_BYTES,
        planned_bytes=sum(r['size_bytes'] for r in planned), manifest_sha256=sha256(path.read_bytes()),
        source='Commons API imageinfo per-file license metadata; no guarantee of metadata correctness',
        selection='relevance order, MIME and size bounds, allowed license, creator required, normalized work unique',
        metadata_access_date=now(), local_research_only=True))


def fetch(destination):
    contract = json.loads((destination/'acquisition_contract.json').read_text())
    if sha256((destination/'acquisition_plan.jsonl').read_bytes()) != contract['manifest_sha256']:
        raise ValueError('Acquisition plan changed after discovery')
    rows = read_jsonl(destination/'acquisition_plan.jsonl')
    verified, errors = [], []
    for index, row in enumerate(rows):
        path = confined(destination, row['path'])
        try:
            parsed = urllib.parse.urlparse(row['download_url'])
            if parsed.scheme != 'https' or parsed.hostname != 'upload.wikimedia.org':
                raise ValueError('Unexpected download origin')
            raw = path.read_bytes() if path.exists() else request(row['download_url'], MAX_BYTES)
            if len(raw) != row['size_bytes'] or hashlib.sha1(raw).hexdigest() != row['server_sha1']:
                raise ValueError('Server size/SHA1 mismatch')
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists(): path.write_bytes(raw)
            verified.append({**row, 'sha256':sha256(raw), 'access_date':now()[:10]})
        except Exception as exc:
            errors.append(dict(source_id=row['source_id'], error=str(exc)))
        write_jsonl(destination/'manifest.jsonl', verified)
        write_jsonl(destination/'download_errors.jsonl', errors)
        print(f'fetch {index+1}/{len(rows)}: verified={len(verified)}, errors={len(errors)}', flush=True)
    write_jsonl(destination/'manifest.jsonl', verified)
    write_jsonl(destination/'download_errors.jsonl', errors)
    dump_json(destination/'acquisition_status.json', dict(status='COMPLETE' if not errors and len(verified)==len(rows) else 'INCOMPLETE',
        as_of=now(), planned_files=len(rows), verified_files=len(verified),
        verified_bytes=sum(r['size_bytes'] for r in verified), errors=len(errors),
        active_download_process=False, full_evaluation_started=False))
    if errors: raise ValueError('Some downloads failed; retry fetch before partition')


def partition(destination, inventory_run):
    import pandas as pd
    rows = read_jsonl(destination/'manifest.jsonl')
    contract = json.loads((destination/'acquisition_contract.json').read_text())
    if len(rows) != contract['planned_files'] or read_jsonl(destination/'download_errors.jsonl'):
        raise ValueError('Acquisition incomplete; finish fetch before partition')
    inventory = pd.read_csv(confined(ROOT/'runs', inventory_run)/'data/manifests/source_inventory.csv')
    group_for = dict(zip(inventory.source_id, inventory.source_group_id))
    rows = [{**r, 'source_group_id':group_for[r['source_id']]} for r in rows if r['source_id'] in group_for]
    pilot, full = [], []
    pilot_groups = set()
    for kind in MIMES:
        part = [r for r in rows if r['source_type'] == kind]
        # Predeclared metadata-only ordering, before any model/test outputs.
        part.sort(key=lambda r:sha256(('DT083-holdout-v1:'+r['work_id']).encode()))
        selected = 0
        for r in part:
            if selected == 5: break
            pilot_groups.add(r['source_group_id'])
            selected += 1
    pilot = [r for r in rows if r['source_group_id'] in pilot_groups]
    full = [r for r in rows if r['source_group_id'] not in pilot_groups]
    write_jsonl(destination/'pilot_manifest.jsonl', pilot)
    write_jsonl(destination/'full_manifest.jsonl', full)
    dump_json(destination/'partition_contract.json', dict(rule='first 5 per format by salted work-ID order select whole conservative groups to pilot; all remaining groups full',
        created_at=now(), pilot_sources=len(pilot), full_sources=len(full),
        pilot_sha256=sha256((destination/'pilot_manifest.jsonl').read_bytes()),
        full_sha256=sha256((destination/'full_manifest.jsonl').read_bytes()),
        disjoint_work_ids=not bool({r['work_id'] for r in pilot}&{r['work_id'] for r in full}),
        disjoint_source_groups=not bool({r['source_group_id'] for r in pilot}&{r['source_group_id'] for r in full})))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['discover','fetch','partition'])
    p.add_argument('--destination', default='partial-acquisition-20261130')
    p.add_argument('--per-type', type=int, default=30)
    p.add_argument('--inventory-run', default='partial-source-inventory-01')
    a=p.parse_args()
    destination=confined(ROOT/'runs', a.destination)
    destination.mkdir(parents=True, exist_ok=True)
    {'discover':lambda:discover(destination, a.per_type), 'fetch':lambda:fetch(destination),
     'partition':lambda:partition(destination, a.inventory_run)}[a.stage]()
