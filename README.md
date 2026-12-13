# OpenSuite Design

Gemeinsame Gestaltung der OpenSuite-Apps (OpenFret, OpenBite): ein Aussehen, eine Quelle.
Die Apps holen die erzeugten Dateien beim Bauen. Wer hier etwas ändert, ändert alle Apps.
Quelle der Wahrheit für das Aussehen ist OpenFret.

## Aufbau

| Pfad | Inhalt |
|---|---|
| `tokens/core.json` | Kern-Tokens: Farben (hell und dunkel), sechs Akzente, Radien, Maße, Schrift. Jede Zeile mit Rolle und Gruppe |
| `tokens/checks.json` | Kontrastregeln (WCAG 2.1). Bekannte Abweichungen sind mit Grund und Untergrenze eingetragen |
| `tokens/legacy.json` | Alte Kurznamen auf neue Namen abgebildet (für Migration und `dist/legacy.css`) |
| `src/components/*.css` | Bausteine: Knopf, Segment-Schalter, Chip, Badge, Karte und Liste. Nur semantische Tokens, keine festen Farben (der Build prüft das) |
| `src/glass.css` | Flüssigglas für die Tab-Leiste (`.glass`, `.lens`) |
| `tools/build.py` | Erzeugt `dist/tokens.css`, `dist/components.css`, `dist/legacy.css`, `dist/glass.css` und `dist/preview.html`, prüft Kontrast und Namensschema |
| `tools/migrate_names.py` | Benennt veraltete Variablen in einer App auf das semantische Schema um |
| `tests/` | Tests für Generator und Kontrastprüfung |

App-eigene Tokens (zum Beispiel die Farben des Looper-Decks in OpenFret) gehören **nicht** hierher, sondern in die App.

## Bausteine

| Baustein | Klassen | Hinweis |
|---|---|---|
| Knopf | `.btn` mit `.pri` (gefüllt, Hauptaktion), `.ghost`, `.sm`, `.icon`, `.danger`, `.on` | mindestens 44 px hoch, Symbolknöpfe brauchen `aria-label` |
| Segment-Schalter | `.seg` mit `button`, gewählt: `.on` | Spalten passen sich der Zahl der Knöpfe an |
| Chip | `.chip`, gewählt: `.on` | Filterleiste |
| Badge | `.badge` mit `.a`, `.b-r`, `.b-g`, `.b-o`, `.b-t`, `.b-p` | Farben aus `--os-color-category-*` |
| Karte, Liste | `.card`, `.list` mit `li`, `.empty` | Linien zwischen Zeilen, ohne die erste |
| Kopfzeile | `.top` (+ `.compact`), darin `.in`, `h1`, `small` | große Überschrift, wird beim Scrollen (`.scrolled`) zur Glasleiste |
| Tab-Leiste | `.tabs` mit `.in` und `a` (aktiv: `.on`) | schwebend, Spalten passen sich der Zahl der Tabs an |
| Toast | `.toast`, mit Aktion `.has-act` und `.tact` | Farben umgekehrt zum Modus |
| Sheet | `.sheet-bg` mit `.sheet` | Fenster von unten, Animationen heißen `os-sheet-*` |
| Eingabefeld | `.inp` (input, select, textarea) | mindestens 44 px hoch |
| Schalter | `.sw` mit innerem `<i>`, an: `.on` | als `<button role="switch" aria-checked>` |

Die Klassennamen sind die gemeinsame Schnittstelle der Apps. Komponenten benutzen nur semantische Tokens (keine Primitive, keine festen Farben, kein `!important`), das prüft der Build.

## Namensschema

`--os-{kategorie}-{rolle}[-{variante}]`, Präfix `os` gegen Kollisionen mit App-eigenen Variablen. Kategorien: `color`, `glass`, `radius`, `size`, `space`, `font`, `shadow`.

| Stufe | Beispiele | Verwendung |
|---|---|---|
| Primitive (Skala) | `--os-accent-700` (dunkel) bis `--os-accent-200` (hell) | nur in den Tokens selbst, nie in Komponenten oder Apps |
| Semantisch (Rolle) | `--os-color-bg-page`, `--os-color-text-secondary`, `--os-color-accent-fill`, `--os-color-danger` | Komponenten und Apps |
| Maße | `--os-radius-card`, `--os-size-tabbar-height`, `--os-font-mono` | Komponenten und Apps |

Der Build prüft Schema, Verweise und, dass die Akzentskala von dunkel nach hell steigt. `dist/legacy.css` bildet die alten Kurznamen (`--bg`, `--a` …) auf die neuen ab, nur für Apps, die noch nicht umgestellt sind.
`python3 -I tools/migrate_names.py DATEI …` stellt eine App maschinell um.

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
