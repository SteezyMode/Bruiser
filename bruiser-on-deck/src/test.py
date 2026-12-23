import deck as d
from unittest.mock import patch
import struct
d.profiles[:]=d.defaults[:]
w,r,t=d.open_display()
for page in ['home',*d.menus]:
    d.paint(0,0,'host',dict(CPU='75',CPU_LOAD='67%',GPU='58',GPU_LOAD='54%',RAM_USED='14.3 / 31.1 GiB',VRAM_USED='6.3 / 8 GiB',WOLF_STATUS='running',VPN_STATUS='HEALTHY'),'Test',page)
    d.present(r,t)
for i in range(8):
    for k in ['left','right','up','down']: assert 0<=d.navigate(i,k)<8
for b,key in [(0,'a'),(1,'b'),(9,'lb'),(14,'right')]:
    assert d.decode(struct.pack('I8xB51x',0x651,b),{},[False]*2)==key
assert d.decode(struct.pack('I8xB3xh46x',0x650,1,-23000),{},[False]*2)=='up'
d.close_display(w,r,t,{})
with patch.object(d,'moon',return_value=['moonlight']):
    assert d.command('100.64.1.1',0)==['moonlight','stream','100.64.1.1','Steam','--resolution','1280x800','--fps','60','--bitrate','20000']
    for i,p in enumerate(d.profiles): assert d.command('100.64.1.1',i)[-1]==str(p[3])
print('UI, navigation and stream commands OK')
import json
state={'cpu':dict(success=True,limit_w=45.0,min_w=25,max_w=65,turbo=False),
       'gpu':dict(success=True,requested_w=40)}
def control(host,action,**args):
    name,op=action.split('_')
    if op=='set':
        if name=='cpu': assert args['turbo'] is False
        state[name]['limit_w' if name=='cpu' else 'requested_w']=args['watts']
    return json.dumps(state[name])
with patch.object(d,'CONTROL',control):
    caps=d.read_caps('host')
    d.paint(0,1,'host',{},'Testing','caps',caps,[45,41])
    assert d.apply_cap('host',0,caps[0],50)==(50,25,65,False)
    assert d.apply_cap('host',1,caps[1],41)[0]==41
    for i,v in [(0,51),(1,42),(0,24),(1,66)]:
        try: d.apply_cap('host',i,caps[i] if v in (51,42) else d.read_cap('host',i),v)
        except ValueError: pass
        else: raise AssertionError('Stale or invalid change accepted')
    del state['cpu']['turbo']
    assert d.read_caps('host')==[None,(41,20,65,None)]
print('Simulated cap controls OK')
assert d.navigate(d.navigate(0,'down'),'down')==6
assert d.navigate(6,'right')==7 and d.navigate(7,'up')==3
assert d.profiles[1][3]==40000
