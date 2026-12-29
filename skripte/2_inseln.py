"""Schritt 2: Kinderinseln und Schulwege.

Eine Insel ist alles, was man zu Fuß erreicht, ohne eine große Straße auf der Fahrbahn zu überqueren.
"""
import collections
import json
import pathlib
import sys

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.sparse import coo_matrix, save_npz
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemeinsam import AUS, BASIS, GROSS, R_AMPEL, R_BELEG, R_FAHRBAHN, R_GENAU, SCHULART, WEIT, anbinden, beide_seiten, ebene, lies, luecken, punkte, sag

if '--ohne-klasse-4' in sys.argv:   # Gegenprobe mit engerer Definition
    GROSS = ('I', 'II', 'III')

# --- Fußwege -----------------------------------------------------------------------
K, g = ebene('fusswege')
ids, iv = np.unique(np.r_[K.von_vp, K.bis_vp], return_inverse=True)
a, b, N = iv[:len(K)], iv[len(K):], len(ids)
S, sg = ebene('strassen')
S['gross'] = S.strassenklasse1.isin(GROSS) & (S.strassenklasse != 'A') & (S.verkehrsebene == 0)
if '--ohne-luecken' not in sys.argv:   # Nebenstraßen ergänzen, die im Fußwegenetz fehlen
    X, nr = luecken(g, a, b, sg, S, S.gross.values), {}
    u, v = (np.array([q[k] if isinstance(q[k], int) else nr.setdefault(q[k], N + len(nr)) for q in X]) for k in (1, 2))
    sag(f'Lücken: {sum(isinstance(q[2], tuple) for q in X)} Nebenstraßen mit {sum(q[0].length for q in X if isinstance(q[2], tuple)) / 1000:.0f} km ergänzt, {sum(isinstance(q[2], int) for q in X)} Anschlüsse')
    K = pd.concat([K, pd.DataFrame(dict(el_lage=['luecke'] * len(X)))], ignore_index=True)
    g, a, b, N = np.r_[g, np.array([q[0] for q in X])], np.r_[a, u], np.r_[b, v], N + len(nr)
XY = np.zeros((N, 2))
XY[a] = shapely.get_coordinates(shapely.get_point(g, 0))
XY[b] = shapely.get_coordinates(shapely.get_point(g, -1))
c = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(N, N)), directed=False)[1]
m = c[a] == np.bincount(c).argmax()
sag(f'Fußwege {len(K)}, zusammenhängend {m.sum()}')
K, g, a, b = K[m].reset_index(drop=True), g[m], a[m], b[m]
L = np.maximum(shapely.length(g), .01)

# --- Große Straßen -------------------------------------------------------------------
T = pd.DataFrame([f['properties'] for f in lies('tempo')['features']])
T['v'] = pd.to_numeric(T.wert_ves, errors='coerce')
S['tempo30'] = S.element_nr.isin(T.elem_nr[(T.v <= 30) & T.zeit_t.isna() & T.tag_t.isna()])
gr = np.where(S.gross)[0]
baum = shapely.STRtree(sg[gr])
ue, wo = baum.query(g, predicate='intersects')
ebenerdig = ~K.el_lage.isin(['ifgt', 'fgbr']).values
ue, wo = ue[ebenerdig[ue]], gr[wo[ebenerdig[ue]]]
quer = np.zeros(len(K), bool)
quer[ue] = True
w = np.where(quer)[0]
erste = dict(zip(ue[::-1], wo[::-1]))
kp = shapely.get_coordinates(shapely.line_interpolate_point(g[w], .5, normalized=True))

# --- Gesicherte Querungen: amtliche Ampeln, amtliche Zebrastreifen, OpenStreetMap --------
o = lies('osm_querungen')
QP = [punkte(ebene('ampeln')[1]), punkte(ebene('zebra')[1]),
      np.c_[Transformer.from_crs(4326, 25833, always_xy=True).transform([q[0] for q in o], [q[1] for q in o])]]
