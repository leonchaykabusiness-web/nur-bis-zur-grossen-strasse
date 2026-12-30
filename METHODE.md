# Methode: Nur bis zur großen Straße

Stand der Daten: 28. Dezember 2026, Ampeln auf der Fahrbahn aus OpenStreetMap vom 29. Dezember.

## Festlegungen

| Begriff | Festlegung | Warum |
|---|---|---|
| Große Straße | Klassen I bis IV im amtlichen Detailnetz, ohne Autobahn, nur auf Geländehöhe | Das ist Berlins übergeordnetes Straßennetz. Die Einteilung stammt vom Land, die Gleichsetzung mit „groß“ von mir. Die Unfälle beim Überqueren stützen sie, siehe Prüfungen |
| Insel | Alles, was im amtlichen Fußgängernetz erreichbar ist, ohne eine große Straße auf der Fahrbahn zu queren | Brücken und Unterführungen verbinden |
| Fehlende Nebenstraßen | Straßen der Klasse V, an denen stellenweise mehr als 20 m weit kein Fußweg eingezeichnet ist. Sie enden 8 m vor jeder großen Straße. Das Verbindungsstück zum nächsten Fußweg ist höchstens 12 m lang | Meist sind es Siedlungsstraßen ohne Gehweg, dort geht man auf der Fahrbahn. Ohne sie wären manche Schulwege kilometerlang |
| Übergang | Ampel oder Zebrastreifen aus amtlicher Liste oder OpenStreetMap. Amtlicher Ampelpunkt höchstens 35 m vom Weg, sonst 15 m | Der amtliche Ampelpunkt liegt in der Kreuzungsmitte |
| Bestätigte Ampel | Eine amtliche Ampel zählt nur, wenn OpenStreetMap höchstens 60 m entfernt eine Fußgängerampel oder höchstens 30 m entfernt eine Ampel auf der Fahrbahn kennt oder auf dem Luftbild von 2026 eine Ampelquerung zu erkennen ist | In der amtlichen Liste stehen auch geplante und abgebaute Ampeln, ohne Kennzeichen |
| Kinder | 6 bis unter 10 Jahre | Diese Altersgruppe veröffentlicht das Amt für Statistik je Block |
| Schule | Öffentliche Grund- oder Gemeinschaftsschule im eigenen Einschulungsbereich 2027. Bei mehreren zählt die mit den wenigsten großen Straßen | Privatschulen haben keinen Bereich |
| Neuer Übergang | Stellen alle 40 m, mindestens 60 m vom nächsten Übergang und von jeder amtlich gelisteten Ampel entfernt, ohne durchgehendes Tempo 30. Gezählt werden Wege, die mindestens 100 m kürzer werden. Helfen mehrere Stellen derselben Straße fast gleich viel (mindestens 98 %, höchstens 250 m entfernt), zählt die nächste an einer Einmündung | Die Suche konzentriert sich auf die schnelleren Straßen. An Einmündungen ist ein Übergang eher möglich als auf einer Brücke |
| Kinder ohne Weg | Rund 420 Kinder erreichen ihre Schule nirgends nur über Übergänge. Sie stehen in `kinder_ohne_weg.csv`, nicht in der Rangliste | Ohne heutigen Weg lässt sich keine Ersparnis in Metern angeben |
| Zu Freunden | Gezählt werden die großen Straßen, die man mindestens überqueren muss, von Insel zu Insel und nur an Übergängen. Liegt genau eine dazwischen, steht ihr Name da: Es ist die Straße, die an beiden Inseln zugleich mindestens 50 m weit entlangführt. Kommen zwei oder drei infrage, stehen alle da, bei mehr keine. Die Entfernung ist die Luftlinie | Es ist kein berechneter Fußweg. Dafür müsste die Seite das ganze Wegenetz laden |
| Eure Schule | Je Wegstück die Kinder von 6 bis unter 10 Jahren, deren kürzester Schulweg dort entlangführt. Teilen sich Schulen einen Einschulungsbereich, geht jedes Kind zur Schule mit den wenigsten großen Straßen. Gezeigt sind höchstens sechs Übergänge mit mindestens fünf Kindern | Welche Kinder wirklich welche Schule besuchen und wo sie gehen, ist nicht veröffentlicht |

