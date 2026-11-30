"""Keep v2 acquisition active, then run registered development and confirmation gates."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
import psutil

ROOT=Path(__file__).resolve().parents[1]


def execute(script,*args):
    print('RUN '+' '.join([script,*args]),flush=True)
    subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts'/script),*args],cwd=ROOT,check=True)


def alive(pid):
    try:
        p=psutil.Process(pid)
        return p.is_running() and any('collect_quality_sources.py' in s for s in p.cmdline())
    except (psutil.NoSuchProcess,psutil.AccessDenied):return False


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--existing-download-pid',type=int)
    p.add_argument('--run',default='quality-v2-confirm-01');a=p.parse_args()
    execute('run_quality.py','pipeline','--config','configs/quality_v2_pilot.json','--run','quality-v2-pilot-01')
    execute('quality_resources.py','--run','quality-v2-pilot-01')
    acquisition=ROOT/'runs/quality-v2-acquisition-01'
    if a.existing_download_pid:
        while alive(a.existing_download_pid):
            status=acquisition/'status.json'
            print('WAIT active acquisition: '+(status.read_text().replace('\n',' ') if status.exists() else 'metadata discovery'),flush=True)
            time.sleep(30)
    complete=False
    for attempt in range(8):
        status=acquisition/'status.json'
        if status.exists() and json.loads(status.read_text()).get('complete'):
            complete=True;break
        # Last collector may have exhausted HTTP retries. Conservatively wait the
        # 600-second observed rate-limit period before resuming; preserve bytes.
        if a.existing_download_pid or attempt:
            for remaining in range(600,0,-30):
                print(f'Download retry backoff: {remaining}s',flush=True);time.sleep(30)
        try:execute('collect_quality_sources.py','pipeline')
        except subprocess.CalledProcessError:
            print('Acquisition not complete; retained verified manifest; no confirmation access.',flush=True)
    if not complete:
        status=acquisition/'status.json'
        complete=status.exists() and json.loads(status.read_text()).get('complete')
    if not complete:raise RuntimeError('Acquisition retry budget exhausted; need external source availability')
    execute('run_quality.py','pipeline','--config','configs/quality_v2_confirm.json','--run',a.run,'--dry-run')
    execute('run_quality.py','pipeline','--config','configs/quality_v2_confirm.json','--run',a.run)
    execute('quality_resources.py','--run',a.run)
    # Partition audit rejects <200 new groups or validation/confirmation <100.
    # No lock/confirmation if development, weights, or source gates failed.
    execute('run_quality.py','lock','--config','configs/quality_v2_confirm.json','--run',a.run)
    execute('run_quality.py','confirm','--config','configs/quality_v2_confirm.json','--run',a.run)
    execute('replay_quality.py','--run',a.run)
    execute('run_quality.py','confirm','--config','configs/quality_v2_confirm.json','--run',a.run,'--resume')
    execute('write_quality_report.py','--run',a.run)
    execute('package_quality.py','--run',a.run)
    print('V2 CONFIRMATION COMPLETE; independent replay/report/package review still required.',flush=True)


if __name__=='__main__':main()
