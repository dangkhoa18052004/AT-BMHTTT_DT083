import pytest
from dt083.file_inference import infer_file, validate_bundle


def bundle(threshold=0):
    return dict(model_name='B0', features=['entropy'], threshold=threshold, segment_kib=64, model=None)


def test_early_stop_does_not_read_later(tmp_path):
    (tmp_path/'sample').write_bytes(bytes(range(256))*2048)
    calls = []
    def reader(handle, offset, length):
        calls.append(offset)
        handle.seek(offset)
        return handle.read(length)
    adaptive, trace = infer_file(tmp_path, 'sample', bundle(), 'adaptive', 262144, reader=reader)
    assert len(calls) == 2 and adaptive['actual_bytes_read'] == 131072
    assert adaptive['stop_reason'] == 'positive_early_stop'
    fixed, _ = infer_file(tmp_path, 'sample', bundle(), 'uniform', 262144)
    assert fixed['prediction'] == adaptive['prediction'] == 'encrypted_like'
    assert fixed['segments_read'] == 4


def test_no_early_negative_and_short_reads(tmp_path):
    (tmp_path/'sample').write_bytes(b'a'*262144)
    result, _ = infer_file(tmp_path, 'sample', bundle(8), 'adaptive', 262144)
    assert result['prediction'] == 'no_evidence' and result['segments_read'] == 4
    result, _ = infer_file(tmp_path, 'sample', bundle(), 'head', 262144, reader=lambda h,o,n:b'x')
    assert result['prediction'] == 'inconclusive' and result['actual_bytes_read'] == 1
    (tmp_path/'tiny').write_bytes(b'a')
    result, _ = infer_file(tmp_path, 'tiny', bundle(), 'head', 262144)
    assert result['stop_reason'] == 'too_small' and result['actual_bytes_read'] == 0
    with pytest.raises(ValueError): validate_bundle({**bundle(), 'features':['path']}, 64)
    with pytest.raises(ValueError): infer_file(tmp_path, '../outside', bundle(), 'head', 65536)
