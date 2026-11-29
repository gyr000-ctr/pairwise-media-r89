import math

import pytest

import texsprite

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

R1 = (0, 0, 16, 16)


def _s():
    return texsprite.TexSprite(256, 1)

CASES = [
    ("uv", lambda: len(_s().uv(R1, 0)) == 4),
    ("range", lambda: all(0.0 <= c <= 1.0 for c in _s().uv(R1, 0))),
    ("inset", lambda: isinstance(_s().inset(R1, 0), tuple)),
    ("mip_shrink", lambda: _s().uv(R1, 2)[2] <= _s().uv(R1, 0)[2]),
    ("inside", lambda: _s().inset(R1, 0)[0] >= _s().uv(R1, 0)[0] - 1e-12),
    ("bad_size", lambda: _raises(lambda: texsprite.TexSprite(0, 1))),
    ("bad_pad", lambda: _raises(lambda: texsprite.TexSprite(256, 0))),
    ("bad_rect", lambda: _raises(lambda: _s().uv((0, 0, 0, 16), 0))),
    ("type", lambda: isinstance(_s().uv(R1, 0), tuple)),
    ("det", lambda: _s().uv(R1, 0) == _s().uv(R1, 0)),
    ("nan", lambda: _raises(lambda: _s().uv((0, 0, float('nan'), 16), 0))),
    ("no_mut", lambda: _s().inset(R1, 1) is not None),
    ("inset_type", lambda: isinstance(_s().inset(R1, 1), tuple)),
    ("two_rects", lambda: isinstance(_s().overlap([(0, 0, 8, 8), (8, 0, 8, 8)]), bool)),
    ("float", lambda: isinstance(_s().uv(R1, 0)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
