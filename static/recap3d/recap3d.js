/* 708: yillik sarxisob — 3D rolik (ilova, ochiq havola sahifasi va Stories videosi uchun bitta kod).
   Kirish: `p` — recap.public() nusxasi + p.x (matnlar, recap.view). Har kadr faqat vaqtga bog'liq (tasodif — urug'li),
   shuning uchun jonli o'ynash, orqaga o'tish va videoga yozish bir xil kadrlarni beradi. */
import * as T from './three-0.170.0.min.js';

const W = 720, H = 1280;                                    // mantiqiy o'lcham; haqiqiy piksellar = W·k × H·k
// 718: 4K 12.5 Mbit/s — ~45 MB (bot faylni 50 MB gacha yuboradi); 20 Mbit/s bilan farqi ko'zga ko'rinmaydi (SSIM 0.9982 / 0.9988)
// video sifati: yuqoridan boshlanadi, qurilma ko'tarmasa yoki juda sekin bo'lsa — keyingisi
export const Q = [{n: '4K · 60 fps', k: 3, fps: 60, br: 12.5e6, q: 2, c: ['avc1.640034', 'avc1.640033', 'hvc1.1.6.L156.B0']},
  {n: '1080p · 60 fps', k: 1.5, fps: 60, br: 8e6, q: 4, c: ['avc1.64002a', 'avc1.4d402a']}, {n: '720p · 30 fps', k: 1, fps: 30, br: 2e6, q: 6, c: ['avc1.4d401f', 'avc1.42e01f', 'avc1.640028']}];
const SLOW = 240;                                          // s: shundan uzoq cho'zilsa sifat pasaytiriladi
const LIME = '#c2f23a', RED = '#ff4d55', INK = '#f5f5f7', MUT = 'rgba(214,218,208,.72)';
const HI = 16, SP = 1.75, BW = 1.12;                       // grafik balandligi, shamlar oralig'i, sham eni
const cl = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, k) => a + (b - a) * k;
const io = k => { k = cl(k); return k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2 };
const eo = k => 1 - Math.pow(1 - cl(k), 4);
const back = k => { k = cl(k); return 1 + 2.4 * Math.pow(k - 1, 3) + 1.4 * Math.pow(k - 1, 2) };
const rnd = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 };
const at = n => new URL(n, import.meta.url).href;

/* 711: tovushlar — bitta sfx.mp3 (sprite): [boshlanish s, uzunlik s, cho'qqi s, balandlik dB]. Manbalar: SFX-LICENSES.txt */
const SFX = {"boom":[0.1,2.6,0.545,-9],"thud":[2.82,0.9,0.175,-11],"sub":[3.84,1.5,0.715,-11],"spin":[5.46,1.6,0.315,-13],"throw":[7.18,2.0,1.035,-13],"end":[9.3,1.25,0.265,-14],"flame":[10.67,1.6,0.525,-15],"fire":[12.39,1.8,0.515,-16],"pop":[14.31,0.35,0.055,-17],"hpop":[14.78,0.25,0.035,-17],"bpop":[15.15,0.6,0.175,-15],"rise":[15.87,0.9,0.185,-18],"shat":[16.89,0.52,0.055,-13],"glass":[17.53,2.0,0.045,-14],"shim":[19.65,2.6,1.545,-20],"coin":[22.37,1.8,0.235,-15],"deep":[24.29,2.3,0.565,-9],"clang":[26.71,0.33,0.025,-19],"rev":[27.16,0.62,0.485,-14]};
let SND = null;
const sound = ac => (SND || (SND = fetch(at('sfx.mp3')).then(r => { if (!r.ok) throw Error('sfx'); return r.arrayBuffer() }).catch(e => { SND = null; throw e }))).then(b => ac.decodeAudioData(b.slice(0)));

let RES = null;
function resources() {
  return RES || (RES = Promise.all([fetch(at('glyphs.json')).then(r => { if (!r.ok) throw Error('glyphs'); return r.json() }),
    ...[['TC Head', 'unbounded.woff2', '800'], ['TC Text', 'inter.woff2', '600']].map(([n, f, w]) => { const x = new FontFace(n, `url(${at(f)})`, {weight: w}); return x.load().then(y => document.fonts.add(y)) })])
    .then(r => r[0]).catch(e => { RES = null; throw e }));
}

function amount(v, u) {
  const a = Math.abs(v), x = a.toLocaleString('en-US', a >= 1000 ? {maximumFractionDigits: 0} : {minimumFractionDigits: 2, maximumFractionDigits: 2}), s = v > 0 ? '+' : v < 0 ? '−' : '';
  return u == '$' ? s + '$' + x : s + x + '%';
}

