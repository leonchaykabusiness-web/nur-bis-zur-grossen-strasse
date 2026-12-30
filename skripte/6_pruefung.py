"""Schritt 6: Unabhängige Prüfung der fertigen Seitendaten.

Gerechnet wird hier nur mit den ausgelieferten Dateien und den Rohdaten, nicht mit den Zwischenergebnissen:
1. Schulweg zufälliger Adressen aus den Seitendaten nachlaufen und Länge vergleichen
2. Kreuzt dieser Weg eine große Straße an einer Stelle, an der kein Übergang eingetragen ist?
3. Liegt die Adresse in der Fläche ihrer Insel?
4. Öffnet sich die Karte der Inseln richtig, und stimmen ihre Flächen?
5. Liegen die Unfälle beim Überqueren wirklich so oft auf großen Straßen? (anderer Weg als in Schritt 5: zwei Abstände statt der nächsten Straße)
6. Passen die Kinder je Wegstück („Eure Schule“) zu den Kindern je Übergang und je Schule?
7. Nennt die Seite zu jeder Insel und zwischen zwei Nachbarinseln die richtigen großen Straßen? (anderer Weg als in Schritt 4: Messpunkte alle fünf Meter statt verschnittener Flächen)
8. Stimmen die Zahlen im Text der Seite?
"""
import json
import pathlib
import random
import re
import sys

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemeinsam import BASIS, GROSS, ebene, lies, sag

ANZAHL = 6000
OX, OY = 370000, 5799000
D = BASIS / 'site' / 'daten'
js = lambda p: json.loads((D / p).read_text())
random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 11)
fehler = []

S, I, Z = js('schulen.json'), js('inseln.json'), js('zahlen.json')
T, sg = ebene('strassen')
gross = T.strassenklasse1.isin(GROSS) & (T.strassenklasse != 'A') & (T.verkehrsebene == 0)
G = shapely.transform(sg[gross.values], lambda c: c - [OX, OY])
baum = shapely.STRtree(G)


def flaeche(F):
    return shapely.union_all([shapely.make_valid(shapely.Polygon(*(lambda q: (q[0], q[1:]))([np.cumsum(np.array(r).reshape(-1, 2), axis=0) for r in p]))) for p in F])


P = [flaeche(F) for F in I['f']]
adr = []
for p in (D / 'adr').glob('*.json'):
    for s, H in json.loads(p.read_text()).items():
        x = y = 0
        for h in H:
            x, y = x + h[1], y + h[2]
            adr.append((x, y, *h[3:7]))
sag(len(adr), 'Adressen gelesen')
probe = random.sample([a for a in adr if a[4] >= 0], ANZAHL)
wege, laenge, wild, geprueft, innen = {}, [], [], 0, 0
for x, y, insel, esb, k, m in probe:
    W = wege.setdefault(esb, js(f'weg/{esb}.json'))
    p, st = [(x, y)], []
    while k >= 0:
        p.append(tuple(W[k][:2]))
        if W[k][3] >= 0:
            st.append(S['stelle'][W[k][3]][3:5])
        if W[k][2] < 0:
            ziel = S['schule'][W[k][4]]
        k = W[k][2]
    L = shapely.LineString(p)
    laenge.append(L.length - m)
    if insel >= 0:
        innen += shapely.distance(P[insel], shapely.Point(x, y)) < 30
    for g in baum.query(L, predicate='intersects'):
        for q in shapely.get_coordinates(shapely.intersection(L, G[g])):
            geprueft += 1
            if not st or min(np.hypot(*(np.array(st) - q).T)) > 60:
                wild.append(tuple(q.round()))
