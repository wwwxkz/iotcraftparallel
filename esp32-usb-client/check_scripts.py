"""On-device differential test for scripted scenes and cache invalidation."""
import hashlib
import json

from play import Fleet, Terminal, exchange


def check(f):
    def stats():
        results = [json.loads(exchange(link, 8)) for link in f.links]
        for r in results:
            r.pop('heap')
        assert all(r == results[0] for r in results)
        return results[0]

    for scene in range(5, 11):
        t = Terminal(f, quick=True, scene=scene, fixed=True)
        t.image()
        r = stats()
        assert r['scene'] == scene
        assert r['local'] == (4 if scene in (5,10) else 0)
        print(scene, r['hash'], r['local'])
        if scene == 10:
            for i in range(16):
                t.event()
            assert stats()['active'] == 4
        if scene == 5:
            t.event(press=1<<14)
            assert stats()['active'] == 1
            assert stats()['edits'] == 0

    def trace(scan):
        t = Terminal(f, quick=True, creative=True, fixed=True, scan=scan)
        def command(line, status='OK'):
            t.event(held=256)
            t.event(text=line.encode())
            t.event(press=1)
            assert stats()['status'] == status, (line, stats())
        def snap():
            return hashlib.sha256(t.rgb + t.image().tobytes()).hexdigest(), f.links[0].digest
        command('spawn lamp 0 6 -1')
        command('spawn lamp 0 6 -1','DUPLICATE OR FULL')
        command('spawn_door door 4 5 0')
        assert stats()['local'] == 2
        t.event(press=1<<14)
        assert stats()['active'] == 1
        yield snap()
        command('move lamp -4 6 3')
        command('mqtt status','MQTT OFFLINE')
        command('blink start','LOCAL BLINK ON')
        command('blink stop','LOCAL BLINK OFF')
        command('player_move 0.25 8.5 -1.75', 'DESTINATION BLOCKED')
        command('player_move 0.25 12.5 -1.75')
        command('look 22.5 -15.25')
        yield snap()
        command('place stone 2 11 2')
        yield snap()
        command('remove 2 11 2')
        yield snap()
        for i in range(76):
            t.event(held=8|64|(16 if i < 17 else 0), dx=3)
            if i%10 == 0:
                yield snap()
        assert stats()['origin'][0] != -44
        command('tp -513 20 207')
        yield snap()
    scan = list(trace(True))
    cached = list(trace(False))
    assert scan == cached
    print('PASS scripted scenes and matched edit / travel frames', len(scan))


if __name__ == '__main__':
    fleet = Fleet()
    try:
        check(fleet)
    finally:
        fleet.close()
