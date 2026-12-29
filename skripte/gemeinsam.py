"""Gemeinsame Festlegungen und Helfer für alle Rechenschritte."""
import gzip
import json
import pathlib
import pickle
import time

import numpy as np
import pandas as pd
import shapely

# --- Festlegungen -------------------------------------------------------------
GROSS = ('I', 'II', 'III', 'IV')   # übergeordnetes Straßennetz im Detailnetz Berlin
R_AMPEL = 35                       # amtlicher Ampelpunkt liegt in der Kreuzungsmitte
R_GENAU = 15                       # Zebrastreifen und OpenStreetMap-Punkte liegen auf der Querung
R_BELEG = 60                       # so nah muss OpenStreetMap eine Fußgängerampel kennen, sonst entscheidet das Luftbild, ob die amtliche Ampel zählt
R_FAHRBAHN = 30                    # als Beleg genügt auch eine Ampel, die OpenStreetMap so nah auf der Fahrbahn führt
R_LUECKE = 20                      # so weit weg liegt der nächste Fußweg höchstens, sonst gilt eine Nebenstraße als Lücke
R_ANSCHLUSS = 12                   # so weit reicht das Verbindungsstück vom Ende einer solchen Straße zum nächsten Fußweg
WEIT = 8000                        # so viele Meter Schulweg sucht die Rechnung höchstens ab
NAHEZU = .98                       # fast gleich gute Stellen: Dann gewinnt die, die näher an einer Einmündung liegt
MINDESTENS = 100                   # so viele Meter muss eine neue Querung sparen
SCHULART = ('Grundschule', 'Gemeinschaftsschule')

BASIS = pathlib.Path(__file__).resolve().parent.parent
AUS = BASIS / 'zwischen'
AUS.mkdir(exist_ok=True)
t0 = time.time()


def sag(*a):
    print(f'{time.time() - t0:5.1f} s |', *a, flush=True)


def lies(name):
    with gzip.open(BASIS / 'rohdaten' / f'{name}.json.gz', 'rt') as d:
        return json.load(d)


def ebene(name):
    """Eine Kartenebene als Tabelle und Geometrien (beim zweiten Mal aus dem Zwischenspeicher)."""
    roh, merk = BASIS / 'rohdaten' / f'{name}.json.gz', AUS / f'roh_{name}.pkl'
    if not merk.exists() or merk.stat().st_mtime < roh.stat().st_mtime:
        F = [f for f in lies(name)['features'] if f['geometry']]
        g = shapely.make_valid(shapely.from_geojson([json.dumps(f['geometry']) for f in F]))
        with open(merk, 'wb') as d:
            pickle.dump((pd.DataFrame([f['properties'] for f in F]), shapely.to_wkb(g)), d)
    with open(merk, 'rb') as d:
        T, g = pickle.load(d)
    return T, shapely.from_wkb(g)


def punkte(g):
    return shapely.get_coordinates(shapely.point_on_surface(g))


def anbinden(p, g, erlaubt):
    """Nächster Fußweg je Punkt: Kante, Abstand und Meter bis zu beiden Enden."""
    w = np.where(erlaubt)[0]
    P = shapely.points(p)
    i, k = shapely.STRtree(g[w]).query_nearest(P, all_matches=False)
    e = np.zeros(len(p), int)
    e[i] = w[k]
    s = shapely.line_locate_point(g[e], P)
    f = shapely.get_coordinates(shapely.line_interpolate_point(g[e], s))
    return pd.DataFrame(dict(kante=e, ab=np.hypot(*(p - f).T), zu_a=s, zu_b=shapely.length(g[e]) - s, fx=f[:, 0], fy=f[:, 1]))


