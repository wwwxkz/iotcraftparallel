"""Build-time packaging only. The firmware interprets templates on the ESP32."""
from pathlib import Path
root = Path(__file__).resolve().parent
items = ['air','grass','dirt','stone','quartzblock','glasspane','cyanterracotta','water']
lines = ['// Generated from the upstream text templates by embed_worlds.py.',
         'struct Op { int8_t scene, material, a,b,c,d,e,f; };',
         'static constexpr Op templates[] = {']
for scene, name in enumerate(('medieval','modern','default','creative'),1):
    for line in (root.parent/'desktop-client/scripts/world_templates'/(name+'.txt')).read_text(encoding='utf8').splitlines():
        words = line.partition('#')[0].split()
        if not words:
            continue
        op, *values = words
        if op in ('tp','look'):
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
lines.append('};')
(root/'src/templates.h').write_bytes(('\n'.join(lines)+'\n').encode())
