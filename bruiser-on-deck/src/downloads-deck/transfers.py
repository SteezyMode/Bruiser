"""Bruiser on Deck. Controller UI for the desktop owner's Downloads API."""
import json, queue, runpy, struct, sys, threading, time, re
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
try:
    from download_owner_transport import tailnet_request,is_tailnet_target
    def client(name): return runpy.run_path(str(base/('download-'+name+'-client.py')))
    ops=client('operations')['fetch']
    transfers=client('queue')['fetch']
    present=client('search')['present']
finally: sys.path.pop(0)

cats=['all','movies','tv','games','music','software']
keys='1234567890qwertyuiopasdfghjkl-zxcvbnm.\'&'
actions=['View files','Pause','Resume','Reannounce','Recheck','Remove from queue (keep files)']
def size(n):
    n=int(n)
    if n<0:return '—'
    for unit in ['B','KiB','MiB','GiB','TiB','PiB']:
        if n<1024:return f'{n:.1f} {unit}'
        n/=1024
    return '—'
def rows(raw):
    return [s.split('\t') for s in raw.split('\n') if s]
def getqueue(h,u):
    return [r for r in rows(transfers(h,u,include_port=True,native=True)) if r[0]=='ITEM']
def search(h,q,cat,emit):
    payload=dict(version=1,action='downloads_search',query=q,stream=True)
    if cat!='all':payload['category']=cat
    def snap(data):emit(rows(present(json.loads(data))))
    tailnet_request(h,json.dumps(payload,ensure_ascii=False).encode(),snap)

