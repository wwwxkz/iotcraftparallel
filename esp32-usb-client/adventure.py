"""Game rules independent of the display and serial transport."""
import math
import random
from dataclasses import dataclass

import numpy as np
from world import World, D, Y, NAMES

# The first seven codes are wire materials. Generated worlds use their own palette.
GRASS, DIRT, STONE, LOG, LEAF, PLANK, WATER = range(1, 8)
BENCH, STICK, BERRY, MEAL, PICK, AXE, SPADE, WOOD_PICK, WOOD_AXE = range(8, 17)
ITEMS = ('', 'Grass', 'Dirt', 'Stone', 'Log', 'Leaves', 'Planks', 'Water',
         'Workbench', 'Stick', 'Berries', 'Trail meal', 'Stone pick', 'Stone axe',
         'Shovel', 'Wood pick', 'Wood axe')
LIFE = {PICK: 96, AXE: 80, SPADE: 64, WOOD_PICK: 32, WOOD_AXE: 32}
FOOD = {BERRY: 2, MEAL: 9}
RADIUS, HEIGHT, EYE = .3, 1.8, 1.6
DAY = 600.0


def terrain(seed):
    """Seeded rolling islands with a level clearing and a reachable first tree."""
    w = World()
    rng = random.Random(seed)
    z, x = np.indices((D, D))
    a, b, c = [rng.random() * math.tau for _ in range(3)]
    heights = np.rint(3 + 1.6*np.sin(x*.13+a) + 1.35*np.cos(z*.17+b)
                      + .9*np.sin((x+z)*.27+c)).astype(int).clip(1, 7)
    heights[37:51, 37:52] = 4
    for level in range(8):
        layer = w.blocks[level]
        layer[level <= heights] = STONE
        layer[level == heights-1] = DIRT
        layer[level == heights] = GRASS
        if level <= 2:
            layer[level > heights] = WATER
    w.blocks[0] = STONE
    trees = [(44, 40), (49, 42), (39, 43)]
    for _ in range(145):
        i, k = rng.randrange(3, D-3), rng.randrange(3, D-3)
        if heights[k, i] < 3 or (36 <= i <= 52 and 36 <= k <= 52):
            continue
        if all(max(abs(i-t), abs(k-u)) >= 5 for t, u in trees):
            trees.append((i, k))
    for i, k in trees:
        y = int(heights[k, i])+1
        h = rng.choice((3, 4))
        for j, r in ((h-1, 2), (h, 2), (h+1, 1)):
            patch = w.blocks[y+j, k-r:k+r+1, i-r:i+r+1]
            patch[patch == 0] = LEAF
        w.blocks[y:y+h, k, i] = LOG
    w.player = [44.5, 5+EYE, 45.5, 0., -.12]
    return w


@dataclass(frozen=True)
class Recipe:
    item: int
    count: int
    cost: dict
    bench: bool = False


def recipes(wild):
    # The imported templates have no trees. Grass bundles supply sticks there.
    boards = PLANK if wild else STONE
    result = [Recipe(PLANK, 4, {LOG: 1}), Recipe(STICK, 4, {PLANK: 2})] if wild else []
    result += [Recipe(STICK, 2, {GRASS: 2}), Recipe(BENCH, 1, {boards: 4}),
               Recipe(MEAL, 1, {BERRY: 3, GRASS: 1})]
    if wild:
        result += [Recipe(WOOD_PICK, 1, {PLANK: 3, STICK: 2}, True),
                   Recipe(WOOD_AXE, 1, {PLANK: 2, STICK: 2}, True)]
    return result + [Recipe(PICK, 1, {STONE: 3, STICK: 2}, True),
                     Recipe(AXE, 1, {STONE: 2, STICK: 2}, True),
                     Recipe(SPADE, 1, {STONE: 1, STICK: 2}, True)]


