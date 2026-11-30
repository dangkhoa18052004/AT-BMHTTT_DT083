import pytest
from dt083.sampling import candidate_offsets, SAMPLERS
from dt083.features import offsets


@pytest.mark.parametrize('sampler', SAMPLERS)
@pytest.mark.parametrize('size', [10, 65536, 150000, 600000])
def test_sampling_bounds_and_budget(sampler, size):
    length, budget = 65536, 262144
    positions = candidate_offsets(size, length, budget, sampler)
    assert positions == candidate_offsets(size, length, budget, sampler)
    assert len(positions)*length <= budget
    assert all(0 <= o <= size-length for o in positions)
    ordered = sorted(positions)
    assert all(b-a >= length for a, b in zip(ordered, ordered[1:]))


def test_legacy_and_adaptive_order():
    assert candidate_offsets(400000, 65536, 262144, 'legacy_interior') == offsets(400000, 65536, 2, 'interior', 4096)
    assert candidate_offsets(400000, 65536, 262144, 'adaptive') == candidate_offsets(400000, 65536, 262144, 'uniform')
    assert candidate_offsets(900000, 65536, 131072, 'random') == candidate_offsets(900000, 65536, 262144, 'random')[:2]
    with pytest.raises(TypeError): candidate_offsets(10, 1, 10, 'head', truth=[])
