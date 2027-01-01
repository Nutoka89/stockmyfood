<p align="right"><a href="README.md">English</a> · <b>Deutsch</b></p>

<p align="center"><img src="docs/images/de/hero.webp" alt="StockMyFood. Immer wissen, was in Gefrierschrank, Kühlschrank und Vorrat liegt." width="100%"></p>

<p align="center"><b>Scannen, einlagern, aufessen. Und nie wieder Suppe von vor drei Wintern finden.</b><br>
Läuft zu Hause auf deinem eigenen Server und auf jedem Handy im Haushalt, ganz ohne App Store.</p>

<p align="center"><a href="https://demo.stockmy.food"><img src="docs/images/de/try-demo.svg" alt="Demo ausprobieren" width="300"></a>&nbsp;
<a href="https://stockmyfood.com"><img src="docs/images/de/website.svg" alt="Zur Website" width="220"></a><br>
<sub>Direkt im Browser, mit ausgedachtem Vorrat. Ganz ohne Installation.</sub></p>

<p align="center">Kein eigener Server? In unserer Cloud bekommst du <a href="https://stockmyfood.com">kostenlos deine eigene Instanz</a>.</p>

<p align="center"><a href="#schnellstart">Schnellstart</a> · <a href="#funktionen">Funktionen</a> · <a href="docs/guide.de.md">Handbuch</a> · <a href="docs/faq.de.md">Häufige Fragen</a> · <a href="docs/install.de.md">Installation</a> · <a href="docs/develop.de.md">Entwicklung</a></p>

## So sieht es aus

<p align="center"><img src="docs/images/de/demo.webp" alt="Animation: einen Beutel Erbsen scannen, Menge und Fach wählen, speichern, in der Liste finden und entnehmen" width="300"></p>

<p align="center">„Einlagern“ öffnen, Packung vor die Kamera halten, speichern. Entnehmen geht genauso.</p>

## Funktionen

<table>
<tr>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/de/fridge-dark.webp"><img src="docs/images/de/fridge-light.webp" alt="Liste des Kühlschranks mit verbleibenden Tagen" width="100%"></picture>

**Was muss weg?**<br>Sieh, was bald abläuft und zuerst weg sollte.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/de/editor-dark.webp"><img src="docs/images/de/editor-light.webp" alt="Formular zum Einlagern mit Name, Bild und Menge" width="100%"></picture>

**Schnell drin**<br>Name und Bild kommen mit dem Barcode.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/de/shopping-dark.webp"><img src="docs/images/de/shopping-light.webp" alt="Einkaufsliste mit eigenen Einträgen und allem, was knapp ist" width="100%"></picture>

**Nie mehr leer**<br>Was knapp wird, steht auf der Einkaufsliste.

</td>
</tr>
<tr>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/de/recipe-dark.webp"><img src="docs/images/de/recipe-light.webp" alt="Rezeptidee aus dem Vorrat" width="100%"></picture>

**Rezepte**<br>Aus dem, was da ist, wenn du eine KI nutzt.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/de/review-dark.webp"><img src="docs/images/de/review-light.webp" alt="Jahresrückblick mit Verbrauchtem und Weggeworfenem" width="100%"></picture>

**Dein Jahr**<br>Was du oft isst und was zu lange liegt.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/de/admin-dark.webp"><img src="docs/images/de/admin-light.webp" alt="Einstellungen auf einer kurzen Seite: Lagerorte, Haushalt, KI, Sicherungen und dieses Gerät" width="100%"></picture>

**Alles deins**<br>Konten, Backups und Protokoll an einem Ort.

</td>
</tr>
</table>

### Einlagern und finden

