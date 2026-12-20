"""Continue a new run after pre-confirmation content eligibility correction."""
import argparse
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def execute(script,*args):
    print('RUN '+' '.join([script,*args]),flush=True)
    subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts'/script),*args],cwd=ROOT,check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='quality-v2-confirm-02')
    args=parser.parse_args()
    execute('run_quality.py','pipeline','--config','configs/quality_v2_confirm.json','--run',args.run)
    execute('quality_resources.py','--run',args.run)
    execute('run_quality.py','lock','--config','configs/quality_v2_confirm.json','--run',args.run)
    execute('run_quality.py','confirm','--config','configs/quality_v2_confirm.json','--run',args.run)
    execute('replay_quality.py','--run',args.run)
    execute('run_quality.py','confirm','--config','configs/quality_v2_confirm.json','--run',args.run,'--resume')
    execute('write_quality_report.py','--run',args.run)
    execute('package_quality.py','--run',args.run)
    print('QUALITY V2 PIPELINE COMPLETE; review the generated confirmation report and handoff evidence.',flush=True)


if __name__=='__main__':main()
