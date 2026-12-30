"""Schritt 4: Dateien für die Website und Tabellen zum Weiterverwenden.

Alle Koordinaten sind Meter in ETRS89/UTM 33N (EPSG:25833), verschoben um OX und OY.
"""
import collections
import csv
import json
import multiprocessing as mp
import os
import pathlib
import re
import shutil
import sys

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.sparse import coo_matrix, load_npz
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree
from shapely.geometry.polygon import orient

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemeinsam import AUS, BASIS, ebene, sag

OX, OY, KACHEL = 370000, 5799000, 2000
ZIEL, TAB = BASIS / 'site' / 'daten', BASIS / 'site' / 'tabellen'
N = np.load(AUS / 'netz.npz')
a, b, L, XY, quer, sicher, insel, mitte = (N[k] for k in ('a', 'b', 'L', 'XY', 'quer', 'sicher', 'insel', 'mitte'))
g = shapely.from_wkb(np.load(AUS / 'fusswege.pkl', allow_pickle=True))
W = load_npz(AUS / 'wege.npz')
A, C, SP, Z, S, Q = (pd.read_pickle(AUS / f'{k}.pkl') for k in ('adressen', 'schulen', 'spielplaetze', 'uebergaenge', 'strassen', 'querungen'))
J = json.load(open(AUS / 'inseln.json'))
schulen_in = {int(k): v for k, v in J['schulen_in'].items()}
_, sg = ebene('strassen')
n0, nz = len(XY), len(Z)
PKT = np.r_[XY, Z[['x', 'y']].values, C[['x', 'y']].values]


def breite_laenge(x, y):
    lo, la = Transformer.from_crs(25833, 4326, always_xy=True).transform(x, y)
    return np.round(la, 6), np.round(lo, 6)


def r(p):
    return [round(float(p[0]) - OX), round(float(p[1]) - OY)]


def kette(c):
    """Linie als erster Punkt und danach nur noch Schritte."""
    p = [r(q) for q in c]
    p = [q for i, q in enumerate(p) if i == 0 or q != p[i - 1]]
    o = list(p[0])
    for u, v in zip(p, p[1:]):
        o += [v[0] - u[0], v[1] - u[1]]
    return o


def schreib(pfad, d):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')))


# --- Übergänge benennen und zu Stellen zusammenfassen ----------------------------------------------
names = S.strassenname.values
oben = np.where(ebene('strassen')[0].verkehrsebene.values >= 0)[0]
BS = shapely.STRtree(sg[oben])
haus = cKDTree(A[['x', 'y']].values)


def ortsangabe(x, y, strasse):
    k = oben[BS.query(shapely.Point(x, y), predicate='dwithin', distance=70)]
    k = [i for i in k if names[i] and names[i] != strasse]
    if k:
        return names[min(k, key=lambda i: shapely.distance(sg[i], shapely.Point(x, y)))]
    for i in haus.query([x, y], k=60)[1]:
        if A.str_name.values[i] == strasse and A.hnr.values[i] == A.hnr.values[i]:
            return f'Nr. {int(A.hnr.values[i])}'
    return ''


U = pd.concat([Q[Q.sicher][['kante', 'strasse', 'x', 'y']], Z.assign(kante=-1)[['kante', 'strasse', 'x', 'y']]], ignore_index=True)
d, i = cKDTree(N['QP']).query(U[['x', 'y']].values)
U['art'] = N['QART'][i]
paar = cKDTree(U[['x', 'y']].values).query_pairs(35, output_type='ndarray')
nam = names[U.strasse]
paar = paar[nam[paar[:, 0]] == nam[paar[:, 1]]]
U['stelle'] = connected_components(coo_matrix((np.ones(len(paar)), paar.T), shape=(len(U),) * 2), directed=False)[1]
ST = U.groupby('stelle').agg(x=('x', 'mean'), y=('y', 'mean'), strasse=('strasse', 'first'), art=('art', lambda s: 'a' if (s == 'a').any() else 'z')).reset_index()
ST['name'] = names[ST.strasse]
ST['ort'] = [ortsangabe(q.x, q.y, q.name_) for q in ST.rename(columns={'name': 'name_'}).itertuples()]
ST['ortsteil'], ST['bezirk'] = S.stadtteil.values[ST.strasse], S.bezirk.values[ST.strasse]
von_kante = dict(zip(U.kante[U.kante >= 0], U.stelle[U.kante >= 0]))
von_knoten = {n0 + i: s for i, s in enumerate(U.stelle[U.kante < 0])}
kante_von = {}
for k in np.argsort(-L):          # die kürzeste Kante zuletzt, sie zählt
    if not quer[k] or sicher[k]:
        kante_von[(min(a[k], b[k]), max(a[k], b[k]))] = int(k)


