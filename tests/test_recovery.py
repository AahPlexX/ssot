import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import ssot
import ssot_recovery as recovery


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name).resolve()
        self.root = self.workspace / 'ssot-book'
        for folder in ('sections', 'checks', 'sources'):
            (self.root / folder).mkdir(parents=True)
        self.state = dict(stage='draft', cursor=0, queue=['0001', '0002'], units_per_turn=3)
        self.put('state.json', json.dumps(self.state))
        self.put('sections/0001.md', 'prior')
        self.put('index.md', 'index before')

    def put(self, path, text):
        (self.root / path).write_text(text, encoding='utf-8')

    def read_state(self):
        return json.loads((self.root / 'state.json').read_bytes())

    def pass_section(self, command, **options):
        state = self.read_state()
        self.assertEqual(state['units_per_turn'], 1)
        number = state['queue'][state['cursor']]
        self.put(f'sections/{number}.md', 'passed ' + number)
        self.put(f'checks/{number}.md', 'pass')
        self.put(f'checks/{number}.passed', state['unit_transaction'])
        state['cursor'] += 1
        self.put('state.json', json.dumps(state))
        return subprocess.CompletedProcess(command, 0, '{"type":"result","subtype":"success"}', '')

    def test_interruption_restores_state_and_generated_files_only(self):
        original = (self.root / 'state.json').read_bytes()

        def interrupt(command, **options):
            self.assertEqual(self.read_state()['units_per_turn'], 1)
            self.put('sections/0001.md', 'half written')
            self.put('checks/0001.md', 'unfinished')
            self.put('sources/user.txt', 'preserve')
            (self.root / 'index.md').unlink()
            self.put('state.json', '{')
            raise subprocess.TimeoutExpired(command, 1)

        with patch.object(ssot.subprocess, 'run', side_effect=interrupt):
            with self.assertRaises(subprocess.TimeoutExpired):
                ssot.run_headless(self.workspace, 1, 1, recover_units=True)
            with self.assertRaisesRegex(ValueError, 'Unfinished unit'):
                ssot.run_headless(self.workspace, 1, 1, reviewed=True)
        self.assertEqual(recovery.recover(self.root), 'restored')
        self.assertEqual((self.root / 'state.json').read_bytes(), original)
        self.assertEqual((self.root / 'sections/0001.md').read_text(), 'prior')
        self.assertEqual((self.root / 'index.md').read_text(), 'index before')
        self.assertEqual((self.root / 'sources/user.txt').read_text(), 'preserve')
        self.assertFalse((self.root / 'checks/0001.md').exists())
        self.assertFalse(recovery.pending(self.root).exists())

    def test_units_reject_marker_loss_and_multi_unit_advance(self):
        for reason in ('marker', 'more than one'):
            token, section = recovery.begin(self.root, self.state)
            after = self.read_state()
            after['cursor'] = 2
            if reason == 'marker':
                del after['unit_transaction']
            with self.assertRaisesRegex(ValueError, reason):
                recovery.finish(self.root, self.state, after, token, section, False)
            self.assertEqual(recovery.recover(self.root), 'restored')

    def test_recovery_does_not_create_git_history_without_opt_in(self):
        with patch.object(ssot.subprocess, 'run', side_effect=self.pass_section):
            self.assertEqual(ssot.run_headless(self.workspace, 1, 5, recover_units=True), 0)
        self.assertFalse((recovery.private(self.root) / 'checkpoints.git').exists())
        self.assertEqual(self.read_state(), dict(self.state, cursor=1))

    def test_checkpoint_mode_refuses_missing_receipt(self):
        token, section = recovery.begin(self.root, self.state)
        self.pass_section([])
        (self.root / 'checks/0001.passed').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing passed-section receipt'):
            recovery.finish(self.root, self.state, self.read_state(), token, section, True)
        self.assertEqual(recovery.recover(self.root), 'restored')
        self.assertEqual(self.read_state(), self.state)

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_commits_two_passed_sections_without_touching_parent_index(self):
        git = subprocess.run
        git(['git', 'init', '-q', str(self.workspace)], check=True)
        self.put('sources/private.txt', 'never checkpoint')
        git(['git', '-C', str(self.workspace), 'add', 'ssot-book/sources/private.txt'], check=True)
        index = self.workspace / '.git/index'
        original = index.read_bytes()

        def runner(command, **options):
            return git(command, **options) if command[0] == 'git' else self.pass_section(command, **options)

        with patch.object(ssot.subprocess, 'run', side_effect=runner):
            self.assertEqual(ssot.run_headless(self.workspace, 2, 5, checkpoints=True), 0)
        store = recovery.private(self.root) / 'checkpoints.git'

        def inspect(*args):
            return subprocess.check_output(['git', '--git-dir', str(store), *args], text=True)

        self.assertEqual(inspect('log', '--format=%s', recovery.REF).splitlines(), ['Pass section 0002', 'Pass section 0001'])
        self.assertEqual(inspect('show', recovery.REF + '^:sections/0001.md'), 'passed 0001')
        self.assertNotIn('sources/', inspect('ls-tree', '-r', '--name-only', recovery.REF))
        self.assertEqual(original, index.read_bytes())
        self.assertEqual(self.read_state(), dict(self.state, cursor=2))

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_commit_point_survives_interrupted_cleanup(self):
        token, section = recovery.begin(self.root, self.state)
        self.pass_section([])
        with patch.object(recovery, 'retire', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                recovery.finish(self.root, self.state, self.read_state(), token, section, True)
        self.assertEqual(recovery.recover(self.root), 'finalized')
        self.assertEqual(self.read_state(), dict(self.state, cursor=1))
