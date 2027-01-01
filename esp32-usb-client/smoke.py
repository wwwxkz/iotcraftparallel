from historical_play import *
from collections import defaultdict
import numpy as np,tempfile
import world as module
def test():
    d=Display()
    f=Fleet()
    try:
        for template in sorted(TEMPLATES.glob('*.txt')):
            w=World(template)
            f.sync(w)
            img,_,_=f.frame(w.player,3)
            d.map=True
            d.draw(img,w,3,0)
            print('loaded',template.name)
        w=World(TEMPLATES/'medieval.txt')
        w.player=[44.5,5.5,46.5,0,-1.3]
        start=w.player.copy()
        move(w,defaultdict(int,{pg.K_w:1}),(10,1),.05)
        assert w.player[2]<start[2] and w.player[3]>0
        f.sync(w)
        before,_,_=f.frame(w.player,3)
        edit=w.edit(4)
        assert edit
        f.sync(w,edit)
        after,_,_=f.frame(w.player,3)
        assert not np.array_equal(before,after)
        with tempfile.TemporaryDirectory() as tmp:
            base=module.ROOT
            try:
                module.ROOT=Path(tmp)
                restored=World(w.save())
                assert np.array_equal(w.blocks,restored.blocks) and np.allclose(w.player,restored.player)
            finally:module.ROOT=base
        undo=w.edit(0)
        assert undo[:3]==edit[:3]
        f.sync(w,undo)
        for p in range(1,4):assert np.array_equal(before,f.frame(w.player,p)[0])
        print('PASS movement, aim, edit, save, load, undo, 1/2/3-board equivalence')
    finally:
        f.close();pg.quit()
if __name__=='__main__':test()
