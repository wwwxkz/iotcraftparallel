"""Opt-in native unpacking. The default firmware needs no configuration message."""
import ctypes
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

import usb

SOURCES = usb.ROOT / 'native'


def build():
    codebook = (SOURCES / 'codes.json').read_bytes()
    source = (SOURCES / 'decode.c').read_bytes()
    key = hashlib.sha256(codebook + source + Path(__file__).read_bytes()).hexdigest()[:16]
    target = SOURCES / f'decode-{key}.dll'
    if target.exists():
        return target

    # Internal nodes have positive indices. Leaves encode -(symbol + 1).
    tree = [[0, 0]]
    codes = json.loads(codebook)
    if len(codes) != 257:
        raise ValueError('Expected byte codes plus a stop symbol')
    for symbol, code in enumerate(codes):
        node = 0
        for bit in map(int, code[:-1]):
            if not tree[node][bit]:
                tree[node][bit] = len(tree)
                tree.append([0, 0])
            node = tree[node][bit]
            if node < 0:
                raise ValueError('Prefix collision')
        branch = int(code[-1])
        if tree[node][branch]:
            raise ValueError('Duplicate or ambiguous code')
        tree[node][branch] = -1 - symbol
    if len(tree) != 256 or not all(all(row) for row in tree):
        raise ValueError('Incomplete prefix tree')
    initializer = str(tree).replace('[', '{').replace(']', '}')
    (SOURCES / 'tree.h').write_text('static const short tree[256][2]=' + initializer + ';')
    subprocess.run([sys.executable, '-m', 'ziglang', 'cc', '-O3', '-shared',
                    'decode.c', '-o', target.name], cwd=SOURCES, check=True)
    return target


def enable(experimental=False):
    lib = ctypes.CDLL(str(build()))
    lib.unpack.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p,
                           ctypes.c_int, ctypes.c_int]
    lib.unpack.restype = ctypes.c_int
    usb.Link.decoder = lib
    if experimental:
        usb.Fleet.configuration = (911, 6)


if __name__ == '__main__':
    args = sys.argv[1:]
    experimental = '--experimental' in args
    if experimental:
        args.remove('--experimental')
    entry = 'play'
    for mode in ('benchmark', 'smoke', 'compare'):
        if '--' + mode in args:
            args.remove('--' + mode)
            entry = mode
            break
    if entry == 'benchmark' and not experimental:
        entry = 'resident_benchmark'
        args.append('--native')
    else:
        enable(experimental)
    path = str(usb.ROOT / (entry + '.py'))
    sys.argv = [path, *args]
    runpy.run_path(path, run_name='__main__')
