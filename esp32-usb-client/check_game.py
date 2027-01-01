"""Physical gameplay acceptance on provisioned ESP32s. No flash operations."""
import argparse
from collections import defaultdict
from pathlib import Path
import tempfile
import numpy as np
import historical_play as play
import world
from adventure import LOG, BENCH, WOOD_PICK, STICK, STONE, PLANK
from interface import Interface, pg
from usb import Fleet


def test(output=None):
    if output:
        output.mkdir(parents=True,exist_ok=False)
    ui = Interface()
    fleet = Fleet()
    session = play.Session(ui, fleet, 3, 314159, 'survival')
    old = play.ROOT, world.ROOT
    def capture(name):
        session.draw()
        pg.event.pump()
        if output:
            pg.image.save(ui.screen,str(output/(name+'.png')))
    def click(action):
        rect = next(r for r,a in ui.buttons if a==action)
        session.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=rect.center),1.)
    def key(k, when=1.):
        session.event(pg.event.Event(pg.KEYDOWN,key=k),when)
    def parity():
        s = session.game
        images = [fleet.frame(s.w.player,p)[0] for p in (1,2,3)]
        assert all(np.array_equal(images[0],x) for x in images)
        assert np.any(images[0])
    try:
        with tempfile.TemporaryDirectory() as folder:
            play.ROOT = world.ROOT = Path(folder)
            session.load(preview=True)
            capture('menu')
            click('start')
            capture('spawn')
            parity()
            g = session.game
            assert g.grounded and not g.flying
            for _ in range(12):
                session.tick(.1,defaultdict(int),(0,0),True)
            assert g.pack.total(LOG)==1
            key(pg.K_e)
            capture('bag')
            click(('craft',0))
            capture('planks')
            click(('craft',3))
            assert g.held==BENCH
            key(pg.K_e)
            g.w.player[4] = -.62
            session.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=3),1.)
            assert g.near
            capture('placed')
            session.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=3),1.)
            assert session.state=='inventory'
            capture('bench')
            # Controlled supplies to exercise actual tool crafting at a placed bench.
            assert g.pack.transact({}, {PLANK:5})
            click(('craft',1))
            assert g.pack.total(STICK)==4
            click(('craft',5))
            assert g.pack.total(WOOD_PICK)==1
            index = next(i for i,s in enumerate(g.pack.slots) if s and s[0]==WOOD_PICK)
            click(('slot',index))
            key(pg.K_8)
            assert g.held==WOOD_PICK
            capture('pick')
            key(pg.K_ESCAPE)
            assert session.state=='play'
            key(pg.K_SPACE)
            session.tick(.12,defaultdict(int),(0,0),False)
            assert g.w.player[1]>6.8
            key(pg.K_SPACE,1.15)
            assert g.flying
            key(pg.K_F4)
            assert not g.flying
            for _ in range(20):
                session.tick(.1,defaultdict(int),(0,0),False)
            assert g.grounded
            g.w.player[4] = -1.5
            for _ in range(6):
                session.tick(.1,defaultdict(int),(0,0),True)
            assert g.pack.slots[7][2]==31
            session.tick(.1,defaultdict(int),(0,0),False)
            key(pg.K_m)
            g.clock = 0.
            capture('night')
            parity()
            key(pg.K_F5)
            assert play.latest()
            key(pg.K_F9)
            restored = session.game
            assert restored is not g and restored.near
            assert np.array_equal(g.w.blocks,restored.w.blocks)
            assert g.pack.slots==restored.pack.slots
            parity()
            key(pg.K_ESCAPE)
            capture('pause')
            click('menu')
            capture('menu2')
            click('browse')
            capture('files')
            click(('file',0))
            assert session.game.held==WOOD_PICK
            key(pg.K_ESCAPE)
            capture('returned')
            click('menu')
            capture('new')
            click('next')
            capture('template')
            click('creative')
            capture('creative')
            click('start')
            assert session.game.creative and session.game.flying
            key(pg.K_F6)
            assert session.p==1
            capture('fly')
            parity()
            session.game.health = 0
            session.tick(.01,defaultdict(int),(0,0),False)
            capture('dead')
            assert session.state=='dead'
            click('resume')
            assert session.game.health==20
            key(pg.K_ESCAPE)
            capture('pause2')
            print('PASS menu, harvest, craft, place, bench, jump, flight, night, save/load, A/AB/ABC', flush=True)
    finally:
        play.ROOT,world.ROOT = old
        play.capture(False)
        fleet.close()
        pg.quit()


if __name__=='__main__':
    args = argparse.ArgumentParser()
    args.add_argument('--native',action='store_true')
    args.add_argument('--output',type=Path)
    opt = args.parse_args()
    if opt.native:
        import native_client
        native_client.enable()
    test(opt.output)
