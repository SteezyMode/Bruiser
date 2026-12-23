#!/usr/bin/python3
"""Bruiser on Deck • local SDL2 launcher for an existing paired Moonlight client."""
import ctypes as c
import json, os, queue, runpy, shutil, struct, subprocess as sp, sys, threading, time
from pathlib import Path
BASE = Path(__file__).resolve().parent
DISCOVER = runpy.run_path(str(BASE/'find-personal-server.py'))['discover']
CONTROL = runpy.run_path(str(BASE/'personal-host-client.py'))['request']
WAKE = runpy.run_path(str(BASE/'personal-wake-client.py'))['wake']
profiles = [('Handheld','1280x800',60,20000),('Docked','1920x1080',60,40000),
            ('Travel','1280x800',60,12000),('Limited','1280x720',30,6000)]
pref = Path.home()/'.config/bruiser-deck/profile'
defaults=profiles.copy()
def restore_rates():
    for i,profile in enumerate(defaults):
        rate=profile[3]
        try:
            saved=int(pref.with_name(f'rate-{i}').read_text())
            if 3000<=saved<=80000 and saved%500==0: rate=saved
        except (ValueError,OSError): pass
        profiles[i]=(*profile[:3],rate)
restore_rates()
def moon():
    if shutil.which('flatpak') and sp.run(['flatpak','info','com.moonlight_stream.Moonlight'],stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0:
        return ['flatpak','run','com.moonlight_stream.Moonlight']
    if shutil.which('moonlight'): return ['moonlight']
    raise ValueError('Install Moonlight from Discover')
def command(host,index):
    _,res,fps,rate=profiles[index]
    return moon()+['stream',host,'Steam','--resolution',res,'--fps',str(fps),'--bitrate',str(rate)]
def status():
    return json.loads(sp.check_output(['tailscale','status','--json'],timeout=5))
def fetch():
    peer=DISCOVER(status())
    if not peer: return '',{}
    host=peer[0]
    try:
        raw=CONTROL(host,'metrics',True)
        return host,dict(row.split('=',1) for row in raw.splitlines() if '=' in row)
    except Exception: return host,{}
def wake_and_find():
    st=status()
    if not WAKE(st): raise ValueError('Check the Mac mini wake relay')
    for _ in range(18):
        time.sleep(4)
        peer=DISCOVER(status())
        if peer: return peer[0]
    raise ValueError('Host still unavailable. Press X to retry.')
# Bind only the public SDL2 and cairo calls used by the launcher.
P,I,D,S=c.c_void_p,c.c_int,c.c_double,c.c_char_p
def bind(lib,name,out,*args):
    f=getattr(lib,name)
    f.restype=out
    f.argtypes=args
    return f
sd=c.CDLL('libSDL2-2.0.so.0')
ca=c.CDLL('libcairo.so.2')
def s(name,out,*args): return bind(sd,'SDL_'+name,out,*args)
def a(name,out,*args): return bind(ca,'cairo_'+name,out,*args)
surface=a('image_surface_create',P,I,I,I)(0,1280,800)
ctx=a('create',P,P)(surface)
logo=a('image_surface_create_from_png',P,S)(os.fsencode(BASE/'tray.png'))
def draw(name,*args):
    f=a(name,None,P,*args)
    return lambda *vals:f(ctx,*vals)
rgb=draw('set_source_rgb',D,D,D)
move=draw('move_to',D,D)
rect=draw('rectangle',D,D,D,D)
fill=draw('fill')
font=draw('select_font_face',S,I,I)
size=draw('set_font_size',D)
show=draw('show_text',S)
extent=draw('text_extents',S,P)
def color(h): rgb(*(int(h[k:k+2],16)/255 for k in (0,2,4)))
def box(x,y,w,h,col):
    color(col); rect(x,y,w,h); fill()
ink='101111'; white='ece8e0'; mint='84dbb0'; clay='c98268'; dim='afbbb4'
def label(x,y,t,n=22,col=white,width=1160,bold=1):
    color(col);font(b'DejaVu Sans',0,bold);size(n)
    ex=(D*6)()
    t=str(t)[:100]
    extent(t.encode(),ex)
    if ex[4]>width:
        size(max(15,n*width/ex[4]))
        while t:
            extent(t.encode(),ex)
            if ex[4]<=width: break
            t=t[:-1]
    move(x,y);show(t.encode())
def read_cap(host,i):
    device=('cpu','gpu')[i]
    data=json.loads(CONTROL(host,device+'_status'))
    if not isinstance(data,dict) or data.get('success') is not True:
        raise ValueError('Status unavailable')
    if i==0:
        value=data['limit_w']
        low,high=data['min_w'],data['max_w']
        turbo=data['turbo']
        if type(turbo)!=bool or type(low)!=int or type(high)!=int:
            raise ValueError('Invalid CPU status')
        low,high=max(20,low),min(65,high)
    else:
        value=data['requested_w']
        low,high,turbo=20,65,None
    if type(value) not in (float,int) or not low<=value<=high or int(value)!=value:
        raise ValueError('Unknown cap')
    return int(value),low,high,turbo

def read_caps(host):
    rows=[]
    for i in range(2):
        try: rows.append(read_cap(host,i))
        except Exception: rows.append(None)
    return rows

def apply_cap(host,i,previous,target):
    device=('cpu','gpu')[i]
    current=read_cap(host,i)
    if current!=previous: raise ValueError('Host settings changed. Press X to reload.')
    old,low,high,turbo=current
    if type(target)!=int or not low<=target<=high or old==target:
        raise ValueError('Choose a different value within limits.')
    args={'watts':target}
    if i==0: args['turbo']=turbo
    response=json.loads(CONTROL(host,device+'_set',**args))
    after=read_cap(host,i)
    if (response.get('success') is not True or after[0]!=target or after[3]!=turbo
            or (i==1 and response.get('requested_w')!=target)):
        raise ValueError('Change unverified. Press X to reload.')
    return after

def paint(index,focus,host,m,msg,page,caps=(None,None),draft=(None,None),rates=None):
    box(0,0,1280,800,ink)
    draw('save')()
    draw('translate',D,D)(49,31)
    scale=76/max(1,a('image_surface_get_width',I,P)(logo))
    draw('scale',D,D)(scale,scale)
    draw('set_source_surface',P,D,D)(logo,0,0)
    draw('paint')();draw('restore')()
    label(143,83,'Bruiser',44)
    label(338,83,'on Deck',36,clay)
    label(907,75,'OPTIPLEX 7070',18,dim)
    label(1087,76,'ONLINE' if host else 'NO HOST',20,mint if host else clay)
    box(54,130,1172,2,'69534b')
    if page=='home':
        name,res,fps,rate=profiles[index]
        def panel(i,x,y,w,h):
            on=focus==i
            box(x,y,w,h,clay if on else '49534c')
            if not on: box(x+2,y+2,w-4,h-4,'202522')
            return (ink,ink) if on else (white,dim)
        fg,sub=panel(0,54,158,754,166)
        label(84,239,'PLAY STEAM',52,fg)
        label(86,288,f'{res}    /    {fps} FPS    /    {rate/1000:g} Mbps',23,sub)
        fg,sub=panel(1,826,158,400,166)
        label(852,221,'STREAM SETTINGS',26,fg)
        label(852,278,name,31,sub)
        label(1168,275,'›',46,fg)
        for i,t in enumerate(('VIDEOS','DOWNLOADS','BRUISER WEB','POWER')):
            x=54+298*i
            fg,_=panel(2+i,x,342,280 if i!=3 else 278,85)
            label(x+22,394,t,23,fg,238)
        def val(key): return m.get(key) or '—'
        for i,key in enumerate(['CPU','GPU','RAM','VRAM']):
            x=54+298*i
            if i<2:
                fg,sub=panel(6+i,x,445,280,148)
                label(x+18,481,key,21,clay if focus!=6+i else ink)
                label(x+18,529,val(key+'_LOAD')+'   '+val(key).removesuffix('°C')+('°C' if m.get(key) else ''),26,fg,248)
                label(x+18,570,'CAP   '+val(('CPU_POWER','GPU_CAP')[i]),20,mint if focus!=6+i else ink,215)
                label(x+240,570,'›',33,fg)
            else:
                label(x+20,481,key,21,clay)
                label(x+20,529,val(key+'_USED'),25,white,255)
        label(54,641,'WOLF   '+val('WOLF_STATUS').removeprefix('WOLF SERVICE').strip(),20,mint,550)
        label(670,641,'VPN   '+val('VPN_STATUS').removeprefix('VPN').strip(),20,mint,550)
    elif page=='preset':
        label(54,192,'Stream settings',38)
        label(54,234,'Choose a preset and adjust its bitrate. Changes take effect on the next stream.',21,dim)
        for i,(name,res,fps,default) in enumerate(defaults):
            y=261+92*i
            on=i==focus
            box(54,y,1172,80,clay if on else '222724')
            col=ink if on else white
            label(82,y+50,name,26,col)
            label(294,y+49,'ACTIVE' if i==index else '',16,ink if on else mint)
            label(448,y+49,f'{res}    /    {fps} FPS',23,col)
            rate=rates[i] if rates else profiles[i][3]
            label(859,y+49,'‹',34,col)
            label(910,y+49,f'{rate/1000:g} Mbps',25,col)
            label(1160,y+49,'›',34,col)
        label(54,645,'X   Reset selected bitrate to default',19,dim)
    elif page=='caps':
        label(54,206,'Power caps',43)
        label(54,249,'Changes apply to the OptiPlex across all clients. Apply one row at a time.',22,dim)
        for i,name in enumerate(['CPU','GPU']):
            y=285+i*154
            on=focus==i
            box(54,y,1172,134,clay if on else '49534c')
            box(58,y+4,1164,126,'252824' if on else '191c1a')
            label(80,y+61,name,32,clay if on else white)
            if not caps[i]:
                label(290,y+75,'Control unavailable',25,dim)
                continue
            value,lo,hi,turbo=caps[i]
            label(80,y+102,f'{lo}–{hi} W',20,dim)
            label(295,y+56,'CURRENT',18,dim)
            label(295,y+104,f'{value} W',34)
            label(575,y+80,'‹',46,clay)
            label(650,y+83,f'{draft[i]} W',42,mint if value!=draft[i] else white)
            label(825,y+80,'›',46,clay)
            label(954,y+78,'A   APPLY' if value!=draft[i] else 'SAVED',23,mint if value!=draft[i] else dim)
        label(54,635,'GPU draw   '+(m.get('GPU_DRAW') or '—')+'     /     Last dashboard sample',20,dim)
    else:
        title,items=menus[page]
        label(55,200,title,36)
        for i,t in enumerate(items):
            y=232+i*82
            box(54,y,1172,72,clay if i==focus else '222724')
            label(80,y+45,t,25,ink if i==focus else white)
    label(54,692,msg,21,dim,1160,0)
    box(54,716,1172,2,'49534c')
    if page=='preset':
        label(54,766,'↑ ↓   Preset      ← →   0.5 Mbps      LB / RB   5 Mbps      A   Use preset      B   Cancel',21)
    elif page=='caps':
        label(54,766,'↑ ↓   Row      ← →   1 W      LB / RB   5 W      A   Apply      B   Back      X   Reload',21)
    else:
        label(54,766,'A   Select       B   '+('Exit' if page=='home' else 'Back')+'       X   '+('Power caps' if page=='home' else 'Refresh')+'       Y   Moonlight',21)
        label(980,766,'LB / RB   Preset',21,clay)
    a('surface_flush',None,P)(surface)
menus={'power':('OptiPlex power',['Cancel','Wake','Suspend','Restart','Shut down']),
       'preset':('Stream preset',[f'{n}     /     {r}     /     {f} FPS     /     {b/1000:g} Mbps' for n,r,f,b in profiles])}
for key in ['Suspend','Restart','Shut down']:
    menus[key]=(key+' the OptiPlex? Active sessions will stop.',['Cancel','Confirm'])
os.environ['PATH']=os.environ.get('PATH','')+':/opt/tailscale:/usr/bin:/usr/local/bin'
def open_display():
    s('SetHint',I,S,S)(b'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS',b'1')
    if s('Init',I,I)(0x2020): raise RuntimeError(sd_error())
    w=s('CreateWindow',P,S,I,I,I,I,I)(b'Bruiser on Deck',0,0,1280,800,4097)
    if not w: raise RuntimeError(sd_error())
    r=s('CreateRenderer',P,P,I,I)(w,-1,0)
    if not r: raise RuntimeError(sd_error())
    s('RenderSetLogicalSize',I,P,I,I)(r,1280,800)
    t=s('CreateTexture',P,P,I,I,I,I)(r,0x16362004,1,1280,800)
    if not t: raise RuntimeError(sd_error())
    return w,r,t
sd_error=s('GetError',S)
def present(r,t):
    pixels=a('image_surface_get_data',P,P)(surface)
    s('UpdateTexture',I,P,P,P,I)(t,None,pixels,5120)
    s('RenderClear',I,P)(r)
    s('RenderCopy',I,P,P,P,P)(r,t,None,None)
    s('RenderPresent',None,P)(r)
def close_display(w,r,t,pads):
    for pad in pads.values(): s('GameControllerClose',None,P)(pad)
    s('DestroyTexture',None,P)(t)
    s('DestroyRenderer',None,P)(r)
    s('DestroyWindow',None,P)(w)
    s('Quit',None)()
def decode(ev,pads,axes):
    kind=struct.unpack_from('I',ev)[0]
    num=struct.unpack_from('i',ev,8)[0]
    if kind==0x100: return 'quit'
    if kind==0x653:
        pad=s('GameControllerOpen',P,I)(num)
        if pad:
            jid=s('JoystickInstanceID',I,P)(s('GameControllerGetJoystick',P,P)(pad))
            pads[jid]=pad
    if kind==0x654 and num in pads: s('GameControllerClose',None,P)(pads.pop(num))
    if kind==0x651:
        return {0:'a',1:'b',2:'x',3:'y',9:'lb',10:'rb',11:'up',12:'down',13:'left',14:'right'}.get(ev[12])
    if kind==0x650 and ev[12]<2:
        axis=ev[12]
        val=struct.unpack_from('h',ev,16)[0]
        if abs(val)<10000: axes[axis]=False
        if abs(val)>19000 and not axes[axis]:
            axes[axis]=True
            return (('left','right'),('up','down'))[axis][val>0]
    if kind==0x300 and not ev[13]:
        return {13:'a',27:'b',120:'x',121:'y',113:'lb',101:'rb',1073741906:'up',
                1073741905:'down',1073741904:'left',1073741903:'right'}.get(struct.unpack_from('i',ev,20)[0])
    if kind==0x401 and ev[16]==1: return struct.unpack_from('ii',ev,20)
def navigate(i,key):
    return {'up':[0,1,0,0,0,1,2,3],'down':[2,5,6,7,7,7,6,7],
            'left':[0,0,2,2,3,4,6,6],'right':[1,1,3,4,5,5,7,7]}[key][i]
def main():
    try: index=int(pref.read_text())%4
    except (OSError,ValueError): index=0
    host='';m={};msg='Checking Tailscale…';page='home';focus=0
    w,r,t=open_display()
    pads={};axes=[False,False];ev=c.create_string_buffer(64)
    poll=s('PollEvent',I,P)
    results=queue.Queue()
    busy='';next_poll=0;dirty=True;queued=False
    def begin(job,fn):
        nonlocal busy
        busy=job
        def run():
            try: results.put((job,fn(),None))
            except Exception as err: results.put((job,None,err))
        threading.Thread(target=run,daemon=True).start()
    def launch(argv):
        nonlocal w,r,t,msg,next_poll,dirty
        close_display(w,r,t,pads);pads.clear()
        try:
            rc=sp.call(argv)
            msg='Moonlight closed' if rc==0 else 'Stream failed. Press Y to check the paired host in Moonlight.'
        except OSError: msg='Could not start Moonlight'
        w,r,t=open_display();next_poll=0;dirty=True
    def choose(i):
        nonlocal index,msg
        index=i%4
        try:
            pref.parent.mkdir(parents=True,exist_ok=True)
            pref.write_text(str(index))
            msg=profiles[index][0]+' selected'
        except OSError: msg='Preset applies to this session only'
    rates=None;origin=0
    caps=[None,None];draft=[None,None];cap_host='';pending_caps=None
    while True:
        if page!='caps' and not busy and time.monotonic()>=next_poll: begin('refresh',fetch)
        if not results.empty():
            job,result,err=results.get();busy='';dirty=True;next_poll=time.monotonic()+10
            if job=='caps':
                caps=result or [None,None]
                draft=[row[0] if row else None for row in caps]
                msg='B discards unapplied edits.' if all(caps) else 'Missing host control. Press X to retry.'
            elif job=='save':
                if err:
                    msg='Change unverified. Press X to reload before retrying.'
                    caps[focus]=None
                else:
                    caps[focus]=result
                    m[('CPU_POWER','GPU_CAP')[focus]]=f'{result[0]}/{result[2]} W'
                    msg=('CPU limit' if not focus else 'GPU requested cap')+f' confirmed at {result[0]} W'
            elif job=='refresh':
                host,m=result or ('',{})
                if err: msg='Check Tailscale on the Deck'
                elif not host: msg='No unique Bruiser host. A on Play tries the wake relay.'
                elif msg.startswith(('Checking','No unique','Check Tailscale','Refreshing','Waiting for host.')): msg='Ready to stream'
                if pending_caps is not None:
                    if host:
                        page='caps';focus=pending_caps;cap_host=host;msg='Reading host caps…'
                        caps=[None,None];draft=[None,None]
                        begin('caps',lambda:read_caps(cap_host))
                    pending_caps=None
                if queued:
                    queued=False
                    if host:
                        try: launch(command(host,index))
                        except ValueError as e: msg=str(e)
                    elif not err:
                        begin('play',wake_and_find);msg='Waiting for host… B exits'
            elif err: msg=str(err) if isinstance(err,ValueError) else 'Request failed. Check Tailscale.'
            elif job=='play':
                host=result
                try: launch(command(host,index))
                except ValueError as e: msg=str(e)
            else: msg='Request sent';next_poll=0
        if dirty:
            paint(index,focus,host,m,msg,page,caps,draft,rates);present(r,t);dirty=False
        if not poll(ev): time.sleep(.017);continue
        key=decode(ev.raw,pads,axes)
        if not key: continue
        dirty=True
        if key=='quit' or (key=='b' and page=='home'): break
        if page=='caps' and busy: continue
        if key=='b':
            if page=='caps': next_poll=0;msg='Refreshing host status…'
            if page=='preset': msg='Stream settings unchanged'
            focus=origin if page=='caps' else 1 if page=='preset' else 0
            page='home';continue
        if pending_caps is not None: continue
        if queued or (busy and busy!='refresh'): continue
        if page=='home' and (key=='x' or (key=='a' and focus>=6) or (isinstance(key,tuple) and 54<=key[0]<632 and 445<=key[1]<593)):
            selected=int(key[0]>=352) if isinstance(key,tuple) else int(focus==7)
            origin=focus if key=='x' else 6+selected
            if busy or not host:
                pending_caps=selected;msg='Checking Tailscale…';next_poll=0;continue
            focus=selected
            page='caps';cap_host=host;msg='Reading host caps…'
            caps=[None,None];draft=[None,None]
            begin('caps',lambda:read_caps(cap_host));continue
        if page=='caps':
            if isinstance(key,tuple):
                x,y=key
                if not (285<=y<573 and 54<=x<=1226): continue
                focus=(y-285)//154
                key='a' if x>920 else 'right' if x>750 else 'left' if x>500 else None
            if key=='x':
                msg='Reading host caps…';begin('caps',lambda:read_caps(cap_host))
            elif key in ('up','down'): focus=1-focus
            elif caps[focus]:
                current,lo,hi,_=caps[focus]
                step={'left':-1,'right':1,'lb':-5,'rb':5}.get(key)
                if step:
                    draft[focus]=max(lo,min(hi,draft[focus]+step))
                    msg='A applies the selected row only. B discards unapplied edits.'
                elif key=='a' and current!=draft[focus]:
                    msg='Applying and checking the host…'
                    begin('save',lambda i=focus:apply_cap(cap_host,i,caps[i],draft[i]))
            continue
        if page=='preset':
            if isinstance(key,tuple):
                x,y=key
                if not 261<=y<629: continue
                focus=(y-261)//92
                key='a' if x<800 else 'left' if x<1000 else 'right'
            step={'left':-500,'right':500,'lb':-5000,'rb':5000}.get(key)
            if step: rates[focus]=min(80000,max(3000,rates[focus]+step))
            elif key in ('down','up'): focus=(focus+(1 if key=='down' else -1))%4
            elif key=='x': rates[focus]=defaults[focus][3]
            elif key=='a':
                profiles[focus]=(*profiles[focus][:3],rates[focus])
                choose(focus)
                try: pref.with_name(f'rate-{focus}').write_text(str(rates[focus]))
                except OSError: msg='Bitrate applies to this session only'
                page='home';focus=0
            continue
        if isinstance(key,tuple):
            x,y=key
            if page=='home':
                if 158<=y<324: focus=int(x>=826)
                elif 342<=y<427: focus=max(2,min(5,2+(x-54)//298))
                else: continue
            else:
                i=(y-232)//82
                if not 0<=i<len(menus[page][1]): continue
                focus=i
            key='a'
        if key=='x': next_poll=0;msg='Checking Tailscale…';continue
        if key=='y':
            try: launch(moon())
            except ValueError as e: msg=str(e)
            continue
        if key in ('lb','rb'):
            choose(index+(1 if key=='rb' else -1))
            continue
        if key!='a':
            if page=='home': focus=navigate(focus,key)
            else: focus=(focus+(1 if key in ('down','right') else -1))%len(menus[page][1])
            continue
        if page=='power':
            if focus>1:
                if not host: msg='Host unavailable';continue
                page=menus[page][1][focus];focus=0;continue
            if focus==1:
                if busy: msg='Checking host. Try again in a moment.';continue
                if host: msg='Host already online'
                else: begin('wake',wake_and_find);msg='Waiting for host…'
            page='home';focus=0;continue
        if page!='home':
            if focus and host and not busy:
                action={'Suspend':'suspend','Restart':'reboot','Shut down':'poweroff'}[page]
                begin('power',lambda h=host,a=action: CONTROL(h,a));msg='Sending request…'
            elif focus: msg='Host busy or unavailable. Try again.'
            page='home';focus=0;continue
        if focus==0:
            if host:
                try: launch(command(host,index))
                except ValueError as e: msg=str(e)
            elif busy: queued=True;msg='Checking Tailscale…'
            else: begin('play',wake_and_find);msg='Waiting for host… B exits'
        elif focus==1:
            rates=[p[3] for p in profiles];page='preset';focus=index;msg='A saves only the selected row.'
        elif focus==2:
            close_display(w,r,t,pads)
            pads.clear()
            axes[:]=[False,False]
            try:
                profile=Path.home()/'.var/app/org.chromium.Chromium/config/bruiser-jellyfin'
                rc=sp.call(['flatpak','run','--user','--filesystem=/run/udev:ro',
                            'org.chromium.Chromium','--user-data-dir='+str(profile),
                            '--no-first-run','--no-default-browser-check','--disable-background-mode',
                            '--start-fullscreen','--load-extension='+str(profile.parent/'bruiser-buttons'),'--app=https://media.monumentrisk.com/'])
                msg='Ready to stream' if rc==0 else 'Chromium exited with code '+str(rc)
            except OSError:
                msg='Could not start Chromium'
            w,r,t=open_display()
            dirty=True;next_poll=0
        elif focus==3:
            try:
                downloads=runpy.run_path(str(BASE/'downloads-deck'/'transfers.py'))['run']
                msg=downloads(sys.modules[__name__],host,r,t,pads,axes,ev,poll)
                if msg=='quit': break
            except Exception as exc:
                msg='Downloads unavailable ('+type(exc).__name__+').'
            dirty=True;next_poll=0
        elif focus==5: page='power';focus=0
        else:
            url='https://'+['media','torrents','bruiser'][focus-2]+'.monumentrisk.com'
            try: sp.Popen(['xdg-open',url]);msg='Sent to the default browser'
            except OSError: msg='Browser unavailable'
    close_display(w,r,t,pads)
if __name__=='__main__': main()
