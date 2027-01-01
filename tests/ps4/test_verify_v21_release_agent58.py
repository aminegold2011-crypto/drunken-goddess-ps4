#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/verify_v21_release_agent58.py (p93 helper agent-58).

Run:
  python -m pytest -q tests/ps4/test_verify_v21_release_agent58.py
  python -m unittest discover -s tests/ps4 -p "test_verify_v21_release_agent58.py"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GATE_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(GATE_DIR) not in sys.path:
    sys.path.insert(0, str(GATE_DIR))

import verify_v21_release_agent58 as v  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def valid_manifest() -> dict:
    pkg = b"\x7fCNT" + bytes(596)
    return {
        "schema": "dg.ps4-release-split/1",
        "generated_utc": "2026-12-30T00:00:00Z",
        "package": {
            "name": v.PKG_NAME,
            "bytes": len(pkg),
            "sha256": sha(pkg),
            "magic": "7f434e54",
        },
        "split": {
            "chunk_bytes": 300,
            "part_size_limit_bytes": v.MAX_ASSET_BYTES,
            "part_count": 2,
        },
        "parts": [
            {"name": v.PKG_NAME + ".part-aa", "bytes": 300, "sha256": sha(pkg[:300])},
            {"name": v.PKG_NAME + ".part-ab", "bytes": 300, "sha256": sha(pkg[300:])},
        ],
        "files": [
            {"name": "package-report.json", "bytes": 10, "sha256": sha(b"0123456789")},
            {"name": "build-info.txt", "bytes": 10, "sha256": sha(b"abcdefghij")},
            {"name": "reproduce.sh", "bytes": 10, "sha256": sha(b"klmnopqrst")},
        ],
    }


def valid_api() -> dict:
    assets = []
    for i, name in enumerate(("release-manifest.json", "package-report.json", "build-info.txt",
                              "reproduce.sh", "SHA256SUMS.txt", v.PKG_NAME + ".part-aa",
                              v.PKG_NAME + ".part-ab")):
        assets.append({
            "id": 1000 + i,
            "name": name,
            "size": 10,
            "state": "uploaded",
            "digest": "sha256:" + sha(name.encode()),
            "browser_download_url": "https://github.com/aminegold2011-crypto/"
                                    "drunken-goddess-ps4/releases/download/x/" + name,
        })
    return {
        "id": 999999,
        "tag_name": "ps4-fake-pkg-v2.1",
        "draft": False,
        "prerelease": True,
        "name": "v2.1",
        "assets": assets,
    }