## Rechenweg

1. **Inseln.** Aus 209.194 Wegstücken werden alle entfernt, die eine große Straße kreuzen. Was zusammenhängt, ist eine Insel. Vorher werden 195 km fehlende Nebenstraßen ergänzt. Es entstehen 838 Inseln, davon 760 größere auf der Karte.
2. **Kinder.** Die Zahl der Kinder je Block wird gleichmäßig auf die Adressen im Block verteilt. Von 146.966 Kindern sind 140.773 ausgewertet. Der Rest wohnt fast immer in 20 Einschulungsbereichen, in denen laut Schulliste noch keine öffentliche Grundschule steht.
3. **Schulweg.** Kürzester Weg im Fußgängernetz (Dijkstra). Große Straßen dürfen nur an Übergängen gequert werden.
4. **Neue Übergänge.** Für 18.108 Stellen wird berechnet, wie viele Meter alle Kinder zusammen sparen. Danach ist die Liste sortiert. Gewählt werden die besten Stellen, die nicht vor allem denselben Kindern helfen wie eine bessere.

## Prüfungen

| Frage | Ergebnis |
|---|---|
| Ist der gezeichnete Weg so lang wie angegeben? | 6.000 zufällige Schulwege, Abweichung im Median 8 m |
| Quert der Weg große Straßen nur an Übergängen? | Rund 99 % der Querungen liegen höchstens 60 m von einem eingetragenen Übergang |
| Liegt die Adresse in ihrer Insel? | 99,8 % |
| Passen die Kinder je Wegstück zu den Kindern je Übergang und je Schule? | Ja, in allen 395 Einschulungsbereichen, bis auf Rundung |
| Stimmen die Straßennamen zwischen zwei Inseln? | Alle 1.646 Paare benachbarter Inseln auf einem zweiten Weg nachgemessen, mit Punkten alle fünf Meter auf den großen Straßen: kein Widerspruch. Ein früherer Stand nannte bei 63 davon nur zwei von mindestens drei möglichen Straßen. Das fiel beim Nachrechnen auf und ist behoben |
| Hängt das Ergebnis an der Definition? | Ohne Klasse IV hätten 61 statt 52 von 100 Kindern die Schule auf der Insel. Ohne die 195 km ergänzten Nebenstraßen und mit 50 statt 35 m Abstand zum Ampelpunkt bleiben es 52 |
| Gibt es die Ampeln der amtlichen Liste wirklich? | Nicht alle. 109 von 2.305 waren in OpenStreetMap nicht zu finden. Auf dem [Luftbild vom Frühjahr 2026](https://daten.berlin.de/datensaetze/digitale-farbige-trueorthophotos-2026-dop20rgbi-wms-3801a94c) ist bei 10 davon eine Ampelquerung zu erkennen, bei 83 nicht, bei 16 ist es unklar. Die 99 ohne Beleg zählen nicht. Einzeln in `ampeln_luftbild.csv` |
| Gibt es an den 15 Stellen wirklich keinen Übergang? | Auf dem Luftbild vom Frühjahr 2026 ist an keiner eine Ampel oder ein Zebrastreifen zu sehen |
| Würde die geplante Ampel an der Kastanienallee dasselbe leisten wie Platz 1? | Fast. Mit Ampelquerungen auf allen Seiten hätten dieselben 206 Kinder im Mittel 1.412 m weniger Weg, an der Nordendstraße sind es 1.446 m |
| Sind diese Straßen für Menschen zu Fuß wirklich die gefährlicheren? | Ja. Der Unfallatlas nennt für Berlin von 2021 bis 2025 4.650 Unfälle mit Personenschaden, bei denen jemand die Fahrbahn zu Fuß überquerte (Unfalltyp 4). 70 % liegen auf großen Straßen, bei den Unfällen mit Getöteten oder Schwerverletzten 75 %. Zur Länge der öffentlichen Straßen tragen sie 27 % bei. Einzelheiten unten |
| Findet die Rechnung Stellen, die auch die Verwaltung sieht? | An 33 % von 45 geplanten Querungen ist der Gewinn hoch (mindestens 1.000 Kindermeter), an allen Stellen nur bei 13 %. Zufall ist dafür unwahrscheinlich (p rund 0,0005) |
| Kennt die Karte neue Zebrastreifen? | Der Senat führt eine [Liste der seit 2020 gebauten Querungen](https://www.berlin.de/sen/uvk/mobilitaet-und-verkehr/verkehrsplanung/fussverkehr/bau-von-querungshilfen/). Von 73 Zebrastreifen darin ließen sich 68 einem Ort zuordnen, 61 davon kennt die Karte (höchstens 60 m entfernt) |
| Ist an einer der 15 Stellen schon gebaut worden? | Laut dieser Liste nicht. Von 157 Einträgen haben 138 einen Ort, der nächste liegt 334 m entfernt. Von den übrigen 19 liegt keiner an einer der 15 Straßen |
| Kommt beim Nachrechnen dasselbe heraus? | Ja. Am 30. Dezember 2026 in leeren Ordnern mit Python 3.9 und 3.12 und dem Datenpaket vom Release gerechnet: Alle Dateien in `site/daten` und `site/tabellen` sind Byte für Byte gleich |

Die geplanten Querungen stammen aus den Senatsantworten [19/23729](https://pardok.parlament-berlin.de/starweb/adis/citat/VT/19/SchrAnfr/S19-23729.pdf) und [19/21462](https://pardok.parlament-berlin.de/starweb/adis/citat/VT/19/SchrAnfr/S19-21462.pdf). Einzeln nachgeschlagene Stellen zählen in der Gegenprobe nicht mit.

### Unfälle je Straßenklasse

| Klasse | Kilometer | Unfälle beim Überqueren | je Kilometer und Jahr |
|---|---|---|---|
| I | 86 | 321 | 0,74 |
| II | 616 | 1.711 | 0,56 |
| III | 446 | 765 | 0,34 |
| IV | 305 | 457 | 0,30 |
| V (keine große Straße) | 4.026 | 1.396 | 0,07 |

Klasse IV ist die Grenze meiner Festlegung. Dort sind es je Kilometer 4,3-mal so viele Unfälle wie in Klasse V. Zwischen III und IV ist der Unterschied klein, der Sprung liegt darunter.

- Verglichen wird nur mit Gemeinde- und Bundesstraßen auf Geländehöhe. Mit Wegen in Parks und Kleingärten läge der Anteil der großen Straßen an der Länge bei 23 statt 27 %, das Ergebnis sähe also besser aus, als es ist.
- Jeder Unfall zählt zur nächsten Straße. An Kreuzungen kann das die falsche von beiden sein.
- Auf großen Straßen sind auch mehr Menschen und Autos unterwegs. Die Zahlen zeigen, wo Unfälle passieren, nicht wie gefährlich ein einzelner Gang über die Straße ist.
- Das Alter der Verunglückten steht nicht in den Daten. Es geht um alle Menschen zu Fuß, nicht nur um Kinder.

## Grenzen

- Die Luftbilder hat eine KI (Claude) beurteilt, kein Mensch. Bäume und Schatten verdecken manches, und das Bild zeigt den Stand vom Frühjahr 2026. Eine Ampel, die dort fälschlich fehlt, macht den berechneten Weg länger, als er ist.
- Die Karte sagt nicht, ob ein Weg sicher ist. Sie kennt weder Verkehrsmenge noch Sicht noch Bauzustand.
- An Ampelkreuzungen gilt die Annahme, dass Fußgänger auf allen Seiten Grün bekommen.
- Mittelinseln allein zählen nicht als sicherer Übergang.
- Die amtliche Liste der Zebrastreifen endet 2017. Von 1.173 Punkten in OpenStreetMap liegen 718 mehr als 40 m vom nächsten amtlichen Eintrag entfernt. Deshalb gelten beide Quellen. Einzelne OpenStreetMap-Punkte können auf privaten Flächen liegen.
- Schulen sind als Punkt eingetragen, nicht mit ihrem Eingang.
- Ob eine Schule genug Plätze hat, ist nicht bekannt. Die 10.400 Kinder mit einer mindestens genauso nahen Schule auf der Insel belegen keinen falschen Zuschnitt.
- Kinder je Adresse sind ein Rechenwert, keine Angabe über einzelne Häuser. Die Seite zeigt sie nur zusammengefasst.

## Daten

| Datensatz | Stelle, Lizenz | Verwendung |
|---|---|---|
| [Fußgängernetz](https://daten.berlin.de/datensaetze/fussgangernetz-wfs-f1995e5e) | Geoportal Berlin, dl-de/zero-2-0 | Wege |
| [Detailnetz](https://daten.berlin.de/datensaetze/detailnetz-berlin-wfs-4f2045ef) | Geoportal Berlin, dl-de/zero-2-0 | Große Straßen |
| [Tempolimits](https://daten.berlin.de/datensaetze/tempolimits-wfs-08198ab7) | Geoportal Berlin, dl-de/zero-2-0 | Tempo 30 |
| [Lichtsignalanlagen](https://daten.berlin.de/datensaetze/lichtsignalanlagen-wfs-2cbfacc6) | Geoportal Berlin, dl-de/zero-2-0 | Ampeln |
| [Luftbilder 2026](https://daten.berlin.de/datensaetze/digitale-farbige-trueorthophotos-2026-dop20rgbi-wms-3801a94c) | Geoportal Berlin, dl-de/zero-2-0 | Kontrolle von 109 Ampeln und der 15 Stellen |
| [Fußgängerüberwege](https://daten.berlin.de/datensaetze/fussgangeruberwege-wfs-d9083c07) | Geoportal Berlin, dl-de/zero-2-0 | Zebrastreifen |
| [Schulen](https://daten.berlin.de/datensaetze/schulen-wfs-ebc64e18) | Geoportal Berlin, dl-de/zero-2-0 | Öffentliche Grundschulen |
| [Einschulbereiche](https://daten.berlin.de/datensaetze/einschulbereiche-wfs-30e66a67) | Amt für Statistik Berlin-Brandenburg, CC BY 3.0 DE, bearbeitet | Zuständige Schule |
| [Einwohnerdichte 2025](https://daten.berlin.de/datensaetze/einwohnerdichte-2025-umweltatlas-wfs-b2654f6b) | Amt für Statistik Berlin-Brandenburg, CC BY 3.0 DE, bearbeitet | Kinder je Block |
| [Planungsräume 2021](https://daten.berlin.de/datensaetze/lebensweltlich-orientierte-raume-lor-01-01-2021-wfs-34c86848) | Amt für Statistik Berlin-Brandenburg, CC BY 3.0 DE, bearbeitet | Tabelle je Planungsraum |
| [Grünanlagen und Spielplätze](https://daten.berlin.de/datensaetze/grunanlagenbestand-berlin-einschliesslich-der-offentlichen-spielplatze-wfs-737fd0a4) | Geoportal Berlin, dl-de/zero-2-0 | Spielplätze |
| [Adressen Berlin](https://daten.berlin.de/datensaetze/adressen-berlin-wfs-634ab8ba) | Geoportal Berlin, dl-de/zero-2-0 | Suche, Verteilung der Kinder |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | © Mitwirkende, ODbL 1.0 | Ampeln und Zebrastreifen |
| [Unfallatlas 2021 bis 2025](https://unfallatlas.statistikportal.de/?BL=BE), [Dateien](https://www.opengeodata.nrw.de/produkte/transport_verkehr/unfallatlas/) | © Statistische Ämter des Bundes und der Länder, [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0), bearbeitet | Unfälle beim Überqueren, nur für die Gegenprobe |

## Einsatz von KI

Claude (Anthropic) half bei Ideensuche, Recherche, Datenaufbereitung, Programmcode, Gestaltung, Texten, Prüfskripten und beim Beurteilen der Luftbilder. Die Seite selbst nutzt keine KI.
