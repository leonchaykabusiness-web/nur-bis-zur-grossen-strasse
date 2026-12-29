'use strict';
const $ = i => document.getElementById(i), OX = 370000, OY = 5799000;
const fz = (n, d = 0) => n.toLocaleString('de-DE', { maximumFractionDigits: d }), meter = m => m >= 1000 ? fz(m / 1000, 1) + '\u00a0km' : fz(Math.max(10, Math.round(m / 10) * 10)) + '\u00a0m';
const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const reihe = L => L.length < 2 ? L.join('') : L.slice(0, -1).join(', ') + ' und ' + L.at(-1);
const WORT = ['keine', 'eine', 'zwei', 'drei', 'vier', 'fünf', 'sechs', 'sieben', 'acht', 'neun', 'zehn', 'elf', 'zwölf'], zahlwort = n => WORT[n] || fz(n);
const norm = t => t.toLowerCase().replace(/ß/g, 'ss').replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/str\.?(?=$|\s)/g, 'strasse').replace(/[^a-z0-9]/g, '').replace(/([a-z])\1+/g, '$1'); /* doppelte Buchstaben zählen einfach: Kottbusser findet auch, wer Kottbuser schreibt */

/* ---------- Adresse ---------- */
let NAMEN = null, NORM, str = -1, strname = '', getippt = false, HAEUSER = [], HAUS = null, auftrag = 0, n = 0;
const namen = () => hole('strassen.json').then(L => { if (!NAMEN) { NAMEN = L.map(s => s.split('|')); NORM = NAMEN.map(s => norm(s[0])); } return NAMEN; });
const zeig = i => NAMEN[i][0] + (NAMEN[i][1] ? ` (${NAMEN[i][1]})` : '');
async function strasse(s, nr, name) {
  const a = ++auftrag; $('fehler').textContent = '';
  try {
    const T = await hole(`adr/${Math.floor(s / 40)}.json`); if (a !== auftrag) return; let x = 0, y = 0; str = s;
    HAEUSER = T[s].map(h => ({ nr: h[0], x: x += h[1], y: y += h[2], insel: h[3], esb: h[4], k: h[5], weg: h[6], andere: h[7] ?? -1, anderer: h[8] }));
    strname = NAMEN ? zeig(s) : name; if (!getippt) $('str').value = strname; $('nr').replaceChildren(...HAEUSER.map((h, i) => new Option(h.nr, i))); const i = HAEUSER.findIndex(h => h.nr === nr); $('nr').value = Math.max(0, i); if (nr && i < 0) $('fehler').textContent = `Die Nummer ${nr} steht nicht in der Adressliste. Wählt rechts eine andere.`; await haus();
  } catch (f) { if (a === auftrag) $('fehler').textContent = 'Die Daten konnten nicht geladen werden. Prüft die Verbindung und wählt die Straße noch einmal.'; console.error(f); }
}
async function haus() {
  const h = HAEUSER[+$('nr').value], [J, S, W] = await Promise.all([inselnLaden(), hole('schulen.json'), HAEUSER.length && h.k >= 0 ? hole(`weg/${h.esb}.json`) : null]);
  HAUS = { ...h, name: strname.replace(/ \(.*/, '') + ' ' + h.nr, S, weglinie: null, ueber: [] };
  if (W) { let i = h.k; const p = [h.x, h.y]; while (i >= 0) { p.push(W[i][0], W[i][1]); if (W[i][2] < 0) HAUS.ziel = S.schule[W[i][4]]; const st = W[i][3], v = HAUS.ueber.at(-1); if (st >= 0 && !(v && (v.st === st || v.name === S.stelle[st][0] && Math.hypot(v.x - S.stelle[st][3], v.y - S.stelle[st][4]) < 45))) HAUS.ueber.push({ st, name: S.stelle[st][0], an: S.stelle[st][1], art: S.stelle[st][2], x: S.stelle[st][3], y: S.stelle[st][4] }); i = W[i][2]; } HAUS.weglinie = p; }
  D = weite(J, h.insel); zeigen(); merke(); stadtInfo?.();
}
const merke = () => { if (NAMEN && gewaehlt) history.replaceState(null, '', '#' + new URLSearchParams({ strasse: NAMEN[str].join('|'), nr: HAUS.nr, ueber: n })); };
let gewaehlt = false, vs = [], vi = -1, vn = '';
const zu = () => { vs = []; vi = -1; $('vor').replaceChildren(); $('str').setAttribute('aria-expanded', 'false'); $('str').removeAttribute('aria-activedescendant'); };
function malVor() { $('vor').innerHTML = vs.map((s, i) => `<li role="option" id="v${i}" aria-selected="${i === vi}">${esc(zeig(s))}</li>`).join('') || ($('str').value.length > 1 ? '<li role="option" aria-disabled="true" aria-selected="false">Keine Straße gefunden</li>' : ''); $('str').setAttribute('aria-expanded', vs.length > 0); vi >= 0 ? $('str').setAttribute('aria-activedescendant', 'v' + vi) : $('str').removeAttribute('aria-activedescendant'); }
const nimm = i => { const s = vs[i]; if (s == null) return; zu(); gewaehlt = true; getippt = false; strasse(s, vn); };
function suche(t) { const q = norm(t), L = []; if (q.length > 1) { for (let i = 0; i < NORM.length && L.length < 7; i++) if (NORM[i].startsWith(q)) L.push(i); for (let i = 0; i < NORM.length && L.length < 7; i++) if (!NORM[i].startsWith(q) && NORM[i].includes(q)) L.push(i); } return L; }
/* Bei langsamem Netz ist man schneller als die Daten: Die Eingabe bleibt stehen, und nach dem Laden erscheinen die Vorschläge dazu */
$('str').oninput = async () => {
  $('fehler').textContent = ''; getippt = true; const noch = NAMEN ? 0 : setTimeout(() => { if (!NAMEN) $('fehler').textContent = 'Einen Moment, die Straßen werden noch geladen.'; }, 500);
  try { await namen(); } catch { $('fehler').textContent = 'Die Straßen konnten nicht geladen werden. Prüft die Verbindung und tippt noch einmal.'; return; } finally { clearTimeout(noch); }
  if (noch) $('fehler').textContent = ''; if (document.activeElement !== $('str')) return weg();
  const t = $('str').value, m = t.match(/^(.*\D)\s*?(\d+ ?[a-z]?)$/i); vs = suche(t); vn = ''; if (!vs.length && m) { vs = suche(m[1]); vn = m[2].replace(' ', '').toLowerCase(); } vi = vs.length ? 0 : -1; malVor();
};
$('str').onfocus = e => { namen(); e.target.select(); }; const weg = $('str').onblur = () => { zu(); if (!NAMEN) return; getippt = false; if (str >= 0) $('str').value = strname = zeig(str); };
$('str').onkeydown = e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (vs.length) { vi = (vi + (e.key === 'ArrowDown' ? 1 : -1) + vs.length) % vs.length; malVor(); } } else if (e.key === 'Enter') { e.preventDefault(); if (vi >= 0) nimm(vi); else if ($('str').value.trim() && !(NAMEN && str >= 0 && $('str').value === zeig(str))) $('fehler').textContent = 'Diese Straße steht nicht in der Adressliste. Prüft die Schreibweise.'; } else if (e.key === 'Escape') zu(); };
$('vor').onpointerdown = e => { e.preventDefault(); const l = e.target.closest('li[id]'); if (l) nimm(+l.id.slice(1)); };
$('nr').onchange = () => { gewaehlt = true; namen().then(haus); }; $('f').onsubmit = e => e.preventDefault();

