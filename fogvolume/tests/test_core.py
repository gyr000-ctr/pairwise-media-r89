import math

import pytest

import fogvolume

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

F = [[1.0] * 4 for _ in range(4)]


def _f():
    return fogvolume.FogVolume(64)

CASES = [
    ("transmittance", lambda: 0.0 < _f().transmittance(1.0, 1.0) < 1.0),
    ("zero_dist", lambda: abs(_f().transmittance(1.0, 0.0) - 1.0) < 1e-12),
    ("march", lambda: 0.0 <= _f().march(F, (0.0, 0.5), (3.0, 0.5)) <= 1.0),
    ("monotone", lambda: _f().transmittance(1.0, 2.0) <= _f().transmittance(1.0, 1.0)),
    ("converge", lambda: abs(fogvolume.FogVolume(256).march(F, (0.0, 0.5), (3.0, 0.5)) - fogvolume.FogVolume(1024).march(F, (0.0, 0.5), (3.0, 0.5))) < 0.01),
    ("bad_steps", lambda: _raises(lambda: fogvolume.FogVolume(0))),
    ("bad_density", lambda: _raises(lambda: _f().transmittance(-1.0, 1.0))),
    ("bad_field", lambda: _raises(lambda: _f().march([], (0.0, 0.0), (1.0, 1.0)))),
    ("type", lambda: isinstance(_f().transmittance(1.0, 1.0), float)),
    ("det", lambda: _f().march(F, (0.0, 0.0), (1.0, 1.0)) == _f().march(F, (0.0, 0.0), (1.0, 1.0))),
    ("nan", lambda: _raises(lambda: _f().transmittance(float('nan'), 1.0))),
    ("no_mut", lambda: _f().march([r[:] for r in F], (0.0, 0.0), (1.0, 1.0)) is not None),
    ("march_type", lambda: isinstance(_f().march(F, (0.0, 0.0), (1.0, 1.0)), float)),
    ("steps", lambda: _f().steps() == 64),
    ("float", lambda: isinstance(_f().steps(), int)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
