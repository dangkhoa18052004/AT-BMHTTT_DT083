"""Sampling sees only size and configuration, never region truth or labels."""
import random
from .features import offsets

SAMPLERS = ['legacy_start', 'legacy_interior', 'head', 'uniform', 'random', 'adaptive']


def candidate_offsets(size, length, budget_bytes, sampler, seed=42, margin_bytes=0):
    if sampler not in SAMPLERS or length <= 0 or budget_bytes < 0 or margin_bytes < 0:
        raise ValueError('Invalid sampling configuration')
    maximum = budget_bytes // length
    if maximum == 0:
        return []
    if sampler.startswith('legacy_'):
        return offsets(size, length, min(2, maximum), sampler[7:], 4096)
    slots = max(0, (size - 2*margin_bytes) // length)
    count = min(maximum, slots)
    if count == 0:
        return []
    if sampler == 'head':
        indices = range(count)
    elif sampler == 'random':
        # Full permutation gives prefix consistency across budgets.
        indices = random.Random(seed).sample(range(slots), slots)[:count]
    else:
        # Fixed and adaptive share exactly this sequence at a given budget.
        indices = [round(i*(slots-1)/(count-1)) for i in range(count)] if count > 1 else [(slots-1)//2]
    return [margin_bytes + i*length for i in indices]
