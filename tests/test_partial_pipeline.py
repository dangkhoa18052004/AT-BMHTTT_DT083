import json
from pathlib import Path
import pandas as pd
import pytest
from dt083.partial_cli import STAGES, run_stage, validate_config, check_lock, dry_run
from dt083.common import dump_json, environment


def fixture_config():
    config = json.loads((Path(__file__).parents[1]/'configs/partial_smoke.json').read_text())
    config['corpus'].update(text_rows=500, image_sides=[512])
    config['rf']['n_estimators'] = 12
    config.update(bootstrap_replicates=10, benchmark_repeats=1)
    return config


def test_pipeline_lock_resume_and_tampering(tmp_path):
    config = fixture_config()
    validate_config(config)
    dump_json(tmp_path/'results/environment.json', environment())
    for stage in STAGES:
        run_stage(tmp_path, config, stage)
    before = (tmp_path/'results/test/file_predictions.csv').read_bytes()
    for stage in STAGES:
        run_stage(tmp_path, config, stage, resume=True)
    assert before == (tmp_path/'results/test/file_predictions.csv').read_bytes()
    frame = pd.read_csv(tmp_path/'results/test/file_predictions.csv')
    assert set(frame.sampler) == {'uniform', 'adaptive'}
    for _, part in frame.groupby(['model_id','budget_bytes']):
        assert set(part.loc[part.sampler=='uniform','variant_id']) == set(part.loc[part.sampler=='adaptive','variant_id'])
    assert (frame.actual_bytes_read <= frame.budget_bytes).all()
    assert (tmp_path/'results/test/figures/quality_cost.png').exists()
    model = next((tmp_path/'models').glob('*.joblib'))
    model.write_bytes(model.read_bytes()+b'tampered')
    with pytest.raises(ValueError, match='mismatch'): check_lock(tmp_path, config)


def test_config_and_dry_run():
    config = fixture_config()
    result = dry_run(config)
    assert result['estimated_seconds'] is None and not result['full_ready']
    config['budgets_bytes'] = [1]
    with pytest.raises(ValueError): validate_config(config)


def test_interrupted_stage_retries_in_isolation(tmp_path, monkeypatch):
    import dt083.partial_cli as cli
    config = fixture_config()
    (tmp_path/'results').mkdir()
    attempts = []
    def interrupted(work, config):
        attempts.append(work)
        (work/'partial.txt').write_text('incomplete')
        raise RuntimeError('simulated interruption')
    monkeypatch.setattr(cli, 'prepare', interrupted)
    with pytest.raises(RuntimeError): cli.run_stage(tmp_path, config, 'prepare')
    assert not (tmp_path/'partial.txt').exists()
    def success(work, config):
        assert not (work/'partial.txt').exists()
        (work/'complete.txt').write_text('finished')
    monkeypatch.setattr(cli, 'prepare', success)
    cli.run_stage(tmp_path, config, 'prepare', resume=True)
    assert (tmp_path/'complete.txt').read_text() == 'finished'
    assert list((tmp_path/'.stage-failed').rglob('partial.txt'))
