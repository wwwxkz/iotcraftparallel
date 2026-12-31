"""Screen on A only. One-worker full frames and rank 0 of three."""
import sys,csv,statistics
from benchmark import pose,sha
from usb import ROOT,Link,json,time
from world import World,TEMPLATES
def main(out):
    with (ROOT/'runs/20261231T161727396529Z/frames.csv').open() as f:
        reference={int(r['frame']):r['sha256'] for r in csv.DictReader(f)}
    link=Link(json.loads((ROOT/'private/ports.json').read_text())[0])
    w=World(TEMPLATES/'medieval.txt')
    try:
        print('heap',link.reset())
        link.request(2,b''.join(bytes(b) for b in w.boxes()))
        with open(out,'x',newline='') as log:
            record=csv.writer(log)
            record.writerow('p frame us worker_us reply_bytes sha256'.split())
            originals={}
            for p in (1,3):
                wall=[];cpu=[]
                for i in range(-5,90):
                    start=time.perf_counter_ns()
                    a,u,n=link.render(pose(i),0,p)
                    elapsed=(time.perf_counter_ns()-start)/1000
                    wall.append(elapsed);cpu.append(u)
                    digest=sha(a.tobytes())
                    record.writerow([p,i,elapsed,u,n,digest])
                    if p==1:
                        assert digest==reference[i],i
                        originals[i]=a[::3].tobytes()
                    else:assert originals[i]==a.tobytes(),i
                print(p,'95 identical',statistics.mean(cpu),statistics.mean(wall),flush=True)
    finally:link.s.close()
if __name__=='__main__':main(sys.argv[1])
