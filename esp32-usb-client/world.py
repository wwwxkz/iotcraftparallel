from usb import ROOT,D,Y
import json,math,datetime
import numpy as np
NAMES=['Air','Grass','Dirt','Stone','QuartzBlock','GlassPane','CyanTerracotta','Water']
ALIASES={v.lower():i for i,v in enumerate(NAMES)}
TEMPLATES=ROOT.parent/'desktop-client/scripts/world_templates'
class World:
    def __init__(self,filename=None):
        self.blocks=np.zeros((Y,D,D),np.uint8)
        self.player=[44.5,6.5,60.5,0,-.18]
        self.extra={}
        self.grants=[]
        self.name='Wildlands' if filename is None else filename.stem
        if filename is None:return
        if filename.suffix=='.json':
            doc=json.loads(filename.read_text(encoding='utf8'))
            for b in doc.pop('blocks'):
                self.put(NAMES.index(b['block_type']),b['x'],b['y'],b['z'])
            x,y,z=doc['player_position']
            qx,qy,qz,qw=doc['player_rotation']
            self.player=[x+44.5,y+.5,z+44.5,math.atan2(-2*(qx*qz+qw*qy),1-2*(qx*qx+qy*qy)),math.asin(max(-1,min(1,2*(qw*qx-qy*qz))))]
            self.extra=doc
            self.name=doc.get('metadata',{}).get('name',self.name)
        else:
            for line in filename.read_text(encoding='utf8').splitlines():
                parts=line.split('#')[0].split()
                if not parts:continue
                cmd,*args=parts
                if cmd in ('wall','place'):
                    self.put(ALIASES[args[0].replace('_','').lower()],*map(int,args[1:]))
                elif cmd=='tp':
                    self.player[:3]=[float(n)+off for n,off in zip(args,[44.5,.5,44.5])]
                elif cmd=='look':
                    self.player[3:]=[-math.radians(float(args[0])),math.radians(float(args[1]))]
                elif cmd=='give':
                    self.grants.append((ALIASES[args[0].replace('_','').lower()],int(args[1])))
                else:raise ValueError('unsupported template command '+cmd)
        if not all(0<=v<limit for v,limit in zip(self.player,(D,Y,D))):raise ValueError('camera out of bounds')
    def put(self,m,x,y,z,*end):
        a,b,c=end or (x,y,z)
        if not (-44<=min(x,a)<=max(x,a)<44 and -44<=min(z,c)<=max(z,c)<44 and 0<=min(y,b)<=max(y,b)<Y):
            raise ValueError('world exceeds USB volume')
        self.blocks[min(y,b):max(y,b)+1,min(z,c)+44:max(z,c)+45,min(x,a)+44:max(x,a)+45]=m
    def boxes(self):
        out=[]
        for y,z in zip(*np.nonzero(self.blocks.any(axis=2))):
            row=self.blocks[y,z]
            edges=np.r_[0,np.flatnonzero(row[1:]!=row[:-1])+1,D]
            for a,b in zip(edges,edges[1:]):
                if row[a]:out.append(tuple(map(int,(a,y,z,b-1,y,z,row[a]))))
        return out
    def save(self):
        x,y,z,yaw,pitch=self.player
        a,b=-yaw/2,pitch/2
        now=datetime.datetime.now(datetime.UTC).isoformat()
        doc=self.extra.copy()
        doc.setdefault('metadata',dict(name=self.name,description='IoTCraft USB world',created_at=now,version='1.0'))
        doc['metadata']['last_played']=now
        doc['player_position']=[x-44.5,y-.5,z-44.5]
        doc['player_rotation']=[math.cos(a)*math.sin(b),math.sin(a)*math.cos(b),-math.sin(a)*math.sin(b),math.cos(a)*math.cos(b)]
        doc['blocks']=[dict(x=int(i)-44,y=int(j),z=int(k)-44,block_type=NAMES[self.blocks[j,k,i]]) for j,k,i in zip(*np.nonzero(self.blocks))]
        folder=ROOT/'saves'
        folder.mkdir(exist_ok=True)
        f=folder/(datetime.datetime.now(datetime.UTC).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
        with f.open('x') as out:json.dump(doc,out)
        return f
    def target(self,reach=12):
        x,y,z,a,b=self.player
        direction=(math.sin(a)*math.cos(b),math.sin(b),-math.cos(a)*math.cos(b))
        pos=[x,y,z]
        cell=list(map(int,pos))
        for _ in range(40):
            prev=cell.copy()
            t,axis=min((((cell[i]+int(d>0))-pos[i])/d,i) for i,d in enumerate(direction) if abs(d)>1e-6)
            if t>reach:return
            cell[axis]+=1 if direction[axis]>0 else -1
            i,j,k=cell
            if not(0<=i<D and 0<=j<Y and 0<=k<D):return
            if self.blocks[j,k,i]:return tuple(cell),tuple(prev)
    def edit(self,material):
        t=self.target()
        if t:
            x,y,z=t[int(bool(material))]
            if material and (x,y,z)==tuple(map(int,self.player[:3])):return
            self.blocks[y,z,x]=material
            return (x,y,z,x,y,z,material)