class TestPureHelpers(unittest.TestCase):
    def test_part_suffix_sequence(self) -> None:
        self.assertEqual(v.part_suffix(0), "aa")
        self.assertEqual(v.part_suffix(1), "ab")
        self.assertEqual(v.part_suffix(25), "az")
        self.assertEqual(v.part_suffix(26), "ba")
        self.assertEqual(v.part_suffix(675), "zz")
        self.assertEqual(v.expected_part_name("A.pkg", 27), "A.pkg.part-bb")
        with self.assertRaises(ValueError):
            v.part_suffix(-1)

    def test_parse_build_info(self) -> None:
        info = v.parse_build_info(
            "# comment\n\na=1\nelf_sha256=ABC\nbad line\nempty=\n")
        self.assertEqual(info, {"a": "1", "elf_sha256": "ABC", "empty": ""})

    def test_parse_sha256sums_valid_and_invalid(self) -> None:
        d1, d2 = "a" * 64, "B" * 64
        entries, errors = v.parse_sha256sums(
            f"# header\n{d1}  file-one.bin\n{d2} *./file-two\n\n")
        self.assertEqual(errors, [])
        self.assertEqual(entries, [(d1, "file-one.bin"), (d2.lower(), "file-two")])
        _entries, errors = v.parse_sha256sums(
            "not-a-hash  x\n" + "c" * 64 + "  ../evil\n" + "d" * 64 + "  ok\n")
        self.assertEqual(len(errors), 2)

    def test_inner_staged_files_excludes_header_entries(self) -> None:
        report = {
            "staging": {
                "files": [
                    {"path": "eboot.bin", "kind": "app", "bytes": 10, "sha256": "a" * 64},
                    {"path": "sce_sys/icon0.png", "kind": "icon", "header_entry": True,
                     "bytes": 10, "sha256": "b" * 64},
                    {"path": "sce_sys/param.sfo", "kind": "generated-sfo", "header_entry": True,
                     "bytes": 10, "sha256": "c" * 64},
                    {"path": "assets/shaders/clear.frag.sb", "kind": "shader",
                     "bytes": 240, "sha256": "d" * 64},
                ]
            }
        }
        inner = v.inner_staged_files(report)
        self.assertEqual([r["path"] for r in inner],
                         ["eboot.bin", "assets/shaders/clear.frag.sb"])
        self.assertEqual(v.inner_staged_files({}), [])

    def _shader_manifest(self, names: list[str]) -> dict:
        return {
            "schema": 1,
            "target": "base",
            "gnm_target_mode": 1,
            "shaders": [
                {"file": name, "size": 100 + i, "sha256": f"{i + 1:064x}"}
                for i, name in enumerate(names)
            ],
        }

    def test_parse_shader_manifest_7_with_scene3d(self) -> None:
        names = list(v.SHADER_NAMES) + ["dg_scene3d.frag.sb", "dg_scene3d.vert.sb"]
        got = v.parse_shader_manifest(self._shader_manifest(names))
        self.assertEqual(set(got), set(names))
        self.assertEqual(got["dg_scene3d.frag.sb"], f"{6:064x}")

    def test_parse_shader_manifest_rejects_unsafe_schema_target_missing(self) -> None:
        names = list(v.SHADER_NAMES) + ["dg_scene3d.frag.sb"]
        bad_schema = self._shader_manifest(names)
        bad_schema["schema"] = 2
        with self.assertRaises(ValueError):
            v.parse_shader_manifest(bad_schema)
        bad_target = self._shader_manifest(names)
        bad_target["gnm_target_mode"] = 2
        with self.assertRaises(ValueError):
            v.parse_shader_manifest(bad_target)
        with self.assertRaises(ValueError):
            v.parse_shader_manifest(self._shader_manifest(list(v.SHADER_NAMES)[:-1]))
        bad_name = self._shader_manifest(list(v.SHADER_NAMES) + ["../escape.sb"])
        with self.assertRaises(ValueError):
            v.parse_shader_manifest(bad_name)
        bad_hash = self._shader_manifest(names)
        bad_hash["shaders"][0]["sha256"] = "not-a-hash"
        with self.assertRaises(ValueError):
            v.parse_shader_manifest(bad_hash)

    def test_normalize_expected_shader_hashes_accepts_flat_and_manifest(self) -> None:
        flat = {name: f"{i + 1:064x}" for i, name in enumerate(v.SHADER_NAMES)}
        self.assertEqual(v.normalize_expected_shader_hashes(flat), flat)
        manifest = self._shader_manifest(list(v.SHADER_NAMES) + ["dg_scene3d.vert.sb"])
        got = v.normalize_expected_shader_hashes(manifest)
        self.assertIn("dg_scene3d.vert.sb", got)
        with self.assertRaises(ValueError):
            v.normalize_expected_shader_hashes({})

    def test_extract_shader_expectations_are_dynamic_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "uroot"
            (root / "assets" / "shaders").mkdir(parents=True)
            names = list(v.SHADER_NAMES) + ["dg_scene3d.frag.sb", "dg_scene3d.vert.sb"]
            expected = {}
            for i, name in enumerate(names):
                data = f"shader-{i}".encode()
                (root / "assets" / "shaders" / name).write_bytes(data)
                expected[name] = sha(data)
            report = {"staging": {"extras": []}, "app": {}}
            checks = v.Checks()
            v.verify_extracted_tree(checks, root, report, None, expected, {})
            items = {c["id"]: c for c in checks.items}
            self.assertTrue(items["pkg.shaders.all_present"]["ok"])
            self.assertTrue(items["pkg.shaders.count"]["ok"])
            self.assertTrue(items["pkg.shaders.names"]["ok"])
            self.assertTrue(items["pkg.shader.expected.dg_scene3d.vert.sb"]["ok"])
            # A changed shader byte must fail the pinned expectation.
            (root / "assets" / "shaders" / "dg_scene3d.vert.sb").write_bytes(b"tampered")
            checks2 = v.Checks()
            v.verify_extracted_tree(checks2, root, report, None, expected, {})
            items2 = {c["id"]: c for c in checks2.items}
            self.assertFalse(items2["pkg.shader.expected.dg_scene3d.vert.sb"]["ok"])
            # Missing expected extra shader must fail count/presence.
            (root / "assets" / "shaders" / "dg_scene3d.vert.sb").unlink()
            checks3 = v.Checks()
            v.verify_extracted_tree(checks3, root, report, None, expected, {})
            items3 = {c["id"]: c for c in checks3.items}
            self.assertFalse(items3["pkg.shaders.all_present"]["ok"])
            self.assertFalse(items3["pkg.shaders.count"]["ok"])
            self.assertFalse(items3["pkg.shader.expected.dg_scene3d.vert.sb"]["ok"])

    def test_resolve_repo_relative(self) -> None:
        abs_path = Path(__file__).resolve()
        self.assertEqual(v.resolve_repo_relative(str(abs_path)), abs_path)
        repo_root = Path(__file__).resolve().parents[2]
        self.assertEqual(v.resolve_repo_relative("analysis/bundle_v2"),
                         repo_root / "analysis" / "bundle_v2")
        # Unknown relative paths fall back to the repo root, never IndexError.
        self.assertEqual(v.resolve_repo_relative("does/not/exist"),
                         repo_root / "does" / "not" / "exist")
        # A relative path found under CWD (but not under the script's repo root)
        # resolves against CWD -- standalone verifier copy behavior.
        with tempfile.TemporaryDirectory() as tmp:
            cwd_file = Path(tmp) / "some" / "file.txt"
            cwd_file.parent.mkdir(parents=True)
            cwd_file.write_text("x", encoding="utf-8")
            old = Path.cwd()
            try:
                import os
                os.chdir(tmp)
                self.assertEqual(v.resolve_repo_relative("some/file.txt"), cwd_file)
            finally:
                os.chdir(old)

    def test_embedded_elf_path_candidates(self) -> None:
        p = "C:/dgps4-a51/v21/out/drunken_goddess.elf"
        eboot = b"\x4f\x15\x3d\x1d" + b"junk" + p.encode() + b"\x00tail"
        # Report path variants (backslash form) are found and preferred.
        cands = v.embedded_elf_path_candidates(
            eboot, "C:\\dgps4-a51\\v21\\out\\drunken_goddess.elf")
        self.assertEqual(cands[0], p)
        # Scan fallback when the report path has a different directory.
        cands2 = v.embedded_elf_path_candidates(eboot, "D:/elsewhere/drunken_goddess.elf")
        self.assertIn(p, cands2)
        self.assertEqual(v.embedded_elf_path_candidates(b"no paths", None), [])

    def test_normalize_embedded_fself_positive_and_negative(self) -> None:
        p = "C:/dgps4-a51/v21/out/drunken_goddess.elf"
        prefix = "C:/d58/"
        pad = "a" * (len(p) - len(prefix) - 1 - len("drunken_goddess.elf"))
        q1 = prefix + pad + "/drunken_goddess.elf"
        q2 = prefix + ("b" * len(pad)) + "/drunken_goddess.elf"
        self.assertEqual(len(q1), len(p))
        body = b"ELF-BODY-" + b"x" * 64
        o1 = body[:20] + q1.encode() + body[20:]
        o2 = body[:20] + q2.encode() + body[20:]
        d1, d2 = hashlib.sha256(o1).digest(), hashlib.sha256(o2).digest()
        e1 = b"FSELF" + q1.encode() + b"|" + d1 + b"|end"
        e2 = b"FSELF" + q2.encode() + b"|" + d2 + b"|end"
        proof = v.normalize_embedded_fself(o1, e1, o2, e2, q1, q2, p)
        o_cand = body[:20] + p.encode() + body[20:]
        d_cand = hashlib.sha256(o_cand).digest()
        e_cand = b"FSELF" + p.encode() + b"|" + d_cand + b"|end"
        self.assertEqual(proof["oelf_sha256"], sha(o_cand))
        self.assertEqual(proof["eboot_sha256"], sha(e_cand))
        self.assertEqual(proof["input_path"], p)
        # Any dependence beyond the literal path / oelf digest is rejected.
        with self.assertRaises(ValueError):
            v.normalize_embedded_fself(o1, e1, o2 + b"x", e2, q1, q2, p)
        with self.assertRaises(ValueError):
            v.normalize_embedded_fself(o1, e1, o2, e2[:-1] + b"X", q1, q2, p)
        with self.assertRaises(ValueError):
            v.normalize_embedded_fself(o1, e1, o2, e2, q1, q2, p + "x")
        dup = q1.encode() + q1.encode() + q2.encode()
        with self.assertRaises(ValueError):
            v.normalize_embedded_fself(dup, e1, o2, e2, q1, q2, p)

    def test_is_helpers(self) -> None:
        self.assertTrue(v.is_hash("a" * 64))
        self.assertFalse(v.is_hash("A" * 64))
        self.assertFalse(v.is_hash("a" * 63))
        self.assertTrue(v.is_safe_name("part-aa.pkg"))
        self.assertFalse(v.is_safe_name("../x"))
        self.assertFalse(v.is_safe_name("a/b"))
        self.assertFalse(v.is_safe_name(".."))
        self.assertTrue(v.is_int(3))
        self.assertFalse(v.is_int(True))


