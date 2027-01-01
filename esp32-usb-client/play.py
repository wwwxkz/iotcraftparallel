"""USB game launcher. Keep the legacy movement helper for the reference smoke test."""
import argparse
import math
import random
import time
from pathlib import Path

from display import Display, pg
from usb import ROOT, Fleet, D, Y
from world import World, TEMPLATES
from interface import Interface
from adventure import Game, terrain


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


WORLDS = ['wildlands', *sorted(p.stem for p in TEMPLATES.glob('*.txt'))]


def latest():
    return max((ROOT/'saves').glob('*.json'), default=None)


class Session:
    def __init__(self, display, fleet, boards, seed, mode):
        self.ui, self.fleet, self.p = display, fleet, boards
        self.mode, self.seed = mode, seed
        self.state = 'menu'
        self.world_index = 0
        self.src = None
        self.game = None
        self.fps = 0.
        self.last_jump = -1.
        self.note = ''
        self.hold_off = False
        self.saved = latest() is not None
        self.dirty = True
        self.files = []
        self.page = 0

    def switch(self, state):
        self.state = state
        self.src = None
        self.ui.buttons.clear()
        if self.game:
            self.game.cancel()
        self.last_jump = -1.
        self.hold_off = state=='play' and pg.mouse.get_pressed()[0]
        capture(state=='play')

    def load(self, path=None, preview=False):
        if path is None:
            world = terrain(self.seed)
            game = Game(world, self.mode, self.seed)
        else:
            game = Game(World(path), self.mode)
        self.ui.screen.fill((14, 33, 47))
        self.ui.center('IoTCraft',480,199,font=self.ui.title)
        self.ui.center('Synchronizing world with three boards...',480,285)
        pg.display.flip()
        pg.event.pump()
        try:
            self.fleet.sync(game.w)
        except IOError:
            self.fleet.sync(game.w)
        self.game = game
        self.dirty = True
        self.fps = 0.
        self.note = ''
        self.ui.help = False
        self.switch('menu' if preview else 'play')
        if not preview and not game.creative:
            game.tell('Hold left to gather   /   E to craft')

    def preview(self):
        name = WORLDS[self.world_index]
        self.load(None if name == 'wildlands' else TEMPLATES/(name+'.txt'), preview=True)

    def restore(self, path):
        if not path:
            self.game.tell('No save yet')
            return
        try:
            self.load(path)
        except (ValueError, KeyError, TypeError, IndexError, FileNotFoundError, PermissionError):
            self.note = 'Save cannot be opened'
            self.game.tell(self.note)

    def dispatch(self, action, button=1):
        g = self.game
        if not action:
            return
        if isinstance(action, tuple):
            what, i = action
            if what == 'file':
                self.restore(self.files[i])
            elif what == 'craft':
                g.craft(g.recipes[i])
                self.src = None
            elif self.src is not None:
                g.pack.transfer(self.src,i,button==3)
                self.src = None
            elif g.pack.slots[i]:
                self.src = i
            return
        if action in ('survival','creative'):
            self.mode = action
        elif action in ('prev','next'):
            self.world_index = (self.world_index+(1 if action=='next' else -1))%len(WORLDS)
            self.preview()
        elif action == 'roll':
            self.seed = random.randrange(100000000)
            self.preview()
        elif action == 'start':
            name = WORLDS[self.world_index]
            self.load(None if name=='wildlands' else TEMPLATES/(name+'.txt'))
        elif action == 'load':
            self.restore(latest())
        elif action == 'browse':
            self.files = sorted((ROOT/'saves').glob('*.json'),reverse=True)
            self.page = 0
            self.switch('files')
        elif action == 'older':
            self.page += 1
        elif action == 'newer':
            self.page -= 1
        elif action == 'save' and g.health > 0:
            try:
                g.save()
                self.saved = True
                g.tell('World and inventory saved')
            except OSError:
                g.tell('Cannot write to the saves folder')
        elif action == 'menu':
            self.preview()
        elif action == 'resume':
            if g.health <= 0:
                g.respawn()
            self.dirty = True
            self.switch('play')

    def update_boards(self, edit):
        if edit == 'craft':
            self.switch('inventory')
        elif edit:
            try:
                self.fleet.sync(self.game.w,edit)
            except IOError:
                self.fleet.sync(self.game.w)
            self.dirty = True

    def key(self, k, now):
        g, ui = self.game, self.ui
        if k == pg.K_F6:
            self.p = self.p%3+1
            self.dirty = True
            self.fps = 0.
        if k == pg.K_F9:
            self.dispatch('load')
            return
        if self.state == 'files':
            if k == pg.K_ESCAPE:
                self.switch('menu')
            return
        if self.state == 'menu':
            actions = {pg.K_RETURN:'start',pg.K_LEFT:'prev',pg.K_RIGHT:'next',
                       pg.K_s:'survival',pg.K_c:'creative',pg.K_n:'roll',pg.K_l:'browse'}
            self.dispatch(actions.get(k))
            return
        if k == pg.K_F5:
            self.dispatch('save')
        if self.state in ('pause','dead'):
            if k == pg.K_RETURN or k == pg.K_ESCAPE and self.state=='pause':
                self.dispatch('resume')
            return
        if k in (pg.K_e,pg.K_TAB,pg.K_ESCAPE):
            self.switch('play' if self.state=='inventory' else
                        'pause' if k==pg.K_ESCAPE else 'inventory')
            return
        if pg.K_1 <= k <= pg.K_9:
            g.slot = k-pg.K_1
            if self.src is not None:
                g.pack.transfer(self.src,g.slot)
                self.src = None
            g.cancel()
        if self.state != 'play':
            if k == pg.K_DELETE and self.src is not None and not g.creative:
                g.pack.slots[self.src] = None
                self.src = None
                g.tell('Discarded stack')
            return
        if k == pg.K_SPACE:
            if now-self.last_jump <= .25:
                g.toggle()
                self.last_jump = -1.
            elif g.grounded or g.flying:
                g.jump()
                self.last_jump = now
        if k == pg.K_F4:g.toggle()
        if k == pg.K_r:g.eat()
        if k == pg.K_F1:ui.help = not ui.help
        if k == pg.K_F3:ui.hud = not ui.hud
        if k == pg.K_m:ui.map = not ui.map
        if k == pg.K_g:ui.debug = not ui.debug

    def event(self, e, now):
        if e.type == pg.QUIT or e.type == pg.KEYDOWN and e.key == pg.K_q:
            return False
        if e.type == pg.WINDOWFOCUSLOST and self.state=='play':
            self.switch('pause')
        elif e.type == pg.KEYDOWN:
            self.key(e.key,now)
        elif e.type == pg.MOUSEWHEEL and self.state=='play':
            self.game.slot = (self.game.slot-e.y)%9
            self.game.cancel()
        elif e.type == pg.MOUSEBUTTONDOWN:
            if self.state == 'play':
                if e.button == 3:
                    self.update_boards(self.game.use())
                elif e.button == 1 and self.game.creative:
                    self.update_boards(self.game.dig(1))
            elif e.button in (1,3):
                self.dispatch(self.ui.click(e.pos),e.button)
        return True

    def tick(self, dt, keys, motion, digging):
        g = self.game
        g.step(dt, int(keys[pg.K_w])-int(keys[pg.K_s]),
               int(keys[pg.K_d])-int(keys[pg.K_a]),
               int(keys[pg.K_SPACE])-int(keys[pg.K_LCTRL]),
               keys[pg.K_LSHIFT], motion)
        if not digging:
            self.hold_off = False
        if g.health <= 0:
            self.switch('dead')
        elif digging and not self.hold_off:
            self.update_boards(g.dig(dt))
        else:
            g.cancel()
        self.dirty = True

    def draw(self):
        g, ui = self.game, self.ui
        self.retries = 0
        if self.dirty:
            for attempt in range(3):
                try:
                    camera = [38.5, 13.4, 53.5, .47, -.46] if self.state in ('menu','files') else g.w.player
                    self.img,_,_ = self.fleet.frame(camera,self.p)
                    break
                except IOError:
                    if attempt == 2:
                        raise
                    self.retries += 1
                    time.sleep(.15)
                    for link in self.fleet.links:
                        link.s.reset_input_buffer()
                    self.fleet.sync(g.w)
                    g.tell('USB frame retried')
            self.dirty = False
        ui.lighting(g)
        ui.draw(self.img,g.w,self.p,self.fps,scene_only=True)
        ui.buttons.clear()
        if self.state == 'menu':
            ui.menu(WORLDS[self.world_index],self.seed,self.mode,self.p,self.saved,self.note)
        elif self.state == 'files':
            ui.browser(self.files,self.page,self.note)
        elif self.state == 'inventory':
            ui.inventory(g,self.src)
        elif self.state in ('pause','dead'):
            ui.overlay(g,self.state)
        elif ui.hud or ui.help:
            ui.hud_game(g,self.p,self.fps)
        pg.display.flip()


