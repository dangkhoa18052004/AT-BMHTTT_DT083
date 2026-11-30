import os
import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from dt083.partial_corpus import regions_for, seal_regions, restore_regions


@pytest.mark.parametrize('ratio', [0, .05, .1, .25, .5, 1])
@pytest.mark.parametrize('layout', ['head', 'middle', 'scattered'])
def test_partial_invariants(ratio, layout):
    raw = bytes(range(256))*43
    regions = regions_for(len(raw), ratio, layout, 42)
    assert regions == regions_for(len(raw), ratio, layout, 42)
    assert sum(n for _, n in regions) == int(ratio*len(raw))
    key = AESGCM.generate_key(bit_length=256)
    used = set()
    sealed, metadata = seal_regions(raw, regions, key, 'fixture', used)
    assert len(sealed) == len(raw)
    assert restore_regions(sealed, metadata, key) == raw
    mask = set(i for o, n in regions for i in range(o, o+n))
    assert all(sealed[i] == raw[i] for i in range(len(raw)) if i not in mask)
    assert len(used) == len(regions)
    if metadata:
        bad = bytearray(sealed)
        bad[regions[0][0]] ^= 1
        with pytest.raises(InvalidTag): restore_regions(bytes(bad), metadata, key)


def test_rounding_and_invalid_regions():
    with pytest.raises(ValueError, match='rounds_to_zero'): regions_for(1, .1, 'head', 1)
    assert len(regions_for(4, .5, 'scattered', 1, 20)) == 2
    with pytest.raises(ValueError):
        seal_regions(b'abcde', [(0, 3), (2, 2)], os.urandom(32), 'x', set())
