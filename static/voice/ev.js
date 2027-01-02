/* 715: ovozli xabarlar — TP/SL/limit bajarilishi, pozitsiya yopilishi, narx alerti. Server: /api/app/ev (long-poll, notify.py).
   Ilova va kompyuter qobig'i uchun bitta skript; bir nechta oyna ochiq bo'lsa faqat bittasi gapiradi (navigator.locks). */
(function(){
try{if(window.top!==window&&window.top.location.origin===location.origin)return}catch(e){}          // o'zimizning ichki oynalar jim
var M={"uz-m":{"filled":[0.1,1.54],"tp":[1.76,1.68],"sl":[3.56,1.6],"closed":[5.28,1.51],"alert":[6.91,2.06],"liq":[9.09,2.16]},"uz-f":{"filled":[0.1,1.58],"tp":[1.8,1.76],"sl":[3.68,1.64],"closed":[5.44,1.59],"alert":[7.15,2.04],"liq":[9.31,2.2]},"en-m":{"filled":[0.1,1.44],"tp":[1.66,1.86],"sl":[3.64,1.6],"closed":[5.36,1.63],"alert":[7.11,1.36],"liq":[8.59,1.92]},"en-f":{"filled":[0.1,1.5],"tp":[1.72,1.84],"sl":[3.68,1.76],"closed":[5.56,1.59],"alert":[7.27,1.32],"liq":[8.71,1.86]},"en-1":{"filled":[0.1,1.654],"tp":[1.874,2.043],"sl":[4.037,1.91],"closed":[6.067,1.876],"alert":[8.063,1.827],"liq":[10.009,2.379]},"en-2":{"filled":[0.1,1.654],"tp":[1.874,2.085],"sl":[4.079,1.974],"closed":[6.173,1.876],"alert":[8.169,1.869],"liq":[10.159,2.315]},"en-3":{"filled":[0.1,1.782],"tp":[2.002,2.192],"sl":[4.314,2.059],"closed":[6.493,2.047],"alert":[8.66,1.976],"liq":[10.756,2.443]},"en-4":{"filled":[0.1,1.441],"tp":[1.661,1.957],"sl":[3.738,1.761],"closed":[5.619,1.748],"alert":[7.487,1.656],"liq":[9.263,2.208]},"en-5":{"filled":[0.1,1.167],"tp":[1.387,1.513],"sl":[3.021,1.466],"closed":[4.607,1.432],"alert":[6.159,1.34],"liq":[7.619,1.785]},"en-6":{"filled":[0.1,1.359],"tp":[1.579,1.748],"sl":[3.447,1.658],"closed":[5.225,1.475],"alert":[6.82,1.489],"liq":[8.429,1.977]}};      // to'plam (til-ovoz) -> hodisa -> [boshlanish, uzunlik]
var X={uz:['Order bajarildi','Take profit ishladi','Stop loss ishladi','Pozitsiya yopildi','Narx alerti','Likvidatsiya'],ru:['Ордер исполнен','Сработал Take profit','Сработал Stop loss','Позиция закрыта','Ценовой алерт','Ликвидация'],
 en:['Order filled','Take profit filled','Stop loss filled','Position closed','Price alert','Position liquidated']},K=['filled','tp','sl','closed','alert','liq'];
var ac=null,B={},q=[],busy=false,said={},since=0,dead=false,wake=null;
function get(k){try{return localStorage.getItem(k)}catch(e){return null}}
function on(){return get('tc_voice')!=='0'}
function auth(){var t=null;try{t=window.Telegram&&Telegram.WebApp&&Telegram.WebApp.initData||window.tg&&window.tg.initData}catch(e){}if(t)return t;try{return(JSON.parse(get('tc_dsk')||'null')||{}).sid||''}catch(e){return''}}
function lang(){var l=null;try{l=window.S&&S.lang}catch(e){}l=l||get('tc_lang')||'uz';return X[l]?l:'uz'}
var V={'uz-m':0,'uz-f':'Dilzoda ♀','en-m':0,'en-f':'Mia ♀','en-1':'Luna ♀','en-2':'Sky ♀','en-3':'Emma ♀','en-4':'Bella ♀','en-5':'Nora ♀','en-6':'Michael ♂'};      // 0 — asosiy ovoz (egasiniki)
function pack(){var p=get('tc_voice_p');return M[p]?p:lang()=='uz'?'uz-m':'en-m'}      // standart: doim egasining ovozi, tili ilova tilidan
function load(){var p=pack();if(!ac){var A=window.AudioContext||window.webkitAudioContext;if(!A)return Promise.reject();ac=new A()}
 return(B[p]?Promise.resolve(B[p]):fetch('/voice/ev-'+p+'.mp3').then(function(r){if(!r.ok)throw r.status;return r.arrayBuffer()}).then(function(b){return new Promise(function(ok,no){ac.decodeAudioData(b,ok,no)})}).then(function(b){B[p]=b;return b}))}
function unlock(){if(!on())return;load().catch(function(){});if(ac&&ac.state!='running')ac.resume().catch(function(){})}      // brauzer ovozga faqat bosishdan keyin ruxsat beradi
['pointerdown','keydown'].forEach(function(e){window.addEventListener(e,unlock,{capture:true,passive:true})});
function next(){if(busy||!q.length)return;var k=q.shift(),m=M[pack()][k];busy=true;load().then(function(b){if(ac.state!='running')throw 0;var n=ac.createBufferSource();n.buffer=b;n.connect(ac.destination);n.onended=function(){busy=false;setTimeout(next,120)};n.start(0,m[0],m[1])}).catch(function(){busy=false;q=[]})}
function say(k,force){if(K.indexOf(k)<0||!(force||on()))return;var n=Date.now();if(!force&&n-(said[k]||0)<2500)return;said[k]=n;if(q.length<4)q.push(k);next()}             // bir lahzadagi bir xil hodisalar — bitta ovoz
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function show(e){var t=X[lang()][K.indexOf(e.k)]+' · '+(e.s||'')+(e.x?' · '+e.x:'')+(e.v?'  '+e.v:'');try{(window.toastH||window.toast)('<b>'+esc(t)+'</b>',6000)}catch(q){}}
window.evVoice=function(v){if(v===undefined)return on();try{localStorage.setItem('tc_voice',v?'1':'0')}catch(e){}if(v){load().catch(function(){});ac&&ac.resume();if(wake)wake()}return on()};
window.evPack=function(p){if(p){try{localStorage.setItem('tc_voice_p',p)}catch(e){}window.evTest()}return pack()};
window.evPacks=function(l){return Object.keys(V).filter(function(k){return k.slice(0,2)==l}).map(function(k){return[k,V[k]||{uz:'Asosiy ♂',ru:'Основной ♂',en:'Main ♂'}[lang()]]})};
window.evTest=function(k){load().then(function(){return ac.resume()}).then(function(){say(k||'filled',1)}).catch(function(){})};
function sleep(ms){return new Promise(function(r){wake=r;setTimeout(r,ms)})}
async function run(){var bad=0;while(!dead){var a=auth();if(!a||!on()){await sleep(a?60000:8000);since=0;continue}
  try{var r=await fetch('/api/app/ev',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initData:a,since:since})});if(r.status==403){await sleep(60000);continue}if(!r.ok)throw r.status;
   var d=await r.json();bad=0;(d.ev||[]).forEach(function(e){show(e);say(e.k)});since=d.now;if((d.ev||[]).length)window.dispatchEvent(new CustomEvent('tc-ev',{detail:d.ev}))}
  catch(e){bad=Math.min(bad+1,5);await sleep(3000*bad*bad)}}}
