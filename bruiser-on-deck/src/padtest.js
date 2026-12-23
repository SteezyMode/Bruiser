const assert=require('assert');
let frame,events=[],exit=false;
global.window={addEventListener(){}};
global.localStorage={getItem(){return 'tv'},setItem(){}};
global.requestAnimationFrame=f=>frame=f;
global.document={hasFocus:()=>true,addEventListener(){},body:{appendChild(){},dispatchEvent(e){if(e.type==='keydown')events.push(e.code);return false}},createElement(){return {style:{},remove(){}}}};
global.chrome={runtime:{sendMessage(){exit=true}}};
global.KeyboardEvent=class{constructor(type,x){Object.assign(this,{type},x)}};
let pad={connected:true,axes:[0,0],buttons:[]};
Object.defineProperty(global,'navigator',{value:{getGamepads:()=>[pad]}});
global.location={hash:"#/details"};let vid=[],dlg=[],clicked=[];document.querySelectorAll=q=>q==="video"?vid:q.startsWith(".btn")?[{disabled:false,classList:{contains:()=>false},closest:()=>null,click:()=>clicked.push(q)}]:dlg;global.getComputedStyle=()=>({visibility:"visible"});
require('./pad/buttons.js');
function press(t,...b){pad.buttons=[];for(let i of b)pad.buttons[i]={pressed:true};frame(t)}
press(0,13);press(70,13);press(450,13);press(460,0);press(1000,0);press(1100,1);press(1200,8,9);
assert.deepStrictEqual(events,['ArrowDown','ArrowDown','GamepadA','Escape']);assert(exit);exit=false;
let v={readyState:4,paused:false,play(){this.paused=false;return Promise.resolve()},pause(){this.paused=true},currentTime:7,duration:60,seekable:{length:0},getClientRects:()=>[1]};
vid=[v];press(1300,2);assert(v.paused);press(1400);press(1500,2);assert(!v.paused);
press(1600,6);assert.equal(v.currentTime,0);press(1700,7);press(2000,7);assert.equal(v.currentTime,10);press(2300,7);assert.equal(v.currentTime,20);
press(2400,4);press(3100,4);press(3200,5);assert.deepStrictEqual(clicked,['.btnPreviousTrack','.btnNextTrack']);
location.hash='#!/home.html';press(3300,1);assert(!exit);vid=[];dlg=[v];press(3400);press(3500,1);assert(!exit);dlg=[];press(3600);press(3700,1);assert(exit); console.log('PASS');process.exit(0)
