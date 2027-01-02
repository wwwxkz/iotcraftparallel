"""USB display terminal. No terrain, player, rules or MQTT implementation."""
import argparse
import socket
import struct
import time
import zlib

from usb import Fleet, W, H

ACK = struct.Struct('<HBBIIII')
EVENT = struct.Struct('<IHHIhhbBBB')


def exchange(link, op, data=b''):
    for attempt in range(3):
        try:
            code, reply = link.request(op, data)
            if code != op:
                raise RuntimeError('Resident firmware rejected request')
            return reply
        except IOError:
            if attempt == 2:
                raise
            time.sleep(.05)
            link.s.reset_input_buffer()


class Terminal:
    def __init__(self, fleet, scene=0, creative=False, quick=False, seed=42,
                 room='local', name='player', host=False, *, scan=False, fixed=False):
        self.fleet = fleet
        self.tick = 0
        self.colors = None
        self.rgb = None

        def start(i):
            data = struct.pack('<IBBBBB32s24s', seed, scene, creative, len(fleet.links),
                               int(quick) + 2 * host + 4 * scan + 8 * fixed, i, room.encode(), name.encode())
            return exchange(fleet.links[i], 5, data)

        self.accept(list(fleet.pool.map(start, range(len(fleet.links)))))

    def accept(self, messages):
        header = messages[0][:ACK.size]
        if any(m != header for m in messages[1:]):
            raise RuntimeError('ESP32 state mismatch. Stopped before displaying mixed frames.')
        self.dt, self.size, self.screen, self.seed, digest, palette, tick = ACK.unpack(header)
        if tick != self.tick:
            raise RuntimeError('Stale tick')
        for link in self.fleet.links:
            link.digest = digest
        if self.colors != palette:
            self.rgb = exchange(self.fleet.links[0], 7)
            if len(self.rgb) != 768 or zlib.crc32(self.rgb) != palette:
                raise IOError('Palette mismatch')
            self.colors = palette
        return messages[0][ACK.size:]

    def event(self, held=0, press=0, dx=0, dy=0, wheel=0, mx=0, my=0, online=False, rx=b'', text=b''):
        if text:
            if len(text) > 70:
                raise ValueError('Console event too long')
            held |= 2048
            rx = bytes([len(text)]) + text + rx
        self.tick += 1
        data = EVENT.pack(self.tick, 0, held, press, dx, dy, wheel, mx, my, online) + rx
        primary = exchange(self.fleet.links[0], 6, data)
        replay = data[:4] + primary[:2] + data[6:]
        others = self.fleet.pool.map(lambda link: exchange(link, 6, replay), self.fleet.links[1:])
        return self.accept([primary, *others])

    def image(self):
        return self.fleet.frame(None, self.size)[0]


