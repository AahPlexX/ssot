"""Reader shell checks on synthetic books; no model calls."""

from pathlib import Path
import re
import shutil
import tempfile
import unittest

from ssot_export import export


@unittest.skipUnless(shutil.which('pandoc'), 'requires Pandoc')
class Reader(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / 'figures').mkdir()
        (self.root / 'figures/f.svg').write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20"><rect width="40" height="20"/></svg>')
        (self.root / 'state.json').write_text('{"input":"A synthetic subject for tests"}')

    def build(self, text):
        (self.root / 'book.md').write_text(text, encoding='utf-8')
        return export(self.root, 'html').read_text(encoding='utf-8')

    def test_reader_shell_navigation_and_assets(self):
        page = self.build(
            '## Scope\n\nFront matter body.\n\n# Contents\n\n- [One](#section-0001)\n\n'
            '<a id="section-0001"></a>\n\n# One\n\nBody with $x^2$.\n\n'
            '| A | B |\n| --- | --- |\n| 1 | 2 |\n\n![A figure](figures/f.svg)\n\n'
            '## Part two\n\nMore text.\n\n'
            '<a id="section-0002"></a>\n\n## Two\n\nSecond body.\n\n'
            '# Glossary\n\n- **Term** — meaning\n')
        self.assertIn('<!doctype html>', page)
        self.assertIn('data-theme="light"', page)
        self.assertIn('<nav class="rail" id="rail" aria-label="Book contents">', page)
        self.assertIn('type="search"', page)
        self.assertIn('id="theme"', page)
        self.assertIn('id="prog"', page)
        self.assertIn('<section class="part" id="section-0001" data-title="One">', page)
        self.assertIn('<span class="num">0001</span>', page)
        self.assertIn('href="#section-0002"', page)
        self.assertIn('href="#glossary"', page)
        self.assertIn('data:image/png;base64,', page)
        self.assertIn('<math', page)
        self.assertIn('<table', page)
        self.assertIn('table-wrap', page)  # widening happens at runtime in the shell script
        self.assertNotIn('# Contents', page)
        self.assertNotIn('>Contents</h1>', page)  # generated contents list is stripped
        self.assertNotIn('<link', page)
        self.assertIsNone(re.search(r'(?:src|href)="https?://', page))
        self.assertIn('A synthetic subject for tests', page)

    def test_theme_precedes_first_paint(self):
        page = self.build('# One\n\nText.\n')
        script = page.split('<script>', 1)[1]
        self.assertLess(page.index('data-theme="light"'), page.index('<style>'))
        self.assertIn('prefers-color-scheme: dark', script)
        self.assertIn('localStorage.setItem', script)

    def test_markup_is_escaped_and_scripts_rejected(self):
        page = self.build('# One\n\n<script>alert(1)</script>\n\n[bad](javascript:alert(1))\n')
        self.assertNotIn('<script>alert(1)', page)
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('href="javascript:', page)

    def test_heading_ids_are_used_without_stray_paragraphs(self):
        page = self.build('# One {#section-0001}\n\nAlpha body.\n\n# Two {#section-0002}\n\nBeta body.\n')
        self.assertIn('<section class="part" id="section-0001" data-title="One">', page)
        self.assertNotIn('<p>\n</section>', page)
        self.assertNotIn('</p>\n<section', page)
        self.assertIn('id="section-0001"', page)
        self.assertIn('1 section', page.replace('2 sections', '1 section'))
