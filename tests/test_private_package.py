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


    def test_duplicate_manifest_keys_are_rejected_at_any_depth(self):
        for name in ("plugin.json", ".codex-plugin/plugin.json"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                source = self.fixture(root)
                path = source/name
                raw = path.read_text(encoding="utf-8").replace(
                    '"displayName": "Example"', '"displayName": "Other", "displayName": "Example"')
                path.write_text(raw, encoding="utf-8")
                with self.assertRaises(ValueError):
                    prepare_private(source, root/"bad.zip")

    def test_nonfinite_json_values_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            for name in ("plugin.json", ".codex-plugin/plugin.json"):
                path = source/name
                path.write_text(path.read_text(encoding="utf-8").replace(
                    '"displayName": "Example"', '"displayName": Infinity'), encoding="utf-8")
            with self.assertRaises(ValueError):
                prepare_private(source, root/"bad.zip")

    def test_nested_hidden_compat_directory_is_not_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            hidden = source/"skills/example/.codex-plugin"
            hidden.mkdir()
            (hidden/"private.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                prepare_private(source, root/"bad.zip")

    def test_output_symlink_does_not_replace_other_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            target = root/"existing.zip"
            target.write_bytes(b"keep")
            alias = root/"alias.zip"
            alias.symlink_to(target)
            with self.assertRaises(ValueError):
                prepare_private(source, alias)
            self.assertEqual(target.read_bytes(), b"keep")

    def test_failed_archive_verification_preserves_previous_package(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            output = root/"private.zip"
            prepare_private(source, output)
            original = output.read_bytes()
            (source/"skills/example/SKILL.md").write_text("changed", encoding="utf-8")
            before = set(root.iterdir())
            with patch.object(zipfile.ZipFile, "testzip", return_value="plugin.json"):
                with self.assertRaises(ValueError):
                    prepare_private(source, output)
            self.assertEqual(output.read_bytes(), original)
            self.assertEqual(set(root.iterdir()), before)

    def test_successful_package_replaces_previous_output(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            output = root/"private.zip"
            prepare_private(source, output)
            (source/"skills/example/SKILL.md").write_text("changed", encoding="utf-8")
            prepare_private(source, output)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(archive.read("skills/example/SKILL.md"), b"changed")


    def test_nonfinite_exponents_rejected_before_private_package_write(self):
        for number in ("1e309", "-1e309"):
            with self.subTest(number=number), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                source = self.fixture(root)
                for name in ("plugin.json", ".codex-plugin/plugin.json"):
                    manifest = source / name
                    raw = manifest.read_text(encoding="utf-8")
                    manifest.write_text(raw.replace('"displayName": "Example"',
                        '"displayName": ' + number), encoding="utf-8")
                output = root / "private.zip"
                output.write_bytes(b"previous")
                with self.assertRaises(ValueError):
                    prepare_private(source, output)
                self.assertEqual(output.read_bytes(), b"previous")

    def test_finite_manifest_numbers_preserved(self):
        from publication.prepare_private import _manifest
        self.assertEqual(_manifest(b'{"a":1e308,"b":-0.25,"c":4}'),
                         {"a":1e308,"b":-0.25,"c":4})


    def test_manifest_interfaces_keep_json_types_at_any_depth(self):
        for left, right in ((True, 1), (False, 0), (1, 1.0)):
            with self.subTest(left=left, right=right), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                source = self.fixture(root)
                a = source / "plugin.json"
                b = source / ".codex-plugin/plugin.json"
                manifest = json.loads(a.read_text(encoding="utf-8"))
                compat = json.loads(b.read_text(encoding="utf-8"))
                manifest["extensions"]["com.openai"]["interface"]["example"] = [{"value": left}]
                compat["interface"]["example"] = [{"value": right}]
                a.write_text(json.dumps(manifest), encoding="utf-8")
                b.write_text(json.dumps(compat), encoding="utf-8")
                output = root / "private.zip"
                output.write_bytes(b"previous")
                with self.assertRaisesRegex(ValueError, "mismatched manifest identity"):
                    prepare_private(source, output)
                self.assertEqual(output.read_bytes(), b"previous")

    def test_interface_mapping_order_does_not_change_equivalence(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            compat_path = source / ".codex-plugin/plugin.json"
            compat = json.loads(compat_path.read_text(encoding="utf-8"))
            compat["interface"] = dict(reversed(list(compat["interface"].items())))
            compat_path.write_text(json.dumps(compat), encoding="utf-8")
            self.assertEqual(prepare_private(source, root / "out.zip")["status"], "PACKAGE_VERIFIED")
