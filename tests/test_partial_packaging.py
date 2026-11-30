import importlib.util
from pathlib import Path


def test_package_omits_new_keys_and_recovery(tmp_path):
    script = Path(__file__).parents[1]/'scripts/package_submission.py'
    spec = importlib.util.spec_from_file_location('partial_packaging', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = tmp_path
    private = tmp_path/'private'
    private.mkdir()
    (private/'opaque.json').write_text('{}')
    key = tmp_path/'new_simulation_key.json'
    key.write_text('{}')
    disguised = tmp_path/'opaque.json'
    disguised.write_text('{"key_hex":"abcdef"}')
    report = tmp_path/'metrics.csv'
    report.write_text('recall\n1\n')
    assert not module.distributable(private/'opaque.json')
    assert not module.distributable(key)
    assert not module.distributable(disguised)
    assert module.distributable(report)
