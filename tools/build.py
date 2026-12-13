#!/usr/bin/env python3
"""OpenSuite Design: baut dist/tokens.css, dist/glass.css und dist/preview.html aus tokens/*.json und prüft den Kontrast.
Nur Standardbibliothek. Aufruf: python3 -I tools/build.py [--out ORDNER]. Endet mit Fehler, wenn ein Kontrastpaar unter dem Mindestwert liegt."""
import json, os, re, shutil, sys, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
ACC_KEYS = ['a', 'al', 'ald', 'ad', 'adb', 'at', 'atd', 'ar', 'ard']

def decl(name, t):
    if 'light' in t:
        l, d = t['light'], t['dark']
        return f'--{name}:{l}' if l == d else f'--{name}:light-dark({l},{d})'
    return f'--{name}:{t["value"]}'

def build_css(core):
    out = ['/* OpenSuite Design: Tokens. Erzeugt aus tokens/core.json, nicht von Hand ändern. */']
    default = core['default_accent']
    rules = ['color-scheme:light dark'] + [decl(n, t) for n, t in core['tokens'].items()]
    rules += [f'--{k}:{core["accents"][default][k]}' for k in ACC_KEYS]
    out.append(':root{' + ';\n'.join(rules) + '}')
    for name, acc in core['accents'].items():
        if name == default:
            continue
        out.append(f'html[data-accent={name}]{{' + ';'.join(f'--{k}:{acc[k]}' for k in ACC_KEYS) + '}')
    out.append('html[data-theme=light]{color-scheme:light}')
    out.append('html[data-theme=dark]{color-scheme:dark}')
    return '\n'.join(out) + '\n'

# ---------- Vorschauseite ----------
def build_preview(core, rows):
    groups = {}
    for n, t in core['tokens'].items():
        groups.setdefault(t['group'], []).append((n, t))
    def swatch(n, t):
        val = f'{t["light"]} / {t["dark"]}' if 'light' in t else t['value']
        sw = f'<i style="background:var(--{n})"></i>' if t['group'] != 'Maße und Schrift' else ''
        return f'<li>{sw}<b>--{html.escape(n)}</b><span>{html.escape(t["role"])}</span><code>{html.escape(val)}</code></li>'
    sections = ''.join(f'<h3>{html.escape(g)}</h3><ul class="tk">' + ''.join(swatch(n, t) for n, t in items) + '</ul>' for g, items in groups.items())
    accbtn = ''.join(f'<button data-a="{k}" style="background:{v["a"]}" aria-label="{k}" title="{k}"></button>' for k, v in core['accents'].items())
    crow = ''.join(f'<tr class="{s}"><td>{html.escape(l)}</td><td><i style="background:{fg}"></i><i style="background:{bg}"></i></td><td>{r:.2f}</td><td>{m}</td><td>{s}</td></tr>' for _, l, fg, bg, r, m, s in rows if s != 'ok')
    nok = sum(1 for r in rows if r[6] == 'ok')
    return f'''<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenSuite Design</title><link rel="stylesheet" href="./tokens.css"><link rel="stylesheet" href="./glass.css">
<style>body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.4 -apple-system,system-ui,sans-serif}}main{{max-width:960px;margin:0 auto;padding:24px 16px 80px}}
h1{{margin:0 0 4px}}h3{{margin:28px 0 8px}}p{{color:var(--mut)}}.acc{{display:flex;gap:8px;margin:12px 0}}.acc button{{width:36px;height:36px;border-radius:10px;border:2px solid var(--sep);cursor:pointer}}
.pane{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}@media(max-width:700px){{.pane{{grid-template-columns:1fr}}}}
.mode{{background:var(--bg);color:var(--ink);padding:16px;border-radius:var(--r-card);border:1px solid var(--sep)}}.mode h2{{margin:0 0 8px;font-size:15px;color:var(--mut)}}
.tk{{list-style:none;margin:0;padding:0;display:grid;gap:6px}}.tk li{{display:grid;grid-template-columns:36px 90px 1fr;gap:8px;align-items:center;font-size:13px}}.tk i{{width:36px;height:24px;border-radius:6px;border:1px solid var(--sep)}}
.tk code{{grid-column:2/4;color:var(--mut);font-size:11px;word-break:break-all}}.tk span{{color:var(--mut)}}
.card{{background:var(--card);border-radius:var(--r-card);padding:16px;margin:8px 0}}.btn{{border:0;border-radius:var(--r-ctl);min-height:44px;padding:0 16px;font:600 17px/1 inherit;background:var(--card);color:var(--acc);cursor:pointer}}.btn.pri{{background:var(--btn);color:#fff}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td{{padding:4px 8px;border-bottom:1px solid var(--sep)}}td i{{display:inline-block;width:18px;height:18px;border-radius:4px;border:1px solid var(--sep);margin-right:4px;vertical-align:middle}}tr.FEHLER td:last-child{{color:var(--bad);font-weight:700}}tr.bekannt td:last-child{{color:var(--warn);font-weight:700}}</style></head>
<body><main><h1>OpenSuite Design</h1><p>Kern-Tokens, erzeugt aus <code>tokens/core.json</code>. Links hell, rechts dunkel. Akzent wählen:</p><div class="acc">{accbtn}</div>
<div class="pane"><section class="mode" style="color-scheme:light"><h2>Hell</h2>{sections}<div class="card">Karte<br><button class="btn">Knopf</button> <button class="btn pri">Gefüllt</button></div></section>
<section class="mode" style="color-scheme:dark"><h2>Dunkel</h2>{sections}<div class="card">Karte<br><button class="btn">Knopf</button> <button class="btn pri">Gefüllt</button></div></section></div>
<h3>Kontrast ({nok} Paare in Ordnung, Abweichungen unten)</h3><table><tr><td>Paar</td><td>Farben</td><td>Verhältnis</td><td>Soll</td><td>Status</td></tr>{crow}</table></main>
<script>document.querySelectorAll('.acc button').forEach(b=>b.onclick=()=>document.documentElement.dataset.accent=b.dataset.a)</script></body></html>'''

def main(argv):
    out = os.path.join(ROOT, 'dist')
    if '--out' in argv:
        out = argv[argv.index('--out') + 1]
    core, checks = load('core.json'), load('checks.json')
    errors, known, rows = run_checks(core, checks)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'tokens.css'), 'w', encoding='utf-8') as f:
        f.write(build_css(core))
    shutil.copy(os.path.join(ROOT, 'src', 'glass.css'), os.path.join(out, 'glass.css'))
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
