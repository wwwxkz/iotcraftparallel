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
        # Each outstanding render has an CRC-checked 24-byte world
        # fence after the image. Pull its guaranteed minimum up front.
        head=s.read(40 if op==3 else 16)
        buf=head[16:]
        head=head[:16]
        if len(head)!=16:raise TimeoutError('missing USB header')
        magic,seq,n,code=struct.unpack('<4sIII',head)
        if magic!=b'IOT2' or seq!=self.seq or n>W*H:raise IOError('USB frame sequence')
        if op==3 and n==0 and code in (0x35545342,0x36545342):
            paired=code==0x36545342
            bands=[]
            # Read through the next header and prefetch bytes that must
            # follow it. Do not assume a serial read is a frame boundary.
            cursor=0
            for index in range(9):
                offset=cursor
                size=int.from_bytes(buf[offset:offset+2],'little')
                if not 0<size<=W*H//9:raise IOError('band header')
                cursor=offset+2+size
                minimum=cursor+(8-index)*2+32
                if len(buf)<minimum:
                    buf+=s.read(minimum-len(buf))
                    if len(buf)<minimum:raise IOError('short band')
                bands.append(buf[offset+2:cursor])
            crc=zlib.crc32(buf[:cursor],zlib.crc32(head))
            end=buf[cursor:cursor+8]
            extra=buf[cursor+8:]
            if len(end)!=8 or zlib.crc32(end[:4],crc)!=int.from_bytes(end[4:],'little'):
                raise IOError('band checksum')
            code=int.from_bytes(end[:4],'little')
            if paired:code=-code
            raw=None
        else:
            body=buf+s.read(n+4+(24 if op==3 else 0)-len(buf))
            raw=body[:n+4]
            extra=body[n+4:]
            if len(raw)!=n+4 or zlib.crc32(head+raw[:-4])!=int.from_bytes(raw[-4:],'little'):
                raise IOError(f'USB checksum or length {len(raw)} of {n+4}')
        if op==3:
            if len(extra)!=24 or struct.unpack('<4sIIII',extra[:20])!=(b'IOT2',self.seq,4,2,self.digest) or zlib.crc32(extra[:-4])!=int.from_bytes(extra[-4:],'little'):
                raise IOError('world fence')
        if op==2:self.digest=int.from_bytes(raw[:-4],'little')
        return code,bands if raw is None else raw[:-4]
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
        if isinstance(raw,list):
            pixels=bytearray()
            band_size=W*H//(9*p)
            paired=code<0
            for part in (reversed(raw) if paired else raw):
                if len(part)==band_size:
                    pixels.extend(part)
                    continue
                offset=len(pixels)
                j=0
                color=0
                while j<len(part):
                    count=part[j];j+=1
                    if paired:
                        if count>=112:
                            first,second=divmod(count-112,12)
                            pixels.extend(bytes([color^1])*(first+1))
                            pixels.extend(bytes([color])*(second+1))
                            continue
                        if count>=64:
                            color^=1;count-=63
                        else:
                            if not count:
                                if j+2>=len(part):raise IOError('long run')
                                count=part[j]+256*part[j+1];j+=2
                            if j==len(part) or not 0<count<=band_size:raise IOError('literal run')
                            color=part[j];j+=1
                        pixels.extend(bytes([color])*count)
                        continue
                    if count&128:color^=1
                    else:
                        if j==len(part):raise IOError('band color')
                        color=part[j];j+=1
                    pixels.extend(bytes([color])*(count&127))
                if len(pixels)-offset!=band_size:raise IOError('bad band length')
            return np.frombuffer(pixels,np.uint8).reshape(-1,W),abs(code),66+sum(map(len,raw))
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
