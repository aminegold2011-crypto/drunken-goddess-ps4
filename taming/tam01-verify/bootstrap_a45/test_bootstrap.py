"""Unit tests for taming/tam01-verify/bootstrap_a45/bootstrap.py helper logic (no game data)."""
import hashlib
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("taming_bootstrap", HERE / "bootstrap.py")
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)


class HashAndVerifyTests(unittest.TestCase):
    def test_sha256_and_verify(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "a.bin"
            p.write_bytes(b"hello")
            self.assertEqual(bt.sha256_file(p), hashlib.sha256(b"hello").hexdigest())
            info = bt.verify_file(p, 5, hashlib.sha256(b"hello").hexdigest(), "test")
            self.assertEqual(info["bytes"], 5)
            with self.assertRaises(bt.BootstrapError):
                bt.verify_file(p, 6, hashlib.sha256(b"hello").hexdigest(), "test")
            with self.assertRaises(bt.BootstrapError):
                bt.verify_file(p, 5, "0" * 64, "test")
            with self.assertRaises(bt.BootstrapError):
                bt.verify_file(Path(td) / "missing", 5, "0" * 64, "test")


class SafeExtractTests(unittest.TestCase):
    def _zip(self, td, members):
        zp = Path(td) / "t.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            for name, data in members:
                zf.writestr(name, data)
        return zp

    def test_extracts_nested(self):
        with tempfile.TemporaryDirectory() as td:
            zp = self._zip(td, [("a/b.txt", b"x"), ("c/d/e.bin", b"yy")])
            out = Path(td) / "out"
            n = bt.safe_extract(zp, out)
            self.assertEqual(n, 2)
            self.assertEqual((out / "a" / "b.txt").read_bytes(), b"x")
            self.assertEqual((out / "c" / "d" / "e.bin").read_bytes(), b"yy")

    def test_rejects_traversal_and_absolute(self):
        for bad in ("../escape.txt", "a/../../escape.txt", "/abs.txt", "C:/win.txt", "..\\escape.txt"):
            with tempfile.TemporaryDirectory() as td:
                zp = self._zip(td, [(bad, b"x")])
                with self.assertRaises(bt.BootstrapError, msg=bad):
                    bt.safe_extract(zp, Path(td) / "out")


class PatchTests(unittest.TestCase):
    def test_upstream_patch_applied_and_anchors_unique(self):
        # minimal replica of the two upstream lines; must hit both exactly once
        src = (
            "def enable_editor_for_plugins(project):\n"
            "    patched = []\n"
            "    if n:\n"
            '        open(path, "w", encoding="utf-8").write(new_text)\n'
            "        patched.append(os.path.relpath(path, project))\n"
            "    return patched\n"
        )
        out = bt.apply_upstream_patches(src)
        self.assertIn('open(path, "w", encoding="utf-8", newline="\\n").write(new_text)', out)
        self.assertIn('patched.append(os.path.relpath(path, project).replace(os.sep, "/"))', out)
        self.assertNotIn('open(path, "w", encoding="utf-8").write(new_text)', out)

    def test_missing_anchor_fails_closed(self):
        with self.assertRaises(bt.BootstrapError):
            bt.apply_upstream_patches("nothing here")

    def test_normalize_lf(self):
        self.assertEqual(bt.normalize_lf(b"a\r\nb\rc\n"), b"a\nb\nc\n")


class ParseTests(unittest.TestCase):
    def test_parse_prepare_output(self):
        stdout = (
            "Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1\n"
            "prepare_project OK: extracted=7136 dropped=3 plugin_metas_patched=24 library_preserved=False\n"
        )
        parsed = bt.parse_prepare_output(stdout)
        self.assertEqual(parsed["scripts"], 331)
        self.assertEqual(parsed["plugin_dlls"], 24)
        self.assertEqual(parsed["scenes"], 9)
        self.assertEqual(parsed["unity_version"], "6000.0.85f1")
        self.assertEqual(parsed["extracted"], 7136)
        self.assertEqual(parsed["dropped"], 3)
        self.assertEqual(parsed["plugin_metas_patched"], 24)
        self.assertFalse(parsed["library_preserved"])
        self.assertEqual(bt.parse_prepare_output("nonsense"), {})


class TreeDigestTests(unittest.TestCase):
    def test_tree_digest_excludes_library_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Assets").mkdir()
            (root / "Assets" / "a.txt").write_text("one", encoding="utf-8")
            (root / "Library").mkdir()
            (root / "Library" / "cache.bin").write_bytes(b"ignored")
            d1 = bt.tree_digest(root)
            d2 = bt.tree_digest(root)
            self.assertEqual(d1, d2)
            self.assertEqual(d1["files"], 1)
            (root / "Library" / "cache2.bin").write_bytes(b"also ignored")
            self.assertEqual(bt.tree_digest(root), d1)
            (root / "Assets" / "a.txt").write_text("two", encoding="utf-8")
            self.assertNotEqual(bt.tree_digest(root)["sha256"], d1["sha256"])


if __name__ == "__main__":
    unittest.main()
