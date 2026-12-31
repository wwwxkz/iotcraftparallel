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
    baseline=folder.name=='20261231T161727396529Z'
    if baseline:
        assert digest(folder/'SHA256SUMS')=='29db35b3b8e6788286d9a59d110267d5c2a25d19f3fbbc91e11b9b128530bc40'
        assert m['firmware']=='fffbaed3ef952143151a3fa5186453f60181dc997ccff6d7d2fac2fc0e2d9f5e'
    if folder.name=='20261231T163821046165Z':
        assert digest(folder/'SHA256SUMS')=='a4f8763c3918539f6198bd6423e677b629883c4285f28cc38e94baba1751e511'
        assert m['firmware']=='28a9a8946a7f32f5d92b45afd80f0965e0c36a356bc15db6e7a950d61b1d1b99'
        baseline=True
    if folder.name=='20261231T165522387542Z':
        assert digest(folder/'SHA256SUMS')=='77207c3bac35b2e214cbbccb64fecdf43e9c26a9a292622b8bdcc2c31577d8aa'
        assert m['firmware']=='1cd19297127fc8ae79ae0245273b5317298525d50e7b984b2bd2db5ff8ebd099'
        baseline=True
    if folder.name=='20261231T165857262212Z':
        assert digest(folder/'SHA256SUMS')=='2948cf83e8003908d1bd8910465acc502be11c8bc06fc8c1f77dc6885750c9b8'
        assert m['firmware']=='dfa1dd54718f27add1b32e64d36a7fb3b3a1ff6a47faab3217375d56a4e6dfdd'
        baseline=True
    # The last two runs before native decoding used revision 9149dc2's sources.
    archived = {
        '20261231T170015295691Z': 'b660e5f51081c938e777b1070ee37e241dd38ce7d3857b53f5ec54ae113677c7',
        '20261231T170137851448Z': 'f74733d5989af48adc2c62a00297b3749d11b5237b3b35de518a4a2a08bba1a4',
    }
    if folder.name in archived:
        assert digest(folder/'SHA256SUMS') == archived[folder.name]
        assert m['firmware'] == 'dfa1dd54718f27add1b32e64d36a7fb3b3a1ff6a47faab3217375d56a4e6dfdd'
        baseline = True
    template=(root.parent/'desktop-client/scripts/world_templates/medieval.txt').read_bytes().replace(b'\r\n',b'\n')
    assert m['template'] in [hashlib.sha256(b).hexdigest() for b in (template,template.replace(b'\n',b'\r\n'))]
    with (root/'runs/20261231T161727396529Z/frames.csv').open() as f:
        expected={int(r['frame']):r['sha256'] for r in csv.DictReader(f)}
    for name,h in ([] if baseline else m['sources'].items()):
        assert h==digest(root/('src/main.cpp' if name=='main.cpp' else name)),name
    data=list(csv.DictReader((folder/'frames.csv').open()))
    assert [(int(r['round']),int(r['p']),int(r['frame'])) for r in data]==[(b,p,i) for b,order in enumerate(m['order']) for p in order for i in range(-5,90)]
    for r in data:
        assert expected[int(r['frame'])]==r['sha256']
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
    print('warm-up retries',sum(int(r['retries']) for r in data if int(r['frame'])<0))
    print('PASS',folder.name,'855 displayed frames, 810 measured')
if __name__=='__main__':
    for f in (map(Path,sys.argv[1:]) if sys.argv[1:] else sorted((root/'runs').iterdir())):check(f)