class TestReleaseManifest(unittest.TestCase):
    def test_valid_manifest(self) -> None:
        parsed = v.parse_release_manifest(valid_manifest())
        self.assertEqual(parsed["package"]["name"], v.PKG_NAME)
        self.assertEqual(len(parsed["parts"]), 2)
        self.assertEqual(len(parsed["files"]), 3)

    def test_rejects_bad_schema(self) -> None:
        m = valid_manifest()
        m["schema"] = "other"
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)

    def test_rejects_bad_part_name(self) -> None:
        m = valid_manifest()
        m["parts"][1]["name"] = v.PKG_NAME + ".part-ac"
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)

    def test_rejects_nonfinal_short_part(self) -> None:
        m = valid_manifest()
        m["parts"][0]["bytes"] = 299
        m["package"]["bytes"] = 599
        m["split"]["part_count"] = 2
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)

    def test_rejects_part_over_limit(self) -> None:
        m = valid_manifest()
        m["split"]["chunk_bytes"] = v.MAX_ASSET_BYTES + 1
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)

    def test_rejects_size_sum_mismatch(self) -> None:
        m = valid_manifest()
        m["package"]["bytes"] += 1
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)

    def test_rejects_missing_required_meta(self) -> None:
        m = valid_manifest()
        m["files"] = m["files"][:2]
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)

    def test_rejects_duplicate_file_entry(self) -> None:
        m = valid_manifest()
        m["files"].append(dict(m["files"][0]))
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)

    def test_rejects_pkg_named_in_files(self) -> None:
        m = valid_manifest()
        m["files"][0]["name"] = v.PKG_NAME
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m)


