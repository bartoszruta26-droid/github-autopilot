"""Manifest parity preserves JSON value types, not Python coercion."""
import json
import unittest

from publication.prepare_private import _manifest_pair


def manifests(left, right):
    common = {"name": "example", "version": "0.38.0"}
    return {
        "plugin.json": json.dumps({
            **common, "extensions": {"com.openai": {"interface": left}}
        }).encode("utf-8"),
        ".codex-plugin/plugin.json": json.dumps({
            **common, "interface": right
        }).encode("utf-8"),
    }


class PrivateManifestTypeParityTests(unittest.TestCase):
    def test_json_booleans_cannot_equal_numbers(self):
        for left, right in ((True, 1), (False, 0), (1, True), (0, False)):
            with self.subTest(left=left, right=right):
                a = {"capabilities": [{"enabled": left}]}
                b = {"capabilities": [{"enabled": right}]}
                with self.assertRaisesRegex(ValueError, "mismatched manifest identity"):
                    _manifest_pair(manifests(a, b))

    def test_object_order_does_not_change_manifest_identity(self):
        a = {"displayName": "Example", "capabilities": [{"enabled": True, "count": 1}]}
        b = {"capabilities": [{"count": 1, "enabled": True}], "displayName": "Example"}
        primary, compat = _manifest_pair(manifests(a, b))
        self.assertEqual(primary["name"], compat["name"])

    def test_array_order_remains_significant(self):
        a = {"defaultPrompt": ["First", "Second"]}
        b = {"defaultPrompt": ["Second", "First"]}
        with self.assertRaises(ValueError):
            _manifest_pair(manifests(a, b))


    def test_both_builders_preserve_previous_archive_on_type_mismatch(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from publication.prepare_private import prepare_private
        from publication.prepare_public import prepare_public

        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            (source / ".codex-plugin").mkdir(parents=True)
            (source / "skills/example").mkdir(parents=True)
            (source / "skills/example/SKILL.md").write_text("Example\n", encoding="utf-8")
            for name, data in manifests(
                {"capabilities": [{"enabled": True}]},
                {"capabilities": [{"enabled": 1}]},
            ).items():
                (source / name).write_bytes(data)
            before = {p.relative_to(source): p.read_bytes()
                      for p in source.rglob("*") if p.is_file()}
            for kind in ("private", "public"):
                with self.subTest(kind=kind):
                    output = root / (kind + ".zip")
                    output.write_bytes(b"previous archive")
                    with self.assertRaisesRegex(ValueError, "mismatched manifest identity"):
                        if kind == "private":
                            prepare_private(source, output)
                        else:
                            with patch("publication.prepare_public.PLUGIN", source):
                                prepare_public(output)
                    self.assertEqual(output.read_bytes(), b"previous archive")
                    self.assertEqual({p.relative_to(source): p.read_bytes()
                                      for p in source.rglob("*") if p.is_file()}, before)
                    self.assertEqual(set(root.iterdir()),
                                     {source, root / "private.zip"} if kind == "private"
                                     else {source, root / "private.zip", root / "public.zip"})


if __name__ == "__main__":
    unittest.main()
