from pathlib import Path
import struct,json,serial,time,zlib,concurrent.futures as cf
import numpy as np
ROOT=Path(__file__).resolve().parent
W,H,D,Y=192,108,88,16
class Link:
    def __init__(self,port):
        self.seq=0
        self.s=s=serial.Serial(None,921600,timeout=.5,write_timeout=1)
        s.rts=s.dtr=False
        s.port=port
        s.open()
        if hasattr(s,"set_buffer_size"):s.set_buffer_size(rx_size=65536,tx_size=16384)
    def request(self,op,data=b''):
        self.seq+=1
        s=self.s
        msg=struct.pack('<4sIII',b'IOT2',self.seq,len(data),op)+data
        payload=msg+struct.pack('<I',zlib.crc32(msg))
        # A second reply flushes full USB packets on the CP210x driver.
        if op==3:
            fence=struct.pack('<4sIII',b'IOT2',self.seq,0,2)
            payload+=fence+struct.pack('<I',zlib.crc32(fence))
        s.write(payload)
        head=s.read(16)
        if len(head)!=16:raise TimeoutError('missing USB header')
        magic,seq,n,code=struct.unpack('<4sIII',head)
        if magic!=b'IOT2' or seq!=self.seq or n>W*H:raise IOError('USB frame sequence')
        raw=s.read(n+4)
        if len(raw)!=n+4 or zlib.crc32(head+raw[:-4])!=int.from_bytes(raw[-4:],'little'):
            raise IOError(f'USB checksum or length {len(raw)} of {n+4}')
        if op==3:
            extra=s.read(24)
            if len(extra)!=24 or struct.unpack('<4sIIII',extra[:20])!=(b'IOT2',self.seq,4,2,self.digest) or zlib.crc32(extra[:-4])!=int.from_bytes(extra[-4:],'little'):
                raise IOError('world fence')
        if op==2:self.digest=int.from_bytes(raw[:-4],'little')
        return code,raw[:-4]
    def reset(self):
        for _ in range(5):
            self.s.reset_input_buffer()
            try:
                op,data=self.request(1)
                if op==255:raise RuntimeError('memory fault '+str(int.from_bytes(data,'little')))
                w,h,free,mhz=struct.unpack('<IIII',data)
                if (op,w,h,mhz)!=(1,W,H,240):raise ValueError('wrong firmware')
                return free
            except IOError:time.sleep(.25)
        raise IOError('No game firmware response. Close other serial programs and run Install.cmd.')
    def render(self,pose,i,p):
        code,raw=self.request(3,struct.pack('<5fii',*pose,i,p))
        a=np.frombuffer(raw,np.uint8)
        if code&1:a=np.repeat(a[1::2],a[::2])
        if len(a)!=H*W//p:raise IOError('incomplete tile')
        return a.reshape(-1,W),code>>1,len(raw)+44
class Fleet:
    def __init__(self):
        self.links=[]
        self.pool=cf.ThreadPoolExecutor(3)
        try:
            ports=json.loads((ROOT/'private/ports.json').read_text())
            for s in ports:self.links.append(Link(s))
            time.sleep(.8)
            self.free=list(self.pool.map(Link.reset,self.links))
        except BaseException:
            self.close()
            raise
    def close(self):
        self.pool.shutdown()
        for l in self.links:l.s.close()
    def sync(self,world,edit=None):
        if edit is None:
            list(self.pool.map(Link.reset,self.links))
            boxes=world.boxes()
        else:boxes=[edit]
        for start in range(0,max(1,len(boxes)),580):
            data=b''.join(bytes(b) for b in boxes[start:start+580])
            replies=list(self.pool.map(lambda l:l.request(2,data),self.links))
        if any(code!=2 or int.from_bytes(raw,'little')!=zlib.crc32(world.blocks) for code,raw in replies):
            raise IOError('world checksum mismatch')
    def frame(self,pose,p):
        tasks=[self.pool.submit(l.render,pose,i,p) for i,l in enumerate(self.links[:p])]
        screen=np.empty((H,W),np.uint8)
        timings=[];sizes=[]
        for i,t in enumerate(tasks):
            tile,us,n=t.result()
            screen[i::p]=tile
            timings.append(us);sizes.append(n)
        return screen,timings,sizes
