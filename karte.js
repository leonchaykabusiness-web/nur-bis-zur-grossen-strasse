/* Karte auf Canvas: große Straßen sind Wasser, alles Erreichbare ist Land. Ohne fremde Bibliothek. */
'use strict';
const FARBE = { meer: '#74bfe0', versunken: '#86cae7', flach: ['#8fd0ea', '#a9dcf0', '#c9ebf8'], land: ['#ffd968', '#ffe594', '#ffefbb', '#fff6da'],
  weg: '#fffdf6', tinte: '#0c2836', schule: '#c8321f', spiel: '#1c7c43', weiss: '#fff' };
const KACHEL = 2000, ruhig = matchMedia('(prefers-reduced-motion: reduce)').matches;
/* 0 = graue Straße, 1 = Wasser. Beim ersten Öffnen läuft es einmal hoch, sonst ist es immer 1 */
let wasser = 1; const meerfarbe = () => wasser >= 1 ? FARBE.meer : `rgb(${[[150, 116], [161, 191], [166, 224]].map(([a, b]) => Math.round(a + (b - a) * wasser))})`;
const geholt = {};
const hole = p => geholt[p] ??= fetch('daten/' + p).then(a => { if (!a.ok) throw Error(p); return a.json(); }).catch(f => { delete geholt[p]; throw f; });

/* Linien sind als Startpunkt plus Schritte gespeichert */
function punkte(k) { const p = new Float32Array(k.length); let x = 0, y = 0; for (let i = 0; i < k.length; i += 2) { x += k[i]; y += k[i + 1]; p[i] = x; p[i + 1] = y; } return p; }
function zieh(P, p, zu) { for (let i = 0; i < p.length; i += 2) i ? P.lineTo(p[i], p[i + 1]) : P.moveTo(p[i], p[i + 1]); if (zu) P.closePath(); return P; }
function rahmen(L) { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const p of L) for (let i = 0; i < p.length; i += 2) { a = Math.min(a, p[i]); c = Math.max(c, p[i]); b = Math.min(b, p[i + 1]); d = Math.max(d, p[i + 1]); } return [a, b, c, d]; }

let INSEL = null, vorhanden = new Set();
const inselnLaden = () => INSEL ??= Promise.all([hole('inseln.json'), hole('karte/liste.json')]).then(([J, L]) => { vorhanden = new Set(L); J.b = []; J.p = J.f.map((F, i) => { const P = new Path2D(), aussen = []; for (const flaeche of F) for (const [n, r] of flaeche.entries()) { const p = punkte(r); zieh(P, p, true); if (!n) aussen.push(p); } J.b[i] = rahmen(aussen); return P; }); return J; }).catch(f => { INSEL = null; throw f; }); /* nach einem Fehler neu versuchen */
const kacheln = {};
function kachel(i, j, fertig) {
  const k = i + '_' + j; if (!vorhanden.has(k)) return false;
  if (kacheln[k] === undefined) { kacheln[k] = null; hole(`karte/${k}.json`).then(T => { const klein = new Path2D(); T.k.forEach(l => zieh(klein, punkte(l))); kacheln[k] = { klein, gross: T.g.map(([n, l]) => ({ n, p: punkte(l) })), spiel: T.s, quer: T.q }; fertig(); }, () => { kacheln[k] = false; setTimeout(() => { delete kacheln[k]; fertig(); }, 5000); }); }
  return kacheln[k];
}

