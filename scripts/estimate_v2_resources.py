"""Planning estimate from measured pilot; never reads confirmation features."""
import argparse
import json
import shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pilot',default='quality-v2-pilot-01');a=p.parse_args()
    root=ROOT/'runs'/a.pilot
    pilot=json.loads((root/'results/resource_summary.json').read_text())
    config=json.loads((ROOT/'configs/quality_v2_confirm.json').read_text())
    contract=json.loads((ROOT/'runs/quality-v2-acquisition-01/acquisition_contract.json').read_text())
    train_ratio=75/pilot['partitions']['train']['sources']
    val_ratio=(contract['planned_files']/2)/pilot['partitions']['validation']['sources']
    seeds_ratio=len(config['model_seeds'])
    e1=pilot['e1_cost'];e2=pilot['e2_cost']
    stage_estimates=dict(training_bank=e1['training_bank_seconds']*train_ratio,
        e0_e1_score=e1['score_cache_seconds']*val_ratio*seeds_ratio,
        e1_search=e1['threshold_search_seconds']*val_ratio*seeds_ratio,
        e2_fit=pilot['total_fit_seconds']*train_ratio*seeds_ratio,
        e2_score=e2['mixed_model_score_cache_seconds']*val_ratio*seeds_ratio,
        all_candidate_search=e2['all_candidate_search_seconds']*val_ratio*seeds_ratio)
    # Raw bank plus two-base derivatives, source/import copies, traces and margin.
    expected=75*224*65536+contract['planned_bytes']*28*2.1+1024**3
    allowance=int(expected*2)
    free=shutil.disk_usage(ROOT).free
    result=dict(pilot=a.pilot,primary_training_sources=75,planned_new_sources=contract['planned_files'],
        assumed_validation_groups=contract['planned_files']/2,assumed_confirmation_groups=contract['planned_files']/2,
        estimated_development_component_seconds=stage_estimates,estimated_development_component_sum_seconds=sum(stage_estimates.values()),
        estimated_peak_storage_allowance_bytes=allowance,free_disk_bytes=free,space_check_passed=free>allowance,
        confirmation_latency_seconds=None,
        limitations=['metadata-only planned group count; near-duplicate audit can reduce groups and block confirmation',
            'linear source/seed scaling from exploratory pilot; IO/hash/copy/serialization/CPU contention not modeled',
            'component compute estimates are not total elapsed time or inference latency',
            'confirmation real-read cost not yet measured; no completion-time promise'])
    out=root/'results/confirmatory_resource_estimate.json';out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    if not result['space_check_passed']:raise SystemExit('Insufficient disk allowance; do not expand')


if __name__=='__main__':main()
