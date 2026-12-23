(() => {
  // Jellyfin attaches its own translator on gamepadconnected. Use only one.
  window.addEventListener('gamepadconnected', event => event.stopImmediatePropagation(), true);
  try {
    if (!/^tv(-legacy)?$/.test(localStorage.getItem('layout') || '')) localStorage.setItem('layout','tv');
  } catch {}
  let notice, timer, detected = false;
  function toast(text) {
    if (!document.body) return;
    if (!notice) {
      notice = document.createElement('div');
      notice.style.cssText='position:fixed;left:4%;bottom:6%;background:#171c19;color:#9be4b8;padding:12px 20px;border-left:5px solid #c98268;font:bold 18px sans-serif;z-index:2147483647;pointer-events:none';
    }
    notice.textContent = text;
    document.body.appendChild(notice);
    clearTimeout(timer);
    timer = setTimeout(()=>notice.remove(),2600);
  }
  document.addEventListener('DOMContentLoaded',()=>toast('Bruiser   /   Press the D-pad'),{once:true});
  const names=['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','GamepadA','Escape','MediaPlayPause','Find'];
  const numbers=[38,40,37,39,195,27,10252,0];
  function player() {
    return [...document.querySelectorAll('video')].find(v =>
      !v.ended && (v.currentSrc || v.src || v.readyState) && v.getClientRects().length);
  }
  function atHome() {
    const path=(location.hash.slice(1) || location.pathname).split('?')[0];
    return /(?:^|\/)home(?:\.html)?\/?$/i.test(path) &&
      !player() && !document.fullscreenElement &&
      !document.activeElement?.matches('input,textarea,[contenteditable=true]') &&
      ![...document.querySelectorAll('dialog[open],.dialogContainer .dialog,[role=dialog],.mainDrawer.drawer-open,.actionSheet,.popupMenu,[role=menu]')]
        .some(el=>el.getClientRects().length && getComputedStyle(el).visibility!=='hidden');
  }
  function playback(i,repeat) {
    const v=player();
    if(!v) return;
    if(i===6) {
      if(v.paused) v.play().catch(()=>toast('Use A on Play to resume'));
      else v.pause();
      return;
    }
    if(i>=10) {
      const button=[...document.querySelectorAll(i===10?'.btnPreviousTrack':'.btnNextTrack')]
        .find(b=>!b.disabled && !b.classList.contains('hide') && !b.closest('.page.hide'));
      if(button) button.click();
      else toast(i===10?'No previous item':'No next item');
      return;
    }
    const ranges=v.seekable;
    const start=ranges.length ? ranges.start(0) : 0;
    const end=ranges.length ? ranges.end(ranges.length-1) : v.duration;
    if(!Number.isFinite(end) || end<=start) {
      if(!repeat) toast('Seeking unavailable');
      return;
    }
    try {
      v.currentTime=Math.min(end,Math.max(start,v.currentTime+(i===8?-10:10)));
    } catch { if(!repeat) toast('Seeking unavailable'); }
  }
  function send(i,repeat) {
    if(i===5 && atHome()) return chrome.runtime.sendMessage('back-to-bruiser');
    if(i===6 || i>=8) return playback(i,repeat);
    const el=document.activeElement || document.body;
    if (!el) return;
    const event=new KeyboardEvent('keydown',{bubbles:true,cancelable:true,key:names[i],code:names[i],repeat});
    Object.defineProperty(event,'keyCode',{value:numbers[i]});
    const unhandled=el.dispatchEvent(event);
    if(unhandled && !repeat && i===4 && el!==document.body && document.activeElement===el) el.click();
    el.dispatchEvent(new KeyboardEvent('keyup',{key:names[i],code:names[i],bubbles:true}));
  }
  const held=new Map();
  let closing=false;
  function frame(now) {
    requestAnimationFrame(frame);
    if (!document.hasFocus() || document.hidden) {held.clear(); return;}
    const active=new Set();
    for (const pad of navigator.getGamepads()) {
      if (!pad || !pad.connected) continue;
      const down=i=>pad.buttons[i]?.pressed;
      if (down(8) && down(9)) {
        if (!closing) chrome.runtime.sendMessage('back-to-bruiser');
        closing=true;return;
      }
      const x=pad.axes[0]||0,y=pad.axes[1]||0;
      [12,13,14,15,0,1,2,3].forEach((btn,i)=>{if(down(btn))active.add(i)});
      [6,7,4,5].forEach((btn,i)=>{
        if(down(btn) || (i<2 && pad.buttons[btn]?.value>.55)) active.add(8+i);
      });
      if (Math.max(Math.abs(x),Math.abs(y))>.60)
        active.add(Math.abs(x)>Math.abs(y)?(x<0?2:3):(y<0?0:1));
    }
    closing=false;
    if (active.size && !detected && document.body) {
      detected=true;
      toast('X  Play / Pause     L2 R2  Seek     L1 R1  Prev / Next');
    }
    for(const k of held.keys())if(!active.has(k))held.delete(k);
    for(const k of active) {
      const repeat=held.has(k);
      const seek=k===8 || k===9;
      if(repeat && ((k>=4 && !seek) || now<held.get(k)))continue;
      held.set(k,now+(seek?(repeat?350:550):(repeat?140:400)));
      send(k,repeat);
    }
  }
  requestAnimationFrame(frame);
})();
