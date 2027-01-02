<p align="right"><a href="../README.de.md">Startseite</a> · <a href="faq.md">English</a> · <b>Deutsch</b></p>

# Häufige Fragen

Ausführlicher steht alles im [Handbuch](guide.de.md) und in der [Installation](install.de.md).

## Haltbarkeit

### Warum fragt die App bei Gefrorenem nicht nach der Haltbarkeit?

Im Gefrierschrank zählt meist, wie lange etwas schon eingefroren ist, und bei Selbstgekochtem steht ohnehin kein Datum drauf. Deshalb merkt sich die App den Tag des Einfrierens und weist darauf hin, wenn etwas zu lange liegt. Nach wie vielen Monaten, stellst du beim Lagerort unter „Hinweisfrist“ ein.

Möchtest du trotzdem gefragt werden, stell unter „Mehr“, „Verwalten und Einstellungen“, „Dieses Gerät“ die Auswahl „Nach fehlender Haltbarkeit fragen“ auf „Ja, immer“. Das gilt für dieses Gerät. Ein Datum eintragen kannst du auch ohne diese Frage jederzeit.

### Warum fragt die App im Kühlschrank und im Vorrat danach?

Dort sagt dir das Datum, was zuerst wegmuss. Fehlt es beim Speichern, kannst du es eintragen, mit der KI vom Foto lesen oder ohne Datum einlagern. Stört dich die Frage, schaltest du sie unter „Nach fehlender Haltbarkeit fragen“ für dein Gerät ab. Bei Selbstgemachtem mit Etikett fragt die App nie.

### Warum findet die KI auf meinem Foto kein Datum?

Oft steht es auf der Rückseite, am Deckel oder ist nur schwach aufgedruckt. Ist eine Ziffer nicht sicher zu lesen, soll die KI lieber kein Datum nennen als ein falsches. Nach der Vorderseite fotografierst du deshalb gleich das Datum, beide Fotos zusammen sind nur eine Anfrage. Geh ganz nah ans Datum oder trag es von Hand ein. Vergleich ein gelesenes Datum vor dem Speichern immer mit der Packung.

### Steht das Datum nicht im Barcode?

Nein. Der übliche Strichcode sagt nur, welches Produkt es ist. Jede Packung hat ihr eigenes Datum, deshalb braucht die App es jedes Mal neu.

## Auf dem Handy

### Wie kommt die App ohne Store auf mein Handy?

StockMyFood läuft im Browser. Unter „Mehr“, „Verwalten und Einstellungen“, „Dieses Gerät“, „Als App aufs Handy“ steht, wie du es auf iPhone und Android zum Startbildschirm hinzufügst. Danach hat es ein eigenes Symbol und öffnet sich im Vollbild. Neue Versionen kommen mit dem Update des Servers, auf dem Handy musst du nichts tun.

### Warum geht die Live-Kamera nicht?

Handys erlauben sie nur auf Adressen mit `https://`. Läuft die App bei dir über http, fotografierst du den Barcode stattdessen, das geht genauso, dauert nur etwas länger. Wie du https einrichtest, steht in der [Installation](install.de.md). Läuft die App schon über https, fehlt meist die Erlaubnis für die Kamera in den Einstellungen des Browsers.

### Was geht ohne Empfang?

Du kannst den Vorrat und die Einkaufsliste lesen, so wie sie zuletzt waren, und auf der Einkaufsliste abhaken. Das Abgehakte überträgt die App, sobald sie wieder Empfang hat. Alles andere braucht eine Verbindung zu deinem Server. Auch das Lesen ohne Empfang geht nur über https.

### Kann ich die App unterwegs nutzen?

Ja, wenn dein Server von dort erreichbar ist, zum Beispiel über ein VPN ins Heimnetz. Willst du ihn direkt im Internet anbieten, dann nur mit https und mit `STOCKMYFOOD_SETUP=link`, siehe [Installation](install.de.md).

## KI

### Brauche ich eine KI?

Nein. Scannen, Einlagern, Entnehmen, Suchen und die Einkaufsliste gehen ohne. Die KI hilft bei Produkten ohne bekannten Barcode, liest das Ablaufdatum vom Foto, ergänzt Marke und Kategorie und schlägt Rezepte vor.

### Was kostet die KI?

Mit eigenem Schlüssel zahlst du direkt beim Anbieter nach Verbrauch. Mit dem voreingestellten Modell kostet ein Foto nach der Schätzung der App deutlich weniger als einen US-Cent (Stand Januar 2027). Die Schätzung für jedes Modell steht neben der Auswahl. Ein Tageslimit, am Anfang 30 Anfragen, schützt vor Überraschungen. Mit einem [Modell auf deinem eigenen Rechner](local-models.de.md) fallen keine Gebühren an.

### Was passiert, wenn die Anfragen für heute verbraucht sind?

Die App sagt es dir auf der Übersicht und dort, wo du die KI brauchst. Am nächsten Tag geht es von selbst weiter. Bis dahin trägst du Angaben von Hand ein, alles andere läuft normal. Schon wenn nur noch ein Drittel übrig ist, ergänzt die KI nichts mehr von selbst, damit etwas für deine Fotos bleibt.

### Welche Daten bekommt die KI?