def baum(e):
    """Wegebaum aller Adressen eines Einschulungsbereichs zur nächsten Schule des Bereichs."""
    q = np.array([n0 + nz + s for s in schulen_in[e]])
    D, vor, _ = dijkstra(W, directed=False, indices=q, limit=8000, return_predecessors=True, min_only=True)
    T = A[(A.esb == e) & np.isfinite(A.weg)]
    ka = T.kante.values
    x, y = D[a[ka]] + T.zu_a.values, D[b[ka]] + T.zu_b.values
    start = np.where(x <= y, a[ka], b[ka])
    knoten, X, stelle_n = {}, [], collections.Counter()
    last = collections.Counter()
    for s, k in zip(start, T.kinder.values):
        last[int(s)] += k

    def rein(n):
        weg = []
        while n not in knoten:
            weg.append(n)
            if vor[n] < 0:
                break
            n = int(vor[n])
        for n in reversed(weg):
            v = int(vor[n])
            if v < 0:
                knoten[n] = len(X)
                X.append([*r(PKT[n]), -1, -1, int(n - n0 - nz)])
                continue
            eltern, st = knoten[v], -1
            k = kante_von.get((min(n, v), max(n, v)))
            if k is not None:
                st = von_kante.get(k, -1)
                c = shapely.get_coordinates(shapely.simplify(g[k], 2.5))[1:-1]
                if a[k] != v:
                    c = c[::-1]
                for p in c:       # Knickpunkte
                    X.append([*r(p), eltern, st])
                    eltern = len(X) - 1
            else:
                st = von_knoten.get(n, von_knoten.get(v, -1))
            knoten[n] = len(X)
            X.append([*r(PKT[n]), eltern, st])

    for s in np.unique(start):
        rein(int(s))
    # Kinder je Übergang: vom Blatt zur Schule aufsummieren, je Weg zählt eine Stelle einmal
    for s, k in last.items():
        i, weg = knoten[s], set()
        while i >= 0:
            if X[i][3] >= 0:
                weg.add(X[i][3])
            i = X[i][2]
        for st in weg:
            stelle_n[int(st)] += k
    # Kinder je Wegstück: So wird auf der Karte „Eure Schule“ die Linie dicker, wo mehr Kinder gehen
    fluss = np.zeros(len(X))
    for s, k in last.items():
        i = knoten[s]
        while i >= 0:
            fluss[i] += k
            i = X[i][2]
    for q, f in zip(X, fluss):
        if q[2] >= 0:
            q.append(round(float(f)))
    return e, X, dict(zip(T.index.tolist(), [knoten[int(s)] for s in start])), dict(stelle_n)


def inselflaechen():
    """Landstücke zwischen den großen Straßen, jeder Insel des Fußwegenetzes zugeordnet."""
    land = shapely.union_all(ebene('planungsraeume')[1])
    K = ebene('strassen')[0]
    m = (S.gross | (K.strassenklasse == 'A') & (K.verkehrsebene >= 0)).values
    rest = shapely.get_parts(shapely.difference(land, shapely.union_all(shapely.buffer(sg[m], 13, quad_segs=2))))
    rest = rest[shapely.area(rest) > 300]
    gut = np.where(~mitte[insel])[0]
    bewohnt = np.bincount(A.insel, minlength=insel.max() + 1) > 0
    gi, pi = shapely.STRtree(rest).query(shapely.points(XY[gut]), predicate='within')
    o = collections.defaultdict(list)
    for p, z in pd.DataFrame(dict(p=pi, n=gut[gi])).groupby('p').n:
        v = np.bincount(insel[z.values])
        v[~bewohnt[:len(v)]] = 0          # Reststücke ohne Adresse bekommen kein eigenes Land
        if np.count_nonzero(v) <= 1:
            v = np.bincount(insel[z.values])
            o[int(v.argmax())].append(rest[p])
            continue
        zellen = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(XY[z.values]), extend_to=rest[p]))
        zi, ni = shapely.STRtree(zellen).query(shapely.points(XY[z.values]), predicate='intersects')
        zu = pd.DataFrame(dict(knoten=zi, zelle=ni))
        zu['insel'] = insel[z.values[zu.knoten]]
        for c, t in zu.groupby('insel'):
            f = shapely.intersection(shapely.union_all(zellen[t.zelle.unique()]), rest[p])
            o[int(c)] += [q for q in shapely.get_parts(f) if q.geom_type == 'Polygon' and q.area > 300]
    return o


