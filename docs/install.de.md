<p align="right"><a href="../README.de.md">Startseite</a> · <a href="install.md">English</a> · <b>Deutsch</b></p>

# StockMyFood installieren

Du brauchst Docker mit Compose und curl.

```sh
curl -fL https://github.com/nutoka89/stockmyfood/releases/latest/download/stockmyfood.tar.gz | tar xz
cd stockmyfood
docker compose up -d --build
```

Öffne dann `http://ADRESSE-DES-RECHNERS:8000` im Browser und lege den Haushalt an. Wer das zuerst tut, wird Besitzer, also mach es gleich. Alle anderen kommen über einen Einladungslink aus der App dazu.

**http oder https?** Zu Hause geht http. Handys erlauben die Live-Kamera aber nur auf Adressen mit `https://`, mit http fotografierst du deshalb jeden Barcode. Auch [Vorrat und Einkaufsliste ohne Empfang](guide.de.md#als-app-aufs-handy) gibt es nur mit https. Außerdem gehen Passwörter unverschlüsselt durch dein Netz. Für https stellst du einen Reverse Proxy mit Zertifikat davor, kopierst `.env.example` nach `.env` und trägst die Adresse bei `STOCKMYFOOD_URL` ein.

**Im Internet?** Setze vor dem ersten Start `STOCKMYFOOD_SETUP=link`. Dann lässt sich der Haushalt nur mit dem Link anlegen, den `docker compose logs stockmyfood` zeigt. Biete die App nie ohne https im Internet an.

| Einstellung | Bedeutung |
| --- | --- |
| `STOCKMYFOOD_URL` | Adresse im Browser, mehrere durch Kommas getrennt. Beginnen alle mit https, antwortet die App nur dort, und Cookies werden nur über https gesendet. Sonst gehen einfache Adressen aus dem Heimnetz wie `http://192.0.2.10:8000` immer auch. |
| `STOCKMYFOOD_SETUP` | `browser` (Vorgabe in `compose.yaml`) oder `link` |
| `STOCKMYFOOD_PORT` | Port auf diesem Rechner, normalerweise 8000 |
| `STOCKMYFOOD_TRUSTED_PROXIES` | Adresse oder Netz deines Reverse Proxys. Nur von dort glaubt die App der Besucheradresse in `X-Forwarded-For`. |
| `STOCKMYFOOD_MAIL_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `_FROM` | Mailserver, zum Beispiel der deines E-Mail-Anbieters. Damit bietet die Anmeldeseite einen Link für ein neues Passwort per E-Mail an, und jede Person kann sich einmal in der Woche [an ablaufende Vorräte erinnern](guide.de.md#erinnerung-per-e-mail) lassen. Vorgabe ist Port 465, jeder andere Port nutzt STARTTLS. Der Link beginnt mit der ersten Adresse aus `STOCKMYFOOD_URL`, trage sie also auch ein. |
| `STOCKMYFOOD_LOGIN_CODE` | `1` fragt nach einem Code per E-Mail, wenn sich jemand auf einem neuen Gerät anmeldet. Bekannte Geräte bleiben, wie sie sind. Braucht den Mailserver darüber. Kommt keine E-Mail an, hilft ein Link aus `docker compose exec stockmyfood python manage.py reset_link E-MAIL`. Das Gerät, auf dem du ihn öffnest, ist danach bekannt. |
| `STOCKMYFOOD_SOURCE_URL` | Link zum Quellcode. Wenn du die App änderst und andere sie nutzen lässt, verlangt die Lizenz, dass er auf deine Fassung zeigt. |
| `TZ` | Zeitzone |

Ausgesperrt? Das zeigt einen Link, mit dem du ein neues Passwort wählst:

```sh
docker compose exec stockmyfood python manage.py reset_link du@example.com
```

## Mit oder ohne Anmeldung

In der Einrichtung und später unter „Mehr“, „Verwalten und Einstellungen“, „Haushalt und Personen“, „Anmeldung“ entscheidet ein Besitzer, ob man sich für den Vorrat anmelden muss. Ohne Anmeldung kann jeder im Heimnetz den Vorrat sehen und ändern, Produkte teilen und die KI bis zum Tageslimit nutzen. Einstellungen, Schlüssel, Personen, Importe und Sicherungen brauchen weiterhin das Konto eines Besitzers. Beim Umschalten bleiben alle Konten und der Vorrat erhalten. Ohne Anmeldung zeigt die App keine Personen und keine Einladungen, das Konto des Besitzers steht dann unter „Anmeldung“.

Nutze das nur zu Hause. Mit `STOCKMYFOOD_SETUP=link` oder `STOCKMYFOOD_ASSISTANT=server` geht es nicht, auch wenn es vorher eingeschaltet war. Besucher mit einer öffentlichen Adresse müssen sich trotzdem anmelden. Damit das auch hinter einem Reverse Proxy klappt, setze `STOCKMYFOOD_TRUSTED_PROXIES`.

## Aktualisieren

Geh in den Ordner, in dem `stockmyfood` liegt, und führ dieselben Befehle aus wie bei der Installation:

```sh
curl -fL https://github.com/nutoka89/stockmyfood/releases/latest/download/stockmyfood.tar.gz | tar xz
cd stockmyfood
docker compose up -d --build
```

Konten, Vorrat und deine `.env` bleiben erhalten. Bevor die App die Datenbank ändert, legt sie eine Sicherung an. Welche Version läuft, steht unter „Mehr“, „Verwalten und Einstellungen“ ganz unten. Was neu ist, steht auf der [Release-Seite](https://github.com/nutoka89/stockmyfood/releases).

Hast du mit `git clone` installiert, nimm statt der ersten Zeile `git pull` im Ordner der App.
