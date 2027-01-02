"""Build-time packaging only. The firmware interprets templates on the ESP32."""
from pathlib import Path
root = Path(__file__).resolve().parent
items = ['air','grass','dirt','stone','quartzblock','glasspane','cyanterracotta','water']
lines = ['// Generated from the upstream text templates by embed_worlds.py.',
         'struct Op { int8_t scene, material, a,b,c,d,e,f; };',
         'static constexpr Op templates[] = {']
base = ('medieval','modern','default','creative')
extras = ('room','house','new_world','background_world','test_map','init_world')
devices = []
for scene, name in enumerate(base+extras,1):
    folder = root.parent/'desktop-client/scripts'
    if name in base:
        folder /= 'world_templates'
    elif name in ('house','test_map','init_world'):
        # These fragments have no standable floor.
        lines.append('    {'+str(scene)+',1,-12,0,-12,12,0,12},')
    for line in (folder/(name+'.txt')).read_text(encoding='utf8').splitlines():
        words = line.partition('#')[0].split()
        if not words:
            continue
        op, *values = words
        if op in ('spawn','spawn_door'):
            import re
            assert re.fullmatch(r'[A-Za-z0-9_-]{1,39}',values[0])
            x,y,z = map(float,values[1:])
            devices.append((scene, values[0], int(x), int(y), int(z), 3 if op=='spawn_door' else 2))
            continue
        if (name,op) in [('test_map','save_map'),('init_world','mqtt'),('init_world','blink')]:
            # No filesystem export. Scene init handles blink/status locally.
            continue
        if op=='remove':
            x = list(map(int,values))
            row = [scene,0,*x,*x]
        elif op in ('tp','look'):
            x = list(map(int,values))
            if op=='look':
                x[0] = (x[0]+180)%360-180
                x = [x[0]//2,x[0]%2,x[1]]
            row = [scene,-1 if op=='tp' else -2,*x,0,0,0]
        else:
            m = items.index(values[0].lower().replace('_',''))
            x = list(map(int,values[1:]))
            if op=='give':
                row = [scene,-3,m,x[0],0,0,0,0]
            elif op in ('wall','place'):
                row = [scene,m,*(x*2 if len(x)==3 else x)]
            else:
                raise ValueError(op)
        assert len(row)==8 and all(-128<=v<=127 for v in row)
        lines.append('    {'+','.join(map(str,row))+'},')
lines += ['};','struct Fixture { int scene; const char *id; int x,y,z,kind; };',
          'static constexpr Fixture fixtures[] = {']
lines += ['    {%d,"%s",%d,%d,%d,%d},' % d for d in devices]
lines.append('};')
(root/'src/templates.h').write_bytes(('\n'.join(lines)+'\n').encode())
