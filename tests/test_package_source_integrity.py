"""Reject incomplete or unsafe source inventories before archive construction."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from shutil import copytree

from publication.prepare_private import prepare_private
from publication import prepare_public as public


class PackageSourceIntegrityTests(unittest.TestCase):
    def fixture(self, root):
        source = root / "source"
        copytree(public.PLUGIN, source)
        self.enterContext(patch.object(public, "PLUGIN", source))
        return source

    def both_reject(self, source, root):
        for kind, build in (("private", lambda out: prepare_private(source, out)),
                            ("public", public.prepare_public)):
            with self.subTest(kind=kind):
                output = root / (kind + ".zip")
                output.write_bytes(b"previous")
                with self.assertRaises(ValueError):
                    build(output)
                self.assertEqual(output.read_bytes(), b"previous")

    def rewrite_both(self, source, field, value):
        for name in ("plugin.json", ".codex-plugin/plugin.json"):
            path = source / name
            data = json.loads(path.read_text(encoding="utf-8"))
            data[field] = value
            path.write_text(json.dumps(data), encoding="utf-8")

    def test_numeric_manifest_version_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            self.rewrite_both(source, "version", 395)
            self.both_reject(source, root)

    def test_blank_manifest_name_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            self.rewrite_both(source, "name", " ")
            self.both_reject(source, root)

    def test_non_object_interfaces_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            primary = source / "plugin.json"
            compat = source / ".codex-plugin/plugin.json"
            p = json.loads(primary.read_text(encoding="utf-8"))
            c = json.loads(compat.read_text(encoding="utf-8"))
            p["extensions"]["com.openai"]["interface"] = []
            c["interface"] = []
            primary.write_text(json.dumps(p), encoding="utf-8")
            compat.write_text(json.dumps(c), encoding="utf-8")
            self.both_reject(source, root)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX FIFO required")
    def test_nonregular_asset_is_not_silently_omitted(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            os.mkfifo(source / "assets" / "fixture.fifo")
            self.both_reject(source, root)

    def test_missing_skill_rejected_in_both_archives(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            for skill in source.glob("skills/**/SKILL.md"):
                skill.unlink()
            self.both_reject(source, root)

    def test_public_manifest_symlink_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            target = root / "outside.json"
            manifest = source / "plugin.json"
            target.write_bytes(manifest.read_bytes())
            manifest.unlink()
            manifest.symlink_to(target)
            real_read = Path.read_bytes
            def reject_link_read(path):
                if path == manifest:
                    raise AssertionError("Manifest symlink was read before validation")
                return real_read(path)
            with patch.object(Path, "read_bytes", reject_link_read):
                with self.assertRaises(ValueError):
                    public.prepare_public(root / "draft.zip")

    def test_public_listing_version_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root)
            listing = root / "listing.json"
            data = json.loads(public.LISTING.read_text(encoding="utf-8"))
            data["publication"]["release_notes"] = "0.0.0 stale draft"
            listing.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(public, "LISTING", listing):
                with self.assertRaises(ValueError):
                    public.prepare_public(root / "draft.zip")

    def test_public_listing_requires_object_sections(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root)
            listing = root / "listing.json"
            data = json.loads(public.LISTING.read_text(encoding="utf-8"))
            data["review"] = []
            listing.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(public, "LISTING", listing):
                with self.assertRaises(ValueError):
                    public.prepare_public(root / "draft.zip")
