import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


CLI = Path(__file__).resolve().parents[1] / 'ssot.py'
spec = importlib.util.spec_from_file_location('ssot', CLI)
ssot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ssot)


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

    def run_cli(self, command, *args):
        return subprocess.run([sys.executable, str(CLI), command, '--book', str(self.book), *args], capture_output=True, text=True)

    def test_chapter_output_and_estimate(self):
        self.put('briefs/0001.md', 'chapter: 1\nfigures:\n  - id: 0001-a\n')
        self.put('briefs/0002.md', 'chapter: 2\nfigures: none\n')
        result = self.run_cli('build', '--chapters')
        self.assertEqual(result.returncode, 0, result.stderr)
        first = (self.book / 'chapter-01.md').read_text()
        second = (self.book / 'chapter-02.md').read_text()
        self.assertIn('figures/f.svg', first)
        self.assertNotIn('section-0002', first)
        self.assertIn('[Earlier](book.md#section-0001)', second)
        estimate = json.loads(self.run_cli('estimate').stdout)
        self.assertEqual((estimate['planned_figures'], estimate['estimated_initial_draft_batches']), (1, 1))

    def test_invalid_chapter_does_not_replace_book(self):
        self.put('book.md', 'existing')
        result = self.run_cli('build', '--chapters')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.book / 'book.md').read_text(), 'existing')

    def test_doctor_does_not_invoke_programs(self):
        result = self.run_cli('doctor')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('No model', json.loads(result.stdout)['note'])

    def test_status_does_not_write(self):
        files_before = {p: p.read_bytes() for p in self.book.rglob('*') if p.is_file()}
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

    def test_build_uses_saved_reading_aids(self):
        self.put('charter.md', '## Scope\nIncluded scope.\n## Book rules\nInternal instructions.\n')
        self.put('index.md', '## Terms\nFigure | 0001 | an illustration\n## Commitments\n0002 | Internal record\n')
        self.put('briefs/0001.md', 'form: reference\n')
        self.put('sections/0002.md', '# B\n\nA figure here.\n')
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.book / 'book.md').read_text(encoding='utf-8')
        self.assertLess(text.index('Included scope.'), text.index('# Contents'))
        self.assertNotIn('Internal instructions.', text)
        self.assertNotIn('Internal record', text)
        self.assertIn('**Figure** — an illustration', text)
        self.assertIn('[0001](#section-0001), [0002](#section-0002)', text)
        self.assertIn('# Quick-reference sections', text)

    def test_quick_reference_does_not_require_index(self):
        self.put('briefs/0001.md', 'form: reference\n')
        self.put('sections/0001.md', '# [A]\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n$$x^2$$\n\nOrdinary prose.\n')
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 0, result.stderr)
        appendix = (self.book / 'book.md').read_text(encoding='utf-8').split('# Quick-reference sections')[1]
        self.assertIn(r'[\[A\]](#section-0001)', appendix)
        self.assertIn('| 1 | 2 |', appendix)
        self.assertIn('$$x^2$$', appendix)
        self.assertNotIn('Ordinary prose.', appendix)

    def test_objective_map_and_version_diff(self):
        (self.book / 'audit').mkdir()
        self.put('audit/objective-map.json', json.dumps({'version':'v1', 'objectives': {'A':{'title':'One','sections':['0001']}, 'C':{'title':'Three'}}}))
        self.put('current.json', json.dumps({'version':'v2', 'objectives': {'A':{'title':'Revised'}, 'B':{'title':'Two'}}}))
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.book / 'book.md').read_text(encoding='utf-8')
        self.assertIn('**A:** One — [0001](#section-0001)', text)
        self.assertIn('**C:** Three — not mapped', text)
        diff = json.loads(self.run_cli('blueprint-diff', '--current', str(self.book / 'current.json')).stdout)
        self.assertEqual((diff['added'], diff['removed']), (['B'], ['C']))
        self.assertEqual(diff['changed']['A']['title']['after'], 'Revised')

    def test_refresh_plan_lists_only_volatile_consumers(self):
        (self.book / 'ledger').mkdir()
        self.put('ledger/D-01.md', 'C-A-001 | x | vol: volatile | status: ok\nC-A-002 | y | vol: stable | status: ok\n')
        self.put('briefs/0001.md', 'claims: C-A-002\n')
        self.put('briefs/0002.md', 'claims: C-A-001, C-A-001\n')
        result = self.run_cli('refresh-plan')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['volatile_claims'], {'C-A-001': {'ledger': 'ledger/D-01.md', 'sections': ['0002']}})

    def test_figure_accessibility_validates_metadata(self):
        self.assertEqual(self.run_cli('figure-a11y').returncode, 1)
        self.put('figures/f.svg', '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title detail"><title id="title">Figure</title><desc id="detail">One item connects to another.</desc></svg>')
        self.assertEqual(self.run_cli('figure-a11y').returncode, 0)
        self.put('figures/f.svg', '<!DOCTYPE svg><svg/>')
        self.assertIn('unsupported XML declaration', self.run_cli('figure-a11y').stderr)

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

    def test_notation_registry_lints_literal_aliases(self):
        self.put('notation.json', '{"concept-key":{"name":{"preferred":"Term A","avoid":["Term B"]}}}')
        self.put('sections/0002.md', '# B\n\nUse Term B.\n')
        self.assertIn('use Term A instead of Term B', self.run_cli('lint').stderr)
        self.put('sections/0002.md', '# B\n\nUse Term A.\n')
        self.assertEqual(self.run_cli('lint').returncode, 0)

    def test_rejects_missing_section_and_escaped_link(self):
        self.put('sections/0002.md', '# B\n\n[out](../../other.md)\n')
        self.assertIn('Path leaves the book folder', self.run_cli('lint').stderr)
        (self.book / 'sections/0002.md').unlink()
        self.assertNotEqual(self.run_cli('build').returncode, 0)

    def test_inventory_and_quality_are_local(self):
        (self.book / 'sources').mkdir()
        (self.book / 'audit').mkdir()
        self.put('sources/input.pdf', 'fixture; inventory does not read it')
        self.put('sources/input.exe', '')
        self.put('audit/metrics.json', '{"coverage":{"covered":2,"total":3}}')
        self.put('open_issues.md', '- figure dropped: 0001-a, export failed\n')
        self.assertEqual(json.loads(self.run_cli('sources').stdout), ['input.pdf'])
        text = self.run_cli('quality').stdout
        self.assertIn('Competencies covered: 2/3 (67%)', text)
        self.assertIn('Practice scenarios passed: not recorded', text)
        self.assertIn('Figures logged as dropped: 1', text)

    def test_headless_requires_opt_in(self):
        self.assertIn('Pass --allow-model-calls', self.run_cli('run').stderr)


