<p align="right"><a href="../README.de.md">Startseite</a> · <a href="local-models.md">English</a> · <b>Deutsch</b></p>

# Welches Modell für die KI zu Hause?

Stand Dezember 2026. Alle paar Wochen erscheinen neue Modelle, nimm das also als Ausgangspunkt.

**Kurz gesagt:** Nimm [Ollama](https://ollama.com) und ein Modell, das Bilder sehen kann. Probiere `qwen3-vl:4b` bei 8 GB Grafikspeicher und `qwen3-vl:8b` bei 12 GB. Ohne Grafikkarte nimm ein kleines Modell und etwas Geduld.

## Mit StockMyFood getestet

| Modell | Rechner | Ergebnis |
| --- | --- | --- |
| Gemma 3 4B in Ollama | 4 Prozessorkerne, keine Grafikkarte | Etwa eine Minute je Foto. Name und Marke stimmten, die Größe war manchmal falsch. |

Das ist bisher das einzige Modell, das mit der App ausprobiert wurde. Auch LM Studio, llama.cpp und vLLM wurden noch nicht mit ihr ausprobiert.

## Empfohlen, nicht getestet

Diese Empfehlungen folgen aus den Größen und Fähigkeiten, die in der Ollama-Bibliothek stehen, nicht aus Versuchen mit dieser App.

| Grafikspeicher | Modell | Download |
| --- | --- | --- |
| keiner oder 6 GB | [`qwen3-vl:2b`](https://ollama.com/library/qwen3-vl) | 1,9 GB |
| 8 GB | [`qwen3-vl:4b`](https://ollama.com/library/qwen3-vl) | 3,3 GB |
| 12 GB | [`qwen3-vl:8b`](https://ollama.com/library/qwen3-vl) oder [`gemma4:e4b`](https://ollama.com/library/gemma4) | 6,2 GB, 6,6 bis 9,5 GB |
| 24 GB | [`gemma4:26b`](https://ollama.com/library/gemma4) | 16 bis 19 GB |

`qwen3-vl` braucht Ollama 0.12.7 oder neuer. Laut Hersteller liest es Text in 32 Sprachen, das sollte bei Packungen helfen.

## So wählst du aus

- **Bilder:** Ohne sie kann die KI keine Fotos erkennen. Bei Ollama kennzeichnet die App in der Liste Modelle, die keine Bilder sehen können.
- **Speicher:** Das Modell muss in den Speicher der Grafikkarte passen, mit 1 bis 2 GB Luft. Sonst übernimmt der Prozessor einen Teil der Arbeit, und das ist viel langsamer. Auf einem Mac mit Apple-Chip teilen sich Grafik und Programme den Speicher.
- **Keine Grafikkarte:** Es geht, aber rechne bei Rezepten und beim Durchgehen des ganzen Vorrats mit Minuten. Die App wartet bis zu zehn Minuten auf eine Antwort.
- **Namen mit `cloud` am Ende:** Diese laufen bei Ollama, nicht zu Hause. Deine Fotos würden dein Netz verlassen.

## Ausprobieren

1. Hol das Modell: `ollama pull qwen3-vl:4b`
2. Öffne in der App „Mehr“, „Verwalten und Einstellungen“, „KI und Dienste“, „KI-Konto“, „Eigenes Modell“ und wähle es aus.
3. Fotografiere drei oder vier Packungen, die du kennst. Stimmen Name, Marke und Größe? Wenn nicht, probiere das nächstgrößere Modell.

Sieh dir an, was ein kleines Modell vorschlägt, bevor du speicherst. Ist es zu langsam oder liegt es zu oft daneben, ist ein [KI-Dienst](guide.de.md#ki) mit eigenem Schlüssel der einfachere Weg.
