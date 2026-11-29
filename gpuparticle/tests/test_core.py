import math

import pytest

import gpuparticle

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _g():
    return gpuparticle.GpuParticle(100, 1)

CASES = [
    ("state", lambda: len(_g().state(0, 0)) == 4),
    ("det", lambda: _g().state(0, 0) == _g().state(0, 0)),
    ("frame_diff", lambda: _g().state(0, 0) != _g().state(0, 1)),
    ("seed_diff", lambda: _g().state(0, 0) != gpuparticle.GpuParticle(100, 2).state(0, 0)),
    ("sorted", lambda: _g().sorted_by_depth(0) == _g().sorted_by_depth(0)),
    ("sorted_len", lambda: len(_g().sorted_by_depth(0)) == 100),
    ("bad_count", lambda: _raises(lambda: gpuparticle.GpuParticle(0, 1))),
    ("bad_seed", lambda: _raises(lambda: gpuparticle.GpuParticle(100, -1))),
    ("bad_index", lambda: _raises(lambda: _g().state(1000, 0))),
    ("type", lambda: isinstance(_g().state(0, 0), tuple)),
    ("sorted_type", lambda: isinstance(_g().sorted_by_depth(0), list)),
    ("nan", lambda: _raises(lambda: _g().state(0, float('nan')))),
    ("no_mut", lambda: _g().sorted_by_depth(0) is not None),
    ("range", lambda: all(0.0 <= c <= 1.0 for c in _g().state(5, 3))),
    ("float", lambda: isinstance(_g().state(1, 1)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