class TestReleaseApi(unittest.TestCase):
    def test_valid(self) -> None:
        parsed = v.parse_release_api(valid_api(), "ps4-fake-pkg-v2.1")
        self.assertEqual(parsed["id"], 999999)
        self.assertEqual(len(parsed["assets"]), 7)

    def test_rejects_tag_mismatch(self) -> None:
        with self.assertRaises(ValueError):
            v.parse_release_api(valid_api(), "ps4-fake-pkg-v2.0")

    def test_rejects_draft(self) -> None:
        raw = valid_api()
        raw["draft"] = True
        with self.assertRaises(ValueError):
            v.parse_release_api(raw, "ps4-fake-pkg-v2.1")

    def test_rejects_unsafe_name(self) -> None:
        raw = valid_api()
        raw["assets"][0]["name"] = "../evil"
        with self.assertRaises(ValueError):
            v.parse_release_api(raw, "ps4-fake-pkg-v2.1")

    def test_rejects_duplicate_name(self) -> None:
        raw = valid_api()
        raw["assets"].append(dict(raw["assets"][0]))
        with self.assertRaises(ValueError):
            v.parse_release_api(raw, "ps4-fake-pkg-v2.1")

    def test_rejects_oversize_and_bad_state_and_digest(self) -> None:
        raw = valid_api()
        raw["assets"][0]["size"] = v.MAX_ASSET_BYTES + 1
        with self.assertRaises(ValueError):
            v.parse_release_api(raw, "ps4-fake-pkg-v2.1")
        raw = valid_api()
        raw["assets"][0]["state"] = "starter"
        with self.assertRaises(ValueError):
            v.parse_release_api(raw, "ps4-fake-pkg-v2.1")
        raw = valid_api()
        raw["assets"][0]["digest"] = "md5:abc"
        with self.assertRaises(ValueError):
            v.parse_release_api(raw, "ps4-fake-pkg-v2.1")


class TestVerdict(unittest.TestCase):
    def test_pass(self) -> None:
        checks = v.Checks()
        checks.add("pkg", "a", True, "")
        self.assertEqual(v._verdict(checks), ("PASS", 0, True))

    def test_old_runtime_only_final_failures(self) -> None:
        checks = v.Checks()
        checks.add("pkg", "a", True, "")
        checks.add("final", "elf.sha", False, "old ELF")
        self.assertEqual(v._verdict(checks), ("OLD_RUNTIME", 3, False))

    def test_fail_on_non_final_failure(self) -> None:
        checks = v.Checks()
        checks.add("final", "elf.sha", False, "old ELF")
        checks.add("report", "schema", False, "bad")
        self.assertEqual(v._verdict(checks), ("FAIL", 1, False))

    def test_create_fself_proof_only_failure_is_fail_not_old_runtime(self) -> None:
        checks = v.Checks()
        checks.add("final", "elf.report_sha256_expected", True, "")
        checks.add("final", "elf.create_fself.reproduced", False, "path staging failed")
        self.assertEqual(v._verdict(checks), ("FAIL", 1, False))

    def test_summary_groups(self) -> None:
        checks = v.Checks()
        checks.add("a", "1", True, "")
        checks.add("a", "2", False, "")
        s = checks.summary()
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["passed"], 1)
        self.assertEqual(s["failed"], 1)
        self.assertEqual(s["groups"]["a"], {"total": 2, "passed": 1, "failed": 1})


class TestExpectedElf(unittest.TestCase):
    def make_args(self, **kw: object) -> argparse.Namespace:
        base = {"expected_elf_sha256": None, "expected_elf_bytes": None,
                "p92_evidence": None}
        base.update(kw)
        return argparse.Namespace(**base)

    def test_cli(self) -> None:
        digest = "1" * 64
        sha_out, size, source = v.load_expected_elf(
            self.make_args(expected_elf_sha256=digest.upper(), expected_elf_bytes=1234))
        self.assertEqual(sha_out, digest)
        self.assertEqual(size, 1234)
        self.assertEqual(source, "cli")

    def test_rejects_v20_elf(self) -> None:
        with self.assertRaises(SystemExit):
            v.load_expected_elf(self.make_args(expected_elf_sha256=v.V20_ELF_SHA256))

    def test_requires_elf(self) -> None:
        with self.assertRaises(SystemExit):
            v.load_expected_elf(self.make_args())

    def test_rejects_bad_hash_and_size(self) -> None:
        with self.assertRaises(SystemExit):
            v.load_expected_elf(self.make_args(expected_elf_sha256="xyz"))
        with self.assertRaises(SystemExit):
            v.load_expected_elf(self.make_args(expected_elf_sha256="2" * 64,
                                               expected_elf_bytes=0))

    def test_evidence_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "p92.json"
            p.write_text(json.dumps({
                "summary": {"elf_sha256": "3" * 64, "elf_bytes": 4321},
                "old": {"elf_sha256": v.V20_ELF_SHA256},
            }), encoding="utf-8")
            sha_out, size, source = v.load_expected_elf(self.make_args(p92_evidence=str(p)))
            self.assertEqual(sha_out, "3" * 64)
            self.assertEqual(size, 4321)
            self.assertIn("p92.json", source)