def play(path=None,p=3,mode='survival',seed=None,menu=None):
    if seed is None:
        seed = random.randrange(100000000)
    if menu is None:
        menu = path is None
    d = Interface()
    fleet = None
    try:
        fleet = Fleet()
        session = Session(d,fleet,p,seed,mode)
        session.load(path,preview=menu)
        last = time.perf_counter()
        while True:
            start = time.perf_counter()
            dt = min(.2,start-last)
            last = start
            old = session.state
            for event in pg.event.get():
                if not session.event(event,start):
                    return
            if session.state=='play' and old=='play':
                session.tick(dt,pg.key.get_pressed(),pg.mouse.get_rel(),pg.mouse.get_pressed()[0])
            session.draw()
            if session.state=='play':
                fps = 1/max(.00001,time.perf_counter()-start)
                session.fps = .85*session.fps+.15*fps if session.fps else fps
            else:
                time.sleep(.025)
                session.game.note_time -= dt
            if session.state != old:
                last = time.perf_counter()
    finally:
        capture(False)
        if fleet:
            fleet.close()
        pg.quit()


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('world',nargs='?')
    ap.add_argument('--mode',choices=('survival','creative'),default='survival')
    ap.add_argument('--seed',type=int)
    ap.add_argument('--boards',type=int,choices=(1,2,3),default=3)
    args = ap.parse_args()
    path = None
    if args.world and args.world!='wildlands':
        path = Path(args.world)
        if not path.is_file():
            path = TEMPLATES/(args.world+'.txt')
        if not path.is_file():
            ap.error('Use a saved world or one of '+', '.join(WORLDS))
    play(path,args.boards,args.mode,args.seed,menu=args.world is None)
