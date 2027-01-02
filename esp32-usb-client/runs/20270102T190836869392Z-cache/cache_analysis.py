"""Reproduce the paired cache analysis with the Python standard library."""
from csv import DictReader, writer
from itertools import combinations
from pathlib import Path
from statistics import mean
from random import Random

root = Path(__file__).parent
rows = list(DictReader((root/'cache.csv').open()))
assert len(rows) == 1400
data = {(int(r['scene']),int(r['pair']),int(r['period']),int(r['index'])):r for r in rows}
assert len(data)==1400
rng = Random(260103)
table = []
for scene, label in ((0,'Wildlands'), (5,'Room')):
    pairs = []
    groups = {0:[], 1:[]}
    for pair in range(10):
        cells = {}
        for period in (0,1):
            seq = [data[scene,pair,period,i] for i in range(-5,30)]
            scan = int(seq[0]['scan'])
            assert all(int(r['scan'])==scan for r in seq)
            for i,r in enumerate(seq,-5):
                other = data[scene,pair,1-period,i]
                assert r['sha256']==other['sha256'] and r['digest']==other['digest']
            measured = seq[5:]
            times = [mean(int(r[name]) for r in measured)/1e6 for name in ('tick_ns','frame_ns')]
            cells[scan] = times
            groups[scan].append((times,int(seq[-1]['misses']),int(seq[-1]['probes'])))
        diff = cells[1][0]-cells[0][0]
        pairs.append((int(seq[0]['scan']),diff,sum(cells[1])-sum(cells[0])))
    assert sum(r[0] for r in pairs)==5
    def paired(col):
        z = [[r[col] for r in pairs if r[0]==order] for order in (0,1)]
        samples = sorted(sum(sum(rng.choices(v,k=5)) for v in z)/10 for _ in range(20000))
        return mean(r[col] for r in pairs), samples[499], samples[19499]
    estimate,lo,hi = paired(1)
    # Under the sharp null, fixed second-minus-first differences are exchangeable
    # over all 252 balanced period assignments within this route.
    deltas = [v if order else -v for order,v,_ in pairs]
    stats = [(2*sum(deltas[i] for i in chosen)-sum(deltas))/10 for chosen in combinations(range(10),5)]
    p = sum(abs(v)>=abs(estimate)-1e-10 for v in stats)/len(stats)
    print(label,'tick',estimate,lo,hi,'p',p,'total',paired(2),'pairs faster',sum(r[1]>0 for r in pairs))
    for scan,name in ((1,'scan'),(0,'cache')):
        cell = groups[scan]
        tick = mean(x[0][0] for x in cell)
        total = mean(sum(x[0]) for x in cell)
        hit = 100*(1-sum(x[1] for x in cell)/sum(x[2] for x in cell))
        table.append([label,name,tick,total,1000/total,hit,estimate,lo,hi,p])
        print(label,name,'ms',tick,total,'fps',1000/total,'hit',hit)
with (root/'cache-summary.csv').open('w',newline='') as f:
    w=writer(f)
    w.writerow(['route','method','tick_ms','total_ms','fps','hit_pct','tick_gain','ci_low','ci_high','exact_p'])
    w.writerows(table)
with (root/'cache-table.tex').open('w') as f:
    for label,name,tick,total,fps,hit,*_ in table:
        print(f'{label} & {name} & {tick:.2f} & {total:.2f} & {fps:.2f} & {hit:.1f} '+r'\\',file=f)

from statistics import median
for scene in (0,5):
    raw = [r for r in rows if int(r['scene'])==scene and int(r['index'])>=0]
    for fields in (['tick_ns'],['tick_ns','frame_ns']):
        def cell(pair,scan):
            return [sum(int(r[k]) for k in fields)/1e6 for r in raw if int(r['pair'])==pair and int(r['scan'])==scan]
        diff=[mean(cell(i,1))-mean(cell(i,0)) for i in range(10)]
        loo=[mean(diff[:i]+diff[i+1:]) for i in range(10)]
        print(scene, fields, 'paired median', round(median(diff),3),'LOO',round(min(loo),3),round(max(loo),3),
              'max ms',max(sum(int(r[k]) for k in fields)/1e6 for r in raw))
        print('pair differences', [round(v,3) for v in diff])
