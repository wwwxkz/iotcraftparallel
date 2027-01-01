"""Game menus and HUD. All world visibility comes from the workers."""
import math
import numpy as np
from display import Display, pg, COLORS, WHITE, GOLD, INK
from adventure import LIFE, BENCH, STICK, BERRY, MEAL, PICK, AXE, SPADE, WOOD_PICK, WOOD_AXE, DAY

MINT = (114, 232, 183)
DIM = (168, 193, 205)
DARK = (11, 24, 34)
BLUE = (31, 57, 72)
HOVER = (47, 82, 98)
RED = (252, 114, 107)
WILD = [*COLORS[:4], (151, 94, 49), (53, 142, 78), (222, 169, 97), COLORS[7]]


class Interface(Display):
    def __init__(self):
        super().__init__()
        pg.display.set_caption('IoTCraft   /   USB Edition')
        self.title = pg.font.SysFont('Segoe UI', 40, bold=True)
        self.shade = pg.Surface((960,540))
        self.shade.fill((6,16,26))
        self.buttons = []
        self.light = None
        self.colors = COLORS
        self.debug = False
        self.base = self.pal.copy()

    def lighting(self, game):
        level = round(24*max(0., min(1., .48+1.35*math.cos(math.tau*(game.clock/DAY-.5)))))
        if self.light == (game.wild, level):
            return
        self.light = game.wild, level
        self.colors = WILD if game.wild else COLORS
        scale = np.array([.31,.41,.61]) + np.array([.69,.59,.39])*level/24
        pal = self.base.copy()
        if game.wild:
            for i in range(128,224):
                face = (i>>3)&3
                fog = ((i>>1)&3)*.105
                color = np.array(self.colors[i>>5])*[1.12,.88,.70,.56][face]*(.94+.10*(i&1))
                pal[i] = (color*(1-fog)+np.array([191,220,236])*fog).clip(0,255)
        sky = np.array([85,165,230])+np.arange(109)[:,None]/108*np.array([140,78,19])
        sky = sky*(level/24)+np.array([16,29,60])*(1-level/24)
        self.native = np.array([self.plane.map_rgb(tuple(v)) for v in (pal*scale).astype(np.uint8)],np.uint32)
        self.gradient = np.array([self.plane.map_rgb(tuple(v)) for v in sky.astype(np.uint8)],np.uint32)

    def center(self, text, x, y, color=WHITE, font=None):
        font = font or self.font
        self.label(text, x-font.size(text)[0]//2, y, color, font)

    def button(self, action, text, rect, selected=False, enabled=True):
        box = pg.Rect(rect)
        over = box.collidepoint(pg.mouse.get_pos())
        color = MINT if selected else HOVER if over and enabled else BLUE
        self.panel(box, color)
        self.center(text, box.centerx, box.centery-10, INK if selected else WHITE if enabled else DIM)
        if enabled:
            self.buttons.append((box, action))

    def click(self, pos):
        return next((action for box,action in self.buttons if box.collidepoint(pos)), None)

    def veil(self, opacity=155):
        self.shade.set_alpha(opacity)
        self.screen.blit(self.shade, (0,0))

    def menu(self, world, seed, mode, count, saved, note):
        self.buttons.clear()
        self.veil(62)
        self.panel((42,33,403,474),DARK)
        self.label('IoTCraft',69,53,MINT,self.title)
        self.label(f'USB EDITION    /    {count} ACTIVE ESP32',72,115,DIM,self.small)
        self.label('GAME MODE',72,157,GOLD,self.small)
        self.button('survival','Survival',(70,181,163,40), mode=='survival')
        self.button('creative','Creative',(243,181,172,40), mode=='creative')
        self.label('WORLD',72,243,GOLD,self.small)
        self.button('prev','<',(70,267,43,38))
        self.center(world.title(),242,276)
        self.button('next','>',(372,267,43,38))
        if world=='wildlands':
            self.label(f'Seed  {seed}',72,320,DIM)
            self.button('roll','New seed',(294,314,121,32))
        else:
            self.label('Original IoTCraft template',72,320,DIM)
        self.button('start','Enter world    [Enter]',(70,364,345,44),True)
        self.button('load','Continue  [F9]',(70,418,182,38),enabled=saved)
        self.button('browse','Saves  [L]',(262,418,153,38),enabled=saved)
        self.label('F6   Boards       Q   Quit',72,473,DIM,self.small)
        self.panel((484,385,432,122),DARK)
        self.label('First steps' if mode=='survival' else 'Build freely',503,398,GOLD)
        if mode=='creative':
            lines = ['Fly with Space and Ctrl. F4 to walk.', 'Select a block with 1-9 or the wheel.', 'Right click to place. Left click to break.']
        elif world=='wildlands':
            lines = ['Hold left click on a tree to gather logs.', 'Press E to turn logs into planks.', 'Craft and place a workbench to make tools.']
        else:
            lines = ['Check your starting supplies with E.', 'Use stone to make a workbench.', 'Harvest grass for sticks and berries.']
        for i,line in enumerate(lines):
            self.label(line,503,427+i*22,WHITE,self.small)
        if note:
            self.panel((481,29,453,41))
            self.label(note[:46],493,40,GOLD)

    def browser(self, files, page, note):
        self.veil()
        self.panel((187,34,586,472),DARK)
        self.label('Saved worlds',216,56,MINT,self.big)
        self.label('Newest first    /    UTC snapshots',217,101,DIM)
        for i,path in enumerate(files[page*6:page*6+6],start=page*6):
            name = path.stem
            if len(name) == 22 and name[8]=='T':
                name = (f'{name[:4]}-{name[4:6]}-{name[6:8]}    '
                        f'{name[9:11]}:{name[11:13]}:{name[13:15]}   /   {name[15:21]}')
            self.button(('file',i),name[:46],(217,136+(i%6)*45,526,39))
        self.button('newer','Newer',(217,420,130,38),enabled=page>0)
        self.button('menu','Back  [Esc]',(363,420,235,38))
        self.button('older','Older',(613,420,130,38),enabled=(page+1)*6<len(files))
        if note:
            self.center(note,480,471,GOLD,self.small)

    def icon(self, item, x, y):
        if item <= BENCH:
            c = self.colors[item] if item < BENCH else (198,121,59)
            for points, factor in [([(-13,-6),(0,-13),(13,-6),(0,1)],1.13),
                                   ([(-13,-6),(0,1),(0,14),(-13,7)],.85),
                                   ([(0,1),(13,-6),(13,7),(0,14)],.64)]:
                pg.draw.polygon(self.screen,tuple(min(255,int(v*factor)) for v in c),
                                [(x+i,y+j) for i,j in points])
            if item == BENCH:
                for a in (-1,1):
                    pg.draw.line(self.screen,INK,(x-8,y-6-a*4),(x+8,y-6+a*4),2)
                pg.draw.rect(self.screen,GOLD,(x-9,y+1,4,5))
        elif item in (BERRY,MEAL):
            if item == MEAL:
                pg.draw.ellipse(self.screen,GOLD,(x-14,y-6,28,17))
            for a,b in [(-5,0),(5,0),(0,6)]:
                pg.draw.circle(self.screen,RED,(x+a,y+b),5)
            pg.draw.ellipse(self.screen,MINT,(x-2,y-10,10,6))
        else:
            pg.draw.line(self.screen,(222,157,94),(x-10,y+11),(x+7,y-8),4)
            head = GOLD if item in (WOOD_AXE,WOOD_PICK) else WHITE
            if item in (PICK,WOOD_PICK):
                pg.draw.lines(self.screen,head,False,[(x-8,y-13),(x+3,y-10),(x+12,y),(x+13,y+6)],4)
            if item in (AXE,WOOD_AXE):
                pg.draw.polygon(self.screen,head,[(x+3,y-13),(x+14,y-4),(x+9,y+4),(x-2,y-7)])
            if item == SPADE:
                pg.draw.ellipse(self.screen,head,(x,y-14,14,14))

    def cell(self, game, idx, box, chosen):
        self.panel(box, BLUE)
        if chosen:
            pg.draw.rect(self.screen,GOLD,box,2,border_radius=5)
        s = game.pack.slots[idx]
        if idx < 9:
            self.label(str(idx+1),box.x+4,box.y+2,DIM,self.small)
        if s:
            item, count, hp = s
            self.icon(item,box.centerx,box.centery-1)
            if hp:
                pg.draw.rect(self.screen,MINT,(box.x+5,box.bottom-7,max(1,round((box.w-10)*hp/LIFE[item])),3))
            else:
                self.label('+' if game.creative and item<=8 else str(count),
                           box.right-19,box.bottom-18,WHITE,self.small)

    def inventory(self, game, src):
        self.veil()
        self.panel((26,27,908,486),DARK)
        self.label('Backpack',52,48,MINT,self.big)
        self.label('HOTBAR' if game.creative else 'HOTBAR                       Delete   Discard selected stack',52,102,GOLD,self.small)
        mouse = pg.mouse.get_pos()
        hover = None
        for i in range(36):
            rect = pg.Rect(52+(i%9)*53,127+(i//9)*54+(12 if i>=9 else 0),49,50)
            self.cell(game,i,rect, i == src or src is None and i==game.slot)
            self.buttons.append((rect,('slot',i)))
            if rect.collidepoint(mouse):
                hover = i
                pg.draw.rect(self.screen,MINT,rect,2,border_radius=5)
        idx = hover if hover is not None else src if src is not None else game.slot
        stack = game.pack.slots[idx]
        if stack:
            name = game.names[stack[0]]
            info = f'{stack[2]} uses left' if stack[2] else f'{stack[1]} in stack'
            self.label(name+'  /  '+info,52,371,GOLD)
        self.label('Click a stack, then a slot to move or swap.',52,405,DIM,self.small)
        self.label('Right click destination to move half.  1-9 to equip.',52,427,DIM,self.small)
        self.label('E / Esc   Return to world',52,470,MINT)
        self.label('Craft',552,48,MINT,self.big)
        self.label('BENCH IN RANGE' if game.near else 'HAND CRAFTING',764,59,GOLD,self.small)
        for i, recipe in enumerate(game.recipes):
            rect = pg.Rect(550,96+i*41,359,38)
            available = (not recipe.bench or game.near) and (game.creative or all(
                game.pack.total(item)>=n for item,n in recipe.cost.items()))
            self.panel(rect,HOVER if rect.collidepoint(mouse) else BLUE)
            self.icon(recipe.item,572,rect.centery)
            self.label(f'{game.names[recipe.item]} x{recipe.count}',596,rect.y+1,
                       MINT if available else DIM,self.small)
            desc = ' + '.join(f'{v} {game.names[k]}' for k,v in recipe.cost.items())
            self.label(desc,596,rect.y+18,WHITE,self.small)
            self.label('Make' if available else 'Bench' if recipe.bench and not game.near else 'Need',
                       858,rect.y+10,GOLD if available else DIM,self.small)
            self.buttons.append((rect,('craft',i)))
        if game.note_time>0:
            self.label(game.note[:45],52,79,GOLD,self.small)

    def hud_game(self, game, p, fps):
        w = game.w
        hour = int(game.clock*1440/DAY)
        self.panel((16,16,317,36))
        self.label(f'{game.mode.title()}  /  {p} ESP32  /  {fps:4.1f} FPS',30,25,MINT)
        self.panel((706,16,238,36))
        self.label(f'{w.name[:14]}   {hour//60:02}:{hour%60:02}',720,25,GOLD)
        if not game.creative:
            self.panel((16,58,214,58))
            for i,(name,value,color) in enumerate([('HP',game.health,RED),('Food',game.food,GOLD)]):
                y = 65+i*24
                self.label(name,27,y,WHITE,self.small)
                self.panel((72,y+3,141,10),BLUE)
                if value:
                    self.panel((72,y+3,math.ceil(141*value/20),10),color)
        for i in range(9):
            self.cell(game,i,pg.Rect(233+i*55,473,51,53),game.slot==i)
        s = game.pack.slots[game.slot]
        title = game.names[game.held] or 'Empty hand'
        if s and s[2]:
            title += f'   {s[2]}/{LIFE[s[0]]}'
        self.panel((369,438,222,28))
        self.center(title,480,443)
        self.panel((16,484,191,34))
        self.label('E  Backpack   F1  Help',25,492,DIM,self.small)
        self.panel((768,484,176,34))
        self.center('Flying' if game.flying else 'Walking',856,492,MINT)
        for color, width in [(INK,4),(WHITE,2)]:
            for a,b in [(1,0),(-1,0),(0,1),(0,-1)]:
                pg.draw.line(self.screen,color,(480+3*a,270+3*b),(480+10*a,270+10*b),width)
        if game.progress:
            self.panel((415,292,130,9))
            self.panel((417,294,max(1,int(126*game.progress)),5),GOLD)
        if self.map:
            mat = np.zeros((88,88),np.uint8)
            for layer in w.blocks:
                np.copyto(mat,layer,where=layer!=0)
            mm = np.array(self.colors,np.uint8)[mat]
            self.panel((760,61,184,184))
            self.screen.blit(pg.transform.scale(pg.image.frombuffer(mm,(88,88),'RGB'),(176,176)),(764,65))
            for x,_,z in game.benches:
                pg.draw.circle(self.screen,GOLD,(764+2*x,65+2*z),3)
            x,_,z,yaw,_ = w.player
            a,b = int(764+2*x),int(65+2*z)
            pg.draw.circle(self.screen,INK,(a,b),5)
            pg.draw.circle(self.screen,WHITE,(a,b),3)
            pg.draw.line(self.screen,WHITE,(a,b),(a+10*math.sin(yaw),b-10*math.cos(yaw)),2)
        if self.debug:
            x,y,z = w.player[:3]
            self.panel((16,123,296,51))
            self.label(f'XYZ {x-44.5:.2f} {y-.5:.2f} {z-44.5:.2f}',25,128,WHITE,self.small)
            self.label(f'Seed {game.seed}    VY {game.vy:.1f}',25,149,DIM,self.small)
        hit = w.target(8)
        if hit:
            name = game.names[game.block(hit[0])]
            self.panel((409,18,142,31))
            self.center(name,480,24)
        if game.note_time > 0:
            self.panel((246,391,468,32))
            self.center(game.note[:49],480,397,GOLD)
        if self.help:
            self.panel((16,126,356,302))
            self.label('Field guide',33,139,MINT,self.big)
            for i,text in enumerate(['WASD / Shift    Move / run', 'Space / Ctrl    Jump or fly up / down',
                    'F4 / 2x Space   Toggle flight', 'Hold left       Mine and collect',
                    'Right click     Build / use / eat', 'E / R           Craft / eat food',
                    '1-9 / wheel     Select hotbar slot', 'F5 / F9         Save / load latest',
                    'M / F3 / G      Map / HUD / debug', 'F6              Cycle worker count',
                    'Esc / Q         Pause / quit']):
                self.label(text,33,180+i*21,WHITE,self.small)

    def overlay(self, game, state):
        self.veil()
        self.panel((282,74,396,395),DARK)
        dead = state=='dead'
        self.center('You died' if dead else 'Paused',480,97,GOLD,self.title)
        self.center(game.w.name[:22]+'  /  '+game.mode.title(),480,161,DIM)
        self.button('resume','Respawn' if dead else 'Resume',(310,202,340,43),True)
        self.button('save','Save snapshot    F5',(310,256,340,40),enabled=not dead)
        self.button('load','Load last save   F9',(310,306,340,40))
        self.button('menu','Main menu',(310,356,340,40))
        self.center(game.note[:41] if game.note_time>0 else 'Save before leaving   /   Q to quit',
                    480,424,DIM,self.small)