def beide_seiten(p, g, kanten, inseln, weit=30):
    """Zu jedem Punkt auf einer großen Straße der nächste Weg auf beiden Seiten (zwei verschiedene Inseln)."""
    i, k = shapely.STRtree(g[kanten]).query(shapely.points(p), predicate='dwithin', distance=weit)
    T = pd.DataFrame(dict(i=i, k=kanten[k]))
    T['insel'] = inseln[T.k]
    T['d'] = shapely.distance(shapely.points(p[T.i]), g[T.k])
    T = T.sort_values(['i', 'd']).drop_duplicates(['i', 'insel'])
    T['nr'] = T.groupby('i').cumcount()
    T = T[T.nr < 2]
    T = T[T.groupby('i').nr.transform('size') == 2].sort_values(['i', 'nr'])
    u, v = T[T.nr == 0], T[T.nr == 1]
    o = pd.DataFrame(dict(i=u.i.values, x=p[u.i, 0], y=p[u.i, 1], k1=u.k.values, k2=v.k.values, d1=u.d.values, d2=v.d.values))
    for s in '12':
        q = shapely.line_locate_point(g[o['k' + s]], shapely.points(o[['x', 'y']].values))
        o['a' + s], o['b' + s] = q, shapely.length(g[o['k' + s]]) - q
    return o


def luecken(g, a, b, sg, S, gross):
    """Nebenstraßen, an denen das Fußwegenetz nichts eingezeichnet hat (meist Straßen ohne Gehweg).

    Man geht dort auf der Straße. Jedes Straßenstück endet 8 m vor einer großen Straße, damit niemand hinüberkommt.
    Zurück kommen Linien mit Anfangs- und Endpunkt: Zahlen sind Knoten des Fußwegenetzes, Paare sind neue Punkte.
    """
    V = np.where((S.strassenklasse1 == 'V') & S.strassenklasse.isin(['G', 'B']) & (S.verkehrsebene == 0))[0]
    netz, big = shapely.STRtree(g), sg[gross | (S.strassenklasse == 'A').values & (S.verkehrsebene == 0).values]
    ln, von = shapely.get_parts(sg[V], return_index=True)
    n = np.maximum(1, (shapely.length(ln) // 10).astype(int))
    w = np.repeat(np.arange(len(ln)), n)
    P = shapely.line_interpolate_point(ln[w], np.concatenate([(np.arange(k) + .5) / k for k in n]), normalized=True)
    d = netz.query_nearest(P, return_distance=True, all_matches=False)[1]
    ln = ln[np.unique(w[d > R_LUECKE])]
    bz = shapely.STRtree(big)
    i, k = bz.query(ln, predicate='dwithin', distance=8)
    for j in np.unique(i):
        ln[j] = shapely.difference(ln[j], shapely.union_all(shapely.buffer(big[k[i == j]], 8)))
    ln = shapely.get_parts(ln)
    ln = ln[(shapely.get_type_id(ln) == 1) & (shapely.length(ln) > 5)]
    o, enden = [], {}
    for q in ln:
        u, v = (tuple(np.round(shapely.get_coordinates(shapely.get_point(q, k))[0], 1)) for k in (0, -1))
        o.append((q, u, v))
        enden[u] = enden[v] = 1
    # Anschluss jedes Endpunkts an das Fußwegenetz, ohne eine große Straße zu berühren
    E = np.array(list(enden))
    i, k = netz.query(shapely.points(E), predicate='dwithin', distance=R_ANSCHLUSS)
    T = pd.DataFrame(dict(i=i, k=k, d=shapely.distance(shapely.points(E[i]), g[k]))).sort_values(['i', 'd'])
    T = T[T.groupby('i').cumcount() < 3]
    for r in T.itertuples():
        p, l = shapely.Point(E[r.i]), g[r.k]
        s = shapely.line_locate_point(l, p)
        f = shapely.line_interpolate_point(l, s)
        c = shapely.get_coordinates(l)
        m = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
        for knoten, rest in ((a[r.k], c[m < s][::-1]), (b[r.k], c[m > s])):
            z = shapely.linestrings(np.r_[shapely.get_coordinates(p), shapely.get_coordinates(f), rest if len(rest) else shapely.get_coordinates(f)])
            if z.length > .01 and not len(bz.query(z, predicate='intersects')):
                o.append((z, tuple(E[r.i]), int(knoten)))
    return o
