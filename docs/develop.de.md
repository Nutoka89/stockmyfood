<p align="right"><a href="../README.de.md">Startseite</a> · <a href="develop.md">English</a> · <b>Deutsch</b></p>

# Wie StockMyFood gebaut ist

- Eine Installation ist ein Haushalt, mit eigener SQLite-Datenbank und eigenem geheimen Schlüssel im Volume `data`. Haushalte teilen sich nichts, also kann keine Abfrage sie vermischen. Für einen zweiten Haushalt startest du eine zweite Installation.
- **Besitzer** laden Leute ein, ändern Rollen und benennen den Haushalt um. **Mitglieder** nutzen den Vorrat. Mindestens ein Besitzer bleibt immer.
- Jede Seite braucht eine Anmeldung, außer ihre View sagt etwas anderes oder der Haushalt verzichtet darauf, siehe `household/access.py`. `AccessTest` schlägt bei einer neuen Seite fehl, bis jemand entscheidet, wer sie öffnen darf.
- Neue Barcodes werden einmal bei [Open Food Facts](https://world.openfoodfacts.org) nachgeschlagen (Daten unter ODbL, Bilder unter CC BY-SA). Gesendet wird nur der Barcode, außer jemand ergänzt dort ein Produkt. Die Antworten liegen in einer eigenen Tabelle.
- Beim Scannen bleibt das Kamerabild auf dem Handy, dort liest [zxing-wasm](https://github.com/Sec-ant/zxing-wasm) (MIT) den Barcode.
- `assistant/claude.py` ist das einzige Modul, das mit dem Dienst dahinter spricht, über das offizielle SDK. Alles andere gibt ihm Texte und Bilder und bekommt JSON in einem festen Format zurück. So kann ein anderes Modell seinen Platz einnehmen, zum Beispiel eines zu Hause.
- Die Views melden mit `note()` aus `log/record.py`, was passiert ist. Ein Eintrag im Protokoll enthält nur das Ereignis und seine Werte, den Satz dazu baut `log/texts.py` in der Sprache der Person, die ihn liest. Schlüssel, Passwörter und geheime Teile von Links gehören nie hinein.
- `stock/remote.py` ist die Schnittstelle für Home Assistant unter `/api/v1/`. Statt einer Anmeldung zählt dort ein Schlüssel. Die Integration wird getrennt aktualisiert, deshalb dürfen Felder dazukommen, aber nie verschwinden.
- Python mit Django, kein JavaScript-Framework. Code und Texte sind auf Englisch, in `locale` liegen die deutschen und französischen Übersetzungen.

## Zweige

- `main` ist die veröffentlichte Version, die du installierst.
- In `dev` kommt Neues zusammen und wird getestet. Pull Requests gehen dorthin. Hat es sich bewährt, wandert es nach `main`.

So probierst du Neues aus, am besten in einer eigenen Installation, denn nach einem Update geht es nur mit einer Sicherung zurück:

```sh
git clone -b dev https://github.com/nutoka89/stockmyfood.git stockmyfood-dev
```

Testversionen erscheinen aus `dev` als Vorabversion, mit einem Tag wie `v1.0.1-test1`. Sie stehen nur in der Liste der Releases und ersetzen nie das neueste.

Für ein Release wandert `dev` nach `main`, dann wird auf GitHub ein Release mit einem neuen Tag wie `v1.0.1` auf `main` veröffentlicht. Ein Workflow packt daraufhin mit `package.sh` die Datei `stockmyfood.tar.gz` und hängt sie an, das dauert etwa eine Minute. Die Installationsanleitung zeigt immer auf das neueste Release.

## Entwickeln

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
export STOCKMYFOOD_DEBUG=1
python manage.py migrate
python manage.py setup_link
python manage.py runserver
```

Vor einem Commit:

```sh
ruff check . && ruff format --check .
python manage.py test
```

Wenn du Texte geändert hast (braucht gettext), führe das aus, übersetze die neuen Einträge in `locale/de/LC_MESSAGES` und `locale/fr/LC_MESSAGES` und schließe mit `python manage.py compilemessages` ab:

```sh
python manage.py makemessages -l de -l fr
python manage.py makemessages -l de -l fr -d djangojs -i "*/vendor/*" -i staticfiles
```
