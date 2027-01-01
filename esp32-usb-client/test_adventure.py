"""Deterministic game simulation tests. No display or devices required."""
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np
from adventure import (Game, World, Pack, terrain, EYE, DAY, LIFE, LOG, GRASS, STONE,
                       BENCH, PLANK, BERRY, MEAL, STICK, PICK, AXE, WOOD_AXE, WOOD_PICK, SPADE)
from world import TEMPLATES


def plain():
    w = World()
    w.blocks[0] = STONE
    w.blocks[1] = GRASS
    w.player = [44.5, 2+EYE, 45.5, 0., 0.]
    g = Game(w,seed=5)
    g.pack = Pack()  # No starter ration in controlled inventory fixtures.
    g.slot = 0
    return g


def make(game,item):
    return game.craft(next(r for r in game.recipes if r.item==item))


class Rules(unittest.TestCase):
    def test_seed(self):
        for seed in range(15):
            g = Game(terrain(seed),seed=seed)
            self.assertTrue(g.grounded)
            self.assertEqual(g.block(g.w.target(8)[0]),LOG)
            self.assertTrue(np.array_equal(terrain(seed).blocks,g.w.blocks))
            self.assertFalse(np.array_equal(terrain(seed+1).blocks,g.w.blocks))

    def test_stack_operations(self):
        p = Pack()
        self.assertTrue(p.transact({}, {STONE:99}))
        self.assertEqual([s[1] for s in p.slots[:2]], [64,35])
        p.transfer(1,2,True)
        self.assertEqual([s[1] for s in p.slots[:3]], [64,17,18])
        p.transfer(1,2)
        self.assertIsNone(p.slots[1])
        self.assertEqual(p.total(STONE),99)
        self.assertFalse(p.transact({STONE:100}, {PICK:1}))
        self.assertEqual(p.total(STONE),99)
        self.assertTrue(p.transact({STONE:99},{PICK:2}))
        self.assertEqual(p.slots[:2],[[PICK,1,96],[PICK,1,96]])
        p.transfer(0,8)
        self.assertEqual(p.slots[8],[PICK,1,96])

    def test_atomic_full(self):
        g = plain()
        g.change((44,3,44), LOG)
        g.pack.transact({}, {STONE:36*64})
        self.assertIsNone(g.dig(2))
        self.assertEqual(g.block((44,3,44)),LOG)
        self.assertFalse(g.pack.transact({STONE:1},{LOG:1}))
        self.assertEqual(g.pack.total(STONE),36*64)

    def test_real_progression(self):
        g = plain()
        for z in [44,43,42]:
            g.change((44,3,z),LOG)
            self.assertIsNotNone(g.dig(1.1))
            self.assertTrue(make(g,PLANK))
        self.assertTrue(make(g,BENCH))
        self.assertTrue(make(g,STICK))
        self.assertFalse(make(g,WOOD_PICK))
        g.slot = next(i for i,s in enumerate(g.pack.slots) if s and s[0]==BENCH)
        g.w.player[4] = -.7
        self.assertTrue(g.use())
        self.assertTrue(g.near)
        self.assertTrue(make(g,WOOD_PICK))
        self.assertTrue(make(g,WOOD_AXE))
        self.assertEqual(g.pack.total(STICK),0)
        self.assertEqual(g.pack.total(PLANK),1)
        self.assertFalse(make(g,WOOD_AXE))
        pos = next(iter(g.benches))
        g.change(pos,0)
        self.assertFalse(g.near)

    def test_tools(self):
        for item, block in ((PICK,STONE),(AXE,LOG),(WOOD_PICK,STONE),(WOOD_AXE,LOG),(SPADE,GRASS)):
            g = plain()
            slow = g.duration(block)
            g.pack.transact({}, {item:1})
            self.assertLess(g.duration(block),slow)
            for n in range(LIFE[item]):
                g.change((44,3,44),block)
                self.assertIsNotNone(g.dig(1))
                if n < LIFE[item]-1:
                    self.assertEqual(g.pack.slots[0][2],LIFE[item]-1-n)
            self.assertIsNone(g.pack.slots[0])

    def test_eating_health_death(self):
        g = plain()
        g.food = 0
        for _ in range(41):
            g.step(.1)
        self.assertEqual(g.health,19)
        g.health = 1
        for _ in range(41):
            g.step(.1)
        self.assertEqual(g.health,0)
        g.respawn()
        self.assertEqual(g.health,20)
        g.health, g.food = 17, 7
        g.pack.transact({}, {BERRY:3,GRASS:1})
        self.assertTrue(make(g,MEAL))
        g.eat()
        self.assertEqual(g.food,16)
        for _ in range(31):
            g.step(.1)
        self.assertEqual(g.health,18)
        g.clock = DAY-.05
        g.step(.1)
        self.assertAlmostEqual(g.clock,.05)

    def test_walking(self):
        g = plain()
        g.w.blocks[2:5,43,:] = STONE
        for _ in range(12):
            g.step(.2,forward=1,sprint=True)
        self.assertAlmostEqual(g.w.player[2],44.3,places=3)
        g.step(.2,side=1)
        self.assertAlmostEqual(g.w.player[0],45.5,places=3)
        g.jump()
        for _ in range(5):
            g.step(.1)
        self.assertGreater(g.w.player[1],5)
        vy = g.vy
        g.jump()
        self.assertEqual(g.vy,vy)
        for _ in range(10):
            g.step(.1)
        self.assertTrue(g.grounded)
        self.assertAlmostEqual(g.w.player[1],3.6,places=3)

    def test_fall_and_ceiling(self):
        g = plain()
        g.w.blocks[4,45,44] = STONE
        g.jump()
        g.step(.1)
        self.assertLessEqual(g.w.player[1],3.801)
        g.w.blocks[4,45,44] = 0
        g.w.player[1] = 14.
        for _ in range(20):
            g.step(.1)
        self.assertTrue(g.grounded)
        self.assertLess(g.health,20)

    def test_creative(self):
        g = Game(terrain(94),'creative',94)
        self.assertTrue(g.flying)
        g.dig(.2)
        self.assertEqual(g.pack.total(LOG),64)
        g.w.player[4] = -.65
        self.assertIsNotNone(g.use())
        self.assertEqual(g.pack.total(GRASS),64)
        self.assertEqual(g.food,20)

    def test_desktop_save(self):
        with tempfile.TemporaryDirectory() as d, patch('world.ROOT',Path(d)):
            for path in TEMPLATES.glob('*.txt'):
                g = Game(World(path))
                self.assertTrue(g.pack.total(STONE))
                g.slot = 3
                g.w.extra['inventory'] = {}
                loaded = World(g.save())
                del loaded.extra['usb_game']
                h = Game(loaded)
                self.assertEqual(g.pack.slots,h.pack.slots)
                self.assertEqual(h.slot,3)

    def test_roundtrip(self):
        g = plain()
        g.pack.transact({}, {PICK:1})
        g.pack.consume(0)
        g.change((44,2,43),BENCH)
        g.health,g.food,g.clock = 7,3.8,1.3
        with tempfile.TemporaryDirectory() as d, patch('world.ROOT',Path(d)):
            loaded = Game(World(g.save()))
            for k in ('benches','seed','mode','clock','health','food','flying','slot'):
                self.assertEqual(getattr(g,k),getattr(loaded,k))
            self.assertEqual(loaded.pack.slots,g.pack.slots)
            self.assertTrue(loaded.near)


if __name__=='__main__':
    unittest.main()