export async function mount(canvas, p, opt = {}) {
  const G = await resources(), X = p.x, has = p.n > 0;
  const cx = canvas.getContext('2d');
  const gl = new T.WebGLRenderer({antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: true});
  gl.setPixelRatio(1); gl.toneMapping = T.NeutralToneMapping;
  gl.shadowMap.enabled = true; gl.shadowMap.type = T.PCFSoftShadowMap;
  const sc = new T.Scene(), cam = new T.PerspectiveCamera(40, W / H, .1, 260);
  sc.background = new T.Color('#070806'); sc.fog = new T.Fog('#070806', 40, 120);

  // ── yorug'lik: qora studiyada uchta panel (aks etish), asosiy nur soya bilan
  { const e = new T.Scene(), pan = (c, i, x, y, z, w, h) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({color: new T.Color(c).multiplyScalar(i), side: T.DoubleSide})); m.position.set(x, y, z); m.lookAt(0, 0, 0); e.add(m) };
    e.background = new T.Color('#0b0c0a'); pan('#ffffff', 5, 0, 9, 1, 7, 3); pan('#dfe6ff', 3.2, -9, 2, 1, 2, 9); pan('#ffffff', 1.6, 9, 1, 3, 1.4, 10); pan('#c2f23a', 1.5, 0, -8, -4, 12, 5);
    const g = new T.PMREMGenerator(gl); sc.environment = g.fromScene(e, .03).texture; sc.environmentIntensity = .75; g.dispose() }
  const key = new T.DirectionalLight('#fffaf0', 2.3); key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -.0006; key.shadow.normalBias = .04;
  Object.assign(key.shadow.camera, {left: -13, right: 13, top: 13, bottom: -13, near: 1, far: 70}); sc.add(key, key.target);
  const lamp = new T.PointLight('#ffffff', 0, 16, 1.6); sc.add(lamp);

  const mat = (c, o = {}) => new T.MeshPhysicalMaterial({color: c, roughness: .24, metalness: .12, clearcoat: 1, clearcoatRoughness: .14, ...o});
  const M = {lime: mat('#b2e01f', {emissive: '#8fc40a', emissiveIntensity: .1}), red: mat('#ee2f3c', {emissive: '#ff2030', emissiveIntensity: .12}), ink: mat('#e2e5da', {roughness: .3}),
    dark: mat('#3a3f35', {metalness: .55, roughness: .34}), glow: new T.MeshBasicMaterial({color: '#ffffff', fog: false}),
    glass: mat('#dfe8d2', {transparent: true, opacity: .2, roughness: .04, side: T.DoubleSide, depthWrite: false})};
  const mesh = (g, m, x = 0, y = 0, z = 0) => { const o = new T.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = m !== M.glow && m !== M.glass; return o };
  const box = (w, h, d, r = .07) => { const s = new T.Shape(), a = w / 2 - r, b = h / 2 - r; s.moveTo(-a, -b); s.lineTo(a, -b); s.lineTo(a, b); s.lineTo(-a, b); s.closePath();
    const g = new T.ExtrudeGeometry(s, {depth: d - 2 * r, bevelThickness: r, bevelSize: r, bevelSegments: 3}); g.translate(0, 0, -d / 2 + r); return g };
  const ext = (s, d, r = .08) => { const g = new T.ExtrudeGeometry(s, {depth: d, bevelThickness: r, bevelSize: r, bevelSegments: 4, curveSegments: 20}); g.translate(0, 0, -d / 2); return g };
  const poly = a => { const s = new T.Shape(); a.forEach((q, i) => i ? s.lineTo(...q) : s.moveTo(...q)); s.closePath(); return s };

  // ── hajmli yozuv: Unbounded konturlaridan. Balandlik `h` — bosh harf balandligi; markazlashgan
  function word(str, h, m, depth = .3) {
    const g = new T.Group(), k = h / 700; let x = 0;
    for (const ch of String(str)) { const q = G[ch] || G[ch.toUpperCase()]; if (!q) { x += 300; continue }
      const sp = new T.ShapePath(), d = q[1]; let i = 0;
      while (i < d.length) { const o = d[i++]; if (o == 'M') { sp.moveTo(d[i++], d[i++]) } else if (o == 'L') sp.lineTo(d[i++], d[i++]); else if (o == 'Q') sp.quadraticCurveTo(d[i++], d[i++], d[i++], d[i++]); else sp.bezierCurveTo(d[i++], d[i++], d[i++], d[i++], d[i++], d[i++]) }
      if (d.length) { const e = new T.ExtrudeGeometry(sp.toShapes(), {depth: h * depth / k, bevelThickness: 12, bevelSize: 6, bevelOffset: -6, bevelSegments: 2, curveSegments: 7}); const c = mesh(e, m); c.scale.setScalar(k); c.position.x = x * k; g.add(c) }
      x += q[0] }
    g.children.forEach(c => { c.position.x -= x * k / 2; c.userData.x = c.position.x; c.position.z = -h * depth / 2 }); g.userData.w = x * k; return g }

  // ── umumiy muhit: pol to'ri (masofada so'nadi), chang
  const floor = new T.Mesh(new T.PlaneGeometry(400, 400), new T.ShaderMaterial({transparent: true, depthWrite: false, uniforms: {c: {value: new T.Color(LIME)}, o: {value: new T.Vector3()}, a: {value: 1}, k: {value: 1}},
    vertexShader: 'varying vec3 w;void main(){vec4 q=modelMatrix*vec4(position,1.);w=q.xyz;gl_Position=projectionMatrix*viewMatrix*q;}',
    fragmentShader: 'varying vec3 w;uniform vec3 c,o;uniform float a,k;float g(float s,float t){vec2 q=w.xz/s;vec2 d=abs(fract(q-.5)-.5)/fwidth(q);return 1.-min(min(d.x,d.y)/(t*k),1.);}void main(){float r=distance(w.xz,o.xz);float f=exp(-r*r/900.);float n=exp(-r*r/26.);gl_FragColor=vec4(mix(c,vec3(1.),n*.4),(g(1.75,1.3)*.2+g(8.75,1.6)*.3+n*.16)*f*a);}'}));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -1.2; sc.add(floor);
  const shade = new T.Mesh(new T.PlaneGeometry(200, 200), new T.ShadowMaterial({opacity: .5})); shade.rotation.x = -Math.PI / 2; shade.position.y = -1.19; shade.receiveShadow = true; sc.add(shade);
  const dustG = new T.BufferGeometry(); { const r = rnd(7), a = []; for (let i = 0; i < 420; i++) a.push((r() - .5) * 60, r() * 34 - 1, (r() - .5) * 60); dustG.setAttribute('position', new T.Float32BufferAttribute(a, 3)) }
  const dot = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), q = g.createRadialGradient(64, 64, 0, 64, 64, 64); q.addColorStop(0, 'rgba(255,255,255,1)'); q.addColorStop(.18, 'rgba(255,255,255,.55)'); q.addColorStop(.5, 'rgba(255,255,255,.12)'); q.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = q; g.fillRect(0, 0, 128, 128); return new T.CanvasTexture(c) })();
  const dust = new T.Points(dustG, new T.PointsMaterial({map: dot, size: .22, transparent: true, opacity: .55, depthWrite: false, blending: T.AdditiveBlending})); sc.add(dust);
  const halo = (c, s) => { const o = new T.Sprite(new T.SpriteMaterial({map: dot, color: c, transparent: true, depthWrite: false, blending: T.AdditiveBlending, fog: false})); o.scale.setScalar(s); return o };
  const orb = new T.Group(), orbH = halo(LIME, 4.4); orb.add(mesh(new T.SphereGeometry(.3, 24, 16), M.glow), orbH); sc.add(orb);

  // ── parchalar va zarba halqalari: t0 dan beri o'tgan vaqtning funksiyasi
  function burst(n, seed, m, size, pow, geo) { const r = rnd(seed), o = new T.InstancedMesh(geo || new T.TetrahedronGeometry(size, 0), m, n), P = []; o.frustumCulled = false; o.castShadow = true;
    for (let i = 0; i < n; i++) { const a = r() * 6.283, q = .35 + r() * .9; P.push([Math.cos(a) * q, .25 + r() * 1.25, Math.sin(a) * q, r() * 6, r() * 6, .45 + r() * .9]) }
    const d = new T.Object3D(); o.upd = (s, fl) => { o.visible = s > 0 && s < 2.2; if (!o.visible) return; for (let i = 0; i < n; i++) { const v = P[i], e = 1 - Math.exp(-2.4 * s); let y = v[1] * pow * e - 7 * s * s;
      if (y < fl) y = fl; d.position.set(v[0] * pow * e, y, v[2] * pow * e); d.rotation.set(v[3] + s * 7 * v[5], v[4] + s * 5, 0); d.scale.setScalar(v[5] * cl((2.2 - s) * 1.4)); d.updateMatrix(); o.setMatrixAt(i, d.matrix) } o.instanceMatrix.needsUpdate = true }; return o }
  const ring = c => { const o = new T.Mesh(new T.RingGeometry(.93, 1, 72), new T.MeshBasicMaterial({color: c, transparent: true, side: T.DoubleSide, depthWrite: false, blending: T.AdditiveBlending})); o.rotation.x = -Math.PI / 2; o.upd = s => { o.visible = s > 0 && s < .9; o.scale.setScalar(.6 + 9 * eo(s / .9)); o.material.opacity = cl(1 - s / .9) }; return o };

  // ── vaqt jadvali
  const act = {}, dur = {in: has ? 2.6 : 3.2, run: 5.8, all: 2.4, res: 3.1, top: 3.1, hit: 3.1, rit: 3.1, typ: 3.4, end: 2.4}; { let z = 0; for (const n of has ? Object.keys(dur) : ['in', 'typ', 'end']) act[n] = [z, z += dur[n]] }
  const CH = Object.fromEntries(X.ch.map((c, i) => [c[0], {n: i + 1, name: c[1], cells: c[2]}])), CN = X.ch.length; CH.all = CH.run;
  const LEN = act.end[1], k_ = (n, t) => (t - act[n][0]) / (act[n][1] - act[n][0]);

  // 1) yil raqami
  const gIn = new T.Group(); { const y = word(p.y, 3.1, M.lime, .42); y.scale.setScalar(Math.min(1, 9.4 / y.userData.w)); y.position.y = .2; gIn.add(y); gIn.y = y } sc.add(gIn);

  // 2) yil shamlari
  const gCh = new T.Group(); sc.add(gCh); const C = [], hits = []; let run = null;
  const cxAt = i => (i - 5.5) * SP;
  if (has) {
    const unit = box(BW, 1, BW, .05), wick = new T.CylinderGeometry(.075, .075, 1, 10), idx = p.c.map((c, i) => c ? i : -1).filter(i => i >= 0), a = idx[0], b = idx[idx.length - 1], n = b - a + 1, L = act.run[1] - act.run[0] - .25;
    for (let i = 0; i < 12; i++) { const c = p.c[i], g = new T.Group(); g.position.x = cxAt(i);
      const lb = word(X.mon[i], .36, i == p.bm ? M.lime : M.dark, .3); lb.position.set(0, -1.18, 1.7); lb.rotation.x = -.5; lb.scale.setScalar(Math.min(1, 1.55 / lb.userData.w)); g.add(lb);
      gCh.add(g); if (!c) continue;
      const v = c.map(q => q * HI), up = v[3] >= v[0], pts = up ? [v[0], v[2], v[1], v[3]] : [v[0], v[1], v[2], v[3]], bm = mesh(unit, up ? M.lime : M.red), wm = mesh(wick, up ? M.lime : M.red); g.add(bm, wm);
      const t0 = act.run[0] + (i - a) / n * L, d = L / n; C[i] = {v, up, pts, bm, wm, t0, d};
      const mv = (v[3] - v[0]) / HI; if (mv < -.13 || i == p.bm) hits.push({t: t0 + d * .8, x: cxAt(i), y: v[3], up: mv > 0}) }
    // sham ichidagi yo'l: ochilish → bir chekka → ikkinchi chekka → yopilish
    const seg = (q, k) => { const s = cl(k / .85) * 3, i = Math.min(2, Math.floor(s)); return mix(q[i], q[i + 1], io(s - i)) };
    run = {a, b, n, L, seg, pos(t) { const s = cl((t - act.run[0]) / L, 0, .99999) * n, i = a + Math.floor(s), f = s % 1, x = mix(cxAt(i) - SP / 2, cxAt(i) + SP / 2, f); let c = C[i], j = i; if (!c) { while (j > a && !C[j]) j--; return [x, C[j].v[3], i, f] } return [x, seg(c.pts, f), i, f] },
      smooth(t) { let x = 0, y = 0, k = 0; for (let d = -.42; d < .43; d += .07) { const q = this.pos(t + d); x += q[0]; y += q[1]; k++ } return [x / k, y / k] }};
    const P = []; for (let i = 0; i <= 300; i++) { const q = run.pos(act.run[0] + i / 300 * L); P.push(new T.Vector3(q[0], q[1], BW / 2 + .5)) }
    const tg = new T.TubeGeometry(new T.CatmullRomCurve3(P), 600, .055, 6); run.tube = new T.Mesh(tg, new T.MeshBasicMaterial({color: '#ffffff', transparent: true, opacity: .8})); gCh.add(run.tube);
    const zero = mesh(new T.BoxGeometry(12 * SP + 2, .05, .05), new T.MeshBasicMaterial({color: '#cfd4c6', transparent: true, opacity: .5}), 0, p.z * HI, -BW / 2 - .3); gCh.add(zero);
    hits.forEach((h, i) => { h.b = burst(h.up ? 60 : 80, 31 + i, h.up ? M.lime : M.glass, h.up ? .15 : .34, h.up ? 5 : 6.5); h.r = ring(h.up ? LIME : RED); h.b.position.set(h.x, h.y, BW / 2 + .4); h.r.position.copy(h.b.position); if (!h.up) { h.b.material = M.red; h.b2 = burst(46, 77 + i, M.glass, .55, 5); h.b2.position.copy(h.b.position); gCh.add(h.b2) } gCh.add(h.b, h.r) }) }

  // 3) aniqlik halqasi: 48 bo'lak, foydali ulush — lime, zarar — qizil
  const gRe = new T.Group(), gTp = new T.Group(), gHi = new T.Group(), gRi = new T.Group(); sc.add(gRe, gTp, gHi, gRi);
  const blk = [], pods = [], cols = []; let rn = null, duo = [];
  if (has) {
    const u = box(.46, 1.5, .9, .06); for (let i = 0; i < 48; i++) { const a = Math.PI / 2 - i / 48 * 6.28318, g = new T.Group(), b = mesh(u, i < Math.round(p.wr / 100 * 48) ? M.lime : M.red); g.position.set(Math.cos(a) * 4.3, Math.sin(a) * 4.3, 0); g.rotation.z = a - Math.PI / 2; g.add(b); gRe.add(g); blk.push(b) }
    rn = word(p.wr + '%', 1.75, M.ink, .4); rn.scale.setScalar(Math.min(1, 5.6 / rn.userData.w)); rn.position.y = -.85; gRe.add(rn);
    // 4) uchlik: ustun — savdolar soni, tepasida juftlik nomi o'yilgan tanga
    const mxn = p.top[0][1]; p.top.forEach((q, i) => { const x = [0, -3, 3][i], h = 1.2 + 4.2 * q[1] / mxn, g = new T.Group(), c = mesh(box(2.4, h, 2.4, .1), i ? M.dark : M.lime, 0, h / 2, 0), n = word(q[1], .72, i ? M.ink : M.dark, .2); n.scale.setScalar(Math.min(1, 1.9 / n.userData.w)); n.position.set(0, h - 1.05, 1.24);
      const co = new T.Group(), rim = mesh(new T.CylinderGeometry(1.12, 1.12, .34, 56), i ? M.ink : M.lime), rt = mesh(new T.TorusGeometry(1.1, .1, 12, 72), i ? M.dark : M.ink); rim.rotation.x = Math.PI / 2; co.add(rim, rt); for (const z of [1, -1]) { const w = word(q[0].replace(/(USDT|USDC)$/, '').slice(0, 9), .62, M.dark, .16); w.scale.setScalar(Math.min(1, 1.7 / w.userData.w)); w.position.set(0, -.3 * w.scale.x, z * .2); w.rotation.y = z > 0 ? 0 : Math.PI; co.add(w) }
      g.position.x = x; g.add(c, n, co); gTp.add(g); pods.push({g, c, n, co, h, i}) });
    // 5) zarba: nol sathidan yuqoriga eng yaxshi, pastga eng og'ir savdo (balandliklar nisbati haqiqiy)
    const mk = (e, r, m, x, d) => { if (!e) return; const h = Math.max(.7, 5.4 * r), g = new T.Group(), c = mesh(box(2.3, h, 2.3, .12), m, 0, d * h / 2, 0), n = word(e[0].replace(/(USDT|USDC)$/, '').slice(0, 9), .8, M.ink, .3); n.scale.setScalar(Math.min(1, 3 / n.userData.w)); n.position.set(0, d * h + (d > 0 ? .55 : -1.3), 0); const b = burst(d > 0 ? 70 : 90, d > 0 ? 11 : 12, d > 0 ? M.lime : M.red, .24, 6), q = ring(d > 0 ? LIME : RED); b.position.y = q.position.y = d * .2; g.position.x = p.best && p.worst ? x : 0; g.add(c, n, b, q); gHi.add(g); duo.push({g, c, n, b, q, h, d, t: d > 0 ? .35 : .95}) };
    mk(p.best, p.bw, M.lime, -1.9, 1); mk(p.worst, p.wb, M.red, 1.9, -1); gHi.add(mesh(box(11, .1, 4.4, .03), M.glass));
    // 6) hafta ritmi: 7 ustun — hafta kunlari bo'yicha savdolar
    const mw = Math.max(...p.wd), bi = p.wd.indexOf(mw); p.wd.forEach((v, i) => { const h = .3 + 6 * v / mw, g = new T.Group(), c = mesh(box(1.02, 1, 1.02, .05), i == bi ? M.lime : M.ink), w = word(X.wd[i], .5, i == bi ? M.lime : M.ink, .3); w.scale.setScalar(Math.min(1, 1.15 / w.userData.w)); w.position.set(0, .06, 2); g.position.x = (i - 3) * 1.42; g.add(c, w); gRi.add(g); cols.push({c, h}) }) }

  // 7) treyder turi: belgi + hajmli nom
  const EM = {
    observer(g) { const e = new T.Group(); e.add(mesh(new T.SphereGeometry(1.4, 48, 32), M.ink)); const i = mesh(new T.CylinderGeometry(.78, .78, .2, 48), M.lime, 0, 0, 1.38); i.rotation.x = Math.PI / 2; const u = mesh(new T.CylinderGeometry(.36, .36, .26, 32), M.dark, 0, 0, 1.42); u.rotation.x = Math.PI / 2; e.add(i, u, mesh(new T.SphereGeometry(.12, 12, 12), M.glow, .22, .24, 1.62)); g.add(e);
      const s = new T.Shape(), h = new T.Path(), al = (q, w, k) => { q.moveTo(-w, 0); q.quadraticCurveTo(0, k, w, 0); q.quadraticCurveTo(0, -k, -w, 0) }; al(s, 3, 3.9); al(h, 2.6, 3.2); s.holes.push(h); g.add(mesh(ext(s, .4, .06), M.lime, 0, 0, .5));
      return t => { e.rotation.set(Math.sin(t * 1.7) * .2, Math.sin(t * 2.3) * .5, 0); g.rotation.set(0, Math.sin(t * 1.1) * .4, 0) } },
    rookie(g) { const lf = () => { const s = new T.Shape(); s.moveTo(0, 0); s.quadraticCurveTo(.3, .95, 1.5, .9); s.quadraticCurveTo(1.3, -.1, 0, 0); return ext(s, .1, .05) }; const c = mesh(box(1.1, 1.9, 1.1), M.lime, 0, -.9, 0), a = mesh(lf(), M.lime, 0, .85, 0), b = mesh(lf(), M.lime, 0, .6, 0); b.scale.x = -.8; g.add(c, mesh(new T.CylinderGeometry(.08, .08, 1.5, 10), M.ink, 0, .5, 0), a, b);
      return t => { a.rotation.z = Math.sin(t * 3) * .12; b.rotation.z = -Math.sin(t * 3 + 1) * .12; g.rotation.y = t * .9 } },
    sniper(g) { const r = [2, 1.35, .7].map((q, j) => { const o = mesh(new T.TorusGeometry(q, .13, 14, 80), j == 1 ? M.ink : M.lime, 0, 0, j * .35); g.add(o); return o }); [0, 1, 2, 3].forEach(i => { const o = mesh(box(.16, .9, .16, .03), M.ink); o.position.set(Math.cos(i * Math.PI / 2) * 2.1, Math.sin(i * Math.PI / 2) * 2.1, 0); o.rotation.z = i * Math.PI / 2 + Math.PI / 2; g.add(o) });
      const h = halo(LIME, 2.4); h.position.z = .9; g.add(mesh(new T.SphereGeometry(.24, 24, 16), M.glow, 0, 0, .9), h); return t => { r.forEach((o, j) => o.position.z = j * .35 + Math.sin(t * 3 + j) * .12); g.rotation.set(Math.sin(t * 1.3) * .2, Math.sin(t * 1.7) * .55, 0) } },
    machine(g) { const gear = (R, n, m) => { const s = new T.Shape(), q = n * 4; for (let i = 0; i <= q; i++) { const a = i / q * 6.2832, r = i % 4 < 2 ? R : R * .8; i ? s.lineTo(Math.cos(a) * r, Math.sin(a) * r) : s.moveTo(r, 0) } const h = new T.Path(); h.absarc(0, 0, R * .34, 0, 6.2832, true); s.holes.push(h); return mesh(ext(s, .55, .07), m) };
      const a = gear(1.65, 12, M.lime), b = gear(1.1, 8, M.ink); a.position.set(-.75, -.45, 0); b.position.set(1.3, 1.02, 0); g.add(a, b); return t => { a.rotation.z = t * 1.2; b.rotation.z = -t * 1.8 + .2; g.rotation.set(-.12, Math.sin(t * 1.2) * .5, 0) } },
    hunter(g) { const bow = mesh(new T.TorusGeometry(2, .12, 14, 60, 2.3), M.ink); bow.rotation.z = -1.15; bow.position.x = -.7; const y = Math.sin(1.15) * 2, x = Math.cos(1.15) * 2 - .7; const st = mesh(new T.CylinderGeometry(.025, .025, 2 * y, 6), M.glow, x, 0, 0); const ar = new T.Group(), s = mesh(new T.CylinderGeometry(.075, .075, 3.4, 12), M.lime), h = mesh(new T.ConeGeometry(.3, .75, 20), M.lime, 0, 2, 0); ar.add(s, h); ar.rotation.z = -Math.PI / 2; g.add(bow, st, ar); return t => { ar.position.x = .35 + Math.sin(t * 2.6) * .28; g.rotation.set(.1, Math.sin(t * 1.4) * .5, .55) } },
    marathon(g) { const b = [0, 1, 2, 3, 4].map(i => { const h = .7 + i * .72, o = mesh(box(.78, h, 1), i == 4 ? M.lime : M.ink, (i - 2) * .92, h / 2 - 1.9, 0); g.add(o); return o }), s = new T.Group(); s.add(mesh(new T.SphereGeometry(.3, 24, 16), M.glow), halo(LIME, 2)); g.add(s); return t => { const q = (t * 1.6) % 5, i = Math.floor(q), f = q - i; s.position.set((Math.min(4, i + f) - 2) * .92, .7 + Math.min(4, i + (f > .5 ? 1 : 0)) * .72 - 1.6 + Math.sin(f * Math.PI) * .7, 0); g.rotation.set(.18, -.45 + Math.sin(t) * .25, 0) } },
    strategist(g) { const q = [[0, 0], [1.25, 0], [1.25, .28], [1, .42], [.98, .6], [.55, .95], [.42, 1.8], [.4, 2.5], [.72, 2.68], [.72, 2.86], [.46, 2.95], [.62, 3.45], [.78, 3.75], [.5, 3.8], [0, 3.7]].map(v => new T.Vector2(...v)), k = mesh(new T.LatheGeometry(q, 56), M.lime, 0, -2, 0); g.add(k); for (let i = 0; i < 8; i++) { const a = i * .7854; g.add(mesh(new T.SphereGeometry(.14, 16, 12), M.ink, Math.cos(a) * .68, 1.86, Math.sin(a) * .68)) } g.add(mesh(new T.SphereGeometry(.24, 20, 14), M.ink, 0, 2.02, 0), mesh(box(4, .2, 4), M.dark, 0, -2.12, 0)); return t => { g.rotation.set(.16, t * 1.1, 0) } },
    comeback(g) { const c = new T.CatmullRomCurve3([[-2, 1.6, 0], [-1.1, -.2, 0], [-.35, -1.5, 0], [.35, -1.4, 0], [1, .1, 0], [1.75, 1.55, 0]].map(v => new T.Vector3(...v))); const b = mesh(new T.TubeGeometry(c, 90, .22, 16), M.lime), h = mesh(new T.ConeGeometry(.55, 1, 28), M.lime, 2, 2.05, 0); h.rotation.z = -.46; const s = new T.Group(); s.add(mesh(new T.SphereGeometry(.2, 20, 14), M.glow), halo('#ffffff', 1.8)); g.add(b, h, s, mesh(new T.SphereGeometry(.42, 24, 18), M.red, -2, 1.6, 0)); return t => { s.position.copy(c.getPoint((t * .7) % 1)); s.position.z = .34; g.rotation.set(0, Math.sin(t * 1.4) * .6, 0) } },
    believer(g) { const q = [[1.2, -1.7], [1.2, -1.2], [.85, -.55], [.13, 0], [.85, .55], [1.2, 1.2], [1.2, 1.7]].map(v => new T.Vector2(...v)); const s = mesh(new T.ConeGeometry(1, 1, 40), M.lime, 0, -1.15, 0), u = mesh(new T.ConeGeometry(.95, 1, 40), M.lime, 0, .7, 0); u.rotation.x = Math.PI; g.add(mesh(new T.LatheGeometry(q, 56), M.glass), s, u, mesh(new T.CylinderGeometry(.04, .04, 1.4, 8), M.lime, 0, -.4, 0)); [-1.82, 1.82].forEach(y => g.add(mesh(new T.CylinderGeometry(1.5, 1.5, .24, 48), M.ink, 0, y, 0))); [0, 1, 2].forEach(i => g.add(mesh(new T.CylinderGeometry(.08, .08, 3.6, 10), M.dark, Math.cos(i * 2.09) * 1.33, 0, Math.sin(i * 2.09) * 1.33))); return t => { const k = cl(t / 4); u.scale.setScalar(1 - .45 * k); u.position.y = .7 - .2 * k; s.scale.set(1, .6 + .7 * k, 1); s.position.y = -1.7 + (.6 + .7 * k) / 2; g.rotation.set(.12, t * .8, .12) } },
    adrenaline(g) { const b = mesh(ext(poly([[.5, 2.3], [-1.35, -.25], [-.2, -.25], [-.6, -2.3], [1.35, .5], [.15, .5]]), .5, .1), M.lime); g.add(b); const r = [0, 1, 2].map(i => { const o = mesh(new T.TorusGeometry(2.1 + i * .3, .035, 8, 90), i == 1 ? M.ink : M.lime); g.add(o); return o }); return t => { b.rotation.y = Math.sin(t * 2.4) * .7; b.scale.setScalar(1 + .05 * Math.sin(t * 11)); r.forEach((o, i) => o.rotation.set(1.3 + Math.sin(t * 2 + i) * .4, t * (1 + i * .4), 0)) } },
    resilient(g) { const s = new T.Shape(); s.moveTo(0, 2.1); s.quadraticCurveTo(.9, 1.6, 1.75, 1.5); s.quadraticCurveTo(1.85, -.9, 0, -2.2); s.quadraticCurveTo(-1.85, -.9, -1.75, 1.5); s.quadraticCurveTo(-.9, 1.6, 0, 2.1); const a = mesh(ext(s, .4, .12), M.dark), b = mesh(ext(s, .2, .08), M.lime, 0, 0, .3); b.scale.set(.82, .82, 1); g.add(a, b); [[-.6, .7, 0], [0, 1.2, .2], [.6, 1.7, .45]].forEach(q => g.add(mesh(box(.36, q[1], .3, .04), M.ink, q[0], q[2] - .1, .56))); return t => { g.rotation.set(0, Math.sin(t * 1.5) * .65, 0) } }};
  const gTy = new T.Group(), em = new T.Group(); sc.add(gTy); gTy.add(em); const emUpd = (EM[p.type] || EM.observer)(em);
  const nm = X.type.split(' '), rows = []; for (const w of nm) { if (rows.length && (rows[rows.length - 1] + ' ' + w).length <= 9) rows[rows.length - 1] += ' ' + w; else rows.push(w) }
  const names = rows.map(r => word(r, 1.25, M.ink, .34)), ns = Math.min(1, 2 / rows.length, 7.7 / Math.max(...names.map(n => n.userData.w))); names.forEach((n, i) => { n.userData.y = (rows.length > 1 ? -1.35 : -1.75) - i * 1.62 * ns; n.scale.setScalar(ns); gTy.add(n) });
  const tyB = burst(110, 5, M.lime, .13, 8); tyB.position.set(0, 2.3, 0); const tyR = ring(LIME); tyR.position.set(0, 2.3, 0); tyR.rotation.x = 0; gTy.add(tyB, tyR);

  // yakun: brend belgisi (5 sham va chiziq — CLAUDE.md «Logo» o'lchamlari)
  const gEn = new T.Group(); sc.add(gEn); const bars = [[295, 443], [386, 385], [477, 443], [568, 385], [659, 443]].map(([x, y]) => { const k = 1 / 86, o = mesh(box(70 * k, 194 * k, .8, .05), M.lime, (x + 35 - 512) * k, (512 - y - 97) * k + 2.4, 0); o.userData.y = o.position.y; gEn.add(o); return o }), line = mesh(box(553 / 86, .1, .95, .02), M.ink, 0, (512 - 519) / 86 + 2.4, 0); gEn.add(line);

  // ── 2D qatlam: nur yoyilishi (bloom), iz (motion blur), yozuvlar
  const cv = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c };
  const b1 = cv(180, 320), b2 = cv(45, 80), g1 = b1.getContext('2d'), g2 = b2.getContext('2d'), tr = cv(1, 1), gt = tr.getContext('2d');
  let lastT = -1, K = 0;
  /* k — yakuniy kadr, g — 3D qatlam aniqligi (sekin telefonda yozuvlar tiniq qoladi) */
  function size(k, g = k) { K = k; const w = Math.round(W * k), h = Math.round(H * k); if (canvas.width != w) { canvas.width = tr.width = w; canvas.height = tr.height = h } gl.setSize(Math.round(W * g), Math.round(H * g), false); floor.material.uniforms.k.value = g; lastT = -1;
    const m = k > 2 ? 2048 : 1024; if (key.shadow.mapSize.x != m) { key.shadow.mapSize.set(m, m); if (key.shadow.map) { key.shadow.map.dispose(); key.shadow.map = null } } }
  const font = (px, h) => `${h ? 800 : 600} ${px}px "${h ? 'TC Head' : 'TC Text'}", sans-serif`;
  function txt(s, x, y, px, o = {}) { if (!s) return; cx.save(); cx.globalAlpha = o.a == null ? 1 : cl(o.a); cx.textAlign = o.al || 'center'; cx.fillStyle = o.c || INK; cx.font = font(px, o.h); const mw = o.w || W - 96; let q = px; while (q > 16 && cx.measureText(s).width > mw) { q -= 2; cx.font = font(q, o.h) } cx.shadowColor = 'rgba(0,0,0,.75)'; cx.shadowBlur = 16 * K; cx.fillText(s, x, y); cx.restore() }
  function wrap(s, px, w) { cx.font = font(px); const o = []; let l = ''; for (const q of s.split(' ')) { const n = l ? l + ' ' + q : q; if (l && cx.measureText(n).width > w) { o.push(l); l = q } else l = n } o.push(l); return o }

  let idle = 0, amp = 0;                                    // 710: karta turganda jonli tebranish (videoda 0)
  const v3 = new T.Vector3(), look = new T.Vector3();
  function view(px, py, pz, lx, ly, lz, fov, roll = 0, dy = 0) { cam.setViewOffset(W, H, 0, -dy, W, H); { const d = Math.hypot(px - lx, pz - lz), q = Math.sin(idle * .8) * amp; px += q * d * .07; py += Math.sin(idle * .5) * amp * d * .012 } cam.position.set(px, py, pz); look.set(lx, ly, lz); cam.up.set(Math.sin(roll), Math.cos(roll), 0); cam.fov = fov; cam.updateProjectionMatrix(); cam.lookAt(look); cam.updateMatrixWorld(); key.position.set(lx - 9, ly + 15, lz + 10); key.target.position.set(lx, ly, lz); key.target.updateMatrixWorld(); floor.material.uniforms.o.value.set(lx, 0, lz) }
  const scale$ = p.net != null && has ? (() => { let c = null; p.c.forEach(q => { if (q) c = q }); const d = c[3] - p.z; return Math.abs(d) > 1e-6 ? p.net / d : 0 })() : 0;

  function draw(t) {
    t = cl(t, 0, LEN - 1e-4);
    const A = Object.keys(act).find(n => t < act[n][1]), k = k_(A, t), s = t - act[A][0]; let smear = 0;
    gIn.visible = A == 'in'; gCh.visible = A == 'run' || A == 'all'; gTy.visible = A == 'typ'; gEn.visible = A == 'end'; gRe.visible = A == 'res'; gTp.visible = A == 'top'; gHi.visible = A == 'hit'; gRi.visible = A == 'rit'; orb.visible = gCh.visible; lamp.intensity = 0;
    dust.rotation.y = (t + idle) * .03; floor.material.uniforms.c.value.set(LIME); floor.position.y = -1.2; shade.position.y = -1.19;
    if (A == 'in') {
      const q = eo(s / 1.5), out = io((s - (act.in[1] - .42)) / .42); gIn.y.children.forEach((c, i) => { const e = back((s - .12 - i * .11) / .7); c.position.y = mix(9, 0, e); c.rotation.set(mix(-1.2, 0, e), 0, mix(.5, 0, e)) });
      view(mix(-9, 1.1 - s * .55, q), mix(.2, 2.1, q), mix(44, 25, q) - 29 * out, 0, mix(2.6, .55, q), 0, mix(62, 38, q), mix(.35, 0, q), 40); smear = s < .5 ? .5 : out * .75 }
    if (gCh.visible) {
      for (const c of C) { if (!c) continue; const f = (t - c.t0) / c.d, on = f > 0; c.bm.visible = c.wm.visible = on; if (!on) continue; const v = A == 'all' ? c.v[3] : run.seg(c.pts, f); let hi = Math.max(c.v[0], v), lo = Math.min(c.v[0], v); if (f >= .85 || A == 'all') { hi = c.v[1]; lo = c.v[2] } else { const m = cl(f / .85) * 3, w = c.pts.slice(0, Math.floor(m) + 1); hi = Math.max(hi, ...w); lo = Math.min(lo, ...w) }
        const h = Math.max(.16, Math.abs(v - c.v[0])); c.bm.scale.set(1, h, 1); c.bm.position.y = (v + c.v[0]) / 2; c.wm.scale.y = Math.max(.16, hi - lo); c.wm.position.y = (hi + lo) / 2; const cur = v >= c.v[0]; c.bm.material = c.wm.material = cur ? M.lime : M.red }
      const q = run.pos(t), cur = C[q[2]], upc = !cur || q[1] >= cur.v[0], col = upc ? LIME : RED; orb.position.set(q[0], q[1], BW / 2 + .5); orbH.material.color.set(col); orbH.scale.setScalar(4.2 + .5 * Math.sin((t + idle) * 9)); lamp.color.set(col); lamp.position.set(q[0], q[1], 2.6); lamp.intensity = 20; floor.material.uniforms.c.value.set(col);
      { const e = Math.floor(cl((t - act.run[0]) / run.L) * 600), l = 34; run.tube.visible = A == 'run'; run.tube.geometry.setDrawRange(Math.max(0, e - l) * 36, Math.min(e, l) * 36) }
      let shake = 0; for (const h of hits) { const z = t - h.t; h.b.upd(z, -h.y - 1); h.b2 && h.b2.upd(z, -h.y - 1); h.r.upd(z); if (z > 0 && z < .5 && !h.up) shake = Math.max(shake, (1 - z / .5) * .28) }
      const m = run.smooth(t), sw = Math.sin(s * .85 + .4), ox = Math.sin(t * 61) * shake, oy = Math.cos(t * 53) * shake;
      if (A == 'run') { const e = eo(s / .8), dy = m[1]; view(m[0] - 6.2 * sw - 2 + ox, dy + 2.6 + 1.5 * Math.sin(s * .7) + oy, mix(30, 14.5, e) - 2 * Math.sin(s * .5), m[0] + .7 + ox, dy - .1 + oy, 0, 46, .1 * Math.sin(s * .9)); smear = Math.max(s < .35 ? .6 : .12, shake * 2) }
      else { const e = io(s / 1.1), dr = s * .035; view(mix(m[0] - 6, -7 + dr * 40, e), mix(m[1] + 3, 12, e), mix(14, 63, e), mix(m[0], 0, e), mix(m[1], HI / 2 - .8, e), 0, mix(46, 40, e), 0, 6 * e); lamp.intensity = mix(20, 6, e); smear = s < 1 ? .45 : 0 } }
    if (A == 'res') { blk.forEach((b, i) => { const e = back((s - .15 - i * .022) / .5); b.position.y = mix(7, 0, e); b.position.z = mix(5, 0, e) + .16 * Math.sin((t + idle) * 3 - i * .26); b.scale.setScalar(Math.max(.001, cl(e))) }); rn.children.forEach((c, i) => { const f = back((s - .5 - i * .08) / .6); c.position.z = mix(16, -.35, f); c.rotation.x = mix(-1.6, 0, f) }); gRe.rotation.set(-.1, Math.sin(s * 1.1 - 1.2) * .5, 0); gRe.position.y = 5.2; floor.position.y = -1.6; shade.position.y = -1.59;
      view(mix(6, -1.2, eo(k)), mix(9, 6.2, eo(k)), mix(20, 41, eo(s / .8)), 0, 5.2, 0, 38, mix(.2, 0, eo(s / .8)), 38); lamp.position.set(0, 5.2, 4); lamp.color.set(p.up ? LIME : RED); lamp.intensity = 7; smear = s < .4 ? .55 : 0 }
    if (A == 'top') { pods.forEach(q => { const z = s - [.55, .3, .1][q.i], e = eo(z / .7); q.g.visible = z > 0; q.c.scale.y = Math.max(.001, e); q.c.position.y = q.h / 2 * e; q.n.position.y = q.h * e - 1.05; q.n.visible = e > .6; const b = back((z - .35) / .6); q.co.visible = b > 0; q.co.position.y = q.h * e + 1.3 + mix(9, 0, b) + .12 * Math.sin((t + idle) * 2.4 + q.i); q.co.rotation.y = mix(9, 0, eo((z - .3) / 1.5)) + Math.sin((t + idle) * 1.5 + q.i) * .35 }); floor.position.y = shade.position.y = -.01;
      view(mix(-9, 2.4, eo(k)), mix(2.2, 5.6, eo(k)), mix(13, 27, eo(s / .9)), 0, 3.4, 0, 38, mix(-.16, 0, eo(s / .9)), 10); lamp.color.set(LIME); lamp.position.set(0, 6, 5); lamp.intensity = 9; smear = s < .4 ? .55 : 0 }
    if (A == 'hit') { let shk = 0; duo.forEach(q => { const z = s - q.t, e = z > 0 ? 1 - Math.pow(1 - cl(z / .28), 3) : 0; q.g.visible = z > 0; q.c.scale.y = Math.max(.001, e); q.c.position.y = q.d * q.h / 2 * e; q.n.position.y = q.d * q.h * e + (q.d > 0 ? .55 : -1.3); q.b.upd(z - .05, q.d > 0 ? -.1 : -3.6); q.q.upd(z - .05); if (z > 0 && z < .4) shk = Math.max(shk, (1 - z / .4) * .4) }); gHi.position.y = 0; floor.position.y = -8; shade.position.y = -7.99;
      view(mix(9, -2.6, eo(k)) + Math.sin(t * 67) * shk, mix(5, 1.6, eo(k)) + Math.cos(t * 59) * shk, mix(19, 37, eo(s / 1.1)), 0, .2, 0, 38, mix(.18, 0, eo(s / .8)), -10); lamp.color.set(s < .95 ? LIME : RED); lamp.position.set(s < .95 ? -2 : 2, 1, 5); lamp.intensity = 14; smear = Math.max(s < .35 ? .55 : 0, shk) }
    if (A == 'rit') { cols.forEach((q, i) => { const e = back((s - .1 - i * .08) / .6), pu = 1 + .02 * Math.sin((t + idle) * 7 - i * .9), h = Math.max(.05, q.h * cl(e, 0, 1.2) * pu); q.c.scale.y = h; q.c.position.y = h / 2 }); floor.position.y = shade.position.y = -.01;
      view(mix(-11, 3.2, eo(k)), mix(1.6, 6.4, eo(k)), mix(14, 28, eo(s / 1)), 0, 2.6, 0, 38, mix(-.2, 0, eo(s / .9))); lamp.color.set(LIME); lamp.position.set(0, 7, 5); lamp.intensity = 8; smear = s < .4 ? .55 : 0 }
    if (A == 'typ') { const e = back(s / .75); em.position.y = 2.3; em.scale.setScalar(.7 * Math.max(.001, e)); emUpd(s + .35 + idle); names.forEach((n, i) => { n.position.y = n.userData.y; n.children.forEach((c, j) => { const f = eo((s - .35 - i * .14 - j * .035) / .5); c.position.x = c.userData.x; c.position.z = mix(14, 0, f); c.rotation.y = mix(1.4, 0, f); c.visible = f > .01 }) }); tyB.upd(s - .05, -6); tyR.upd(s - .05);
      floor.position.y = -6.4; shade.position.y = -6.39; view(mix(-3.4, 1.6, io(k)), mix(2.4, 1, eo(k)), mix(13, 21.5, eo(s / .7)) + s * .3, 0, -.35, 0, 38, mix(-.12, 0, eo(s / .7)), 40); lamp.color.set('#ffffff'); lamp.position.set(-3, 5, 5); lamp.intensity = 10; smear = s < .4 ? .55 : 0 }
    if (A == 'end') { bars.forEach((b, i) => { const e = back((s - i * .07) / .6); b.position.y = mix(12, b.userData.y, e); b.rotation.y = mix(2.4, 0, e) }); line.scale.x = Math.max(.001, eo((s - .5) / .5)); gEn.rotation.y = 0; floor.position.y = -1.4; shade.position.y = -1.39; view(mix(-5, -1.7, eo(k)), 3.6, 21, 0, .75, 0, 38); smear = s < .35 ? .5 : 0 }
    gl.render(sc, cam);

    // yig'ish: kadr + iz + nur
    const dt = t - lastT, seq = dt > 0 && dt < .12; lastT = t; cx.setTransform(K, 0, 0, K, 0, 0); cx.globalCompositeOperation = 'source-over'; cx.globalAlpha = 1; cx.drawImage(gl.domElement, 0, 0, W, H);
    if (smear > .02 && seq) { cx.globalAlpha = Math.pow(Math.min(.78, smear), dt * 30); cx.drawImage(tr, 0, 0, W, H);   /* iz uzunligi kadr tezligiga bog'liq emas */ cx.globalAlpha = 1 } gt.drawImage(canvas, 0, 0);
    g1.globalCompositeOperation = 'source-over'; g1.drawImage(canvas, 0, 0, 180, 320); g1.globalCompositeOperation = 'multiply'; g1.drawImage(canvas, 0, 0, 180, 320); g2.drawImage(b1, 0, 0, 45, 80);
    cx.globalCompositeOperation = 'lighter'; cx.globalAlpha = .16; cx.drawImage(b1, 0, 0, W, H); cx.globalAlpha = .42; cx.drawImage(b2, 0, 0, W, H); cx.globalCompositeOperation = 'source-over'; cx.globalAlpha = 1;
    { const g = cx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, 'rgba(5,6,4,.72)'); g.addColorStop(.3, 'rgba(5,6,4,0)'); g.addColorStop(.74, 'rgba(5,6,4,0)'); g.addColorStop(1, 'rgba(5,6,4,.8)'); cx.fillStyle = g; cx.fillRect(0, 0, W, H) }

    // yozuvlar (Instagram tugmalari ostida qolmaydi: tepa 180, past 220 px bo'sh)
    const fade = Math.min(1, s / .3, (act[A][1] - t) / .18 + (A == 'end' ? 1 : 0));
    const ch = CH[A]; if (ch) { const e = A == 'all' ? 1 : eo((s - .05) / .35); txt(ch.n + ' / ' + CN, W / 2, 190, 28, {a: e * fade, c: MUT}); txt(ch.name, W / 2, 250 + 16 * (1 - e), 52, {a: e * fade, h: 1}) }
    const cells = d0 => ch.cells.forEach((c, i, L) => { const last = i == L.length - 1 && L.length % 2, x = last ? W / 2 : i % 2 ? W * .73 : W * .27, y = (L.length > 2 ? 930 : 985) + (i >> 1) * 104, f = eo((s - d0 - i * .1) / .4); txt(c[2] != null ? Math.round(c[2] * eo((s - d0) / .8)) + (c[3] || '') : c[1], x, y + 20 * (1 - f), 46, {a: f * fade, h: 1, w: last ? 560 : 306}); txt(c[0], x, y + 37, 26, {a: f * fade, c: MUT, w: last ? 560 : 306}) });
    if (A == 'in') { txt(p.name, W / 2, 392, 62, {a: fade * eo((s - .35) / .4), h: 1}); txt(X.hello, W / 2, 446, 34, {a: fade * eo((s - .5) / .4), c: MUT}); cells(.9) }
    if (A == 'run') { const q = run.pos(t); txt(X.mon[q[2]], W / 2, 336, 64, {a: fade, h: 1, c: LIME}); if (scale$) { v3.copy(orb.position).project(cam); const x = cl((v3.x + 1) / 2 * W, 150, W - 150), y = cl((1 - v3.y) / 2 * H - 54, 390, 1000), v = (q[1] / HI - p.z) * scale$; txt(amount(v, p.unit), x, y, 40, {a: fade, h: 1, c: v >= 0 ? LIME : RED}) } }
    if (A == 'all') cells(.7);
    if (A == 'res') { const e = eo((s - .4) / .4), c = p.up ? LIME : RED; txt(X.head, W / 2, 312, 38, {a: e * fade, c}); if (p.net != null) txt(amount(p.net * eo((s - .5) / .9), p.unit), W / 2, 388, 66, {a: e * fade, h: 1, c}); if (X.note) txt(X.note, W / 2, p.net != null ? 428 : 350, 26, {a: e * fade, c: MUT}); cells(.8) }
    if (A == 'top' || A == 'hit' || A == 'rit') cells(.75);
    if (A == 'typ') { const L = wrap(X.desc, 32, 590); L.forEach((l, i) => txt(l, W / 2, 1000 + i * 44, 32, {a: fade * eo((s - .9) / .4)})) }
    if (A == 'end') { const e = eo((s - .45) / .4), u = X.url || 'tradecontroller.app'; txt(X.cta, W / 2, 790, 42, {a: e, h: 1}); cx.font = font(36); const w = cx.measureText(u).width + 84; cx.globalAlpha = e; cx.fillStyle = LIME; cx.beginPath(); cx.roundRect((W - w) / 2, 850 + 24 * (1 - e), w, 84, 42); cx.fill(); cx.fillStyle = '#0b0c0a'; cx.textAlign = 'center'; cx.fillText(u, W / 2, 905 + 24 * (1 - e)); cx.globalAlpha = 1 }
    if (amp > 0 && t < act[has ? 'run' : 'typ'][0]) txt(X.tap, W / 2, 1150, 28, {a: amp * (.55 + .35 * Math.sin(idle * 3)), c: INK});
    const fl = Object.keys(act).filter(n => n != 'in' && n != 'run' && n != 'all').map(n => act[n][0]).reduce((m, z) => Math.max(m, t >= z ? 1 - (t - z) / .22 : 0), 0); if (fl > 0) { cx.globalAlpha = fl * .7; cx.fillStyle = '#eaffb0'; cx.fillRect(0, 0, W, H); cx.globalAlpha = 1 }
  }

  // ── tovush: har hodisaning zarba vaqti (cho'qqi shu paytga tushadi). d — dB qo'shimcha, r — tezlik (ohang), p — chap/o'ng
  const CUES = (() => { const c = [], a = (t, k, o = {}) => c.push({t, k, ...o}), A0 = n => act[n][0], cut = {};
    a(.42, 'sub'); a(.6, 'thud', {d: -3}); a(.95, 'thud', {d: -4, r: 1.12}); a(act.in[1], 'fire');
    if (has) {
      C.forEach((q, i) => { if (q) a(q.t0 + q.d * .8, i % 2 ? 'hpop' : 'pop', {d: 0, r: .8 + .55 * q.v[3] / HI, p: (i - 5.5) / 9}) });       // ohang natija bilan birga ko'tariladi
      hits.slice(0, 5).forEach((h, i) => { if (h.up) { a(h.t, 'deep', {d: -3}); a(h.t + .5, 'shim') } else { a(h.t, i % 2 ? 'glass' : 'shat', {d: 3}); a(h.t, 'thud', {r: .82, d: -1}) } });
      a(A0('all') + .4, 'spin'); a(A0('res') + .05, 'end'); a(A0('res') + .75, 'rise', {r: .9}); a(A0('res') + 1.3, 'clang'); a(A0('res') + 1.32, 'thud', {d: -4});
      a(A0('top') + .05, 'flame'); a(A0('top') + .45, 'bpop', {p: .4, d: -2}); a(A0('top') + .65, 'bpop', {p: -.4, r: 1.12, d: -2}); a(A0('top') + .95, 'thud'); a(A0('top') + 1.45, 'coin');
      a(A0('hit') + .02, 'throw', {d: -3}); if (p.best) a(A0('hit') + .58, 'boom', {p: -.25}); if (p.worst) { a(A0('hit') + 1.18, 'glass', {p: .3}); a(A0('hit') + 1.18, 'thud', {r: .75, d: 1}) }
      a(A0('rit') + .05, 'spin', {r: 1.15, d: -2}); const mw = Math.max(...p.wd); p.wd.forEach((v, i) => a(A0('rit') + .5 + i * .08, i % 2 ? 'pop' : 'hpop', {d: -1, r: .75 + .7 * v / mw, p: (i - 3) / 5})) }
    a(A0('typ'), 'rev', {d: 1}); a(A0('typ') + .3, 'boom'); a(A0('typ') + .32, 'deep', {d: -3}); a(A0('typ') + 1.5, 'shim', {d: 2});
    a(A0('end') + .05, 'end', {r: .92}); [0, 1, 2, 3, 4].forEach(i => a(A0('end') + .42 + i * .07, 'pop', {r: .85 + i * .1, p: (i - 2) / 5})); a(A0('end') + .95, 'thud', {d: -4}); a(A0('end') + 1.2, 'shim');
    const st = Object.values(act).map(q => q[0]);
    return c.map(q => { const [o, len, pk, g] = SFX[q.k], rt = q.r || 1, w = q.t - pk / rt, z = Math.max(0, ...st.filter(x => x <= q.t + .001).map(x => x - .16));      // bo'lim boshidan erta boshlanmaydi: karta turganda ovoz oldinga o'tib ketmasin
      const s0 = Math.max(w, z); return {s: s0, o: o + (s0 - w) * rt, len: len - (s0 - w) * rt, g: g + (q.d || 0), r: rt, p: q.p || 0} }).filter(q => q.len > .05).sort((x, y) => x.s - y.s) })();
  const hit = (ac, out, buf, q, when) => { const n = ac.createBufferSource(), g = ac.createGain(); n.buffer = buf; n.playbackRate.value = q.r; g.gain.setValueAtTime(0, when); g.gain.linearRampToValueAtTime(Math.pow(10, q.g / 20), when + .006); n.connect(g);
    if (ac.createStereoPanner && q.p) { const e = ac.createStereoPanner(); e.pan.value = q.p; g.connect(e); e.connect(out) } else g.connect(out); n.start(when, q.o, q.len) };
  const bus = ac => { const g = ac.createGain(), c = ac.createDynamicsCompressor(); g.gain.value = 2.1; c.threshold.value = -9; c.knee.value = 6; c.ratio.value = 12; c.attack.value = .002; c.release.value = .12; const e = ac.createGain(); e.gain.value = 1.05; g.connect(c); c.connect(e); e.connect(ac.destination);
    const f = ac.createGain(); f.gain.value = .014; f.connect(g); [[55, 1], [82.4, .5], [110.3, .25]].forEach(([h, v]) => { const o = ac.createOscillator(), k = ac.createGain(); o.frequency.value = h; k.gain.value = v; o.connect(k); k.connect(f); o.start() }); return g };       // ostida juda past bas
  const AU = {on: false, ac: null, out: null, buf: null};

  // ── jonli o'ynash
  const P = {len: LEN, t: 0, playing: false, dead: false, stillAt: act.typ[0] + 2.4, acts: X.ch.map(c => c[0] == 'run' ? [act.run[0], act.all[1]] : c[0] == 'typ' ? [act.typ[0], act.end[1]] : act[c[0]]), busy: false, small: false};
  const LK = cl((canvas.clientWidth || W) * (self.devicePixelRatio || 1) / W, .75, 1.5);      // jonli ko'rinish: ekran aniqligida, 1080p gacha
  /* 710: har bo'lim oxirida to'xtash nuqtasi (yozuvlar so'nishidan oldin) — kadr karta bo'lib turadi, keyingisiga faqat `next` o'tkazadi */
  const stops = (has ? ['in', 'all', 'res', 'top', 'hit', 'rit', 'typ', 'end'] : ['in', 'typ', 'end']).filter(n => n != 'end' || !opt.own).map(n => act[n][1] - (n == 'in' ? .46 : n == 'end' ? .02 : .2));
  P.stops = stops; P.held = false; P.calm = !!opt.calm;
  let raf = 0, prev = 0, slow = 0, seen = 0, odd = 0, stop = 0;
  const stopAt = t => { const i = stops.findIndex(x => x >= t - 1e-6); return i < 0 ? stops.length - 1 : i };
  function loop(now) { if (P.dead || !P.playing) return; raf = requestAnimationFrame(loop); const dt = Math.min(prev ? (now - prev) / 1000 : 0, .1);
    if (P.held && (odd ^= 1)) return;                                                   // kartada yarim tezlik — telefon qizimasin
    prev = now; if (!P.held && dt > .05) slow++; if (++seen == 45 && slow > 22 && !P.small) { P.small = true; size(LK, .6) }        // sekin telefon: 3D past aniqlikda, yozuvlar tiniq qoladi
    if (P.held) { idle += dt; amp = Math.min(1, amp + dt) } else { amp = Math.max(0, amp - dt * 4); const t0 = P.t; P.t = Math.min(stops[stop], P.t + dt); if (P.t >= stops[stop]) P.held = true; if (AU.on && AU.buf) for (const q of CUES) if (q.s >= t0 && q.s < P.t) hit(AU.ac, AU.out, AU.buf, q, AU.ac.currentTime + q.s - t0) }
    draw(P.t); opt.tick && opt.tick(P.t) }
  P.play = () => { if (P.dead || P.playing || P.busy) return; if (P.calm) { P.seek(stops[stop]); P.held = true; return } P.playing = true; prev = 0; raf = requestAnimationFrame(loop) };
  P.pause = () => { P.playing = false; cancelAnimationFrame(raf) };
  /* bosilganda: karta turgan bo'lsa davom etadi, hali o'ynayotgan bo'lsa keyingi bo'limga o'tadi; oxirida — boshidan */
  P.next = () => { if (P.busy) return; if (stop >= stops.length - 1) { stop = 0; P.held = false; P.seek(0) } else { stop++; if (!P.held || P.calm) P.seek(P.calm ? stops[stop] : stops[stop - 1] + .2); P.held = P.calm } P.play() };
  P.prev = () => { if (P.busy) return; stop = Math.max(0, stop - 1); P.held = P.calm; P.seek(P.calm ? stops[stop] : stop ? stops[stop - 1] + .2 : 0); P.play() };
  P.seek = t => { P.t = cl(t, 0, LEN); stop = stopAt(P.t); lastT = -1; draw(P.t); opt.tick && opt.tick(P.t) };
  /* tovush tugmasi: boshida o'chiq; birinchi yoqilganda (bosish ichida) kontekst ochiladi va fayl yuklanadi */
  P.sound = async v => { AU.on = !!v; if (!v) { AU.ac && AU.ac.suspend(); return false } if (!AU.ac) { AU.ac = new (self.AudioContext || self.webkitAudioContext)(); AU.out = bus(AU.ac) } const w = AU.ac.resume(); if (!AU.buf) AU.buf = await sound(AU.ac); await w; return AU.on };
  Object.defineProperty(P, 'muted', {get: () => !AU.on});
  /* rolik tovushi to'liq (video uchun) */
  P.audio = async () => { const ac = new OfflineAudioContext(2, Math.round(LEN * 48000), 48000), buf = await sound(ac), out = bus(ac); CUES.forEach(q => hit(ac, out, buf, q, q.s)); return ac.startRendering() };
  /* 718: AAC yo'lagi. iPhone brauzeri AAC kodlay olmaydi — tovushsiz MP4'ni Telegram GIF'ga aylantiradi. Tartib: qurilma o'zi → server
     (opt.aac: PCM → ADTS) → jim yo'lak; yo'lak har doim bor. Qaytadi: [muxer'ga qo'shuvchi funksiyalar] */
  P.track = async () => { let b = null; try { b = await P.audio() } catch (e) { console.warn('recap audio', e) }
    if (b && typeof AudioEncoder != 'undefined') try { const c = {codec: 'mp4a.40.2', sampleRate: 48000, numberOfChannels: 2, bitrate: 128000};
      if ((await AudioEncoder.isConfigSupported(c)).supported) { const L = b.getChannelData(0), Rr = b.getChannelData(1), ch = []; let er = null; const e = new AudioEncoder({output: (x, m) => ch.push(mx => mx.addAudioChunk(x, m)), error: x => { er = x }}); e.configure(c);
        for (let i = 0; i < L.length; i += 4800) { const n = Math.min(4800, L.length - i), d = new Float32Array(n * 2); d.set(L.subarray(i, i + n)); d.set(Rr.subarray(i, i + n), n); const x = new AudioData({format: 'f32-planar', sampleRate: 48000, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round(i / 48000 * 1e6), data: d}); e.encode(x); x.close() }
        await e.flush(); e.close(); if (er) throw er; if (ch.length) return Object.assign(ch, {snd: 1}) } } catch (e) { console.warn('recap audio', e) }
    let fr = [], snd = 0;
    if (b && opt.aac) try { const L = b.getChannelData(0), Rr = b.getChannelData(1), d = new Int16Array(L.length * 2); for (let i = 0; i < L.length; i++) { d[i * 2] = cl(L[i], -1) * 32767; d[i * 2 + 1] = cl(Rr[i], -1) * 32767 }
      const a = new Uint8Array(await opt.aac(d.buffer)); for (let i = 0; i + 7 < a.length;) { const n = (a[i + 3] & 3) << 11 | a[i + 4] << 3 | a[i + 5] >> 5; if (a[i] != 255 || n < 8 || i + n > a.length) throw Error('adts'); fr.push(a.slice(i + 7, i + n)); i += n } snd = 1 } catch (e) { fr = []; console.warn('recap aac', e) }
    if (!fr.length) { snd = 0; fr = Array(Math.ceil(LEN * 48000 / 1024)).fill(new Uint8Array([33, 0, 73, 144, 2, 25, 0, 35, 128])) }
    const us = i => Math.round(i * 1024 / 48000 * 1e6), m = {decoderConfig: {codec: 'mp4a.40.2', sampleRate: 48000, numberOfChannels: 2, description: new Uint8Array([17, 144])}};
    return Object.assign(fr.map((x, i) => mx => mx.addAudioChunkRaw(x, 'key', us(i), us(i + 1) - us(i), i ? undefined : m)), {snd}) };
  /* rasm: hozir ekrandagi karta, 4K */
  P.still = () => { const was = P.playing; P.pause(); const [i0, a0] = [idle, amp]; idle = amp = 0; size(3); draw(P.t); idle = i0; amp = a0; return new Promise((ok, no) => canvas.toBlob(b => { if (!P.dead) { size(LK, P.small ? .6 : LK); draw(P.t); was && P.play() } b ? ok(b) : no(Error('blob')) }, 'image/jpeg', .92)) };
  /* Stories videosi: kadrma-kadr H.264 (4K'da kerak bo'lsa HEVC) → MP4, real vaqtdan mustaqil. Hech bir sifat qo'llanmasa — null */
  P.video = async (on, o = {}) => {
    if (typeof VideoEncoder == 'undefined' || typeof VideoFrame == 'undefined') return null;
    const {Muxer, ArrayBufferTarget} = await import('./mp4-muxer-5.1.5.js'); const was = P.playing, i0 = idle, a0 = amp; P.pause(); P.busy = true; idle = amp = 0; AU.ac && AU.ac.suspend();
    const au = await P.track();
    try { for (const q of Q.slice(o.from || 0)) { const w = W * q.k, h = H * q.k; let cfg = null, hv = false;
        for (const codec of q.c) { hv = codec[0] == 'h'; const c = {codec, width: w, height: h, bitrate: q.br, framerate: q.fps, ...(hv ? {hevc: {format: 'hevc'}} : {avc: {format: 'avc'}})}; try { if ((await VideoEncoder.isConfigSupported(c)).supported) { cfg = c; break } } catch (e) {} }
        if (!cfg) continue;
        const last = q == Q[Q.length - 1]; let en = null, err = null;
        try { const target = new ArrayBufferTarget(), mx = new Muxer({target, video: {codec: hv ? 'hevc' : 'avc', width: w, height: h, frameRate: q.fps}, audio: {codec: 'aac', numberOfChannels: 2, sampleRate: 48000}, fastStart: 'in-memory'}); size(q.k); au.forEach(f => f(mx));
          en = new VideoEncoder({output: (c, m) => mx.addVideoChunk(c, m), error: e => { err = e }}); en.configure(cfg); const N = Math.floor(LEN * q.fps), t0 = performance.now(); let slowQ = false;
          for (let i = 0; i < N; i++) { if (P.dead) throw Error('stop'); if (err) throw err; draw(i / q.fps); const f = new VideoFrame(canvas, {timestamp: Math.round(i * 1e6 / q.fps), duration: Math.round(1e6 / q.fps)}); en.encode(f, {keyFrame: i % (q.fps * 2) == 0}); f.close();
            if (i % 3 == 0) { on && on(i / N, q.n); await new Promise(r => setTimeout(r, 0)) } while (en.encodeQueueSize > q.q && !err) await new Promise(r => setTimeout(r, 6));
            if (!last && !o.force && i == 45 && (performance.now() - t0) / 1000 / 46 * N > SLOW) { slowQ = true; break } }
          if (slowQ) continue;
          await en.flush(); if (err) throw err; mx.finalize(); return Object.assign(new Blob([target.buffer], {type: 'video/mp4'}), {q: q.n, snd: !!au.snd}) }
        catch (e) { if (P.dead || last) throw e; console.warn('recap video ' + q.n, e) }                      // kodlovchi yoki xotira yetmadi — pastroq sifat
        finally { try { en && en.close() } catch (e) {} } }
      return null }
    finally { P.busy = false; if (AU.on && AU.ac && !P.dead) AU.ac.resume(); idle = i0; amp = a0; if (!P.dead) { size(LK, P.small ? .6 : LK); draw(P.t); was && P.play() } } };
  P.destroy = () => { P.dead = true; P.pause(); sc.traverse(o => { o.geometry && o.geometry.dispose() }); gl.dispose(); gl.forceContextLoss(); AU.ac && AU.ac.close() };
  size(LK); draw(0);
  return P;
}
