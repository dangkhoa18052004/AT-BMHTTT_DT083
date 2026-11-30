"""Ordered T07/T08 execution; stops at any failed data/protocol gate."""
import argparse
import datetime
import json
import subprocess
import shutil
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def execute(script,*arguments):
    command=[sys.executable,'-X','utf8',str(ROOT/'scripts'/script),*arguments]
    print('RUN '+' '.join([script,*arguments]),flush=True)
    subprocess.run(command,cwd=ROOT,check=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch-after',required=True,help='ISO timestamp; respect outstanding Retry-After before requesting again')
    a=p.parse_args()
    after=datetime.datetime.fromisoformat(a.fetch_after)
    while True:
        remaining=(after-datetime.datetime.now(datetime.timezone.utc)).total_seconds()
        if remaining<=0:break
        print(f'Respecting download backoff: {remaining:.0f}s remaining',flush=True)
        time.sleep(min(remaining,30))
    execute('collect_commons.py','fetch')
    execute('run_partial.py','prepare','--config','configs/partial_source_inventory.json','--run','partial-source-inventory-01')
    execute('collect_commons.py','partition','--inventory-run','partial-source-inventory-01')
    execute('run_partial.py','pipeline','--config','configs/partial_real_pilot.json','--run','partial-real-pilot-01','--dry-run')
    execute('run_partial.py','pipeline','--config','configs/partial_real_pilot.json','--run','partial-real-pilot-01')
    execute('summarize_partial.py','--run','partial-real-pilot-01')
    execute('analyze_partial.py','--run','partial-real-pilot-01')
    execute('run_partial.py','pipeline','--config','configs/partial_real_full.json','--run','partial-real-full-01','--dry-run')
    sys.path.insert(0,str(ROOT/'src'))
    from dt083.partial_cli import dry_run
    config=json.loads((ROOT/'configs/partial_real_full.json').read_text())
    estimate=dry_run(config)
    allowance=estimate['workspace_storage_allowance_bytes']
    free=shutil.disk_usage(ROOT).free
    if allowance is None or free<allowance+1024**3:
        raise RuntimeError(f'Insufficient verified disk allowance: free={free}, required={allowance}+1GiB')
    execute('run_partial.py','pipeline','--config','configs/partial_real_full.json','--run','partial-real-full-01')
    execute('summarize_partial.py','--run','partial-real-full-01')
    execute('analyze_partial.py','--run','partial-real-full-01')
    execute('run_partial.py','pipeline','--config','configs/partial_real_full.json','--run','partial-real-full-01','--resume')
    print('REAL STUDY PIPELINES COMPLETE; reports still require review and final documentation.',flush=True)


if __name__=='__main__':main()
