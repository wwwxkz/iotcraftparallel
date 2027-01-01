"""Reproduce the communication table from actual serial reads and writes."""
import csv
from pathlib import Path
from statistics import mean

root = Path(__file__).parent
rows = [{k: int(v) for k,v in row.items()} for row in csv.DictReader((root/'wire.csv').open())]
assert len(rows) == 630
assert len({(r['block'],r['renderers'],r['hud'],r['index']) for r in rows}) == 630
out = []
for hud in (0,1):
    for p in (1,2,3):
        part = [r for r in rows if r['hud']==hud and r['renderers']==p]
        assert sorted(r['index'] for r in part) == sorted(list(range(-5,30))*3)
        assert sorted(r['block'] for r in part)==sorted(list(range(3))*35)
        g = [r for r in part if r['index']>=0]
        totals = [r['tick_ns']+r['image_ns'] for r in g]
        tick = mean(r['tick_ns'] for r in g)/1e6
        image = mean(r['image_ns'] for r in g)/1e6
        counts = [[r['rx_'+c] for c in 'ABC'] for r in g]
        assert all(all(v>0 for v in x[:p]) and not any(x[p:]) for x in counts)
        rx = mean(map(sum,counts))
        heaviest = mean(map(max,counts))
        tx = mean(r['frame_tx'] for r in g)
        ctrl = mean(r['tick_tx']+r['tick_rx'] for r in g)
        fps = 1e9/mean(totals)
        print(hud,p,round(fps,2),'tick/image',round(tick,2),round(image,2),'ctrl,tx,rx,max',ctrl,tx,round(rx,2),round(heaviest,2),'p95',round(sorted(totals)[85]/1e6,2))
        out.append(['on' if hud else 'off',p,len(g),tick,image,fps,sorted(totals)[85]/1e6,ctrl,tx,rx,heaviest,heaviest*10000/921600])
with (root/'summary.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['hud','p','n','tick_ms','image_ms','fps','p95_ms','tick_B','frame_tx_B','frame_rx_B','max_rx_B','min_rx_ms'])
    w.writerows(out)
with (root/'profile.tex').open('w') as f:
    for label,p,n,t,i,fps,q,c,x,y,m,b in out:
        print(f'{label} & {p} & {t:.2f} & {i:.2f} & {fps:.2f} & {q:.2f} & {y:.0f} & {m:.0f} & {b:.2f} '+r'\\',file=f)