class TestForbiddenIdentitiesAndTokenScan(unittest.TestCase):
    def test_scan_elf_tokens_clean_and_host_mangled(self) -> None:
        clean = b"\x7fELF" + b"\x00" * 16 + b"\x00/app0/assets/shaders\x00" + b"\x00" * 8
        scan = v.scan_elf_tokens(clean)
        self.assertTrue(scan["shader_literal_ok"])
        self.assertEqual(scan["forbidden_host_tokens"], {})
        self.assertEqual(scan["shader_literal_count"], 1)
        bad = (b"\x7fELF" + b"\x00" * 16
               + b"C:/Program Files/Git/app0/assets/shaders\x00")
        scan = v.scan_elf_tokens(bad)
        self.assertFalse(scan["shader_literal_ok"])
        self.assertTrue(scan["forbidden_host_tokens"])
        self.assertIn("shader_literal_nul_wrapped_count", scan)
        # Duplicated shader literals are also rejected (must be a single NUL-wrapped copy).
        dup = clean + b"\x00/app0/assets/shaders\x00"
        scan = v.scan_elf_tokens(dup)
        self.assertFalse(scan["shader_literal_ok"])
        self.assertEqual(scan["shader_literal_count"], 2)

    def test_forbidden_pins_are_recorded_and_stale_pin_allowed_for_verdict(self) -> None:
        stale = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
        bad = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
        self.assertIn(stale, v.FORBIDDEN_ELF_SHA256)
        self.assertIn(bad, v.FORBIDDEN_ELF_SHA256)
        self.assertIn("14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82",
                      v.FORBIDDEN_PKG_SHA256)
        # Stale/defective ELF pins are accepted by load_expected_elf so the
        # verifier can emit OLD_RUNTIME (exit 3) instead of crashing; the
        # `final` group checks then fail on elf.expected_not_forbidden.
        args = argparse.Namespace(expected_elf_sha256=stale, expected_elf_bytes=7950664,
                                  p92_evidence=None)
        got, size, _ = v.load_expected_elf(args)
        self.assertEqual(got, stale)
        self.assertEqual(size, 7950664)
        # The v2.0/p21 pin remains an immediate hard refusal (existing behavior).
        with self.assertRaises(SystemExit):
            v.load_expected_elf(argparse.Namespace(
                expected_elf_sha256=v.V20_ELF_SHA256, expected_elf_bytes=None,
                p92_evidence=None))


class TestFailClosedCli(unittest.TestCase):
    def test_incomplete_local_dir_fails_closed(self) -> None:
        """An empty/missing release dir must not PASS and must report failures."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            release = root / "release"
            release.mkdir()
            (release / "readme.txt").write_text("junk", encoding="utf-8")
            out = root / "out.json"
            rc = v.main([
                "--expected-elf-sha256", "4" * 64, "--local-release-dir", str(release),
                "--offline", "--skip-pkgtool", "--work-dir", str(root / "work"),
                "--json-out", str(out),
            ])
            self.assertEqual(rc, 1)
            result = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertEqual(result["exit_code"], 1)
            self.assertFalse(result["final_elf_embedded"])
            self.assertGreater(len(result["failures"]), 5)
            self.assertEqual(result["mode"], "local-offline")

    def test_live_missing_token_api_failure_fails_closed(self) -> None:
        """Live mode against a nonexistent tag must fail (not PASS) with API failure."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.json"
            # Use a bogus repo slug so the request cannot accidentally hit the real repo.
            rc = v.main([
                "--expected-elf-sha256", "5" * 64, "--tag", "ps4-fake-pkg-does-not-exist",
                "--repo-slug", "dgps4-unit-test/no-such-repo-xyz",
                "--work-dir", str(Path(tmp) / "work"), "--json-out", str(out),
            ])
            self.assertEqual(rc, 1)
            result = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(any(f["id"] == "api.fetch" for f in result["failures"]))

    def test_help_exits_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(GATE_DIR / "verify_v21_release_agent58.py"), "--help"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("ps4-fake-pkg-v2.1", proc.stdout)


def _mp4_with_tkhd(width: int, height: int, pad: int = 0) -> bytes:
    """Minimal ISO-BMFF bytes with ftyp + moov/trak/tkhd(w,h) + free pad."""
    import struct

    def box(typ: bytes, payload: bytes) -> bytes:
        return struct.pack(">I4s", 8 + len(payload), typ) + payload

    tkhd_payload = b"\x00" * (84 - 8) + struct.pack(">II", width << 16, height << 16)
    mvhd = box(b"mvhd", b"\x00" * 16)
    trak = box(b"trak", box(b"tkhd", tkhd_payload))
    moov = box(b"moov", mvhd + trak)
    return box(b"ftyp", b"isom\x00\x00\x02\x00") + moov + box(b"free", b"\x00" * pad)


