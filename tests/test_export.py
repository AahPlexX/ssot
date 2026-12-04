"""Exercise model-free export with topic-neutral fixture documents."""

from pathlib import Path
import shutil
import tempfile
import unittest
from zipfile import ZipFile

from ssot_export import export


@unittest.skipUnless(shutil.which('pandoc'), 'requires Pandoc')
class Export(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / 'figures').mkdir()

    def book(self, text):
        (self.root / 'book.md').write_text(text, encoding='utf-8')

    @unittest.skipUnless(shutil.which('rsvg-convert'), 'requires rsvg-convert')
    def test_html_and_epub_embed_figure_and_math(self):
        (self.root / 'figures/f.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><rect width="20" height="20"/></svg>')
        self.book('# Heading\n\n[Jump](#section-0001)\n\n<a id="section-0001"></a>\n\n$x^2$\n\n![Caption](figures/f.svg)\n')
        html = export(self.root, 'html').read_text(encoding='utf-8')
        self.assertIn('id="section-0001"', html)
        self.assertIn('data:image/png;base64,', html)
        self.assertIn('<math', html)
        with ZipFile(export(self.root, 'epub')) as archive:
            self.assertIn('application/epub+zip', archive.read('mimetype').decode())
            self.assertTrue(any(name.endswith('.png') for name in archive.namelist()))

    @unittest.skipUnless(shutil.which('xelatex'), 'requires XeLaTeX')
    def test_pdf(self):
        self.book('# Heading\n\n$x^2$\n')
        self.assertTrue(export(self.root, 'pdf').read_bytes().startswith(b'%PDF-'))

    def test_rejects_nonlocal_images_and_unsupported_math(self):
        cases = [('![Remote](https://example.invalid/f.png)', 'local files'),
                 ('![Out](../f.png)', 'local files'),
                 (r'$\input{secret}$', 'Unsupported formula'),
                 (r'$x^^41$', 'Unsupported formula')]
        for text, message in cases:
            with self.subTest(text=text):
                self.book(text + '\n')
                with self.assertRaisesRegex(ValueError, message):
                    export(self.root, 'html')

    def test_rejects_external_svg_before_renderer(self):
        self.book('![Caption](figures/f.svg)\n')
        (self.root / 'figures/f.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"><style>@import "x";</style></svg>')
        with self.assertRaisesRegex(ValueError, 'Unsupported SVG|unsupported SVG'):
            export(self.root, 'html')
