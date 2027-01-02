<p align="right"><a href="../README.de.md">Startseite</a> · <a href="guide.md">English</a> · <b>Deutsch</b></p>

# StockMyFood benutzen

Die Installation und die Einstellungen des Servers stehen in [install.de.md](install.de.md).

## Übersicht

Oben wählst du den Lagerort oder „Alles“ für eine Liste über alle Lagerorte. Dort steht bei jedem Eintrag, wo er liegt, und die Suche geht über alles. Beim Öffnen zeigt die App immer „Alles“. „Zuerst verbrauchen“ zeigt nur, was bald wegmuss, das Dringendste oben. Die Suche beachtet Umlaute und andere Wörter für dasselbe („Möhren“ findet auch Karotten) und nennt Treffer an anderen Lagerorten.

- Tippst du auf einen Eintrag, siehst und änderst du alle Angaben.
- Tippst du auf die Menge oder wischst den Eintrag kurz nach links, erscheint der Knopf zum Entnehmen. Weites Wischen entnimmt sofort. „Rückgängig“ legt es zurück.
- Unter „Mehr“ steht „Zuletzt entnommen“. Dort legst du auch später noch etwas zurück. „Umlagern“ scannt ein Produkt, Etikett oder Fach und fragt nach dem neuen Platz.
- Der Knopf neben der Suche öffnet die Ansicht: nach Fach oder Tag filtern, sortieren, gruppieren (nach Kategorie, Fach, Alter oder Haltbarkeit) und wählen, welche Angaben zu sehen sind. Unter „Alles“ gruppierst du nach Lagerort statt nach Fach. Jeder Lagerort und „Alles“ merken sich ihre Ansicht, nur auf diesem Gerät. Am Anfang ist überall nach Kategorie gruppiert.

## Einlagern

1. Barcode scannen. Über dem Kamerabild steht, wohin es kommt, „Ändern“ wechselt den Lagerort. Darunter kannst du schon vorher ein Fach antippen. Es gilt für alles, was du danach scannst, bis du „Fertig“ tippst oder ein anderes wählst. Der Knopf unten links im Kamerabild dreht den Rahmen ins Hochformat, praktisch für Flaschen und schmale Packungen. Kennt dein Haushalt das Produkt schon, gelten eure eigenen Angaben. Sonst fragt die App bei Open Food Facts nach.
2. Kennt Open Food Facts den Barcode nicht, öffnet sich gleich die Foto-Ansicht für die KI. Du fotografierst die Vorderseite und danach das Haltbarkeitsdatum, den Rest füllt die KI aus. Gesendet wird erst, wenn beide Fotos gemacht sind oder du auf „Ohne Datumsfoto“ tippst. „Selbst eintragen“ geht ohne KI. Ist keine eingerichtet oder das Tageslimit erreicht, trägst du den Namen einmal von Hand ein.
3. Kurz prüfen: Name, Menge, Haltbarkeit und Ort. Die Fächer stehen gleich darunter, ein Tipp genügt, und wer keins wählt, speichert einfach ohne. Ein Tipp auf den Namen ändert ihn. Beim Datum reichen die Ziffern, die Punkte setzt die App: 241227 wird zu 24.12.2027. Steht auf der Packung nur der Monat, tippst du 1227, dann gilt der letzte Tag. Der Knopf daneben öffnet den Kalender. Alles andere, etwa Marke, Kategorie, Einlagerdatum, Mindestbestand und Notiz, steht unter „Weitere Angaben“. Fehlt ein Bild, tippst du auf das Kamerasymbol.
4. „Speichern und weiter scannen“ öffnet gleich wieder die Kamera. „Fertig“ beendet die Runde. Ist das Teilen eingeschaltet, fragt die App dann einmal, ob du neue Produkte bei Open Food Facts ergänzen möchtest.

Nach einem Scan ergänzt die KI Marke, Kategorie und Tags, das lässt sich unter „KI-Konto“ abschalten. Lässt sich ein Barcode nicht lesen, weist die App nach zehn Sekunden auf das Foto mit der KI hin. Ohne https gibt es kein Live-Bild, dann machst du dieselben Fotos mit der Kamera-App.

