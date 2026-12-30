# Nur bis zur großen Straße

![Berlin als Inselmeer: Eine gelbe Insel zwischen großen Straßen, mit dem Weg zur Grundschule](site/bild/vorschau.jpg)

Wie groß ist Berlin für ein Kind, das nur bis zur großen Straße darf? Die Karte zeigt zu jeder Adresse die eigene „Insel“, den Schulweg über Ampeln und Zebrastreifen und die großen Straßen auf dem Weg zu Freunden. Für jede öffentliche Grundschule zeigt sie, wo die Kinder hinüber müssen, auch als Blatt zum Drucken. Dazu kommen die Stellen, an denen ein neuer Übergang am meisten hilft.

Beitrag zum Open-Data-Ideenwettbewerb Berlin 2026/27 von Leon Chayka.

## Ansehen

Live: https://leonchaykabusiness-web.github.io/nur-bis-zur-grossen-strasse/

Auf dem eigenen Rechner:

```bash
python3 -m http.server 8000 --directory site
```

Danach http://localhost:8000 öffnen. Die Seite besteht aus HTML, CSS und JavaScript ohne fremde Bibliotheken und lädt nichts von anderen Servern.

## Nachrechnen

Python 3.9 bis 3.12, für neuere Versionen gibt es die festgelegten Pakete nicht fertig. Rund 4 GB Arbeitsspeicher. Gemessen: vier Minuten auf einem Rechner mit acht Kernen.

```bash
pip install -r requirements.txt
python3 skripte/1_laden.py
python3 skripte/2_inseln.py
python3 skripte/3_querungen.py
python3 skripte/4_ausgabe.py
python3 skripte/5_abgleich.py
python3 skripte/6_pruefung.py
```

| Schritt | Aufgabe |
|---|---|
| `0_querungsliste.py` | Vorarbeit: setzt die geplanten Querungen aus Senatsantworten auf die Karte. Nur nötig, wenn sich die Liste ändert |
| `1_laden.py` | Lädt elf Kartenebenen des Geoportals, Übergänge und Ampeln aus OpenStreetMap und Unfälle aus dem Unfallatlas |
| `2_inseln.py` | Bildet die Inseln, verteilt Kinder auf Adressen, sucht Schulwege |
| `3_querungen.py` | Prüft alle 40 Meter, was ein neuer Übergang ändern würde |
| `4_ausgabe.py` | Schreibt die Dateien für die Seite und die Tabellen |
| `5_abgleich.py` | Zwei Gegenproben: 45 geplante Querungen und 4.650 Unfälle beim Überqueren |
| `6_pruefung.py` | Unabhängige Kontrolle der fertigen Dateien und aller Zahlen im Text |
| `7_neue_querungen.py` | Zusätzliche Gegenprobe mit der Liste der seit 2020 gebauten Querungen. Die CSV steht auf der [Seite des Senats](https://www.berlin.de/sen/uvk/mobilitaet-und-verkehr/verkehrsplanung/fussverkehr/bau-von-querungshilfen/) und wird als Dateiname übergeben |

Ohne weitere Angabe lädt Schritt 1 den aktuellen Stand, dann ändern sich die Zahlen mit der Stadt. Wer genau die veröffentlichten Zahlen nachrechnen will, nimmt den Datenstand vom 28. und 29. Dezember 2026: `kinderinsel-rohdaten.zip` am Release herunterladen und in den Hauptordner entpacken. Schritt 1 lädt dann nichts nach. `2_inseln.py --ohne-klasse-4` rechnet mit einer engeren Definition der großen Straße.

## Tabellen

Alle liegen in `site/tabellen/` (CSV, UTF-8, Komma). Orte stehen als `breite` und `laenge` (WGS 84, für Webkarten) und als `x` und `y` (ETRS89 / UTM 33N, EPSG:25833, für Messungen in Metern). Das GeoJSON nutzt Länge und Breite.

| Datei | Inhalt |
|---|---|
| `inseln.geojson` | Die 760 Inseln als Flächen: Ortsteil, Hektar, große Straßen am Rand (alle, die mindestens 50 m an der Insel entlangführen, die längste zuerst), Spielplätze, Kinder zwischen 6 und 9, Anteil mit Schule auf der Insel |
| `grundschulen.csv` | Je Grundschule: Kinder im Bereich, Anteil mit null, einer oder mehr großen Straßen, wichtigste Übergänge |
| `uebergaenge.csv` | Je Ampel (a) oder Zebrastreifen (z): Kinder auf dem Schulweg |
| `fehlende_querungen.csv` | 30 Stellen, an denen ein neuer Übergang die meisten Wege verkürzt |
| `planungsraeume.csv` | Ergebnisse für alle Planungsräume |
| `geplante_querungen.csv` | Geplante Querungen aus Senatsantworten, von Hand übertragen |
| `kinder_ohne_weg.csv` | Kinder je Ortsteil, deren Schule nirgends nur über Ampeln und Zebrastreifen erreichbar ist (ab 5 Kindern) |
| `ampeln_luftbild.csv` | 109 amtlich gelistete Ampeln, die in OpenStreetMap fehlen, mit Urteil vom Luftbild 2026 (ja, nein, unklar) |
| `unfaelle_je_strassenklasse.csv` | Kilometer und Unfälle beim Überqueren 2021 bis 2025 je Straßenklasse |

## Auf eine andere Stadt übertragen

Nötig sind ein Wegenetz mit Straßenklassen, Übergänge, Adressen, Kinder je Block, Schulen und ihre Einzugsbereiche. `1_laden.py` holt die Ebenen, dort stehen alle Adressen der Kartendienste. Was eine große Straße ist, legt `GROSS` in `gemeinsam.py` fest, zusammen mit allen Abständen. Ausprobiert ist das bisher nur für Berlin.

## Lizenzen

- Programmcode: MIT, siehe `LICENSE`
- Texte, Karten und Tabellen: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de), Namensnennung „Leon Chayka“
- Ausnahme: `uebergaenge.csv` und die Übergänge in `site/daten/` enthalten Daten von © [OpenStreetMap-Mitwirkenden](https://www.openstreetmap.org/copyright) und stehen unter der [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
- Schrift: Teilmenge von Andika, umbenannt in „Kinderinsel Lesen“, SIL Open Font License 1.1, siehe `site/schrift/`
- Quelldaten: siehe [METHODE.md](METHODE.md)