/* ---------- Erreichbare Inseln ---------- */
let D = new Map(), JI = null, hoch = null, ring = {}, anim = 0;
function weite(J, start) { const d = new Map([[start, 0]]), q = [start]; if (start < 0) return new Map(); for (const u of q) if (d.get(u) < 12) for (const v of J.nb[u]) if (!d.has(v)) { d.set(v, d.get(u) + 1); q.push(v); } return d; }
const breit = matchMedia('(min-width: 68.75em)');
const held = new Karte($('karte'), k => {
  if (!JI || !HAUS) { k.x.fillStyle = FARBE.meer; k.x.fillRect(0, 0, k.W, k.H); return; }
  const T = k.sichtbareKacheln(), da = i => D.has(i) && D.get(i) <= n; grundbild(k, JI, hoch, ring, T);
  const g = k.S > .16 ? 9 : k.S > .07 ? 6.5 : 5;
  if (k.S > .05) for (const t of T) for (const q of t.quer) { const u = da(q[4]), v = da(q[5]); if (u !== v && !(u && v)) k.steg(...q.slice(0, 4), g * .8, false); }
  for (const t of T) for (const q of t.quer) if (da(q[4]) && da(q[5]) && q[4] !== q[5] && D.get(q[4]) !== D.get(q[5])) k.steg(...q.slice(0, 4), g);
  for (const t of T) for (const q of t.spiel) if (da(q[2])) k.punkt(q[0], q[1], k.S > .1 ? 6 : 4, FARBE.spiel);
  HAUS.S.schule.forEach(q => { if (da(q[2]) && q !== HAUS.ziel) k.punkt(q[0], q[1], k.S > .1 ? 7.5 : 5, FARBE.schule); });
  const belegt = []; if (HAUS.weglinie) { k.linie(HAUS.weglinie, FARBE.tinte, 4); HAUS.ueber.forEach((u, i) => { const p = k.px(u.x, u.y); belegt.push(k.schild(String(i + 1), p[0], p[1], '#fff', FARBE.tinte)); }); }
  if (HAUS.ziel) { const p = k.px(HAUS.ziel[0], HAUS.ziel[1]); k.punkt(HAUS.ziel[0], HAUS.ziel[1], 9, FARBE.schule); belegt.push(k.schild('Schule', p[0], p[1] - 27, FARBE.schule)); }
  belegt.push(k.schild(HAUS.nr, ...k.px(HAUS.x, HAUS.y), FARBE.tinte)); const rand = new Set([...D].filter(e => e[1] <= n).flatMap(e => JI.rand[e[0]])); strassennamen(k, T, s => rand.has(s), belegt);
  if (breit.matches) { const r = k.feld()[0], v = k.x.createLinearGradient(r - 90, 0, r + 10, 0); v.addColorStop(0, FARBE.meer); v.addColorStop(1, 'rgba(116,191,224,0)'); k.x.fillStyle = v; k.x.fillRect(0, 0, r + 10, k.H); }
});
/* Am großen Bildschirm steht links der Text: Insel und Schule sollen rechts davon Platz finden */
let spalte = 0; const masse = held.masse.bind(held); held.masse = () => { masse(); spalte = document.querySelector('.unten').getBoundingClientRect().right - $('karte').getBoundingClientRect().left + 24; }; held.masse();
held.feld = () => breit.matches ? [spalte, 40, held.W - 36, Math.min(held.H, innerHeight) - 40] : [14, 22, held.W - 14, held.H - 22];
function flut() { cancelAnimationFrame(anim); const ziel = i => D.has(i) && D.get(i) <= n ? 1 : 0; if (!hoch) hoch = new Float32Array(JI.p.length).fill(ruhig ? 0 : 1); const von = hoch.slice(), z = performance.now(); if (ruhig || document.hidden) { hoch = hoch.map((_, i) => ziel(i)); held.neu(); return; } const s = t => { const u = Math.min(1, Math.max(0, (t - z) / 1100)), e = u * u * (3 - 2 * u); for (let i = 0; i < hoch.length; i++) hoch[i] = von[i] + (ziel(i) - von[i]) * e; held.neu(); if (u < 1) anim = requestAnimationFrame(s); }; anim = requestAnimationFrame(s); }
let erst = true;
async function zeigen() {
  JI = await inselnLaden(); const da = [...D].filter(e => e[1] <= n).map(e => e[0]), menge = new Set(da), S = HAUS.S; ring = Object.fromEntries(D);
  const sp = da.reduce((s, i) => s + JI.sp[i], 0), gs = S.schule.filter(q => menge.has(q[2])).length, ha = da.reduce((s, i) => s + JI.ha[i], 0);
  const spt = sp ? sp === 1 ? 'einen Spielplatz' : `${zahlwort(sp)} Spielplätze` : 'keinen Spielplatz', gst = gs ? gs === 1 ? 'eine Grundschule' : `${zahlwort(gs)} Grundschulen` : 'keine Grundschule';
  $('haupt').textContent = da.length ? `${n ? 'Euer Kind erreicht' : 'Auf eurer Insel gibt es'} ${spt} und ${gst}.` : 'Diese Adresse liegt auf einem kleinen Rest zwischen großen Straßen. Eine eigene Insel zeigt die Karte hier nicht.';
  const gr = n ? [] : JI.rand[HAUS.insel] || []; $('grenze').textContent = da.length ? `Das sind etwa ${fz(Math.max(1, ha < 100 ? Math.round(ha / .714) : Math.round(ha / 7.14) * 10))} Fußballfelder.${gr.length ? ` Die Insel endet an: ${reihe(gr.slice(0, 5))}.` : ''}` : '';
  schulweg(S, D.get(HAUS.ziel?.[2]));
  const b = rahmen([...da.map(i => JI.b[i]), [HAUS.x - 150, HAUS.y - 150, HAUS.x + 150, HAUS.y + 150], HAUS.weglinie || []]); held.zeige(b, erst); erst = frei = false; $('karte').style.touchAction = ''; flut();
  $('karte').setAttribute('aria-label', `Karte: ${HAUS.name} auf einer Insel im Meer. ${$('haupt').textContent} ${$('grenze').textContent}`);
}
const uebername = u => `${u.name}, ${u.art === 'a' ? 'Ampel' : 'Zebrastreifen'}${u.an ? ` ${/^Nr/.test(u.an) ? 'bei' : 'an der Ecke'} ${u.an}` : ''}`;
function schulweg(S, d) {
  const B = S.bereich[HAUS.esb], z = [];
  if (!B || !HAUS.ziel) z.push(`<p>${B ? 'Zur zuständigen Grundschule führt laut den Daten kein Weg, der große Straßen nur an Ampel oder Zebrastreifen überquert.' : 'Für diesen Einschulungsbereich steht in der amtlichen Schulliste noch keine Grundschule. Deshalb gibt es hier keinen Schulweg.'}</p>`);
  else {
    const u = HAUS.ueber; z.push(`<p><b>${esc(HAUS.ziel[3])}</b>: ${meter(HAUS.weg)}, ${d === 0 ? 'auf eurer Insel.' : u.length === 1 ? 'über eine große Straße.' : `über ${zahlwort(u.length)} große Straßen.`}${d === 0 && u.length ? ' Der kürzeste Weg verlässt die Insel kurz.' : ''}</p>`);
    if (u.length) z.push(`<ol>${u.map(q => `<li>${esc(uebername(q))}</li>`).join('')}</ol>`);
    if (HAUS.andere >= 0) z.push(`<p class="auch">Auf eurer Insel steht auch die <b>${esc(S.schule[HAUS.andere][3])}</b>, ${meter(HAUS.anderer)}. Sie ist nicht weiter weg, aber nicht zuständig.</p>`);
    if (B.k >= 20) { const w = B.ue[0]; z.push(`<p>In diesem Einschulungsbereich wohnen rund ${fz(Math.round(B.k / 10) * 10)} Kinder zwischen 6 und 9 Jahren. ${B.null >= 99 ? 'Alle erreichen die Schule ohne große Straße.' : `${100 - B.null} von 100 müssen über eine große Straße${w ? `, die meisten hier: ${esc(uebername({ name: S.stelle[w[0]][0], an: S.stelle[w[0]][1], art: S.stelle[w[0]][2] }))}` : ''}.`}</p>`); }
  }
  $('schule').innerHTML = z.join('');
}
$('regel').onchange = e => { n = +e.target.value; gewaehlt = true; if (HAUS) { zeigen(); namen().then(merke); } };
/* Mit dem Finger lässt sich die Karte erst nach dem Vergrößern schieben, vorher scrollt er die Seite */
let frei = false; const lupe = f => { held.zoom(f); frei = held.S > held.passS * 1.05; $('karte').style.touchAction = frei ? 'none' : ''; }; $('naeher').onclick = () => lupe(1.5); $('weiter').onclick = () => lupe(1 / 1.5);
let zug = null; $('karte').onpointerdown = e => { if (e.pointerType === 'mouse' || (frei && e.isPrimary)) { zug = [e.clientX, e.clientY, ...held.m]; $('karte').setPointerCapture(e.pointerId); } };
$('karte').onpointermove = e => { if (zug) { cancelAnimationFrame(held.lauf); held.m = [zug[2] - (e.clientX - zug[0]) / held.S, zug[3] + (e.clientY - zug[1]) / held.S]; held.neu(); } }; $('karte').onpointerup = $('karte').onpointercancel = () => zug = null;