laenge = np.array(laenge)
schief, stellen = [], 0
for e, B in S['bereich'].items():
    W = wege.get(int(e)) or js(f'weg/{e}.json')
    dazu, je_stelle = np.zeros(len(W)), {}
    for w in W:
        if w[2] >= 0:
            dazu[w[2]] += w[4]
            v = w[2]                    # ein Übergang kann aus mehreren Wegstücken hintereinander bestehen: nur das letzte vor der Schule zählt
            while w[3] >= 0 and v >= 0 and W[v][3] != w[3]:
                v = W[v][2]
            if w[3] >= 0 and v < 0:
                je_stelle.setdefault(w[3], []).append(w[4])
    zufluss = [len([1 for w in W if w[2] == i]) for i in range(len(W))] if len(W) < 400 else None
    for i, w in enumerate(W):           # flussabwärts dürfen es nie weniger Kinder werden (gerundet je Zufluss um höchstens 0,5)
        if w[2] >= 0 and w[4] + 1 + (zufluss[i] if zufluss else 6) / 2 < dazu[i]:
            schief.append((e, i))
    if sum(dazu[i] for i, w in enumerate(W) if w[2] < 0) > B['k'] * 1.01 + 5:
        schief.append((e, 'Schule'))
    for q, n in B['ue']:
        stellen += 1
        if abs(sum(je_stelle.get(q, [0])) - n) > max(3, .02 * n):
            schief.append((e, 'Übergang', q, n, je_stelle.get(q)))
fehler += ['Kinder je Wegstück'] if schief else []
sag(f"Kinder je Wegstück in {len(S['bereich'])} Einschulungsbereichen und an {stellen} Übergängen verglichen, Abweichungen: {len(schief)}", schief[:6])
sag(f'{ANZAHL} Schulwege: Länge aus der Zeichnung weicht im Mittel {np.median(np.abs(laenge)):.0f} m ab, bei 95 von 100 unter {np.quantile(np.abs(laenge), .95):.0f} m')
sag(f'{geprueft} Kreuzungen mit großen Straßen, davon {len(wild)} weiter als 60 m vom nächsten eingetragenen Übergang ({len(wild) / geprueft:.1%}), Orte: {len(set(wild))}')
sag(f'Adresse in ihrer Insel (30 m Spielraum): {innen / sum(a[2] >= 0 for a in probe):.1%}')
for q in sorted(set(wild), key=lambda q: -wild.count(q))[:12]:
    print('     ', wild.count(q), (int(q[0] + OX), int(q[1] + OY)))

um = Transformer.from_crs(4326, 25833, always_xy=True)
F = json.loads((BASIS / 'site' / 'tabellen' / 'inseln.geojson').read_text())['features']
geo = shapely.from_geojson([json.dumps(f['geometry']) for f in F])
eben = shapely.area(shapely.transform(geo, lambda c: np.c_[um.transform(c[:, 0], c[:, 1])])) / 1e4
soll = np.array([f['properties']['hektar'] for f in F])
aussen = [q.exterior.is_ccw for q in shapely.get_parts(geo)]
gut = len(F) == Z['inseln_karte'] and shapely.is_valid(geo).all() and all(aussen) and (np.abs(eben - soll) < .06 + .02 * soll).all()
fehler += [] if gut else ['GeoJSON']
sag(f'GeoJSON: {len(F)} Inseln, alle gültig {shapely.is_valid(geo).all()}, Fläche weicht im Mittel {np.median(np.abs(eben / soll - 1)):.1%} ab')

namen, fehlt, zuviel = T.strassenname.values[gross.values], [], []
for i, flaechen in enumerate(I['f']):
    rand = [shapely.LineString(np.cumsum(np.array(q).reshape(-1, 2), axis=0)) for p in flaechen for q in p]
    punkte = np.concatenate([shapely.get_coordinates(shapely.line_interpolate_point(q, np.arange(0, q.length, 5))) for q in rand])      # alle fünf Meter
    a, b = baum.query(shapely.points(punkte), predicate='dwithin', distance=22)
    je = pd.Series([n for _, n in set(zip(a.tolist(), namen[b])) if n], dtype=object).value_counts() * 5
    fehlt += [(I['ort'][i], n, int(m)) for n, m in je.items() if m >= 90 and n not in I['rand'][i]]
    zuviel += [(I['ort'][i], n) for n in I['rand'][i] if je.get(n, 0) < 15]