class Karte {
  constructor(c, malen) { this.c = c; this.x = c.getContext('2d'); this.malen = malen; this.m = [0, 0]; this.S = .1; this.feld = () => [0, 0, this.W, this.H]; this.masse(); new ResizeObserver(() => { this.masse(); this.passend ? this.zeige(this.passend, true) : this.neu(); }).observe(c); }
  masse() { const r = this.c.getBoundingClientRect(); this.W = r.width || 1; this.H = r.height || 1; this.q = Math.min(2, devicePixelRatio || 1); const w = Math.round(this.W * this.q), h = Math.round(this.H * this.q); if (this.c.width !== w || this.c.height !== h) { this.c.width = w; this.c.height = h; } }
  get cx() { const f = this.feld(); return (f[0] + f[2]) / 2; }
  get cy() { const f = this.feld(); return (f[1] + f[3]) / 2; }
  px(x, y) { return [this.cx + (x - this.m[0]) * this.S, this.cy - (y - this.m[1]) * this.S]; }
  welt(X, Y) { return [(X - this.cx) / this.S + this.m[0], this.m[1] - (Y - this.cy) / this.S]; }
  inWelt(q = this.q) { const S = this.S * q; this.x.setTransform(S, 0, 0, -S, this.cx * q - this.m[0] * S, this.cy * q + this.m[1] * S); }
  inPx() { this.x.setTransform(this.q, 0, 0, this.q, 0, 0); }
  sicht(b) { const [a, d] = this.welt(0, 0), [c, e] = this.welt(this.W, this.H); return !b ? [a, e, c, d] : b[2] > a && b[0] < c && b[3] > e && b[1] < d; }
  neu() { if (this.wartet) return; this.wartet = requestAnimationFrame(() => { this.wartet = 0; this.jetzt(); }); }
  jetzt() { this.inPx(); this.x.clearRect(0, 0, this.W, this.H); this.malen(this); }
  /* Ausschnitt so wählen, dass der Kasten b in das freie Feld passt */
  zeige(b, sofort) {
    this.passend = b; const f = this.feld(), S = Math.min((f[2] - f[0]) / (b[2] - b[0]), (f[3] - f[1]) / (b[3] - b[1]), 1.6), m = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2], S0 = this.S, m0 = this.m, z = performance.now(); cancelAnimationFrame(this.lauf); this.passS = S;
    if (sofort || ruhig || document.hidden) { this.S = S; this.m = m; this.neu(); return; }
    const schritt = n => { const t = Math.min(1, Math.max(0, (n - z) / 700)), e = 1 - (1 - t) ** 3; this.S = S0 * (S / S0) ** e; this.m = m0.map((v, i) => v + (m[i] - v) * e); this.neu(); if (t < 1) this.lauf = requestAnimationFrame(schritt); };
    this.lauf = requestAnimationFrame(schritt);
  }
  zoom(f) { cancelAnimationFrame(this.lauf); this.S = Math.min(4, Math.max(.008, this.S * f)); this.neu(); }
  sichtbareKacheln() { const [a, b, c, d] = this.sicht(), o = []; if ((c - a) * (d - b) > 5e8) return o; for (let i = Math.floor(a / KACHEL - .4); i <= Math.floor(c / KACHEL + .4); i++) for (let j = Math.floor(b / KACHEL - .4); j <= Math.floor(d / KACHEL + .4); j++) { const t = kachel(i, j, () => this.neu()); if (t) o.push(t); } return o; }
  schild(t, x, y, bg, fg = '#fff', fest) {
    const c = this.x, f = fest ? [0, 0, this.W, this.H] : this.feld(); c.font = '700 15px Lesen, sans-serif'; const w = Math.max(30, c.measureText(t).width + 16), X = Math.min(f[2] - w / 2 - 4, Math.max(f[0] + w / 2 + 4, x)), Y = Math.min(this.H - 18, Math.max(18, y));
    c.fillStyle = bg; c.strokeStyle = '#fff'; c.lineWidth = 2; c.beginPath(); c.rect(X - w / 2, Y - 14, w, 28); c.stroke(); c.fill(); c.fillStyle = fg; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(t, X, Y + 1); return [X - w / 2, Y - 14, X + w / 2, Y + 14];
  }
  punkt(x, y, r, f) { const p = this.px(x, y), c = this.x; if (p[0] < -9 || p[1] < -9 || p[0] > this.W + 9 || p[1] > this.H + 9) return; c.beginPath(); c.arc(p[0], p[1], r, 0, 7); c.fillStyle = f; c.fill(); c.lineWidth = 1.5; c.strokeStyle = '#fff'; c.stroke(); }
  linie(p, f, b, strich = [], rand = 4) { const c = this.x; c.beginPath(); for (let i = 0; i < p.length; i += 2) { const q = this.px(p[i], p[i + 1]); i ? c.lineTo(...q) : c.moveTo(...q); } c.lineJoin = c.lineCap = 'round'; if (rand) { c.strokeStyle = '#fff'; c.lineWidth = b + rand; c.stroke(); } c.setLineDash(strich); c.strokeStyle = f; c.lineWidth = b; c.stroke(); c.setLineDash([]); }
  /* Übergang als Steg aus Streifen, im Zweifel etwas größer als in Wirklichkeit */
  steg(x1, y1, x2, y2, gross, an = true) {
    const c = this.x, p = this.px((x1 + x2) / 2, (y1 + y2) / 2); if (p[0] < -20 || p[1] < -20 || p[0] > this.W + 20 || p[1] > this.H + 20) return;
    const l = Math.max(Math.hypot(x2 - x1, y2 - y1) * this.S + 4, gross * 2.4), b = Math.max(4 * this.S, gross); c.save(); c.translate(...p); c.rotate(-Math.atan2(y2 - y1, x2 - x1)); c.fillStyle = an ? FARBE.tinte : '#5fa9c9'; c.fillRect(-l / 2, -b / 2 - 1, l, b + 2); c.fillStyle = an ? '#fff' : '#d8f0fa'; const n = Math.max(3, Math.round(l / (gross * .62))), s = l / n; for (let i = 0; i < n; i++) c.fillRect(-l / 2 + i * s + s * .2, -b / 2, s * .6, b); c.restore();
  }
}

