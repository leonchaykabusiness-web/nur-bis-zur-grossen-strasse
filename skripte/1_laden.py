"""Schritt 1: Alle Ausgangsdaten laden. Nur Python-Standardbibliothek.

Aufruf:  python3 skripte/1_laden.py          (lädt nur, was in rohdaten/ fehlt)
         python3 skripte/1_laden.py --neu    (lädt alles neu)
"""
import concurrent.futures as cf
import csv
import datetime
import gzip
import io
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile

ZIEL = pathlib.Path(__file__).resolve().parent.parent / 'rohdaten'
WFS = 'https://gdi.berlin.de/services/wfs/'
KOPF = {'User-Agent': 'open-data-research', 'Accept-Encoding': 'gzip'}

# Dateiname: Ebene im Geoportal Berlin
EBENEN = {
    'fusswege': 'fussgaengernetz:b_strassenelemente',
    'strassen': 'detailnetz:c_strassenabschnitte',
    'tempo': 'tempolimits:hoechstgeschwindigkeit',
    'ampeln': 'lsa:lsa',
    'zebra': 'fgue:fgue',
    'schulen': 'schulen:schulen',
    'schulbereiche': 'esb:esb_2027',
    'spielplaetze': 'gruenanlagen:spielplaetze',
    'einwohner': 'ua_einwohnerdichte_2025:ua_einwohnerdichte_2025',
    'planungsraeume': 'lor_2021:a_lor_plr_2021',
    'adressen': 'adressen_berlin:adressen_berlin',
}
SEITE = 15000
SORT = {'fusswege': 'fid', 'strassen': 'element_nr', 'tempo': 'gisid', 'einwohner': 'schluessel', 'adressen': 'adressid'}

# Ampelübergänge und Zebrastreifen, die in den amtlichen Listen fehlen
OSM = ('[out:json][timeout:90];area["ISO3166-2"="DE-BE"][admin_level=4]->.b;('
       + ''.join(f'node(area.b)[{f}];' for f in ('crossing=traffic_signals', '"crossing:signals"=yes', 'crossing=zebra',
                                                 'crossing_ref=zebra', '"crossing:markings"=zebra'))
       + ');out qt;')
# Ampeln auf der Fahrbahn, nur zum Prüfen der amtlichen Ampelliste
OSM_AMPELN = '[out:json][timeout:90];area["ISO3166-2"="DE-BE"][admin_level=4]->.b;node(area.b)[highway=traffic_signals];out qt;'


# Unfälle mit Personenschaden, Statistische Ämter des Bundes und der Länder, dl-de/by-2-0
UNFALL = 'https://www.opengeodata.nrw.de/produkte/transport_verkehr/unfallatlas/Unfallorte{}_EPSG25832_CSV.zip'
JAHRE = range(2021, 2026)


def unfaelle(jahr):
    """Alle Berliner Unfälle eines Jahres, an denen jemand zu Fuß beteiligt war: Länge, Breite, Jahr, Kategorie, Typ."""
    with zipfile.ZipFile(io.BytesIO(hole(UNFALL.format(jahr)))) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(('.csv', '.txt')))
        with z.open(name) as d:
            zahl = lambda t: round(float(t.replace(',', '.')), 6)
            return [[zahl(q['XGCSWGS84']), zahl(q['YGCSWGS84']), jahr, int(q['UKATEGORIE']), int(q['UTYP1'])]
                    for q in csv.DictReader(io.TextIOWrapper(d, 'utf-8-sig'), delimiter=';') if q['ULAND'] == '11' and q['IstFuss'] == '1']


def hole(url, daten=None, versuche=4):
    for n in range(versuche):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, daten, KOPF), timeout=120) as a:
                t = a.read()
                return gzip.decompress(t) if a.headers.get('Content-Encoding') == 'gzip' else t
        except Exception as fehler:
            if n == versuche - 1:
                raise
            print('   noch einmal:', fehler, flush=True)
            time.sleep(3 * (n + 1))