// 731: ommaviy xabar (botdagi bilan bir xil) — ochiq ilovada karta. Yopilsa serverga yoziladi: boshqa qurilmada qayta chiqmaydi
function busyUi(){return document.hidden||window.S&&S.yrs||['tcmsg','adm','yrv','prow','ibm','ssm','ppm'].some(function(i){return document.getElementById(i)})}
function msgs(seen){var a=auth();if(!a||!seen&&busyUi())return;
 fetch('/api/app/msgs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initData:a,lang:lang(),seen:seen||0})}).then(function(r){return r.ok?r.json():{}}).then(function(d){if(d.m&&!busyUi())card(d.m)}).catch(function(){})}
function card(m){var o=document.createElement('div'),https=/^https:\/\//.test(m.u||''),x={uz:['Yopish','Ochish'],ru:['Закрыть','Открыть'],en:['Close','Open']}[lang()];o.id='tcmsg';o.setAttribute('role','dialog');
 o.innerHTML='<style>#tcmsg{position:fixed;z-index:2147482000;right:16px;bottom:16px;width:360px;max-width:calc(100vw - 24px);max-height:calc(100vh - 110px);display:flex;flex-direction:column;overflow:hidden;border-radius:18px;background:#15171b;border:1px solid rgba(255,255,255,.14);color:#f5f5f2;font:400 14px/1.45 Inter,system-ui,sans-serif;box-shadow:0 14px 44px rgba(0,0,0,.55);animation:tcm .3s ease-out}@keyframes tcm{from{opacity:0;transform:translateY(16px)}}#tcmsg img{display:block;width:100%;max-height:200px;object-fit:cover;flex:none}#tcmsg .tx{padding:14px 16px 4px;white-space:pre-line;overflow:auto;overflow-wrap:anywhere;min-height:0;max-height:34vh}#tcmsg .bt{display:flex;gap:8px;padding:12px 16px 16px;flex:none}#tcmsg button{flex:1;min-height:44px;border:0;border-radius:12px;font:700 14px Inter,system-ui,sans-serif;cursor:pointer;background:rgba(255,255,255,.1);color:#f5f5f2}#tcmsg .go{background:#e8ecdf;color:#0b0b0c}@media(max-width:600px){#tcmsg{left:12px;right:12px;width:auto;bottom:calc(92px + env(safe-area-inset-bottom,0px));max-height:calc(100vh - 190px)}}@media(prefers-reduced-motion:reduce){#tcmsg{animation:none}}</style><img alt=""><div class="tx"></div><div class="bt"><button class="no"></button><button class="go"></button></div>';
 var q=function(s){return o.querySelector(s)},end=function(){o.remove();msgs(m.id)};if(m.img)q('img').src=m.img;else q('img').remove();q('.tx').textContent=m.t;q('.no').textContent=x[0];q('.no').onclick=end;
 if(https){q('.go').textContent=m.b||x[1];q('.go').onclick=function(){end();var f=window.extOpen||window.openLink;try{if(f){f(m.u);return}}catch(e){}window.open(m.u,'_blank')}}else q('.go').remove();
 document.body.appendChild(o)}
var t1=setInterval(function(){if(auth()&&!busyUi()){clearInterval(t1);msgs()}},7000);setInterval(function(){msgs()},300000);
if(navigator.locks&&navigator.locks.request)navigator.locks.request('tc_ev',run).catch(run);else run();
})();
