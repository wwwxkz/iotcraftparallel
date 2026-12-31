import argparse,sys,math,time
from pathlib import Path
from display import Display,pg
from usb import ROOT,Fleet,D,Y
from world import World,TEMPLATES
def capture(active):
    pg.event.set_grab(active)
    pg.mouse.set_visible(not active)
    pg.mouse.get_rel()
def move(w,keys,motion,dt):
    x,y,z,a,b=w.player
    a+=motion[0]*.003
    b=max(-1.51,min(1.51,b-motion[1]*.003))
    speed=(12 if keys[pg.K_LSHIFT] else 5)*min(.13,dt)
    forward=(keys[pg.K_w]-keys[pg.K_s])*speed
    side=(keys[pg.K_d]-keys[pg.K_a])*speed
    up=(keys[pg.K_SPACE]-keys[pg.K_LCTRL])*speed
    xyz=[x,y,z]
    for i,delta in enumerate((forward*math.sin(a)+side*math.cos(a),up,side*math.sin(a)-forward*math.cos(a))):
        old=xyz[i]
        xyz[i]=max(.1,min((D,Y,D)[i]-.1,old+delta))
        u,v,t=map(int,xyz)
        if w.blocks[v,t,u] and not w.blocks[int(y),int(z),int(x)]:xyz[i]=old
    w.player=xyz+[a,b]
def play(path,p):
    w=World(path)
    d=Display()
    f=Fleet()
    try:
        f.sync(w)
        grabbed=False;slot=1;fps=0;dirty=True;status='';until=0
        last=time.perf_counter()
        while True:
            now=time.perf_counter()
            dt=now-last;last=now
            for e in pg.event.get():
                if e.type==pg.QUIT or e.type==pg.KEYDOWN and e.key==pg.K_q:return
                if e.type==pg.WINDOWFOCUSLOST:
                    grabbed=False;capture(False)
                if e.type==pg.KEYDOWN:
                    if e.key==pg.K_ESCAPE:grabbed=False;capture(False)
                    if e.key==pg.K_F1:d.help=not d.help
                    if e.key==pg.K_F3:d.hud=not d.hud
                    if e.key==pg.K_m:d.map=not d.map
                    if e.key==pg.K_F6:p=p%3+1;dirty=True;fps=0
                    if e.key==pg.K_F5:
                        status='Saved '+w.save().name;until=now+3
                    if e.key==pg.K_F9:
                        files=sorted((ROOT/'saves').glob('*.json'))
                        if files:
                            w=World(files[-1]);f.sync(w);dirty=True
                        status='Loaded last save' if files else 'No save yet';until=now+2
                    if pg.K_1<=e.key<=pg.K_7:slot=e.key-pg.K_0
                if e.type==pg.MOUSEWHEEL:slot=(slot-1-e.y)%7+1
                if e.type==pg.MOUSEBUTTONDOWN:
                    if not grabbed:
                        grabbed=True;capture(True);d.help=False
                    elif e.button in (1,3):
                        edit=w.edit(0 if e.button==1 else slot)
                        if edit:
                            try:f.sync(w,edit)
                            except IOError:f.sync(w)
                            dirty=True
            if grabbed:
                move(w,pg.key.get_pressed(),pg.mouse.get_rel(),dt)
            if grabbed or dirty:
                try:img,_,_=f.frame(w.player,p)
                except IOError:
                    f.sync(w)
                    img,_,_=f.frame(w.player,p)
                    status='USB frame retried';until=now+2
                dirty=False
            d.draw(img,w,p,fps,slot,status if now<until else '',grabbed)
            if grabbed:
                measured=1/max(.00001,time.perf_counter()-now)
                fps=.85*fps+.15*measured if fps else measured
            else:time.sleep(.03)
    finally:
        capture(False);f.close();pg.quit()
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('world',nargs='?',default='medieval')
    ap.add_argument('--boards',type=int,choices=(1,2,3),default=3)
    args=ap.parse_args()
    path=Path(args.world)
    play(path if path.is_file() else TEMPLATES/(args.world+'.txt'),args.boards)
