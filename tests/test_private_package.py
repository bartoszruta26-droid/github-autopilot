"""Private package is exact, deterministic and separate from the public draft."""
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from publication.prepare_private import prepare_private

class PrivatePackageTests(unittest.TestCase):
    def fixture(self,root):
        source=root/"source"
        (source/".codex-plugin").mkdir(parents=True)
        (source/"skills/example").mkdir(parents=True)
        interface={"displayName":"Example","defaultPrompt":["Keep this"]}
        (source/"plugin.json").write_text(json.dumps({"name":"example","version":"0.38.0","extensions":{"com.openai":{"interface":interface}}}),encoding="utf-8")
        (source/".codex-plugin/plugin.json").write_text(json.dumps({"name":"example","version":"0.38.0","interface":interface}),encoding="utf-8")
        (source/"skills/example/SKILL.md").write_text("exact contents\n",encoding="utf-8")
        return source
    def test_exact_deterministic_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=self.fixture(root)
            a=root/"a.zip"; b=root/"b.zip"
            info=prepare_private(source,a)
            prepare_private(source,b)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            self.assertEqual(info["files"],3)
            with zipfile.ZipFile(a) as z:
                self.assertIsNone(z.testzip())
                for name in z.namelist():
                    self.assertEqual(z.read(name),(source/name).read_bytes())
    def test_manifest_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=self.fixture(root)
            (source/".codex-plugin/plugin.json").write_text("{}")
            with self.assertRaises(ValueError):
                prepare_private(source,root/"bad.zip")
    def test_unexpected_file_and_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=self.fixture(root)
            extra=source/"secret.txt";extra.write_text("test")
            with self.assertRaises(ValueError):
                prepare_private(source,root/"bad.zip")
            extra.unlink()
            (source/"skills/link").symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError):
                prepare_private(source,root/"bad.zip")
    def test_output_inside_source_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            source=self.fixture(Path(d))
            with self.assertRaises(ValueError):
                prepare_private(source,source/"bad.zip")