/* Grundbild: Meer, versunkene Stadt, Inseln. hoch[i]: 1 = Land, 0 = unter Wasser; ring[i] = über wie viele große Straßen */
function grundbild(k, J, hoch, ring, T) {
  const c = k.x, da = []; c.fillStyle = meerfarbe(); c.fillRect(0, 0, k.W, k.H); k.inWelt();
  for (let i = 0; i < J.p.length; i++) if (k.sicht(J.b[i])) { if (hoch[i] > 0) da.push(i); if (hoch[i] < 1) { c.fillStyle = FARBE.versunken; c.fill(J.p[i], 'evenodd'); } }
  c.lineJoin = c.lineCap = 'round'; c.strokeStyle = '#79c2e1'; c.lineWidth = Math.max(5, .8 / k.S); if (k.S > .04) for (const t of T) c.stroke(t.klein);
  if (wasser > .3) FARBE.flach.forEach((f, n) => { c.globalAlpha = Math.min(1, (wasser - .3) / .7); c.strokeStyle = f; c.lineWidth = [30, 19, 9][n] / k.S; for (const i of da) if (hoch[i] > .5) c.stroke(J.p[i]); });
  c.globalAlpha = 1; for (const i of da) { c.globalAlpha = hoch[i]; c.fillStyle = FARBE.land[Math.min(3, ring[i] ?? 0)]; c.fill(J.p[i], 'evenodd'); }
  c.globalAlpha = 1;
  if (k.S > .035) { c.save(); const P = new Path2D(); for (const i of da) if (hoch[i] > .5) P.addPath(J.p[i]); c.clip(P, 'evenodd'); c.strokeStyle = FARBE.weg; c.lineWidth = Math.max(7, 1.1 / k.S); for (const t of T) c.stroke(t.klein); c.restore(); }
  c.strokeStyle = FARBE.tinte; for (const i of da) if (hoch[i] > .5) { c.lineWidth = (ring[i] ? .8 : 2) / k.S; c.stroke(J.p[i]); }
  if (k.S > .09) { c.strokeStyle = 'rgba(255,255,255,.85)'; c.lineWidth = 1.4 / k.S; c.lineCap = 'butt'; c.setLineDash([9 / k.S, 8 / k.S]); c.beginPath(); for (const t of T) for (const l of t.gross) zieh(c, l.p); c.stroke(); c.setLineDash([]); }
  k.inPx();
}
/* Straßennamen im Wasser, entlang der Straße gedreht */
function strassennamen(k, T, wahl, belegt = []) {
  const c = k.x, f = k.feld(), je = {}; if (k.S < .05) return;
  for (const t of T) for (const l of t.gross) if (l.n && wahl(l.n)) for (let i = 2; i < l.p.length; i += 2) { const a = k.px(l.p[i - 2], l.p[i - 1]), b = k.px(l.p[i], l.p[i + 1]), d = Math.hypot(b[0] - a[0], b[1] - a[1]), x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2; if (d < 20 || x < f[0] + 20 || x > f[2] - 20 || y < 20 || y > k.H - 20) continue; (je[l.n] ??= []).push({ d, x, y, w: Math.atan2(b[1] - a[1], b[0] - a[0]) }); }
  c.font = '700 14px Lesen, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
  for (const [n, L] of Object.entries(je)) { const b = c.measureText(n).width; L.sort((p, q) => q.d - p.d); for (const l of L.slice(0, 12)) { const h = Math.abs(Math.sin(l.w)) * b / 2 + 9, w = Math.abs(Math.cos(l.w)) * b / 2 + 9, r = [l.x - w, l.y - h, l.x + w, l.y + h]; if (r[0] < f[0] || r[2] > f[2] || r[1] < 4 || r[3] > k.H - 4 || belegt.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1])) continue; belegt.push(r); c.save(); c.translate(l.x, l.y); c.rotate(Math.abs(l.w) > Math.PI / 2 ? l.w + Math.PI : l.w); c.lineWidth = 5; c.strokeStyle = '#c9ebf8'; c.strokeText(n, 0, 1); c.fillStyle = '#0a4a68'; c.fillText(n, 0, 1); c.restore(); break; } }
}
