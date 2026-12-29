"""Schritt 3: Wo verkürzt eine einzige neue gesicherte Querung die Schulwege am stärksten?

Geprüft wird alle 40 m entlang der großen Straßen. Nicht gezählt werden Stellen, die näher als 60 m
an einer Ampel oder einem Zebrastreifen liegen oder an denen durchgehend Tempo 30 gilt. Dabei zählt
auch jede Ampel der amtlichen Liste, die sich in OpenStreetMap nicht findet: Dort ist wohl schon eine geplant.
Von fast gleich guten Stellen einer Straße gewinnt die, die näher an einer Einmündung liegt.
Wo heute gar kein gesicherter Weg zur Schule führt, lässt sich keine Ersparnis messen. Diese Kinder stehen in kinder_ohne_weg.csv.
"""
import json
import multiprocessing as mp
import os
import pathlib
import sys

import numpy as np
import pandas as pd
import shapely
from scipy.sparse import load_npz
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemeinsam import AUS, MINDESTENS, NAHEZU, beide_seiten, ebene, sag

N = np.load(AUS / 'netz.npz')
a, b, L, quer, insel, mitte = (N[k] for k in ('a', 'b', 'L', 'quer', 'insel', 'mitte'))
g = shapely.from_wkb(np.load(AUS / 'fusswege.pkl', allow_pickle=True))
W, eD = load_npz(AUS / 'wege.npz'), np.load(AUS / 'eD.npy')
A = pd.read_pickle(AUS / 'adressen.pkl')
F = A[np.isfinite(A.weg) & (A.kinder > 0)]
f_ka, f_e, f_a, f_b, f_w, f_k = F.kante.values, F.esb.values, F.zu_a.values, F.zu_b.values, F.weg.values, F.kinder.values


def ersparnis(r):
    """Meter, die jede Adresse mit einer neuen Querung an der Stelle r spart."""
    i = [a[r.k1], b[r.k1], a[r.k2], b[r.k2]]
    U = dijkstra(W, directed=False, indices=i, limit=1500)

    def hin(q):
        return np.minimum(U[q, a[f_ka]] + f_a, U[q, b[f_ka]] + f_b)

    hin1, hin2 = np.minimum(hin(0) + r.a1, hin(1) + r.b1), np.minimum(hin(2) + r.a2, hin(3) + r.b2)
    ab1, ab2 = np.minimum(eD[f_e, i[0]] + r.a1, eD[f_e, i[1]] + r.b1), np.minimum(eD[f_e, i[2]] + r.a2, eD[f_e, i[3]] + r.b2)
    return f_w - np.minimum(hin1 + r.d1 + r.d2 + ab2, hin2 + r.d1 + r.d2 + ab1)


def gewinn(teil):
    o = []
    for r in teil.itertuples():
        s = ersparnis(r)
        m = s >= MINDESTENS
        o.append(((s[m] * f_k[m]).sum(), f_k[m].sum(), m.sum()))
    return o


def main():
    roh, sg = ebene('strassen')
    S = pd.read_pickle(AUS / 'strassen.pkl')
    gr = np.where(S.gross & ~S.tempo30)[0]
    z = np.maximum(1, (shapely.length(sg[gr]) // 40).astype(int))
    st = np.repeat(gr, z)
    c = shapely.get_coordinates(shapely.line_interpolate_point(sg[st], np.concatenate([(np.arange(k) + .5) / k for k in z]), normalized=True))
    m = cKDTree(np.r_[N['QP'], N['OFFEN']]).query(c)[0] > 60
    c, st = c[m], st[m]
    T = beide_seiten(c, g, np.where(~quer & ~mitte[insel[a]])[0], insel[a])
    T['st'] = st[T.i]
    # nur Stellen, an denen eine Straßenseite für einen Bereich in der Nähe deutlich näher zur Schule liegt
    e1 = np.minimum(eD[:, a[T.k1]] + T.a1.values, eD[:, b[T.k1]] + T.b1.values)
    e2 = np.minimum(eD[:, a[T.k2]] + T.a2.values, eD[:, b[T.k2]] + T.b2.values)
    fern = np.ones(e1.shape, bool)
    fern[shapely.STRtree(shapely.points(T[['x', 'y']].values)).query(ebene('schulbereiche')[1], predicate='dwithin', distance=600).tolist()[0],
         shapely.STRtree(shapely.points(T[['x', 'y']].values)).query(ebene('schulbereiche')[1], predicate='dwithin', distance=600).tolist()[1]] = False
    with np.errstate(invalid='ignore'):
        sprung = np.nan_to_num(np.abs(e1 - e2), nan=0, posinf=0)
    sprung[fern] = 0
    T = T[sprung.max(0) > MINDESTENS + (T.d1 + T.d2).values].reset_index(drop=True)
    sag(f'Mögliche Stellen {len(c)}, davon mit möglicher Abkürzung {len(T)}')
    with mp.get_context('fork').Pool(max(1, os.cpu_count() - 1)) as pool:
        o = pool.map(gewinn, np.array_split(T, max(1, len(T) // 30)))
    T = pd.concat([T, pd.DataFrame([q for t in o for q in t], columns=['meter', 'kinder', 'adressen'])], axis=1)
    T = T.sort_values('meter', ascending=False).reset_index(drop=True)
    T.to_pickle(AUS / 'kandidaten.pkl')
    sag('gerechnet')
    schon, liste, name = np.zeros(len(F), bool), [], S.strassenname.fillna('').values
    ende = pd.concat([pd.DataFrame(dict(vp=roh[s], name=name, x=shapely.get_x(q), y=shapely.get_y(q)))
                      for s, q in (('beginnt_bei_vp', shapely.get_point(sg, 0)), ('endet_bei_vp', shapely.get_point(sg, -1)))])
    ende = ende[ende.name != ''].drop_duplicates(['vp', 'name'])
    ende = ende[ende.groupby('vp').name.transform('nunique') > 1]          # hier treffen sich zwei Straßen

    def an_einmuendung(r):
        q = ende[ende.name == name[r.st]]
        U = T[(name[T.st] == name[r.st]) & (np.hypot(T.x - r.x, T.y - r.y) <= 250) & (T.meter >= NAHEZU * r.meter)]
        return r if q.empty else next(U.iloc[[int(np.argmin(cKDTree(q[['x', 'y']].values).query(U[['x', 'y']].values)[0]))]].itertuples())

    for r in T[T.kinder >= 10].head(3000).itertuples():
        s = ersparnis(r)
        da = s >= MINDESTENS
        if f_k[da & schon].sum() > .3 * f_k[da].sum():   # hilft denselben Kindern wie eine bessere Stelle
            continue
        r = an_einmuendung(r)
        s = ersparnis(r)
        da = s >= MINDESTENS
        schon |= da
        k = f_k[da]
        liste.append({**r._asdict(), 'strasse': S.strassenname[r.st], 'ort': S.stadtteil[r.st], 'bezirk': S.bezirk[r.st],
                      'mittel': (s[da] * k).sum() / k.sum(), 'vor': (f_w[da] * k).sum() / k.sum(),
                      'beispiel': int(F.index[da][np.argsort(s[da])[da.sum() // 2]])})
        if len(liste) == 30:
            break
    liste = pd.DataFrame(liste)
    liste.to_pickle(AUS / 'stellen.pkl')
    print(liste[['strasse', 'ort', 'kinder', 'adressen', 'vor', 'mittel', 'meter', 'x', 'y']].round().to_string())
    sag('fertig')


if __name__ == '__main__':
    main()