fehler += ['Grenzstraßen'] if zuviel or len(fehlt) > 10 else []
sag(f"Grenzstraßen: {sum(map(len, I['rand']))} genannt, davon {len(zuviel)} nicht am Rand, {len(fehlt)} Zweifelsfälle fehlen", fehlt[:6])

# „Zu Freunden“: Punkte auf den großen Straßen, die von beiden Inseln höchstens 20 m entfernt sind, je Name gezählt
orte_ = [shapely.line_interpolate_point(g, np.arange(2.5, g.length, 5)) for g in G]
punkte, wem = np.concatenate(orte_), np.repeat(namen, [len(q) for q in orte_])
i, p = shapely.STRtree(punkte).query(np.array(P, dtype=object), predicate='dwithin', distance=20)
nah = pd.DataFrame(dict(insel=i, punkt=p))
nah = nah.merge(nah, on='punkt').query('insel_x != insel_y')
nah = nah.assign(name=wem[nah.punkt]).query('name != ""').groupby(['insel_x', 'insel_y', 'name']).size() * 5
gemessen, falsch, paare = {}, [], 0
for (i, v, n), m in nah.items():
    gemessen.setdefault((i, v), {})[n] = m
for i, nachbarn in enumerate(I['nb']):
    for v, nummern in zip(nachbarn, I['zw'][i]):
        genannt, je = {I['rand'][i][q] for q in nummern}, gemessen.get((i, v), {})
        sicher, moeglich = {n for n, m in je.items() if m >= 90}, {n for n, m in je.items() if m >= 15}      # Spielraum wie bei den Grenzstraßen, die Flächen der Seite sind vereinfacht
        paare += 1
        if not (sicher <= genannt <= moeglich and len(genannt) < 4 if genannt else len(moeglich) > 3 or not sicher):
            falsch.append((I['ort'][i], I['ort'][v], sorted(genannt), je))
fehler += ['Straßen zwischen zwei Inseln'] if falsch else []
sag(f'Straßen zwischen zwei Inseln: {paare // 2} Paare in beide Richtungen, falsche Angaben: {len(falsch)}', falsch[:4])

U = [u for u in lies('unfaelle') if u[4] == 4]
ort = shapely.points(np.c_[um.transform([u[0] for u in U], [u[1] for u in U])] - [OX, OY])
offen = T.strassenklasse.isin(['G', 'B']) & (T.verkehrsebene == 0)
abstand = []
for m in (offen & gross, offen & ~gross):
    q = shapely.transform(sg[m.values], lambda c: c - [OX, OY])
    abstand.append(shapely.distance(ort, q[shapely.STRtree(q).nearest(ort)]))
auf_gross = round((abstand[0] <= abstand[1]).mean() * 100)
km = [shapely.length(sg[m.values]).sum() for m in (offen & gross, offen)]
sag(f'Unfälle beim Überqueren: {len(U)}, auf großen Straßen {auf_gross} von 100, Anteil an der Länge {km[0] / km[1]:.0%}')

