"""Hardware screening on worker A against the original run, before scaling."""
from benchmark import pose,sha
from usb import ROOT,Link,json,time
from world import World,TEMPLATES
import csv,statistics
def main():
    w=World(TEMPLATES/'medieval.txt')
    ref=ROOT/'runs/20261231T161727396529Z/frames.csv'
    with ref.open() as f:expected={int(r['frame']):r['sha256'] for r in csv.DictReader(f)}
    l=Link(json.loads((ROOT/'private/ports.json').read_text())[0])
    try:
        print('heap',l.reset(),flush=True)
        l.request(2,b''.join(bytes(b) for b in w.boxes()))
        times=[];compute=[]
        for i in range(-5,90):
            t=time.perf_counter()
            a,u,n=l.render(pose(i),0,1)
            assert sha(a.tobytes())==expected[i],i
            times.append(time.perf_counter()-t);compute.append(u)
            if i%20==0:print(i,u,n,flush=True)
        print('95 identical',statistics.mean(compute),statistics.mean(times))
    finally:l.s.close()
if __name__=='__main__':main()
