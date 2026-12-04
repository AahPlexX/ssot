"""Check generated files without fetching upstream or calling a model."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]


class Rebuild(unittest.TestCase):
    @unittest.skipUnless(shutil.which('bash'), 'requires Bash')
    def test_all_authored_plugin_files_and_marketplace_match(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = shutil.copyfile(REPO / 'make-ssot-forge.sh', root / 'make-ssot-forge.sh')
            manifest = json.loads((REPO / 'forge/.claude-plugin/plugin.json').read_text(encoding='utf-8'))
            subprocess.run(['bash', script, 'forge'], cwd=root, check=True, capture_output=True,
                           env=dict(os.environ, AUTHOR_NAME=manifest['author']['name'], NO_FIGURES='1'))
            generated = {p.relative_to(root) for p in (root / 'forge').rglob('*') if p.is_file()}
            vendor = REPO / 'forge/skills/diagram-design'
            expected = {p.relative_to(REPO) for p in (REPO / 'forge').rglob('*')
                        if p.is_file() and vendor not in p.parents}
            self.assertEqual(generated, expected)
            for path in sorted(generated | {Path('.claude-plugin/marketplace.json')}):
                with self.subTest(path=path):
                    self.assertEqual((root / path).read_bytes(), (REPO / path).read_bytes())
