"""Check shared manifest metadata before either archive is replaced."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from publication.prepare_private import prepare_private
from publication import prepare_public as public


class SharedMetadataParityTests(unittest.TestCase):
    def test_conflicting_shared_metadata_preserves_previous_archives(self):
        for key, changed in (
            ("description", "Different description"),
            ("description", None),
            ("author", {"name": "Different author"}),
            ("author", None),
        ):
            with self.subTest(key=key, changed=changed), TemporaryDirectory() as d:
                root = Path(d)
                source = root / "source"
                (source / ".codex-plugin").mkdir(parents=True)
                (source / "skills/example").mkdir(parents=True)
                (source / "skills/example/SKILL.md").write_text("Example\n", encoding="utf-8")
                interface = {"displayName": "Example"}
                shared = {"name": "example", "version": "0.43.13",
                          "description": "Original description", "author": {"name": "Fixture"}}
                primary = {**shared, "extensions": {"com.openai": {"interface": interface}}}
                compat = {**shared, "interface": interface}
                if changed is None:
                    compat.pop(key)
                else:
                    compat[key] = changed
                (source / "plugin.json").write_text(json.dumps(primary), encoding="utf-8")
                (source / ".codex-plugin/plugin.json").write_text(json.dumps(compat), encoding="utf-8")
                for kind in ("private", "public"):
                    with self.subTest(kind=kind):
                        output = root / (kind + ".zip")
                        output.write_bytes(b"previous")
                        with self.assertRaisesRegex(ValueError, "mismatched manifest identity"):
                            if kind == "private":
                                prepare_private(source, output)
                            else:
                                with patch.object(public, "PLUGIN", source):
                                    public.prepare_public(output)
                        self.assertEqual(output.read_bytes(), b"previous")

    def test_equal_optional_metadata_preserves_object_order_independence(self):
        from publication.prepare_private import _manifest_pair
        common = {"name": "example", "version": "0.43.13", "description": "Same"}
        left = {**common, "author": {"name": "Fixture", "team": "Example"},
                "extensions": {"com.openai": {"interface": {}}}}
        right = {**common, "author": {"team": "Example", "name": "Fixture"},
                 "interface": {}}
        a, b = _manifest_pair({
            "plugin.json": json.dumps(left).encode(),
            ".codex-plugin/plugin.json": json.dumps(right).encode(),
        })
        self.assertEqual(a["author"], b["author"])
