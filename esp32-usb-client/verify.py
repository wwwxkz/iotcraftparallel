"""Offline integrity and frame equivalence checks. No serial ports opened."""
import csv,hashlib,sys,json,statistics
from pathlib import Path
root=Path(__file__).resolve().parent
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def check(folder):
    assert __debug__
    seal={name:h for h,name in (l.split(maxsplit=1) for l in (folder/'SHA256SUMS').read_text().splitlines())}
    assert set(seal)=={p.name for p in folder.iterdir() if p.name!='SHA256SUMS'}
    for name,h in seal.items():assert digest(folder/name)==h
    if (folder/'stopped.txt').exists():
        print(folder.name,'stopped, retained')
        return
    m=json.loads((folder/'manifest.json').read_text())
    assert m['driver']=='windows' and m['order']==[[1,2,3],[2,3,1],[3,1,2]]
    assert m['firmware']==(root/'firmware.sha256').read_text().strip()
    assert m['template']==digest(root.parent/'desktop-client/scripts/world_templates/medieval.txt')
    for name,h in m['sources'].items():
        assert h==digest(root/('src/main.cpp' if name=='main.cpp' else name)),name
    data=list(csv.DictReader((folder/'frames.csv').open()))
    assert [(int(r['round']),int(r['p']),int(r['frame'])) for r in data]==[(b,p,i) for b,order in enumerate(m['order']) for p in order for i in range(-5,90)]
    for r in data:
        times=list(map(int,r['worker_us'].split()))
        assert len(times)==int(r['p']) and min(times)>0 and max(times)*1000<int(r['elapsed_ns'])
    for i in range(-5,90):
        assert len({r['sha256'] for r in data if int(r['frame'])==i})==1
    assert len({r['sha256'] for r in data})>=90
    summary=list(csv.DictReader((folder/'summary.csv').open()))
    assert len(summary)==3
    for p,row in enumerate(summary,1):
        grp=[r for r in data if int(r['p'])==p and int(r['frame'])>=0]
        fps=1e9/statistics.mean(int(r['elapsed_ns']) for r in grp)
        assert abs(float(row['fps'])-fps)<1e-8 and len(grp)==270
        print(p,round(fps,3),'fps',row['retries'],'retries')
    print('PASS',folder.name,'855 displayed frames, 810 measured')
if __name__=='__main__':
    for f in (map(Path,sys.argv[1:]) if sys.argv[1:] else sorted((root/'runs').iterdir())):check(f)