def ebene(name, typ):
    dienst = WFS + typ.split(':')[0]
    grund = dict(service='WFS', version='2.0.0', request='GetFeature', typeNames=typ)
    kopf = hole(dienst + '?' + urllib.parse.urlencode({**grund, 'resultType': 'hits'})).decode()
    anzahl = int(re.search(r'numberMatched="(\d+)"', kopf)[1])

    def seite(start):
        q = {**grund, 'outputFormat': 'application/json', 'srsName': 'EPSG:25833',
             'count': SEITE, 'startIndex': start}
        if anzahl > SEITE:
            q['sortBy'] = SORT[name]
        return json.loads(hole(dienst + '?' + urllib.parse.urlencode(q)))['features']

    with cf.ThreadPoolExecutor(4) as pool:
        teile = list(pool.map(seite, range(0, anzahl, SEITE)))
    F = [f for t in teile for f in t]
    einzeln = len({f['id'] for f in F})
    if not len(F) == einzeln == anzahl:
        raise SystemExit(f'{name}: {anzahl} erwartet, {len(F)} geladen, {einzeln} verschiedene')
    return F


def overpass(frage):
    for server in ('https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter'):
        try:
            return json.loads(hole(server, urllib.parse.urlencode({'data': frage}).encode(), 2))['elements']
        except Exception as fehler:
            print('   ', server, fehler)
    raise SystemExit('OpenStreetMap war nicht erreichbar. Später noch einmal starten.')


def querung(e):
    ampel = e['tags'].get('crossing') == 'traffic_signals' or e['tags'].get('crossing:signals') == 'yes'
    return [e['lon'], e['lat'], 'a' if ampel else 'z']


def main():
    ZIEL.mkdir(exist_ok=True)
    stand_datei = ZIEL / 'stand.json'
    stand = json.loads(stand_datei.read_text()) if stand_datei.exists() else {}
    for name, typ in EBENEN.items():
        ziel = ZIEL / f'{name}.json.gz'
        if ziel.exists() and '--neu' not in sys.argv:
            continue
        t = time.time()
        F = ebene(name, typ)
        with gzip.open(ziel, 'wt', compresslevel=4) as d:
            json.dump(dict(type='FeatureCollection', features=F), d)
        stand[name] = dict(ebene=typ, anzahl=len(F), geladen=datetime.date.today().isoformat())
        print(f'{name}: {len(F)} Einträge, {time.time() - t:.0f} s', flush=True)
        stand_datei.write_text(json.dumps(stand, indent=1))
    for name, frage, form in (('osm_querungen', OSM, querung), ('osm_ampeln', OSM_AMPELN, lambda e: [e['lon'], e['lat']])):
        ziel = ZIEL / f'{name}.json.gz'
        if ziel.exists() and '--neu' not in sys.argv:
            continue
        E = overpass(frage)
        with gzip.open(ziel, 'wt') as d:
            json.dump([form(e) for e in E], d)
        stand[name] = dict(ebene='Overpass', anzahl=len(E), geladen=datetime.date.today().isoformat())
        print(f'{name}:', len(E))
        stand_datei.write_text(json.dumps(stand, indent=1))
    ziel = ZIEL / 'unfaelle.json.gz'
    if not ziel.exists() or '--neu' in sys.argv:
        with cf.ThreadPoolExecutor(5) as pool:
            F = [f for t in pool.map(unfaelle, JAHRE) for f in t]
        with gzip.open(ziel, 'wt') as d:
            json.dump(F, d)
        stand['unfaelle'] = dict(ebene=f'Unfallatlas {JAHRE[0]} bis {JAHRE[-1]}', anzahl=len(F), geladen=datetime.date.today().isoformat())
        print('unfaelle:', len(F))
        stand_datei.write_text(json.dumps(stand, indent=1))
    print('Alles da:', ', '.join(f"{k} {v['anzahl']}" for k, v in stand.items()))


if __name__ == '__main__':
    main()