class Pack:
    """Slots hold [item, quantity, remaining uses]. Operations commit atomically."""
    def __init__(self, slots=None):
        self.slots = [None]*36 if slots is None else slots
        if len(self.slots) != 36:
            raise ValueError('Invalid inventory size')
        for s in self.slots:
            if s is None:
                continue
            item, n, hp = s
            if not (all(type(v) is int for v in s) and 0 < item < len(ITEMS)
                    and 1 <= n <= (1 if item in LIFE else 64)
                    and (1 <= hp <= LIFE[item] if item in LIFE else hp == 0)):
                raise ValueError('Invalid item stack')

    def total(self, item):
        return sum(s[1] for s in self.slots if s and s[0] == item)

    def transact(self, cost, gains):
        slots = [s.copy() if s else None for s in self.slots]
        for item, amount in cost.items():
            for i, s in enumerate(slots):
                if s and s[0] == item:
                    used = min(s[1], amount)
                    s[1] -= used
                    amount -= used
                    if not s[1]:
                        slots[i] = None
                if not amount:
                    break
            if amount:
                return False
        for item, amount in gains.items():
            if item not in LIFE:
                for s in slots:
                    if s and s[0] == item:
                        n = min(amount, 64-s[1])
                        s[1] += n
                        amount -= n
            while amount:
                if None not in slots:
                    return False
                n = min(amount, 1 if item in LIFE else 64)
                slots[slots.index(None)] = [item, n, LIFE.get(item, 0)]
                amount -= n
        self.slots = slots
        return True

    def transfer(self, src, dst, half=False):
        a, b = self.slots[src], self.slots[dst]
        if src == dst or not a:
            return
        if a[0] not in LIFE and (not b or a[0] == b[0]):
            n = min((a[1]+1)//2 if half else a[1], 64-(b[1] if b else 0))
            self.slots[dst] = [a[0], n+(b[1] if b else 0), 0]
            self.consume(src, n)
        elif not half:
            self.slots[src], self.slots[dst] = b, a

    def consume(self, i, count=1):
        s = self.slots[i]
        field = 2 if s[0] in LIFE else 1
        s[field] -= count
        if not s[field]:
            self.slots[i] = None


class Game:
    def __init__(self, world, mode='survival', seed=None):
        self.w = world
        data = world.extra.get('usb_game', {})
        self.seed = data.get('seed', seed)
        self.wild = self.seed is not None
        self.mode = data.get('mode', mode)
        if self.mode not in ('survival', 'creative'):
            raise ValueError('Invalid game mode')
        self.creative = self.mode == 'creative'
        self.flying = data.get('flying', self.creative)
        self.pack = Pack(data.get('slots'))
        self.slot = data.get('slot', 0)
        if not 0 <= self.slot < 9:
            raise ValueError('Invalid selected slot')
        self.benches = {tuple(b) for b in data.get('benches', [])}
        self.health = data.get('health', 20)
        self.food = data.get('food', 20.)
        self.clock = data.get('clock', DAY/3)
        self.spawn = data.get('spawn', self.w.player.copy())
        self.timers = data.get('timers', [0., 0.])
        self.harvest = data.get('harvest', 0)
        self.vy = data.get('vy', 0.)
        self.mine = None
        self.progress = 0.
        self.note = ''
        self.note_time = 0.
        self.recipes = recipes(self.wild)
        self.names = list(ITEMS)
        if not self.wild:
            self.names[4:7] = ['Quartz', 'Glass', 'Cyan clay']
        if not data:
            inventory = world.extra.get('inventory')
            if inventory and not self.creative:
                slots = inventory['slots']
                if len(slots) > 36 and any(slots[36:]):
                    raise ValueError('Inventory too large for this world')
                self.pack = Pack([None if not s else
                    [NAMES.index(s['item_type']['Block']), s['count'], 0]
                    for s in slots[:36]] + [None]*max(0,36-len(slots)))
                self.slot = inventory.get('selected_slot', 0)
                if self.slot not in range(9):
                    raise ValueError('Invalid desktop hotbar')
            elif self.creative:
                for item in range(1, 9):
                    self.pack.transact({}, {item: 64})
            else:
                for item, amount in self.w.grants:
                    self.pack.transact({}, {item: amount})
                if self.wild:
                    self.pack.transact({}, {BERRY: 3})
                    self.slot = 1
        for i,j,k in self.benches:
            if not (0 <= i < D and 0 <= j < Y and 0 <= k < D and self.w.blocks[j,k,i]==PLANK):
                raise ValueError('Workbench outside world or missing')
        if not (0 <= self.food <= 20 and 0 <= self.health <= 20 and 0 <= self.clock < DAY):
            raise ValueError('Invalid survival state')
        if not self.clear(self.w.player[:3]):
            self.find_spawn()
        elif not data and not self.creative and world.grants:
            # Template cameras often start high above terrain. Start survival on
            # the nearest supported surface instead of taking immediate fall damage.
            self.find_spawn()
        self.grounded = self.supported()

    def save(self):
        # Bevy understands block stacks. USB-only items stay in the extension.
        self.w.extra['inventory'] = dict(selected_slot=self.slot, slots=[
            dict(item_type={'Block':NAMES[s[0]]}, count=s[1]) if s and s[0]<=7 else None
            for s in self.pack.slots])
        self.w.extra['usb_game'] = dict(version=1, mode=self.mode, seed=self.seed,
            flying=self.flying, slots=self.pack.slots, slot=self.slot, health=self.health,
            food=self.food, clock=self.clock, benches=sorted(self.benches), spawn=self.spawn,
            timers=self.timers, harvest=self.harvest, vy=self.vy)
        return self.w.save()

    def tell(self, msg):
        self.note, self.note_time = msg, 2.4

    @property
    def held(self):
        s = self.pack.slots[self.slot]
        return s[0] if s else 0

    @property
    def near(self):
        x, y, z = self.w.player[:3]
        return any((i+.5-x)**2+(j+.5-y)**2+(k+.5-z)**2 <= 16 for i, j, k in self.benches)

    def craft(self, recipe):
        if recipe.bench and not self.near:
            self.tell('Place a workbench within 4 blocks')
            return False
        if not self.pack.transact({} if self.creative else recipe.cost, {recipe.item: recipe.count}):
            self.tell('Check ingredients and free space')
            return False
        self.tell(f'Crafted {recipe.count} x {self.names[recipe.item]}')
        return True

    def eat(self):
        if self.food >= 20:
            self.tell('Already full')
            return
        i = next((i for i in [self.slot, *range(36)]
                  if self.pack.slots[i] and self.pack.slots[i][0] in FOOD), None)
        if i is None:
            self.tell('Gather berries from grass or leaves')
            return
        self.food = min(20., self.food+FOOD[self.pack.slots[i][0]])
        self.pack.consume(i)
        self.tell('Ate a ration')

    def bounds(self, pos):
        x, y, z = pos
        return ((x-RADIUS, y-EYE, z-RADIUS),
                (x+RADIUS, y-EYE+HEIGHT, z+RADIUS))

    def clear(self, pos):
        lo, hi = self.bounds(pos)
        if lo[0] < 0 or lo[2] < 0 or hi[0] > D or hi[2] > D or hi[1] > Y:
            return False
        x, y, z = (math.floor(v+1e-7) for v in lo)
        a, b, c = (math.ceil(v-1e-7) for v in hi)
        return not self.w.blocks[max(0, y):max(0, b), z:c, x:a].any()

    def supported(self):
        x, y, z = self.w.player[:3]
        return not self.clear((x, y-.005, z))

    def find_spawn(self):
        x, _, z = self.spawn[:3]
        choices = np.argwhere(self.w.blocks.any(axis=0))
        for k, i in sorted(choices.tolist(), key=lambda t: (t[1]+.5-x)**2+(t[0]+.5-z)**2):
            h = int(np.flatnonzero(self.w.blocks[:,k,i])[-1])+1+EYE
            pos = [i+.5,h,k+.5]
            if self.clear(pos):
                self.w.player = pos + self.spawn[3:]
                return
        raise ValueError('No safe place to stand')

    def respawn(self):
        self.find_spawn()
        self.vy = 0.
        self.health, self.food = 20, 20.
        self.timers = [0., 0.]
        self.grounded = True
        self.flying = self.creative
        self.cancel()
        self.tell('Respawned with your inventory')

    def toggle(self):
        self.flying = not self.flying
        self.vy = 0.
        self.grounded = self.supported()
        self.tell('Flying' if self.flying else 'Walking')

    def jump(self):
        if self.grounded and not self.flying:
            self.grounded = False
            self.vy = 5.5

    def slide(self, axis, distance):
        if not distance:
            return True
        pos = self.w.player
        start = pos[axis]
        pos[axis] += distance
        if self.clear(pos[:3]):
            return True
        # Resolve against the closest face without tunnelling through corners.
        low, high = 0., 1.
        for _ in range(10):
            t = (low+high)*.5
            pos[axis] = start + t*distance
            if self.clear(pos[:3]):
                low = t
            else:
                high = t
        pos[axis] = start + low*distance
        return False

    def step(self, dt, forward=0, side=0, lift=0, sprint=False, motion=(0,0)):
        if self.health <= 0:
            return
        self.note_time -= dt
        self.clock = (self.clock+dt) % DAY
        p = self.w.player
        p[3] = (p[3]+motion[0]*.003+math.pi)%math.tau-math.pi
        p[4] = max(-1.51, min(1.51, p[4]-motion[1]*.003))
        speed = 12 if sprint and self.food > 3 else 5
        speed /= max(1, math.hypot(forward, side))
        dx = speed*(forward*math.sin(p[3])+side*math.cos(p[3]))
        dz = speed*(side*math.sin(p[3])-forward*math.cos(p[3]))
        remaining = min(.2, dt)
        while remaining > 1e-8:
            h = min(remaining, 1/100)
            remaining -= h
            self.slide(0, dx*h)
            self.slide(2, dz*h)
            self.vy = speed*lift if self.flying else max(-24., self.vy-9.81*h)
            if not self.slide(1, self.vy*h):
                if not self.creative and self.vy < -8.5:
                    self.health = max(0, self.health-int((self.vy**2/19.62)-3))
                self.vy = 0.
            if p[1] < .1:
                if self.flying:
                    p[1] = .1
                else:
                    self.find_spawn()
                    self.vy = 0.
                    if not self.creative:
                        self.health = max(0, self.health-4)
                    self.tell('Returned from the void')
                break
        self.grounded = not self.flying and self.vy <= 0 and self.supported()
        if self.creative or self.health <= 0:
            return
        rate = .018 + .003*math.hypot(dx,dz) + (.045 if self.mine else 0)
        self.food = max(0, self.food-rate*dt)
        self.timers[0] = self.timers[0]+dt if self.food == 0 else 0
        self.timers[1] = self.timers[1]+dt if self.food >= 15 and self.health < 20 else 0
        if self.timers[0] >= 4:
            self.health -= 1
            self.timers[0] = 0
        if self.timers[1] >= 3:
            self.health += 1
            self.food -= .5
            self.timers[1] = 0

    def cancel(self):
        self.mine, self.progress = None, 0.

    def block(self, pos):
        i,j,k = pos
        return BENCH if pos in self.benches else int(self.w.blocks[j,k,i])

    def change(self, pos, item):
        i,j,k = pos
        self.benches.discard(pos)
        if item == BENCH:
            self.benches.add(pos)
            item = PLANK
        self.w.blocks[j,k,i] = item
        return i,j,k,i,j,k,item

    def use(self):
        hit = self.w.target(8)
        if hit and hit[0] in self.benches and self.near:
            return 'craft'
        if self.held in FOOD:
            self.eat()
            return
        if not hit:
            self.tell('Aim at a nearby block')
            return
        if not 1 <= self.held <= BENCH:
            self.tell('Select a block first')
            return
        lo, hi = self.bounds(self.w.player[:3])
        if all(v < b-1e-6 and v+1 > a+1e-6 for v,a,b in zip(hit[1], lo, hi)):
            self.tell('Step away to place here')
            return
        edit = self.change(hit[1], self.held)
        if not self.creative:
            self.pack.consume(self.slot)
        return edit

    def duration(self, item):
        if self.creative:
            return .15
        tool = self.held
        if item == STONE:
            return {PICK:.25, WOOD_PICK:.48}.get(tool, 2.4)
        if item == BENCH or self.wild and item in (LOG, PLANK):
            return {AXE:.18, WOOD_AXE:.35}.get(tool, 1.05)
        if item in (GRASS, DIRT):
            return .13 if tool == SPADE else .55
        return .32

    def dig(self, dt):
        hit = self.w.target(8)
        if not hit:
            self.cancel()
            return
        pos = hit[0]
        if self.wild and pos[1] == 0:
            self.cancel()
            self.tell('Bedrock')
            return
        item = self.block(pos)
        if self.mine != (pos, self.slot):
            self.cancel()
            self.mine = pos, self.slot
        self.progress += dt/self.duration(item)
        if self.progress < 1:
            return
        self.cancel()
        if not self.creative:
            gains = {item:1}
            forage = item == GRASS or self.wild and item == LEAF
            if forage and self.harvest % 3 == 0:
                gains[BERRY] = 1
            if not self.pack.transact({}, gains):
                self.tell('Backpack full')
                return
            self.harvest += int(forage)
            if self.held in LIFE:
                self.pack.consume(self.slot)
                if not self.held:
                    self.tell('Tool broke')
        return self.change(pos, 0)
