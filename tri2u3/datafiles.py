"""The package's data files (tri2u3/data), read the same way on every system: UTF-8, file closed at once."""
import functools
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')


@functools.lru_cache(maxsize=None)
def load_json(name):
    """Parsed once per run and shared: callers only read it."""
    with open(os.path.join(DATA, name), encoding='utf-8') as f:
        return json.load(f)


def load_bytes(name):
    with open(os.path.join(DATA, name), 'rb') as f:
        return f.read()
