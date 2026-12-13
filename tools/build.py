#!/usr/bin/env python3
"""OpenSuite Design: baut dist/tokens.css, dist/legacy.css, dist/glass.css und dist/preview.html aus tokens/*.json, prüft Kontrast und Namensschema.
Nur Standardbibliothek. Aufruf: python3 -I tools/build.py [--out ORDNER]. Endet mit Fehler, wenn ein Kontrastpaar unter dem Mindestwert liegt."""
import json, os, re, shutil, sys, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME_RX = re.compile(r'^(color|glass|radius|size|space|font|shadow)(-[a-z0-9]+)+$')  # --os-{kategorie}-{rolle}[-{variante}]
ACC_RX = re.compile(r'^accent-\d{3}(-rgb)?$')  # Primitive: nur in tokens/core.json und deren Ableitungen, nie in Komponenten

def load(name):
    with open(os.path.join(ROOT, 'tokens', name), encoding='utf-8') as f:
        return json.load(f)

# ---------- Kontrast (WCAG 2.1) ----------
def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

def luminance(hexcolor):
    h = hexcolor.lstrip('#')
    if len(h) == 3:
        h = ''.join(ch * 2 for ch in h)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)

def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def resolve(ref, tokens, accent):
    if ref.startswith('accent:'):
        return accent[ref.split(':', 1)[1]]
    if ref.startswith('token:'):
        _, name, mode = ref.split(':')
        t = tokens[name]
        v = t['light' if mode == 'light' else 'dark'] if 'light' in t else t['value']
        if not re.fullmatch(r'#[0-9a-fA-F]{3,6}', v):
            raise ValueError(f'{ref}: kein deckender Farbwert ({v})')
        return v
    return ref

def run_checks(core, checks):
    """Gibt (Fehler, bekannte Abweichungen, Zeilen) zurück."""
    errors, known, rows = [], [], []
    for c in checks['checks']:
        needs_accent = 'accent:' in c['fg'] or 'accent:' in c['bg']
        for name, acc in (core['accents'].items() if needs_accent else [(None, None)]):
            fg = resolve(c['fg'], core['tokens'], acc)
            bg = resolve(c['bg'], core['tokens'], acc)
            r = contrast(fg, bg)
            label = c['label'] + (f' [{name}]' if name else '')
            ok = r >= c['min']
            status = 'ok'
            if not ok:
                kn = c.get('known')
                if kn and r >= kn['floor']:
                    status = 'bekannt'; known.append((label, r, c['min'], kn['reason']))
                else:
                    status = 'FEHLER'; errors.append((label, r, c['min']))
            rows.append((c['id'], label, fg, bg, r, c['min'], status))
    return errors, known, rows

# ---------- CSS ----------
ACC_KEYS = ['700', '600', '500', '400', '300', '200', '600-rgb', '400-rgb']

PREFIX = 'os'

def decl(name, t):
    if 'light' in t:
        l, d = t['light'], t['dark']
        return f'--{PREFIX}-{name}:{l}' if l == d else f'--{PREFIX}-{name}:light-dark({l},{d})'
    return f'--{PREFIX}-{name}:{t["value"]}'

def build_css(core):
    out = ['/* OpenSuite Design: Tokens. Erzeugt aus tokens/core.json, nicht von Hand ändern. */']
    default = core['default_accent']
    rules = ['color-scheme:light dark'] + [decl(n, t) for n, t in core['tokens'].items()]
    rules += [f'--{PREFIX}-accent-{k}:{core["accents"][default][k]}' for k in ACC_KEYS]
    out.append(':root{' + ';\n'.join(rules) + '}')
    for name, acc in core['accents'].items():
        if name == default:
            continue
        out.append(f'html[data-accent={name}]{{' + ';'.join(f'--{PREFIX}-accent-{k}:{acc[k]}' for k in ACC_KEYS) + '}')
    out.append('html[data-theme=light]{color-scheme:light}')
    out.append('html[data-theme=dark]{color-scheme:dark}')
    return '\n'.join(out) + '\n'



# ---------- Komponenten ----------
COMPONENT_ORDER = ['button', 'segmented', 'chip', 'badge', 'card', 'header', 'tabbar', 'toast', 'sheet', 'input', 'switch']

