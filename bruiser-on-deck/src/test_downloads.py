import sys, pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/"downloads-deck"))
import transfers as dl,time,deck as d,sys, json,subprocess
def draw():
    u.draw(d)
def wait():
    for _ in range(150):
        u.tick()
        if not u.busy and not u.searching:break
        time.sleep(.01)
    assert not u.busy and not u.searching,(u.page,u.msg)
    draw()
writes=[]
sha='f'*40
def fake(argv,input,**kw):
    req=json.loads(input)
    a=req['action'][10:]
    out=dict(service='qbittorrent',success=True)
    if a=='queue':out.update(queue=[dict(name='Linux Mint • Cinnamon Edition',state='downloading',progress_percent=61.4,torrent_hash=sha,download_bps=3420000,eta_seconds=301,seeders=23)])
    elif a=='roots':out.update(roots=[dict(id='ssd',label='NVMe')])
    elif a=='browse':out.update(root='ssd',relative=req['relative'],folders=['Linux'])
    elif a=='files':out.update(torrent_hash=sha,files=[dict(name='mint.iso',size=1024,progress_percent=5,priority=1)],truncated=False)
    elif a in ('manage','add'):
        writes.append(req);out.update(status='submitted',operation=req.get('operation'))
    else:raise AssertionError(a)
    return subprocess.CompletedProcess(argv,0,json.dumps(out).encode())
op=dl.ops;tr=dl.transfers
dl.ops=lambda *a:op(*a,runner=fake)
dl.transfers=lambda *a,**kw:tr(*a,runner=fake,**kw)
def mock(h,p,emit):
    assert json.loads(p)['query']=='mint'
    item=dict(name='Mint Cinnamon',bytes=3200000000,seeders=120,leechers=2,magnet='magnet:?xt=urn:btih:'+sha,can_add=True)
    for append in (False,True):
        emit(json.dumps(dict(success=True,append=append,service='qbittorrent',status='Running' if not append else 'Stopped',partial=False,total=1,results=[item])).encode())
dl.tailnet_request=mock
u=dl.Screen('100.64.1.1','optiplex')
def go(*kk):
    for k in kk:
        u.key(k);wait()
wait();assert u.data
go('x');u.text='mint';go('y');assert len(u.data)==1
go('a','a','down','a','a');assert u.page=='Confirm'
go('b','a','a');assert not writes
go('a','down','a');assert writes[0]['relative']=='Linux'
go('a','a');assert u.page=='Files'
go('b','down','a','down','a');assert writes[1]['operation']=='pause'
assert u.key('b')=='back'
print('passed')
