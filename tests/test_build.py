import json, os, re, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import build, migrate_names

class Kontrast(unittest.TestCase):
    def test_schwarz_weiss(self):
        self.assertAlmostEqual(build.contrast('#000000', '#ffffff'), 21.0, places=1)
    def test_gleiche_farbe(self):
        self.assertAlmostEqual(build.contrast('#336699', '#336699'), 1.0, places=3)
    def test_kurzform(self):
        self.assertAlmostEqual(build.contrast('#fff', '#000'), 21.0, places=1)

class Tokens(unittest.TestCase):
    def setUp(self):
        self.core, self.checks = build.load('core.json'), build.load('checks.json')
    def test_alle_tokens_haben_rolle_und_gruppe(self):
        for n, t in self.core['tokens'].items():
            self.assertTrue(t.get('role') and t.get('group'), n)
    def test_alle_akzente_haben_alle_schluessel(self):
        for n, a in self.core['accents'].items():
            self.assertEqual(sorted(a), sorted(build.ACC_KEYS), n)
    def test_standardakzent_existiert(self):
        self.assertIn(self.core['default_accent'], self.core['accents'])
    def test_pruefungen_ohne_fehler(self):
        errors, _, rows = build.run_checks(self.core, self.checks)
        self.assertEqual(errors, [])
        self.assertGreater(len(rows), 40)
    def test_neuer_schlechter_akzent_bricht_ab(self):
        self.core['accents']['grell'] = dict(self.core['accents']['indigo'], **{'600': '#ffff00'})
        errors, _, _ = build.run_checks(self.core, self.checks)
        self.assertTrue(any('grell' in e[0] for e in errors))

class Ausgabe(unittest.TestCase):
    def test_css_enthaelt_alle_tokens_und_akzente(self):
        core = build.load('core.json'); css = build.build_css(core)
        for n in core['tokens']:
            self.assertIn(f'--os-{n}:', css, n)
        for n in core['accents']:
            if n != core['default_accent']:
                self.assertIn(f'html[data-accent={n}]', css)
        self.assertIn('light-dark(', css)
    def test_klammern_ausgeglichen(self):
        css = build.build_css(build.load('core.json'))
        self.assertEqual(css.count('{'), css.count('}'))
        self.assertEqual(css.count('('), css.count(')'))
    def test_build_laeuft_und_schreibt_dateien(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'build.py'), '--out', d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for f in ('tokens.css', 'glass.css', 'preview.html'):
                self.assertTrue(os.path.getsize(os.path.join(d, f)) > 100, f)

class Schema(unittest.TestCase):
    def setUp(self):
        self.core, self.legacy = build.load('core.json'), build.load('legacy.json')
    def test_schema_ohne_fehler(self):
        self.assertEqual(build.lint(self.core, self.legacy), [])
    def test_schlechter_name_wird_erkannt(self):
        self.core['tokens']['bg'] = dict(self.core['tokens']['color-bg-page'])
        self.assertTrue(any('"bg"' in e for e in build.lint(self.core, self.legacy)))
    def test_unbekannter_verweis_wird_erkannt(self):
        self.core['tokens']['color-accent-fill']['dark'] = 'var(--os-gibt-es-nicht)'
        self.assertTrue(any('gibt-es-nicht' in e for e in build.lint(self.core, self.legacy)))
    def test_verweis_ohne_praefix_wird_erkannt(self):
        self.core['tokens']['color-accent-fill']['dark'] = 'var(--a)'
        self.assertTrue(any('ohne Präfix' in e for e in build.lint(self.core, self.legacy)))
    def test_skala_muss_aufsteigen(self):
        a = self.core['accents']['indigo']; a['700'], a['200'] = a['200'], a['700']
        self.assertTrue(any('Skala' in e for e in build.lint(self.core, self.legacy)))
    def test_legacy_zeigt_auf_vorhandene_tokens(self):
        self.legacy['map']['xx'] = 'color-gibt-es-nicht'
        self.assertTrue(any('xx' in e for e in build.lint(self.core, self.legacy)))
    def test_alle_ausgegebenen_namen_haben_praefix(self):
        for name in __import__('re').findall(r'(?m)^\s*--([a-z0-9-]+):', build.build_css(self.core)):
            self.assertTrue(name.startswith('os-'), name)

class Migration(unittest.TestCase):
    def test_exakte_namen_kein_teilstring(self):
        t, n = migrate_names.migrate_text('a{color:var(--a);margin:var(--ar);--ad:1}')
        self.assertIn('var(--os-accent-600)', t); self.assertIn('var(--os-accent-600-rgb)', t); self.assertIn('--os-accent-400:1', t)
        self.assertEqual(n, 3)
    def test_fremde_variablen_bleiben(self):
        t, n = migrate_names.migrate_text('a{color:var(--pk);width:var(--card-x)}')
        self.assertEqual(n, 0); self.assertEqual(t, 'a{color:var(--pk);width:var(--card-x)}')
    def test_zweimal_anwenden_aendert_nichts(self):
        t, _ = migrate_names.migrate_text('a{color:var(--bg)}')
        t2, n2 = migrate_names.migrate_text(t)
        self.assertEqual((t, 0), (t2, n2))

class Komponenten(unittest.TestCase):
    def setUp(self):
        self.core = build.load('core.json')
        self.tmp = tempfile.mkdtemp()
        self.orig = build.component_files
    def tearDown(self):
        build.component_files = self.orig
    def _mit(self, css):
        p = os.path.join(self.tmp, 'test.css'); open(p, 'w', encoding='utf-8').write(css)
        build.component_files = lambda: [('test', p)]
        return build.lint_components(set(self.core['tokens']))
    def test_echte_komponenten_sind_sauber(self):
        self.assertEqual(build.lint_components(set(self.core['tokens'])), [])
    def test_feste_farbe_wird_erkannt(self):
        self.assertTrue(any('feste Farbe' in e for e in self._mit('.x{color:#fff}')))
        self.assertTrue(any('feste Farbe' in e for e in self._mit('.x{background:rgba(0,0,0,.1)}')))
    def test_primitive_sind_verboten(self):
        self.assertTrue(any('Primitive' in e for e in self._mit('.x{color:var(--os-accent-600)}')))
    def test_variable_ohne_praefix_und_unbekannte(self):
        self.assertTrue(any('ohne Präfix' in e for e in self._mit('.x{color:var(--bg)}')))
        self.assertTrue(any('unbekanntes Token' in e for e in self._mit('.x{color:var(--os-color-gibt-es-nicht)}')))
    def test_important_verboten(self):
        self.assertTrue(any('important' in e for e in self._mit('.x{color:red!important}')))
    def test_kommentare_werden_ignoriert(self):
        self.assertEqual(self._mit('/* #fff rgba(0,0,0,1) */ .x{color:var(--os-color-text-primary)}'), [])
    def test_ausgabe_enthaelt_alle_bausteine(self):
        css = build.build_components()
        for sel in ('.btn{', '.seg{', '.chip{', '.badge{', '.card{', '.list{', '.empty{', '.top{', '.tabs{', '.toast{', '.sheet{', '.inp{', '.sw{'):
            self.assertIn(sel, css)
        self.assertEqual(css.count('{'), css.count('}'))

if __name__ == '__main__':
    unittest.main()
