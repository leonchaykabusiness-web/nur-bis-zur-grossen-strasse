"""Schritt 7 (Prüfung): Kennt die Karte die Zebrastreifen, die seit 2020 gebaut wurden? Liegt eine neue Querung an einer der 15 Stellen?

Aufruf: python3 skripte/7_neue_querungen.py LISTE.csv
Die Liste steht auf https://www.berlin.de/sen/uvk/mobilitaet-und-verkehr/verkehrsplanung/fussverkehr/bau-von-querungshilfen/
"""
import csv
import json
import re
import sys

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.spatial import cKDTree

from gemeinsam import AUS, ebene, lies, punkte

NAH = 60                                    # Meter um den gefundenen Ort
A, ag = ebene('adressen')
S, sg = ebene('strassen')
S = pd.read_pickle(AUS / 'strassen.pkl')
ap = punkte(ag)
norm = lambda t: re.sub(r'[^a-zäöü0-9]', '', re.sub(r'(?i)str(aße|\.)(?=$|\W)', 'str', str(t)).lower().replace('ß', 'ss'))
sn, an, abez = S.strassenname.map(norm).values, A.str_name.map(norm).values, A.bez_name.values
hnr = pd.to_numeric(A.hnr, errors='coerce').fillna(-99).values
trans = Transformer.from_crs(4326, 25833, always_xy=True)
osm = np.array([trans.transform(o[0], o[1]) for o in lies('osm_querungen') if o[2] == 'z'])
Z = cKDTree(np.r_[punkte(ebene('zebra')[1]), osm])
Q = cKDTree(np.load(AUS / 'netz.npz')['QP'])


def ort(strasse, quer, bezirk):
    """Mögliche Punkte: Hausnummer oder Schnitt zweier Straßen im Bezirk."""
    P = []
    im = (S.bezirk == bezirk).values
    m = re.match(r'(.*?)[\sv]*(\d+)\s*[a-zA-Z]?(?:\s*[-/].*)?$', strasse)
    if m:
        t = np.where((an == norm(m[1])) & (abez == bezirk))[0]      # diese Hausnummer oder die nächste bis 6 weiter
        if len(t):
            d = np.abs(hnr[t] - int(m[2]))
            P += list(ap[t[d == d.min()]][:1]) if d.min() <= 6 else []
    name = norm(m[1] if m else strasse)
    for teil in re.split(r'\s*/\s*|,', quer):
        i, j = np.where((sn == name) & im)[0], np.where((sn == norm(re.sub(r'\d.*', '', teil))) & im)[0]
        if len(i) and len(j):
            a, b = shapely.union_all(sg[i]), shapely.union_all(sg[j])
            if a.distance(b) < 30:
                P += [np.array(p.coords[0]) for p in [shapely.shortest_line(a, b).centroid]]
    return P


L = [r for r in csv.reader(open(sys.argv[1], encoding='latin1'), delimiter=';')][1:]
T = []
for r in L:
    if not r[0]:
        continue
    bez = r[0][3:].strip()
    P = ort(r[1].strip(), r[2].strip(), bez)
    T.append(dict(bezirk=bez, strasse=r[1], quer=r[2], art=r[3], jahr=r[4], x=P[0][0] if P else np.nan, y=P[0][1] if P else np.nan,
                  zebra=min((Z.query(p)[0] for p in P), default=np.nan), gesichert=min((Q.query(p)[0] for p in P), default=np.nan)))
T = pd.DataFrame(T)
F = T[T.art == 'Fußgängerüberweg']
g = F[F.x.notna()]
print(f'{len(F)} Zebrastreifen in der Liste, {len(g)} eindeutig verortet, davon in den Daten der Karte (bis {NAH} m): {(g.zebra <= NAH).sum()}')
print(pd.crosstab(g.jahr, g.zebra <= NAH).to_string())
print('nicht gefunden:', g[g.zebra > NAH][['bezirk', 'strasse', 'quer', 'jahr', 'zebra', 'gesichert']].round().to_string())
print('nicht verortet:', F[F.x.isna()][['bezirk', 'strasse', 'quer', 'jahr']].to_string())
st = json.loads((AUS.parent / 'site' / 'daten' / 'stellen.json').read_text())
B = cKDTree(T[T.x.notna()][['x', 'y']].values)
for n, q in enumerate(st, 1):
    d, i = B.query([q['p'][0] + 370000 if q['p'][0] < 300000 else q['p'][0], q['p'][1] + 5799000 if q['p'][1] < 5000000 else q['p'][1]])
    if d < 600:
        r = T[T.x.notna()].iloc[i]
        print(f'Stelle {n} {q["strasse"]}: {r.art} {r.strasse} {r.quer} {r.jahr}, {d:.0f} m entfernt')
print('Stellen geprüft:', len(st), '| Einträge der Liste mit Ort:', T.x.notna().sum(), 'von', len(T))
eigene = {norm(q['strasse']) for q in st}
o = T[T.x.isna()]
print('Ohne Ort, aber an einer Straße der 15 Stellen:', [tuple(r) for r in o[o.strasse.map(lambda s: norm(re.sub(r'\s*\d.*', '', s)) in eigene) | o.quer.map(lambda s: norm(re.sub(r'\s*\d.*', '', s)) in eigene)][['bezirk', 'strasse', 'quer', 'art', 'jahr']].values])
m = T[T.x.notna() & (T.strasse.map(lambda s: norm(re.sub(r'\s*\d.*', '', s)) in eigene) | T.quer.map(lambda s: norm(re.sub(r'\s*\d.*', '', s)) in eigene))]
for r in m.itertuples():
    print(f'Gleiche Straße: {r.bezirk}, {r.strasse} {r.quer}, {r.art} {r.jahr}, bis zur nächsten der 15 Stellen', round(min(np.hypot(q['p'][0] + 370000 - r.x, q['p'][1] + 5799000 - r.y) for q in st)), 'm')
