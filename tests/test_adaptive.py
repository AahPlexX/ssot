import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import ssot


def assistant(model='fixture', cached=2_000, parent=None, **extra):
    return dict(type='assistant', parent_tool_use_id=parent, **extra, message={
        'model': model, 'usage': dict(input_tokens=1_000, output_tokens=1_000,
                                     cache_read_input_tokens=cached, cache_creation_input_tokens=2_000),
    })


def stream(*events, window=20_000, **result):
    report = dict(type='result', subtype='success', **result, modelUsage={
        'fixture': dict(inputTokens=900_000, contextWindow=window),
    })
    return '\n'.join(json.dumps(event) for event in (*events, report, {'type': 'system'}))


class Adaptive(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name).resolve()
        self.root = self.workspace / 'ssot-book'
        self.root.mkdir()
        self.path = self.root / 'state.json'
        self.state = dict(stage='draft', cursor=0, queue=list(range(12)), units_per_turn=3)
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.state), encoding='utf-8')

    def test_peak_uses_individual_main_requests_not_cumulative_or_subagent_usage(self):
        stdout = stream(assistant(cached=12_000), assistant(), assistant(cached=20_000, parent='task'),
                        assistant(model='worker', agent_id='worker'), assistant(cached=20_000, aborted=True))
        self.assertEqual(ssot.adaptive_result(stdout)[1], 80)
        for raw in (stream(), stream(assistant(), window=True), stream(assistant(model='no match'))):
            with self.subTest(raw=raw):
                self.assertIsNone(ssot.adaptive_result(raw)[1])

    def test_sizing_thresholds_light_growth_heavy_shrink_and_queue_limit(self):
        for previous, units in ((None, 1), ((3, 3, None), 1), ((3, 3, 50), 4), ((3, 3, 51), 3),
                                ((4, 4, 75), 2), ((3, 1, 40), 1), ((6, 6, 30), 6)):
            with self.subTest(previous=previous):
                self.assertEqual(ssot.adaptive_units(self.state, previous), units)
        self.assertEqual(ssot.adaptive_units(dict(self.state, cursor=11), (4, 4, 30)), 1)
        self.assertEqual(ssot.adaptive_units(dict(self.state, queue=[]), (4, 4, 30)), 1)

    def test_runner_resizes_resets_at_new_stage_and_preserves_setting(self):
        sequence = iter([(1, 2_000), (2, 2_000), (3, 12_000), (1, None), (1, 2_000), (1, 2_000)])

        def runner(command, **options):
            units, cached = next(sequence)
            self.assertEqual(command[-1], f'/ssot-forge:continue --batch-units {units}')
            self.assertEqual(command[command.index('--output-format') + 1], 'stream-json')
            self.assertIn('--verbose', command)
            self.assertEqual(json.loads(self.path.read_text())['units_per_turn'], 3)
            self.state['cursor'] += units
            if self.state['cursor'] == 8:
                self.state.update(stage='audit', cursor=0, queue=list(range(3)))
            self.save()
            output = stream() if cached is None else stream(assistant(cached=cached))
            return subprocess.CompletedProcess(command, 0, output, '')

        with patch.object(ssot.subprocess, 'run', side_effect=runner) as fake:
            self.assertEqual(ssot.run_headless(self.workspace, 6, 10, adaptive=True), 0)
            self.assertEqual(fake.call_count, 6)
        self.assertEqual(ssot.last_run_event(self.root)['observed_peak_context_percent'], 30)
        self.assertEqual(ssot.last_run_event(self.root)['requested_units'], 1)

    def test_incompatible_modes_and_ignored_limit(self):
        with patch.object(ssot.subprocess, 'run') as fake:
            for option in ('recover_units', 'checkpoints'):
                with self.assertRaisesRegex(ValueError, 'cannot be combined'):
                    ssot.run_headless(self.workspace, 1, 10, adaptive=True, **{option: True})
            fake.assert_not_called()

        def ignores_limit(command, **_):
            self.state['cursor'] = 2
            self.save()
            return subprocess.CompletedProcess(command, 0, stream(assistant()), '')

        with patch.object(ssot.subprocess, 'run', side_effect=ignores_limit):
            with self.assertRaisesRegex(ValueError, 'exceeded the requested'):
                ssot.run_headless(self.workspace, 2, 10, adaptive=True)
        self.assertEqual(ssot.last_run_event(self.root)['outcome'], 'review required')
