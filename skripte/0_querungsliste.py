"""Vorarbeit: geplante Querungen aus Senatsantworten auf die Karte setzen.

Die Liste daten-eigen/geplante_querungen.csv wurde aus den PDF-Antworten übertragen und von Hand bereinigt.
Dieses Skript ergänzt nur die Koordinaten: Hausnummer über das Adressverzeichnis, Kreuzung über das Straßennetz.
Was sich nicht eindeutig finden lässt, bleibt ohne Koordinate in der Liste stehen.
"""
import re
import sys
import pathlib

import numpy as np
import pandas as pd
import shapely

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemeinsam import BASIS, GROSS, ebene, sag

DATEI = BASIS / 'daten-eigen' / 'geplante_querungen.csv'
P = pd.read_csv(DATEI, dtype=str, keep_default_na=False)
S, sg = ebene('strassen')
A, ag = ebene('adressen')
A['x'], A['y'] = shapely.get_coordinates(ag).T


def schlicht(s):
    return re.sub(r'[^a-zäöüß]', '', str(s).lower().replace('str.', 'straße'))


S['n'], A['n'] = S.strassenname.map(schlicht), A.str_name.map(schlicht)


def wo(r):
    teile = [t.strip() for t in re.split(r'/| zwischen | Höhe ', r.ort)]
    m = re.match(r'(.+?)\s(\d+)', teile[0])
    if m:
        z = A[(A.n == schlicht(m[1])) & (A.bez_name == r.bezirk)]
        z = z[pd.to_numeric(z.hnr, errors='coerce').sub(int(m[2])).abs() <= 2]
        if len(z):
            z = z.iloc[pd.to_numeric(z.hnr).sub(int(m[2])).abs().argmin()]
            return z.x, z.y, 'Hausnummer'
    if len(teile) > 1:
        a, b = (shapely.union_all(sg[((S.n == schlicht(t)) & (S.bezirk == r.bezirk)).values]) for t in teile[:2])
        if not a.is_empty and not b.is_empty and shapely.distance(a, b) < 40:
            c = shapely.shortest_line(a, b).centroid
            return c.x, c.y, 'Kreuzung'
    return np.nan, np.nan, ''


P['x'], P['y'], P['verortet'] = zip(*[wo(r) for r in P.itertuples()])
gross = S.strassenklasse1.isin(GROSS) & (S.strassenklasse != 'A')
d = shapely.distance(shapely.points(P[['x', 'y']].fillna(0).values), shapely.union_all(sg[gross.values]))
P['an_grosser_strasse'] = np.where(P.x.isna(), '', np.where(d < 20, 'ja', 'nein'))
P[['x', 'y']] = P[['x', 'y']].round(1)
P.to_csv(DATEI, index=False)
sag(f'{len(P)} Einträge, {P.x.notna().sum()} auf der Karte, {(P.an_grosser_strasse == "ja").sum()} an großen Straßen. Ohne Ort:')
print(P[P.x.isna()].ort.tolist())
