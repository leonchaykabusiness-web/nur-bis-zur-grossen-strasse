'use strict';
const $ = i => document.getElementById(i), OX = 370000, OY = 5799000;
const fz = (n, d = 0) => n.toLocaleString('de-DE', { maximumFractionDigits: d }), meter = m => m >= 1000 ? fz(m / 1000, 1) + '\u00a0km' : fz(Math.max(10, Math.round(m / 10) * 10)) + '\u00a0m';
const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const reihe = L => L.length < 2 ? L.join('') : L.slice(0, -1).join(', ') + ' und ' + L.at(-1);
const WORT = ['keine', 'eine', 'zwei', 'drei', 'vier', 'fünf', 'sechs', 'sieben', 'acht', 'neun', 'zehn', 'elf', 'zwölf'], zahlwort = n => WORT[n] || fz(n);
const norm = t => t.toLowerCase().replace(/ß/g, 'ss').replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/str\.?(?=$|[\s,])/g, 'strasse').replace(/[^a-z0-9]/g, '').replace(/([a-z])\1+/g, '$1'); /* doppelte Buchstaben zählen einfach: Kottbusser findet auch, wer Kottbuser schreibt */

/* ---------- Adresse ---------- */
let NAMEN = null, NORM, VOLL, str = -1, strname = '', HAEUSER = [], HAUS = null, auftrag = 0, n = 0;
const namen = () => hole('strassen.json').then(L => { if (!NAMEN) { NAMEN = L.map(s => s.split('|')); NORM = NAMEN.map(s => norm(s[0])); VOLL = NAMEN.map(s => norm(s.join(' '))); } return NAMEN; });
const zeig = i => NAMEN[i][0] + (NAMEN[i][1] ? ` (${NAMEN[i][1]})` : '');
const haeuser = async s => { const T = await hole(`adr/${Math.floor(s / 40)}.json`); let x = 0, y = 0; return T[s].map(h => ({ nr: h[0], x: x += h[1], y: y += h[2], insel: h[3], esb: h[4], k: h[5], weg: h[6], andere: h[7] ?? -1, anderer: h[8] })); };
async function strasse(s, nr, name) {
  const a = ++auftrag; $('fehler').textContent = ''; $('nr').disabled = true;
  try {
    const L = await haeuser(s); if (a !== auftrag) return; str = s; HAEUSER = L;
    strname = NAMEN ? zeig(s) : name; if (!feldStr.getippt) $('str').value = strname; const i = nummern(nr); if (nr && i < 0) $('fehler').textContent = `Die Nummer ${nr} steht nicht in der Adressliste. Wählt rechts eine andere.`; $('nr').disabled = false; await haus(a);
  } catch (f) { if (a === auftrag) { zurueck(); $('fehler').textContent = `Die Daten${NAMEN ? ` für „${zeig(s)}“` : ''} konnten nicht geladen werden. Prüft die Verbindung und wählt die Straße noch einmal.`; } console.error(f); } finally { if (a === auftrag) $('nr').disabled = false; }
}
const nummern = nr => { $('nr').replaceChildren(...HAEUSER.map((h, i) => new Option(h.nr, i))); const i = HAEUSER.findIndex(h => h.nr === nr); $('nr').value = Math.max(0, i); return i; };
/* Klappt das Laden nicht, gehören Straße und Nummer wieder zur letzten fertigen Antwort. So steht nie eine alte Antwort unter einer neuen Adresse */
function zurueck() { if (!HAUS) return; ({ str, strname, liste: HAEUSER } = HAUS); nummern(HAUS.nr); if (!feldStr.getippt) $('str').value = strname; }
/* a ist die Nummer des Auftrags. Ist inzwischen ein neuer da, zählt dieser hier nicht mehr */
async function haus(a) {
  const h = HAEUSER[+$('nr').value], [J, S, W] = await Promise.all([inselnLaden(), hole('schulen.json'), HAEUSER.length && h.k >= 0 ? hole(`weg/${h.esb}.json`) : null]); if (a !== auftrag) return;
  HAUS = { ...h, str, strname, liste: HAEUSER, name: strname.replace(/ \(.*/, '') + ' ' + h.nr, S, weglinie: null, ueber: [] };
  if (W) { let i = h.k; const p = [h.x, h.y]; while (i >= 0) { p.push(W[i][0], W[i][1]); if (W[i][2] < 0) HAUS.ziel = S.schule[W[i][4]]; const st = W[i][3], v = HAUS.ueber.at(-1); if (st >= 0 && !(v && (v.st === st || v.name === S.stelle[st][0] && Math.hypot(v.x - S.stelle[st][3], v.y - S.stelle[st][4]) < 45))) HAUS.ueber.push({ st, name: S.stelle[st][0], an: S.stelle[st][1], art: S.stelle[st][2], x: S.stelle[st][3], y: S.stelle[st][4] }); i = W[i][2]; } HAUS.weglinie = p; }
  D = weite(J, h.insel); kette(J); zeigen(); merke(); stadtInfo?.(); schuleNeu?.();
}
const merke = () => { if (NAMEN && gewaehlt) history.replaceState(null, '', '#' + new URLSearchParams({ strasse: NAMEN[str].join('|'), nr: HAUS.nr, ueber: vorgefuehrt < 0 ? n : vorgefuehrt })); };
let gewaehlt = false;
/* Genau dieser Name zuerst, und zwar alle: Es gibt elf Waldstraßen. V ist der Name mit Ortsteil, damit auch „Bahnhofstraße Schöneberg“ gefunden wird */
const suche = (Q, t, V = Q) => { const q = norm(t), L = [[], [], []]; if (q.length < 2) return []; for (let i = 0; i < Q.length; i++) { const r = Q[i] === q ? 0 : V[i].startsWith(q) ? 1 : Q[i].includes(q) ? 2 : 3; if (r < 3 && (!r || L[r].length < 7)) L[r].push(i); } return L.flat().slice(0, Math.max(7, L[0].length)); };
/* „Mainzer Straße 17“ sucht die Straße und merkt sich die Nummer. Postleitzahl und „Berlin“ dahinter stören nicht, ein Ortsteil hilft */
const putz = t => t.replace(/[\s,]+1\d{4}\b.*$/, '').replace(/[\s,]+berlin\s*$/i, '');
const sucheStr = t => { t = putz(t); const L = suche(NORM, t, VOLL), m = L.length ? null : t.match(/^(.*\D)\s*?(\d+ ?[a-z]?)\s*$/i) || t.match(/^(.*\D)\s*?(\d+ ?[a-z]?)[\s,]+(\D+)$/i); return m ? [suche(NORM, m[1] + (m[3] ? ' ' + m[3] : ''), VOLL), m[2].replace(' ', '').toLowerCase()] : [L, '']; };
/* Ein Suchfeld mit Vorschlägen, gleich bedient für Adresse, Freunde und Schule.
   Bei langsamem Netz ist man schneller als die Daten: Die Eingabe bleibt stehen, und nach dem Laden erscheinen die Vorschläge dazu */
function suchfeld(e, l, o) {
  let vs = [], vi = -1, vn = ''; const z = { getippt: false }, meld = t => { o.fehler.textContent = t; };
  const zu = () => { vs = []; vi = -1; l.replaceChildren(); e.setAttribute('aria-expanded', 'false'); e.removeAttribute('aria-activedescendant'); };
  const male = () => { l.innerHTML = vs.map((s, i) => `<li role="option" id="${l.id}${i}" aria-selected="${i === vi}">${esc(o.text(s))}</li>`).join('') || (e.value.length > 1 ? `<li role="option" aria-disabled="true" aria-selected="false">Keine ${o.was} gefunden</li>` : ''); e.setAttribute('aria-expanded', vs.length > 0); vi >= 0 ? e.setAttribute('aria-activedescendant', l.id + vi) : e.removeAttribute('aria-activedescendant'); };
  const nimm = i => { const s = vs[i]; if (s == null) return; const nr = vn; zu(); z.getippt = false; o.nimm(s, nr); };
  /* Wer den ganzen Namen tippt und weitergeht, hat gewählt. Sonst kommt der alte Eintrag zurück */
  const weg = () => { if (!o.da()) return zu(); if (z.getippt) { const [L, nr] = o.suche(e.value), w = putz(e.value), q = norm(nr ? w.replace(/\s*\d+ ?[a-z]?(?=\s*$|[\s,]+\D+$)/i, '') : w), G = L.filter(i => norm(o.text(i).replace(/ \(.*/, '')) === q || norm(o.text(i)) === q); if (G.length === 1 && (nr || o.text(G[0]) !== o.alt())) { vs = G; vn = nr; return nimm(0); } } zu(); z.getippt = false; o.weg ? o.weg(e.value) : e.value = o.alt(); };
  e.oninput = async () => {
    meld(''); z.getippt = true; const noch = o.da() ? 0 : setTimeout(() => { if (!o.da()) meld(`Einen Moment, die ${o.viele} werden noch geladen.`); }, 500);
    try { await o.laden(); } catch { return meld(`Die ${o.viele} konnten nicht geladen werden. Prüft die Verbindung und tippt noch einmal.`); } finally { clearTimeout(noch); }
    if (noch) meld(''); if (document.activeElement !== e) return weg(); [vs, vn] = o.suche(e.value); vi = vs.length ? 0 : -1; male();
  };
  e.onfocus = () => { o.laden().catch(() => {}); e.select(); }; e.onblur = weg;
  e.onclick = () => { if (!z.getippt) e.select(); }; /* nach einer Auswahl ist das Feld noch aktiv, ein Klick soll neu anfangen */
  e.onkeydown = k => { if (k.key === 'ArrowDown' || k.key === 'ArrowUp') { k.preventDefault(); if (vs.length) { vi = (vi + (k.key === 'ArrowDown' ? 1 : -1) + vs.length) % vs.length; male(); } } else if (k.key === 'Enter') { k.preventDefault(); if (vi >= 0) nimm(vi); else if (e.value.trim() && !(o.da() && e.value === o.alt())) meld(`Diese ${o.was} steht nicht in der ${o.liste}. Prüft die Schreibweise.`); } else if (k.key === 'Escape') zu(); };
  /* Gewählt wird erst beim Antippen. Beim Aufsetzen des Fingers würde schon jedes Wischen über die Liste etwas auswählen */
  l.onmousedown = k => k.preventDefault(); l.onclick = k => { const q = k.target.closest('li[id]'); if (q) nimm(+q.id.slice(l.id.length)); };
  return z;
}
const STRASSE = { laden: namen, da: () => !!NAMEN, suche: sucheStr, text: zeig, was: 'Straße', viele: 'Straßen', liste: 'Adressliste' };
const feldStr = suchfeld($('str'), $('vor'), { ...STRASSE, fehler: $('fehler'), alt: () => str >= 0 ? strname = zeig(str) : '', nimm: (s, nr) => { gewaehlt = true; strasse(s, nr); } });
$('nr').onchange = async () => {
  const a = ++auftrag; gewaehlt = true; $('fehler').textContent = '';
  try { await namen(); await haus(a); } catch { if (a !== auftrag) return; zurueck(); $('fehler').textContent = 'Die Daten konnten nicht geladen werden. Prüft die Verbindung und wählt die Nummer noch einmal.'; }
}; $('f').onsubmit = e => e.preventDefault();

/* ---------- Zu Freunden ---------- */
let FREUND = null, KETTE = new Set(), FH = [], fs = -1, fauftrag = 0;
/* Inseln auf dem Weg mit den wenigsten großen Straßen. Gibt es mehrere, zählt der mit den kürzesten Sprüngen */
function kette(J) {
  KETTE = new Set(); if (!FREUND || !HAUS) return; const z = FREUND.insel, mitte = i => [(J.b[i][0] + J.b[i][2]) / 2, (J.b[i][1] + J.b[i][3]) / 2]; if (!D.has(z)) return;
  const von = new Map([[HAUS.insel, [0, -1]]]); for (const u of D.keys()) { if (!von.has(u)) continue; const [a, b] = mitte(u); for (const v of J.nb[u]) if (D.get(v) === D.get(u) + 1) { const [x, y] = mitte(v), w = von.get(u)[0] + Math.hypot(x - a, y - b); if (!von.has(v) || w < von.get(v)[0]) von.set(v, [w, u]); } }
  for (let i = z; i >= 0; i = von.get(i)[1]) KETTE.add(i);
}
function freundText(J) {
  const a = $('fantwort'); if (!FREUND || !HAUS) return void (a.textContent = ''); const d = D.get(FREUND.insel), luft = `Luftlinie sind es ${meter(Math.hypot(FREUND.x - HAUS.x, FREUND.y - HAUS.y))}.`,
    /* Der Name der Straße, die beide Inseln trennt. Wechselt sie den Namen oder liegen sie über Eck, sind es mehrere */
    dort = d === 1 ? (J.zw?.[HAUS.insel][J.nb[HAUS.insel].indexOf(FREUND.insel)] || []).map(i => J.rand[HAUS.insel][i]) : [];
  if (HAUS.insel < 0 || FREUND.insel < 0) return void (a.innerHTML = `<b>${HAUS.insel < 0 ? 'Eure Adresse' : 'Diese Adresse'} liegt auf einem kleinen Rest zwischen großen Straßen.</b> Wie viele Straßen dazwischenliegen, lässt sich hier nicht sagen. ${luft}`);
  a.innerHTML = d === 0 ? `<b>Ihr wohnt auf derselben Insel.</b> Euer Kind muss über keine große Straße. ${luft}` : !d ? `<b>Dorthin führt kein Weg nur über Ampeln und Zebrastreifen.</b> ${luft}` : `<b>Dazwischen ${d === 1 ? `liegt eine große Straße${dort.length ? ': ' + esc(dort.join(', ').replace(/, ([^,]*)$/, ' oder $1')) : ''}.` : `liegen mindestens ${zahlwort(d)} große Straßen.`}</b> ${d <= n ? 'Eure Regel reicht dafür.' : 'Eure Regel reicht dafür noch nicht.'} ${luft}`;
}
async function freund(i) { FREUND = i < 0 ? null : FH[i]; const J = await inselnLaden(); kette(J); if (HAUS) zeigen(); }
const feldFreund = suchfeld($('fstr'), $('fvor'), { ...STRASSE, fehler: $('ffehler'), alt: () => fs >= 0 ? zeig(fs) : '',
  weg: t => { if (!t.trim()) { fauftrag++; fs = -1; FH = []; $('fnr').replaceChildren(new Option('')); $('fnr').disabled = true; freund(-1); } else if (fs >= 0) $('fstr').value = zeig(fs); else $('ffehler').textContent = 'Wählt eine Straße aus den Vorschlägen.'; },
  nimm: async (s, nr) => {
    const a = ++fauftrag; $('fstr').value = zeig(s); $('ffehler').textContent = ''; $('fnr').disabled = true;
    try { const L = await haeuser(s); if (a !== fauftrag) return; fs = s; FH = L; $('fnr').disabled = false; $('fnr').replaceChildren(...L.map((h, i) => new Option(h.nr, i))); const i = L.findIndex(h => h.nr === nr); $('fnr').value = Math.max(0, i); if (nr && i < 0) $('ffehler').textContent = `Die Nummer ${nr} steht nicht in der Adressliste. Wählt rechts eine andere.`; await freund(Math.max(0, i)); } catch { if (a !== fauftrag) return; $('fstr').value = fs >= 0 ? zeig(fs) : ''; $('fnr').disabled = fs < 0; $('ffehler').textContent = `Die Daten für „${zeig(s)}“ konnten nicht geladen werden. Prüft die Verbindung und wählt die Straße noch einmal.`; }
  } });
$('fnr').onchange = e => freund(+e.target.value); $('ff').onsubmit = $('sf').onsubmit = e => e.preventDefault();

/* ---------- Erreichbare Inseln ---------- */
let D = new Map(), JI = null, hoch = null, ring = {}, anim = 0;
function weite(J, start) { const d = new Map([[start, 0]]), q = [start]; if (start < 0) return new Map(); for (const u of q) for (const v of J.nb[u]) if (!d.has(v)) { d.set(v, d.get(u) + 1); q.push(v); } return d; }
const oben = i => (D.has(i) && D.get(i) <= n) || KETTE.has(i);
const breit = matchMedia('(min-width: 68.75em)');
const held = new Karte($('karte'), k => {
  if (!JI || !HAUS) { k.x.fillStyle = meerfarbe(); k.x.fillRect(0, 0, k.W, k.H); return; }
  const T = k.sichtbareKacheln(), da = oben; grundbild(k, JI, hoch, ring, T);
  const g = k.S > .16 ? 9 : k.S > .07 ? 6.5 : 5;
  if (k.S > .05) for (const t of T) for (const q of t.quer) { const u = da(q[4]), v = da(q[5]); if (u !== v && !(u && v)) k.steg(...q.slice(0, 4), g * .8, false); }
  for (const t of T) for (const q of t.quer) if (da(q[4]) && da(q[5]) && q[4] !== q[5] && D.get(q[4]) !== D.get(q[5])) k.steg(...q.slice(0, 4), g);
  for (const t of T) for (const q of t.spiel) if (da(q[2])) k.punkt(q[0], q[1], k.S > .1 ? 6 : 4, FARBE.spiel);
  HAUS.S.schule.forEach(q => { if (da(q[2]) && q !== HAUS.ziel) k.punkt(q[0], q[1], k.S > .1 ? 7.5 : 5, FARBE.schule); });
  const belegt = []; if (HAUS.weglinie) { k.linie(HAUS.weglinie, FARBE.tinte, 4); HAUS.ueber.forEach((u, i) => { const p = k.px(u.x, u.y); belegt.push(k.schild(String(i + 1), p[0], p[1], '#fff', FARBE.tinte)); }); }
  if (HAUS.ziel) { const p = k.px(HAUS.ziel[0], HAUS.ziel[1]); k.punkt(HAUS.ziel[0], HAUS.ziel[1], 9, FARBE.schule); belegt.push(k.schild('Schule', p[0], p[1] - 27, FARBE.schule)); }
  if (FREUND) belegt.push(k.schild('Freunde', ...k.px(FREUND.x, FREUND.y), FARBE.spiel));
  belegt.push(k.schild(HAUS.nr, ...k.px(HAUS.x, HAUS.y), FARBE.tinte)); const rand = new Set([...D].filter(e => oben(e[0])).flatMap(e => JI.rand[e[0]])); strassennamen(k, T, s => rand.has(s), belegt);
  if (breit.matches) { const r = k.feld()[0], v = k.x.createLinearGradient(r - 90, 0, r + 10, 0); v.addColorStop(0, meerfarbe()); v.addColorStop(1, meerfarbe().replace('#74bfe0', 'rgb(116,191,224)').replace('rgb(', 'rgba(').replace(')', ',0)')); k.x.fillStyle = v; k.x.fillRect(0, 0, r + 10, k.H); }
});
/* Am großen Bildschirm steht links der Text: Insel und Schule sollen rechts davon Platz finden */
let spalte = 0; const masse = held.masse.bind(held); held.masse = () => { masse(); spalte = document.querySelector('.unten').getBoundingClientRect().right - $('karte').getBoundingClientRect().left + 24; }; held.masse();
held.feld = () => breit.matches ? [spalte, 40, held.W - 36, Math.min(held.H, innerHeight) - 40] : [14, 22, held.W - 14, held.H - 22];
/* Beim ersten Öffnen: Erst läuft Wasser in die großen Straßen, dann versinkt, was ohne sie nicht zu erreichen ist */
if (!ruhig) wasser = 0;
function flut() {
  cancelAnimationFrame(anim); const ziel = i => oben(i) ? 1 : 0, start = !hoch, dauer = start ? 1700 : 1100; if (!hoch) hoch = new Float32Array(JI.p.length).fill(ruhig ? 0 : 1); const von = hoch.slice(), w0 = wasser, z = performance.now(), weich = u => { u = Math.min(1, Math.max(0, u)); return u * u * (3 - 2 * u); };
  if (ruhig || document.hidden) { wasser = 1; hoch = hoch.map((_, i) => ziel(i)); held.neu(); return; }
  const s = t => { const u = Math.min(1, Math.max(0, (t - z) / dauer)), e = weich(start ? (u - .45) / .55 : u); wasser = w0 + (1 - w0) * weich(start ? u / .5 : u * 2); for (let i = 0; i < hoch.length; i++) hoch[i] = von[i] + (ziel(i) - von[i]) * e; held.neu(); if (u < 1) anim = requestAnimationFrame(s); }; anim = requestAnimationFrame(s);
}
let erst = true;
async function zeigen() {
  JI = await inselnLaden(); const da = [...D].filter(e => e[1] <= n).map(e => e[0]), menge = new Set(da), S = HAUS.S; ring = Object.fromEntries(D);
  const sp = da.reduce((s, i) => s + JI.sp[i], 0), gs = S.schule.filter(q => menge.has(q[2])).length, ha = da.reduce((s, i) => s + JI.ha[i], 0);
  const spt = sp ? sp === 1 ? 'einen Spielplatz' : `${zahlwort(sp)} Spielplätze` : 'keinen Spielplatz', gst = gs ? gs === 1 ? 'eine Grundschule' : `${zahlwort(gs)} Grundschulen` : 'keine Grundschule';
  $('haupt').textContent = da.length ? `${n ? 'Euer Kind erreicht' : 'Auf eurer Insel gibt es'} ${spt} und ${gst}.` : 'Diese Adresse liegt auf einem kleinen Rest zwischen großen Straßen. Eine eigene Insel zeigt die Karte hier nicht.';
  const gr = n ? [] : JI.rand[HAUS.insel] || [], kurz = gr.length > 6 ? [...gr.slice(0, 5), zahlwort(gr.length - 5) + ' weiteren großen Straßen'] : gr; $('grenze').textContent = da.length ? `Das sind etwa ${fz(Math.max(1, ha < 100 ? Math.round(ha / .714) : Math.round(ha / 7.14) * 10))} Fußballfelder.${gr.length ? ` Die Insel endet an: ${reihe(kurz)}.` : ''}` : '';
  schulweg(S, D.get(HAUS.ziel?.[2])); freundText(JI);
  const b = rahmen([...da.map(i => JI.b[i]), ...(FREUND ? [[FREUND.x - 150, FREUND.y - 150, FREUND.x + 150, FREUND.y + 150]] : []), ...[...KETTE].filter(i => D.get(i) > n && i !== FREUND.insel).map(i => JI.b[i]), [HAUS.x - 150, HAUS.y - 150, HAUS.x + 150, HAUS.y + 150], HAUS.weglinie || []]); held.zeige(b, erst); erst = frei = false; $('karte').style.touchAction = ''; flut();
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
    z.push('<p><a href="#eure-schule">Alle Wege zu dieser Schule</a></p>');
  }
  $('schule').innerHTML = z.join('');
}
let vorgefuehrt = -1; /* Regel vor der Vorführung im Rundgang, -1: keine Vorführung */
$('regel').onchange = e => { vorgefuehrt = -1; n = +e.target.value; gewaehlt = true; if (HAUS) { zeigen(); namen().then(merke); } };
/* Mit dem Finger lässt sich die Karte erst nach dem Vergrößern schieben, vorher scrollt er die Seite */
let frei = false; const lupe = f => { held.zoom(f); frei = held.S > held.passS * 1.05; $('karte').style.touchAction = frei ? 'none' : ''; }; $('naeher').onclick = () => lupe(1.5); $('weiter').onclick = () => lupe(1 / 1.5);
let zug = null; $('karte').onpointerdown = e => { if (e.pointerType === 'mouse' || (frei && e.isPrimary)) { zug = [e.clientX, e.clientY, ...held.m]; $('karte').setPointerCapture(e.pointerId); } };
$('karte').onpointermove = e => { if (zug) { cancelAnimationFrame(held.lauf); held.m = [zug[2] - (e.clientX - zug[0]) / held.S, zug[3] + (e.clientY - zug[1]) / held.S]; held.neu(); } }; $('karte').onpointerup = $('karte').onpointercancel = () => zug = null;

/* ---------- Karte für den Kühlschrank ---------- */
/* Das Blatt ist 1000 Punkte breit und doppelt so fein gezeichnet, damit Straßennamen auf Papier lesbar sind */
let druckt = false;
async function blatt(knopf, karte, hoehe, texte) {
  if (druckt) return; druckt = true; const text = knopf.textContent;
  const c = document.createElement('canvas'); c.style.cssText = `position:absolute;left:-9999px;width:1000px;height:${hoehe}px`; document.body.append(c); const k = new Karte(c, karte.malen); k.masse = () => { k.W = 1000; k.H = hoehe; k.q = 2; if (c.width !== 2000) { c.width = 2000; c.height = 2 * hoehe; } }; c.width = 0; k.masse(); k.feld = () => [24, 24, 976, hoehe - 24];
  const b = karte.passend; k.S = Math.min(952 / (b[2] - b[0]), (hoehe - 48) / (b[3] - b[1]), 1.6); k.m = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; k.sichtbareKacheln();
  /* Erst drucken, wenn alle Kartenteile da sind, höchstens nach acht Sekunden */
  for (let i = 0; i < 80 && (i < 5 || Object.values(kacheln).includes(null)); i++) { if (i === 5) knopf.textContent = 'Karte wird vorbereitet'; await new Promise(r => setTimeout(r, 100)); }
  knopf.textContent = text; druckt = false;
  /* Wer in der Zwischenzeit etwas anderes gewählt hat, bekommt das Blatt dafür */
  if (karte.passend !== b) { c.remove(); return blatt(knopf, karte, hoehe, texte); }
  const [ort, regel, rand, liste = ''] = texte(); k.jetzt(); $('druckbild').src = c.toDataURL('image/png'); await $('druckbild').decode(); c.remove();
  $('druckort').textContent = ort; $('druckregel').textContent = regel; $('druckrand').textContent = rand; $('druckliste').innerHTML = liste; document.body.classList.toggle('schulblatt', !!liste); document.body.classList.add('blatt'); print();
}
/* Auf dem Blatt stehen alle Grenzstraßen, nicht nur die längsten */
$('drucken').onclick = e => HAUS && blatt(e.currentTarget, held, 487, () => ['Meine Insel: ' + HAUS.name, n ? `Ich darf über ${zahlwort(n)} große Straße${n > 1 ? 'n' : ''}, immer an Ampel oder Zebrastreifen.` : 'Ich darf bis zur großen Straße.', !n && JI.rand[HAUS.insel]?.length ? `Hier ist Schluss: ${reihe(JI.rand[HAUS.insel])}.` : $('grenze').textContent]);
/* Das iPhone meldet das Ende des Druckens schon, während der Druckdialog noch offen ist. Mit Touchscreen bleibt das Blatt deshalb bis zur nächsten Berührung */
const druckEnde = () => document.body.classList.remove('blatt');
addEventListener('afterprint', () => matchMedia('(any-pointer: coarse)').matches ? addEventListener('pointerdown', druckEnde, { once: true }) : druckEnde());

/* ---------- Berlin als Inselmeer ---------- */
/* Baut eine Karte erst, wenn sie in die Nähe kommt. Klappt das Laden nicht, steht es bei hin, und alle fünf Sekunden folgt ein neuer Versuch */
const spaet = (el, hin, f) => {
  const T = 'Die Karte lädt nicht. Sie erscheint, sobald die Verbindung wieder da ist.', vorher = hin.innerHTML;
  const o = new IntersectionObserver(async e => { if (!e.some(q => q.isIntersecting)) return; o.disconnect(); try { await f(); if (hin.textContent === T) hin.innerHTML = vorher; } catch (g) { console.error(g); hin.textContent = T; setTimeout(() => o.observe(el), 5000); } }, { rootMargin: '500px' }); o.observe(el);
};
let gewInsel = -1, stadtInfo = null;   /* Wer eine Adresse gewählt hat, findet seine Insel hier wieder, auch ohne Maus */
const farbeAnteil = a => a < 0 ? '#e9f6fc' : a >= 80 ? '#ffd968' : a >= 20 ? '#f39a4a' : '#c8321f';
spaet($('stadt'), $('stadtinfo'), async () => {
  const J = await inselnLaden(), k = new Karte($('stadt'), k => { const c = k.x; k.inWelt(); c.lineJoin = 'round'; for (let i = 0; i < J.p.length; i++) { c.fillStyle = farbeAnteil(J.ki[i] >= 5 ? J.an[i] : -1); c.fill(J.p[i], 'evenodd'); } if (gewInsel >= 0) { c.strokeStyle = FARBE.tinte; c.lineWidth = 3 / k.S; c.stroke(J.p[gewInsel]); } k.inPx(); });
  k.feld = () => [6, 6, k.W - 6, k.H - 6]; k.zeige(rahmen(J.b), true);
  const treffer = e => { const r = k.c.getBoundingClientRect(), [x, y] = k.welt(e.clientX - r.left, e.clientY - r.top); k.x.setTransform(1, 0, 0, 1, 0, 0); let t = -1; for (let i = 0; i < J.p.length; i++) { const b = J.b[i]; if (x > b[0] && x < b[2] && y > b[1] && y < b[3] && k.x.isPointInPath(J.p[i], x, y, 'evenodd')) t = i; } return t; };
  const info = (i, neu) => { if ((i === gewInsel && !neu) || i < 0) return; gewInsel = i; k.neu(); $('stadtinfo').textContent = `${gewaehlt && i === HAUS?.insel ? 'Eure Insel' : 'Insel'} in ${J.ort[i] || 'Berlin'}: ${J.ki[i] >= 5 ? `rund ${fz(J.ki[i] < 100 ? J.ki[i] : Math.round(J.ki[i] / 10) * 10)} Kinder zwischen 6 und 9` : 'kaum Kinder zwischen 6 und 9'}, ${J.sp[i] === 1 ? 'ein Spielplatz' : `${J.sp[i] ? fz(J.sp[i]) : 'keine'} Spielplätze`}${J.ki[i] >= 5 && J.an[i] >= 0 ? `. Bei ${J.an[i]} von 100 Kindern liegt die Schule auf der Insel.` : '.'}`; };
  k.c.onpointermove = e => info(treffer(e)); k.c.onclick = e => info(treffer(e)); stadtInfo = () => { if (!gewaehlt || !HAUS) return; if (HAUS.insel >= 0) return info(HAUS.insel, true); gewInsel = -1; k.neu(); $('stadtinfo').textContent = 'Eure Adresse liegt auf einem kleinen Rest zwischen großen Straßen. Eine eigene Insel hat sie hier nicht.'; }; stadtInfo();
});

/* ---------- Eure Schule: alle Wege eines Einschulungsbereichs ---------- */
let schuleNeu = null;
spaet($('skarte'), $('sfehler'), async () => {
  const [J, S] = await Promise.all([inselnLaden(), hole('schulen.json')]), voll = new Float32Array(J.p.length).fill(1), leer = {}, name = i => `${S.schule[i][3]} (${S.bezirk[S.schule[i][4]]})`, Q = S.schule.map((q, i) => q[5] < 0 ? '' : norm(name(i))); let wahl = -1, ohne = null, selbst = false, W = [], stufen = [], ue = [], mal = 0;
  const k = new Karte($('skarte'), k => {
    if (wahl < 0 && !ohne) return; const T = k.sichtbareKacheln(), c = k.x; grundbild(k, J, voll, leer, T); c.lineCap = c.lineJoin = 'round';
    if (ohne) { S.schule.forEach(q => k.punkt(q[0], q[1], 9, FARBE.schule)); return strassennamen(k, T, () => true, [k.schild(ohne.nr, ...k.px(ohne.x, ohne.y), FARBE.tinte)]); }
    const strich = (P, b, f) => { c.beginPath(); for (const i of P) { const q = W[i], z = W[q[2]]; c.moveTo(...k.px(q[0], q[1])); c.lineTo(...k.px(z[0], z[1])); } c.lineWidth = b; c.strokeStyle = f; c.stroke(); };
    for (const [b, P] of stufen) strich(P, b + 3, '#fff'); for (const [b, P] of stufen) strich(P, b, FARBE.tinte);
    const belegt = ue.map(([st], i) => { const q = S.stelle[st]; return k.schild(String(i + 1), ...k.px(q[3], q[4]), '#fff', FARBE.tinte); });
    S.schule.forEach((q, i) => { if (q[5] !== S.schule[wahl][5]) return; const p = k.px(q[0], q[1]); k.punkt(q[0], q[1], 9, FARBE.schule); belegt.push(k.schild('Schule', p[0], p[1] - 27, FARBE.schule)); }); strassennamen(k, T, () => true, belegt);
  });
  k.feld = () => [34, 44, k.W - 34, k.H - 34];
  const zeig = async (i, sofort) => {
    const a = ++mal, e = S.schule[i][5], X = await hole(`weg/${e}.json`).catch(f => { if (a === mal) throw f; }); if (a !== mal) return; wahl = i; ohne = null; $('sdruck').disabled = false; W = X; const B = S.bereich[e], alle = S.schule.filter(q => q[5] === e).map(q => q[3]); ue = B.ue;
    const G = [[0, 1.5], [3, 3], [10, 5], [30, 8], [80, 12]]; stufen = G.map(([ab, b], j) => [b, X.map((_, i) => i).filter(i => X[i][2] >= 0 && X[i][4] >= ab && X[i][4] < (G[j + 1]?.[0] ?? 1e9))]);
    if (!feldSchule.getippt) $('sname').value = name(i); const viele = v => fz(v >= 100 ? Math.round(v / 10) * 10 : v);
    const satz = `${alle.length > 1 ? `${reihe(alle)} teilen sich einen Einschulungsbereich. Dort` : 'Im Einschulungsbereich'} wohnen rund ${viele(B.k)} Kinder zwischen 6 und 9 Jahren. ${B.null >= 99 ? 'Alle erreichen die Schule ohne große Straße.' : `${100 - B.null} von 100 müssen über eine große Straße, die meisten hier:`}`; if ($('stext').textContent !== satz) $('stext').textContent = satz;
    const liste = B.null >= 99 ? '' : ue.map(([st, z]) => `<li>${esc(uebername({ name: S.stelle[st][0], an: S.stelle[st][1], art: S.stelle[st][2] }))} <b>rund ${viele(z)} Kinder</b></li>`).join(''); if ($('sliste').innerHTML !== liste) $('sliste').innerHTML = liste; if (B.null >= 99) ue = [];
    $('skarte').setAttribute('aria-label', `Karte der Schulwege: ${name(i)}. ${$('stext').textContent}`); k.zeige(rahmen([X.filter(q => q[2] < 0 || q[4] > 0).flatMap(q => [q[0], q[1]])]), sofort);
  };
  const feldSchule = suchfeld($('sname'), $('svor'), { laden: async () => {}, da: () => true, suche: t => [suche(Q, t), ''], text: name, was: 'Schule', viele: 'Schulen', liste: 'Schulliste', fehler: $('sfehler'), alt: () => wahl < 0 ? '' : name(wahl), nimm: i => { const vor = selbst; selbst = true; zeig(i).catch(() => { selbst = vor; $('sname').value = wahl < 0 ? '' : name(wahl); $('sfehler').textContent = 'Die Schulwege konnten nicht geladen werden. Prüft die Verbindung und wählt die Schule noch einmal.'; }); } });
  /* Wer schon getippt hat, bevor die Schulen da waren, bekommt die Vorschläge jetzt */
  if ($('sname').value !== $('sname').defaultValue) $('sname').oninput();
  $('sdruck').onclick = e => wahl >= 0 && blatt(e.currentTarget, k, 404, () => [S.schule[wahl][3], $('stext').textContent.replace(', die meisten hier:', '.'), 'Je dicker die Linie, desto mehr Kinder gehen dort entlang, wenn alle den kürzesten Weg über Ampeln und Zebrastreifen nehmen. Das ist eine Grundlage zum Reden, kein fertiger Schulwegplan.', $('sliste').innerHTML || '<li>Kein Übergang nötig</li>']);
  /* Solange niemand selbst eine Schule wählt, gehört die Karte zur Adresse von oben */
  schuleNeu = (sofort, eigene) => { if (eigene) selbst = false; if (selbst || !HAUS) return;
    /* Ohne zuständige Schule zeigt die Karte die Umgebung der Adresse, und das Feld ist leer */
    if (!HAUS.ziel) { mal++; wahl = -1; ohne = HAUS; $('sdruck').disabled = true; if (!feldSchule.getippt) $('sname').value = ''; $('sliste').innerHTML = ''; $('stext').textContent = 'Zu eurer Adresse gibt es hier keinen Schulweg. Wählt selbst eine Grundschule aus.'; $('skarte').setAttribute('aria-label', `Karte der Umgebung von ${HAUS.name}`); return k.zeige([HAUS.x - 900, HAUS.y - 900, HAUS.x + 900, HAUS.y + 900], sofort === true); }
    const i = S.schule.findIndex(q => q === HAUS.ziel || q[3] === HAUS.ziel[3] && q[0] === HAUS.ziel[0]); if (i >= 0 && i !== wahl) zeig(i, sofort === true).catch(() => { $('sfehler').textContent = 'Die Schulwege konnten nicht geladen werden. Prüft die Verbindung.'; }); };
  schuleNeu(true);
});

/* ---------- Fünfzehn Stellen ---------- */
let QU = [], wahl = 0, neuk = null;
spaet($('stellen'), $('neutext'), async () => {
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

/* ---------- Zugeklappte Antworten: Links darauf und der Druck öffnen sie ---------- */
document.addEventListener('click', e => { const z = e.target.closest('a[href^="#"]')?.hash.slice(1), d = z && $(z); if (d?.tagName === 'DETAILS') d.open = true;
  if (z === 'eure-schule') schuleNeu?.(false, true); /* „Alle Wege zu dieser Schule“ meint die Schule der Adresse, auch wenn unten schon eine andere gewählt war */
  /* Mit gewählter Adresse selbst hinscrollen, sonst löscht der Sprung sie aus der Adresszeile */
  if (!d || !location.hash.includes('strasse=') || e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); history.pushState(null, '', location.href); d.scrollIntoView(); if (!d.matches('a,button,input')) d.tabIndex = -1; d.focus({ preventScroll: true }); });
addEventListener('beforeprint', () => { if (!document.body.classList.contains('blatt')) document.querySelectorAll('details').forEach(d => { d.open = true; }); });

/* ---------- Start ---------- */
async function ausAdresse() {
  const h = new URLSearchParams(location.hash.slice(1)), w = h.get('strasse'); if (!w) return false;
  const L = await namen(), i = Math.max(L.findIndex(q => q.join('|') === w), L.findIndex(q => q[0] === w)); if (i < 0) return false;
  vorgefuehrt = -1; n = Math.max(0, Math.min(3, Math.round(+h.get('ueber')) || 0)); document.querySelector(`#regel input[value="${n}"]`).checked = true; gewaehlt = true; await strasse(i, h.get('nr') || undefined); return true;
}
const regel = k => { n = k; document.querySelector(`#regel input[value="${n}"]`).checked = true; if (HAUS) zeigen(); };
const RUNDGANG = [
  { ziel: '.antwort', titel: 'Eure Insel', text: 'Gebt oben eure Straße ein. Die gelbe Fläche auf der Karte ist eure Insel: So weit kommt euer Kind, ohne über eine große Straße zu gehen.' },
  { ziel: '#regel', schmal: '.held .bild', titel: 'Eine Straße weiter', text: () => `Darf euer Kind schon über eine große Straße? Dann wächst das Gebiet${n ? ' auf der Karte' : ', wie gerade auf der Karte'}. Umstellen könnt ihr das bei „Welche Regel gilt bei euch?“.`, an: () => { if (n) return; vorgefuehrt = 0; regel(1); }, ab: () => { if (vorgefuehrt < 0) return; vorgefuehrt = -1; regel(0); } },
  { ziel: '#schule', titel: 'Der Schulweg', text: 'So weit ist es zur zuständigen Grundschule. Die Nummern zeigen, an welcher Ampel oder welchem Zebrastreifen es hinübergeht.' },
  { ziel: '#ff', titel: 'Zu Freunden', text: 'Gebt eine zweite Adresse ein. Dann seht ihr, wie viele große Straßen dazwischenliegen.' },
  { ziel: '.inselmeer', schmal: '#stadt', titel: 'Ganz Berlin', text: 'Rot heißt: Hier müssen fast alle Kinder auf dem Schulweg über eine große Straße. Wählt eine Insel, dann steht ihre Zahl dabei.' },
  { ziel: '#eure-schule .zwei', titel: 'Eure Schule', text: 'Für Schulen und Elternvertretungen: Grundschule wählen, Blatt drucken und zum nächsten Elternabend mitnehmen.' },
  { ziel: '#stellen', titel: 'Wo eine Querung hilft', text: 'An diesen 15 Stellen spart ein neuer Übergang den Kindern zusammen die meisten Meter. Darunter gibt es einen Vorschlag für den Senat.' },
];
/* ---------- Rundgang ---------- */
const rundgang = () => import('./rundgang.js').then(m => m.default(RUNDGANG, $('rundgang'))).catch(() => { $('fehler').textContent = 'Der Rundgang konnte nicht geladen werden. Prüft die Verbindung und versucht es noch einmal.'; });
$('rundgang').onclick = rundgang;
/* Ein Link mit ?rundgang startet ihn gleich. Danach verschwindet der Zusatz, damit er nicht in kopierten Links landet */
const rundgangLink = () => { if (new URLSearchParams(location.search).has('rundgang')) { history.replaceState(null, '', location.pathname + location.hash); rundgang(); } };
const linkFehler = () => { $('fehler').textContent = 'Die Adresse aus dem Link konnte nicht geladen werden. Prüft die Verbindung und ladet die Seite neu.'; };
addEventListener('hashchange', () => ausAdresse().catch(linkFehler));
(async () => {
  /* Erst Überschrift und Schrift zeigen, dann die Kartendaten holen */
  const warte = t => new Promise(r => setTimeout(r, t)); await Promise.race([Promise.allSettled([document.fonts?.load('700 1em Lesen'), document.fonts?.load('400 1em Lesen')]), warte(1500)]); await Promise.race([new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), warte(300)]); await warte(80);
  /* Firefox stellt nach dem Neuladen die alte Regel wieder ein, gerechnet wird aber mit n */
  document.querySelector(`#regel input[value="${n}"]`).checked = true; let da = false, fehlt = false; try { da = await ausAdresse(); } catch { fehlt = true; }
  if (!da) { const d = $('f').dataset; await strasse(+d.s, d.nr, d.name); if (fehlt) linkFehler(); }
  rundgangLink();
})();
document.fonts?.ready.then(() => { held.neu(); neuk?.neu(); });