def component_files():
    d = os.path.join(ROOT, 'src', 'components')
    names = sorted(f[:-4] for f in os.listdir(d) if f.endswith('.css'))
    ordered = [n for n in COMPONENT_ORDER if n in names] + [n for n in names if n not in COMPONENT_ORDER]
    return [(n, os.path.join(d, n + '.css')) for n in ordered]

def lint_components(known_names):
    """Komponenten benutzen nur semantische Tokens: keine festen Farben, keine Primitive (--os-accent-NNN), keine Variablen ohne Präfix, kein !important."""
    errs = []
    for n, p in component_files():
        with open(p, encoding='utf-8') as f:
            t = re.sub(r'/\*.*?\*/', '', f.read(), flags=re.S)
        if re.search(r'#[0-9a-fA-F]{3,8}\b', t): errs.append(f'{n}.css: feste Farbe (#…), stattdessen ein Token')
        if re.search(r'\b(rgb|rgba|hsl|hsla|oklch)\(', t): errs.append(f'{n}.css: feste Farbe (rgb/hsl/oklch), stattdessen ein Token')
        if re.search(r'var\(--' + PREFIX + r'-accent-\d', t): errs.append(f'{n}.css: Primitive (--os-accent-NNN) sind für Komponenten verboten')
        for v in re.findall(r'var\(--([a-z0-9-]+)', t):
            if not v.startswith(PREFIX + '-'): errs.append(f'{n}.css: Variable ohne Präfix --{v}')
            elif v[len(PREFIX) + 1:] not in known_names: errs.append(f'{n}.css: unbekanntes Token --{v}')
        if '!important' in t: errs.append(f'{n}.css: !important')
    return errs

def build_components():
    parts = ['/* OpenSuite Design: Bausteine. Erzeugt aus src/components/*.css, nicht von Hand ändern. */']
    for n, p in component_files():
        with open(p, encoding='utf-8') as f:
            parts.append(f'/* ===== {n} ===== */\n' + f.read().rstrip())
    return '\n'.join(parts) + '\n'

DEMO = '''<h2>Bausteine</h2>
<div class="demo"><h4>Knopf</h4><p class="row"><button class="btn">Standard</button><button class="btn pri">Gefüllt</button><button class="btn ghost">Ghost</button><button class="btn sm">Klein</button><button class="btn danger">Löschen</button><button class="btn on">Ein</button><button class="btn" disabled>Aus</button><button class="btn icon" aria-label="Plus">+</button></p>
<h4>Segment</h4><p><span class="seg"><button class="on">Eins</button><button>Zwei</button><button>Drei</button></span></p>
<h4>Chip</h4><p class="row"><button class="chip on">Alle</button><button class="chip">Favoriten</button><button class="chip">Eigene</button></p>
<h4>Badge</h4><p>Titel<span class="badge">Grau</span><span class="badge a">Blau</span><span class="badge b-g">Grün</span><span class="badge b-o">Orange</span><span class="badge b-r">Rot</span><span class="badge b-t">Türkis</span><span class="badge b-p">Violett</span></p>
<h4>Karte und Liste</h4><div class="card"><ul class="list"><li style="padding:12px 16px">Erste Zeile</li><li style="padding:12px 16px">Zweite Zeile</li></ul></div><div class="card" style="margin-top:8px"><div class="empty">Noch nichts da</div></div>
<h4>Kopfzeile</h4><header class="top compact" style="position:static"><div class="in"><button class="btn ghost">Zurück</button><h1>Titel<small>Untertitel</small></h1><button class="btn pri">Fertig</button></div></header>
<h4>Tab-Leiste</h4><nav class="tabs glass" style="position:static;transform:none;width:100%"><div class="in" style="grid-template-columns:none"><a class="on">Songs</a><a>Akkorde</a><a>Stimmen</a></div></nav>
<h4>Eingabefeld</h4><p><input class="inp" placeholder="Suchen"></p><p style="margin-top:8px"><select class="inp"><option>Auswahl</option></select></p>
<h4>Schalter</h4><p class="row"><button class="sw on" role="switch" aria-checked="true"><i></i></button><button class="sw" role="switch" aria-checked="false"><i></i></button></p>
<h4>Toast</h4><p><span class="toast has-act" style="position:static;transform:none">Gespeichert<button class="tact">Rückgängig</button></span></p>
<h4>Sheet</h4><div class="sheet-bg" style="position:relative;height:150px;animation:none;border-radius:var(--os-radius-card);overflow:hidden"><div class="sheet" style="animation:none"><h3>Titel</h3><div class="card"><div class="empty">Inhalt</div></div></div></div></div>'''