class TestFullFileManifest(unittest.TestCase):
    def _full_manifest(self) -> dict:
        pkg = b"\x7fCNT" + bytes(596)
        m = valid_manifest()
        m["package"].update({"bytes": len(pkg), "sha256": sha(pkg)})
        m.pop("split")
        m.pop("parts")
        return m

    def test_accepts_no_split_full_file_manifest(self) -> None:
        parsed = v.parse_release_manifest(self._full_manifest(), allow_full_file=True)
        self.assertTrue(parsed["split"]["full_file"])
        self.assertEqual(parsed["split"]["part_count"], 0)
        self.assertEqual(parsed["parts"], [])

    def test_accepts_single_full_part_equal_to_package(self) -> None:
        m = self._full_manifest()
        m["split"] = {"chunk_bytes": 10**12, "part_size_limit_bytes": 10**12, "part_count": 1}
        m["parts"] = [{"name": v.PKG_NAME, "bytes": m["package"]["bytes"],
                       "sha256": m["package"]["sha256"]}]
        parsed = v.parse_release_manifest(m, allow_full_file=True)
        self.assertTrue(parsed["split"]["full_file"])
        self.assertEqual(parsed["parts"][0]["name"], v.PKG_NAME)

    def test_accepts_zero_part_split(self) -> None:
        m = self._full_manifest()
        m["split"] = {"chunk_bytes": 300, "part_size_limit_bytes": 1000, "part_count": 0}
        m["parts"] = []
        parsed = v.parse_release_manifest(m, allow_full_file=True)
        self.assertEqual(parsed["split"]["part_count"], 0)

    def test_rejects_single_part_with_different_sha(self) -> None:
        m = self._full_manifest()
        m["split"] = {"chunk_bytes": 10**12, "part_size_limit_bytes": 10**12, "part_count": 1}
        m["parts"] = [{"name": v.PKG_NAME, "bytes": m["package"]["bytes"],
                       "sha256": "0" * 64}]
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m, allow_full_file=True)

    def test_full_file_mode_rejects_split_parts(self) -> None:
        with self.assertRaises(ValueError):
            v.parse_release_manifest(valid_manifest(), allow_full_file=True)

    def test_default_mode_rejects_no_split_manifest(self) -> None:
        with self.assertRaises(ValueError):
            v.parse_release_manifest(self._full_manifest())

    def _single_manifest(self) -> dict:
        pkg = b"\x7fCNT" + bytes(596)
        return {
            "schema": "dg.ps4-release-single/1",
            "generated_utc": "2027-01-01T00:55:25Z",
            "package": {"name": v.PKG_NAME, "bytes": len(pkg),
                        "sha256": sha(pkg), "magic": "7f434e54"},
            "files": [
                {"name": "package-report.json", "bytes": 10, "sha256": sha(b"0123456789")},
                {"name": "build-info.txt", "bytes": 10, "sha256": sha(b"abcdefghij")},
                {"name": "reproduce.sh", "bytes": 10, "sha256": sha(b"klmnopqrst")},
            ],
        }

    def test_accepts_single_file_schema_only_in_full_file_mode(self) -> None:
        parsed = v.parse_release_manifest(self._single_manifest(), allow_full_file=True)
        self.assertEqual(parsed["schema"], v.RELEASE_SCHEMA_SINGLE)
        self.assertTrue(parsed["single_file"])
        self.assertEqual(parsed["parts"], [])
        self.assertEqual(parsed["split"]["part_count"], 0)
        self.assertTrue(parsed["split"]["full_file"])
        # Split release mode must not accept the single-file schema (fail closed).
        with self.assertRaises(ValueError):
            v.parse_release_manifest(self._single_manifest())

    def test_single_file_schema_rejects_split_object_or_parts(self) -> None:
        m = self._single_manifest()
        m["split"] = {"chunk_bytes": 300, "part_size_limit_bytes": 1000, "part_count": 0}
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m, allow_full_file=True)
        m = self._single_manifest()
        m["parts"] = [{"name": v.PKG_NAME + ".part-aa", "bytes": 10, "sha256": "a" * 64}]
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m, allow_full_file=True)
        m = self._single_manifest()
        m["parts"] = []
        parsed = v.parse_release_manifest(m, allow_full_file=True)
        self.assertEqual(parsed["parts"], [])
        # Unknown schema is still rejected.
        m = self._single_manifest()
        m["schema"] = "dg.ps4-release-single/2"
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m, allow_full_file=True)

    def test_single_file_schema_requires_metadata_and_matching_package(self) -> None:
        m = self._single_manifest()
        m["files"] = [f for f in m["files"] if f["name"] != "reproduce.sh"]
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m, allow_full_file=True)
        m = self._single_manifest()
        m["package"]["sha256"] = "0" * 64
        m["package"]["bytes"] = -1
        with self.assertRaises(ValueError):
            v.parse_release_manifest(m, allow_full_file=True)


