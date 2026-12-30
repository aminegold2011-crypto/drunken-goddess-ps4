"""Unit tests for the independent tam01-verify inventory helpers (no game data)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("tam01_inventory", HERE / "inventory.py")
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)


class MarkerTests(unittest.TestCase):
    def test_count_markers_and_classify(self):
        txt = (
            "using UnityEngine;\n"
            "public class A : MonoBehaviour {\n"
            "\tvoid F() {\n"
            "\t\t//IL_0012: Expected O, but got I4\n"
            '\t\tConsole.WriteLine("Method not found @18032C750");\n'
            "\t\tvoid obj = /*Error near IL_0020: Stack underflow*/;\n"
            "\t}\n"
            "}\n"
        )
        m = inv.count_markers(txt)
        self.assertEqual(m["il_comment"], 1)
        self.assertEqual(m["expected_but_got"], 1)
        self.assertEqual(m["method_not_found"], 1)
        self.assertEqual(m["error_near_il"], 1)
        self.assertEqual(m["stack_underflow"], 1)
        self.assertEqual(m["void_local_stack_underflow"], 1)
        self.assertEqual(inv.classify_script_text(txt, m), "syntax_invalid_il")

    def test_classify_dummy_empty_clean_semantic(self):
        self.assertEqual(inv.classify_script_text("// Dummy class.\nclass A {}\n"), "dummy_stub")
        self.assertEqual(inv.classify_script_text(""), "empty_decompile_failed")
        self.assertEqual(inv.classify_script_text("class A {}\n"), "clean_or_semantic_risk")
        self.assertEqual(
            inv.classify_script_text("class A { void F() { //IL_0001: Expected O, but got I4\n } }\n"),
            "il_damaged_semantic",
        )

    def test_meta_flags(self):
        meta = (
            "fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\n"
            "PluginImporter:\n  platformData:\n"
            "    Any:\n      enabled: 1\n      settings: {}\n"
            "    Editor:\n      enabled: 0\n      settings:\n        DefaultValueInitialized: true\n"
            "  defineConstraints: []\n  isPreloaded: 0\n  isExplicitlyReferenced: 0\n"
            "  validateReferences: 0\n  output:\n    scriptingRuntimeVersion: 0\n"
        )
        f = inv._meta_flags(meta)
        self.assertEqual(f["any_enabled"], "1")
        self.assertEqual(f["editor_enabled"], "0")
        self.assertEqual(f["defineConstraints"], "[]")
        self.assertEqual(inv.parse_meta_guid(meta), "0123456789abcdef0123456789abcdef")


class YamlTests(unittest.TestCase):
    def test_split_docs_and_script_refs(self):
        scene = (
            "%YAML 1.1\n"
            "--- !u!1 &71\n"
            "GameObject:\n  m_Name: ActionOrder\n"
            "--- !u!114 &1108\n"
            "MonoBehaviour:\n  m_GameObject: {fileID: 71}\n"
            "  m_Script: {fileID: 11500000, guid: dbbf95a7d8276e45c738f588a71798c2, type: 3}\n"
            "--- !u!114 &1209\n"
            "MonoBehaviour:\n  m_GameObject: {fileID: 71}\n"
            "  m_Script: {fileID: 0}\n"
        )
        docs = inv.split_unity_docs(scene)
        self.assertEqual([d["file_id"] for d in docs], ["71", "1108", "1209"])
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "S.unity"
            p.write_text(scene, encoding="utf-8")
            refs = inv.scan_script_refs_in_yaml(p)
        self.assertEqual(refs["mono_behaviours"], 2)
        self.assertEqual(refs["missing_script_refs"], [{"component_fileID": "1209", "game_object_fileID": "71", "game_object_name": "ActionOrder"}])
        self.assertEqual(refs["candidate_script_refs"][0]["script_guid"], "dbbf95a7d8276e45c738f588a71798c2")


class CheckTests(unittest.TestCase):
    def test_diff_json(self):
        self.assertEqual(inv.diff_json({"a": 1}, {"a": 1}), [])
        d = inv.diff_json({"a": 1, "b": [1, 2]}, {"a": 2, "b": [1]})
        self.assertTrue(any("a: 1 != 2" in x for x in d))
        self.assertTrue(any("list len 2 != 1" in x for x in d))

    def test_tree_digest_excludes_library(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Assets").mkdir()
            (root / "Assets" / "a.txt").write_text("x", encoding="utf-8")
            (root / "Library").mkdir()
            (root / "Library" / "c.bin").write_bytes(b"cache")
            d1 = inv.tree_digest(root)
            self.assertEqual(d1["files"], 1)
            (root / "Library" / "c2.bin").write_bytes(b"cache2")
            self.assertEqual(inv.tree_digest(root), d1)

    def test_scripts_artifact_diff(self):
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "proj"
            (proj / "Assets").mkdir(parents=True)
            (proj / "Assets" / "same.cs").write_bytes(b"a\n")
            (proj / "Assets" / "changed.dll.meta").write_bytes(b"a\n")
            (proj / "Assets" / "only.cs").write_bytes(b"z\n")
            zpath = root / "s.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("Assets/same.cs", b"a\n")
                zf.writestr("Assets/changed.dll.meta", b"a\r\n")
                zf.writestr("Assets/dropped.cs", b"x\n")
            sec = inv.scripts_artifact_section(proj, zpath)
            self.assertEqual(sec["vs_project_identical"], 1)
            self.assertEqual([c["file"] for c in sec["vs_project_changed"]],
                             ["Assets/changed.dll.meta"])
            self.assertEqual(sec["vs_project_absent"], ["Assets/dropped.cs"])
            self.assertEqual(sec["project_files_not_in_artifact"], 1)


if __name__ == "__main__":
    unittest.main()
