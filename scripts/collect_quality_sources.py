"""Acquire new Commons sources, excluding all v1 identities before download."""
import argparse
import datetime
import hashlib
import importlib.util
import json
import sys
import time
import urllib.parse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined,dump_json,sha256,now
from dt083.partial_corpus import read_jsonl,write_jsonl
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('v1_commons_collector',ROOT/'scripts/collect_commons.py')
collector=importlib.util.module_from_spec(spec);spec.loader.exec_module(collector)


def discover(root,count):
    old=read_jsonl(ROOT/'runs/partial-acquisition-20261130/manifest.jsonl')
    excluded_ids={r['source_id'] for r in old};excluded_work={r['work_id'] for r in old};excluded_sha={r['server_sha1'] for r in old}
    planned=[];rejects=[]
    for kind,mime in collector.MIMES.items():
        chosen=0
        # Larger metadata batch, but external requests remain throttled.
        for offset in range(0,1000,10):
            query=f'filemime:"{mime}" filesize:300,1024'+(' filetype:audio' if kind=='ogg' else '')
            params=dict(action='query',format='json',generator='search',gsrsearch=query,
                gsrnamespace=6,gsrlimit=10,gsroffset=offset,prop='imageinfo',iiprop='url|size|sha1|mime|extmetadata|timestamp')
            cache=root/f'metadata/{kind}_{offset}.json'
            if cache.exists():result=json.loads(cache.read_text())
            else:
                result=json.loads(collector.request('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)))
                dump_json(cache,result)
            if 'error' in result:raise ValueError(result['error'])
            pages=list(result.get('query',{}).get('pages',{}).values())
            if not pages:break
            for p in sorted(pages,key=lambda p:p.get('index',0)):
                info=p.get('imageinfo',[{}])[0];meta=info.get('extmetadata',{})
                value=lambda k:collector.plain(meta.get(k,{}).get('value',''))
                name=value('LicenseShortName');url=value('LicenseUrl')
                if url.startswith('//'):url='https:'+url
                url=url.replace('http://','https://',1)
                if name=='Public domain' and not url:url='https://commons.wikimedia.org/wiki/Commons:Public_domain'
                creator=value('Artist') or value('Author')
                source_id=f"commons_{p['pageid']}"
                title=collector.re.sub(r'(?i)(?:[ _-](?:page|vol(?:ume)?|v|p)[ ._-]*\d+).*','',p['title'])
                work=sha256(title.casefold().encode())[:24]
                allowed=name in ['Public domain','CC0'] or name.startswith(('CC BY ','CC BY-SA '))
                reason=None
                if source_id in excluded_ids or work in excluded_work or info.get('sha1') in excluded_sha:reason='v1_identity_or_hash'
                elif any(r['source_id']==source_id or r['work_id']==work for r in planned):reason='within_v2_identity'
                elif not allowed or not creator or not url or info.get('mime')!=mime or not 300*1024<=info.get('size',0)<=1024**2:reason='license_creator_mime_size'
                if reason:rejects.append(dict(source_id=source_id,title=p['title'],reason=reason));continue
                planned.append(dict(source_id=source_id,source_group_id='commons_work_'+work,work_id=work,
                    path=f'files/{source_id}.{kind}',sha256='pending',size_bytes=info['size'],source_type=kind,
                    source_url=info['descriptionurl'],download_url=info['url'],server_sha1=info['sha1'],
                    license=name,license_url=url,creator=creator,access_date=now()[:10],
                    encryption_status='unknown',redistribution_allowed=False,collection='Commons-new-v2',
                    title=p['title'],query=query,attribution_html=meta.get('Artist',{}).get('value','')))
                chosen+=1
                if chosen>=count:break
            print(f'v2 plan {kind}: {chosen}/{count}',flush=True)
            if chosen>=count:break
        if chosen<count:raise ValueError(f'Not enough eligible {kind}')
    write_jsonl(root/'acquisition_plan.jsonl',planned);write_jsonl(root/'discovery_exclusions.jsonl',rejects)
    dump_json(root/'acquisition_contract.json',dict(planned_files=len(planned),planned_bytes=sum(r['size_bytes'] for r in planned),
        manifest_sha256=sha256((root/'acquisition_plan.jsonl').read_bytes()),
        v1_exclusion_sources=len(old),status='metadata_only_before_fetch',
        limitation='Commons only; second independent collection domain not yet acquired; near-duplicate audit follows bytes'))


def fetch(root):
    contract=json.loads((root/'acquisition_contract.json').read_text())
    if contract['manifest_sha256']!=sha256((root/'acquisition_plan.jsonl').read_bytes()):raise ValueError('Plan changed')
    plan=read_jsonl(root/'acquisition_plan.jsonl');verified=[]
    for row in plan:
        path=confined(root,row['path'])
        if urllib.parse.urlparse(row['download_url']).hostname!='upload.wikimedia.org':raise ValueError('Unexpected origin')
        raw=path.read_bytes() if path.exists() else collector.request(row['download_url'],1024**2)
        if len(raw)!=row['size_bytes'] or hashlib.sha1(raw).hexdigest()!=row['server_sha1']:raise ValueError('Download checksum/size mismatch')
        path.parent.mkdir(parents=True,exist_ok=True)
        if not path.exists():path.write_bytes(raw)
        verified.append({**row,'sha256':sha256(raw)})
        write_jsonl(root/'manifest.jsonl',verified)
        dump_json(root/'status.json',dict(stage='fetch',verified=len(verified),planned=len(plan),as_of=now(),
            confirmation_opened=False,complete=len(verified)==len(plan)))
        print(f'v2 fetched {len(verified)}/{len(plan)}',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['discover','fetch','pipeline']);p.add_argument('--run',default='quality-v2-acquisition-01');p.add_argument('--per-type',type=int,default=44)
    a=p.parse_args();root=confined(ROOT/'runs',a.run)
    if not root.name.startswith('quality-v2-'):p.error('v2 prefix required')
    root.mkdir(parents=True,exist_ok=True)
    if a.stage in ['discover','pipeline'] and not (root/'acquisition_plan.jsonl').exists():discover(root,a.per_type)
    if a.stage in ['fetch','pipeline']:fetch(root)