/* ---------- Karte für den Kühlschrank ---------- */
$('drucken').onclick = async () => {
  const c = document.createElement('canvas'); c.style.cssText = 'position:absolute;left:-9999px;width:1500px;height:900px'; document.body.append(c); const k = new Karte(c, held.malen); k.q = 1; c.width = 1500; c.height = 900; k.W = 1500; k.H = 900; k.feld = () => [30, 30, 1470, 870];
  const b = held.passend, S = Math.min(1440 / (b[2] - b[0]), 840 / (b[3] - b[1]), 1.6); k.S = S; k.m = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; k.sichtbareKacheln(); await new Promise(r => setTimeout(r, 500)); k.jetzt(); $('druckbild').src = c.toDataURL('image/png'); await $('druckbild').decode(); c.remove();
  $('druckort').textContent = HAUS.name; $('druckregel').textContent = n ? `Ich darf über ${zahlwort(n)} große Straße${n > 1 ? 'n' : ''}, immer an Ampel oder Zebrastreifen.` : 'Ich darf bis zur großen Straße.'; $('druckrand').textContent = $('grenze').textContent.replace(/^.*Die Insel endet an: /, 'Hier ist Schluss: '); document.body.classList.add('blatt'); print();
};
addEventListener('afterprint', () => document.body.classList.remove('blatt'));

