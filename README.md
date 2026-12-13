# OpenSuite Design

Gemeinsame Gestaltung der OpenSuite-Apps (OpenFret, OpenBite): ein Aussehen, eine Quelle.
Die Apps holen die erzeugten Dateien beim Bauen. Wer hier etwas ändert, ändert alle Apps.
Quelle der Wahrheit für das Aussehen ist OpenFret.

## Aufbau

| Pfad | Inhalt |
|---|---|
| `tokens/core.json` | Kern-Tokens: Farben (hell und dunkel), sechs Akzente, Radien, Maße, Schrift. Jede Zeile mit Rolle und Gruppe |
| `tokens/checks.json` | Kontrastregeln (WCAG 2.1). Bekannte Abweichungen sind mit Grund und Untergrenze eingetragen |
| `src/glass.css` | Flüssigglas für die Tab-Leiste (`.glass`, `.lens`) |
| `tools/build.py` | Erzeugt `dist/tokens.css`, `dist/glass.css` und `dist/preview.html`, prüft den Kontrast |
| `tests/` | Tests für Generator und Kontrastprüfung |

App-eigene Tokens (zum Beispiel die Farben des Looper-Decks in OpenFret) gehören **nicht** hierher, sondern in die App.

## Benutzen

```
python3 -I tools/build.py                 # baut nach dist/, bricht bei Kontrastfehlern ab
python3 -I -m unittest discover -s tests  # Tests
```

Nur Python-Standardbibliothek, kein npm. `dist/preview.html` im Browser öffnen zeigt alle Tokens in hell und dunkel.

## Unterstützte Browser

iOS/Safari 17.5, Chrome 123, Firefox 120 (wegen `light-dark()`). Ältere Geräte werden nicht unterstützt.

## Lizenz

Der Code ist öffentlich (source available) unter der [PolyForm Noncommercial License 1.0.0](LICENSE.md).
