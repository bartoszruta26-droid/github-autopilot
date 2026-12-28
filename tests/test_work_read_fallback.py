import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from autopilot.work_read_fallback import FILES, read_bundle


class WorkFallback(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(__file__).resolve().parents[1] / 'chatgpt-plugin'
        self.root = copytree(source, Path(tmp.name).resolve() / 'plugin')
        self.version = json.loads((self.root/'plugin.json').read_text())['version']
        self.skill = self.root / 'skills/github-batch-operator'

    def read(self, host='work'):
        return read_bundle(self.root, host=host, version=self.version)

    def test_order_and_policy(self):
        data = self.read()
        self.assertEqual(tuple(data), FILES)
        for text in (data['SKILL.md'], data[FILES[1]],
                     (self.skill.parent/'autopilot-orchestrator/SKILL.md').read_text()):
            for term in ('STALE_CATALOG', 'WORK_FALLBACK', 'Nie sumuj liczników'):
                self.assertIn(term, text)

    def test_other_hosts(self):
        for host in ('chat', 'unknown'):
            with self.assertRaises(ValueError):
                self.read(host)

    def test_mixed_versions(self):
        path = self.root / '.codex-plugin/plugin.json'
        path.write_text(path.read_text().replace(self.version, '0.0.0'))
        with self.assertRaises(ValueError):
            self.read()

    def test_corruption_and_missing(self):
        p = self.skill / FILES[-1]
        p.write_text('changed' + p.read_text())
        with self.assertRaises(ValueError):
            self.read()
        p.unlink()
        with self.assertRaises(FileNotFoundError):
            self.read()

    def test_indirect_file(self):
        p = self.skill / FILES[0]
        other = p.rename(p.with_suffix('.copy'))
        p.symlink_to(other)
        with self.assertRaises(ValueError):
            self.read()
