"""On-wire byte counts for replicated input and parallel frame delivery."""
import csv
from datetime import datetime, UTC
from time import perf_counter_ns

import native_client
from play import Fleet, Terminal
from usb import ROOT


class Counter:
    def __init__(self, stream):
        self.stream = stream
        self.tx = self.rx = 0

    def __getattr__(self, attr):
        return getattr(self.stream, attr)

    def write(self, data):
        n = self.stream.write(data)
        self.tx += n
        return n

    def read(self, n):
        data = self.stream.read(n)
        self.rx += len(data)
        return data


def run(fleet, out):
    meters = []
    for link in fleet.links:
        link.s = Counter(link.s)
        meters.append(link.s)
    assert len(meters) == 3
    out.writerow(['block', 'renderers', 'hud', 'index', 'tick_ns', 'image_ns',
                  'tick_tx', 'tick_rx', 'frame_tx', 'rx_A', 'rx_B', 'rx_C'])
    for block, order in enumerate(((1, 2, 3), (2, 3, 1), (3, 1, 2))):
        for p in order:
            for j in (0, 1):
                hud = (block + p + j) % 2
                t = Terminal(fleet, quick=True, seed=42)
                while t.size != p:
                    t.event(press=1 << 11)
                t.event(press=0 if hud else 1 << 6)
                for i in range(-5, 30):
                    for m in meters:
                        m.tx = m.rx = 0
                    a = perf_counter_ns()
                    t.event(dx=9, dy=1 if i < 15 else -1)
                    b = perf_counter_ns()
                    tick_tx = sum(m.tx for m in meters)
                    ticks = [m.rx for m in meters]
                    c = perf_counter_ns()
                    t.image()
                    d = perf_counter_ns()
                    out.writerow([block, p, hud, i, b-a, d-c, tick_tx, sum(ticks),
                                  sum(m.tx for m in meters)-tick_tx,
                                  *(m.rx-r for m, r in zip(meters, ticks))])
                print('completed', block, p, hud, flush=True)


if __name__ == '__main__':
    native_client.enable()
    dest = ROOT / 'runs' / datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ-cluster')
    dest.mkdir(parents=True)
    fleet = Fleet()
    try:
        with (dest / 'wire.csv').open('x', newline='') as raw:
            run(fleet, csv.writer(raw))
    finally:
        fleet.close()
