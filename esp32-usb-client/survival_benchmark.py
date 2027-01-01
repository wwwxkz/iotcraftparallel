"""Repeatable Wildlands turn with real physics, HUD, USB and display flip."""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import statistics
import time

import numpy as np
from interface import Interface, pg
from historical_play import Session
from usb import ROOT, Fleet


def run():
    output = ROOT/'private'/'survival-runs'/dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%S%fZ')
    output.mkdir(parents=True)
    print(output.name, flush=True)
    d = Interface()
    fleet = Fleet()
    refs = {}
    samples = {p:[] for p in (1,2,3)}
    try:
        session = Session(d, fleet, 3, 314159, 'survival')
        session.load()
        # Run without pointer capture. Input is a deterministic one-turn replay.
        pg.event.set_grab(False)
        pg.mouse.set_visible(True)
        g = session.game
        start = g.w.player.copy()
        meta = dict(seed=g.seed, decoder='native' if fleet.links[0].decoder else 'python',
                    heap=fleet.free, driver=pg.display.get_driver(),clock_MHz=240,baud=921600,
                    blocks=hashlib.sha256(g.w.blocks).hexdigest(),
                    sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')})
        assert meta['driver']!='dummy'
        (output/'manifest.json').write_text(json.dumps(meta,indent=2))
        with (output/'frames.csv').open('x',newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['round','boards','frame','elapsed_ns','sha256','retry'])
            for k, order in enumerate(((1,2,3),(2,3,1),(3,1,2))):
                for p in order:
                    session.p = p
                    g.w.player = start.copy()
                    g.vy, g.grounded, g.clock, g.food = 0., True, 200., 20.
                    session.fps = g.note_time = 0.
                    for i in range(-5,90):
                        for e in pg.event.get():
                            if e.type==pg.QUIT or e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE:
                                raise InterruptedError()
                        now = time.perf_counter_ns()
                        if i==10:
                            g.jump()
                        g.step(1/60,motion=(math.tau/90/.003,0))
                        session.dirty = True
                        session.draw()
                        ns = time.perf_counter_ns()-now
                        session.fps = 1e9/ns
                        digest = hashlib.sha256(session.img).hexdigest()
                        writer.writerow([k,p,i,ns,digest,session.retries])
                        assert refs.setdefault(i,digest)==digest, (k,p,i)
                        if i>=0:
                            samples[p].append(ns/1e6)
                    f.flush()
                    print(k,p,flush=True)
        for p, samples_ms in samples.items():
            assert len(samples_ms)==270
            print(p, 'fps',round(1000/statistics.mean(samples_ms),2),
                  'p95 ms',round(float(np.percentile(samples_ms,95)),2))
    except BaseException as e:
        (output/'stopped.txt').write_text(type(e).__name__)
        raise
    finally:
        fleet.close()
        pg.quit()
        with (output/'SHA256SUMS').open('x') as out:
            for path in sorted(output.iterdir()):
                if path.name!='SHA256SUMS':
                    print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name,file=out)


if __name__=='__main__':
    import sys
    if '--native' in sys.argv:
        import native_client
        native_client.enable()
    run()
