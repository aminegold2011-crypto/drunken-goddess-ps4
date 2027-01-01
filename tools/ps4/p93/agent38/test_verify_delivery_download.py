#!/usr/bin/env python3
"""Unit tests for agent-38 p93 fresh-download delivery verifier (stdlib only)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULE_PATH = HERE / "verify_delivery_download.py"
BRIDGE_JS = HERE / "gofile_wt_bridge.js"


def load_module():
    spec = importlib.util.spec_from_file_location("agent38_delivery", MODULE_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


m = load_module()


class TestParsing(unittest.TestCase):
    def test_parse_gofile_page(self):
        self.assertEqual(m.parse_gofile_page("https://gofile.io/d/izfkEH6A"), "izfkEH6A")
        self.assertEqual(m.parse_gofile_page("https://gofile.io/d/AbC123?foo=1"), "AbC123")
        self.assertEqual(m.parse_gofile_page("https://www.gofile.io/d/AbC123/"), "AbC123")

    def test_parse_gofile_page_rejects_other(self):
        for bad in ["https://example.com/d/abc", "https://gofile.io/", "izfkEH6A",
                    "https://gofile.io/d/", "http://evil-gofile.io/d/abc"]:
            with self.assertRaises(ValueError):
                m.parse_gofile_page(bad)

    def test_is_gofile_download_host(self):
        self.assertTrue(m.is_gofile_download_host("cold8.gofile.io"))
        self.assertTrue(m.is_gofile_download_host("store-na-phx-1.gofile.io"))
        self.assertTrue(m.is_gofile_download_host("gofile.io"))
        self.assertTrue(m.is_gofile_download_host("GOFILE.IO:443"))
        self.assertFalse(m.is_gofile_download_host("gofile.io.evil.com"))
        self.assertFalse(m.is_gofile_download_host(""))
        self.assertFalse(m.is_gofile_download_host("evilgofile.io"))

    def test_redact_url_drops_query(self):
        self.assertEqual(m.redact_url("https://cold8.gofile.io/download/web/id/x.pkg?token=secret"),
                         "https://cold8.gofile.io/download/web/id/x.pkg")


class TestLabels(unittest.TestCase):
    def test_final_good_names(self):
        for name in ["DrunkenGoddessReflux-v2.1.pkg",
                     "DrunkenGoddessReflux_PS4_v2.1_final.pkg",
                     "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                     "v2.1-release.pkg"]:
            self.assertEqual(m.final_name_problems(name), [], name)

    def test_final_rejects_test_interim_draft(self):
        for name in ["TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg",
                     "DrunkenGoddess-interim-v2.1.pkg",
                     "v2.1-DRAFT.pkg", "NOT-RELEASE.pkg", "TEST_ONLY.pkg?"]:
            probs = m.final_name_problems(name)
            self.assertTrue(probs, name)

    def test_final_rejects_split_parts(self):
        for name in ["pkg.part-aa", "pkg.part-ab.pkg", "pkg.part1.pkg", "pkg.part_01.pkg",
                     "release.part", "archive.001.pkg", "archive.002", "x.z01.pkg"]:
            probs = m.final_name_problems(name)
            self.assertTrue(any("split-part" in p or "does not end" in p for p in probs), (name, probs))

    def test_final_requires_pkg_suffix(self):
        self.assertTrue(any(".pkg" in p for p in m.final_name_problems("release.bin")))
        self.assertTrue(m.final_name_problems(""))
        self.assertTrue(any("directory" in p for p in m.final_name_problems("sub/dir/v2.1.pkg")))

    def test_interim_label(self):
        self.assertEqual(m.interim_name_problems("TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg"), [])
        self.assertTrue(m.interim_name_problems("DrunkenGoddessReflux-v2.1.pkg"))
        self.assertTrue(m.interim_name_problems("TEST-INCOMPLETE-NOT-RELEASE.part-aa.pkg"))

    def test_split_part_tokens(self):
        self.assertEqual(m.split_part_tokens("DrunkenGoddessReflux-v2.1.pkg"), [])
        self.assertIn("part-aa", m.split_part_tokens("DrunkenGoddessReflux-v2.1.pkg.part-aa"))
        self.assertIn(".001", m.split_part_tokens("release.pkg.001"))
        self.assertIn("part1", m.split_part_tokens("release.pkg.part1"))
        self.assertEqual(m.split_part_tokens("party-time-v2.1.pkg"), [])  # no false positive on 'party'


class TestIdentity(unittest.TestCase):
    def test_forbidden_prefixes(self):
        self.assertIsNotNone(m.sha_prefix_verdict(m.INTERIM_SHA256, "0" * 32))
        self.assertIsNotNone(m.sha_prefix_verdict("625189d9" + "0" * 56, "0" * 32))
        self.assertIsNotNone(m.sha_prefix_verdict("50899a05" + "0" * 56, "0" * 32))
        self.assertIsNotNone(m.sha_prefix_verdict("e68992e0" + "0" * 56, "0" * 32))
        self.assertIsNotNone(m.sha_prefix_verdict("9fa31ab5" + "0" * 56, "0" * 32))
        self.assertIsNotNone(m.sha_prefix_verdict("f" * 64, m.INTERIM_MD5))
        self.assertIsNone(m.sha_prefix_verdict("a" * 64, "b" * 32))

    def test_interim_pins(self):
        self.assertEqual(len(m.INTERIM_SHA256), 64)
        self.assertEqual(m.INTERIM_BYTES, 2783248384)
        self.assertEqual(len(m.INTERIM_MD5), 32)
        self.assertEqual(m.INTERIM_FILENAME, "TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg")
        self.assertEqual(m.INTERIM_CONTENT_CODE, "QvtaBV7M")


class TestSelection(unittest.TestCase):
    def test_single_file(self):
        children = [{"type": "file", "name": "v2.1.pkg"},
                    {"type": "folder", "name": "sub"}]
        self.assertEqual(m.select_single_delivery_file(children, "final")["name"], "v2.1.pkg")

    def test_multiple_files_ambiguous(self):
        children = [{"type": "file", "name": "pkg.part-aa"},
                    {"type": "file", "name": "pkg.part-ab"}]
        self.assertIsNone(m.select_single_delivery_file(children, "final"))

    def test_empty(self):
        self.assertIsNone(m.select_single_delivery_file([], "final"))


class TestChecksAndStream(unittest.TestCase):
    def test_checks_accounting(self):
        c = m.Checks()
        c.add("g", "a", True, "x")
        c.eq("g", "b", 1, 1)
        c.eq("g", "c", 1, 2)
        self.assertEqual(c.summary(), {"total": 3, "passed": 2, "failed": 1})
        self.assertEqual(len(c.failures()), 1)

    def test_stream_hash_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "f.bin"
            data = m.PKG_MAGIC + b"hello-world" * 1000
            p.write_bytes(data)
            out = m.stream_hash_file(p, chunk_size=64)
            self.assertEqual(out["bytes"], len(data))
            self.assertEqual(out["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(out["md5"], hashlib.md5(data).hexdigest())
            self.assertEqual(out["magic"], "7f434e54")

    def test_audit_delivery_metadata_matching(self):
        c = m.Checks()
        meta = {"downloadPage": "https://gofile.io/d/NEWCODE", "contentCode": "NEWCODE",
                "name": "DrunkenGoddessReflux-v2.1.pkg", "size": 10, "sha256": "a" * 64,
                "md5": "b" * 32, "label": "FINAL v2.1"}
        obs = {"bytes": 10, "sha256": "a" * 64, "md5": "b" * 32, "filename": "DrunkenGoddessReflux-v2.1.pkg"}
        resolved = {"content_code": "NEWCODE"}
        m.audit_delivery_metadata(c, meta, obs, resolved, "final")
        self.assertEqual(c.failures(), [], c.failures())

    def test_audit_delivery_metadata_mismatch(self):
        c = m.Checks()
        meta = {"downloadPage": "https://gofile.io/d/OTHER", "contentCode": "WRONG",
                "name": "TEST-INCOMPLETE-NOT-RELEASE-interim.pkg", "size": 11,
                "sha256": "c" * 64, "label": "TEST-INCOMPLETE-NOT-RELEASE"}
        obs = {"bytes": 10, "sha256": "a" * 64, "md5": "b" * 32,
               "filename": "DrunkenGoddessReflux-v2.1.pkg"}
        resolved = {"content_code": "NEWCODE"}
        m.audit_delivery_metadata(c, meta, obs, resolved, "final")
        self.assertGreaterEqual(len(c.failures()), 5)


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="agent38_delivery_test_"))
        self.good_bytes = m.PKG_MAGIC + b"\x00" * 4096
        self.good_sha = hashlib.sha256(self.good_bytes).hexdigest()
        self.good = self.tmp / "DrunkenGoddessReflux-v2.1.pkg"
        self.good.write_bytes(self.good_bytes)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, *args, local_file=None, payload_pins=False):
        out = self.tmp / "out.json"
        if out.exists():
            out.unlink()
        extra = [] if payload_pins else ["--no-payload-pins"]
        proc = subprocess.run([sys.executable, str(MODULE_PATH), "--local-file",
                               str(local_file or self.good), *args, *extra,
                               "--work-dir", str(self.tmp / "wd"), "--json-out", str(out),
                               "--quiet"], capture_output=True, text=True)
        report = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
        return proc, report

    def test_final_pass(self):
        proc, rep = self.run_cli("--mode", "final", "--expect-sha256", self.good_sha,
                                 "--expect-bytes", str(len(self.good_bytes)))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(rep["verdict"], "DELIVERY_DOWNLOAD_PASS")
        self.assertEqual(rep["summary"]["failed"], 0)

    def test_final_wrong_sha_fails(self):
        proc, rep = self.run_cli("--mode", "final", "--expect-sha256", "0" * 64,
                                 "--expect-bytes", str(len(self.good_bytes)))
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(rep["verdict"], "DELIVERY_DOWNLOAD_FAIL")
        names = [f["name"] for f in rep["failures"]]
        self.assertIn("sha256_matches_expected", names)

    def test_final_wrong_bytes_fails(self):
        proc, rep = self.run_cli("--mode", "final", "--expect-sha256", self.good_sha,
                                 "--expect-bytes", str(len(self.good_bytes) + 1))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("bytes_match_expected", [f["name"] for f in rep["failures"]])

    def test_final_forbidden_interim_identity_rejected(self):
        # A file whose bytes are not the interim but whose expectations are pinned to it
        # must still fail; and a filename with TEST-INTERIM markers must fail.
        bad = self.tmp / "TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg"
        bad.write_bytes(self.good_bytes)
        proc = subprocess.run([sys.executable, str(MODULE_PATH), "--local-file", str(bad),
                               "--mode", "final", "--expect-sha256", self.good_sha,
                               "--expect-bytes", str(len(self.good_bytes)),
                               "--work-dir", str(self.tmp / "wd"), "--quiet"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)

    def test_final_missing_expectations_rc2(self):
        proc, rep = self.run_cli("--mode", "final")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("expect-sha256", rep.get("error", ""))

    def test_final_bad_magic_fails(self):
        bad = self.tmp / "DrunkenGoddessReflux-v2.1.pkg"
        bad.write_bytes(b"NOTAPKG" + b"\x00" * 100)
        sha = hashlib.sha256(bad.read_bytes()).hexdigest()
        proc, rep = self.run_cli("--mode", "final", "--expect-sha256", sha,
                                 "--expect-bytes", str(bad.stat().st_size))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("pkg_magic_7f434e54", [f["name"] for f in rep["failures"]])

    def test_interim_local_tiny_file_fails_sha_pin(self):
        proc, rep = self.run_cli("--mode", "interim")
        self.assertEqual(proc.returncode, 1)
        names = [f["name"] for f in rep["failures"]]
        self.assertIn("sha256_matches_expected", names)

    def test_final_without_pkgtool_fails_payload_pins(self):
        # Fail closed: final mode without PkgTool extraction cannot prove the
        # crash-fix payload pins unless --no-payload-pins is explicit.
        out = self.tmp / "out_pins.json"
        proc = subprocess.run([sys.executable, str(MODULE_PATH), "--local-file", str(self.good),
                               "--mode", "final", "--expect-sha256", self.good_sha,
                               "--expect-bytes", str(len(self.good_bytes)),
                               "--work-dir", str(self.tmp / "wd"), "--json-out", str(out),
                               "--quiet"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertIn("pkgtool_required_for_payload_pins", [f["name"] for f in rep["failures"]])


class TestPayloadProfile(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="agent38_payload_test_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_uroot(self):
        profile = m.analyze_extracted_payload(self.tmp)
        self.assertFalse(profile["uroot_present"])
        c = m.Checks()
        m.audit_payload(c, profile, "final")
        self.assertEqual(c.summary()["failed"], 1)

    def test_counts_and_manifest_parse(self):
        uroot = self.tmp / "uroot"
        files = {
            "analysis/gameplay/other.json": b"{}",
            "movies/movie_00.mp4": b"m",
            "movies/prepared_movies_manifest.json": json.dumps({
                "schema": "dgps4.prepared-movies.v1", "policy": "uniform720",
                "summary": {"outputs": 85, "passed": 85, "failed": 0,
                            "output_bytes": 118386369, "pack_digest_sha256": "a" * 64},
                "videos": [{"index": 0}],
            }).encode(),
            "data/build_info.json": b"{}",
            "assets/shaders/clear.frag.sb": b"s",
            "assets/prepared_movies_manifest.json": b"{}",
            "assets/video/movie_00.mp4": b"v",
            "assets/packs/pack_00.bin": b"p",
            "assets/manifest.json": b"{}",
            "eboot.bin": b"e",
        }
        for rel, data in files.items():
            p = uroot / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        profile = m.analyze_extracted_payload(self.tmp)
        self.assertTrue(profile["uroot_present"])
        self.assertEqual(profile["extras_counts"],
                         {"analysis": 1, "movies": 2, "data": 1, "assets": 2})
        self.assertEqual(profile["extras_total"], 6)
        self.assertEqual(profile["asset_files"], 3)
        self.assertEqual(profile["total_files"], 10)
        self.assertEqual(len(profile["boot_pins"]), 3)
        self.assertTrue(all(p["absent"] and not p["ok"] for p in profile["boot_pins"]))
        self.assertEqual(len(profile["shaders"]), 7)
        self.assertEqual(len(profile["movie_manifests"]), 3)
        parsed = profile["movie_manifest_parsed"]
        self.assertEqual(parsed["policy"], "uniform720")
        self.assertEqual(parsed["outputs"], 85)
        self.assertEqual(parsed["failed"], 0)
        self.assertEqual(parsed["videos_len"], 1)

    def test_manifest_pin_classification(self):
        self.assertEqual(m.classify_uniform720_manifest(292017, m.UNIFORM720_MANIFEST_SHA256_ORIGINAL),
                         "a48-original-uniform720-4525faa9")
        self.assertEqual(m.classify_uniform720_manifest(292017, m.UNIFORM720_MANIFEST_SHA256_REGENERATED),
                         "agent12-regenerated-uniform720-370f53cf")
        self.assertIsNone(m.classify_uniform720_manifest(165744, m.STALE_MOVIE_MANIFEST_SHA256))
        self.assertIsNone(m.classify_uniform720_manifest(292017, "f" * 64))
        self.assertIsNone(m.classify_uniform720_manifest(292016, m.UNIFORM720_MANIFEST_SHA256_REGENERATED))
        self.assertEqual(m.classify_uniform720_manifest(292017, m.UNIFORM720_MANIFEST_SHA256_REGENERATED,
                                                        m.UNIFORM720_MANIFEST_SHA256_REGENERATED),
                         "expected:370f53cf05af")
        self.assertIsNone(m.classify_uniform720_manifest(292017, m.UNIFORM720_MANIFEST_SHA256_ORIGINAL,
                                                         m.UNIFORM720_MANIFEST_SHA256_REGENERATED))

    def _valid_manifest(self):
        videos = [{"index": i, "output": {"width": 1280, "height": 720}} for i in range(85)]
        return {
            "schema": "dgps4.prepared-movies.v1", "policy": "uniform720",
            "source_manifest": {"sha256": m.UNIFORM720_SOURCE_MANIFEST_SHA256, "videos": 85},
            "summary": {
                "inputs": 85, "outputs": 85, "passed": 85, "failed": 0, "escalated": 0,
                "actions": {"transcode": 85}, "output_resolutions": {"1280x720": 85},
                "output_video_profiles": {"High@L4.0": 85},
                "input_bytes": 484012981, "output_bytes": 118386369,
                "pack_digest_sha256": m.UNIFORM720_PACK_DIGEST,
            },
            "videos": videos,
        }

    def test_semantic_uniform720_problems(self):
        good = self._valid_manifest()
        self.assertEqual(m.semantic_uniform720_problems(good, 292017), [])
        self.assertTrue(m.semantic_uniform720_problems(good, 292016))
        for mutate in [
            lambda d: d.__setitem__("policy", "action"),
            lambda d: d["summary"].__setitem__("failed", 1),
            lambda d: d["summary"].__setitem__("actions", {"copy": 18, "transcode": 67}),
            lambda d: d["summary"].__setitem__("output_resolutions", {"1280x720": 66, "1920x1080": 18}),
            lambda d: d["summary"].__setitem__("output_bytes", 376766973),
            lambda d: d["summary"].__setitem__("pack_digest_sha256", "0" * 64),
            lambda d: d["source_manifest"].__setitem__("sha256", "0" * 64),
            lambda d: d["videos"][7]["output"].__setitem__("width", 1920),
            lambda d: d.__setitem__("videos", d["videos"][:84]),
        ]:
            bad = json.loads(json.dumps(good))
            mutate(bad)
            self.assertTrue(m.semantic_uniform720_problems(bad, 292017), bad.get("policy"))
        self.assertTrue(m.semantic_uniform720_problems(None, 292017))

    def test_semantic_regenerated_manifest_accepted_without_raw_pin(self):
        # A freshly regenerated manifest (run-volatile raw sha, e.g. a30/a40
        # 1251bc9d...) must pass via semantic invariants when no raw pin is forced.
        uroot = self.tmp / "uroot"
        payload = json.dumps(self._valid_manifest()).encode()
        for rel in m.MOVIE_MANIFEST_COPIES:
            p = uroot / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(payload)
        profile = m.analyze_extracted_payload(self.tmp)
        for man in profile["movie_manifests"]:
            # small synthetic payload is not 292,017 B -> cannot be accepted
            self.assertFalse(man["is_uniform720"])
            self.assertFalse(man["semantic_ok"])
        # Directly exercise the acceptance rule with a synthetic 292,017-byte size.
        self.assertIsNone(m.classify_uniform720_manifest(292017, "ab" * 32))
        self.assertEqual(m.semantic_uniform720_problems(self._valid_manifest(), 292017), [])

    def test_eboot_host_shader_path_classification(self):
        uroot = self.tmp / "uroot"
        uroot.mkdir(parents=True)
        eb = uroot / "eboot.bin"
        marker = b"C:/dgps4-a30/work/p93/interim_out/drunken_goddess.elf"

        def profile_for(payload: bytes):
            eb.write_bytes(bytes.fromhex("4f153d1d") + b"\x00" + marker + b"\x00" + payload)
            return m.analyze_extracted_payload(self.tmp)

        bad = profile_for(b"\x00C:/Program Files/Git/app0/assets/shaders\x00")
        info = bad["eboot"]
        self.assertEqual(info["magic"], "4f153d1d")
        self.assertTrue(info["bad_git_shader_path_present"])
        self.assertEqual(info["drive_qualified_app0_shader_path_count"], 1)
        self.assertFalse(info["clean_app0_shader_default_token_present"])
        c = m.Checks()
        m.audit_payload(c, bad, "final")
        eboot_checks = {i["name"]: i["ok"] for i in c.items if i["name"].startswith("eboot_")}
        self.assertFalse(eboot_checks["eboot_clean_app0_shader_default_token"])
        self.assertFalse(eboot_checks["eboot_no_host_shader_path"])
        c2 = m.Checks()
        m.audit_payload(c2, bad, "interim")
        self.assertIn("interim_repro_eboot_bad_host_shader_path", [i["name"] for i in c2.items if i["ok"]])

        good = profile_for(b"\x00/app0/assets/shaders\x00")
        info = good["eboot"]
        self.assertFalse(info["bad_git_shader_path_present"])
        self.assertEqual(info["drive_qualified_app0_shader_path_count"], 0)
        self.assertTrue(info["clean_app0_shader_default_token_present"])
        self.assertEqual(info["c_drive_token_count"], 1)  # create-fself source path only
        c3 = m.Checks()
        m.audit_payload(c3, good, "final")
        eboot_checks = {i["name"]: i["ok"] for i in c3.items if i["name"].startswith("eboot_")}
        self.assertTrue(all(eboot_checks.values()), eboot_checks)

    def test_final_audit_fails_on_unpinned_payload(self):
        uroot = self.tmp / "uroot"
        uroot.mkdir(parents=True)
        (uroot / "eboot.bin").write_bytes(b"e")
        profile = m.analyze_extracted_payload(self.tmp)
        c = m.Checks()
        m.audit_payload(c, profile, "final")
        # Every final payload invariant must fail on an empty/unpinned payload.
        self.assertGreaterEqual(c.summary()["failed"], 12)
        names = [f["name"] for f in c.failures()]
        self.assertIn("boot_pins_verified_count", names)
        self.assertIn("shaders_verified_count", names)
        self.assertIn("movie_manifest_copies_uniform720_count", names)
        self.assertIn("extras_total", names)


class TestWtBridge(unittest.TestCase):
    def setUp(self):
        self.node = shutil.which("node")
        self.tmp = Path(tempfile.mkdtemp(prefix="agent38_wt_test_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bridge_with_synthetic_script(self):
        if not self.node:
            self.skipTest("node not installed")
        script = self.tmp / "wt_synth.js"
        script.write_text("function generateWT(t){ return 'a'.repeat(32) + (t.length===4?'b'.repeat(32):'c'.repeat(32)); }\n",
                          encoding="utf-8")
        proc = subprocess.run([self.node, str(BRIDGE_JS), str(script), "tok1", "UA", "en-US"],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "a" * 32 + "b" * 32)

    def test_bridge_missing_generate_fails(self):
        if not self.node:
            self.skipTest("node not installed")
        script = self.tmp / "wt_bad.js"
        script.write_text("var x = 1;\n", encoding="utf-8")
        proc = subprocess.run([self.node, str(BRIDGE_JS), str(script), "tok1"],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("generateWT", proc.stderr)

    def test_bridge_does_not_leak_token_on_error(self):
        if not self.node:
            self.skipTest("node not installed")
        script = self.tmp / "wt_throw.js"
        script.write_text("function generateWT(t){ throw new Error('boom'); }\n", encoding="utf-8")
        proc = subprocess.run([self.node, str(BRIDGE_JS), str(script), "SECRET_TOKEN_123"],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("SECRET_TOKEN_123", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