def run(args, fleet, sock):
    import pygame as pg
    pg.display.init()
    win = pg.display.set_mode((W * 5, H * 5))
    pg.key.start_text_input()
    pg.display.set_caption('IoTCraft | ESP32')
    game = Terminal(fleet, args.scene, args.creative, args.quick, args.seed,
                    args.room, args.name, args.host)
    # Forward initial renderer selection through the same F6 event as the keyboard.
    while game.size != args.boards:
        game.event(press=1 << 11)
    keys = [pg.K_RETURN, pg.K_ESCAPE, pg.K_SPACE, pg.K_F4, pg.K_e, pg.K_g,
            pg.K_F2, pg.K_TAB, pg.K_F1, pg.K_F5, pg.K_F9, pg.K_F6,
            pg.K_LEFT, pg.K_RIGHT, None, None, pg.K_r, pg.K_F3, pg.K_DELETE,
            pg.K_l, pg.K_f, pg.K_v, None, *range(pg.K_1, pg.K_9 + 1)]
    captured = None
    palette = None
    for _ in range(args.frames or 2**63):
        if captured != (game.screen == 1):
            captured = game.screen == 1
            pg.event.set_grab(captured)
            pg.mouse.set_visible(not captured)
            pg.mouse.get_rel()
        press = wheel = 0
        typing = game.screen == 6
        typed = bytearray()
        special = 0
        for e in pg.event.get():
            if e.type == pg.KEYDOWN and e.key == pg.K_BACKQUOTE:
                special |= 256
                continue
            if typing:
                if e.type == pg.TEXTINPUT:
                    typed.extend(e.text.encode('ascii', 'ignore'))
                if e.type == pg.KEYDOWN:
                    if e.key == pg.K_BACKSPACE:
                        special |= 512
                    if e.key == pg.K_UP:
                        special |= 1024
                    if e.key not in (pg.K_RETURN, pg.K_ESCAPE):
                        continue
            if e.type == pg.KEYDOWN and e.key == pg.K_m:
                press |= 1 << 7
            if e.type == pg.QUIT or e.type == pg.KEYDOWN and e.key == pg.K_q:
                return
            if e.type == pg.WINDOWFOCUSLOST:
                press |= 1 << 22
            if e.type == pg.KEYDOWN and e.key in keys:
                press |= 1 << keys.index(e.key)
            if e.type == pg.MOUSEBUTTONDOWN and e.button in (1, 3):
                press |= 1 << (14 if e.button == 1 else 15)
            if e.type == pg.MOUSEWHEEL:
                wheel += e.y
        k = pg.key.get_pressed()
        held = sum(int(bool(v)) << i for i, v in enumerate((
            k[pg.K_w], k[pg.K_s], k[pg.K_a], k[pg.K_d], k[pg.K_SPACE],
            k[pg.K_LCTRL], k[pg.K_LSHIFT], pg.mouse.get_pressed()[0])))
        held = special | (0 if typing else held)
        dx, dy = pg.mouse.get_rel() if captured else (0, 0)
        x, y = pg.mouse.get_pos()
        rx = b''
        if sock:
            import select
            if select.select([sock], [], [], 0)[0]:
                rx = sock.recv(768)
                if not rx:
                    raise ConnectionError('Broker closed socket')
        tx = game.event(held, press, dx, dy, max(-127, min(127, wheel)),
                        x // 5, y // 5, bool(sock), rx, typed[:70])
        if tx and sock:
            sock.sendall(tx)
        frame = pg.image.frombuffer(game.image().tobytes(), (W, H), 'P')
        if palette != game.colors:
            lut = list(struct.iter_unpack('BBB', game.rgb))
            palette = game.colors
        frame.set_palette(lut)
        pg.transform.scale(frame.convert(), win.get_size(), win)
        pg.display.flip()


def main():
    import re
    p = argparse.ArgumentParser(description=__doc__)
    worlds = ('wildlands', 'medieval', 'modern', 'default', 'creative', 'room', 'house',
              'new_world', 'background_world', 'test_map', 'init_world')
    p.add_argument('world', nargs='?', choices=worlds)
    p.add_argument('--mode', choices=('survival', 'creative'))
    p.add_argument('--boards', type=int, choices=(1, 2, 3), default=3)
    p.add_argument('--quick', action='store_true')
    p.add_argument('--scene', type=int, choices=range(len(worlds)), default=0)
    p.add_argument('--creative', action='store_true')
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--frames', type=int)
    p.add_argument('--broker', help='trusted LAN host:port, plaintext')
    p.add_argument('--room', default='local')
    p.add_argument('--name', default='player')
    p.add_argument('--host', action='store_true')
    args = p.parse_args()
    if args.world:
        args.scene = worlds.index(args.world)
        args.quick = True
    if args.mode:
        args.creative = args.mode == 'creative'
    for value, limit in ((args.room, 31), (args.name, 23)):
        if len(value) > limit or not re.fullmatch(r'[A-Za-z0-9_.-]+', value):
            p.error('Invalid room or player name')
    if not 0 <= args.seed < 2**32:
        p.error('Expected unsigned 32-bit seed')
    fleet = Fleet()
    sock = None
    try:
        if args.broker:
            address, port = args.broker.rsplit(':', 1)
            sock = socket.create_connection((address, int(port)), timeout=3)
        run(args, fleet, sock)
    finally:
        if sock:
            sock.close()
        fleet.close()


if __name__ == '__main__':
    main()
