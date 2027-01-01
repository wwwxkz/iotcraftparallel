"""Measure USB event-to-decoded-frame time, including replicated ESP32 ticks."""
import argparse
import csv
import datetime
import statistics
import time

from play import Terminal, Fleet
from usb import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frames', type=int, default=30)
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    if args.native:
        from native_client import enable
        enable(False)
    path = ROOT / 'runs' / (datetime.datetime.now(datetime.UTC).strftime('%Y%m%dT%H%M%S%fZ') + '-resident')
    path.mkdir(parents=True)
    fleet = Fleet()
    try:
        assert len(fleet.links) == 3
        with (path / 'frames.csv').open('x', newline='') as raw:
            out = csv.writer(raw)
            out.writerow(['round', 'renderers', 'native', 'frame', 'elapsed_ns', 'board_dt_ms'])
            for block, order in enumerate(((1, 2, 3), (2, 3, 1), (3, 1, 2))):
                for n in order:
                    t = Terminal(fleet, quick=True, seed=42)
                    while t.size != n:
                        t.event(press=1 << 11)
                    # Hide HUD for identical geometry and stable compression.
                    t.event(press=1 << 6)
                    durations = []
                    for i in range(-5, args.frames):
                        start = time.perf_counter_ns()
                        t.event(dx=9, dy=1 if i < args.frames // 2 else -1)
                        t.image()
                        elapsed = time.perf_counter_ns() - start
                        out.writerow([block, n, int(args.native), i, elapsed, t.dt])
                        if i >= 0:
                            durations.append(elapsed)
                    print(block, n, round(1e9 / statistics.mean(durations), 2), flush=True)
                    raw.flush()
    finally:
        fleet.close()


if __name__ == '__main__':
    main()
