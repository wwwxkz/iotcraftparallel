import pygame as pg
import numpy as np
import math
from world import NAMES
from usb import W,H
COLORS=[(124,197,238),(116,184,72),(177,108,64),(157,157,174),(249,236,199),(150,233,234),(31,176,171),(52,139,221)]
INK=(15,30,44)
WHITE=(248,247,226)
GOLD=(255,202,76)
def palette():
    pal=[]
    for idx in range(256):
        m=idx>>5
        face=(idx>>3)&3
        fog=((idx>>1)&3)*.105
        color=np.array(COLORS[m])
        if m==1 and face:color=np.array([132,127,61])
        value=color*[1.12,.88,.70,.56][face]*(.94+.10*(idx&1))
        pal.append((value*(1-fog)+np.array([191,220,236])*fog).clip(0,255))
    return np.array(pal,dtype=np.uint8)
class Display:
    def __init__(self):
        pg.display.init();pg.font.init()
        pg.display.set_caption('IoTCraft   /   USB Creative')
        self.screen=pg.display.set_mode((960,540))
        self.pal=palette()
        # Prepare the same palette and sky gradient directly in SDL's native format.
        self.plane=pg.Surface((W,H)).convert()
        self.native=np.array([self.plane.map_rgb(tuple(row)) for row in self.pal],np.uint32)
        gradient=np.array([85,165,230])+(np.arange(H+1)[:,None]/H)*np.array([140,78,19])
        self.gradient=np.array([self.plane.map_rgb(tuple(row)) for row in gradient.astype(np.uint8)],np.uint32)
        self.ys=np.arange(H)
        self.frame=np.empty((H,W),np.uint32)
        self.font=pg.font.SysFont('Consolas',16,bold=True)
        self.small=pg.font.SysFont('Consolas',14,bold=True)
        self.big=pg.font.SysFont('Consolas',27,bold=True)
        self.help=False
        self.map=False
        self.hud=True
    def panel(self,rect,color=INK):
        pg.draw.rect(self.screen,color,rect,border_radius=5)
    def label(self,s,x,y,color=WHITE,font=None):
        self.screen.blit((font or self.font).render(s,True,color),(x,y))
    def draw(self,img,w,p,fps,slot=1,note='',captured=True,scene_only=False):
        surf=self.screen
        np.take(self.native,img,out=self.frame,mode='clip')
        top=np.clip(self.ys+int(w.player[4]*85),0,H)
        np.copyto(self.frame,self.gradient[top,None],where=img==0)
        pg.surfarray.blit_array(self.plane,self.frame.T)
        pg.transform.scale(self.plane,surf.get_size(),surf)
        if scene_only:return
        if self.hud:
            self.panel((16,16,283,33))
            self.label('IoTCraft',28,23,GOLD)
            self.label(f'{p} ESP32   {fps:5.1f} FPS',123,23)
            self.panel((788,16,156,33))
            self.label(w.name[:14].upper(),802,23)
            for col,r in [(INK,2),(WHITE,1)]:
                for i,j in [(1,0),(0,1),(-1,0),(0,-1)]:
                    pg.draw.line(surf,col,(480+3*i,270+3*j),(480+9*i,270+9*j),r)
            self.panel((314,475,332,54))
            for i,color in enumerate(COLORS[1:]):
                x=342+i*46;y=498
                if slot==i+1:pg.draw.rect(surf,GOLD,(x-21,479,42,46),2,border_radius=4)
                def face(coords,scale):
                    pg.draw.polygon(surf,tuple(min(255,int(v*scale)) for v in color),[(x+a,y+b) for a,b in coords])
                face([(0,-14),(14,-7),(0,0),(-14,-7)],1.14)
                face([(0,0),(-14,-7),(-14,7),(0,14)],.86)
                face([(0,0),(14,-7),(14,7),(0,14)],.63)
                self.label(str(i+1),x-16,505,WHITE,self.small)
            title=NAMES[slot]
            self.panel((408,444,144,26))
            self.label(title,480-self.font.size(title)[0]//2,447)
            self.label('F1  Help',18,505)
            if self.map:
                mat=np.zeros(w.blocks.shape[1:],np.uint8)
                for layer in w.blocks:np.copyto(mat,layer,where=layer!=0)
                mm=np.array(COLORS,np.uint8)[mat]
                self.panel((760,61,184,184))
                surf.blit(pg.transform.scale(pg.image.frombuffer(mm,(88,88),'RGB'),(176,176)),(764,65))
                x,_,z,yaw,_=w.player
                a,b=int(764+2*x),int(65+2*z)
                pg.draw.circle(surf,INK,(a,b),5);pg.draw.circle(surf,GOLD,(a,b),3)
                pg.draw.line(surf,INK,(a,b),(a+10*math.sin(yaw),b-10*math.cos(yaw)),2)
        if self.help or not captured:
            self.panel((22,74,355,288))
            self.label('USB Creative',40,90,GOLD,self.big)
            for i,s in enumerate(['WASD         Move','Mouse        Look','Space / Ctrl Fly up / down','Shift        Boost','LMB / RMB    Break / build','Wheel / 1-7  Select block','M / F3       Map / HUD','F5 / F9      Save / load','F6           Cycle board count','Esc / Q      Release / quit']):
                self.label(s,40,130+i*22)
        if not captured:note='Click to play   /   Q to quit'
        if note:
            width=self.font.size(note)[0]+32
            self.panel((480-width//2,394,width,34))
            self.label(note,496-width//2,401,GOLD)
        pg.display.flip()
