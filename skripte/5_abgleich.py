"""Schritt 5: Zwei Gegenproben.

1. Liegt dort, wo die Verwaltung eine Querung plant, auch der berechnete Gewinn hoch?

Grundlage sind nur die beiden vollständigen Listen aus den Senatsantworten 19/23729 und 19/21462.
Einzeln nachgeschlagene Stellen (andere Drucksachen) zählen hier nicht mit, sonst wäre der Vergleich geschönt.

2. Sind die Straßen, die hier „groß“ heißen, auch die gefährlichen? Dafür kommen alle Unfälle beim Überqueren auf die Karte.
Verglichen wird nur mit öffentlichen Straßen. Wege in Parks und Kleingärten würden das Ergebnis schönen.
"""
import json
import pathlib
import sys

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.spatial import cKDTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemeinsam import AUS, BASIS, GROSS, ebene, lies, sag

P = pd.read_csv(BASIS / 'daten-eigen' / 'geplante_querungen.csv')
P = P[(P.an_grosser_strasse == 'ja') & P.quelle.isin(['Drs. 19/23729', 'Drs. 19/21462']) & ~P.ort.str.startswith('Dahlemer Weg')]
T = pd.read_pickle(AUS / 'kandidaten.pkl')
S, (_, sg) = pd.read_pickle(AUS / 'strassen.pkl'), ebene('strassen')
gr = np.where(S.gross & ~S.tempo30)[0]
z = np.maximum(1, (shapely.length(sg[gr]) // 40).astype(int))
c = shapely.get_coordinates(shapely.line_interpolate_point(np.repeat(sg[gr], z), np.concatenate([(np.arange(k) + .5) / k for k in z]), normalized=True))
c = c[cKDTree(np.load(AUS / 'netz.npz')['QP']).query(c)[0] > 60]
gewinn = np.zeros(len(c))
d, i = cKDTree(T[['x', 'y']].values).query(c)
gewinn[d < 1] = T.meter.values[i[d < 1]]
baum = cKDTree(c)


def bester(p):
    return np.array([gewinn[q].max() if q else np.nan for q in baum.query_ball_point(p, 100)])


plan = bester(P[['x', 'y']].values)
plan = plan[np.isfinite(plan)]
alle = bester(c)
R = dict(geplant=len(plan), stellen=len(c), geplant_ab_1000=round((plan >= 1000).mean() * 100), alle_ab_1000=round((alle >= 1000).mean() * 100),
         treffer=int((plan >= 1000).sum()))
# Wie wahrscheinlich ist so ein Ergebnis durch Zufall?
zufall = np.random.default_rng(7)
R['zufall'] = float(np.mean([(zufall.choice(alle, len(plan)) >= 1000).sum() >= R['treffer'] for _ in range(20000)]))

# --- Unfälle beim Überqueren je Straßenklasse --------------------------------------------------------
UEBERSCHREITEN = 4                       # Unfalltyp: Konflikt mit jemandem, der die Fahrbahn zu Fuß überquert
OEFFENTLICH = ('G', 'B')                 # Gemeinde- und Bundesstraßen
D = ebene('strassen')[0]
k = np.where(D.strassenklasse.isin(OEFFENTLICH) & (D.verkehrsebene == 0))[0]
U = [u for u in lies('unfaelle') if u[4] == UEBERSCHREITEN]
ort = shapely.points(np.c_[Transformer.from_crs(4326, 25833, always_xy=True).transform([u[0] for u in U], [u[1] for u in U])])
naechste = k[shapely.STRtree(sg[k]).nearest(ort)]
km = pd.Series(shapely.length(sg[k]) / 1000).groupby(D.strassenklasse1.values[k]).sum()
n = pd.Series(1, range(len(U))).groupby(D.strassenklasse1.values[naechste]).sum()
schwer = pd.Series([u[3] < 3 for u in U]).groupby(D.strassenklasse1.values[naechste]).sum()
gross, jahre = [q for q in km.index if q in GROSS], sorted({u[2] for u in U})
V = pd.DataFrame(dict(kilometer=km.round(), unfaelle_beim_ueberqueren=n, davon_getoetet_oder_schwer_verletzt=schwer, unfaelle_je_km_und_jahr=(n / km / len(jahre)).round(3)))
V.insert(0, 'grosse_strasse', ['ja' if q in gross else 'nein' for q in V.index])
V[V.kilometer > 0].rename_axis('strassenklasse').astype({s: int for s in ('kilometer', 'unfaelle_beim_ueberqueren', 'davon_getoetet_oder_schwer_verletzt')}).to_csv(
    BASIS / 'site' / 'tabellen' / 'unfaelle_je_strassenklasse.csv')
R['unfall'] = dict(jahre=[jahre[0], jahre[-1]], n=len(U), prozent=round(n[gross].sum() / len(U) * 100), prozent_schwer=round(schwer[gross].sum() / schwer.sum() * 100),
                   prozent_km=round(km[gross].sum() / km.sum() * 100), klasse4_mal=round(float((n / km)['IV'] / (n / km)['V']), 1))
print(V)
sag(json.dumps(R))
json.dump(R, open(AUS / 'abgleich.json', 'w'))
