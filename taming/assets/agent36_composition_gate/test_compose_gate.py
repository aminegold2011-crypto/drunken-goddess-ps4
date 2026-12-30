#!/usr/bin/env python3
"""Synthetic-fixture tests for compose_gate.py (no game assets required).

Builds a tiny text-only Unity project fixture in a temp directory that
satisfies the structural profile, then mutates it one defect at a time and
asserts the gate fails on the expected check id.  Run:

  python test_compose_gate.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATE = HERE / "compose_gate.py"

GRAPH_GUIDS = {
    "TMP_SDF-HDRP LIT": "11111111111111111111111111111111",
    "TMP_SDF-HDRP UNLIT": "22222222222222222222222222222222",
    "TMP_SDF-URP Lit": "33333333333333333333333333333333",
}


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_fixture(root: Path):
    write(root / "ProjectSettings/ProjectVersion.txt",
          "m_EditorVersion: 6000.0.85f1\n"
          "m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)\n")
    write(root / "Packages/manifest.json",
          json.dumps({"dependencies": {"com.unity.modules.a": "1.0.0",
                                       "com.unity.modules.b": "1.0.0"}}, indent=2) + "\n")
    write(root / "Assets/Scripts/Demo.cs", "public class Demo {}\n")
    write(root / "Assets/Scripts/Demo.cs.meta",
          "fileFormatVersion: 2\nguid: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n")
    write(root / "Assets/Scenes/MassageRoom.unity",
          "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n"
          "--- !u!1 &1\nGameObject:\n  m_Name: Demo\n"
          "--- !u!114 &2\nMonoBehaviour:\n"
          "  m_Script: {fileID: 11500000, guid: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa, type: 3}\n")
    write(root / "Assets/Plugins/TestPlugin.dll", "placeholder-for-fixture\n")
    write(root / "Assets/Plugins/TestPlugin.dll.meta",
          "fileFormatVersion: 2\nguid: 55555555555555555555555555555555\n"
          "PluginImporter:\n  platformData:\n"
          "    Any:\n      enabled: 1\n      settings: {}\n"
          "    Editor:\n      enabled: 1\n      settings:\n"
          "        DefaultValueInitialized: true\n")
    for stem, guid in GRAPH_GUIDS.items():
        write(root / f"Assets/Shader/{stem}.shadergraph",
              json.dumps({"m_SGVersion": 3,
                          "m_Type": "UnityEditor.ShaderGraph.GraphData",
                          "m_Path": "TextMeshPro/SRP"}) + "\n" +
              json.dumps({"m_Type": "UnityEditor.ShaderGraph.Node"}) + "\n")
        write(root / f"Assets/Shader/{stem}.shadergraph.meta",
              f"fileFormatVersion: 2\nguid: {guid}\n")
    write(root / "Assets/Shader/UI_Test.shader",
          'Shader "UI/Test"\n{\n'
          "  // property block follows the DummyShaderTextExporter stub shape\n"
          "  Properties {}\n}\n")
    write(root / "Assets/Shader/UI_Test.shader.meta",
          "fileFormatVersion: 2\nguid: 44444444444444444444444444444444\n")
    write(root / "Assets/Materials/GraphMat.mat",
          "%YAML 1.1\n--- !u!21 &2100000\nMaterial:\n"
          "  m_Shader: {fileID: -6465566751694194690, guid: "
          f"{GRAPH_GUIDS['TMP_SDF-HDRP LIT']}, type: 3}}\n")
    write(root / "Assets/Materials/GraphMat.mat.meta",
          "fileFormatVersion: 2\nguid: 66666666666666666666666666666666\n")
    write(root / "Assets/Materials/ShaderMat.mat",
          "%YAML 1.1\n--- !u!21 &2100000\nMaterial:\n"
          "  m_Shader: {fileID: 4800000, guid: 44444444444444444444444444444444, type: 3}\n")
    write(root / "Assets/Materials/ShaderMat.mat.meta",
          "fileFormatVersion: 2\nguid: 77777777777777777777777777777777\n")


def run_gate(project: Path, *extra: str):
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "gate.json"
        cmd = [sys.executable, str(GATE), "--project", str(project),
               "--json-out", str(out), *extra]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        data = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None
        return proc.returncode, data, proc.stdout + proc.stderr


def failed_ids(data):
    return {f["id"] for f in data["failures"]}


def fresh_fixture(tmp: Path, name: str) -> Path:
    root = tmp / name
    build_fixture(root)
    return root


def main():
    tests = []

    def test(fn):
        tests.append(fn)
        return fn

    @test
    def test_valid_fixture_passes_structural():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "ok")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 0 and data and data["ok"], out
            assert all(c["ok"] for c in data["checks"]), data["failures"]
            assert any(w["code"] == "CI_DUMMY_SUBSTRING_FALSE_POSITIVE"
                       for w in data["warnings"]), data["warnings"]
            # one shader without an exact marker line passes despite substring mention
            chk = next(c for c in data["checks"] if c["id"] == "shaders.no_dummy_markers")
            assert chk["details"]["exact_marker_hits"] == []

    @test
    def test_composed_profile_rejects_synthetic_fixture():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "ok")
            rc, data, out = run_gate(root)
            assert rc == 1 and data and not data["ok"], out
            ids = failed_ids(data)
            assert "scene.composed_canonical" in ids
            assert "scripts.cs_meta_complete" in ids
            assert "shaders.no_dummy_markers" in ids
            assert "materials.shader_contract" in ids

    @test
    def test_orphan_zero_byte_meta_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "orphan")
            write(root / "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
                  "fileFormatVersion: 2\nguid: 88888888888888888888888888888888\n")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and {"files.dropped_absent", "metas.unique_and_no_orphans"} <= failed_ids(data), out

    @test
    def test_missing_scene_prune_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "scene")
            scene = root / "Assets/Scenes/MassageRoom.unity"
            scene.write_text(scene.read_text(encoding="utf-8") +
                             "--- !u!114 &1209\nMonoBehaviour:\n  m_Script: {fileID: 0}\n",
                             encoding="utf-8")
            rc, data, out = run_gate(root, "--profile", "structural")
            ids = failed_ids(data)
            assert rc == 1 and "scene.tam04_orphans_pruned" in ids
            assert "scene.no_unresolved_monobehaviours" in ids, out

    @test
    def test_unresolved_script_guid_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "scriptguid")
            scene = root / "Assets/Scenes/MassageRoom.unity"
            scene.write_text(scene.read_text(encoding="utf-8").replace(
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"), encoding="utf-8")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and "scene.no_unresolved_monobehaviours" in failed_ids(data), out

    @test
    def test_flattened_shadergraph_name_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "flat")
            src = root / "Assets/Shader/TMP_SDF-HDRP LIT.shadergraph"
            dst = root / "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph"
            src.rename(dst)
            src.with_name(src.name + ".meta").rename(dst.with_name(dst.name + ".meta"))
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and "shadergraph.canonical_names" in failed_ids(data), out
            chk = next(c for c in data["checks"] if c["id"] == "shadergraph.canonical_names")
            assert chk["details"]["missing_expected_stems"] == ["TMP_SDF-HDRP LIT"]

    @test
    def test_exact_dummy_marker_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "dummy")
            shader = root / "Assets/Shader/UI_Test.shader"
            shader.write_text("//DummyShaderTextExporter\n" + shader.read_text(encoding="utf-8"),
                              encoding="utf-8")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and "shaders.no_dummy_markers" in failed_ids(data), out

    @test
    def test_duplicate_guid_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "dup")
            write(root / "Assets/Materials/Extra.mat.meta",
                  "fileFormatVersion: 2\nguid: 66666666666666666666666666666666\n")
            write(root / "Assets/Materials/Extra.mat", "%YAML 1.1\n")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and "metas.unique_and_no_orphans" in failed_ids(data), out

    @test
    def test_material_graph_fileid_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "matfid")
            mat = root / "Assets/Materials/GraphMat.mat"
            mat.write_text(mat.read_text(encoding="utf-8").replace(
                "-6465566751694194690", "4800000"), encoding="utf-8")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and "materials.shader_contract" in failed_ids(data), out

    @test
    def test_missing_cs_meta_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "csmeta")
            (root / "Assets/Scripts/Demo.cs.meta").unlink()
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and "scripts.cs_meta_complete" in failed_ids(data), out

    @test
    def test_disabled_plugin_meta_detected():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "plugin")
            meta = root / "Assets/Plugins/TestPlugin.dll.meta"
            meta.write_text(meta.read_text(encoding="utf-8").replace(
                "    Editor:\n      enabled: 1", "    Editor:\n      enabled: 0"),
                encoding="utf-8")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 1 and "tam04.settings" in failed_ids(data), out

    @test
    def test_overlay_manifests_disjoint():
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            root = fresh_fixture(base, "manifests")
            m4 = base / "m4.json"
            m5 = base / "m5.json"
            write(m4, json.dumps({"files": [{"path": "Assets/Scripts/Demo.cs.meta"}]}))
            write(m5, json.dumps({"files": [{"target": "Assets/Materials/GraphMat.mat"}],
                                  "removed_files": [{"target": "Assets/Shader/Old.shader"}]}))
            rc, data, out = run_gate(root, "--profile", "structural",
                                     "--tam04-manifest", str(m4), "--tam05-manifest", str(m5),
                                     "--require-manifests")
            assert rc == 0 and data and data["ok"], out
            write(m5, json.dumps({"files": [{"target": "Assets/Scripts/Demo.cs.meta"}],
                                  "removed_files": []}))
            rc, data, out = run_gate(root, "--profile", "structural",
                                     "--tam04-manifest", str(m4), "--tam05-manifest", str(m5),
                                     "--require-manifests")
            assert rc == 1 and "overlay.targets_disjoint" in failed_ids(data), out
            rc, data, out = run_gate(root, "--profile", "structural", "--require-manifests")
            assert rc == 1 and "overlay.targets_disjoint" in failed_ids(data), out

    @test
    def test_compare_project_order_equality():
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            a = fresh_fixture(base, "orderA")
            b = base / "orderB"
            shutil.copytree(a, b)
            rc, data, out = run_gate(a, "--profile", "structural", "--compare-project", str(b))
            assert rc == 0 and data and data["ok"], out
            write(b / "Assets/Materials/GraphMat.mat", "%YAML 1.1\n")
            rc, data, out = run_gate(a, "--profile", "structural", "--compare-project", str(b))
            assert rc == 1 and "composition.order_independent" in failed_ids(data), out

    @test
    def test_expected_digest_checked():
        with tempfile.TemporaryDirectory() as td:
            root = fresh_fixture(Path(td), "digest")
            rc, data, out = run_gate(root, "--profile", "structural")
            assert rc == 0 and data
            digest = data["stats"]["tree"]["digest"]
            rc, data, out = run_gate(root, "--profile", "structural",
                                     "--expected-digest", digest)
            assert rc == 0 and data and data["ok"], out
            rc, data, out = run_gate(root, "--profile", "structural",
                                     "--expected-digest", "0" * 64)
            assert rc == 1 and "tree.expected_digest" in failed_ids(data), out

    passed = 0
    failed = 0
    for fn in tests:
        try:
            fn()
            passed += 1
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"ERROR {fn.__name__}: {type(exc).__name__}: {exc}")
    print(f"compose_gate tests: {passed} passed, {failed} failed, {len(tests)} total")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
