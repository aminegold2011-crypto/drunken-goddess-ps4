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


if __name__ == "__main__":
    unittest.main()