# Die amtliche Liste enthält auch Ampeln, die erst geplant oder schon abgebaut sind. Gezählt wird, was OpenStreetMap bestätigt
# oder was auf dem amtlichen Luftbild von 2026 als Ampelquerung zu erkennen ist (daten-eigen/ampeln_luftbild.csv).
of = np.array(lies('osm_ampeln'))
of = np.c_[Transformer.from_crs(4326, 25833, always_xy=True).transform(of[:, 0], of[:, 1])]
beleg = (cKDTree(QP[2][[q[2] == 'a' for q in o]]).query(QP[0])[0] <= R_BELEG) | (cKDTree(of).query(QP[0])[0] <= R_FAHRBAHN)
B = pd.read_csv(BASIS / 'daten-eigen' / 'ampeln_luftbild.csv')
sag(f'Amtliche Ampeln {len(beleg)}, davon in OpenStreetMap nicht zu finden {(~beleg).sum()}, auf dem Luftbild noch nicht geprüft',
    int((cKDTree(B[['x', 'y']].values).query(QP[0][~beleg])[0] > 1).sum()))
beleg |= cKDTree(B[B.ampelquerung == 'ja'][['x', 'y']].values).query(QP[0])[0] < 1
OFFEN = QP[0][~beleg]
sag(f'Ohne jeden Beleg {len(OFFEN)}, sie zählen nicht')
QP[0] = QP[0][beleg]
QART = np.r_[['a'] * len(QP[0]), ['z'] * len(QP[1]), [q[2] for q in o]]
si = np.zeros(len(w), bool)
for q, r in zip(QP, (R_AMPEL, R_GENAU, R_GENAU)):
    si |= cKDTree(q).query(kp)[0] < r
sicher = np.zeros(len(K), bool)
sicher[w[si]] = True
QP = np.concatenate(QP)
sag(f'Wegstücke über große Straßen {len(w)}, davon mit Ampel oder Zebrastreifen {si.mean():.0%}')


def teile(m):
    return connected_components(coo_matrix((np.ones(m.sum()), (a[m], b[m])), shape=(N, N)), directed=False)[1]


insel = teile(~quer)
lang = np.bincount(insel[a[~quer]], weights=L[~quer], minlength=insel.max() + 1)

# --- Adressen und Kinder ----------------------------------------------------------------
A, ag = ebene('adressen')
A = A[['str_nr', 'str_name', 'hnr', 'hnr_zusatz', 'ort_name', 'bez_name', 'plr_nr', 'plr_name']].copy()
A['x'], A['y'] = shapely.get_coordinates(ag).T
A = pd.concat([A, anbinden(A[['x', 'y']].values, g, ~quer)], axis=1)
A['insel'] = insel[a[A.kante]]
E, eg = ebene('einwohner')
shapely.prepare(eg)
e, i = shapely.STRtree(ag).query(eg, predicate='contains')
block = -np.ones(len(A), int)
block[i] = e
n = np.bincount(block[block >= 0], minlength=len(E))
E['unter18'] = E[['alter_u6', 'alter_6_u10', 'alter_10_u18']].fillna(0).sum(axis=1)
for neu, alt in (('kinder', 'alter_6_u10'), ('unter18', 'unter18')):
    z = E[alt].fillna(0).values.astype(float)
    A[neu] = np.where(block >= 0, z[block] / np.maximum(n[block], 1), 0)
    sag(f'{neu}: {A[neu].sum():.0f} von {z.sum():.0f} auf Adressen verteilt')
sag(f'Adressen {len(A)}, Abstand zum Fußweg im Mittel {A.ab.median():.0f} m, über 100 m bei {(A.ab > 100).mean():.1%}')

# --- Schulen, Einschulungsbereiche, Spielplätze ---------------------------------------------
C, cg = ebene('schulen')
m = ((C.traeger == 'oeffentlich') & C.schulart.isin(SCHULART)).values
C, cp = C.loc[m, ['bsn', 'schulname', 'schulart', 'bezirk']].reset_index(drop=True), punkte(cg[m])
C['schulname'] = C.schulname.str.replace(r'\s*\((Grundschule|Gemeinschaftsschule)\)\s*$', '', regex=True).str.strip()
C = pd.concat([C, anbinden(cp, g, ~quer)], axis=1)
C['x'], C['y'] = cp.T
C['insel'] = insel[a[C.kante]]
ES, esg = ebene('schulbereiche')
shapely.prepare(esg)
e, i = shapely.STRtree(ag).query(esg, predicate='contains')
A['esb'] = -1
A.loc[i, 'esb'] = e
schulen_in = collections.defaultdict(list)
for u, v in zip(*shapely.STRtree(shapely.points(cp)).query(esg, predicate='contains')):
    schulen_in[int(u)].append(int(v))
