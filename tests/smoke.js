// 640: ilova smoke testlari (brauzer, server javoblari soxta) — node tests/smoke.js <sahifa.html>
// Tekshiradi: sahifa xatosiz ochiladi; grafik manbasi sarlavhada; birja tanlanganda so'rov o'sha birjaga;
// kuzatuv ro'yxati narxi kalit bo'yicha (boshqa birja narxi qo'yilmaydi); pozitsiya chiziqlari faqat mos grafikda
// va narx farqi ≤2%; keshga manbasiz shamlar yozilmaydi; order flow boshqa birjada «na»; kompyuter versiyasi ochiladi.
const {chromium, devices} = require('playwright');
const fs = require('fs'), path = require('path');
const ROOT = path.join(__dirname, '..');
const PAGE = fs.readFileSync(process.argv[2], 'utf8');
const LWC = fs.readFileSync(path.join(ROOT, 'static/vendor/lightweight-charts/lightweight-charts-4.2.3.js'));
const DESK = fs.readFileSync(process.argv[2] + '.desk.html', 'utf8');
// 693: yangilanish xabari skripti webapp.py dagi UPD_JS dan
const UPD = (/UPD_JS = r"""([\s\S]*?)"""/.exec(fs.readFileSync(path.join(ROOT, 'webapp.py'), 'utf8')) || [])[1] || '';
let FAIL = 0;
const check = (n, c) => { console.log((c ? '  ok   ' : '  XATO ') + n); if (!c) FAIL++; };

function candles(d) {
  if (d.sym == 'USDTD' && d.ex != 'ix') return {c: [], src: null};   // 652: bunday kripto juftlik yo'q — sham kelmaydi (prod'dagidek)
  if (d.sym == 'GOLDXAUT') return {c: [], src: null, inc: !!d.live};   // 665: hech bir manbada yo'q juftlik
  const t0 = Date.now() - 50 * 3600e3, C = [];
  const b = d.mk ? 0.07 : d.ex == 'mx' ? 0.0702 : 0.0701;
  for (let i = 0; i < 50; i++) C.push([Math.floor(t0 / 3600e3) * 3600e3 + i * 3600e3, b, b * 1.01, b * 0.99, b * 1.001, 1]);
  const src = d.ex == 'ix' ? 'idx' : d.mk == 'fut' && d.ex == 'bn' ? 'x:bn:p' : d.ex == 'mx' ? 'exchange' : d.ex == 'by' ? 'x:by:s' : 'binance';
  return {c: C, src};
}

async function route(ctx, R) {
  await ctx.route('**/*', r => {
    const u = new URL(r.request().url());
    const J = o => r.fulfill({body: JSON.stringify(o), contentType: 'application/json'});
    if (u.pathname == '/app') return r.fulfill({body: PAGE, contentType: 'text/html'});
    if (u.pathname == '/desk') return r.fulfill({body: DESK, contentType: 'text/html'});
    if (u.pathname == '/upd.js') return r.fulfill({body: UPD, contentType: 'application/javascript'});
    if (u.pathname == '/lwc.js') return r.fulfill({body: LWC, contentType: 'application/javascript'});
    if (u.pathname.startsWith('/api/app/')) {
      let d = {}; try { d = JSON.parse(r.request().postData() || '{}') } catch (e) {}
      const op = u.pathname.slice(9); R.push([op, d]);
      if (op == 'dfcandles') return J(ctx.noC ? {c: []} : candles(d));
      if (op == 'tickers') { const k = {}; (d.keys || []).forEach(x => { if (x == 'CC.P@bn') k[x] = [0.0695, 1.2]; if (x == 'BTC') k[x] = [90100, 1.1] });
        return J({t: {CC: [0.0561, -3], BTC: [90000, 1]}, k, src: {BTC: 'bn'}}) }
      if (op == 'ver') return J({d: {v: '0.1.6', u: 'http://x.test/a.exe', mac: ''}, a: {v: '0.1.6', u: 'http://x.test/a.apk'}});
      if (op == 'footprint') return J({c: [], err: 'na'});
      if (op == 'ppl') { if (d.t2 - d.t1 > 500 * 3600e3) return J({err: 'big', n: 1240000, max: 31});   // 722
        if (!ctx.ppn) { ctx.ppn = 1; return J({err: 'part', n: 43}) }
        const n = d.n || 24, lo = .063, B = []; for (let i = 0; i < n; i++) { const z = Math.round(4000 * Math.exp(-((i - n * .6) ** 2) / n)) + 37 + i; B.push([z, Math.round(z * .8) + 3, z * 2, z * 1.6]) } return J({lo, st: .009 / n, B, n: 1}) }
      if (op == 'me') return J({ws: [], pro: {on: true}, lang: 'uz', bot: 'x'});
      if (op == 'pro') return J(d.op ? {ok: false} : {on: false, plans: [{code: 'm1', name: '1 oy', days: 30, usd: 10, stars: 700},
        {code: 'y1', name: '1 yil', days: 365, usd: 80, stars: 5600}], usdt: ['TRC20', 'BEP20']});
      return J({});
    }
    if (u.hostname == 'x.test') return r.fulfill({body: '', contentType: 'text/plain'});
    return r.abort();
  });
}

const TG = () => { window.Telegram = {WebApp: {initData: 'user=%7B%22id%22%3A5%7D&hash=x', initDataUnsafe: {user: {id: 5}}, version: '8.0',
  isVersionAtLeast: () => true, ready() {}, expand() {}, onEvent() {}, offEvent() {}, HapticFeedback: {impactOccurred() {}, notificationOccurred() {}, selectionChanged() {}},
  BackButton: {hide() {}, show() {}, onClick() {}, offClick() {}}, safeAreaInset: {top: 0, bottom: 0}, contentSafeAreaInset: {top: 0, bottom: 0}}} };

