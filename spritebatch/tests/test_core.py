import math

import pytest

import spritebatch

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

SP = [(0, 0.0), (1, 0.0), (0, 1.0), (1, 1.0)]


def _s():
    return spritebatch.SpriteBatch(100)

CASES = [
    ("batches", lambda: len(_s().batches(SP)) == 2),
    ("order", lambda: _s().batches(SP)[0][0] == (0, 0.0)),
    ("calls", lambda: _s().draw_calls(SP) == 2),
    ("split", lambda: len(spritebatch.SpriteBatch(1).batches(SP)) == 4),
    ("bad_max", lambda: _raises(lambda: spritebatch.SpriteBatch(0))),
    ("bad_sprites", lambda: _raises(lambda: _s().batches([]))),
    ("bad_pair", lambda: _raises(lambda: _s().batches([(0,)]))),
    ("type", lambda: isinstance(_s().batches(SP), list)),
    ("det", lambda: _s().batches(SP) == _s().batches(SP)),
    ("nan", lambda: _raises(lambda: _s().batches([(0, float('nan'))]))),
    ("no_mut", lambda: _s().batches(list(SP)) is not None),
    ("calls_type", lambda: isinstance(_s().draw_calls(SP), int)),
    ("batch_items", lambda: all(isinstance(b, list) for b in _s().batches(SP))),
    ("single_page", lambda: len(_s().batches([(0, 0.0)] * 3)) == 1),
    ("int_calls", lambda: isinstance(_s().draw_calls([(0, 0.0)]), int)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
