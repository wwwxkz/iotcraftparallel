"""Two physical ESP32 clients and an isolated MQTT fixture, no real devices."""
import asyncio, json, socket, select, time
import paho.mqtt.client as mqtt
from amqtt.broker import Broker
from play import Terminal, Fleet, exchange


def test():
    fleet = Fleet()
    sockets = []
    clients = []
    observed = []
    fixture = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, 'fixture')
    fixture.on_message = lambda c, u, m: observed.append((m.topic, m.payload))
    fixture.connect('127.0.0.1', 18887)
    fixture.subscribe('#')
    fixture.loop_start()
    try:
        for i, name in enumerate(('hostA', 'guestB')):
            f = Fleet.__new__(Fleet)
            f.links = [fleet.links[i]]
            f.pool = fleet.pool
            clients.append(Terminal(f, quick=True, name=name, host=i == 0, seed=42 + i))
            sockets.append(socket.create_connection(('127.0.0.1', 18887), timeout=1))

        def step(held=0, press=0):
            for i, (s, game) in enumerate(zip(sockets, clients)):
                data = s.recv(173) if select.select([s], [], [], 0)[0] else b''
                tx = game.event(held if not i else 0, press if not i else 0, online=True, rx=data)
                if tx:
                    s.sendall(tx)
            time.sleep(.025)

        def stats():
            result = [json.loads(exchange(link, 8)) for link in fleet.links[:2]]
            print(result)
            return result
        for _ in range(20):
            step()
        a, b = stats()
        assert a['net'] == b['net'] == 2 and a['peers'] == b['peers'] == 1
        assert a['seed'] == b['seed'] == 42
        fixture.publish('devices/announce', json.dumps(dict(device_id='testlamp', device_type='lamp',
                        state='OFF', location=dict(x=1, y=6, z=0))))
        for _ in range(46):
            step(128)
        step(press=1 << 20)
        for _ in range(12):
            step()
        a, b = stats()
        assert a['devices'] == b['devices'] == 1
        assert a['edits'] == b['edits'] > 0
        assert ('home/testlamp/light', b'ON') in observed
        assert any(t.endswith('/removed') for t, _ in observed)
        fixture.publish('devices/announce', json.dumps(dict(device_id='testlamp', device_type='lamp',
                        state='ON', location=dict(x=1, y=6, z=0))))
        for _ in range(10):
            step()
        a, b = stats()
        assert a['hash'] == b['hash']
        # A nearer lamp off-axis must not steal a click from the aimed one.
        fixture.publish('devices/announce', json.dumps(dict(device_id='aimed', device_type='lamp',
                        state='OFF', location=dict(x=0, y=6, z=-2))))
        for _ in range(10):
            step()
        step(press=1 << 14)
        for _ in range(8):
            step()
        assert ('home/aimed/light', b'ON') in observed
        assert ('home/testlamp/light', b'OFF') not in observed
        assert stats()[0]['edits'] == a['edits']
        for game in clients:
            game.image()
        print('MQTT two physical peers PASS')
    finally:
        fixture.disconnect()
        fixture.loop_stop()
        for s in sockets:
            s.close()
        fleet.close()


async def main():
    broker = Broker({'listeners': {'default': {'type': 'tcp', 'bind': '127.0.0.1:18887'}},
                     'plugins': {'amqtt.plugins.authentication.AnonymousAuthPlugin': {'allow_anonymous': True}}})
    await broker.start()
    try:
        await asyncio.to_thread(test)
    finally:
        await broker.shutdown()


if __name__ == '__main__':
    asyncio.run(main())
