"""Exercise board-side commands, aim, hotbar, map and replica agreement without saves."""
import json
from play import Fleet, Terminal, exchange


def check(f):
    t = Terminal(f, quick=True, creative=True)

    def state():
        reports = [json.loads(exchange(link, 8)) for link in f.links]
        for report in reports:
            report.pop('heap')
        assert all(r == reports[0] for r in reports)
        return reports[0]

    def command(s, expected='OK'):
        t.event(held=256)
        assert t.screen == 6
        t.event(text=s.encode('ascii'))
        t.event(press=1)
        result = state()
        assert result['status'] == expected, result
        return result

    assert state()['map'] == 1
    assert (t.image() == 3).sum() > 0
    for mode in (2, 0, 1):
        t.event(press=128)
        assert state()['map'] == mode
    t.event(wheel=4)
    assert state()['selected'] == 8
    t.event(wheel=-4)
    assert state()['selected'] == 0
    assert command('give stone 2304', 'PACK FULL')['edits'] == 0
    assert command('give planks 5')['planks'] == 69
    assert command('wall dirt 1 4 2 100 100 100', 'TOO MANY BLOCKS')['edits'] == 0
    assert command('tp 501 40 -510')['origin'] == [457, 33, -554]
    assert command('wall grass 500 38 -514 502 38 -511')['edits'] == 12
    command('place stone 501 40 -514')
    command('look 0 0')
    before = t.image()
    # Target outline lies outside the HUD, using the accent palette index.
    assert (before[25:80, 65:127] == 3).sum() >= 60
    t.event(press=1 << 15)
    assert state()['last'] == [501, 41, -514], state()
    t.event(press=1 << 15)
    assert state()['last'] == [501, 40, -513], state()
    command('remove 501 40 -513')
    assert command('teleport 501 40 -514', 'DESTINATION BLOCKED')['edits'] == 15
    command('look 90 -25')
    t.event(held=256)
    t.event(held=1024)
    t.event(press=1)
    assert state()['status'] == 'OK'
    frame = t.image().tobytes()
    for n in range(1, len(f.links)):
        assert f.frame(None, n)[0].tobytes() == frame
    print('PASS', len(f.links), state())


if __name__ == '__main__':
    fleet = Fleet()
    try:
        check(fleet)
    finally:
        fleet.close()