(async () => {
  const b = await chromium.launch();
  // ── mobil
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(2000);
    check('mobil: sahifa xatosiz ochildi', errs.length == 0);
    await p.evaluate(() => chTerm('CC')); await p.waitForTimeout(1500);
    check('grafik: shamlar va manba keldi', await p.evaluate(() => !!(S.page.c && S.page.c.length && S.page.src)));
    check('grafik: sarlavhada manba (BINANCE · SPOT)', await p.evaluate(() => srcLbl(S.page)) == 'BINANCE · SPOT');
    await p.evaluate(() => { BP.ex = 'binance'; window.bpOn = () => true;
      window.cexAcc = () => ({pos: [{sym: 'CCUSDT', side: 'long', qty: 5683, entry: 0.07182, mark: 0.0699, liq: 0.0642, lev: 20}]}); wlGo('CC', 'fut', 'bn') });
    await p.waitForTimeout(1500);
    const last = R.filter(x => x[0] == 'dfcandles').pop()[1];
    check('birja tanlandi: so\'rov aynan Binance perp (mk=fut, ex=bn)', last.mk == 'fut' && last.ex == 'bn');
    check('pozitsiya chiziqlari: mos grafik va narx ≤2% — chiziladi', await p.evaluate(() => !!chCxL(S.page)));
    // 679: kirish chizig'idagi P&L yorlig'i grafikning jonli narxidan (server upnl eskirgan/yo'q bo'lsa ham)
    const pl = await p.evaluate(() => { lwLines(true); var e = (LW.L || []).filter(l => l.k == 'entry')[0], a = e ? e.lb : '';
      var g = S.page, c = g.c[g.c.length - 1]; g.c[g.c.length - 1] = [c[0], c[1], c[2], c[3], 0.0705, c[5]]; lwLines(true);
      var e2 = (LW.L || []).filter(l => l.k == 'entry')[0]; return [a, e2 ? e2.lb : ''] });
    // 680: sham ichidagi hodisa (pufakcha) — o'z shami ustida, keyingi sham tomon surilmaydi
    const bx = await p.evaluate(() => { var R = LW.rt, i = R.length - 6, s = drSec(), t = R[i] + s * 0.95;
      var xb = typeof drBarX == 'function' ? drBarX(t) : null; return [xb, drX(R[i]), drX(R[i + 1])] });
    check(`pufakcha: o'z shami ustida (${bx.map(v => v == null ? '-' : Math.round(v)).join(', ')})`, bx[0] != null && Math.abs(bx[0] - bx[1]) < 0.5 && Math.abs(bx[0] - bx[2]) > 1);
    // 681: TF almashganda (shamlar hali yuklanmagan) eski TF pufakcha/footprint/delta ma'lumoti darhol tozalanadi
    const tfc = await p.evaluate(() => { var g = S.page; bubNeed({}); fpNeed(); dcNeed(); LW.bbD = {b: [[1, 1, 1, .5]]}; LW.fpD = {c: []}; LW.dbD = {c: []};
      var o = g.tf, oc = g.c, n = o == '4h' ? '1h' : '4h'; g.tf = n; g.c = null; bubNeed({}); fpNeed(); dcNeed(); var r = [LW.bbD, LW.fpD, LW.dbD].map(v => v === null); g.tf = o; g.c = oc; return r });
    check(`TF almashganda eski pufakcha/footprint/delta qolmaydi (${tfc.join(',')})`, tfc.every(Boolean));
    // 703: TF almashganda heatmap/likvidatsiya/avto tahlil/aysberg qatlamlari ham darhol tozalanadi (yangi TF'da qatlam yo'q bo'lsa ham)
    const tf3 = await p.evaluate(() => { var g = S.page, o = g.tf, oc = g.c, ot = g.ctf; LW.hmD = {a: 1}; LW.lqD = {a: 1}; LW.oaD = {a: 1}; LW.of = {ice: [1]}; LW.ofK = {ice: 'x'};
      termTf(o == '4h' ? '1h' : '4h'); var r = [LW.hmD, LW.lqD, LW.oaD, LW.fpD, LW.bbD, LW.dbD].every(v => v === null) && !Object.keys(LW.of).length && !Object.keys(LW.ofK).length;
      termTf(o); g.c = oc; g.ctf = ot; lwData(g); return r });
    check('703: TF almashganda barcha TF qatlamlari tozalanadi', tf3);
    check(`pozitsiya yorlig'i: P&L jonli narxdan (${pl.join(' → ')})`, pl[0] != pl[1] && /-?9\.9|−9\.9|9\.9/.test(pl[0]) && /7\.50/.test(pl[1]));
    // 682: pastki panel yopiq — birjada yopilgan pozitsiya chizig'i hisob yangilanishida (15 s) yo'qoladi
    const cl = await p.evaluate(async () => { var P0 = {sym: 'CCUSDT', side: 'long', qty: 5683, entry: 0.07182, mark: 0.0699, liq: 0.0642, lev: 20};
      window.cexAcc = ex => ((S.cex || {}).acc || []).filter(x => x.ex == ex)[0] || null; S.cex = {acc: [{ex: 'binance', pos: [P0]}]}; BP.open = 0; S.cexL = 0;
      lwLines(true); var a = (LW.L || []).some(l => l.k == 'entry'); var o = window.api;
      window.api = (q, b) => q == 'cex' ? Promise.resolve({acc: [{ex: 'binance', pos: []}]}) : o(q, b);
      var st = typeof cxLinePoll == 'function' ? cxLinePoll() : false; await new Promise(r => setTimeout(r, 300)); window.api = o; var b = (LW.L || []).some(l => l.k == 'entry'); return [a, st, b] });
    check(`pozitsiya yopildi (panel yopiq): chiziq yo'qoladi (${cl.join(',')})`, cl[0] === true && cl[1] === true && cl[2] === false);
    await p.evaluate(() => { window.cexAcc = () => ({pos: [{sym: 'CCUSDT', side: 'long', qty: 5683, entry: 0.07182, mark: 0.08, lev: 20}]}) });
    check('pozitsiya chiziqlari: narx 12% farq — chizilmaydi', !(await p.evaluate(() => !!chCxL(S.page))));
    await p.evaluate(() => wlGo('CC', null, 'mx')); await p.waitForTimeout(1200);
    check('pozitsiya chiziqlari: boshqa birja (MEXC) grafigida chizilmaydi', !(await p.evaluate(() => !!chCxL(S.page))));
    await p.evaluate(() => { var o = wlAll(); o.L[o.n] = ['BTC', 'CC.P@bn', 'CC.P@by']; wlPut(o); LW.wl = 1; LW.fs = 1; wlPoll() });
    await p.waitForTimeout(800);
    const px = await p.evaluate(() => ['BTC', 'CC.P@bn', 'CC.P@by'].map(k => wlPx(k, LW.wlp, LW.wlpk)));
    check('kuzatuv ro\'yxati: «CC.P@bn» — o\'z birjasi narxi', px[1] && px[1][0] == 0.0695);
    check('kuzatuv ro\'yxati: «CC.P@by» narxi yo\'q — boshqa birja narxi QO\'YILMAYDI', px[2] === null);
    check('kuzatuv ro\'yxati: eski «BTC» — grafik bilan bir manba (server qoidasi)', px[0] && px[0][0] == 90100);
    check('kuzatuv ro\'yxati: SPX@ix — MEXC nomdosh tanga narxi qo\'yilmaydi', await p.evaluate(() => wlPx('SPX@ix', {SPX: [1.05, 3]}, {}) === null));
    check('kesh: manbasiz/buzilgan shamlar yaroqsiz', await p.evaluate(() => !cOk([]) && !cOk([[2, 1, 1, 1, 1], [1, 1, 1, 1, 1]]) && cOk([[1, 1, 1, 1, 1], [2, 1, 1, 1, 1]])));
    check('order flow: boshqa birja grafigida «na» — ma\'lumot tozalanadi', await p.evaluate(() => { LW.fpD = {c: [1]}; return ofSrcNa({err: 'na'}, 'fp') && LW.fpD === null }));
    // 647: Watchlist sahifasidan indeks (USDTD@ix) bosilganda — indeks grafigi (kripto «USDTDUSDT» emas)
    await p.evaluate(() => { var o = wlAll(); o.L[o.n] = ['USDTD@ix', 'BTC']; wlPut(o); lwFs && LW.fs && lwFs(false); S.page = null; wlPage() });
    await p.waitForTimeout(400); const n0 = R.length; await p.evaluate(() => { LW.g = null; wpGo('USDTD@ix') }); await p.waitForTimeout(2500);
    check('Watchlist → USDT.D: indeks sifatida ochiladi (ex=ix), grafik chizilmagan holatda ham', await p.evaluate(() => S.page && S.page.view == 'USDTD' && S.page.ex == 'ix' && S.page.src == 'idx' && S.page.c && S.page.c.length > 0));
    check('Watchlist → USDT.D: oxirgi so\'rovlar indeks uchun (kripto USDTD emas)', R.slice(n0).filter(x => x[0] == 'dfcandles').slice(-2).every(x => x[1].ex == 'ix'));
    // 648: savdo sahifasi — Spot: orderlar+aktivlar (futures pozitsiyasi yo'q); Futures: pozitsiyalar birinchi
    const tvr = await p.evaluate(() => { var out = {}; var w = {ex: 'binance', type: 'cex', acc: {ex: 'binance', pos: [{sym: 'CCUSDT', side: 'long', qty: 5683, entry: 0.07182, mark: 0.069, upnl: -16, lev: 20}], assets: [], trade: {spot: 1, fut: 1}}};
      var cur0 = window.cur; window.cur = () => w; S.tv = {ex: 'binance', sym: 'BTCUSDT', mkt: 'spot', side: 'buy', type: 'limit', tab: 'pos', price: '', amt: '', total: ''};
      ['spot', 'fut'].forEach(function (m) { S.tv.mkt = m; var d = document.createElement('div'); tvView(d, w);
        out[m] = [...d.querySelectorAll('a')].filter(a => (a.getAttribute('onclick') || '').indexOf("tvSet('tab'") == 0).map(a => a.textContent.replace(/ \(.*/, '')).join('|') + '/' + S.tv.tab });
      window.cur = cur0; S.tv = null; return out });
    check('savdo: Spot — futures pozitsiyasi ko\'rinmaydi', tvr.spot == 'Ochiq orderlar|Aktivlar/orders');
    check('savdo: Futures — pozitsiyalar birinchi ochiladi', tvr.fut == 'Pozitsiyalar|Ochiq orderlar/pos');
    // 651: aksiya logotipi — /stkx rasm, topilmasa harfli belgi (buzilgan rasm emas)
    const sk = await p.evaluate(async () => { var d = document.createElement('div'); d.innerHTML = stkIc('NOLOGO', 30); document.body.appendChild(d);
      await new Promise(z => setTimeout(z, 600)); var r = [stkIc('AAPL', 30).indexOf('/stkx/AAPL') > 0, !d.querySelector('img') && !!d.querySelector('span')]; d.remove(); return r });
    check('aksiya logotipi: /stkx manzili, topilmasa harfli belgi', sk[0] && sk[1]);
    // 655: birja pozitsiyasi sahifasida (g.cx) indeks tanlansa — alohida indeks grafigi (Binance futures «USDTDUSDT» emas)
    const cxr = await p.evaluate(async () => { var calls = []; var cs0 = window.cxSym; window.cxSym = function (x) { calls.push(x) };
      S.page = {id: 'term', cx: {ex: 'binance', sym: 'BTCUSDT', mkt: 'fut'}, tf: '1h', c: null, adds: [], chi: {symbol: 'BTCUSDT'}}; LW.g = S.page;
      wlGo('USDTD', null, 'ix'); await new Promise(z => setTimeout(z, 1500)); var a = [!S.page.cx && S.page.view == 'USDTD' && S.page.ex == 'ix', calls.slice()];
      S.page = {id: 'term', cx: {ex: 'binance', sym: 'BTCUSDT', mkt: 'fut'}, tf: '1h', c: null, adds: [], chi: {symbol: 'BTCUSDT'}}; LW.g = S.page;
      wlGo('ETH', 'fut', 'bn'); a.push(calls.slice()); window.cxSym = cs0; return a });
    check('Binance pozitsiyasi ichida USDT.D → indeks grafigi (cxSym chaqirilmaydi)', cxr[0] && cxr[1].length == 0);
    check('Binance pozitsiyasi ichida ETH.P@bn → o\'sha sahifada ETHUSDT', JSON.stringify(cxr[2]) == '["ETHUSDT"]');
    check('mobil: amallar davomida JS xatosi yo\'q', errs.length == 0);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | '));
    await ctx.close();
  }
  // ── 646: birinchi ekran — botdan odatdagidek, bosh ekran / brauzerdan Watchlist
  for (const [nm, url, tgOn, want] of [['botdan oddiy ochilganda — odatdagidek (Watchlist emas)', 'http://x.test/app', true, false],
                                        ['Telegram bosh ekran yorlig\'idan (to\'liq ekran) — Watchlist', 'http://x.test/app#tgWebAppFullscreen=1', true, true],
                                        ['brauzer / PWA (desk=1, telefon) — Watchlist', 'http://x.test/app?desk=1&m=1', false, true],
                                        ['brauzer, havolada tab bor — o\'sha tab (Watchlist emas)', 'http://x.test/app?desk=1&m=1&tab=top', false, false]]) {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); if (tgOn) await ctx.addInitScript(TG); await route(ctx, R);
    if (!tgOn) await ctx.addInitScript(() => { try { localStorage.setItem('tc_dsk', JSON.stringify({sid: 'test', user: {id: 5, first_name: 'T'}})) } catch (e) {} });
    await p.goto(url); await p.waitForTimeout(2200);
    const pg = await p.evaluate(() => S.page && S.page.id || null);
    check('birinchi ekran: ' + nm, (pg == 'wl') === want && errs.length == 0);
    if (errs.length) console.log('   ', errs.slice(0, 2).join(' | '));
    await ctx.close();
  }
  // ── 654: brauzer (web) kirish — kod oldindan olinadi, bosilganda Telegram darhol ochiladi, sahifa joyida qolib kutadi
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await route(ctx, R); let polls = 0, opened = null;
    await ctx.route('**/api/app/desk', r => { const d = JSON.parse(r.request().postData() || '{}');
      if (d.op == 'start') return r.fulfill({body: JSON.stringify({tok: 'T'.repeat(24), code: '1234', url: 'https://t.me/x_bot?start=desk_' + 'T'.repeat(24)}), contentType: 'application/json'});
      if (d.op == 'poll') { polls++; return r.fulfill({body: JSON.stringify(polls >= 2 ? {ok: true, sid: 'desk.5.1.x', user: {id: 5}} : {ok: false}), contentType: 'application/json'}) }
      return r.fulfill({body: '{}', contentType: 'application/json'}) });
    ctx.on('page', np => { opened = np.url() || 'yangi oyna'; np.close().catch(() => {}) });
    await p.goto('http://x.test/app?desk=1'); await p.waitForTimeout(1500);
    const start0 = R.length; await p.click('#dskb'); await p.waitForTimeout(5000);
    let stored = null; try { stored = await p.evaluate(() => localStorage.getItem('tc_dsk')) } catch (e) {}
    check('web kirish: Telegram yangi oynada ochiladi, sahifa joyida qolib kutadi va kirish tugaydi', !!opened && polls >= 2 && !!stored && errs.length == 0);
    await ctx.close();
  }
  // 683: Google orqali kirish — tugma faqat server Google havolasini bersa; bosilganda Google ochiladi, o'sha kod bilan kirish tugaydi
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await route(ctx, R); let polls = 0, opened = null;
    const G = 'https://accounts.google.com/o/oauth2/v2/auth?state=t.' + 'T'.repeat(24);
    await ctx.route('**/api/app/desk', r => { const d = JSON.parse(r.request().postData() || '{}');
      if (d.op == 'start') return r.fulfill({body: JSON.stringify({tok: 'T'.repeat(24), code: '1234', url: 'https://t.me/x_bot?start=desk_x', g: G}), contentType: 'application/json'});
      if (d.op == 'poll') { polls++; return r.fulfill({body: JSON.stringify(polls >= 2 ? {ok: true, sid: 'desk.8000000000000001.1.x', user: {id: 8000000000000001, first_name: 'Ali'}} : {ok: false}), contentType: 'application/json'}) }
      return r.fulfill({body: '{}', contentType: 'application/json'}) });
    ctx.on('request', rq => { if (rq.url().indexOf('accounts.google.com') >= 0) opened = rq.url() });
    await p.goto('http://x.test/app?desk=1'); await p.waitForTimeout(1500);
    const vis = await p.evaluate(() => { var g = document.getElementById('dskg'); return !!g && !g.hidden && /Google/.test(g.textContent) });
    await p.click('#dskg'); await p.waitForTimeout(5000);
    let stored = null; try { stored = await p.evaluate(() => localStorage.getItem('tc_dsk')) } catch (e) {}
    const gt = await p.evaluate(() => { history.replaceState(null, '', '/app?desk=1&gt=1'); var a = gtOn(); history.replaceState(null, '', '/app?desk=1'); var b = gtOn(); history.replaceState(null, '', '/app?desk=1&gt=0'); var c = gtOn(); return [a, b, c].join('') });
    check(`Google sinov belgisi: ?gt=1 eslab qolinadi, ?gt=0 o'chiradi (${gt})`, gt == '110');
    check(`Google kirish: tugma ko'rinadi, Google ochiladi, kirish tugaydi (${vis}, ${(opened || '-').slice(0, 30)}, ${polls})`, vis && (opened || '').indexOf('accounts.google.com') >= 0 && polls >= 2 && !!stored && errs.length == 0);
    await ctx.close();
  }
  // 683: profil — kirish usullari: Telegram'siz hisob, Google ulangan, Telegram ulanmagan → «Ulash»
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await ctx.route('**/api/app/desk', r => r.fulfill({body: JSON.stringify({ext: true, tg: false, google: 'a@b.c', gon: true}), contentType: 'application/json'}));
    await p.goto('http://x.test/app'); await p.waitForTimeout(1500);
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); go('profile') }); await p.waitForTimeout(1200);
    const ab = await p.evaluate(() => { var b = document.getElementById('authbox'); return b ? b.textContent : '' });
    check(`profil: kirish usullari (Google ulangan, Telegram «Ulash») (${ab.slice(0, 60)})`, /a@b\.c/.test(ab) && /Telegram/.test(ab) && /Ulash/.test(ab) && errs.length == 0);
    await ctx.close();
  }
  // 684: passkey — virtual autentifikator: yangi hisob (ro'yxat) va kirish; yuborilgan ma'lumot serverning o'z funksiyalari bilan tekshiriladi
  {
    const ctx = await b.newContext(); const p = await ctx.newPage(); const errs = [], R = [], PK = {host: 'x.test'};
    p.on('pageerror', e => errs.push(e.message)); await route(ctx, R);
    const cdp = await ctx.newCDPSession(p); await cdp.send('WebAuthn.enable');
    await cdp.send('WebAuthn.addVirtualAuthenticator', {options: {protocol: 'ctap2', transport: 'internal', hasResidentKey: true,
      hasUserVerification: true, isUserVerified: true, automaticPresenceSimulation: true}});
    await ctx.route('**/api/app/desk', r => { const d = JSON.parse(r.request().postData() || '{}'); const J = o => r.fulfill({body: JSON.stringify(o), contentType: 'application/json'});
      if (d.op == 'start') return J({tok: 'T'.repeat(24), code: '1', url: 'https://t.me/x'});
      if (d.op == 'pkopts') return J(d.mode == 'login' ? {challenge: 'bG9naW5jaGFsbGVuZ2Vsb2dpbmNoYWxsZW5nZTEyMw', rpId: 'x.test'}
        : {challenge: 'cmVnY2hhbGxlbmdlcmVnY2hhbGxlbmdlMTIzNDU2Nzg', rpId: 'x.test', user: {id: 'dXNlcjE', name: 'Trade Controller', displayName: 'Trade Controller'}});
      if (d.op == 'pkreg') { PK.reg = {chal: d.chal, cd: d.cd, att: d.att}; return J({ok: true, sid: 'desk.8000000000000001.1.x', user: {id: 8000000000000001}}) }
      if (d.op == 'pklogin') { PK.login = {chal: d.chal, id: d.id, cd: d.cd, ad: d.ad, sig: d.sig}; return J({ok: true, sid: 'desk.8000000000000001.1.x', user: {id: 8000000000000001}}) }
      return J({}) });
    await p.goto('https://x.test/app?desk=1'); await p.waitForTimeout(1500);
    const has = await p.evaluate(() => !!document.getElementById('dskpk') && !!document.getElementById('dskpr'));
    // 686: kirish va ro'yxat alohida — boshida faqat «Passkey bilan kirish», tab almashganda faqat ro'yxat tugmasi
    const s0 = await p.evaluate(() => !document.getElementById('dskpk').hidden && document.getElementById('dskpr').hidden);
    await p.click('.dltab button[data-lm="up"]', {timeout: 4000}).catch(() => {});   // haqiqiy bosish — ustini hech narsa to'smasin (logotip)
    const tabs = s0 && await p.evaluate(() => document.getElementById('dskpk').hidden && !document.getElementById('dskpr').hidden && /ro'yxat/i.test(document.getElementById('dskb').textContent));
    check("kirish oynasi: «Kirish» va «Ro'yxatdan o'tish» tablari alohida tugmalar bilan", tabs);
    await p.click('#dskpr'); await p.waitForTimeout(2500);
    await p.goto('https://x.test/app?desk=1&m=1'); await p.waitForTimeout(1200);
    await p.evaluate(() => pkGo('login')).catch(() => {}); await p.waitForTimeout(2500);
    let out = 'yo\'q';
    if (PK.reg && PK.login) { const f = path.join(require('os').tmpdir(), 'pk' + Date.now() + '.json'); fs.writeFileSync(f, JSON.stringify(PK));
      try { out = require('child_process').execFileSync('python3', [path.join(ROOT, 'tests/pk_check.py'), f], {cwd: ROOT, encoding: 'utf8'}).trim().split('\n').pop() } catch (e) { out = String(e.stdout || e.message).trim().split('\n').pop() } }
    check(`passkey: kirish oynasida, ro'yxat + kirish brauzerda, server tekshiruvi (${has}, ${out})`, has && /^PK OK/.test(out) && errs.length == 0);
    await ctx.close();
  }
  // 685: ekranga o'rnatilgan ilova (iPhone) — Telegram'ga o'tilganda sahifa qayta yuklanadi; qaytganda kirish o'zi tugashi kerak
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = []; let ok = false, polls = 0;
    p.on('pageerror', e => errs.push(e.message)); await route(ctx, R);
    await ctx.route('**/api/app/desk', r => { const d = JSON.parse(r.request().postData() || '{}'); const J = o => r.fulfill({body: JSON.stringify(o), contentType: 'application/json'});
      if (d.op == 'start') return J({tok: 'R'.repeat(24), code: '4321', url: 'https://t.me/x_bot?start=desk_' + 'R'.repeat(24)});
      if (d.op == 'poll') { polls++; return J(ok && d.tok == 'R'.repeat(24) ? {ok: true, sid: 'desk.5.1.x', user: {id: 5}} : {ok: false}) }
      return J({}) });
    ctx.on('page', np => np.close().catch(() => {}));
    await p.goto('http://x.test/app?desk=1'); await p.waitForTimeout(1500);
    await p.click('#dskb'); await p.waitForTimeout(800);
    ok = true; await p.reload(); await p.waitForTimeout(3500);   // tasdiqlandi, ilova qayta yuklandi
    let stored = null; try { stored = await p.evaluate(() => localStorage.getItem('tc_dsk')) } catch (e) {}
    check(`o'rnatilgan ilova: qayta yuklangandan keyin kirish o'zi tugaydi (${polls}, ${!!stored})`, !!stored && errs.length == 0);
    await ctx.close();
  }
  // 655: kompyuter yon ro'yxati / tab — ?sym=USDTD@ix (solo) → indeks (LW.g kutilmaydi)
  {
    const ctx = await b.newContext({viewport: {width: 1440, height: 900}}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(() => { try { localStorage.setItem('tc_dsk', JSON.stringify({sid: 'test', user: {id: 5, first_name: 'T'}})) } catch (e) {} }); await route(ctx, R);
    await ctx.route('**/wrap', r => r.fulfill({contentType: 'text/html', body: '<iframe id=f style="width:1400px;height:850px" src="/app?desk=1&emb=1&solo=1&sym=USDTD%40ix"></iframe>'}));
    await p.goto('http://x.test/wrap'); await p.waitForTimeout(4000);
    const fr = p.frames().find(x => x.url().indexOf('/app') >= 0);
    check('kompyuter tab ?sym=USDTD@ix → indeks grafigi', !!fr && await fr.evaluate(() => S.page && S.page.view == 'USDTD' && S.page.ex == 'ix') && errs.length == 0);
    if (errs.length) console.log('   ', errs.slice(0, 2).join(' | '));
    await ctx.close();
  }
  // 657: kirish kodi muddati — ochiq sahifada yangilanadi; tasdiqlanmasa «kod eskirdi» xabari (jim tugamaydi)
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await route(ctx, R); let starts = 0;
    await ctx.route('**/api/app/desk', r => { const d = JSON.parse(r.request().postData() || '{}');
      if (d.op == 'start') { starts++; return r.fulfill({body: JSON.stringify({tok: ('T' + starts).repeat(12), code: '1234', url: 'https://t.me/x_bot?start=desk_' + ('T' + starts).repeat(12)}), contentType: 'application/json'}) }
      return r.fulfill({body: JSON.stringify({ok: false}), contentType: 'application/json'}) });
    ctx.on('page', np => np.close().catch(() => {}));
    await p.clock.install(); await p.goto('http://x.test/app?desk=1'); await p.clock.runFor(2000);
    const s1 = starts; await p.clock.runFor(5 * 60000); const s2 = starts;
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); document.getElementById('dskb').click() }); await p.clock.runFor(16 * 60000); await p.waitForTimeout(300);
    const msg = await p.evaluate(() => (document.getElementById('dskw') || {}).textContent || '');
    check('web kirish: ochiq sahifada kod yangilanadi, eskirsa xabar chiqadi', s1 >= 1 && s2 > s1 && /eskirdi|устарел|expired/.test(msg) && errs.length == 0);
    if (errs.length) console.log('   ', errs.slice(0, 2).join(' | '));
    await ctx.close();
  }
  // ── kompyuter
  {
    const ctx = await b.newContext({viewport: {width: 1440, height: 900}}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await ctx.addInitScript(() => { try { localStorage.setItem('tc_dsk', JSON.stringify({sid: 'test', user: {id: 5, first_name: 'T'}})) } catch (e) {} });
    await ctx.route('**/voice/*', r => { const f = path.join(ROOT, 'static/voice', new URL(r.request().url()).pathname.slice(7)); r.fulfill({body: fs.readFileSync(f), contentType: f.endsWith('js') ? 'text/javascript' : 'audio/mpeg'}) });
    await p.goto('http://x.test/desk'); await p.waitForTimeout(2500);
    check('kompyuter: kirgan foydalanuvchi desk qobig\'ida qoladi', new URL(p.url()).pathname == '/desk');
    check('kompyuter: desk sahifasi xatosiz ochildi', errs.length == 0);
    check('kompyuter: yon ro\'yxat yorlig\'i birja/bozor bilan', await p.evaluate(() => sbL('CC.P@by') == 'CCUSDT.P · BY' && sbL('BTC') == 'BTCUSDT'));
    await p.evaluate(() => topen('set')); await p.waitForTimeout(1000);
    { let q = null; const f = async r => { const u = r.request().url(); if (u.endsWith('wallalert')) q = JSON.parse(r.request().postData()); r.fulfill({body: JSON.stringify(u.endsWith('wallalert') ? {ok: true, on: q.on} : {ws: [], pro: {on: true}, lang: 'uz', wall_on: !!(q && q.on)}), contentType: 'application/json'}) };
      await ctx.route('**/api/app/{me,wallalert}', f); const x0 = await p.textContent('[data-a=wall]'); await p.click('[data-a=wall]'); await p.waitForTimeout(600); const x1 = await p.textContent('[data-a=wall]'); await ctx.unroute('**/api/app/{me,wallalert}', f);
      check(`724: kompyuter Sozlamalarida devor xabarlari ${x0} → ${x1}`, x0 == 'OFF' && x1 == 'ON' && q.op == 'on'); }
    const v0 = await p.evaluate(() => evPack()); await p.click('[data-a=evp][data-p=en-1]').catch(() => {}); await p.waitForTimeout(600);
    const v1 = await p.evaluate(() => [evPack(), document.querySelectorAll('[data-a=evp]').length, (document.querySelector('[data-a=evp].on') || {}).textContent]); if (process.env.SHOT) await p.screenshot({path: process.env.SHOT + 'd.png'});
    check(`715: kompyuter Sozlamalarida ovoz tanlanadi (${v0} → ${v1})`, v0 == 'uz-m' && v1[0] == 'en-1' && v1[1] == 10 && /Luna/.test(v1[2]) && errs.length == 0);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | '));
    await ctx.close();
  }
  // 665: bo'sh grafik (GOLDXAUT@mx) — qayta urinishlar to'planmaydi (avval 10 daqiqada sekundiga bir necha so'rov)
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const R = [];
    await ctx.addInitScript(TG); await route(ctx, R); await p.clock.install();
    await p.goto('http://x.test/app'); await p.clock.runFor(3000);
    await p.evaluate(() => chTerm('CC')); await p.clock.runFor(3000);
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); wlGo('GOLDXAUT', null, 'mx') });
    await p.clock.runFor(3000);
    const n0 = R.filter(x => x[0] == 'dfcandles' && x[1].sym == 'GOLDXAUT').length;
    await p.clock.runFor(10 * 60000); await p.waitForTimeout(300);
    const n1 = R.filter(x => x[0] == 'dfcandles' && x[1].sym == 'GOLDXAUT').length;
    check(`bo'sh grafik: 10 daqiqada so'rovlar to'planmaydi (${n1 - n0} ta, ≤60)`, n1 - n0 > 5 && n1 - n0 <= 60);
    await ctx.close();
  }
  // 666: sham yopilishigacha taymer — narx shkalasi surilganda narx yorlig'idan ajramaydi (avval 1 s gacha orqada qolardi)
  {
    const ctx = await b.newContext({viewport: {width: 1200, height: 800}}); const p = await ctx.newPage(); const R = [];
    await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(1500);
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); chTerm('CC') }); await p.waitForTimeout(2500);
    const ok0 = await p.evaluate(() => !!(LW.g && LW.se && LW.el && LW.el.querySelector('.lwcd')));
    await p.evaluate(() => { cdTick(); var ps = LW.ch.priceScale('right'); ps.applyOptions({autoScale: false, scaleMargins: {top: 0.45, bottom: 0.05}}) });
    await p.waitForTimeout(120);
    const r = await p.evaluate(() => { var d = LW.el.querySelector('.lwcd'), D = LW.rc, b = D[D.length - 1];
      var y = LW.se.priceToCoordinate(LW.rlast || +b[4]); return {top: parseFloat(d.style.top), want: Math.round(y + 9), disp: d.style.display} });
    check(`sham taymeri: shkala surilganda narx yorlig'i ostida (top ${r.top}, kerak ${r.want})`, ok0 && r.disp == 'block' && Math.abs(r.top - r.want) <= 1);
    await ctx.close();
  }
  // 671: keshga yozish taymeri (0.8 s) ichida juftlik almashsa (g.c=null) — JS xatosi yo'q
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(1500);
    await p.evaluate(() => chTerm('CC')); await p.waitForTimeout(1500);
    const n0 = errs.length;
    await p.evaluate(() => { var g = S.page; cSave(g); g.c = null; g.src = null });
    await p.waitForTimeout(1200);
    check(`kesh: yozish taymeri ichida juftlik almashsa xato yo'q (${errs.slice(n0).join('; ') || 'ok'})`, errs.length == n0);
    await ctx.close();
  }
  // 675: Telegram Stars faqat Telegram ichida; brauzer/kompyuter ilovasida — faqat USDT
  {
    const pro = async (tgOn) => {
      const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const R = [];
      if (tgOn) await ctx.addInitScript(TG); else await ctx.addInitScript(() => { try { localStorage.setItem('tc_dsk', 'desk.x') } catch (e) {} });
      await route(ctx, R); await p.goto('http://x.test/app' + (tgOn ? '' : '?desk=1')); await p.waitForTimeout(1500);
      await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); proWall('x') }); await p.waitForTimeout(1200);
      const r = await p.evaluate(() => { var el = document.getElementById('pwpl'); return {txt: el ? el.textContent : '', m: PRO_M} });
      await ctx.close(); return r;
    };
    const a = await pro(true), c = await pro(false);
    check('Pro: Telegram ichida Stars ko\'rinadi', a.txt.indexOf('Telegram Stars') >= 0);
    check(`Pro: brauzer/ilovada Stars yo'q, USDT tanlangan (${c.m})`, c.txt.indexOf('Telegram Stars') < 0 && c.txt.indexOf('USDT') >= 0 && c.m == 'usdt:TRC20');
  }
  // 676: Android ilovasi (__TC_MOBILE) — keng ekranda ham tablar qobig'i (/desk) emas, mobil ko'rinish
  {
    const ctx = await b.newContext({viewport: {width: 1200, height: 900}}); const p = await ctx.newPage(); const R = [];
    await route(ctx, R); await p.goto('http://x.test/app?desk=1&m=1'); await p.waitForTimeout(800);
    const r = await p.evaluate(() => { var a = []; window.__TC_DESKTOP = 1; a.push(deskHome()); window.__TC_MOBILE = 1; a.push(deskHome()); return a });
    await ctx.close();
    check(`Android ilova: mobil ko'rinish, kompyuter ilovasi — /desk (${r.join(', ')})`, r[0] == '/desk' && r[1] == '/app?desk=1&m=1');
  }
  // 693: ilovada yangilanish xabari — eski ilova (__TC_VER yo'q → 0.1.5) ko'radi, yangisi va brauzer ko'rmaydi; tugma APK'ga olib boradi
  {
    const run = async (init) => { const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const R = [], nav = [];
      p.on('request', q => { if (q.url().endsWith('.apk')) nav.push(q.url()) });
      if (init) await ctx.addInitScript(init); await route(ctx, R); await p.goto('http://x.test/app?desk=1&m=1'); await p.waitForTimeout(1200);
      const t = await p.evaluate(() => { var e = document.getElementById('tcupd'); return e ? e.textContent : '' });
      if (t) { await p.click('#tcupd button'); await p.waitForTimeout(500) }
      await ctx.close(); return {t, nav} };
    const old = await run(() => { window.__TC_DESKTOP = 1; window.__TC_MOBILE = 1 });
    const cur = await run(() => { window.__TC_DESKTOP = 1; window.__TC_MOBILE = 1; window.__TC_VER = '0.1.6' });
    const web = await run(null);
    check(`693: yangilanish xabari — eski ilovada bor (${old.t}), tugma APK'ni ochadi, yangisida va brauzerda yo'q`,
      old.t.indexOf('v0.1.6') >= 0 && old.nav.length > 0 && !cur.t && !web.t);
  }
  // 701: rang tanlash oynasi — Shamlar: tana/chegara/pilik (o'sish+tushish), 10×8 palitra, shaffoflik; chizma rangi — shaffofliksiz
  {
    const ctx = await b.newContext({viewport: {width: 1300, height: 900}}); const p = await ctx.newPage(); const R = [], errs = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(800);
    await p.evaluate(() => { try { localStorage.removeItem('tc_cs') } catch (e) {} ; CSC = null; chSet() });
    const rows = await p.evaluate(() => [...document.querySelectorAll('#lwset .cp2')].map(x => x.querySelectorAll('.cpb').length));
    await p.click('#lwset .cp2 .cpb >> nth=0'); await p.waitForTimeout(100);
    const pal = await p.evaluate(() => { const d = document.getElementById('cpop'); return d ? {rows: d.querySelectorAll('.cpr').length, sw: d.querySelectorAll('.cpr:not(.cpu) span').length, op: !!d.querySelector('[data-cpa]')} : null });
    await p.click('#cpop [data-cpv="#2962ff"]'); await p.waitForTimeout(100);
    const s1 = await p.evaluate(() => ({cs: JSON.parse(localStorage.getItem('tc_cs') || '{}'), open: !!document.getElementById('cpop')}));
    await p.click('#lwset .cp2 >> nth=1 >> .cpb >> nth=0'); await p.waitForTimeout(100);
    await p.evaluate(() => { const r = document.querySelector('#cpop [data-cpa]'); r.value = 50; r.dispatchEvent(new Event('input', {bubbles: true})) });
    await p.screenshot({path: process.argv[2] + '.cp.png'});
    const s2 = await p.evaluate(() => JSON.parse(localStorage.getItem('tc_cs') || '{}'));
    await p.click('#lwset .shd b'); await p.waitForTimeout(100);
    const closed = await p.evaluate(() => !document.getElementById('cpop'));
    const dr = await p.evaluate(() => { const h = setCtl('s.c', 'c', '#ffffff'); return h.indexOf('cpb') > 0 && h.indexOf('data-ca') < 0 });
    const it = await p.evaluate(() => { indLSave([{id: 'zz', t: 'ema', p: {len: 20}}]); indDlg('zz'); return document.getElementById('lwset').textContent });
    check(`715: indikator sozlamasida o'z yozuvlari («${it.slice(0, 60)}»)`, /Kirish/.test(it) && /Uslub/.test(it) && !/G'oya/.test(it));
    await ctx.close();
    check(`701: rang oynasi — qatorlar ${JSON.stringify(rows)}, palitra ${JSON.stringify(pal)}, tana ${s1.cs.up}, chegara ${s2.bu}`,
      JSON.stringify(rows) == '[2,2,2]' && pal && pal.rows == 9 && pal.sw == 80 && pal.op && s1.cs.up == '#2962ff' && !s1.open
      && /^rgba\(\d+,\d+,\d+,0\.5\)$/.test(s2.bu || '') && closed && dr && !errs.length);
  }
  // 702: Dip Funded — hisobda yo'q juftlik o'rniga mavjudiga o'tadi; sotib olish limiti narxdan yuqori bo'lsa so'rov ketmaydi
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const R = [], errs = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(800);
    const r = await p.evaluate(() => {
      const out = {}; let sent = 0, msg = ''; api = function () { sent++; return Promise.resolve({}) }; toast = function (x) { msg = x };
      S.dfs = {id: 118, prices: {AAPL: 200, MSFT: 400}, positions: [{symbol: 'MSFT'}]};
      const g1 = {df: {acc: 118, sym: 'BTC'}}; dfSymFix(g1); out.fix = g1.df.sym;
      S.dfs = {id: 15, prices: {ETH: 1550, BTC: 45000}, positions: []};
      document.body.insertAdjacentHTML('beforeend', '<input id="dfb_a" value="100"><input id="dfb_l" value="1552.2">');
      S.page = {id: 'term', df: {acc: 15, sym: 'ETH'}, bm: 'limit'}; dfBuy(); out.hi = [sent, msg];
      document.getElementById('dfb_l').value = '1500'; dfBuy(); out.ok = sent;
      S.page = {id: 'term', df: {acc: 15, sym: 'SOL'}, bm: 'market'}; msg = ''; const s0 = sent; dfBuy(); out.na = [sent - s0, msg];
      return out });
    await ctx.close();
    check(`702: Dip Funded juftlik ${r.fix}, yuqori limit bloklandi (${r.hi[1]}), to'g'ri limit yuborildi, yo'q juftlik bloklandi`,
      r.fix == 'MSFT' && r.hi[0] == 0 && /1[ ,.]?550/.test(r.hi[1]) && r.ok == 1 && r.na[0] == 0 && /SOL/.test(r.na[1]) && !errs.length);
  }
  // 704: Pro — Binance Pay usuli (mavjud bo'lsa) birinchi va tanlangan; «Pro olish» → bpay_new → Binance havolasi ochiladi
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const R = [], errs = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(800);
    const r = await p.evaluate(async () => {
      const calls = [], opened = []; const o = api; openLink = u => opened.push(u);
      api = (q, b) => { if (q == 'pro' && b && b.op) { calls.push(b.op); if (b.op == 'bpay_new') return Promise.resolve({ok: true, id: 7, url: 'https://pay.test/x', amount: 14.99});
        if (b.op == 'bpay_status') return Promise.resolve({ok: true, st: 'pending'}); return Promise.resolve({ok: false}) } return o(q, b) };
      PRO_D = {plans: [{code: 'm1', name: 'Pro', days: 30, usd: 14.99, stars: 1153}], usdt: ['BEP20'], bpay: true, bpay_test: true}; PRO_SEL = 'm1'; PRO_M = '';
      proWall('pro'); await new Promise(r => setTimeout(r, 400));
      const tb = !!document.querySelector('#pwpl [data-pw=bptest]');   // 705: admin sinovi tugmasi
      const ic = [...document.querySelectorAll('#pwpl [data-pw=meth]')].map(x => { const i = x.querySelector('img.pwi'); return i && i.naturalWidth > 0 ? 1 : 0 });   // 706: logolar
      const ms = [...document.querySelectorAll('#pwpl [data-pw=meth]')].map(x => x.getAttribute('data-m') + (x.classList.contains('on') ? '*' : ''));
      window.__ic = ic; const go = document.querySelector('#pwpl [data-pw=go]'); if (go) go.click(); await new Promise(r => setTimeout(r, 300));
      clearInterval(LW.pwTm); return {ms, calls, opened, tb, ic, txt: (document.getElementById('pwpl') || {}).textContent || ''} });
    await ctx.close();
    check(`704: Binance Pay usuli ${r.ms.join(',')}, so'rov ${r.calls.join(',')}, ochildi ${r.opened.length}`,
      r.tb && r.ic.join('') == '111' && r.ms[0] == 'bpay*' && r.calls.indexOf('bpay_new') >= 0 && r.opened[0] == 'https://pay.test/x' && /14\.99 USDT/.test(r.txt) && !errs.length);
  }
  // 708: yillik sarxisob — 3D rolik 7 bo'lim, Stories fayli ikkinchi bosishda ulashiladi, havola faqat bosilganda e'lon qilinadi, yopilganda rolik to'xtaydi
  {
    const b3 = await chromium.launch({args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
    const ctx = await b3.newContext({...devices['iPhone 13'], reducedMotion: 'reduce'}); const p = await ctx.newPage(); const R = [], errs = [], calls = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await p.clock.setFixedTime(new Date('2026-12-22T10:00:00Z')); await route(ctx, R);
    const fx = JSON.parse(require('child_process').execFileSync('python3', [path.join(__dirname, 'recap_fixture.py')]));
    await ctx.route('**/r3/**', r => { const f = path.join(ROOT, 'static/recap3d', new URL(r.request().url()).pathname.slice(4));
      r.fulfill({body: fs.readFileSync(f), contentType: f.endsWith('.js') ? 'text/javascript' : f.endsWith('.json') ? 'application/json' : f.endsWith('.mp3') ? 'audio/mpeg' : 'font/woff2'}) });
    await ctx.route('**/api/app/recap', r => { const d = JSON.parse(r.request().postData() || '{}'); calls.push((d.op || 'get') + (d.money ? '$' : '') + (d.ws ? '#' + d.ws : '') + (d.ex ? '@' + d.ex : ''));
      r.fulfill({body: JSON.stringify(d.op == 'share' ? {ok: true, url: fx.url} : d.ws ? fx.grp : d.ex == 'bybit' ? fx.by : fx), contentType: 'application/json'}) });
    await p.goto('http://x.test/app'); await p.waitForTimeout(800);
    await p.evaluate(() => { window.__sh = []; window.__cp = []; navigator.canShare = () => true; navigator.share = o => { __sh.push(o.files[0].type + ':' + (o.files[0].size > 10000)); return Promise.resolve() };
      Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: t => { __cp.push(t); return Promise.resolve() }}}); var a = document.getElementById('adm'); if (a) a.remove(); go('profile') });
    await p.waitForTimeout(500); await p.evaluate(() => document.querySelector('.yrcard').click()); await p.waitForFunction(() => YR && YR.pl, null, {timeout: 30000});
    const px = () => p.evaluate(() => { const c = document.getElementById('yrc'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 400) if (d[i + 1] > 90 && d[i] < 220 && d[i + 2] < 90) n++; return n });
    const lime = []; for (const i of [0, 1, 2, 3, 4, 5, 6]) { await p.evaluate(i => YR.pl.seek(YR.pl.acts[i][0] + (i == 1 ? 7.6 : 2.4)), i); lime.push(await px()); if (process.env.SHOT) await p.screenshot({path: process.env.SHOT + i + '.png'}) }
    const lay = await p.evaluate(() => [document.querySelectorAll('.yrb i').length, document.documentElement.scrollWidth <= innerWidth, document.querySelector('.yr').textContent, YR.pl.acts.length]);
    if (process.env.SHOT) { await p.evaluate(() => { document.getElementById('page').scrollTop = 9999; scrollTo(0, 9999) }); await p.screenshot({path: process.env.SHOT + '7.png'}) }
    // 710: bo'lim oxirida karta bo'lib turadi (o'zi o'tmaydi), bosilganda keyingisiga, chap tomonda — orqaga
    const hd = await p.evaluate(async () => { const P = YR.pl, W = ms => new Promise(r => setTimeout(r, ms)), until = async () => { for (let i = 0; i < 200 && !P.held; i++) await W(100); return P.held }; P.calm = false; P.seek(P.stops[0] - .3); P.play(); const a = await until(), t0 = P.t; await W(1200); const stay = P.t == t0 && P.playing;
      P.seek(P.stops[2] - .3); P.held = false; await until(); document.querySelector('.yrt.c').click(); await W(300); const go = P.t > P.stops[2] && !P.held; P.seek(P.stops[3] - .3); P.held = false; await until(); const card = Math.abs(P.t - P.stops[3]) < 1e-6; document.querySelector('.yrt.a').click(); await W(200); const back = P.t < P.stops[2]; P.pause(); P.calm = true; return [a, stay, go, card, back, P.stops.length] });
    // 711: tovush boshida o'chiq, tugma yoqadi/o'chiradi; to'liq rolik tovushi hosil bo'ladi va hodisalar bor joyda balandroq
    const au = await p.evaluate(async () => { const P = YR.pl, m0 = P.muted; document.getElementById('yrsn').click(); for (let i = 0; i < 50 && P.muted; i++) await new Promise(r => setTimeout(r, 50)); await P.sound(true); const m1 = P.muted, a1 = document.getElementById('yrsn').getAttribute('aria-pressed'); document.getElementById('yrsn').click(); const m2 = P.muted;
return [m0, !m1, a1 == 'true', m2, P.cues.length > 30, P.cues.every(q => q.length == 6 && q.every(isFinite) && q[0] >= 0 && q[0] < P.len && q[2] <= 5 && q[4] >= .25)] });
    // 709: rasm 4K; video avval 4K 60 fps, kodlovchi rad etsa 1080p 60, undan keyin 720p 30; tugagach jonli o'lcham qaytadi
    const v4 = await p.evaluate(async () => { const m = await import('/r3/recap3d.js'), c = document.getElementById('yrc'), w0 = c.width, im = await createImageBitmap(await YR.pl.still()), asked = []; window.VideoFrame = window.VideoFrame || class {}; window.VideoEncoder = window.VideoEncoder || class {};   // WebCodecs faqat https'da, test sahifasi http
      const o = VideoEncoder.isConfigSupported;
      VideoEncoder.isConfigSupported = async x => { asked.push(x.width + 'x' + x.height + '@' + x.framerate); return {supported: false} }; const n = await YR.pl.video(() => {}); VideoEncoder.isConfigSupported = o; return [im.width + 'x' + im.height, [...new Set(asked)].join(), n, c.width == w0 && !YR.pl.busy] });
    // 718/719: tovush serverda yig'iladi (telefon kodlovchisiga tayanilmaydi); server bo'lmasa jim yo'lak: MP4 hech qachon tovushsiz emas
    let aacOk = true, asks = 0;
    await ctx.route('**/api/app/recapaac', r => { asks++; if (!aacOk) return r.fulfill({status: 503, body: ''}); const out = require('child_process').execFileSync('python3', ['-c', 'import sys,json,webapp;d=json.load(sys.stdin);sys.stdout.buffer.write(webapp.recap_aac(d["len"],d["cues"]))'], {cwd: ROOT, input: r.request().postData(), maxBuffer: 1 << 26}); return r.fulfill({body: out, contentType: 'audio/aac'}) });
    const mp4 = async () => { const o = await p.evaluate(async () => { const sv = [window.VideoEncoder, window.VideoFrame, window.AudioEncoder, window.EncodedVideoChunk]; delete window.AudioEncoder; window.AudioEncoder = undefined;
        window.EncodedVideoChunk = class { constructor(t, d, k) { this.timestamp = t; this.duration = d; this.type = k ? 'key' : 'delta'; this.byteLength = 5 } copyTo(b) { b.set([0, 0, 0, 1, 101]) } }; window.VideoFrame = class { constructor(c, o) { this.o = o } close() {} };
        window.VideoEncoder = class { constructor(o) { this.o = o; this.encodeQueueSize = 0; this.n = 0 } configure() {} encode(f, k) { this.o.output(new EncodedVideoChunk(f.o.timestamp, f.o.duration, k.keyFrame), this.n++ ? undefined : {decoderConfig: {codec: 'avc1.42e01f', codedWidth: 720, codedHeight: 1280, description: new Uint8Array([1, 66, 224, 31, 255, 225, 0, 4, 103, 66, 224, 31, 1, 0, 4, 104, 206, 60, 128])}}) } async flush() {} close() {} };
        VideoEncoder.isConfigSupported = async () => ({supported: true}); const q = (await import('/r3/recap3d.js?v=' + YR.d.js)).Q[2], fps = q.fps; q.fps = 1; const b = await YR.pl.video(() => {}, {from: 2}); q.fps = fps; [window.VideoEncoder, window.VideoFrame, window.AudioEncoder, window.EncodedVideoChunk] = sv; const u = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return [b.snd, btoa(s)] });
      const f = path.join(require('os').tmpdir(), 'tc718.mp4'); fs.writeFileSync(f, Buffer.from(o[1], 'base64')); const w = require('child_process').execFileSync('ffmpeg', ['-v', 'error', '-vn', '-i', f, '-map', '0:a:0', '-f', 's16le', '-ac', '1', '-ar', '8000', '-'], {maxBuffer: 1 << 28}); fs.unlinkSync(f); const pk = (a, z) => { let m = 0; for (let i = a * 16000 & ~1; i < Math.min(w.length, z * 16000); i += 2) m = Math.max(m, Math.abs(w.readInt16LE(i))); return m }, t = await p.evaluate(() => YR.pl.acts[6][0]); return [o[0], Math.round(w.length / 16000), pk(0, 99), pk(t + .2, t + 1)] };
    const m1 = await mp4(); const a1 = asks; aacOk = false; const m2 = await mp4();
    await p.evaluate(() => { YR.pl.video = f => { f(.5); return Promise.resolve(new Blob([new Uint8Array(2500000)], {type: 'video/mp4'})) } });   // H.264 kodek test brauzerida yo'q — ulashish yo'li tekshiriladi
    const before = calls.join(); await p.evaluate(() => yrShare()); await p.waitForFunction(() => YR.file); const ups = []; let nReq = 0; const got = {}; await ctx.route('**/api/app/recapfile', r => { nReq++; const h = r.request().headers(), n = r.request().postDataBuffer().length, u = h['x-up'], off = +h['x-off']; if (nReq == 2) return r.abort('connectionreset');
      if (off == (got[u] || 0)) got[u] = off + n; if (got[u] < +h['x-len']) return r.fulfill({body: JSON.stringify({have: got[u]}), contentType: 'application/json'});
      ups.push([h['x-send'], got[u]]); r.fulfill({body: JSON.stringify({ok: true, sent: ups.length == 1, url: 'http://x.test/rf/a.mp4'}), contentType: 'application/json'}) }); const fl = await p.evaluate(async () => { const o = tg.downloadFile, dl = [], out = []; tg.downloadFile = x => dl.push(x.url); for (let i = 0; i < 2; i++) { document.getElementById('yrfl').click(); while (YR.up) await new Promise(r => setTimeout(r, 30)); out.push(document.getElementById('toast').textContent) } tg.downloadFile = o; return [out[0], dl, YR.d.tx.sent] }); const n1 = await p.evaluate(() => __sh.length); await p.evaluate(() => yrShare()); await p.waitForTimeout(200);
    await p.evaluate(() => yrMoney(true)); await p.waitForFunction(() => YR.pl, null, {timeout: 30000}); await p.evaluate(() => yrCopy(1)); await p.waitForTimeout(200);
    const r = await p.evaluate(() => [__sh, __cp, YR.file]); const pl = await p.evaluateHandle(() => YR.pl); await p.evaluate(() => closeGroup());
    const closed = await p.evaluate(x => x.dead && !document.getElementById('page').classList.contains('show'), pl);
    // 712: kanal — o'z kartasi va o'z sarxisobi (ws bilan so'raladi)
    const gr = await p.evaluate(async () => { S.ws = [{id: 1, type: 'personal', name: 'P', open: 0}, {id: 7, type: 'group', channel: true, name: 'Delta', open: 0}]; S.tab = 'profile'; render(); await new Promise(r => setTimeout(r, 300)); const c = [...document.querySelectorAll('.yrcard')]; c[1].click(); for (let i = 0; i < 200 && !(YR && YR.pl); i++) await new Promise(r => setTimeout(r, 50));
      const o = [c.length, c[1].textContent, YR.d.p.x.ch.map(x => x[1]).pop(), document.querySelector('.yr').textContent, !!document.querySelector('.yrl')]; closeGroup(); return o });
    // 717: birjalar alohida — tugmadan almashadi; tanlangan birja sahifasida o'z kartasi
    const xq = await p.evaluate(async () => { const W = async () => { for (let i = 0; i < 200 && !(YR && YR.pl); i++) await new Promise(r => setTimeout(r, 50)) }; yrOpen(); await W(); const c = [...document.querySelectorAll('#yral .chip')], a = c.map(x => x.textContent + (x.classList.contains('on') ? '*' : ''));
      c[1].click(); await W(); await yrPub(); const b = [document.querySelector('#yral .on').textContent, YR.d.p.x.hello, S.page.id]; return [a.join(), ...b, yrCard(0, {type: 'cex', id: 'cx:bybit', ex: 'bybit'})] });
    if (process.env.SHOT) { await p.evaluate(() => { YR.pl.seek(2.4); document.getElementById('yral').scrollIntoView({block: 'end'}) }); await p.waitForTimeout(300); await p.screenshot({path: process.env.SHOT + 'x.png'}) } xq.push(await p.evaluate(async () => { closeGroup(); await new Promise(r => setTimeout(r, 300)); return !(S.page && S.page.id == 'yr') }));
    const xc = calls.splice(calls.length - 3);
    // 713: birinchi kirish — butun ekranda o'zi ochiladi, oxirgi kartada tugma; aniq havola bilan kirilsa ochilmaydi; 3-yanvardan — faqat kartalar
    const nCalls = calls.length;
    const one = async (url, extra) => { const q = await ctx.newPage(); q.on('pageerror', e => errs.push(e.message)); await q.clock.setFixedTime(new Date('2026-12-22T10:00:00Z'));
      await q.route('**/api/app/me', r => r.fulfill({body: JSON.stringify({ws: [], pro: {on: true}, lang: 'uz', bot: 'x', yr: true}), contentType: 'application/json'}));
      if (extra) await q.route('**/api/app/recap', r => r.fulfill({body: JSON.stringify({...fx, ...extra}), contentType: 'application/json'}));
      await q.goto(url); await q.waitForTimeout(1500); return q };
    let q = await one('http://x.test/app?tab=home');   // 714: manzilga ilovaning o'zi qo'shadigan tab=home — oddiy kirish
    await q.waitForFunction(() => YR && YR.pl, null, {timeout: 30000});
    const o1 = await q.evaluate(() => { const v = document.getElementById('yrv').getBoundingClientRect(), b = document.getElementById('yrbg'), r = [Math.round(v.top) == 0 && Math.round(v.height) == innerHeight && Math.round(v.width) == innerWidth, b.hidden]; admMaybe(); r.push(!document.getElementById('adm')); for (let i = 0; i < 6; i++) yrGo(1); r.push(!b.hidden); return r });
    if (process.env.SHOT) await q.screenshot({path: process.env.SHOT + '8.png'}); o1.push(await q.evaluate(() => { yrGo(1); const v = document.getElementById('yrv').getBoundingClientRect(); return v.height < innerHeight && !!document.querySelector('#yrs .btn.p') })); await q.close();
    q = await one('http://x.test/app?tab=top'); o1.push(await q.evaluate(() => !(S.page && S.page.id == 'yr'))); await q.close();
    q = await one('http://x.test/app', {cards: true}); await q.waitForFunction(() => YR && YR.pl, null, {timeout: 30000}); o1.push(await q.evaluate(() => YR.pl.calm && document.getElementById('yrsn').hidden && !/video/i.test(document.getElementById('yrs').textContent))); await q.close(); calls.length = nCalls;
    await b3.close();
    check(`713: birinchi kirishda butun ekranda, keyin karta (${o1.join(',')})`, o1.length == 7 && o1.every(Boolean));
    check(`708: 3D rolik — ${lay[0]} bo'lim, har birida 3D narsa (${lime.join(',')})`, lay[0] == 7 && lay[3] == 7 && lay[1] && lime.every(n => n > 25) && /Binance/.test(lay[2]) && !/undefined|NaN|null/.test(lay[2]));
    check(`717: birjalar alohida (${xq.slice(0, 4).join(' | ')}; ${xc})`, /^Binance · 140\*,Bybit · 31,Jurnal · 12$/.test(xq[0]) && /^Bybit/.test(xq[1]) && / · Bybit$/.test(xq[2]) && xq[3] == 'yr' && xq[5] && /Bybit sarxisobi/.test(xq[4]) && /yrOpen\(0,0,'bybit'\)/.test(xq[4]) && xc.join() == 'get,get@bybit,share@bybit');
    check(`712: kanal sarxisobi (${gr[0]}, ${gr[2]}, ${calls[calls.length - 1]})`, gr[0] == 2 && /Kanal sarxisobi/.test(gr[1]) && gr[2] == 'Qanday kanal' && calls[calls.length - 1] == 'get#7' && /Delta/.test(gr[3]) && !gr[4]);
    check(`718: ovozsiz video yo'q (server ${m1}, jim ${m2}); fayl tugmasi ${ups.join('|')} «${fl[0]}»`, m1[0] && m1[1] == 29 && m1[2] > 15000 && m1[3] > 5000 && m2[0] === false && m2[1] == 29 && m2[2] < 5 && a1 == 1 && asks == 3 && ups.join('|') == '1,2500000|1,2500000' && nReq == 7 && fl[0] == fl[2] && fl[1].join() == 'http://x.test/rf/a.mp4');
    check(`711: tovush tugmasi va rolik tovushi (${au.join(',')})`, au.every(Boolean));
    check(`710: karta turadi, bosilganda o'tadi (${hd.join(',')})`, hd.slice(0, 5).every(Boolean) && hd[5] == 7);
    check(`709: rasm ${v4[0]}, video sifat tartibi ${v4[1]}`, v4[0] == '2160x3840' && v4[1] == '2160x3840@60,1080x1920@60,720x1280@30' && v4[2] === null && v4[3]);
    check(`708: Stories — ${r[0]}; so'rovlar ${calls.join(',')}; yopilganda to'xtaydi`, before == 'get' && n1 == 0 && r[0].join() == 'video/mp4:true' && r[1][0] == fx.url && !r[2] && calls.join() == 'get,share,share$,get#7' && closed && !errs.length);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | '));
  }
  // 715: ovozli xabarlar — hodisa kelsa ovoz va xabar; ikki oynadan faqat bittasi so'raydi; o'chirilsa jim va so'rov yo'q
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const errs = []; let polls = 0, sent = 0; const R = [];
    await ctx.addInitScript(TG); await ctx.addInitScript(() => { window.__pl = []; const o = AudioBufferSourceNode.prototype.start; AudioBufferSourceNode.prototype.start = function (...a) { __pl.push(a[1]); return o.apply(this, a) } }); await route(ctx, R);
    await ctx.route('**/voice/*', r => { const f = path.join(ROOT, 'static/voice', new URL(r.request().url()).pathname.slice(7)); r.fulfill({body: fs.readFileSync(f), contentType: f.endsWith('js') ? 'text/javascript' : 'audio/mpeg'}) });
    await ctx.route('**/api/app/ev', async r => { polls++; const d = JSON.parse(r.request().postData()); if (d.since && !sent) { sent = 1; return r.fulfill({body: JSON.stringify({ev: [{i: 2, k: 'tp', s: '<b>BTCUSDT', x: 'Binance', v: '+$12.30'}, {i: 3, k: 'tp', s: 'ETHUSDT', x: '', v: ''}, {i: 4, k: 'alert', s: 'SOLUSDT', x: '', v: '90'}], now: 4}), contentType: 'application/json'}) }
      if (d.since) await new Promise(z => setTimeout(z, 1500)); r.fulfill({body: JSON.stringify({ev: [], now: d.since || 1}), contentType: 'application/json'}).catch(() => {}) });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); await p.addInitScript(() => localStorage.getItem('tc_voice') || localStorage.setItem('tc_voice', '0'));
    await p.goto('http://x.test/app'); await p.waitForTimeout(1000); const off = polls;
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); go('profile') }); await p.waitForTimeout(300); await p.click('#setc'); await p.waitForTimeout(400); const row = await p.evaluate(() => /Ovozli xabarlar/.test(document.getElementById('sheet').textContent) && !!document.querySelector('#setc svg'));
    const got = []; p.on('request', r => { const m = /voice\/(ev-.*)\.mp3/.exec(r.url()); if (m) got.push(m[1]) });
    await p.click('button[aria-pressed=false]'); await p.waitForTimeout(3500);
    const t = await p.evaluate(() => [__pl.length, document.getElementById('toast').textContent, evVoice(), !document.querySelector('#toast b b')]);
    await p.evaluate(() => [...document.querySelectorAll('.chip[onclick*=evPack]')].filter(x => x.textContent == 'Luna ♀')[0].click()); await p.waitForTimeout(150);
    await p.evaluate(() => [...document.querySelectorAll('.chip[onclick*=evPack]')].filter(x => x.textContent == 'Dilzoda ♀')[0].click()); await p.waitForTimeout(500); t.push(await p.evaluate(() => evPack() + document.querySelectorAll('.chip[onclick*=evPack]').length)); if (process.env.SHOT) { await p.evaluate(() => [...document.querySelectorAll('#setc')][0].scrollIntoView()); await p.screenshot({path: process.env.SHOT + 'v.png'}) }
    // 724: devor xabarlari — sukut o'chiq; Sozlamalardan yoqiladi; grafik ochilishi (avtomatik obuna) yoqmaydi, belgini qo'lda yoqish yoqadi
    const ri = await p.evaluate(() => { S.rip = '9.9.9.9'; const o = [ripBox('binance'), ripBox('bybit')]; S.rip = ''; o.push(ripBox('binance')); return o.map(x => /9\.9\.9\.9<br>208/.test(x)) });
    check(`727: alohida IP faqat Binance oynasida (${ri})`, ri.join() == 'true,false,false');
    const W = []; await ctx.route('**/api/app/wallalert', r => { const d = JSON.parse(r.request().postData()); W.push(d); if (d.op == 'on' || d.on) ctx.wOn = !!d.on; r.fulfill({body: JSON.stringify({ok: true, a: [], on: !!ctx.wOn}), contentType: 'application/json'}) });
    const w0 = await p.evaluate(() => { apSet(); return document.getElementById('wallsw').textContent }); await p.click('#wallsw'); await p.waitForTimeout(400); const w1 = await p.textContent('#wallsw'); if (process.env.SHOT) await p.screenshot({path: process.env.SHOT + 'w.png'});
    await p.click('#wallsw'); await p.waitForTimeout(400); const w2 = await p.textContent('#wallsw');
    const w3 = await p.evaluate(async () => { const z = () => new Promise(r => setTimeout(r, 300)), lw = LW, ak = alKey; let sy = 'BTCUSDT'; LW = {g: {}}; alKey = () => ({m: 'crypto', s: sy}); const o = [];
      wallSync({ntf: 1, ntfu: 0}); await z(); o.push(S.wallon); sy = 'ETHUSDT'; wallSync({ntf: 1, ntfu: 0}); await z(); o.push(S.wallon); wallSync({ntf: 0, ntfu: 0}); await z(); wallSync({ntf: 1, ntfu: 0}); await z(); o.push(S.wallon, document.getElementById('toast').textContent); LW = lw; alKey = ak; return o });
    check(`724: devor xabarlari o'chirgichi ${w0} → ${w1} → ${w2}; ${JSON.stringify(w3)}`, /chiq/.test(w0) && w1 == 'Yoqilgan' && w2 == w0 && w3[0] === false && w3[1] === false && w3[2] === true && /ETH: devor xabarlari yoqildi/.test(w3[3]) && W.map(x => x.op).join() == 'on,on,set,set,del,set' && !errs.length);
    await ctx.close();
    check(`715: ovozli xabar — o'chiqda ${off} so'rov, ovoz ${t[0]} ta, «${t[1]}»`, off == 0 && row && t[0] == 2 && /Narx alerti · SOLUSDT/.test(t[1]) && t[2] && t[3] && t[4] == 'uz-f10' && got[0] == 'ev-uz-m' && got.indexOf('ev-en-1') > 0 && polls >= 2 && !errs.length);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | '));
  }
  // 730: Dip Funded Yangi yil aksiyasi — banner, reklama oynasi, tugma belgisi; muddati tugagach hammasi yo'qoladi
  for (const [dev, now, on] of [['iPhone 13', '2027-01-03T10:00:00Z', 1], ['Desktop Chrome', '2027-01-03T10:00:00Z', 1], ['iPhone 13', '2027-01-07T19:00:01Z', 0]]) {
    const ctx = await b.newContext({...devices[dev]}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await ctx.route(/\/l\/(ad_ny|ny)_\w+\.webp/, r => r.fulfill({body: fs.readFileSync(path.join(ROOT, 'landing', path.basename(new URL(r.request().url()).pathname))), contentType: 'image/webp'}));
    await p.clock.setFixedTime(new Date(now)); await p.goto('http://x.test/app'); await p.waitForTimeout(1200);
    const g = await p.evaluate(async () => { const q = s => document.querySelector(s), out = []; window.extOpen = undefined; window.openLink = u => out.push(u);
      S.yrs = false; ['yrv', 'adm'].forEach(k => { const e = document.getElementById(k); if (e) e.remove() }); S.tab = 'home'; render(); const bn = q('.bfb'), im = bn && bn.querySelector('img'); if (im) await im.decode();
      const r = bn && bn.getBoundingClientRect(), ok = bn ? im.naturalWidth == 1200 && r.left >= 0 && r.right <= innerWidth && bn.querySelector('.bfg').getBoundingClientRect().height >= 44 : null; if (bn) bn.click();
      const o1 = bn && bn.querySelector('.bfo'), m1 = o1 && out.length == 0 && /1,000 DIP/.test(o1.textContent) && /Dip Funded'da olish/.test(bn.querySelector('.bfg').textContent); render();
      const b2 = q('.bfb'), m2 = b2 && !!b2.querySelector('.bfo.st'); if (b2) b2.click(); BFO = 0;
      Math.random = () => 0; admShow(); const A = q('#adm'), ab = A && A.querySelector('.amg.bf'); let m3 = null; if (ab) { ab.click(); const Z = A.querySelector('.amm .bfo'), zr = s => Z.querySelector(s).getBoundingClientRect(); document.getAnimations().forEach(a => { try { a.finish() } catch (e) {} });
        m3 = zr('img:last-child').bottom <= zr('b').top + 1 && zr('small').bottom <= Z.getBoundingClientRect().bottom && zr('.ld').top >= Z.getBoundingClientRect().top - 12 && A.isConnected && out.length == 1; ab.click(); m3 = m3 && !A.isConnected && out.length == 2 } if (A) A.remove(); BFO = 0;
      S.dflink = false; dfGo(); const k = admList(), w = k.reduce((a, x) => a + x.w, 0), c = k.find(x => x.k == 'bf'); if (c) c.go();
      return {ok, m: [m1, m2, m3], n: document.querySelectorAll('.bfb').length, out, tag: /bfk/.test(dfAd()), share: c ? c.w / w : 0, card: adCard('df', 'uz').includes('dipfunded.com/gifts')} });
    if (process.env.SHOT) { await p.evaluate(() => { render() }); await p.waitForTimeout(500); await p.screenshot({path: process.env.SHOT + '/b' + on + dev[0] + '.png'}); if (on) { await p.evaluate(() => document.querySelector('.bfb').click()); await p.waitForTimeout(1500); await p.screenshot({path: process.env.SHOT + '/c' + dev[0] + '.png'}); await p.evaluate(() => { BFO = 0; admShow() }); await p.waitForTimeout(400); await p.screenshot({path: process.env.SHOT + '/a' + dev[0] + '.png'}); await p.click('#adm .amg'); await p.waitForTimeout(1500); await p.screenshot({path: process.env.SHOT + '/d' + dev[0] + '.png'}) } }
    const G = 'https://dipfunded.com/gifts';
    check(`730: Yangi yil aksiyasi ${dev} ${on ? 'yoniq' : 'tugagan'} ${JSON.stringify(g)}`, !errs.length && (on ? g.ok && g.n == 1 && g.tag && g.card && g.share >= .5 && g.m.every(x => x) && g.out.length == 4 && g.out.every(u => u == G)
      : !g.n && !g.tag && !g.card && !g.share && !g.out.includes(G)));
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | ')); await ctx.close();
  }
  // 731: ommaviy xabar — ilovada karta; HTML matn sifatida; yopilsa serverga yoziladi va navbatdagisi chiqadi; oyna ochiqligida kutadi
  for (const [dev, url] of [['iPhone 13', '/app'], ['Desktop Chrome', '/desk']]) {
    const ctx = await b.newContext({...devices[dev]}); const p = await ctx.newPage(); const errs = [], R = [], Q = []; p.on('pageerror', e => errs.push(e.message));
    await ctx.addInitScript(TG); if (url == '/desk') await ctx.addInitScript(() => { try { localStorage.setItem('tc_dsk', JSON.stringify({sid: 'd', u: {id: 5}})) } catch (e) {} }); await route(ctx, R);
    await ctx.route('**/voice/ev.js', r => r.fulfill({body: fs.readFileSync(path.join(ROOT, 'static/voice/ev.js')), contentType: 'text/javascript'}));
    await ctx.route('**/l/ad_ny_*.webp', r => r.fulfill({body: fs.readFileSync(path.join(ROOT, 'landing', path.basename(new URL(r.request().url()).pathname))), contentType: 'image/webp'}));
    const A = [{id: 7, t: fs.readFileSync(path.join(ROOT, 'announce/2027-01-dipfunded/uz.txt'), 'utf8').trim(), b: "🎁 Sovg'ani ochish", u: 'https://dipfunded.com/gifts', img: '/l/ad_ny_uz.webp'}, {id: 8, t: '<img src=x onerror=1>', b: '', u: 'javascript:1', img: ''}];
    await ctx.route('**/api/app/msgs', r => { const d = JSON.parse(r.request().postData()); Q.push(d.seen); const i = A.findIndex(x => x.id == d.seen); if (i >= 0) A.splice(i, 1); r.fulfill({body: JSON.stringify({m: A[0] || null}), contentType: 'application/json'}) });
    await p.goto('http://x.test' + url); await p.waitForTimeout(800);
    await p.evaluate(() => { ['yrv', 'adm'].forEach(k => { const e = document.getElementById(k); if (e) e.remove() }); if (window.S) S.yrs = false; const d = document.createElement('div'); d.id = 'prow'; document.body.appendChild(d); window.extOpen = window.openLink = u => (window.__o = window.__o || []).push(u) });
    await p.waitForTimeout(7000); const wait = Q.length; await p.evaluate(() => document.getElementById('prow').remove()); await p.waitForSelector('#tcmsg', {timeout: 9000}).catch(() => {}); await p.waitForTimeout(600);
    if (process.env.SHOT) await p.screenshot({path: process.env.SHOT + '/m' + dev[0] + '.png'});
    const g = await p.evaluate(async () => { const o = document.getElementById('tcmsg'); if (!o) return null; const r = o.getBoundingClientRect(), fit = r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight && o.querySelector('.go').getBoundingClientRect().bottom <= r.bottom; o.querySelector('.go').click(); await new Promise(z => setTimeout(z, 500));
      const q = document.getElementById('tcmsg'), safe = q && !q.querySelector('.tx *') && !q.querySelector('.go') && !q.querySelector('img'); if (q) q.querySelector('.no').click(); await new Promise(z => setTimeout(z, 500)); return [fit, window.__o, safe, !document.getElementById('tcmsg')] });
    check(`731: ommaviy xabar ${url} (${JSON.stringify(g)}; so'rovlar ${Q})`, wait == 0 && g && g[0] && g[1].join() == 'https://dipfunded.com/gifts' && g[2] && g[3] && Q.join() == '0,7,8' && !errs.length);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | ')); await ctx.close();
  }
  // 734: narx shkalasi qo'lda surilgandan keyin boshqa aktiv ochilsa — shkala yangi aktiv narxiga moslashadi (telefon va kompyuter)
  for (const [nm, dev] of [['telefon', devices['iPhone 13']], ['kompyuter', {viewport: {width: 1280, height: 800}}]]) {
    const ctx = await b.newContext({...dev}); const p = await ctx.newPage(); const errs = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, []);
    await p.goto('http://x.test/app'); await p.waitForTimeout(1000);
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); try { localStorage.setItem('tc_tut', '1') } catch (e) {}
      var a0 = window.api, H = 3600e3, n0 = Math.floor(Date.now() / H) * H;
      window.api = function (k, a) { if (k != 'dfcandles') return a0.apply(this, arguments); if (a.before) return Promise.resolve({tf: a.tf, c: [], src: 'binance'});
        var P = {BTC: 49500, DASH: 31, PEPE: 0.0000071}[a.sym] || 1, c = []; for (var i = 0; i < 120; i++) { var v = P * (1 + Math.sin(i / 7) * .02); c.push([n0 - (119 - i) * H, v, v * 1.004, v * .996, v * 1.001, 10]) }
        return Promise.resolve({tf: a.tf, c: a.live ? c.slice(-3) : c, src: 'binance', inc: !!a.live}) };
      chTerm('BTC') });
    await p.waitForTimeout(1500);
    const drag = async () => { const r = await p.evaluate(() => { const r = LW.el.getBoundingClientRect(); return [r.right - 18, r.top + r.height * .35, r.height] });
      await p.mouse.move(r[0], r[1]); await p.mouse.down(); await p.mouse.move(r[0], r[1] + r[2] * .12, {steps: 5}); await p.mouse.move(r[0], r[1] + r[2] * .2, {steps: 5}); await p.mouse.up(); await p.waitForTimeout(150); return p.evaluate(() => lwAuto()) };
    const see = async s => { await p.evaluate(s => wlGo(s, null, 'bn'), s); await p.waitForTimeout(900);
      return p.evaluate(() => { const h = LW.el.getBoundingClientRect().height, y = LW.se.priceToCoordinate(+LW.g.c[LW.g.c.length - 1][4]); return lwAuto() && y > 0 && y < h }) };
    const o = []; for (const s of ['DASH', 'PEPE', 'BTC']) { const off = await drag(); o.push([s, off, await see(s)]) }
    if (process.env.SHOT) await p.screenshot({path: process.env.SHOT + '/734' + nm + '.png'}); await ctx.close();
    check(`734: aktiv almashganda narx shkalasi moslashadi, ${nm} ${JSON.stringify(o)}`, o.every(x => x[1] === false && x[2] === true) && !errs.length);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | '));
  }
  // 716: replay — indikatorlar va server qatlamlari to'xtagan shamdan keyingisini chizmaydi (kechikib kelgan javobda ham)
  {
    const ctx = await b.newContext({...devices['iPhone 13']}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(1000);
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove();
      ['tpoNeed', 'bubNeed', 'fpNeed', 'hmNeed', 'obwNeed', 'oaiNeed'].forEach(k => window[k] = () => {}); try { localStorage.setItem('tc_tut', '1') } catch (e) {}
      indLSave(['ema', 'ich', 'tpo', 'bub', 'obw', 'oai'].map((t, i) => ({id: 'r' + i, t, on: 1, p: Object.assign({}, INDC[t].p, t == 'ich' ? {tk: 3, kj: 5, sb: 8} : t == 'ema' ? {len: 3} : {})}))); chTerm('CC') });
    await p.waitForTimeout(1500);
    const f = async rp => p.evaluate(async rp => {
      const g = LW.g, C = g.c, H = 3600e3; LW.tpD = {c: []}; for (let t = C[0][0]; t < C[49][0] + H; t += H / 2) LW.tpD.c.push([t, 0.0708, 0.0695]);
      LW.bbD = {b: C.map((c, i) => [c[0] + 6e5, 0.07, 100 + i, .9])}; LW.obwD = [[0.0699, 5], [0.0703, 5]]; LW.oaD = {zones: [], mtf: {}};
      if (rp) { rpStart(g, C[12][0] / 1000); indApply(true); lwVdRefresh() } LW.ch.timeScale().setVisibleLogicalRange({from: 0, to: 58}); await new Promise(z => setTimeout(z, 500)); LW.dv++; drDraw(); ofCv(drPlot()); await new Promise(z => setTimeout(z, 200));
      const day = Math.floor(C[12][0] / 864e5 + 1) * 864e5, bar = drX(C[11][0] / 1000) - drX(C[10][0] / 1000), x12 = drX(C[12][0] / 1000);
      const ink = (k, x) => { const c = LW[k]; if (!c || c.style.display == 'none') return -1; const d = devicePixelRatio, X = Math.ceil(x * d), w = c.width - X; if (w < 1) return 0; const a = c.getContext('2d').getImageData(X, 0, w, c.height).data; let n = 0; for (let i = 3; i < a.length; i += 4) if (a[i]) n++; return n };
      const xd = x12 + (day - C[12][0]) / H * bar, em = (LW.indSer.filter(z => z.x.t == 'ema')[0].s[0].data()).filter(z => z.value != null);
      return {tpo: ink('hc3', xd + 3), bub: ink('hc4', x12 + 3 * bar + 12), oai: ink('hc8', 0), ema: em[em.length - 1].time - C[12][0] / 1000, obw: obwSvg(drPlot()).length, rows: LW.rt.length}
    }, rp);
    const a = await f(0), z = await f(1); if (process.env.SHOT) await p.screenshot({path: process.env.SHOT + 'r.png'}); await ctx.close();
    check(`716: replay kelajakni ko'rsatmaydi (oddiy ${JSON.stringify(a)} → replay ${JSON.stringify(z)})`,
      a.tpo > 0 && a.bub > 0 && a.ema > 0 && a.obw > 0 && z.tpo == 0 && z.bub == 0 && z.ema == 0 && z.obw == 0 && z.oai <= 0 && z.rows == 13 && !errs.length);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | '));
  }
  // 721/722: «Odamchalar» — har qatorda bitimlarning aniq soni (server `ppl`), masshtab yozuvi; aniq ma'lumot bo'lmasa odamcha yo'q, sababi yoziladi
  {
    const ctx = await b.newContext({viewport: {width: 1300, height: 850}}); const p = await ctx.newPage(); const errs = [], R = [];
    p.on('pageerror', e => errs.push(e.message)); await ctx.addInitScript(TG); await route(ctx, R);
    await p.goto('http://x.test/app'); await p.waitForTimeout(1000);
    await p.evaluate(() => { var a = document.getElementById('adm'); if (a) a.remove(); chTerm('CC') }); await p.waitForTimeout(1500); ctx.noC = 1;
    const t = await p.evaluate(async () => { const g = LW.g, W = window.__W = ms => new Promise(r => setTimeout(r, ms)); let v = 100, s = 7; const rnd = () => (s = s * 16807 % 2147483647) / 2147483647, C = [], t0 = Math.floor(Date.now() / 3600e3) * 3600e3 - 299 * 3600e3;
      for (let i = 0; i < 300; i++) { const o = v, tr = i < 110 ? 0 : i < 130 ? .9 : 0; v += (rnd() - .5) * 1.2 + tr - (v - (i < 110 ? 100 : 118)) * .06; const q = 50 + rnd() * 100; C.push([t0 + i * 3600e3, o, Math.max(o, v) + rnd() * .5, Math.min(o, v) - rnd() * .5, v, q, q * (.3 + .4 * rnd())]) }
      const f = .0701701 / v; C.forEach(c => { for (let i = 1; i < 5; i++) c[i] *= f }); lwFs(true); await W(500); g.c = C; g.rp = null; LW.dk = ''; lwData(g); indLSave([]); indApply(true); LW.ch.timeScale().setVisibleLogicalRange({from: 60, to: 420}); await W(300);
      const cnt = h => (h.match(/M/g) || []).length / 2, by = c => { let n = 0; document.querySelectorAll('.vpp').forEach(e => { if (e.getAttribute('fill') == c) n += cnt(e.getAttribute('d')) }); return n }, tx = window.__tx = () => [...document.querySelectorAll('.vpn')].map(e => e.textContent), P = drPlot();
      drAdd({k: 'vp', a: {t: C[60][0] / 1000, p: .065}, s0: {vt: 'ppl'}}); LW.dv++; drDraw(); const ld = tx(), n0 = by('#c2f23a'); await W(900); ld.push(tx()[0]); await W(2300); const D = drGet(), d = D[D.length - 1], S2 = drS(d);
      const V = drVP(d.a.t, S2).pp, T = tx(), nb = by('#c2f23a'), ns = by('#ff5c5c'), sum = k => V.B.reduce((a, b) => a + b[k], 0), un = +((T.join('|').match(/1 odamcha = ([\d ]+)/) || [])[1] || '0').replace(/ /g, ''),
        t1 = performance.now(); for (let i = 0; i < 20; i++) vpSvg(drVP(d.a.t, S2), 0, P.w, P.w * .3, S2, P); const ms = (performance.now() - t1) / 20;
      let rb = 0, rs = 0; T.forEach(x => { const m = x.match(/^([\d ]+) · ([\d ]+)$/); if (m) { rb += +m[1].replace(/ /g, ''); rs += +m[2].replace(/ /g, '') } });
      const q = [t0 + 60 * 3600e3, t0 + 300 * 3600e3 - 1];
      drSet(d.id, 0); await W(200); const sel = /Odamchalar/.test(document.getElementById('lwset').innerHTML); setClose(true); LW.sel = null; LW.dv++; drDraw();
      return {ld, n0, nb, ns, un, eb: sum('nb') / un, es: sum('ns') / un, rb, rs, sb: sum('nb'), ss: sum('ns'), ms, sel, q, T: T.slice(-2)} });
    if (process.env.SHOT) { await p.waitForTimeout(300); await p.screenshot({path: process.env.SHOT + 'p1.png'}) }
    const rq = R.filter(x => x[0] == 'ppl').map(x => x[1]);
    check(`722: qatordagi sonlar yig'indisi aniq (${t.rb}/${t.sb}, ${t.rs}/${t.ss}); odamcha ${t.nb}+${t.ns}, kutilgan ${t.eb.toFixed(0)}+${t.es.toFixed(0)}, 1 = ${t.un}, ${t.ms.toFixed(1)} ms`,
      t.rb == t.sb && t.rs == t.ss && t.un > 0 && Math.abs(t.nb - t.eb) < 15 && Math.abs(t.ns - t.es) < 15 && t.nb + t.ns > 50 && t.ms < 15 && t.sel);
    check(`722: yuklanguncha odamcha yo'q (${t.ld}), so'rov oralig'i aniq shamlar, ${rq.length} ta so'rov`, t.n0 == 0 && /yuklanmoqda…,.*43%/.test(t.ld.join()) && rq.length == 2 && rq[0].t1 == t.q[0] && rq[0].t2 == t.q[1] && rq[0].src == 'binance');
    const u = await p.evaluate(async () => { const g = LW.g, W = __W, n = () => document.querySelectorAll('.vpp').length, D = drGet(), k = D[0];
      g.src = 'x:by:s'; LW.dv++; drDraw(); await W(100); const na = [n(), __tx().join(), document.querySelectorAll('#lwfsc svg line[stroke="#ffc83d"]').length]; g.src = 'binance';
      const c0 = g.c[0][0]; k.a.t = c0 / 1000; for (let i = 0; i < 260; i++) g.c.unshift([c0 - (i + 1) * 3600e3, .07, .0701, .0699, .07, 1, .5]); k.a.t = g.c[0][0] / 1000; LW.dk = ''; lwData(g); LW.dv++; drDraw(); await W(1200); const big = [n(), __tx().join()];
      D.length = 0; drSave(); indLSave([{id: 'sv', t: 'svp', on: 1, p: Object.assign({}, INDC.svp.p, {vt: 'ppl'})}]); indApply(true); LW.ch.timeScale().setVisibleLogicalRange({from: 440, to: 570}); LW.dv++; drDraw(); await W(4500); indDlg('sv'); const h = document.getElementById('lwset').innerHTML; setClose(true); return {na, big, sv: n(), h: /Odamchalar/.test(h)} });
    if (process.env.SHOT) { await p.waitForTimeout(300); await p.screenshot({path: process.env.SHOT + 'p2.png'}) } await ctx.close();
    check(`722: boshqa birja — «${u.na[1]}», katta oraliq — «${u.big[1]}», seans ${u.sv}`, u.na[0] == 0 && /faqat Binance spot/.test(u.na[1]) && u.big[0] == 0 && /1 240 000/.test(u.big[1]) && u.sv >= 8 && u.h && !errs.length);
    if (errs.length) console.log('   ', errs.slice(0, 3).join(' | '));
  }
  await b.close();
  console.log('brauzer:', FAIL ? 'XATO ' + FAIL : 'OK');
  process.exit(FAIL ? 1 : 0);
})();