class TestRuntimeStaging(unittest.TestCase):
    def test_file_info_digests(self) -> None:
        import hashlib as hl
        import tempfile as tf
        with tf.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.bin"
            data = b"\x7fCNT" + bytes(100)
            p.write_bytes(data)
            got = v.file_info_digests(p)
            self.assertEqual(got["bytes"], len(data))
            self.assertEqual(got["sha256"], hl.sha256(data).hexdigest())
            self.assertEqual(got["md5"], hl.md5(data).hexdigest())
            self.assertEqual(got["magic"], "7f434e54")

    def test_mp4_tkhd_dimensions(self) -> None:
        self.assertEqual(v.mp4_tkhd_dimensions(_mp4_with_tkhd(1280, 720)),
                         (1280.0, 720.0))
        self.assertIsNone(v.mp4_tkhd_dimensions(b"not an mp4"))

    def test_verify_runtime_movies_positive_and_mismatch(self) -> None:
        import tempfile as tf
        from unittest import mock
        with tf.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "movies").mkdir()
            videos = []
            extracted = {}
            total = 0
            for i in range(85):
                data = _mp4_with_tkhd(1280, 720, pad=i + 1)
                rel = f"movies/movie_{i:02d}.mp4"
                (root / rel).write_bytes(data)
                total += len(data)
                extracted[rel] = {"bytes": len(data), "sha256": sha(data)}
                videos.append({
                    "index": i, "output_relpath": rel,
                    "output": {"bytes": len(data), "sha256": sha(data),
                               "width": 1280, "height": 720},
                })
            manifest = {"summary": {"output_bytes": total}, "videos": videos}
            mrel = v.RUNTIME_MANIFEST_RELPATHS[0]
            (root / mrel).parent.mkdir(parents=True, exist_ok=True)
            (root / mrel).write_text(json.dumps(manifest), encoding="utf-8")
            with mock.patch.dict(v.BUNDLE_TOTALS, {"loose_bytes": total}):
                checks = v.Checks()
                out = v.verify_runtime_movies(checks, root, extracted)
                self.assertEqual(checks.failures(), [], checks.failures())
                self.assertEqual(out["entry_count"], 85)
                self.assertEqual(out["dims_histogram"], {"1280x720": 85})
                # Corrupt one payload's manifest claim and one dimension.
                videos[3]["output"]["width"] = 1920
                videos[7]["output"]["sha256"] = "0" * 64
                (root / mrel).write_text(json.dumps(manifest), encoding="utf-8")
                checks = v.Checks()
                out = v.verify_runtime_movies(checks, root, extracted)
                self.assertEqual(out["mismatch_indices"], [3, 7])
                self.assertTrue(any(f["id"] == "runtime.movies.mismatch_indices"
                                    for f in checks.failures()))
                # A non-uniform payload dimension must flip all_uniform false.
                data = _mp4_with_tkhd(1920, 1080)
                (root / "movies/movie_05.mp4").write_bytes(data)
                checks = v.Checks()
                checks.add("runtime", "runtime.movies.mismatch_indices", True, "")
                out = v.verify_runtime_movies(checks, root, extracted)
                self.assertIn(5, out["non_uniform_dims_indices"])

    def test_verify_runtime_staging_missing_boot_and_stale_manifest(self) -> None:
        stale = {"bytes": v.PREPARED_MOVIES_BYTES, "sha256": v.PREPARED_MOVIES_SHA256}
        extracted = {rel: dict(stale) for rel in v.RUNTIME_MANIFEST_RELPATHS}
        report_extras = [{"path": rel, **stale} for rel in v.RUNTIME_MANIFEST_RELPATHS]
        report = {"staging": {"extras": report_extras}}
        checks = v.Checks()
        out = v.verify_runtime_staging(checks, extracted, report)
        failed = {f["id"] for f in checks.failures()}
        self.assertIn("runtime.boot.verified", failed)
        self.assertIn("runtime.manifest.not_stale_action_policy", failed)
        self.assertNotIn("runtime.manifest.copies_identical", failed)
        self.assertEqual(out["unique_hashes"] if "unique_hashes" in out else
                         out["manifest_copies"]["unique_hashes"], [v.PREPARED_MOVIES_SHA256])
        # Missing copies -> copies_identical fails too.
        checks = v.Checks()
        v.verify_runtime_staging(checks, {}, {"staging": {"extras": []}})
        failed = {f["id"] for f in checks.failures()}
        self.assertIn("runtime.manifest.copies_identical", failed)

    def test_verify_runtime_staging_positive_with_patched_boot_pins(self) -> None:
        from unittest import mock
        boot = (("analysis/x.json", 10, "a" * 64),)
        extracted = {"analysis/x.json": {"bytes": 10, "sha256": "a" * 64}}
        extras = [{"path": "analysis/x.json", "bytes": 10, "sha256": "a" * 64}]
        fresh = {"bytes": 165744, "sha256": "b" * 64}
        for rel in v.RUNTIME_MANIFEST_RELPATHS:
            extracted[rel] = dict(fresh)
            extras.append({"path": rel, **fresh})
        checks = v.Checks()
        with mock.patch.object(v, "RUNTIME_BOOT_FILES", boot):
            out = v.verify_runtime_staging(checks, extracted,
                                           {"staging": {"extras": extras}})
        self.assertEqual(checks.failures(), [], checks.failures())
        self.assertEqual(out["manifest_copies"]["unique_hashes"], ["b" * 64])

    def test_verify_runtime_staging_expected_manifest_pin(self) -> None:
        from unittest import mock
        boot = (("analysis/x.json", 10, "a" * 64),)
        extracted = {"analysis/x.json": {"bytes": 10, "sha256": "a" * 64}}
        extras = [{"path": "analysis/x.json", "bytes": 10, "sha256": "a" * 64}]
        fresh = {"bytes": 292017, "sha256": "b" * 64}
        for rel in v.RUNTIME_MANIFEST_RELPATHS:
            extracted[rel] = dict(fresh)
            extras.append({"path": rel, **fresh})
        with mock.patch.object(v, "RUNTIME_BOOT_FILES", boot):
            checks = v.Checks()
            v.verify_runtime_staging(checks, extracted, {"staging": {"extras": extras}},
                                     expected_manifest_sha256="b" * 64,
                                     expected_manifest_bytes=292017)
            self.assertEqual(checks.failures(), [], checks.failures())
            # Wrong pinned sha/bytes must fail closed.
            checks = v.Checks()
            v.verify_runtime_staging(checks, extracted, {"staging": {"extras": extras}},
                                     expected_manifest_sha256="c" * 64,
                                     expected_manifest_bytes=165744)
            failed = {f["id"] for f in checks.failures()}
            self.assertIn("runtime.manifest.expected_sha256", failed)
            self.assertIn("runtime.manifest.expected_bytes", failed)
            # No manifest copies with a pin supplied must also fail.
            checks = v.Checks()
            v.verify_runtime_staging(checks, {}, {"staging": {"extras": []}},
                                     expected_manifest_sha256="b" * 64)
            failed = {f["id"] for f in checks.failures()}
            self.assertIn("runtime.manifest.expected_sha256", failed)