/* ---------- Berlin als Inselmeer ---------- */
const spaet = (el, f) => new IntersectionObserver((e, o) => { if (e.some(q => q.isIntersecting)) { o.disconnect(); f(); } }, { rootMargin: '500px' }).observe(el);
let gewInsel = -1, stadtInfo = null;   /* Wer eine Adresse gewählt hat, findet seine Insel hier wieder, auch ohne Maus */
const farbeAnteil = a => a < 0 ? '#e9f6fc' : a >= 80 ? '#ffd968' : a >= 20 ? '#f39a4a' : '#c8321f';
spaet($('stadt'), async () => {
  const J = await inselnLaden(), k = new Karte($('stadt'), k => { const c = k.x; k.inWelt(); c.lineJoin = 'round'; for (let i = 0; i < J.p.length; i++) { c.fillStyle = farbeAnteil(J.ki[i] >= 5 ? J.an[i] : -1); c.fill(J.p[i], 'evenodd'); } if (gewInsel >= 0) { c.strokeStyle = FARBE.tinte; c.lineWidth = 3 / k.S; c.stroke(J.p[gewInsel]); } k.inPx(); });
  k.feld = () => [6, 6, k.W - 6, k.H - 6]; k.zeige(rahmen(J.b), true);
  const treffer = e => { const r = k.c.getBoundingClientRect(), [x, y] = k.welt(e.clientX - r.left, e.clientY - r.top); k.x.setTransform(1, 0, 0, 1, 0, 0); let t = -1; for (let i = 0; i < J.p.length; i++) { const b = J.b[i]; if (x > b[0] && x < b[2] && y > b[1] && y < b[3] && k.x.isPointInPath(J.p[i], x, y, 'evenodd')) t = i; } return t; };
  const info = (i, neu) => { if ((i === gewInsel && !neu) || i < 0) return; gewInsel = i; k.neu(); $('stadtinfo').textContent = `${gewaehlt && i === HAUS?.insel ? 'Eure Insel' : 'Insel'} in ${J.ort[i] || 'Berlin'}: ${J.ki[i] >= 5 ? `rund ${fz(J.ki[i] < 100 ? J.ki[i] : Math.round(J.ki[i] / 10) * 10)} Kinder zwischen 6 und 9` : 'kaum Kinder zwischen 6 und 9'}, ${J.sp[i] === 1 ? 'ein Spielplatz' : `${J.sp[i] ? fz(J.sp[i]) : 'keine'} Spielplätze`}${J.ki[i] >= 5 && J.an[i] >= 0 ? `. Bei ${J.an[i]} von 100 Kindern liegt die Schule auf der Insel.` : '.'}`; };
  k.c.onpointermove = e => info(treffer(e)); k.c.onclick = e => info(treffer(e)); stadtInfo = () => { if (gewaehlt && HAUS) info(HAUS.insel, true); }; stadtInfo();
});

