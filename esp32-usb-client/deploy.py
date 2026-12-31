"""Local lab launcher. Run with study Python from this client directory."""
from pathlib import Path
import os,sys,shutil,datetime,contextlib,io,gc,hashlib
home=Path(__file__).resolve().parent
os.chdir(home.parents[1]/'study')
sys.path.insert(0,'closure')
import guard as g
assert __debug__
def event(msg):
    text=datetime.datetime.now(datetime.UTC).isoformat()+' '+msg
    with (home/'deployment.log').open('a') as f:print(text,file=f)
    g.record('iotcraft '+msg)
    print(text,flush=True)
g.event=event
old=g.image
pin=(home/'firmware.sha256').read_text().strip()
g.pins['game']=pin
g.pins['screen1']='a1fb8e3a42812dde86c9bb95e942f1c4e175bcb8597a52e26d41c7c268a31bdb'
g.pins['screen2']='682e53d3447e57b1f066f6e6a4e5597f84e59d7e21578351dff82e7561bf1312'
def image(key):
    if key in ('screen1','screen2'):
        previous=g.pins[key]
        b=(home/'private'/previous).read_bytes()
        assert g.sha(b)==previous
        return b
    if key!='game':return old(key)
    b=(home/'private'/pin).read_bytes()
    assert g.sha(b)==pin and len(b)<=g.extent
    return b
g.image=image
prior=g.vault
g.vault=Path('private/iotcraft')
g.vault.mkdir(exist_ok=True)
if __name__=='__main__':
    target=sys.argv[1]
    assert target in ('game','v1','cold')
    order=(0,) if sys.argv[2:]==['pilot'] else (1,0,2)
    for i in order:
        for ext in ['bin','sha']:
            source=prior/f'original{i}.{ext}'
            dest=g.vault/source.name
            if not dest.exists():shutil.copyfile(source,dest)
            assert dest.read_bytes()==source.read_bytes()
        assert g.sha((g.vault/f'original{i}.bin').read_bytes())=='d9d87d1121edee025a178292f28ecf6caa4a60fae90340daaee643607ec010a5'
        g.action(i,target)
        gc.collect()
    if target=='game':
        import json
        (home/'private/ports.json').write_text(json.dumps(g.ports))
    event(''.join('ABC'[i] for i in order)+' finished '+target)