class Screen:
    def __init__(self,h,u):
        self.h,self.u=h,u
        self.page='Queue'
        self.data=[];self.pos=0;self.stack=[]
        self.msg='';self.jobs=queue.Queue();self.busy=False;self.refresh=0
        self.query='';self.cat=0;self.letter=0;self.text=''
        self.token=0;self.searching=False;self.results=[];self.partial=False
        self.path='';self.root='';self.drive='';self.item='';self.sub='';self.saved=''
    def work(self,fn,done,writing=False):
        self.busy=True;self.writing=writing
        token=self.token
        def task():
            try:self.jobs.put((token,done,fn()))
            except Exception:self.jobs.put((token,None,None))
        threading.Thread(target=task,daemon=True).start()
    def call(self,*args):
        return ops(self.h,self.u,*args)
    def tick(self):
        change=False
        while not self.jobs.empty():
            token,done,val=self.jobs.get()
            if token!=self.token:continue
            change=True
            if done=='snapshot':
                head,*items=val
                self.partial=head[1]=='1'
                if head[0]=='SEARCH':self.results.clear()
                known={r[5].split('&',1)[0].lower() for r in self.results}
                for r in items:
                    identity=r[5].split('&',1)[0].lower()
                    if r[3]=='1' and identity not in known:
                        self.results.append(r);known.add(identity)
                continue
            if done=='finished' or done=='failed':
                self.searching=False
                self.partial|=done=='failed'
                continue
            self.busy=False;self.refresh=time.monotonic()+6
            if done:done(val)
            else:
                if self.writing:
                    self.home('Request unconfirmed. Check the queue before retrying.')
                else:self.msg='Unavailable. Check the host and VPN, then retry.'
        if self.page=='Queue' and not self.busy and time.monotonic()>=self.refresh:
            self.load();change=True
        self.pos=min(self.pos,max(0,len(self.data)-1))
        return change
    def load(self):
        def done(items):
            keep=self.data[self.pos][4] if self.data else None
            self.pos=next((i for i,x in enumerate(items) if x[4]==keep),0)
            self.data=items
            if self.msg.startswith('Unavailable'):self.msg=''
            if self.msg.startswith('Submitted.'):self.msg='Request accepted.'
        self.work(lambda:getqueue(self.h,self.u),done)
    def home(self,msg=''):
        self.token+=1;self.stack=[];self.searching=False;self.busy=False
        self.page='Queue';self.pos=0;self.data=[];self.refresh=0;self.msg=msg;self.sub=''
    def push(self,page,data,sub=''):
        self.stack.append((self.page,self.data,self.pos,self.sub))
        self.page,self.data,self.pos,self.sub=page,data,0,sub
        self.msg=''
    def back(self):
        if not self.stack:return 'back'
        if self.page=='Results':
            self.token+=1;self.searching=False
        self.page,self.data,self.pos,self.sub=self.stack.pop()
        self.msg=''
        if self.page=='Queue':self.refresh=0
    def start(self):
        q=self.text.strip()
        if not 2<=len(q)<=96:
            self.msg='Enter 2–96 characters.';return
        self.query=q;self.results=[];self.searching=True;self.partial=False
        self.push('Results',self.results,cats[self.cat].upper()+'    /    '+q)
        token=self.token;cat=cats[self.cat]
        def worker():
            try:
                search(self.h,q,cat,lambda v:self.jobs.put((token,'snapshot',v)))
                self.jobs.put((token,'finished',None))
            except Exception:self.jobs.put((token,'failed',None))
        threading.Thread(target=worker,daemon=True).start()
    def browse(self,path):
        root=self.root
        def done(raw):
            head,*folders=rows(raw)
            if head[1:]!=[root,path]:self.msg='Folder changed. Try again.';return
            self.push('Folder',[('Use this folder',path)]+[(r[1],path) for r in folders],
                      self.drive+'    /    '+(path or 'Top level'))
        self.work(lambda:self.call('browse',root,path),done)
    def key(self,k):
        p=self.page
        if self.busy:
            if self.writing:return
            if k not in ('b','x','a') or (k!='b' and p!='Queue'):return
            self.token+=1;self.busy=False
            if k=='b' and p!='Queue':self.searching=False;self.msg='Cancelled';return
        if k=='b':return self.back()
        if p=='Search':
            if k in ('lb','rb'):self.cat=(self.cat+(1 if k=='rb' else -1))%len(cats)
            elif k in ('left','right','up','down'):
                self.letter=(self.letter+dict(left=-1,right=1,up=-10,down=10)[k])%40
            elif k=='x':self.text=self.text[:-1]
            elif k=='y':self.start()
            elif k=='space':self.text=(self.text+' ')[:96]
            elif k=='clear':self.text=''
            elif k=='a':self.text=(self.text+keys[self.letter])[:96]
            return
        if p=='Queue':
            if k=='x' or (k=='a' and not self.data):
                self.text=self.query;self.push('Search',[]);return
            if k=='y':self.msg='';self.refresh=0;return
        if not self.data:return
        if k in ('up','down','left','right','lb','rb'):
            self.pos=max(0,min(len(self.data)-1,self.pos+dict(up=-1,down=1,left=-6,right=6,lb=-6,rb=6)[k]))
            return
        if k!='a':return
        row=self.data[self.pos]
        if p=='Queue':
            self.item=row[3];self.hash=row[4];self.push('Transfer',actions,self.item)
        elif p=='Transfer':
            if not self.pos:
                self.work(lambda:self.call('files',self.hash),self.files)
            else:
                self.action=['','pause','resume','reannounce','recheck','remove'][self.pos]
                self.push('Confirm',['Cancel',row],self.item)
        elif p=='Results':
            self.item=row[4];self.magnet=row[5]
            self.work(lambda:self.call('roots'),lambda raw:self.push('Destination',rows(raw)[1:],self.item))
        elif p=='Destination':
            self.root,self.drive=row[1:];self.browse('')
        elif p=='Folder':
            if self.pos:self.browse('/'.join(filter(None,[row[1],row[0]])))
            else:
                self.path=row[1];self.action='add'
                target=self.drive+'/'+self.path
                if len(target)>70:target=target[:24]+'…'+target[-45:]
                self.push('Confirm',['Cancel','Download to '+target],self.item)
        elif p=='Confirm':
            if not self.pos:return self.back()
            args=('add',self.root,self.path,self.magnet) if self.action=='add' else ('manage',self.action,self.hash)
            self.work(lambda:self.call(*args),lambda _:self.home('Submitted. Refreshing the queue…'),True)
    def files(self,raw):
        head,*items=rows(raw)
        self.push('Files',items,'First 240 files' if head[2]=='1' else self.item)
    def draw(self,d):
        b,l=d.box,d.label
        ink,white,mint,clay,dim=d.ink,d.white,d.mint,d.clay,d.dim
        p=self.page
        b(0,0,1280,800,ink)
        l(54,55,'BRUISER   /   DOWNLOADS',18,clay)
        l(54,112,p,43)
        count=len(self.data)
        if p=='Search':badge='LB    ‹    '+cats[self.cat].upper()+'    ›    RB'
        elif p=='Results' and self.searching:badge=f'{count}   /   SEARCHING…'
        elif self.busy:badge='WORKING…'
        else:badge=f'{self.pos+1}   /   {count}' if count else 'OPTIPLEX'
        l(930,102,badge,21,mint,294)
        b(54,134,1172,2,'69534b')
        hint='D-pad   Navigate      LB / RB   Page      A   Select      B   Back'
        status=self.msg
        if p=='Search':
            b(54,162,1172,82,'212824')
            l(75,215,self.text[-60:]+'│',31,white,1125)
            l(55,286,'Steam + X opens the Steam keyboard. Or use the buttons below.',21,dim)
            for i,ch in enumerate(keys):
                x=54+i%10*118;y=316+i//10*81;on=i==self.letter
                b(x,y,110,73,clay if on else '212824')
                l(x+44,y+47,ch.upper(),28,ink if on else white)
            hint='A   Type      R2   Space      X   Erase      L2   Clear      Y   Search      B   Back'
            status=status or 'LB / RB   Change category'
        else:
            if p=='Queue':hint='A   Manage      X   Search      Y   Refresh      LB / RB   Page      B   Back'
            if p=='Results' and self.partial and not self.searching:status=status or 'Incomplete results. Check the host or retry the search.'
            l(54,176,self.sub or ('Transfers' if p=='Queue' else ''),22,dim,1160)
            if not count:
                empty='Loading…' if self.busy or (p=='Results' and self.searching) else {
                  'Queue':'No transfers. Press X to search.','Results':'No matching magnets.',
                  'Destination':'No approved folders.','Files':'No files available.'}.get(p,'')
                l(54,340,'Queue unavailable' if p=='Queue' and self.msg.startswith('Unavailable') else empty,29)
            start=self.pos//6*6
            for i,row in enumerate(self.data[start:start+6],start):
                y=198+78*(i-start);on=i==self.pos
                b(54,y,1172,71,clay if on else '202522')
                title=row;desc=''
                if p=='Queue':
                    title=row[3]
                    eta=int(row[6])
                    desc=f'{row[1]}%     {row[2]}     {size(row[5])}/s     '+('ETA '+str(eta//60)+'m' if 0<=eta<8640000 else '')
                    b(54,y+67,int(float(row[1])*11.72),4,mint if not on else ink)
                elif p=='Results':
                    title=row[4];desc=size(row[1])+'     •     '+row[2]+' seeds'
                    if len(row)>7:desc+='     •     '+row[7]+' peers'
                elif p=='Destination':title=row[2]
                elif p=='Folder':title=('›   ' if i else '✓   ')+row[0]
                elif p=='Files':title=row[4];desc=size(row[1])+'     •     '+row[2]+'%'
                l(76,y+(29 if desc else 44),title,22,ink if on else white,1125)
                if desc:l(76,y+55,desc,17,ink if on else mint)
        l(54,704,status,19,clay,1170)
        b(54,725,1172,1,'49534c')
        l(54,767,hint,21,white,1170)

def run(d,h,r,t,pads,axes,ev,poll):
    if not is_tailnet_target(h):return 'Host unavailable. Press X on the dashboard to refresh.'
    ui=Screen(h,'optiplex')
    dirty=True;typing=False;triggers=set()
    try:
        while True:
            if ui.tick():dirty=True
            if typing!=(ui.page=='Search'):
                typing=not typing
                d.s('StartTextInput' if typing else 'StopTextInput',None)()
            if dirty:
                ui.draw(d);d.present(r,t);dirty=False
            if not poll(ev):
                time.sleep(.016);continue
            raw=ev.raw;kind=struct.unpack_from('I',raw)[0]
            k=d.decode(raw,pads,axes)
            if k=='quit':return 'quit'
            if kind==0x650 and raw[12] in (4,5):
                axis=raw[12];v=struct.unpack_from('h',raw,16)[0]
                if v<6000:triggers.discard(axis)
                if v>19000 and axis not in triggers:
                    triggers.add(axis)
                    if typing:k='space' if axis==5 else 'clear'
            if typing:
                if kind==0x303:
                    text=raw[12:44].split(b'\0')[0].decode('utf8','ignore')
                    ui.text=(ui.text+''.join(ch for ch in text if ch.isprintable()))[:96]
                    dirty=True;continue
                if kind==0x300:
                    code=struct.unpack_from('i',raw,20)[0]
                    if code<128:k={8:'x',13:'y',27:'b'}.get(code)
            if isinstance(k,tuple):
                x,y=k;k=None
                if typing and 54<=x<1226 and 316<=y<640:
                    ui.letter=(y-316)//81*10+(x-54)//118;k='a'
                elif not typing and 54<=x<1226 and 198<=y<666:
                    index=ui.pos//6*6+(y-198)//78
                    if index<len(ui.data):ui.pos=index;k='a'
            if k:
                dirty=True
                if ui.key(k)=='back':return 'Ready to stream'
    finally:
        ui.token+=1
        if typing:d.s('StopTextInput',None)()