Fehlt die [Haltbarkeit](#vorausgewählte-verpackungsart), will die App beim Speichern eine Antwort, und die darf „Ohne“ heißen. Favoriten, die Nummer unter dem Strichcode, Selbstgemachtes und Loses findest du beim Scannen unter „Ohne Barcode“. Wer mag, klebt ein vorab gedrucktes Etikett darauf und scannt es dabei. Von selbst vergibt die App keine Nummer.

## KI

Freiwillig. Ein Besitzer öffnet „Mehr“, „Verwalten und Einstellungen“, „KI und Dienste“, „KI-Konto“ und wählt eine aus. Sie gilt für den ganzen Haushalt:

- **Claude** mit einem Schlüssel aus der [Claude Console](https://platform.claude.com)
- **ChatGPT** mit einem Schlüssel von der [OpenAI-Plattform](https://platform.openai.com)
- **Ein eigenes Modell** auf einem Rechner zu Hause, siehe unten

Sie

- erkennt Produkte auf Fotos und schlägt Name, Marke, Kategorie und Schlagwörter vor,
- liest das Ablaufdatum gleich vom Produktfoto oder von einem eigenen Foto ab. Steht es auf der Rückseite oder am Deckel, machst du gleich danach ein Foto davon, beide zusammen sind nur eine Anfrage. Du vergleichst das Datum mit der Packung und speicherst es dann. Findet die KI keins, sagt die App das und bietet noch ein Foto an, das als weitere Anfrage zählt. Fehlt es beim Speichern immer noch, fragt sie noch einmal nach,
- ergänzt fehlende Angaben nach einem Scan (abschaltbar) oder für den ganzen Vorrat,
- schlägt Rezepte vor, passend zu dem, was zuerst verbraucht werden sollte,
- zeichnet Symbole für Lagerorte.

Die Nutzung bezahlst du bei Anthropic oder OpenAI. Die Seiten zeigen Schätzungen, und es gibt ein Tageslimit, am Anfang 30 Anfragen. Ohne KI, nach Erreichen des Limits oder ohne Internet geht alles andere weiter. Sind die Anfragen für heute verbraucht, steht auf der Übersicht, was erst morgen wieder geht.

Gesendet werden die Fotos, die du für die KI machst, und der dazu gescannte Barcode, außerdem Namen, Angaben und Bilder von Produkten und für Rezepte die Vorratsliste. Eigene Fotos werden sonst nur gesendet, wenn du „Angaben ergänzen“ startest. Schlüssel liegen in `assistant.json` im Datenordner, sind nur für die App lesbar und werden nie wieder angezeigt. Bevor die KI den Vorrat durchgeht, legt die App eine Sicherung an, höchstens einmal am Tag.

Du kannst den Schlüssel auch auf dem Server festlegen statt in der App. Mit `STOCKMYFOOD_ASSISTANT=server` kommt der Schlüssel für Claude aus `STOCKMYFOOD_CLAUDE_KEY` und das Tageslimit aus `STOCKMYFOOD_CLAUDE_LIMIT`. Beides gilt wie sonst auch für den ganzen Haushalt, also für alle Personen dieser Installation. Die App blendet die Einstellungen dazu dann aus, und der Betrieb ohne Anmeldung ist nicht möglich. Gib die drei Werte selbst an den Container weiter, `compose.yaml` tut das nicht.

### Ein eigenes Modell

Trage die Adresse des Rechners ein, auf dem es läuft, zum Beispiel `http://192.168.1.10:11434`, und wähle ein Modell. Es gibt kein Tageslimit, und nichts verlässt dein Netz.

- **Ollama** braucht `OLLAMA_HOST=0.0.0.0`, um anderen Rechnern zu antworten. Es hat kein Passwort, mach es also nicht von außen erreichbar.
- **LM Studio, llama.cpp, vLLM** und andere laufen über das OpenAI-Protokoll (`/v1/chat/completions`). Gib dem Modell dort Platz für mindestens 8192 Token. Bei Ollama macht die App das selbst.
- Welches Modell zu welchem Rechner passt: [Empfehlungen](local-models.de.md).
- Für Fotos muss das Modell Bilder sehen können. Kleine Modelle machen mehr Fehler. Mit Gemma 3 (4B) auf vier Prozessorkernen und ohne Grafikkarte dauerte ein Foto etwa eine Minute.
- Antworten dürfen bis zu zehn Minuten dauern. Die App hält die Verbindung nicht so lange offen, ein Reverse Proxy braucht also keine besondere Einstellung.

## Tutorial

Wer neu ist, findet zwei Wochen lang ein Tutorial über der Vorratsliste, später unter „Mehr“, „Verwalten und Einstellungen“. Es zeigt die echten Seiten mit ausgedachtem Vorrat im Browser: etwas einlagern, ansehen, entnehmen und die Liste filtern. Nichts davon wird gespeichert.

## Einkaufsliste

Unter „Mehr“, „Einkaufsliste“ schreibst du auf, was du brauchst, und hakst es im Laden ab. Alle im Haushalt haben dieselbe Liste und sehen Änderungen nach wenigen Sekunden. Mit dem Stift änderst oder löschst du einen Eintrag. Abgehaktes bleibt noch einen Tag stehen, falls du dich vertippt hast, du kannst es auch gleich einzeln oder ganz löschen. Reißt im Laden die Verbindung ab, kannst du weiter abhaken. Die App überträgt es, sobald sie wieder Empfang hat.

Produkte mit Barcode können einen Mindestbestand haben. Du legst ihn beim Einlagern oder Bearbeiten unter „Weitere Angaben“ fest. Die App zählt alle Lagerorte zusammen und setzt von selbst auf die Liste, was darunter gefallen ist. Hast du genug nachgekauft und eingelagert, verschwindet es wieder.

## Erinnerung per E-Mail

Die App kann dich per E-Mail an Vorräte erinnern, die wegmüssen. Wie oft, wählst du unter „Mehr“, „Verwalten und Einstellungen“, deinem Namen, „Erinnerung per E-Mail“:

- **Täglich:** Die App sieht jeden Morgen nach und schreibt nur, wenn etwas Neues ansteht. Jedes Produkt nennt sie einmal, sieben Tage vor dem Datum. Gefrorenes ohne Datum zählt, sobald es länger liegt als unter „Hinweisfrist“ eingestellt. Die erste E-Mail nennt auch alles, was schon fällig ist.
- **Einmal in der Woche:** Am gewählten Tag bekommst du eine Liste mit allem, was bald wegmuss, auch wenn es schon auf der letzten stand. Wie viele Tage vor dem Datum das beginnt, steht bei jedem Lagerort unter „Hinweisfrist“, es sind mindestens sieben und im Gefrierschrank 30.

Am Anfang ist die Erinnerung aus. Jede Person kann sie für sich einschalten, und Besitzer wählen auf derselben Seite, wer sie sonst noch bekommt. Wer sie selbst ausgeschaltet hat, bekommt sie erst wieder, wenn die Person sie selbst einschaltet. Sie kommt morgens zwischen 6 und 10 Uhr. Ist nichts fällig, kommt keine.

Die Erinnerung gibt es nur, wenn auf dem Server ein [Mailserver eingetragen](install.de.md) ist. Der Link am Ende jeder E-Mail schaltet sie ohne Anmeldung aus.

## Ersterfassung, Favoriten, Jahresrückblick und Tabelle

- Einen Eintrag kannst du dir als Favorit merken. Favoriten werden beim Einlagern angeboten, für alles, was du immer wieder kaufst oder kochst.
- Die „Ersterfassung“ ist für das, was schon im Gefrierschrank liegt. Solange sie läuft, fragt das Einlagern auf allen Handys nach dem ungefähren Alter. Die Einrichtung bietet sie am Ende an, später steht sie unter „Mehr“, „Verwalten und Einstellungen“, „Lagerorte und Etiketten“. Für ein einzelnes Stück tippst du beim Einlagern auf „Nur ungefähr bekannt“. Schätzungen sind immer als solche zu erkennen.
- „Mehr“, „Zuletzt entnommen“, „Jahresrückblick“ zeigt, was am meisten verbraucht wurde, was oft im Müll landet und was am längsten lag, für alles zusammen oder je Lagerort. „Vorrat als Tabelle“ unter „Mehr“, „Verwalten und Einstellungen“ lädt eine CSV-Datei herunter, bei Besitzern steht es unter „Daten und Sicherungen“.

## Vorausgewählte Verpackungsart

Neue Produkte beginnen mit der Verpackungsart, die du zuletzt gewählt hast. Lagerst du fast immer Beutel ein, stellst du unter „Mehr“, „Verwalten und Einstellungen“, „Dieses Gerät“ die „Verpackungsart beim Einlagern“ auf „Beutel“. Das gilt für dieses Gerät, mit und ohne Anmeldung. Ist ein Produkt schon bekannt, bleibt seine eigene Verpackungsart. Bei neuen Produkten trägt die KI ein, was sie erkennt, außer du hast hier eine feste Art gewählt.

Fehlt beim Speichern die Haltbarkeit, wird das Feld orange: Datum eintragen, mit der KI vom Foto lesen oder ohne Datum einlagern. Bei Gefrorenem fragt sie am Anfang nicht, bei Selbstgemachtem mit Etikett nie, dort zählt der Tag des Einlagerns. Unter „Nach fehlender Haltbarkeit fragen“ stellst du das für dieses Gerät um oder ab.

## Gegessen oder weggeworfen

Was du entnimmst, gilt als gegessen. Für den Müll gibt es direkt neben „1 raus“ den Knopf mit der Mülltonne. Bei Teilmengen heißt er „Wegwerfen“. Hast du dich vertan, änderst du es unter „Mehr“, „Zuletzt entnommen“. Der Jahresrückblick zeigt dann, was oft im Müll landet.

## Als App aufs Handy

Die App bekommt auf Wunsch ein eigenes Symbol auf dem Startbildschirm und läuft dann im Vollbild, ganz ohne Store. Wie das auf iPhone und Android geht, steht unter „Mehr“, „Verwalten und Einstellungen“, „Dieses Gerät“, „Als App aufs Handy“.

Ohne Empfang kannst du Vorrat und Einkaufsliste weiter lesen, so wie sie zuletzt waren, und auf der Einkaufsliste abhaken. Dafür muss die App über [https](install.de.md) laufen, über http erlauben Browser das nicht. Die Kopie der beiden Listen liegt auf dem Handy und wird beim Abmelden gelöscht. Produktbilder gehören nicht dazu.

## Etiketten

Unter „Mehr“, „Verwalten und Einstellungen“, „Lagerorte und Etiketten“, „Etiketten drucken“ erstellt die App PDF-Bögen mit QR-Codes: Nummern (`GT-0001`) für Essen ohne Barcode und Codes für Fächer (`FACH-0001`). Die Nummern werden beim Erstellen eines Bogens reserviert und nie doppelt vergeben, du kannst also auf Vorrat drucken.

## Hell und dunkel

Die App ist hell oder dunkel wie dein Gerät. Unter „Mehr“, „Verwalten und Einstellungen“, „Dieses Gerät“, „Farben“ kann jede Person eines davon fest wählen. Die Wahl gilt nur für dieses Gerät.

## Sprachen und Land

Die App spricht Deutsch, Englisch und Französisch. Sie richtet sich nach der Sprache des Geräts, und jede Person kann für ihr Konto eine andere wählen. Das Land, in dem der Haushalt einkauft, steht getrennt davon unter „Mehr“, „Verwalten und Einstellungen“, „Haushalt und Personen“, „Haushalt“. Es bestimmt, in welcher Sprache Open Food Facts die Produkte nennt. So bekommt ein deutschsprachiger Haushalt in Frankreich die Namen von französischen Packungen.

## Bei Open Food Facts ergänzen

Kennt Open Food Facts ein Produkt nicht, kann der Haushalt es dort ergänzen. Das ist aus, bis ein Besitzer es unter „Mehr“, „Verwalten und Einstellungen“, „KI und Dienste“, „Open-Food-Facts-Konto“ einschaltet, mit einem kostenlosen Konto dort, das der ganze Haushalt nutzt. Nach dem Einlagern bietet die Liste dann neue Produkte an. Jemand sieht sich jedes an und sendet es, von selbst wird nichts gesendet. Antwortet Open Food Facts nicht, versucht es die App eine Woche lang weiter.

- Gesendet werden Barcode, Name, Marke, Inhalt und Sprache auf der Packung, und das Foto, wenn der Haken gesetzt ist. Ort, Zeit und Kamera werden vorher aus dem Foto entfernt. Eine zufällig wirkende Nummer je Person geht mit, damit Moderatoren eine einzelne Person sperren können statt aller. Beiträge sind unter den Lizenzen von Open Food Facts öffentlich.
- Benutzername und Passwort liegen in `openfoodfacts.json` im Datenordner, sind nur für die App lesbar und nicht in den Sicherungen.
- `STOCKMYFOOD_FOOD_FACTS_TEST=1` nutzt zum Nachschlagen und Ergänzen den Testserver von Open Food Facts. Er hat eigene Konten.

Auch dieses Konto kannst du auf dem Server festlegen, mit `STOCKMYFOOD_FOOD_FACTS_USER` und `STOCKMYFOOD_FOOD_FACTS_PASSWORD`. Es gilt für alle Personen im Haushalt, und die App zeigt dann nur noch einen Schalter zum Ein- und Ausschalten. Gib beides selbst an den Container weiter, `compose.yaml` tut das nicht.

## Home Assistant

Mit der [Integration für Home Assistant](https://github.com/nutoka89/stockmyfood-homeassistant) siehst du dort deine Lagerorte mit Inhalt, die Einkaufsliste und einen Kalender mit den Haltbarkeitsdaten. Auf Wunsch gleicht sie die Einkaufsliste mit einer Liste ab, die du in Home Assistant schon benutzt. Sie braucht Home Assistant 2026.11 oder neuer.

1. Öffne in Home Assistant „Einstellungen“, „Marketplace“, „Über Link hinzufügen“, trage `https://github.com/nutoka89/stockmyfood-homeassistant` ein, installiere die Integration und starte Home Assistant neu.
2. Lege in StockMyFood als Besitzer unter „Mehr“, „Verwalten und Einstellungen“, „KI und Dienste“, „Home Assistant“ einen Zugang an.
3. Öffne in Home Assistant „Einstellungen“, „Geräte & Dienste“, „Integration hinzufügen“, wähle StockMyFood und trage Adresse und Schlüssel ein.

Mit dem Schlüssel lässt sich der Vorrat lesen und die Einkaufsliste ändern, sonst nichts. Er gilt, bis du den Zugang löschst oder der Besitzer, der ihn angelegt hat, kein Besitzer mehr ist. Mit http geht der Schlüssel unverschlüsselt durch dein Netz.

## Sicherungen

Die App legt jede Nacht eine Sicherung an, außerdem vor einem Update, einem Import, dem Wiederherstellen, dem Leeren des Vorrats und Änderungen durch die KI. Sie behält die letzten 7 nächtlichen und 10 andere. Besitzer finden sie unter „Mehr“, „Verwalten und Einstellungen“, „Daten und Sicherungen“, „Sicherungen“ und können dort auch welche anlegen, herunterladen, wiederherstellen und löschen.

- Eine Sicherung ist eine ZIP-Datei mit dem Vorrat, seinem Verlauf und den Bildern. Konten, Passwörter, KI-Schlüssel und `secret_key` sind nicht darin.
- Das Wiederherstellen ersetzt den Vorrat und lässt die Konten in Ruhe. Gedruckte Codes gelten weiter, und Etikettennummern werden nie neu vergeben.
- Die Dateien liegen in `backups` im Datenordner, also auf derselben Festplatte wie die App. Sollen sie woanders liegen, binde dort einen eigenen Ordner ein. Er muss dem Benutzer 1000 gehören:

  ```yaml
      volumes:
        - data:/data
        - /pfad/zu/sicherungen:/data/backups
  ```

- Auf der Kommandozeile: `docker compose exec stockmyfood python manage.py backup`
- Auf einem neuen Server richtest du den Haushalt ein und wählst die heruntergeladene Datei unter „Mehr“, „Verwalten und Einstellungen“, „Daten und Sicherungen“, „Daten von einem anderen Server importieren“. Die anderen lädst du danach neu ein.

## Protokoll

„Mehr“, „Verwalten und Einstellungen“, „Daten und Sicherungen“, „Protokoll“ zeigt Besitzern, wer wann mit welchem Gerät etwas geöffnet oder geändert hat. Du kannst nach Art und Person filtern und suchen, und ein Tipp auf einen Eintrag zeigt Einzelheiten wie das Gerät. Ohne Anmeldung gibt es keine Namen, deshalb steht dort das Gerät. Schaltest du die Anmeldung später ein oder aus, bleiben ältere Einträge erhalten und richten sich nach der neuen Ansicht.

- Unter „Einstellungen“ auf dieser Seite legst du fest, was aufgezeichnet wird (nichts, nur Änderungen, Besuche und Änderungen oder jede Abfrage) und wie lange, anfangs 30 Tage. Mehr als 20.000 Einträge hebt die App nicht auf.
- Passwörter, Schlüssel, Fotos und der Text von Notizen stehen nie im Protokoll. Es steckt in keiner Sicherung, und das Wiederherstellen lässt es in Ruhe.
- Hinter einem Reverse Proxy zeigt das Protokoll die Adressen der Geräte nur, wenn `STOCKMYFOOD_TRUSTED_PROXIES` gesetzt ist, siehe [Installation](install.de.md).

## Daten von einem anderen Server importieren

In StockMyFood öffnet ein Besitzer „Mehr“, „Verwalten und Einstellungen“, „Daten und Sicherungen“, „Daten von einem anderen Server importieren“ und wählt eine Sicherung. Das geht mit Sicherungen eines anderen StockMyFood und von FoodStock, dem Vorgänger dieser App. Codes von Fächern und Etiketten gelten weiter. Du kannst das wiederholen, um mit einer neueren Sicherung neu anzufangen. Sie ersetzt den ganzen Vorrat.
