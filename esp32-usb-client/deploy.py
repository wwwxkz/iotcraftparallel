"""Bind three existing workers, or build and flash explicitly selected devkits."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
from serial.tools.list_ports import comports
from usb import Link,ROOT

def select(request,devices):
    choices={p.device:p for p in devices}
    if not request:
        request=sorted(k for k,v in choices.items() if (v.vid,v.pid)==(0x10c4,0xea60))
    if len(request)!=3 or len(set(request))!=3 or not set(request)<=choices.keys():
        raise SystemExit('Select three distinct serial ports with --ports. Available: '+', '.join(choices))
    return request

def run():
    os.chdir(ROOT)
    ap=argparse.ArgumentParser()
    ap.add_argument('--ports',nargs=3)
    ap.add_argument('--flash',action='store_true')
    args=ap.parse_args()
    ports=select(args.ports,comports())
    folder=ROOT/'private'
    folder.mkdir(exist_ok=True)
    if args.flash:
        if (folder/'lab.py').exists():raise SystemExit('Use Install.cmd on the protected lab rig.')
        print('ESP32 DevKit flash targets:',*ports)
        if input('Existing bootloader, partition table and app may be overwritten. Type FLASH to proceed: ')!='FLASH':
            raise SystemExit('Cancelled')
        def runpy(*args):subprocess.run([sys.executable,'-m',*args],check=True)
        runpy('pip','install','platformio==6.2.0')
        runpy('platformio','run')
        binary=ROOT/'.pio/build/esp32dev/firmware.bin'
        h=hashlib.sha256(binary.read_bytes()).hexdigest()
        for port in ports:
            runpy('platformio','run','-t','upload','--upload-port',port)
            if hashlib.sha256(binary.read_bytes()).hexdigest()!=h:raise RuntimeError('Build changed during install')
        (folder/'installed.sha256').write_text(h)
    for i,port in enumerate(ports):
        link=Link(port)
        try:
            import struct
            free = link.reset()
            setup = struct.pack('<IBBBBB32s24s', 42, 0, 0, 3, 0, i, b'local', b'player')
            code, ack = link.request(5, setup)
            if code != 5 or len(ack) != 20:
                raise RuntimeError('Board does not support resident play')
            print('ABC'[i], free, 'bytes free')
        finally:link.s.close()
    (folder/'ports.json').write_text(json.dumps(ports))
    print('Three workers ready. Run Play.cmd.')
if __name__=='__main__':run()
