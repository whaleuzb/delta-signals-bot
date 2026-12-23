/* 715: ovozli xabarlar — TP/SL/limit bajarilishi, pozitsiya yopilishi, narx alerti. Server: /api/app/ev (long-poll, notify.py).
   Ilova va kompyuter qobig'i uchun bitta skript; bir nechta oyna ochiq bo'lsa faqat bittasi gapiradi (navigator.locks). */
(function(){
try{if(window.top!==window&&window.top.location.origin===location.origin)return}catch(e){}          // o'zimizning ichki oynalar jim
var M={"filled":[0.1,1.167],"tp":[1.387,1.513],"sl":[3.021,1.466],"closed":[4.607,1.432],"alert":[6.159,1.34],"liq":[7.619,1.785]};
var X={uz:['Order bajarildi','Take profit ishladi','Stop loss ishladi','Pozitsiya yopildi','Narx alerti','Likvidatsiya'],ru:['Ордер исполнен','Сработал Take profit','Сработал Stop loss','Позиция закрыта','Ценовой алерт','Ликвидация'],
 en:['Order filled','Take profit filled','Stop loss filled','Position closed','Price alert','Position liquidated']},K=['filled','tp','sl','closed','alert','liq'];
var ac=null,buf=null,q=[],busy=false,said={},since=0,dead=false,wake=null;
function get(k){try{return localStorage.getItem(k)}catch(e){return null}}
function on(){return get('tc_voice')!=='0'}
function auth(){var t=null;try{t=window.Telegram&&Telegram.WebApp&&Telegram.WebApp.initData||window.tg&&window.tg.initData}catch(e){}if(t)return t;try{return(JSON.parse(get('tc_dsk')||'null')||{}).sid||''}catch(e){return''}}
function lang(){var l=null;try{l=window.S&&S.lang}catch(e){}l=l||get('tc_lang')||'uz';return X[l]?l:'uz'}
function load(){if(!ac){var A=window.AudioContext||window.webkitAudioContext;if(!A)return Promise.reject();ac=new A()}
 return(buf?Promise.resolve(buf):fetch('/voice/ev.mp3').then(function(r){if(!r.ok)throw r.status;return r.arrayBuffer()}).then(function(b){return new Promise(function(ok,no){ac.decodeAudioData(b,ok,no)})}).then(function(b){buf=b;return b}))}
function unlock(){if(!on())return;load().catch(function(){});if(ac&&ac.state!='running')ac.resume().catch(function(){})}      // brauzer ovozga faqat bosishdan keyin ruxsat beradi
['pointerdown','keydown'].forEach(function(e){window.addEventListener(e,unlock,{capture:true,passive:true})});
function next(){if(busy||!q.length)return;var k=q.shift(),m=M[k];busy=true;load().then(function(b){if(ac.state!='running')throw 0;var n=ac.createBufferSource();n.buffer=b;n.connect(ac.destination);n.onended=function(){busy=false;setTimeout(next,120)};n.start(0,m[0],m[1])}).catch(function(){busy=false;q=[]})}
function say(k,force){if(!M[k]||!(force||on()))return;var n=Date.now();if(!force&&n-(said[k]||0)<2500)return;said[k]=n;if(q.length<4)q.push(k);next()}             // bir lahzadagi bir xil hodisalar — bitta ovoz
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function show(e){var t=X[lang()][K.indexOf(e.k)]+' · '+(e.s||'')+(e.x?' · '+e.x:'')+(e.v?'  '+e.v:'');try{(window.toastH||window.toast)('<b>'+esc(t)+'</b>',6000)}catch(q){}}
window.evVoice=function(v){if(v===undefined)return on();try{localStorage.setItem('tc_voice',v?'1':'0')}catch(e){}if(v){load().catch(function(){});ac&&ac.resume();if(wake)wake()}return on()};
window.evTest=function(k){load().then(function(){return ac.resume()}).then(function(){say(k||'filled',1)}).catch(function(){})};
function sleep(ms){return new Promise(function(r){wake=r;setTimeout(r,ms)})}
async function run(){var bad=0;while(!dead){var a=auth();if(!a||!on()){await sleep(a?60000:8000);since=0;continue}
  try{var r=await fetch('/api/app/ev',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initData:a,since:since})});if(r.status==403){await sleep(60000);continue}if(!r.ok)throw r.status;
   var d=await r.json();bad=0;(d.ev||[]).forEach(function(e){show(e);say(e.k)});since=d.now;if((d.ev||[]).length)window.dispatchEvent(new CustomEvent('tc-ev',{detail:d.ev}))}
  catch(e){bad=Math.min(bad+1,5);await sleep(3000*bad*bad)}}}
if(navigator.locks&&navigator.locks.request)navigator.locks.request('tc_ev',run).catch(run);else run();
})();
