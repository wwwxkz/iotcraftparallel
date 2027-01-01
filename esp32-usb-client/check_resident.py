"""On-device regression. Writes only when --save-empty-third is supplied."""
import argparse
import json
import time
import zlib

from play import Fleet, Terminal, exchange


def state(f):
    readings = [json.loads(exchange(link, 8)) for link in f.links]
    print(readings[0], 'max allocations', [r.pop('heap') for r in readings])
    assert all(r == readings[0] for r in readings)
    return readings[0]


def check(f, args):
    t = Terminal(f, seed=42)
    initial = state(f)
    if args.load_third:
        t.event(press=1 << 19)
        t.event(press=1 << 12)
        t.event(press=1 << 10)
        saved = state(f)
        assert saved['status'] == 'LOADED' and saved['edits'] == 1 and saved['planks'] == 4
        t.image()
        return
    assert len(f.links) == 3
    t.event(press=1)
    images = [f.frame(None, n)[0].tobytes() for n in (1, 2, 3)]
    assert images[0] == images[1] == images[2]
    print('identical images', hex(zlib.crc32(images[0])))
    for _ in range(16):
        time.sleep(.075)
        t.event(held=128)
    assert state(f)['logs'] == 1
    t.event(press=16)
    t.event(press=16384, mx=115, my=17)
    assert state(f)['planks'] == 4
    t.event(press=16)
    if args.save_empty_third:
        if initial['slots'] & 4:
            raise RuntimeError('Slot 3 already used')
        t.event(press=2)
        t.event(press=1 << 12)
        assert state(f)['slot'] == 2
        t.event(press=1 << 9)
        saved = state(f)
        assert saved['slots'] & 4 and saved['status'] == 'SAVED ON ESP32'
    for scene in range(5):
        t = Terminal(f, scene=scene, creative=True, quick=True)
        assert state(f)['scene'] == scene
        t.image()
    t = Terminal(f, quick=True, creative=True)
    for _ in range(25):
        time.sleep(.08)
        t.event(held=16 | 64 | 8)
    assert state(f)['origin'] != initial['origin']
    t.image()
    for material in (5, 7):
        t = Terminal(f, scene=3, creative=True, quick=True)
        t.event(press=(1 << 6) | (1 << (22 + material)), dy=320)
        before = t.image()
        t.event(press=1 << 15)
        after = t.image()
        center = int(after[54, 96])
        assert center >> 5 == material
        assert (center >> 2) & 7 == (int(before[54, 96]) >> 5) != 0
        for n in (1, 2):
            assert f.frame(None, n)[0].tobytes() == after.tobytes()
    print('physical regression PASS')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--save-empty-third', action='store_true')
    mode.add_argument('--load-third', action='store_true')
    fleet = Fleet()
    try:
        check(fleet, p.parse_args())
    finally:
        fleet.close()