Fotos, die du für sie machst, samt gescanntem Barcode, dazu Namen, Angaben und Bilder von Produkten und für Rezepte die Vorratsliste. Genaueres steht im [Handbuch](guide.de.md#ki). Mit einem eigenen Modell verlässt nichts davon dein Netz. Ohne KI wird nichts davon an eine KI gesendet.

## Deine Daten

### Was passiert mit meinem Vorrat und meinen Fotos?

Sie gehören dir. Niemand verkauft sie oder wertet sie für Werbung aus, und die App hat weder Werbung noch Tracking. Vorrat und Fotos liegen auf dem Server, auf dem die App läuft. Das Bild der Live-Kamera bleibt auf deinem Handy, auch der Barcode wird dort gelesen.

Andere Dienste bekommen nur, was sie für ihre Aufgabe brauchen:

- **Open Food Facts** bekommt den Barcode, wenn dein Haushalt ein Produkt noch nicht kennt. Veröffentlicht wird dort nur, was du selbst absendest.
- **Die KI** bekommt die Fotos, die du für sie machst, und für Rezepte die Vorratsliste. Fehlen nach einem Scan Angaben zum Produkt, ergänzt sie diese von selbst. Dafür bekommt sie Name, Angaben und Bild von Open Food Facts, aber keins deiner Fotos. Das kannst du abschalten. Andere eigene Fotos bekommt sie nur, wenn du sie den ganzen Vorrat ergänzen oder prüfen lässt.
- **E-Mail und Home Assistant** bekommen nur etwas aus deinem Vorrat, wenn jemand sie einschaltet.

## Einlagern und Einkaufen

### Was ist, wenn ein Barcode unbekannt ist?

Dann trägst du den Namen einmal ein oder lässt die KI das Produkt auf einem Foto erkennen. Beim nächsten Scan kennt dein Haushalt es. Auf Wunsch ergänzt du das Produkt auch bei Open Food Facts, dann haben alle etwas davon.

### Wie lagere ich Selbstgekochtes ein?

Beim Scannen auf „Ohne Barcode“ und „Selbst eintragen“ tippen, Namen eingeben, speichern. Wer seine Dosen auseinanderhalten will, druckt vorab Etiketten mit QR-Codes und klebt sie auf. Zum Entnehmen scannst du dann einfach das Etikett.

### Ich habe etwas versehentlich entnommen. Was nun?

Tipp gleich auf „Rückgängig“. Ist die Meldung schon weg, findest du es unter „Mehr“, „Zuletzt entnommen“ und legst es von dort zurück. Dort änderst du auch, ob es gegessen oder weggeworfen wurde.

### Wie kommt etwas von selbst auf die Einkaufsliste?

Gib dem Produkt beim Einlagern oder Bearbeiten unter „Weitere Angaben“ einen Mindestbestand. Fällt der Vorrat darunter, steht es auf der Liste. Das geht bei Produkten mit Barcode. Alles andere schreibst du selbst dazu.

## Haushalt und Server

### Brauchen alle ein eigenes Konto?

Nicht unbedingt. Mit Konten hat jede Person ihre eigene Sprache und ihre eigene Erinnerung, und im Protokoll stehen Namen. Zu Hause kannst du die Anmeldung auch abschalten, dann öffnet jeder im Heimnetz einfach die App. Die Einstellungen bleiben durch das Konto des Besitzers geschützt.

### Geht das mit Home Assistant?

Ja, ab Home Assistant 2026.11, mit dem eigenen Server und mit unserer Cloud. Du siehst dort deine Lagerorte mit Inhalt, die Einkaufsliste und einen Kalender mit den Haltbarkeitsdaten. Die Einkaufsliste lässt sich auch mit einer Liste abgleichen, die du dort schon benutzt. [So richtest du es ein](guide.de.md#home-assistant)

### Warum bekomme ich keine Erinnerung per E-Mail?

Dafür muss auf dem Server ein [Mailserver eingetragen](install.de.md) sein, und die Erinnerung muss unter „Mehr“, „Verwalten und Einstellungen“, deinem Namen, „Erinnerung per E-Mail“ eingeschaltet sein. Ist nichts fällig, kommt keine. Die tägliche nennt jedes Produkt nur einmal, sieben Tage vor dem Datum.

### Verliere ich bei einem Update meine Daten?

Nein. Konten, Vorrat und Einstellungen bleiben, und bevor die App die Datenbank ändert, legt sie eine Sicherung an. Du führst für das Update [dieselben drei Befehle](install.de.md#aktualisieren) aus wie bei der Installation.

### Wie sichere ich meinen Vorrat?

Das macht die App jede Nacht selbst. Die Dateien liegen aber auf derselben Festplatte wie die App. Lade also ab und zu eine herunter oder leg den Ordner woanders hin, wie im [Handbuch](guide.de.md#sicherungen) beschrieben.

### Wie ziehe ich auf einen anderen Server um?

Lade eine Sicherung herunter, richte StockMyFood auf dem neuen Server ein und wähle dort „Daten von einem anderen Server importieren“. Vorrat, Verlauf und Bilder ziehen um, gedruckte Etiketten gelten weiter. Konten und Schlüssel sind nicht in der Sicherung, die anderen lädst du neu ein.

### Ich habe mein Passwort vergessen. Was nun?

Mit eingetragenem Mailserver bekommst du auf der Anmeldeseite einen Link per E-Mail. Ohne ihn erzeugst du auf dem Server einen Link, [der Befehl steht in der Installation](install.de.md).