/* ---------- Fünfzehn Stellen ---------- */
let QU = [], wahl = 0, neuk = null;
spaet($('stellen'), async () => {
  const J = await inselnLaden(); QU = await hole('stellen.json'); const null_ = {}, voll = new Float32Array(J.p.length).fill(1);
  const fertig = document.createElement('ol'); fertig.innerHTML = QU.map((q, i) => `<li><button type="button" aria-pressed="${!i}"><b>${esc(q.strasse)}${q.an ? ` <span>${/^Nr/.test(q.an) ? 'bei' : 'an der Ecke'} ${esc(q.an)}</span>` : ''}</b><span>${esc(q.ort)}</span><span>${fz(q.kinder)} Kinder, im Mittel ${meter(q.mittel)} kürzer</span>${q.amt ? `<em>${esc(q.amt)}</em>` : q.wunsch ? `<em class="wunsch">${esc(q.wunsch)}</em>` : ''}</button></li>`).join('');
  if (fertig.innerHTML !== $('stellen').innerHTML) $('stellen').innerHTML = fertig.innerHTML; /* sonst ginge der Fokus verloren */
  neuk = new Karte($('neu'), k => { const q = QU[wahl], T = k.sichtbareKacheln(); grundbild(k, J, voll, null_, T); for (const t of T) for (const s of t.quer) k.steg(...s.slice(0, 4), 7); k.linie(q.pa, FARBE.schule, 4, [10, 8]); k.linie(q.pn, '#0b6b38', 6); const e = q.pn.length, p = k.px(...q.p), z = k.px(q.pn[e - 2], q.pn[e - 1]), h = k.px(q.pn[0], q.pn[1]), b = []; k.punkt(q.pn[e - 2], q.pn[e - 1], 9, FARBE.schule); b.push(k.schild('Schule', z[0], z[1] - 27, FARBE.schule), k.schild(q.nr, ...h, FARBE.tinte), k.schild('neu', p[0], p[1], '#0b6b38')); strassennamen(k, T, () => true, b); });
  neuk.feld = () => [34, 40, neuk.W - 34, neuk.H - 34]; QU.forEach(q => { q.pa = punkte(q.alt); q.pn = punkte(q.neu); });
  const waehle = (i, sofort) => { wahl = i; const q = QU[i]; [...$('stellen').querySelectorAll('button')].forEach((b, j) => b.setAttribute('aria-pressed', j === i)); neuk.zeige(rahmen([q.pa, q.pn]), sofort); $('neutext').innerHTML = `Beispiel ${esc(q.haus)} zur Schule „${esc(q.schule)}“: heute <b class="rot">${meter(q.h_vor)}</b> über die nächste gesicherte Querung, mit einer neuen <b class="gruen">${meter(q.h_nach)}</b>.${q.quelle ? ` ${esc(q.amt || q.wunsch)}, laut <a href="${esc(q.link)}">${esc(q.quelle)}</a>.` : ''}`; vorschlag(q); };
  $('stellen').querySelectorAll('button').forEach((b, i) => b.onclick = () => { waehle(i); if (!breit.matches) $('neu').scrollIntoView({ behavior: ruhig ? 'auto' : 'smooth', block: 'center' }); }); waehle(0, true);
});