ohne = [k for k in range(len(ES)) if k not in schulen_in]
sag(f'Öffentliche Grundschulen {len(C)}, Einschulungsbereiche {len(ES)}, ohne Schule im Bereich {len(ohne)} mit {A.kinder[A.esb.isin(ohne)].sum():.0f} Kindern')
SP, spg = ebene('spielplaetze')
m = (SP.widmung != 'entwidmet').values
SPA = anbinden(punkte(spg[m]), g, ~quer)
SPA['insel'] = insel[a[SPA.kante]]
SPA['x'], SPA['y'] = punkte(spg[m]).T

# Mittelinseln gehören zur Straße: ohne Adresse, Schule und Spielplatz und kürzer als 80 m Weg
belebt = np.zeros(insel.max() + 1, bool)
belebt[np.r_[A.insel, C.insel, SPA.insel]] = True
mitte = ~belebt & (lang < 80)

# --- Zebrastreifen und Ampeln abseits von Kreuzungen fehlen im Fußgängernetz: ergänzen ----------
nah = cKDTree(kp[si]).query(QP)[0] > R_GENAU + 5
nah &= shapely.distance(shapely.points(QP), sg[gr][baum.nearest(shapely.points(QP))]) < 12
fest = np.where(~quer & ~mitte[insel[a]])[0]
Z = beide_seiten(QP[nah], g, fest, insel[a])
Z = Z[~pd.Series(list(zip(Z.x.round(-1), Z.y.round(-1)))).duplicated().values].reset_index(drop=True)
Z['strasse'] = gr[baum.nearest(shapely.points(Z[['x', 'y']].values))]
sag(f'Ergänzte Übergänge zwischen zwei Kreuzungen {len(Z)}')

# --- Welche Inseln verbindet eine gesicherte Querung? ---------------------------------------------
nb, ueber = collections.defaultdict(set), collections.defaultdict(set)
for u, v in list(zip(insel[a[sicher]], insel[b[sicher]])) + list(zip(insel[a[Z.k1]], insel[a[Z.k2]])):
    if u != v:
        ueber[int(u)].add(int(v))
        ueber[int(v)].add(int(u))
for u in ueber:
    if not mitte[u]:
        for v in ueber[u]:
            nb[u].update([v] if not mitte[v] else [q for q in ueber[v] if q != u and not mitte[q]])


def stufen(start, hoch=12):
    d, r = {start: 0}, [start]
    for u in r:
        if d[u] < hoch:
            for v in nb[u]:
                if v not in d:
                    d[v] = d[u] + 1
                    r.append(v)
    return d


H = {int(i): stufen(int(i)) for i in A.insel.unique()}
A['stufe'] = -1
for (i, e), z in A.groupby(['insel', 'esb']).groups.items():
    if int(e) in schulen_in:
        A.loc[z, 'stufe'] = min(H[int(i)].get(int(C.insel[q]), 99) for q in schulen_in[int(e)])

# --- Schulwege: Knoten 0..N-1 Fußwege, dann ergänzte Übergänge, dann Schulen -------------------------
nz, M = len(Z), N + len(Z) + len(C)
kz, ks = np.arange(N, N + nz), np.arange(N + nz, M)
za = np.r_[a[Z.k1], b[Z.k1], a[Z.k2], b[Z.k2]]
zl = np.r_[Z.a1 + Z.d1, Z.b1 + Z.d1, Z.a2 + Z.d2, Z.b2 + Z.d2] + .01
va, vb = np.r_[a, np.tile(kz, 4), ks, ks], np.r_[b, za, a[C.kante], b[C.kante]]
vl = np.r_[L, zl, C.zu_a + .01, C.zu_b + .01]


def netz(m):
    m = np.r_[m, np.ones(len(va) - len(K), bool)]
    G = pd.DataFrame(dict(a=np.minimum(va, vb)[m], b=np.maximum(va, vb)[m], l=vl[m])).groupby(['a', 'b'], as_index=False).l.min()
    return coo_matrix((np.r_[G.l, G.l], (np.r_[G.a, G.b], np.r_[G.b, G.a])), shape=(M, M)).tocsr()


def je_bereich(W):
    """Meter von jedem Punkt zur nächsten Schule des Bereichs."""
    D = np.concatenate([dijkstra(W, directed=False, indices=ks[k:k + 50], limit=WEIT).astype(np.float32) for k in range(0, len(C), 50)])
    o = np.full((len(ES), M), np.inf, np.float32)
    for e, s in schulen_in.items():
        o[e] = D[s].min(0)
    return o