class TestFullFileCli(unittest.TestCase):
    def test_full_file_cli_checks_and_interim_label_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = "TEST-INCOMPLETE-NOT-RELEASE-interim-demo.pkg"
            pkg = root / name
            data = b"\x7fCNT" + bytes(600)
            pkg.write_bytes(data)
            digest = sha(data)
            import hashlib as hl
            delivery = root / "delivery.json"
            delivery.write_text(json.dumps({
                "downloadPage": "https://gofile.io/d/DEMO1234",
                "name": name, "size": len(data), "sha256": digest,
                "md5": hl.md5(data).hexdigest(),
                "label": "TEST-INCOMPLETE-NOT-RELEASE (interim)",
            }), encoding="utf-8")
            out = root / "out.json"
            rc = v.main([
                "--expected-elf-sha256", "6" * 64,
                "--full-pkg", str(pkg),
                "--local-release-dir", str(root),
                "--delivery-json", str(delivery),
                "--expected-pkg-sha256", digest,
                "--expected-pkg-bytes", str(len(data)),
                "--work-dir", str(root / "work"),
                "--json-out", str(out),
            ])
            self.assertEqual(rc, 1)
            result = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(result["mode"], "full-file-offline")
            self.assertEqual(result["full_pkg"]["sha256"], digest)
            by_id = {c["id"]: c for c in result["checks"]}
            self.assertTrue(by_id["full_file.exists"]["ok"])
            self.assertTrue(by_id["full_file.expected_sha256"]["ok"])
            self.assertTrue(by_id["full_file.expected_bytes"]["ok"])
            self.assertTrue(by_id["full_file.magic"]["ok"])
            self.assertFalse(by_id["full_file.not_test_label"]["ok"])
            self.assertFalse(by_id["delivery.not_interim_label"]["ok"])
            self.assertTrue(by_id["delivery.host_url"]["ok"])
            self.assertTrue(by_id["delivery.size"]["ok"])
            self.assertTrue(by_id["delivery.md5"]["ok"])
            self.assertTrue(by_id["api.metadata"]["ok"])
            self.assertEqual(result["verdict"], "FAIL")

    def test_invalid_expected_runtime_manifest_pin_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                v.main(["--expected-elf-sha256", "6" * 64,
                        "--local-release-dir", tmp, "--offline",
                        "--expected-runtime-manifest-sha256", "not-a-hash",
                        "--work-dir", str(Path(tmp) / "work")])
            with self.assertRaises(SystemExit):
                v.main(["--expected-elf-sha256", "6" * 64,
                        "--local-release-dir", tmp, "--offline",
                        "--expected-runtime-manifest-bytes", "0",
                        "--work-dir", str(Path(tmp) / "work")])


if __name__ == "__main__":
    unittest.main()
