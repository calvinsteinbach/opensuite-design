#!/usr/bin/env python3
"""Benennt veraltete Variablennamen (--bg, --a, --gs1 …) in Dateien auf das semantische Schema um (--os-color-bg-page …).
Aufruf: python3 -I tools/migrate_names.py DATEI [DATEI …]    (schreibt die Dateien um und nennt die Zahl der Ersetzungen)
Ersetzt nur exakte Namen aus tokens/legacy.json, nie Teilstrings (--a trifft nicht --ar)."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_map():
    with open(os.path.join(ROOT, 'tokens', 'legacy.json'), encoding='utf-8') as f:
        d = json.load(f)
    return d['prefix'], d['map']

def migrate_text(text, prefix=None, mapping=None):
    if mapping is None:
        prefix, mapping = load_map()
    names = sorted(mapping, key=len, reverse=True)
    rx = re.compile(r'(?<![\w-])--(' + '|'.join(re.escape(n) for n in names) + r')(?![\w-])')
    return rx.subn(lambda m: f'--{prefix}-{mapping[m.group(1)]}', text)

def main(files):
    total = 0
    for p in files:
        with open(p, encoding='utf-8') as f:
            t = f.read()
        t2, n = migrate_text(t)
        if n:
            with open(p, 'w', encoding='utf-8') as f:
                f.write(t2)
        print(f'{p}: {n} Ersetzungen'); total += n
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]) if len(sys.argv) > 1 else print(__doc__) or 1)
