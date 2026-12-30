#!/usr/bin/env python3
"""Unit tests for agent-48's runtime-complete PKG v2.1 verifier (p93)."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO_ROOT / "tools" / "ps4" / "p93" / "agent48"
sys.path.insert(0, str(TOOL_DIR))

import verify_staged_v21 as V  # noqa: E402

STUB_VALIDATOR = '''#!/usr/bin/env python3
import argparse, hashlib, json
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--sb-dir", required=True)
ap.add_argument("--target", required=True)
ap.add_argument("--manifest", required=True)
a = ap.parse_args()
entries = []
for p in sorted(Path(a.sb_dir).glob("*.sb")):
    data = p.read_bytes()
    entries.append({"file": p.name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
Path(a.manifest).write_text(json.dumps({"schema": 1, "target": a.target, "entries": entries}, sort_keys=True, indent=2) + "\\n", encoding="utf-8")
'''


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Fixture:
    def __init__(self, root: Path, stub: Path) -> None:
        self.root = root
        self.stub = stub
        self.staged: dict[str, dict] = {}

    def put(self, rel: str, data: bytes, kind: str = "extra") -> dict:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        rec = {"path": rel, "bytes": len(data), "sha256": sha256_bytes(data), "kind": kind}
        self.staged[rel] = rec
        return rec

    def put_json(self, rel: str, obj: object) -> dict:
        return self.put(rel, (json.dumps(obj, sort_keys=True) + "\n").encode("utf-8"))

    def expected_shader_sha(self) -> str:
        tmp = self.root.parent / "expected_shader_manifest.json"
        subprocess.run(
            [sys.executable, str(self.stub), "--sb-dir", str(self.root / "assets/shaders"), "--target", "base", "--manifest", str(tmp)],
            check=True,
        )
        return hashlib.sha256(tmp.read_bytes()).hexdigest()


def build_runtime_fixture(base: Path) -> Fixture:
    root = base / "uroot"
    root.mkdir(parents=True, exist_ok=True)
    stub = base / "stub_validate_sb.py"
    stub.write_text(STUB_VALIDATOR, encoding="utf-8")
    fx = Fixture(root, stub)

    # 47 font atlas pages + manifest
    pages = []
    for i in range(V.EXPECTED_ATLAS_PAGES):
        data = f"atlas-page-{i:03d}".encode()
        rel = f"analysis/fonts/atlas/font_atlas_{i:03d}.r8"
        rec = fx.put(rel, data)
        pages.append({"file": f"font_atlas_{i:03d}.r8", "bytes": rec["bytes"], "sha256": rec["sha256"], "index": i})
    fx.put_json("analysis/fonts/font_atlas_manifest.json", {"schema": "dg.font-atlas/1", "page_count": len(pages), "pages": pages})
    fx.put_json("data/ui/font_manifest.json", {"schema": "dg.font-manifest/1", "faces": [{"id": "f"}], "stacks": [{"id": "s"}]})

    # ui runtime + layouts
    fx.put_json("analysis/ui/runtime/ui_texture_index.json", {"entries": [{"k": "v"}], "by_runtime_path": {"a": "b"}})
    fx.put_json("analysis/ui/runtime/p18_flow_bindings.json", {"bindings": []})
    fx.put_json("analysis/ui/inputs/p44/ui_nav_rules.json", {"rules": []})
    packages = []
    for i in range(V.EXPECTED_LAYOUT_PACKAGES):
        rel = f"widgets/w{i:03d}.json"
        packages.append({"file": f"pkg{i:03d}.uasset", "widget_output": rel})
        fx.put_json(f"analysis/ui/layouts/{rel}", {"widget": i})
    fx.put_json("analysis/ui/layouts/index.json", {"packages": packages})
    fx.put_json("analysis/ui/layouts/screens.json", {"screens": []})
    fx.put_json("analysis/ui/widget_inventory.json", {"widgets": []})
    fx.put_json("analysis/gameplay/story_bundle.json", {"scenes": []})
    # Source-required boot inputs (ps4_entry.cpp run_boot_slice / BootFlow):
    # blueprint_probe.json, extracted/event_scripts/title.json, video_inventory.json
    fx.put_json("analysis/gameplay/blueprint_probe.json", {"assets": ["Boot.umap"]})
    fx.put_json("analysis/gameplay/extracted/event_scripts/title.json", {"nodes": []})
    fx.put_json("analysis/video/video_inventory.json", {"videos": []})

    # 17 text tables incl. three named required tables
    names = ["UI", "System", "Trick"] + [f"Table{i:02d}" for i in range(V.EXPECTED_TEXT_TABLES - 3)]
    tables = []
    for name in names:
        rel = f"analysis/gameplay/extracted/text/DA_LocalizeTextData_{name}.json"
        fx.put_json(rel, {"keys": {"Hello": {"en": "Hello"}}})
        tables.append({"file": f"text/DA_LocalizeTextData_{name}.json", "keyCount": 1})
    fx.put_json("analysis/gameplay/extracted/text/index.json", {"category": "text_tables", "tables": tables})

    # movies manifest + 85 payloads at /app0/movies and /app0/assets/video
    videos = []
    for i in range(V.EXPECTED_MOVIES):
        data = f"fake-mp4-{i:02d}".encode()
        name = f"movie_{i:02d}.mp4"
        fx.put(f"movies/{name}", data)
        fx.put(f"assets/video/{name}", data)
        videos.append(
            {
                "index": i,
                "output_relpath": f"movies/{name}",
                "app0_path": f"/app0/movies/{name}",
                "output": {"bytes": len(data), "sha256": sha256_bytes(data)},
            }
        )
    manifest = {"schema": "dgps4.prepared-movies.v1", "summary": {"outputs": V.EXPECTED_MOVIES}, "videos": videos}
    fx.put_json("analysis/video/prepared_movies_manifest.json", manifest)
    fx.put_json("movies/prepared_movies_manifest.json", manifest)
    fx.put_json("assets/prepared_movies_manifest.json", manifest)

    fx.put_json("data/audio/audio_cue_manifest.json", {"cues": []})
    fx.put_json("data/localization/localization.json", {"languages": ["en"]})
    fx.put_json("data/config/input_map.json", {"actions": []})
    fx.put_json("assets/manifest.json", {"schema": "dg.asset-manifest/1", "packs": []})
    for pack in ("ui", "data", "core"):
        fx.put(f"assets/packs/{pack}.dgpack", f"pack-{pack}".encode())
    for name in V.SHADER_NAMES:
        fx.put(f"assets/shaders/{name}", f"sb-{name}".encode(), kind="shader")
    return fx


class VerifierHelperTests(unittest.TestCase):
    def test_parse_sha256sums(self) -> None:
        h = "a" * 64
        entries, errors = V.parse_sha256sums(
            f"# comment\n\n{h}  file-one.bin\n{'b' * 64} *file-two.bin\n"
        )
        self.assertEqual(errors, [])
        self.assertEqual(entries, [(h, "file-one.bin"), ("b" * 64, "file-two.bin")])
        _, errors = V.parse_sha256sums("not-a-line\n" + "c" * 64 + "  ../evil\n")
        self.assertEqual(len(errors), 2)

    def test_parse_kv_and_helpers(self) -> None:
        kv = V.parse_kv("a=1\n# c\nb=x=y\n\nnoeq\n")
        self.assertEqual(kv, {"a": "1", "b": "x=y"})
        self.assertTrue(V.is_hash("f" * 64))
        self.assertFalse(V.is_hash("F" * 64))
        self.assertTrue(V.is_int(3))
        self.assertFalse(V.is_int(True))

    def test_apply_staging_mode_baseline(self) -> None:
        checks = [
            {"id": "runtime.movies", "ok": False, "blocking": True, "detail": ""},
            {"id": "runtime.shaders.present", "ok": True, "blocking": True, "detail": ""},
            {"id": "package.identity", "ok": False, "blocking": True, "detail": ""},
        ]
        V.apply_staging_mode(checks, "baseline")
        self.assertFalse(checks[0]["blocking"])
        self.assertTrue(checks[1]["blocking"])
        self.assertTrue(checks[2]["blocking"])
        fresh = [{"id": "runtime.movies", "ok": False, "blocking": True, "detail": ""}]
        V.apply_staging_mode(fresh, "runtime-complete")
        self.assertTrue(fresh[0]["blocking"])

    def test_finish_summary(self) -> None:
        v = V.Verifier()
        v.check("a", True, "ok")
        v.check("b", False, "fail", blocking=False)
        result, code = V._finish({}, v, True, "baseline", {})
        self.assertEqual(code, 0)
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["summary"]["failed"], 1)
        self.assertEqual(result["summary"]["blocking_failed"], 0)
        v2 = V.Verifier()
        v2.check("a", False, "hard fail")
        result2, code2 = V._finish({}, v2, False, "runtime-complete", {})
        self.assertEqual(code2, 2)
        self.assertEqual(result2["verdict"], "FAIL")


class ExtractAuditTests(unittest.TestCase):
    def test_extract_roundtrip_and_failures(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            root = base / "uroot"
            staged = []
            for rel, data in (("eboot.bin", b"ELF-ish"), ("assets/a.bin", b"hello")):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
                staged.append({"path": rel, "bytes": len(data), "sha256": sha256_bytes(data), "kind": "extra"})
            keystone = root / "sce_sys/keystone"
            keystone.parent.mkdir(parents=True, exist_ok=True)
            keystone.write_bytes(b"k")
            checks, info = V.audit_extract_tree(root, staged)
            self.assertTrue(all(c["ok"] for c in checks), checks)
            self.assertEqual(info["staged_nonheader"], 2)
            self.assertEqual(info["extra"], ["sce_sys/keystone"])

            # extra unexpected file
            (root / "sneaky.txt").write_bytes(b"x")
            checks, info = V.audit_extract_tree(root, staged)
            by_id = {c["id"]: c for c in checks}
            self.assertFalse(by_id["extract.extra_files"]["ok"])
            (root / "sneaky.txt").unlink()

            # hash mismatch
            (root / "assets/a.bin").write_bytes(b"HELLO")
            checks, _ = V.audit_extract_tree(root, staged)
            self.assertFalse({c["id"]: c for c in checks}["extract.staged_hashes"]["ok"])
            (root / "assets/a.bin").write_bytes(b"hello")

            # missing allowed extra (keystone) is not reported as a failure of
            # the staged files but shows up in the extra-file audit
            keystone.unlink()
            checks, _ = V.audit_extract_tree(root, staged)
            by_id = {c["id"]: c for c in checks}
            self.assertTrue(by_id["extract.all_staged_present"]["ok"])
            self.assertFalse(by_id["extract.extra_files"]["ok"])


class RuntimeFixtureTests(unittest.TestCase):
    def test_runtime_complete_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fx = build_runtime_fixture(base)
            expect = fx.expected_shader_sha()
            checks, complete, info = V.audit_runtime_staging(
                fx.root,
                fx.staged,
                work_dir=base / "work",
                validate_sb_script=fx.stub,
                expect_shader_manifest_sha256=expect,
            )
            failed = [c for c in checks if not c["ok"]]
            self.assertEqual(failed, [])
            self.assertTrue(complete, info)
            self.assertTrue(info["font_atlas_ok"] and info["movies_ok"] and info["ui_layouts_ok"] and info["text_tables_ok"])
            self.assertGreaterEqual(info["required"], 30)

    def test_runtime_missing_movie_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fx = build_runtime_fixture(base)
            expect = fx.expected_shader_sha()
            (fx.root / "movies/movie_42.mp4").unlink()
            checks, complete, _ = V.audit_runtime_staging(
                fx.root, fx.staged, work_dir=base, validate_sb_script=fx.stub, expect_shader_manifest_sha256=expect
            )
            by_id = {c["id"]: c for c in checks}
            self.assertFalse(complete)
            self.assertFalse(by_id["runtime.movies"]["ok"])

    def test_runtime_atlas_hash_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fx = build_runtime_fixture(base)
            expect = fx.expected_shader_sha()
            (fx.root / "analysis/fonts/atlas/font_atlas_005.r8").write_bytes(b"corrupt")
            checks, complete, _ = V.audit_runtime_staging(
                fx.root, fx.staged, work_dir=base, validate_sb_script=fx.stub, expect_shader_manifest_sha256=expect
            )
            self.assertFalse(complete)
            self.assertFalse({c["id"]: c for c in checks}["runtime.font_atlas_pages"]["ok"])

    def test_runtime_missing_layout_and_table_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fx = build_runtime_fixture(base)
            expect = fx.expected_shader_sha()
            (fx.root / "analysis/ui/layouts/widgets/w050.json").unlink()
            (fx.root / "analysis/gameplay/extracted/text/DA_LocalizeTextData_Table05.json").unlink()
            checks, complete, _ = V.audit_runtime_staging(
                fx.root, fx.staged, work_dir=base, validate_sb_script=fx.stub, expect_shader_manifest_sha256=expect
            )
            by_id = {c["id"]: c for c in checks}
            self.assertFalse(complete)
            self.assertFalse(by_id["runtime.ui_layouts"]["ok"])
            self.assertFalse(by_id["runtime.text_tables"]["ok"])

    def test_runtime_shader_manifest_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fx = build_runtime_fixture(base)
            checks, complete, _ = V.audit_runtime_staging(
                fx.root, fx.staged, work_dir=base, validate_sb_script=fx.stub, expect_shader_manifest_sha256="0" * 64
            )
            by_id = {c["id"]: c for c in checks}
            self.assertFalse(complete)
            self.assertTrue(by_id["runtime.shaders.validate_sb"]["ok"])
            self.assertFalse(by_id["runtime.shaders.manifest_sha256"]["ok"])

    def test_movie_manifest_copies_must_agree_and_runtime_copy_wins(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fx = build_runtime_fixture(base)
            expect = fx.expected_shader_sha()
            # Drift only the tertiary copy (analysis/video/...): runtime loads
            # movies/... first, so payload validation still passes, but the
            # inconsistent staged copies must be reported.
            (fx.root / "analysis/video/prepared_movies_manifest.json").write_text(
                '{"schema":"dgps4.prepared-movies.v1","videos":[]}\n', encoding="utf-8"
            )
            checks, complete, _ = V.audit_runtime_staging(
                fx.root, fx.staged, work_dir=base, validate_sb_script=fx.stub, expect_shader_manifest_sha256=expect
            )
            by_id = {c["id"]: c for c in checks}
            self.assertFalse(complete)
            self.assertFalse(by_id["runtime.movie_manifest_copies"]["ok"])
            self.assertTrue(by_id["runtime.movies"]["ok"], by_id["runtime.movies"])

            # If the runtime-first copy (movies/...) drifts, payload validation
            # fails even when the other copies agree with each other.
            fx2 = build_runtime_fixture(base / "second")
            (fx2.root / "movies/prepared_movies_manifest.json").write_text(
                '{"schema":"dgps4.prepared-movies.v1","videos":[]}\n', encoding="utf-8"
            )
            checks2, complete2, _ = V.audit_runtime_staging(
                fx2.root, fx2.staged, work_dir=base / "second", validate_sb_script=fx2.stub,
                expect_shader_manifest_sha256=fx2.expected_shader_sha(),
            )
            by_id2 = {c["id"]: c for c in checks2}
            self.assertFalse(complete2)
            self.assertFalse(by_id2["runtime.movies"]["ok"])

    def test_baseline_shape_reports_runtime_incomplete_but_nonblocking(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            root = base / "uroot"
            root.mkdir(parents=True)
            stub = base / "stub_validate_sb.py"
            stub.write_text(STUB_VALIDATOR, encoding="utf-8")
            fx = Fixture(root, stub)
            for name in V.SHADER_NAMES:
                fx.put(f"assets/shaders/{name}", f"sb-{name}".encode(), kind="shader")
            # prepared manifest only (no movie payloads / analysis / data)
            fx.put_json("assets/prepared_movies_manifest.json", {"videos": [{"output_relpath": f"movies/movie_{i:02d}.mp4"} for i in range(85)]})
            expect = fx.expected_shader_sha()
            checks, complete, _ = V.audit_runtime_staging(
                root, fx.staged, work_dir=base, validate_sb_script=stub, expect_shader_manifest_sha256=expect
            )
            self.assertFalse(complete)
            v = V.Verifier()
            for c in checks:
                v.check(c["id"], c["ok"], c["detail"], blocking=c["blocking"])
            V.apply_staging_mode(v.checks, "baseline")
            summary = v.summary()
            self.assertEqual(summary["blocking_failed"], 0, [c for c in v.checks if c["blocking"] and not c["ok"]])
            self.assertTrue(any(c["id"].startswith("runtime.") and not c["ok"] for c in v.checks))


class CliTests(unittest.TestCase):
    def test_cli_help(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(TOOL_DIR / "verify_staged_v21.py"), "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--release-dir", proc.stdout)
        self.assertIn("--staging-mode", proc.stdout)


if __name__ == "__main__":
    unittest.main()
