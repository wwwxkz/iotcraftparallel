"""Deterministic physical crossover on three ESP32s. Outputs raw timings and checksums."""
import csv
import hashlib
import json
import random
from datetime import datetime, UTC
from time import perf_counter_ns

import native_client
from play import Fleet, Terminal, exchange
from usb import ROOT


def run(fleet, out):
    assert len(fleet.links) == 3
    rng = random.Random(261020)
    orders = {}
    for scene in (0, 5):
        seq = [0, 1] * 5
        rng.shuffle(seq)
        orders[scene] = seq
    out.writerow(['scene','pair','period','scan','index','tick_ns','frame_ns',
                  'digest','sha256','probes','misses'])
    for pair in range(10):
        for scene in ((0, 5) if pair % 2 == 0 else (5, 0)):
            ref = {}
            for period in (0, 1):
                scan = orders[scene][pair] ^ period
                t = Terminal(fleet, scene=scene, quick=True, seed=42, scan=scan, fixed=True)
                for i in range(-5, 30):
                    start = perf_counter_ns()
                    t.event(dx=9, dy=1 if i < 15 else -1)
                    middle = perf_counter_ns()
                    img = t.image()
                    finish = perf_counter_ns()
                    assert t.dt == 33 and t.size == 3
                    sig = (fleet.links[0].digest, hashlib.sha256(t.rgb + img.tobytes()).hexdigest())
                    if period == 0:
                        ref[i] = sig
                    counts = ['', '']
                    if i == 29:
                        states = [json.loads(exchange(l, 8)) for l in fleet.links]
                        counts = [states[0][k] for k in ('probes','misses')]
                        assert all([s['probes'],s['misses']] == counts for s in states)
                        assert counts[0] and (counts[1] == counts[0] if scan else counts[1] < counts[0])
                    out.writerow([scene,pair,period,scan,i,middle-start,finish-middle,*sig,*counts])
                    assert ref[i] == sig, (scene, pair, period, i)
            print('matched pair', scene, pair, flush=True)


if __name__ == '__main__':
    native_client.enable()
    dest = ROOT / 'runs' / datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ-cache')
    dest.mkdir(parents=True)
    fleet = Fleet()
    try:
        with (dest/'cache.csv').open('x', newline='') as raw:
            run(fleet, csv.writer(raw))
    finally:
        fleet.close()