# ---------- Namensschema und Verweise ----------
def lint(core, legacy):
    """Prüft Namensschema, Verweise und die Akzent-Skala. Gibt eine Liste von Fehlertexten zurück."""
    errs = []
    names = set(core['tokens'])
    prims = {f'accent-{k}' for k in ACC_KEYS}
    for n, t in core['tokens'].items():
        if not NAME_RX.match(n):
            errs.append(f'Name "{n}" passt nicht zum Schema {NAME_RX.pattern}')
        vals = [t[k] for k in ('light', 'dark', 'value') if k in t]
        for v in vals:
            for ref in re.findall(r'var\(--' + PREFIX + r'-([a-z0-9-]+)\)', v):
                if ref not in names and ref not in prims:
                    errs.append(f'{n}: Verweis auf unbekanntes Token "{ref}"')
            for raw in re.findall(r'var\(--([a-z0-9-]+)\)', v):
                if not raw.startswith(PREFIX + '-') and raw not in ('os',):
                    errs.append(f'{n}: Verweis ohne Präfix "--{raw}"')
    for n, acc in core['accents'].items():
        if sorted(acc) != sorted(ACC_KEYS):
            errs.append(f'Akzent {n}: Schlüssel {sorted(acc)} statt {sorted(ACC_KEYS)}')
            continue
        order = ['700', '600', '500', '400', '300', '200']
        lums = [luminance(acc[k]) for k in order]
        if not all(lums[i] < lums[i + 1] for i in range(len(lums) - 1)):
            errs.append(f'Akzent {n}: Skala 700 bis 200 steigt nicht von dunkel nach hell')
    for old, new in legacy['map'].items():
        if new not in names and new not in prims:
            errs.append(f'legacy: "{old}" zeigt auf unbekanntes Token "{new}"')
    return errs

def build_legacy(legacy):
    body = ';'.join(f'--{old}:var(--{PREFIX}-{new})' for old, new in legacy['map'].items())
    return ('/* OpenSuite Design: VERALTETE Namen als Alias auf die neuen. Nur für Apps, die noch nicht umgestellt sind\n'
            '   (tools/migrate_names.py stellt um). Wird entfernt, sobald keine App sie mehr braucht. */\n:root{' + body + '}\n')