/* ---------- Text für einen Standortvorschlag an den Senat ---------- */
function vorschlag(q) {
  const offen = QU.findIndex(z => !z.amt), stelle = `${q.strasse}${q.an ? `, ${/^Nr/.test(q.an) ? 'bei' : 'Ecke'} ${q.an}` : ''}`, k = q.kinder >= 100 ? Math.round(q.kinder / 10) * 10 : q.kinder; $('vfeld').hidden = !!q.amt; $('vstatus').textContent = '';
  $('vinfo').innerHTML = q.amt ? `An der gewählten Stelle, ${esc(stelle)}, ist schon etwas in Arbeit: ${esc(q.amt)}. Wählt oben eine andere oder geht zur <button type="button" class="link" data-stelle="${offen}">${esc(QU[offen].strasse)}</button>.` : `Der Text passt zu dieser Stelle: ${esc(stelle)}.`;
  if (q.amt) return; const betreff = `Vorschlag für eine neue Querung: ${stelle}`;
  $('vtext').value = `Guten Tag,

ich schlage eine neue Querung vor.

Stelle: ${stelle}, in ${q.ort}${q.ort === q.bezirk ? '' : ` (${q.bezirk})`}
Schule in der Umgebung: ${q.schule}

Der Grund: Die nächste Ampel und der nächste Zebrastreifen sind weit entfernt. Wer nur dort hinübergeht, läuft zum Beispiel von der Adresse ${q.haus} bis zur Schule ${meter(q.h_vor)}. Mit einer Querung an dieser Stelle wären es ${meter(q.h_nach)}. Nach einer Berechnung mit offenen Daten würde der Weg für rund ${k} Kinder zwischen 6 und 9 Jahren kürzer.${q.brief ? ' ' + q.brief : ''}

Verkehrsmenge und Baupläne kennt die Berechnung nicht. Bitte prüfen Sie, ob dort ein Zebrastreifen oder eine andere Querung möglich ist.
${location.protocol === 'https:' ? `
Die Berechnung: ${location.href.split('#')[0]}
` : ''}
Mit freundlichen Grüßen`;
  $('vmail').href = `mailto:querungsstellen@SenMVKU.berlin.de?subject=${encodeURIComponent(betreff)}&body=${encodeURIComponent($('vtext').value)}`;
}
$('vinfo').onclick = e => { const b = e.target.closest('[data-stelle]'); if (b) { const z = $('stellen').querySelectorAll('button')[+b.dataset.stelle]; z.click(); $('vtext').focus({ preventScroll: true }); $('vorschlag').scrollIntoView({ behavior: 'auto', block: 'nearest' }); } };
$('vkopie').onclick = async () => { try { await navigator.clipboard.writeText($('vtext').value); $('vstatus').textContent = 'Text ist kopiert.'; } catch { $('vtext').select(); $('vstatus').textContent = 'Der Text ist markiert. Kopiert ihn mit Strg C oder Cmd C.'; } };
$('teilen').onclick = async () => {
  $('geteilt').textContent = '';
  if (!HAUS) return; try { await namen(); } catch { return; } gewaehlt = true; merke(); const url = location.href;
  if (navigator.share && matchMedia('(pointer: coarse)').matches) { try { await navigator.share({ title: `Unsere Insel: ${HAUS.name}`, url }); return; } catch (e) { if (e.name === 'AbortError') return; } }
  try { await navigator.clipboard.writeText(url); $('geteilt').textContent = 'Link ist kopiert.'; } catch { $('geteilt').textContent = 'Der Link steht jetzt oben in der Adresszeile.'; }
};

/* ---------- Start ---------- */
async function ausAdresse() {
  const h = new URLSearchParams(location.hash.slice(1)), w = h.get('strasse'); if (!w) return false;
  const L = await namen(), i = Math.max(L.findIndex(q => q.join('|') === w), L.findIndex(q => q[0] === w)); if (i < 0) return false;
  n = Math.max(0, Math.min(3, Math.round(+h.get('ueber')) || 0)); document.querySelector(`#regel input[value="${n}"]`).checked = true; gewaehlt = true; await strasse(i, h.get('nr') || undefined); return true;
}
addEventListener('hashchange', ausAdresse);
(async () => {
  /* Erst Überschrift und Schrift zeigen, dann die Kartendaten holen */
  const warte = t => new Promise(r => setTimeout(r, t)); await Promise.race([Promise.all([document.fonts?.load('700 1em Lesen'), document.fonts?.load('400 1em Lesen')]), warte(1500)]); await Promise.race([new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), warte(300)]); await warte(80);
  if (await ausAdresse()) return;
  const d = $('f').dataset; strasse(+d.s, d.nr, d.name);
})();
document.fonts?.ready.then(() => { held.neu(); neuk?.neu(); });