def meter(eD):
    x, y = eD[A.esb, a[A.kante]] + A.zu_a, eD[A.esb, b[A.kante]] + A.zu_b
    return np.where(A.esb >= 0, np.minimum(x, y), np.inf)


W = netz(~quer | sicher)
eD = je_bereich(W)
A['weg'], A['weg_direkt'] = meter(eD), meter(je_bereich(netz(np.ones(len(K), bool))))
ok = np.isfinite(A.weg)

# --- Steht auf der eigenen Insel eine andere öffentliche Grundschule? ------------------------------------
D = np.concatenate([dijkstra(netz(~quer), directed=False, indices=ks[q:q + 50], limit=WEIT).astype(np.float32) for q in range(0, len(C), 50)])
andere, andere_weg = np.full(len(A), -1), np.full(len(A), np.inf)
for i, q in A.groupby('insel').groups.items():
    s = np.where(C.insel == i)[0]
    if len(s):
        d = np.minimum(D[np.ix_(s, a[A.kante[q]])] + A.zu_a[q].values, D[np.ix_(s, b[A.kante[q]])] + A.zu_b[q].values)
        andere_weg[q], andere[q] = d.min(0), s[d.argmin(0)]
A['andere'], A['andere_weg'] = andere, andere_weg

# --- Ergebnis ------------------------------------------------------------------------------------------
k, da = A.kinder, A.stufe >= 0


def ant(m, basis=None):
    basis = da if basis is None else basis
    return round(k[m & basis].sum() / k[basis].sum() * 100, 1)


gs_insel = set(C.insel)
sp_n = SPA.groupby('insel').size()
R = dict(kinder=round(k.sum()), ausgewertet=round(k[da].sum()), adressen=len(A),
         stufe={s: ant(A.stufe == s) for s in (0, 1, 2)}, stufe3=ant((A.stufe >= 3) & (A.stufe < 99)), kein_weg=ant(A.stufe == 99),
         stufe0_adressen=round((A.stufe[da] == 0).mean() * 100, 1),
         spielplatz=ant(A.insel.isin(sp_n.index), k >= 0), andere_schule=round(k[(A.stufe > 0) & A.insel.isin(gs_insel)].sum()),
         muss_queren=round(k[A.stufe > 0].sum()), andere_naeher=round(k[(A.stufe > 0) & (A.andere_weg <= A.weg)].sum()),
         ohne_spielplatz=round(k[~A.insel.isin(sp_n.index)].sum()),
         weg_median=round(float(np.median(np.repeat(A.weg[ok], np.round(k[ok] * 10).astype(int))))),
         doppelt=round(k[ok & (A.weg > 2 * A.weg_direkt) & (A.weg - A.weg_direkt > 300)].sum()),
         umweg300=round(k[ok & (A.weg - A.weg_direkt > 300)].sum()), inseln=int(A.insel.nunique()))
sag(json.dumps(R, ensure_ascii=False))
if '--ohne-klasse-4' in sys.argv:
    sys.exit()
A.to_pickle(AUS / 'adressen.pkl')
C.to_pickle(AUS / 'schulen.pkl')
SPA.to_pickle(AUS / 'spielplaetze.pkl')
Z.to_pickle(AUS / 'uebergaenge.pkl')
S[['strassenname', 'stadtteil', 'bezirk', 'strassenklasse1', 'gross', 'tempo30']].to_pickle(AUS / 'strassen.pkl')
pd.DataFrame(dict(kante=w, strasse=[erste[q] for q in w], x=kp[:, 0], y=kp[:, 1], sicher=si)).to_pickle(AUS / 'querungen.pkl')
json.dump(dict(nb={u: sorted(int(q) for q in v) for u, v in nb.items()}, schulen_in=schulen_in, ergebnis=R), open(AUS / 'inseln.json', 'w'))
np.savez(AUS / 'netz.npz', a=a, b=b, L=L, XY=XY, quer=quer, sicher=sicher, insel=insel, mitte=mitte, QP=QP, QART=QART, OFFEN=OFFEN)
save_npz(AUS / 'wege.npz', W)
np.save(AUS / 'eD.npy', eD)
shapely.to_wkb(g).dump(AUS / 'fusswege.pkl')
sag('gespeichert')