- Der Barcode-Scanner läuft im Browser. Das Handy liest den Code selbst, das Live-Bild wird also weder gesendet noch gespeichert. Namen und Bilder kommen von [Open Food Facts](https://world.openfoodfacts.org), und was dort fehlt, kannst du aus der App ergänzen.
- Gefrierschrank, Kühlschrank, Regal und Keller haben je eine eigene Liste mit Filtern, Sortierung und Fächern, die eigene Codes haben. Die Suche findet auch „Möhren“, wenn „Karotten“ dasteht.
- Du entnimmst mit einem Wisch, lagerst per Scan um und legst versehentlich Entnommenes wieder zurück.
- Fehlt beim Einlagern die Haltbarkeit, fragt die App danach. Bei Gefrorenem zählt der Tag des Einfrierens.
- Für Selbstgemachtes druckst du bogenweise Etiketten mit QR-Code auf Vorrat.
- Beim Entnehmen kannst du festhalten, dass etwas weggeworfen wurde. Der Jahresrückblick zeigt, was oft im Müll landet.
- Favoriten und eine vorausgewählte Verpackungsart sparen Tipperei bei allem, was du immer wieder einlagerst.

### Für den ganzen Haushalt

- Alle kommen über einen Einladungslink dazu und nutzen die App auf Deutsch, Englisch oder Französisch. Zu Hause geht es auch ohne Anmeldung.
- Die Einkaufsliste ist für alle dieselbe. Was knapp wird, steht von selbst darauf, den Rest schreibt ihr dazu und hakt ihn im Laden ab.
- Die App lässt sich ohne Store auf den Startbildschirm legen. Vorrat und Einkaufsliste sind dann auch ohne Empfang lesbar.
- Wer mag, bekommt einmal in der Woche eine E-Mail mit allem, was bald wegmuss. Mit eigenem Mailserver gibt es außerdem Links bei vergessenem Passwort und einen Code für jedes neue Gerät, siehe [Installation](docs/install.de.md).
- [Home Assistant](docs/guide.de.md#home-assistant) kann Lagerorte, Einkaufsliste und einen Haltbarkeits-Kalender anzeigen.
- Ein Tutorial mit ausgedachtem Vorrat hilft allen, die neu sind.

### KI, nur wenn du willst

Eine KI kann Produkte auf Fotos erkennen, das Ablaufdatum ablesen, Marke und Kategorie ergänzen und Rezepte vorschlagen. Du nutzt dafür einen eigenen Schlüssel für einen [KI-Dienst](docs/guide.de.md#ki) oder [ein Modell auf deinem eigenen Rechner](docs/local-models.de.md). Ein Tageslimit begrenzt die Kosten, und alles andere geht auch ohne KI.

### Deine Daten

Dein Vorrat und deine Produktfotos liegen auf deinem eigenen Server. Neue Barcodes werden bei Open Food Facts nachgeschlagen, und die KI deiner Wahl bekommt [nur, was sie braucht](docs/guide.de.md#ki), etwa ein Foto, das du für sie machst.

Jede Nacht legt die App eine Sicherung an, die du mit wenigen Klicks wiederherstellst, und den Vorrat kannst du als Tabelle herunterladen. Besitzer finden außerdem ein [Protokoll](docs/guide.de.md#protokoll), wer wann was geöffnet oder geändert hat, und stellen ein, wie viel es aufzeichnet und wie lange.

## Schnellstart

Du brauchst Docker mit Compose und curl.

```sh
curl -fL https://github.com/nutoka89/stockmyfood/releases/latest/download/stockmyfood.tar.gz | tar xz
cd stockmyfood
docker compose up -d --build
```

Öffne dann `http://ADRESSE-DES-RECHNERS:8000` und lege gleich den Haushalt an, denn wer zuerst kommt, wird Besitzer. Die Einrichtung führt dich durch die ersten Lagerorte und die KI.

> **Hinweis:** Mit http geht alles außer der Live-Kamera, den Barcode fotografierst du dann. Handys erlauben die Live-Kamera nur auf Adressen mit `https://`. [https einrichten und weitere Einstellungen](docs/install.de.md)

## Mehr

| | |
| --- | --- |
| [Installation](docs/install.de.md) | https, Einstellungen, Betrieb im Internet, Anmeldung, Updates |
| [Handbuch](docs/guide.de.md) | KI, Etiketten, Einkaufsliste, Sicherungen, Protokoll, Import |
| [Häufige Fragen](docs/faq.de.md) | Haltbarkeit, Handy, KI und Kosten, Updates, Umzug |
| [Modelle für die eigene KI](docs/local-models.de.md) | Welches zu welchem Rechner passt |
| [Entwicklung](docs/develop.de.md) | Aufbau, Tests, Übersetzungen |

Der Zweig `main` ist die veröffentlichte Version. Neues wird zuerst im Zweig `dev` ausprobiert, mehr dazu unter [Entwicklung](docs/develop.de.md#zweige).

## Lizenz

[AGPL-3.0-or-later](LICENSE). Produktdaten kommen von Open Food Facts unter der ODbL, Produktbilder unter CC BY-SA. Die Produkte, ihre Verpackungen und das Rezept auf den Bildern hier sind ausgedacht.
