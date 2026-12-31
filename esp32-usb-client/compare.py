"""Render each camera independently on each device, outside the FPS test."""
import random,math
from usb import Fleet
from world import World,TEMPLATES

def main():
    rng=random.Random(7175)
    fleet=Fleet()
    count=0
    try:
        for path in sorted(TEMPLATES.glob('*.txt')):
            world=World(path)
            fleet.sync(world)
            views=[world.player,[44,4,44,0,0],[33,1,48,math.pi/2,0],
                   [44.5,13.1,44.5,.58,-1.49],[42.5,2.5,42.5,1,1.46]]
            views.extend([rng.uniform(8,80),rng.uniform(1,15),rng.uniform(8,80),
                          rng.uniform(-math.pi,math.pi),rng.uniform(-1.4,.55)] for _ in range(15))
            for i,view in enumerate(views):
                if i==13:
                    world.put(3,0,1,0,0,15,0)
                    fleet.sync(world)
                frames=list(fleet.pool.map(lambda l:l.render(view,0,1)[0].tobytes(),fleet.links))
                assert len(set(frames))==1,(path.name,i,view)
                count+=1
            print('matched',path.name,flush=True)
        print('PASS',count,'independent views on A/B/C')
    finally:fleet.close()
if __name__=='__main__':main()
