"""Inject Pygame events into the real terminal and read diagnostics on all boards."""
import pygame as pg
import json
from types import SimpleNamespace
import play

def key(k):
    return pg.event.Event(pg.KEYDOWN, key=k)

if __name__ == '__main__':
    f = play.Fleet()
    original = pg.event.get
    events = iter([[], [key(pg.K_BACKQUOTE)], [pg.event.Event(pg.TEXTINPUT, text='give quartz_block 2')],
                   [key(pg.K_RETURN)], [key(pg.K_m)]])
    try:
        # Keep the five frame inputs independent of actual window focus events.
        pg.event.get = lambda: next(events)
        args = SimpleNamespace(quick=True, scene=1, creative=True, seed=42, name='test',
                               room='test', host=False, boards=3, frames=5)
        play.run(args, f, None)
        for link in f.links:
            s = json.loads(play.exchange(link, 8))
            assert s['logs'] == 66 and s['map'] == 2, s
        print('Pygame console and M key PASS')
    finally:
        pg.event.get = original
        pg.quit()
        f.close()