def dazwischen(paare, flaeche, gr, rand):
    """Welche große Straße trennt zwei Nachbarinseln? Die, die an beiden zugleich entlangführt, mindestens 50 m weit. Die längste zuerst, als Nummer in rand. Mehr als drei Namen helfen niemandem, dann bleibt die Liste leer"""
    nah = shapely.buffer(np.array(flaeche, dtype=object), 20, quad_segs=4)
    a, b = np.array(paare).T
    streifen = shapely.intersection(nah[a], nah[b])
    je = [collections.Counter() for _ in paare]
    p, k = shapely.STRtree(sg[gr]).query(streifen, predicate='intersects')
    for i, u, l in zip(p, gr[k], shapely.length(shapely.intersection(streifen[p], sg[gr][k]))):
        if names[u]:
            je[i][names[u]] += l
    aus = {q: [rand[q[0]].index(n) for n, l in z.most_common() if l > 50 and n in rand[q[0]]] for q, z in zip(paare, je)}
    return {q: v if len(v) < 4 else [] for q, v in aus.items()}


def main():
    for q in (ZIEL, TAB):
        if q.exists():
            shutil.rmtree(q)
        q.mkdir(parents=True)
    with mp.get_context('fork').Pool(max(1, os.cpu_count() - 1)) as pool:
        B = pool.map(baum, list(schulen_in), chunksize=4)
    knoten, last, je_schule = {}, collections.Counter(), {}
    for e, X, k, s in B:
        schreib(ZIEL / 'weg' / f'{e}.json', X)
        knoten.update(k)
        last.update(s)
        je_schule[e] = s
    sag('Wege', sum(len(q[1]) for q in B))

    # --- Inseln
    F = inselflaechen()
    wohn = set(A.insel)
    ids = sorted(k for k in F if F[k] and (k in wohn or sum(q.area for q in F[k]) > 20000))
    neu = {k: i for i, k in enumerate(ids)}
    flaeche = [(shapely.union_all(F[k]) if len(F[k]) > 1 else F[k][0]) for k in ids]
    sag('Inseln', len(ids), 'mit Adressen, aber ohne Fläche:', sum(k not in neu for k in wohn), 'Kinder dort', round(A.kinder[~A.insel.isin(ids)].sum()))
    gr = np.where(S.gross)[0]
    # Grenzstraßen: Es zählt nur die Strecke, die wirklich an der Insel entlangführt. Wer sie bloß an einer Ecke berührt (unter 50 m), ist keine Grenze
    rand = [collections.Counter() for _ in ids]
    si, fi = shapely.STRtree(flaeche).query(sg[gr], predicate='dwithin', distance=20)
    nah = shapely.buffer(np.array(flaeche, dtype=object), 20, quad_segs=4)
    for u, v, l in zip(si, fi, shapely.length(shapely.intersection(sg[gr][si], nah[fi]))):
        if names[gr[u]]:
            rand[v][names[gr[u]]] += l
    rand = [[n for n, l in q.most_common() if l > 50] for q in rand]
    kinder = A.groupby('insel').kinder.sum()
    sp = SP.groupby('insel').size()
    orte = A.groupby('insel').ort_name.agg(lambda s: s.mode()[0])
    t = A[A.stufe >= 0]
    anteil = (t.kinder.where(t.stufe == 0, 0).groupby(t.insel).sum() / t.groupby('insel').kinder.sum() * 100).dropna()

    def ringe(p):
        o = []
        for q in shapely.get_parts(shapely.simplify(p, 4)):
            if q.geom_type == 'Polygon':
                o.append([kette(q.exterior.coords)] + [kette(h.coords) for h in q.interiors if shapely.Polygon(h).area > 4000])
        return o

    nb = [sorted(neu[v] for v in J['nb'].get(str(k), []) if v in neu) for k in ids]
    zw = dazwischen([(i, v) for i, q in enumerate(nb) for v in q], flaeche, gr, rand)
    schreib(ZIEL / 'inseln.json', dict(
        f=[ringe(p) for p in flaeche],
        nb=nb, zw=[[zw[i, v] for v in q] for i, q in enumerate(nb)],
        rand=rand,
        ha=[round(p.area / 1e4, 1) for p in flaeche], sp=[int(sp.get(k, 0)) for k in ids], ki=[round(kinder.get(k, 0)) for k in ids],
        ort=[orte.get(k, '') for k in ids], an=[round(anteil[k]) if k in anteil else -1 for k in ids]))

    # Dieselben Inseln als GeoJSON nach RFC 7946 (WGS 84), damit jede Kartensoftware sie öffnet
    welt = Transformer.from_crs(25833, 4326, always_xy=True)
    grad = lambda c: np.c_[welt.transform(c[:, 0], c[:, 1])]

    def form(p):
        teile_ = [orient(q) for q in shapely.get_parts(shapely.set_precision(shapely.transform(shapely.simplify(p, 4), grad), 1e-5)) if q.geom_type == 'Polygon']
        return teile_[0] if len(teile_) == 1 else shapely.MultiPolygon(teile_)

    schreib(TAB / 'inseln.geojson', dict(type='FeatureCollection', features=[
        dict(type='Feature', geometry=json.loads(shapely.to_geojson(form(p)), parse_float=lambda z: round(float(z), 5)), properties=dict(
            insel=i, ortsteil=orte.get(k, ''), hektar=round(p.area / 1e4, 1), grosse_strassen_am_rand=rand[i],
            spielplaetze=int(sp.get(k, 0)), kinder_6_bis_9=round(kinder.get(k, 0)), prozent_schule_auf_der_insel=round(anteil[k]) if k in anteil else None))
        for i, (k, p) in enumerate(zip(ids, flaeche))]))

    # --- Schulen: Kinder im Bereich nach Zahl der großen Straßen, wichtigste Übergänge
    da = A[A.stufe >= 0]
    tab, je = [], {}
    for e, s in schulen_in.items():
        t = da[da.esb == e]
        k = t.kinder.sum()
        je[e] = dict(k=round(k), null=round(t.kinder[t.stufe == 0].sum() / k * 100) if k else 0,
                     ue=[[int(q), round(n)] for q, n in sorted(je_schule[e].items(), key=lambda q: -q[1])[:6] if n >= 5])
    ESB = ebene('schulbereiche')[0].esb.tolist()
    bez, zu = sorted(set(C.bezirk)), {s: int(e) for e, L_ in schulen_in.items() for s in L_}
    schreib(ZIEL / 'schulen.json', dict(schule=[[*r((c.x, c.y)), neu.get(c.insel, -1), c.schulname, bez.index(c.bezirk), zu.get(c.Index, -1)] for c in C.itertuples()], bezirk=bez, bereich=je,
                                       stelle=[[q.name_, q.ort, q.art, *r((q.x, q.y))] for q in ST.rename(columns={'name': 'name_'}).itertuples()]))
    for c in C.itertuples():
        e = next((e for e, s in schulen_in.items() if c.Index in s), None)
        if e is None:
            continue
        t = da[da.esb == e]
        u = [(ST.name[q], ST.ort[q], n) for q, n in je[e]['ue']]
        tab.append(dict(bsn=c.bsn, schule=c.schulname, bezirk=c.bezirk, einschulungsbereich=ESB[e], schulen_im_bereich=len(schulen_in[e]),
                        kinder_6_bis_9=round(t.kinder.sum()), **{f'prozent_{n}': round(t.kinder[m].sum() / max(t.kinder.sum(), .01) * 100) for n, m in
                        (('ohne_grosse_strasse', t.stufe == 0), ('eine_grosse_strasse', t.stufe == 1), ('zwei_oder_mehr', t.stufe >= 2))},
                        **{f'uebergang_{i + 1}': f'{u[i][0]} / {u[i][1]} ({u[i][2]} Kinder)' if i < len(u) else '' for i in range(3)}))
    pd.DataFrame(tab).sort_values(['bezirk', 'schule']).to_csv(TAB / 'grundschulen.csv', index=False)
    ST['kinder'] = [round(last.get(i, 0)) for i in ST.stelle]
    ST['breite'], ST['laenge'] = breite_laenge(ST.x.values, ST.y.values)
    ST[ST.kinder > 0].sort_values('kinder', ascending=False).rename(columns={'name': 'grosse_strasse', 'ort': 'an', 'kinder': 'kinder_6_bis_9_auf_dem_schulweg'})[
        ['grosse_strasse', 'an', 'ortsteil', 'bezirk', 'art', 'kinder_6_bis_9_auf_dem_schulweg', 'breite', 'laenge', 'x', 'y']].round(dict(x=1, y=1)).to_csv(TAB / 'uebergaenge.csv', index=False)

    # --- Adressen
    A['andere'] = np.where((A.stufe > 0) & (A.andere_weg <= A.weg), A.andere, -1)
    A['nr'] = A.hnr.fillna(0).astype(int).astype(str) + A.hnr_zusatz.fillna('').str.lower()
    o = A[A.hnr.notna()].groupby('str_nr').agg(n=('str_name', 'first'), o=('ort_name', lambda s: s.mode()[0])).reset_index()
    o['l'] = o.n.where(~o.n.duplicated(keep=False), o.n + '|' + o.o)
    o = o.sort_values('l').reset_index(drop=True)
    A['s'] = A.str_nr.map(dict(zip(o.str_nr, o.index))).fillna(-1).astype(int)
    schreib(ZIEL / 'strassen.json', o.l.tolist())
    P = collections.defaultdict(dict)
    A['hz'] = A.hnr_zusatz.fillna('').str.lower()
    mit_nr = A[A.hnr.notna()]
    for s, t in mit_nr.assign(hn=mit_nr.hnr.astype(int)).sort_values(['s', 'hn', 'hz']).groupby('s'):
        z, x0, y0 = [], 0, 0
        for q in t.itertuples():
            x, y = r((q.x, q.y))
            e = [q.nr, x - x0, y - y0, neu.get(q.insel, -1), q.esb, knoten.get(q.Index, -1), round(q.weg) if np.isfinite(q.weg) else -1]
            if q.andere >= 0:
                e += [int(q.andere), round(q.andere_weg)]
            z.append(e)
            x0, y0 = x, y
        P[s // 40][s] = z
    for k, v in P.items():
        schreib(ZIEL / 'adr' / f'{k}.json', v)
    sag('Adressen', len(A), 'Straßen', len(o))

    # --- Kartenkacheln: kleine und große Straßen, Spielplätze, Übergänge
    kach = collections.defaultdict(lambda: dict(k=[], g=[], s=[], q=[]))
    da_ = ebene('strassen')[0].verkehrsebene.values >= 0
    for i in np.where(da_)[0]:
        q = shapely.simplify(sg[i], 2)
        m = r(shapely.get_coordinates(shapely.line_interpolate_point(q, .5, normalized=True))[0])
        t = kach[(m[0] // KACHEL, m[1] // KACHEL)]
        for l in shapely.get_parts(q):
            c = kette(l.coords)
            t['g'].append([names[i] or '', c]) if S.gross.values[i] else t['k'].append(c)
    for q in SP.itertuples():
        x, y = r((q.x, q.y))
        kach[(x // KACHEL, y // KACHEL)]['s'].append([x, y, neu.get(q.insel, -1)])
    for q in U.drop_duplicates(['kante', 'x', 'y']).itertuples():
        if q.kante >= 0:
            p, w = XY[a[q.kante]], XY[b[q.kante]]
            i1, i2 = insel[a[q.kante]], insel[b[q.kante]]
        else:
            z_ = Z.iloc[q.Index - (len(U) - nz)]
            p, w = (shapely.get_coordinates(shapely.line_interpolate_point(g[int(z_['k' + s])], z_['a' + s]))[0] for s in '12')
            i1, i2 = insel[a[int(z_.k1)]], insel[a[int(z_.k2)]]
        x, y = r((q.x, q.y))
        kach[(x // KACHEL, y // KACHEL)]['q'].append([*r(p), *r(w), neu.get(i1, -1), neu.get(i2, -1), q.art])
    for (i, j), t in kach.items():
        schreib(ZIEL / 'karte' / f'{i}_{j}.json', t)
    schreib(ZIEL / 'karte' / 'liste.json', sorted(f'{i}_{j}' for i, j in kach))
    sag('Kacheln', len(kach))

    stellen(neu, o, da)
    G = pd.read_csv(BASIS / 'daten-eigen' / 'geplante_querungen.csv', dtype=str)
    ll = [breite_laenge(float(q.x), float(q.y)) if q.verortet == q.verortet else ('', '') for q in G.itertuples()]
    G.insert(6, 'breite', [q[0] for q in ll])
    G.insert(7, 'laenge', [q[1] for q in ll])
    G.to_csv(TAB / 'geplante_querungen.csv', index=False)
    shutil.copy(BASIS / 'daten-eigen' / 'ampeln_luftbild.csv', TAB)
    # Kinder, für die es heute gar keinen Weg über Ampeln und Zebrastreifen gibt, je Ortsteil
    o = A[(A.stufe == 99) & (A.kinder > 0)].groupby(['ort_name', 'bez_name']).agg(kinder_6_bis_9=('kinder', 'sum'), adressen=('x', 'size')).round().astype(int)
    o = o[o.kinder_6_bis_9 >= 5].sort_values('kinder_6_bis_9', ascending=False).reset_index().rename(columns=dict(ort_name='ortsteil', bez_name='bezirk'))
    o.to_csv(TAB / 'kinder_ohne_weg.csv', index=False)
    # Zahlen, die im Text der Seite stehen
    E = J['ergebnis']
    bz = da.groupby('bez_name').apply(lambda q: pd.Series(dict(
        kinder=round(q.kinder.sum()), quer=round(q.kinder[q.stufe > 0].sum() / q.kinder.sum() * 100),
        naeher=round(q.kinder[(q.stufe > 0) & (q.andere_weg <= q.weg)].sum()))), include_groups=False).sort_values('quer', ascending=False)
    schreib(ZIEL / 'zahlen.json', dict(E, inseln_karte=len(ids), bezirke={k: list(map(int, v)) for k, v in zip(bz.index, bz.values)},
                                       stand=json.load(open(BASIS / 'rohdaten' / 'stand.json'))))
    # Tabelle je Planungsraum
    t = da.groupby(['plr_nr', 'plr_name', 'bez_name']).apply(lambda q: pd.Series(dict(
        kinder_6_bis_9=round(q.kinder.sum()), prozent_schule_ohne_grosse_strasse=round(q.kinder[q.stufe == 0].sum() / max(q.kinder.sum(), .01) * 100),
        kinder_mit_naeherer_schule_auf_der_insel=round(q.kinder[(q.stufe > 0) & (q.andere_weg <= q.weg)].sum()))), include_groups=False).reset_index()
    t.rename(columns=dict(bez_name='bezirk')).to_csv(TAB / 'planungsraeume.csv', index=False)
    gr_ = [(p.stat().st_size, p) for p in ZIEL.rglob('*.json')]
    sag('Dateien', len(gr_), 'zusammen', round(sum(q[0] for q in gr_) / 1e6, 1), 'MB, größte', [(q[1].name, q[0] // 1000) for q in sorted(gr_, key=lambda q: -q[0])[:4]])


def pfad(vor, n):
    o = [n]
    while vor[o[-1]] >= 0:
        o.append(int(vor[o[-1]]))
    return o


def linie(P_):
    """Knotenfolge als Linie mit den echten Krümmungen der Fußwege."""
    c = [PKT[P_[0]]]
    for u, v in zip(P_, P_[1:]):
        k = kante_von.get((min(u, v), max(u, v)))
        if k is not None:
            q = shapely.get_coordinates(shapely.simplify(g[k], 2.5))
            c += list((q if a[k] == u else q[::-1])[1:])
        else:
            c.append(PKT[v])
    return c


def stellen(neu, strassen, da):
    """Fünfzehn Stellen mit Beispielweg heute und mit neuer Querung."""
    T = pd.read_pickle(AUS / 'stellen.pkl').head(15)
    amt = json.load(open(BASIS / 'daten-eigen' / 'status_stellen.json'))
    o = []
    for q in T.itertuples():
        h = A.loc[q.beispiel]
        schule = [n0 + nz + s for s in schulen_in[h.esb]]
        D, vor, _ = dijkstra(W, directed=False, indices=schule, return_predecessors=True, min_only=True)
        H, vh = dijkstra(W, directed=False, indices=[a[h.kante], b[h.kante]], return_predecessors=True)
        H = H + np.array([[h.zu_a], [h.zu_b]])
        start = a[h.kante] if D[a[h.kante]] + h.zu_a <= D[b[h.kante]] + h.zu_b else b[h.kante]
        seiten = []
        for (k1, a1, b1, d1), (k2, a2, b2, d2) in (((q.k1, q.a1, q.b1, q.d1), (q.k2, q.a2, q.b2, q.d2)), ((q.k2, q.a2, q.b2, q.d2), (q.k1, q.a1, q.b1, q.d1))):
            for s in (0, 1):
                for u, wu in ((a[k1], a1), (b[k1], b1)):
                    for v, wv in ((a[k2], a2), (b[k2], b2)):
                        seiten.append((H[s, u] + wu + d1 + d2 + wv + D[v], s, int(u), int(v), int(k1), a1, int(k2), a2))
        neu_m, s, u, v, k1, a1, k2, a2 = min(seiten)
        hin = pfad(vh[s], u)[::-1]
        ab = pfad(vor, v)
        mitte_ = [shapely.get_coordinates(shapely.line_interpolate_point(g[k1], a1))[0], np.array([q.x, q.y]),
                  shapely.get_coordinates(shapely.line_interpolate_point(g[k2], a2))[0]]
        fuss = [np.array([h.x, h.y]), np.array([h.fx, h.fy])]
        ziel_alt, ziel_neu = pfad(vor, int(start))[-1], ab[-1]
        o.append(dict(strasse=q.strasse, an=ortsangabe(q.x, q.y, q.strasse), ort=q.ort, bezirk=q.bezirk, p=r((q.x, q.y)), kinder=round(q.kinder), adressen=int(q.adressen),
                      vor=round(q.vor), mittel=round(q.mittel), haus=f'{h.str_name} {h.nr}', s=int(h.s), nr=h.nr, h_vor=round(h.weg), h_nach=round(neu_m),
                      schule=C.schulname[ziel_neu - n0 - nz], alt=kette(fuss + linie(pfad(vor, int(start)))), neu=kette(fuss + linie(hin) + mitte_ + linie(ab))))
        if f'{q.strasse}|{q.ort}' in amt:
            o[-1].update(amt[f'{q.strasse}|{q.ort}'])
        assert h.weg - neu_m >= 99 and ziel_alt >= n0 + nz
    schreib(ZIEL / 'stellen.json', o)
    with open(TAB / 'fehlende_querungen.csv', 'w', newline='') as d:
        w = csv.writer(d)
        w.writerow(['rang', 'strasse', 'an', 'ortsteil', 'bezirk', 'kinder_6_bis_9', 'adressen', 'schulweg_heute_m', 'kuerzer_um_m', 'breite', 'laenge', 'x', 'y'])
        for i, q in enumerate(pd.read_pickle(AUS / 'stellen.pkl').itertuples()):
            w.writerow([i + 1, q.strasse, ortsangabe(q.x, q.y, q.strasse), q.ort, q.bezirk, round(q.kinder), q.adressen, round(q.vor), round(q.mittel), *breite_laenge(q.x, q.y), round(q.x), round(q.y)])
    print(pd.DataFrame(o)[['strasse', 'an', 'ort', 'kinder', 'haus', 'h_vor', 'h_nach', 'schule']].to_string())


if __name__ == '__main__':
    main()
