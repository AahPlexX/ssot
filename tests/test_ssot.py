from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / 'ssot.py'


class LocalTools(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.book = Path(work.name) / 'book with spaces'
        for name in ('sections', 'briefs', 'figures'):
            (self.book / name).mkdir(parents=True, exist_ok=True)
        self.put('state.json', '{"stage":"done","cursor":0}')
        self.put('manifest.md', '# Paths\nsections/0001.md\nsections/0002.md\n')
        self.put('briefs/0001.md', '')
        self.put('briefs/0002.md', '')
        self.put('sections/0001.md', '# [A]\n\n![Figure](figures/f.svg)\n')
        self.put('sections/0002.md', '# B\n\n[Earlier](0001.md)\n')
        self.put('figures/f.svg', '<svg/>')

    def put(self, path, text):
        (self.book / path).write_text(text, encoding='utf-8')

    def run_cli(self, command):
        return subprocess.run([sys.executable, str(CLI), command, '--book', str(self.book)], capture_output=True, text=True)

    def test_status_does_not_write(self):
        files_before = {p: p.read_bytes() for p in self.book.rglob('*') if p.is_file()}
        import json
        result = self.run_cli('status')
        self.assertEqual(result.returncode, 0, result.stderr)
        state = json.loads(result.stdout)
        self.assertEqual((state['stage'], state['planned_sections'], state['manifest_sections'], state['svg_files']), ('done', 2, 2, 1))
        self.assertEqual(files_before, {p: p.read_bytes() for p in self.book.rglob('*') if p.is_file()})

    def test_build_preserves_figures_and_cross_links(self):
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.book / 'book.md').read_text(encoding='utf-8')
        self.assertIn(r'[\[A\]](#section-0001)', text)
        self.assertIn('[Earlier](#section-0001)', text)
        self.assertIn('![Figure](figures/f.svg)', text)
        self.assertIn('<a id="section-0002"></a>', text)

    def test_missing_asset_does_not_overwrite_book(self):
        self.put('book.md', 'Previously assembled')
        (self.book / 'figures/f.svg').unlink()
        result = self.run_cli('build')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('missing local target: figures/f.svg', result.stderr)
        self.assertEqual((self.book / 'book.md').read_text(), 'Previously assembled')

    def test_rejects_escape_duplicate_and_out_of_order(self):
        for content in ('../other.md', 'sections/0001.md\nsections/0001.md', 'sections/0002.md\nsections/0001.md'):
            with self.subTest(content=content):
                self.put('manifest.md', content)
                self.assertNotEqual(self.run_cli('build').returncode, 0)

    def test_custom_bans_and_fenced_examples(self):
        self.put('style-bans.txt', '# comment\nforbidden phrase\n')
        self.put('sections/0002.md', '# B\n\n```\nFORBIDDEN PHRASE [example](bogus.md)\n```\n')
        self.assertEqual(self.run_cli('lint').returncode, 0)
        self.put('sections/0002.md', '# B\n\nFORBIDDEN PHRASE\n')
        result = self.run_cli('lint')
        self.assertEqual(result.returncode, 1)
        self.assertIn('0002.md:3: banned phrase: forbidden phrase', result.stderr)

    def test_rejects_missing_section_and_escaped_link(self):
        self.put('sections/0002.md', '# B\n\n[out](../../other.md)\n')
        self.assertIn('Path leaves the book folder', self.run_cli('lint').stderr)
        (self.book / 'sections/0002.md').unlink()
        self.assertNotEqual(self.run_cli('build').returncode, 0)
