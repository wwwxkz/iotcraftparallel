from pathlib import Path
import datetime as dt,time,json,hashlib,csv,math,platform,sys,statistics
from display import Display,pg
from world import World,TEMPLATES
from usb import Fleet,ROOT,np
def pose(i):
    a=2*math.pi*i/90
    return (44.5+15*math.sin(a),7.5+3*math.sin(a*2),47.5+11*math.cos(a),
            math.atan2(-15*math.sin(a),15+11*math.cos(a)),-.30+.12*math.cos(a))
def sha(b):return hashlib.sha256(b).hexdigest()
def seal(path):
    with (path/'SHA256SUMS').open('x') as f:
        for p in sorted(path.iterdir()):
            if p.name!='SHA256SUMS':print(sha(p.read_bytes()),' ',p.name,file=f)
def summarize(path):
    records=list(csv.DictReader((path/'frames.csv').open()))
    valid=[r for r in records if int(r['frame'])>=0]
    assert len(valid)==810
    for i in range(90):
        group=[r for r in valid if int(r['frame'])==i]
        assert len(group)==9 and len({r['sha256'] for r in group})==1
    with (path/'summary.csv').open('x',newline='') as out:
        writer=csv.writer(out)
        writer.writerow('boards frames seconds fps speedup median_ms p95_ms retries mean_reply_bytes'.split())
        for p in range(1,4):
            g=[r for r in valid if int(r['p'])==p]
            durations=np.array([int(r['elapsed_ns']) for r in g])/1e6
            assert len(g)==270
            fps=1000/durations.mean()
            if p==1:base=fps
            row=[p,len(g),durations.sum()/1000,fps,fps/base,*np.percentile(durations,[50,95]),sum(int(r['retries']) for r in g),statistics.mean(int(r['bytes']) for r in g)]
            writer.writerow(row)
            print(' '.join(f'{v:.3f}' for v in row))
def run():
    folder=ROOT/'runs'/dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True)
    print(folder.name,flush=True)
    template=TEMPLATES/'medieval.txt'
    w=World(template)
    d=Display()
    fleet=None
    orders=[[1,2,3],[2,3,1],[3,1,2]]
    try:
        fleet=Fleet();fleet.sync(w)
        pin=ROOT/('firmware.sha256' if (ROOT/'private/lab.py').exists() else 'private/installed.sha256')
        meta=dict(firmware=pin.read_text().strip() if pin.exists() else 'external-unverified',free=fleet.free,clock_MHz=240,baud=921600,
            python=platform.python_version(),pygame=pg.version.ver,numpy=np.__version__,driver=pg.display.get_driver(),
            template=sha(template.read_bytes()),order=orders,screen=[960,540],render=[192,108],cores=2,
            sources={p.name:sha(p.read_bytes()) for p in [*ROOT.glob('*.py'),ROOT/'src/main.cpp',ROOT/'platformio.ini']})
        if fleet.links[0].decoder is not None:
            meta['decoder'] = 'native'
            meta['decoder_sha256'] = sha(Path(fleet.links[0].decoder._name).read_bytes())
            for source in (ROOT/'native/decode.c', ROOT/'native/codes.json'):
                meta['sources'][source.relative_to(ROOT).as_posix()] = sha(source.read_bytes())
        if fleet.configuration:
            del meta['sources']['main.cpp'], meta['sources']['platformio.ini']
            for name in ('experimental/src/main.cpp', 'experimental/src/table.h', 'experimental/platformio.ini'):
                meta['sources'][name] = sha((ROOT/name).read_bytes())
            meta['configuration'] = fleet.configuration
            meta['firmware'] = 'experimental-unverified'
        assert meta['driver']!='dummy'
        (folder/'manifest.json').write_text(json.dumps(meta,indent=2))
        with (ROOT/'runs/20261231T161727396529Z/frames.csv').open() as original:
            expected={int(r['frame']):r['sha256'] for r in csv.DictReader(original)}
        ref={}
        with (folder/'frames.csv').open('x',newline='') as file:
            writer=csv.writer(file)
            writer.writerow('round p frame elapsed_ns retries bytes worker_us sha256'.split())
            for b,order in enumerate(orders):
                for p in order:
                    fps=0
                    for i in range(-5,90):
                        for e in pg.event.get():
                            if e.type==pg.QUIT or e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE:raise InterruptedError()
                        w.player=list(pose(i))
                        start=time.perf_counter_ns()
                        for retry in range(4):
                            try:
                                img,us,sizes=fleet.frame(w.player,p)
                                break
                            except IOError as ex:
                                with (folder/'errors.jsonl').open('a') as err:print(json.dumps([b,p,i,retry,type(ex).__name__]),file=err)
                                if retry==3:raise
                                time.sleep(.15)
                                fleet.sync(w)
                        d.draw(img,w,p,fps,note=f'Benchmark   /   {b+1} of 3    •    {max(i+1,0):02d} / 90')
                        elapsed=time.perf_counter_ns()-start
                        fps=1e9/elapsed
                        pixels=img.tobytes()
                        digest=sha(pixels)
                        writer.writerow([b,p,i,elapsed,retry,sum(sizes),' '.join(map(str,us)),digest])
                        file.flush()
                        assert digest==expected[i],('reference pixel mismatch',b,p,i)
                        assert ref.setdefault(i,pixels)==pixels,(b,p,i)
                        if p==3 and i==16 and b==0:
                            pg.image.save(d.screen,str(folder/'benchmark.png'))
                            d.draw(img,w,p,fps)
                            pg.image.save(d.screen,str(folder/'game.png'))
                    print('complete',b,p,flush=True)
        summarize(folder)
    except BaseException as ex:
        (folder/'stopped.txt').write_text(type(ex).__name__)
        raise
    finally:
        if fleet:fleet.close()
        pg.quit()
        seal(folder)
if __name__=='__main__':run()