t = re.sub(r'(?:<[^>]+>|\s)+', ' ', (BASIS / 'site' / 'index.html').read_text())
beschriftung = ' '.join(re.findall(r'aria-label="([^"]+)"', (BASIS / 'site' / 'index.html').read_text()))
t += beschriftung
G_ = json.loads((BASIS / 'zwischen' / 'abgleich.json').read_text())
LB = pd.read_csv(BASIS / 'site' / 'tabellen' / 'ampeln_luftbild.csv')
adr = pd.read_pickle(BASIS / 'zwischen' / 'adressen.pkl')
ohne_weg = round(adr.kinder[adr.stufe == 99].sum())
for was, soll in {
    'Inseln': f"{Z['inseln_karte']} Inseln", 'eigene Insel': f"haben {round(Z['stufe']['0'])} ihre", 'eine Straße': f"{round(Z['stufe']['1'])} müssen",
    'mehrere': f"{round(Z['stufe']['2'] + Z['stufe3'])} über zwei oder mehr", 'nicht weiter': f"{round(Z['andere_naeher'], -2):,} Kinder müssen hinüber".replace(',', '.'),
    'Inseln überall': f"aus {Z['inseln_karte']} Inseln, gefärbt", 'drei Stellen': f"{ {1: 'Eine weitere', 2: 'Zwei weitere', 3: 'Drei weitere', 4: 'Vier weitere', 5: 'Fünf weitere'}[sum('amt' in q for q in js('stellen.json')[1:])]} der 15 Stellen", 'Kinder ohne Weg': f"Für rund {round(ohne_weg, -1)} Kinder führt gar kein Weg",
    'Ampeln ohne Beleg': f"{len(LB)} von {Z['stand']['ampeln']['anzahl']:,} waren in OpenStreetMap nicht zu finden. Nur bei {(LB.ampelquerung == 'ja').sum()} davon".replace(',', '.'), 'Rest': f"Die anderen {(LB.ampelquerung != 'ja').sum()} zählen hier nicht",
    'ausgewertet': f"{Z['ausgewertet']:,} von {Z['kinder']:,}".replace(',', '.'), 'Plan': f"An {G_['geplant_ab_1000']} von 100", 'alle': f"nur {G_['alle_ab_1000']} von 100", 'n': f"{G_['geplant']} geplante",
    'Unfälle': f"{len(U):,} Unfälle mit Verletzten".replace(',', '.'), 'Unfälle auf großen Straßen': f'{auf_gross} von 100 Unfällen beim Überqueren', 'noch einmal': f'{auf_gross} von 100 passierten auf diesen Straßen',
    'Anteil Länge': f'{km[0] / km[1] * 100:.0f} von 100 Straßenkilometern', 'Klasse IV': {4: 'je Kilometer viermal so viele'}[int(G_['unfall']['klasse4_mal'])],
}.items():
    ok = soll in t
    fehler += [] if ok else [was]
    print('  ', 'stimmt ' if ok else 'FEHLER ', was, '|', soll)
liste = re.search(r'<ol id="stellen">(.*?)</ol>', (BASIS / 'site' / 'index.html').read_text(), re.S)[1]
fest = [re.sub(r'<[^>]+>', '', q).strip() for q in re.findall(r'<b>(.*?)</b>', liste)]
soll = [q['strasse'] + (f" {'bei' if q['an'].startswith('Nr') else 'an der Ecke'} {q['an']}" if q['an'] else '') for q in js('stellen.json')]
kinder = [int(q) for q in re.findall(r'(\d+) Kinder, im Mittel', liste)]
gut = fest == soll and kinder == [q['kinder'] for q in js('stellen.json')]
fehler += [] if gut else ['Liste der Stellen']
print('  ', 'stimmt ' if gut else 'FEHLER ', 'fest eingetragene Liste der 15 Stellen gleicht stellen.json')
# Die erste Schule steht ebenfalls fest in der Seite, damit beim Nachladen nichts verrutscht
roh, S = (BASIS / 'site' / 'index.html').read_text(), js('schulen.json')
sname = re.search(r'id="sname"[^>]* value="([^"]+) \(', roh)[1]
bereich = S['bereich'][str([q for q in S['schule'] if q[3] == sname][0][5])]
text, liste = re.search(r'<p id="stext">(.*?)</p><ol id="sliste">(.*?)</ol>', roh, re.S).groups()
gut = [int(q) for q in re.findall(r'rund (\d+) Kinder zwischen|(\d+) von 100', text) for q in q if q] == [int(bereich['k'] / 10 + .5) * 10, 100 - bereich['null']] and [int(q) for q in re.findall(r'rund (\d+) Kinder', liste)] == [z for _, z in bereich['ue']] and all(S['stelle'][st][0] in q and S['stelle'][st][1] in q for (st, _), q in zip(bereich['ue'], liste.split('</li>')))
fehler += [] if gut else ['erste Schule']
print('  ', 'stimmt ' if gut else 'FEHLER ', 'fest eingetragene erste Schule gleicht schulen.json |', sname)
sag('Fehler:', fehler or 'keine')
sys.exit(bool(fehler))
