import math

import pytest

import decalqueue

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _d():
    return decalqueue.DecalQueue(3)

CASES = [
    ("push", lambda: isinstance(_d().push('a', 1), bool)),
    ("order", lambda: (lambda q: (q.push('a', 1), q.push('b', 5), q.drain()[0])[2] == 'b')(_d())),
    ("stable", lambda: (lambda q: (q.push('a', 1), q.push('b', 1), q.drain()[0])[2] == 'a')(_d())),
    ("cap", lambda: (lambda q: [q.push(str(i), i) for i in range(6)] and q.size() <= 3)(_d())),
    ("drain", lambda: isinstance(_d().drain(), list)),
    ("bad_cap", lambda: _raises(lambda: decalqueue.DecalQueue(0))),
    ("bad_decal", lambda: _raises(lambda: _d().push('', 1))),
    ("bad_priority", lambda: _raises(lambda: _d().push('a', -1))),
    ("type", lambda: isinstance(_d().push('a', 1), bool)),
    ("det", lambda: (lambda q: (q.push('a', 1), q.size())[1])(_d()) == (lambda q: (q.push('a', 1), q.size())[1])(_d())),
    ("nan", lambda: _raises(lambda: _d().push('a', float('nan')))),
    ("no_mut", lambda: _d().push('a', 1) is not None),
    ("size_type", lambda: isinstance(_d().size(), int)),
    ("drain_type", lambda: isinstance(_d().drain(), list)),
    ("dup", lambda: (lambda q: (q.push('a', 1), q.push('a', 2), len(q.drain()))[2] <= 2)(_d())),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