# ---------- Vorschauseite ----------
def build_preview(core, rows):
    groups = {}
    for n, t in core['tokens'].items():
        groups.setdefault(t['group'], []).append((n, t))
    def swatch(n, t):
        val = f'{t["light"]} / {t["dark"]}' if 'light' in t else t['value']
        sw = f'<i style="background:var(--{PREFIX}-{n})"></i>' if t['group'] not in ('Maße und Schrift',) else ''
        return f'<li>{sw}<b>--{PREFIX}-{html.escape(n)}</b><span>{html.escape(t["role"])}</span><code>{html.escape(val)}</code></li>'
    sections = ''.join(f'<h3>{html.escape(g)}</h3><ul class="tk">' + ''.join(swatch(n, t) for n, t in items) + '</ul>' for g, items in groups.items())
    accbtn = ''.join(f'<button data-a="{k}" style="background:{v["600"]}" aria-label="{k}" title="{k}"></button>' for k, v in core['accents'].items())
    crow = ''.join(f'<tr class="{s}"><td>{html.escape(l)}</td><td><i style="background:{fg}"></i><i style="background:{bg}"></i></td><td>{r:.2f}</td><td>{m}</td><td>{s}</td></tr>' for _, l, fg, bg, r, m, s in rows if s != 'ok')
    nok = sum(1 for r in rows if r[6] == 'ok')
    return f'''<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenSuite Design</title><link rel="stylesheet" href="./tokens.css"><link rel="stylesheet" href="./glass.css"><link rel="stylesheet" href="./components.css">
<style>*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:var(--os-color-bg-page);color:var(--os-color-text-primary);font:16px/1.4 -apple-system,system-ui,sans-serif}}main{{max-width:960px;margin:0 auto;padding:24px 16px 80px}}
h1{{margin:0 0 4px}}h3{{margin:28px 0 8px}}p{{color:var(--os-color-text-secondary)}}.acc{{display:flex;gap:8px;margin:12px 0}}.acc button{{width:36px;height:36px;border-radius:10px;border:2px solid var(--os-color-separator);cursor:pointer}}
.pane{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}@media(max-width:700px){{.pane{{grid-template-columns:1fr}}}}
.mode{{background:var(--os-color-bg-page);color:var(--os-color-text-primary);padding:16px;border-radius:var(--os-radius-card);border:1px solid var(--os-color-separator)}}.mode h2{{margin:0 0 8px;font-size:15px;color:var(--os-color-text-secondary)}}
.tk{{list-style:none;margin:0;padding:0;display:grid;gap:6px}}.tk li{{display:grid;grid-template-columns:36px 90px 1fr;gap:8px;align-items:center;font-size:13px}}.tk i{{width:36px;height:24px;border-radius:6px;border:1px solid var(--os-color-separator)}}
.tk code{{grid-column:2/4;color:var(--os-color-text-secondary);font-size:11px;word-break:break-all}}.tk span{{color:var(--os-color-text-secondary)}}
.demo h4{{margin:14px 0 6px;font-size:13px;color:var(--os-color-text-secondary)}}.demo .row{{display:flex;flex-wrap:wrap;gap:8px;align-items:center}}.demo p{{margin:0}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td{{padding:4px 8px;border-bottom:1px solid var(--os-color-separator)}}td i{{display:inline-block;width:18px;height:18px;border-radius:4px;border:1px solid var(--os-color-separator);margin-right:4px;vertical-align:middle}}tr.FEHLER td:last-child{{color:var(--os-color-danger);font-weight:700}}tr.bekannt td:last-child{{color:var(--os-color-warning);font-weight:700}}</style></head>
<body><main><h1>OpenSuite Design</h1><p>Kern-Tokens, erzeugt aus <code>tokens/core.json</code>. Links hell, rechts dunkel. Akzent wählen:</p><div class="acc">{accbtn}</div>
<div class="pane"><section class="mode" style="color-scheme:light"><h2>Hell</h2>{sections}{DEMO}</section>
<section class="mode" style="color-scheme:dark"><h2>Dunkel</h2>{sections}{DEMO}</section></div>
<h3>Kontrast ({nok} Paare in Ordnung, Abweichungen unten)</h3><table><tr><td>Paar</td><td>Farben</td><td>Verhältnis</td><td>Soll</td><td>Status</td></tr>{crow}</table></main>
<script>document.querySelectorAll('.acc button').forEach(b=>b.onclick=()=>document.documentElement.dataset.accent=b.dataset.a)</script></body></html>'''

def main(argv):
    out = os.path.join(ROOT, 'dist')
    if '--out' in argv:
        out = argv[argv.index('--out') + 1]
    core, checks, legacy = load('core.json'), load('checks.json'), load('legacy.json')
    bad = lint(core, legacy) + lint_components(set(core['tokens']))
    for e in bad:
        print('  SCHEMA   ' + e, file=sys.stderr)
    if bad:
        print(f'{len(bad)} Schemafehler. Build abgebrochen.', file=sys.stderr)
        return 1
    errors, known, rows = run_checks(core, checks)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'tokens.css'), 'w', encoding='utf-8') as f:
        f.write(build_css(core))
    shutil.copy(os.path.join(ROOT, 'src', 'glass.css'), os.path.join(out, 'glass.css'))
    with open(os.path.join(out, 'components.css'), 'w', encoding='utf-8') as f:
        f.write(build_components())
    with open(os.path.join(out, 'legacy.css'), 'w', encoding='utf-8') as f:
        f.write(build_legacy(legacy))
    with open(os.path.join(out, 'preview.html'), 'w', encoding='utf-8') as f:
        f.write(build_preview(core, rows))
    print(f'Tokens: {len(core["tokens"])}, Akzente: {len(core["accents"])}, Kontrastprüfungen: {len(rows)}')
    for label, r, m, why in known:
        print(f'  bekannt  {r:.2f} < {m}  {label}')
    if known:
        print(f'  Grund: {known[0][3]}')
    for label, r, m in errors:
        print(f'  FEHLER   {r:.2f} < {m}  {label}', file=sys.stderr)
    if errors:
        print(f'{len(errors)} Kontrastfehler. Build abgebrochen.', file=sys.stderr)
        return 1
    print(f'Gebaut nach {out}')
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