class Headless(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.workspace = Path(work.name)
        self.state = self.workspace / 'ssot-book' / 'state.json'
        self.state.parent.mkdir()
        self.save('draft', 0)

    def save(self, stage, cursor):
        self.state.write_text(json.dumps(dict(stage=stage, cursor=cursor, queue=[1, 2])), encoding='utf-8')

    def report(self, **kwargs):
        return subprocess.CompletedProcess([], 0, json.dumps(dict(type='result', subtype='success', **kwargs)), '')

    def test_stops_at_done(self):
        def runner(command, **options):
            self.assertEqual(command[-1], '/ssot-forge:continue')
            self.assertEqual(options['env']['SSOT_AUTO_CONTINUE'], '0')
            self.save('done', 0)
            return self.report()
        with patch.object(ssot.subprocess, 'run', side_effect=runner) as mock:
            self.assertEqual(ssot.run_headless(self.workspace, 3, 10), 0)
            self.assertEqual(mock.call_count, 1)
            self.assertEqual(ssot.run_headless(self.workspace, 3, 10), 0)
            self.assertEqual(mock.call_count, 1)

    def test_stops_on_unchanged_state_and_denial(self):
        for report, message in ((self.report(), 'stalled'), (self.report(permission_denials=[{}]), 'denied')):
            with patch.object(ssot.subprocess, 'run', return_value=report) as mock:
                with self.assertRaisesRegex(ValueError, message):
                    ssot.run_headless(self.workspace, 3, 10, reviewed=True)
                self.assertEqual(mock.call_count, 1)

    def test_requires_review_after_interruption(self):
        root = self.state.parent
        ssot.append_run_event(root, 1, 'started', {'stage': 'draft', 'cursor': 0})
        with patch.object(ssot.subprocess, 'run') as mock:
            with self.assertRaisesRegex(ValueError, 'acknowledge-review'):
                ssot.run_headless(self.workspace, 3, 10)
            mock.assert_not_called()
        self.assertEqual(ssot.last_run_event(root)['outcome'], 'started')

    def test_supplied_sources_only_limits_headless_tools(self):
        self.state.write_text(json.dumps(dict(stage='draft', cursor=0, queue=[1], settings={'offline': True})), encoding='utf-8')

        def runner(command, **_):
            self.assertIn('--restricted', command)
            self.assertIn('--strict-mcp-config', command)
            self.assertEqual(command[command.index('--tools') + 1], 'Read,Glob,Grep,Write,Edit')
            self.save('done', 0)
            return self.report()

        with patch.object(ssot.subprocess, 'run', side_effect=runner):
            self.assertEqual(ssot.run_headless(self.workspace, 1, 10), 0)


class Init(unittest.TestCase):
    def test_allocates_isolated_compatible_workspaces(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp).resolve()
            first = ssot.init_book(parent, 'fixture input', 'book-one', language='en', figures='off')
            second = ssot.init_book(parent, 'fixture input', 'book-one')
            self.assertEqual(first.relative_to(parent).as_posix(), 'ssot-book/book-one')
            self.assertNotEqual(first, second)
            state = json.loads((first / 'ssot-book/state.json').read_text())
            self.assertEqual((state['settings'], state['figures'], state['stage']), ({'language': 'en'}, False, 'charter'))
            self.assertTrue((second / 'ssot-book/sources').is_dir())
            with self.assertRaises(ValueError):
                ssot.init_book(parent, 'fixture input', '../outside')
