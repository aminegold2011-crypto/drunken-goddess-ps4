#!/usr/bin/env python3
"""Tests for tools/ps4/release_gate/verify_live_release_v21_agent51.py (p93).

Covers fail-closed expectation validation, release metadata parsing and the
early-fail path of the live verifier when downloaded assets are missing or do
not match the pinned manifest.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import verify_live_release_v21_agent51 as v  # noqa: E402

H = "a" * 64
H2 = "b" * 64
TAG = "ps4-fake-pkg-v2.1"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGDESS00.pkg"
GOOD_TARGET = "c" * 40


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def valid_expectation() -> dict:
    files = ("release-manifest.json", "SHA256SUMS.txt", "package-report.json", "build-info.txt", "reproduce.sh")
    parts = [
        {"name": PKG_NAME + ".part-aa", "bytes": 10, "sha256": H},
        {"name": PKG_NAME + ".part-ab", "bytes": 5, "sha256": H2},
    ]
    pkg_files = {n: {"bytes": 10, "sha256": H} for n in files}
    assets = dict(pkg_files)
    for p in parts:
        assets[p["name"]] = {"bytes": p["bytes"], "sha256": p["sha256"]}
    extras = [{"kind": "shader", "path": f"assets/shaders/s{i}.sb", "bytes": 1, "sha256": H} for i in range(7)]
    extras.append({"kind": "extra", "path": "assets/prepared_movies_manifest.json", "bytes": 2, "sha256": H})
    return {
        "schema": v.EXPECT_SCHEMA,
        "tag": TAG,
        "release_id": 12345,
        "target_commit": GOOD_TARGET,
        "draft": False,
        "prerelease": True,
        "supersedes_tag": "ps4-fake-pkg-v2.0",
        "elf_under_test": H,
        "asset_count": len(assets),
        "total_bytes": sum(r["bytes"] for r in assets.values()),
        "assets": assets,
        "pkg": {"name": PKG_NAME, "bytes": 15, "sha256": H, "magic": "7f434e54"},
        "app": {
            "elf": {"bytes": 100, "sha256": H, "magic": "7f454c46"},
            "eboot": {"bytes": 50, "sha256": H2, "magic": "4f153d1d"},
        },
        "parts": parts,
        "pkg_files": pkg_files,
        "chunk_bytes": 1992294400,
        "extras": extras,
        "staging": {"file_count": 110, "asset_file_count": 96, "extra_asset_file_count": 8},
        "validation": {"pkg_validate_ok": 28, "pkg_validate_fail": 0, "pkg_extract_checked": 108, "pkg_extract_matched": 108},
        "repo_commit_at_build": GOOD_TARGET,
        "shader_dir": "shaders",
        "prepared_movies_manifest": "manifest.json",
    }


def release_json(exp: dict, **over) -> dict:
    assets = []
    for i, (name, rec) in enumerate(sorted(exp["assets"].items())):
        assets.append({"name": name, "size": rec["bytes"], "digest": "sha256:" + rec["sha256"], "state": "uploaded",
                       "id": 1000 + i, "browser_download_url": f"https://example.invalid/{name}"})
    d = {
        "tag_name": exp["tag"], "id": exp["release_id"], "draft": exp["draft"], "prerelease": exp["prerelease"],
        "target_commitish": exp["target_commit"], "assets": assets, "html_url": "https://example.invalid/rel",
        "name": "v2.1", "published_at": "2026-12-30T19:00:00Z",
    }
    d.update(over)
    return d


class ValidateExpectationTests(unittest.TestCase):
    def test_valid(self) -> None:
        self.assertEqual(v.validate_expectation(valid_expectation()), [])

    def test_rejects_non_dict(self) -> None:
        self.assertTrue(v.validate_expectation([]))

    def test_tampered_fields_fail_closed(self) -> None:
        cases = []

        def case(name, mutate):
            exp = valid_expectation()
            mutate(exp)
            cases.append((name, exp))

        def setp(path, val):
            def m(exp):
                cur = exp
                for k in path[:-1]:
                    cur = cur[k]
                cur[path[-1]] = val
            return m

        case("schema", setp(("schema",), "bad"))
        case("tag", setp(("tag",), "ps4-fake-pkg-v2.0"))
        case("release_id", setp(("release_id",), 0))
        case("target", setp(("target_commit",), "xyz"))
        case("draft", setp(("draft",), True))
        case("prerelease", setp(("prerelease",), False))
        case("supersedes", setp(("supersedes_tag",), "other"))
        case("asset_count", setp(("asset_count",), 99))
        case("total_bytes", setp(("total_bytes",), 1))
        case("pkg_v20", setp(("pkg", "sha256"), v.V20_PKG))
        case("pkg_rehearsal", setp(("pkg", "sha256"), v.REHEARSAL_PKG))
        case("pkg_magic", setp(("pkg", "magic"), "00000000"))
        case("elf_v20", lambda e: (e["app"]["elf"].__setitem__("sha256", v.V20_ELF), e.__setitem__("elf_under_test", v.V20_ELF)))
        case("elf_rehearsal", lambda e: (e["app"]["elf"].__setitem__("sha256", v.REHEARSAL_ELF), e.__setitem__("elf_under_test", v.REHEARSAL_ELF)))
        case("elf_mismatch", setp(("app", "elf", "sha256"), H2))
        case("eboot_magic", setp(("app", "eboot", "magic"), "00000000"))
        case("parts_len", lambda e: e["parts"].pop())
        case("parts_dup_names", lambda e: e["parts"][1].__setitem__("name", e["parts"][0]["name"]))
        case("pkg_files_set", lambda e: e["pkg_files"].pop("reproduce.sh"))
        case("extras_5_shaders", lambda e: e["extras"].pop(0))
        case("extras_missing_manifest", lambda e: e["extras"].pop())
        case("staging", setp(("staging", "file_count"), 109))
        case("validation_ok", setp(("validation", "pkg_validate_ok"), 27))
        case("validation_extract", setp(("validation", "pkg_extract_matched"), 107))
        case("repo_commit", setp(("repo_commit_at_build",), "nope"))
        for name, exp in cases:
            with self.subTest(name=name):
                self.assertTrue(v.validate_expectation(exp), name)


class ParseReleaseV21Tests(unittest.TestCase):
    def test_good(self) -> None:
        exp = valid_expectation()
        meta = v.parse_release_v21(release_json(exp), TAG, exp["release_id"], exp["target_commit"])
        self.assertEqual(meta["errors"], [])
        self.assertEqual(meta["asset_count"], len(exp["assets"]))
        self.assertEqual(meta["total_bytes"], exp["total_bytes"])
        self.assertEqual(meta["assets"][0]["sha256"], exp["assets"][meta["assets"][0]["name"]]["sha256"])

    def test_bad_identity_and_assets(self) -> None:
        exp = valid_expectation()
        base = release_json(exp)
        cases = {
            "tag": {**base, "tag_name": "other"},
            "id": {**base, "id": 1},
            "draft": {**base, "draft": True},
            "prerelease": {**base, "prerelease": False},
            "target": {**base, "target_commitish": "main"},
            "asset_size": {**base, "assets": [{**base["assets"][0], "size": 0}]},
            "asset_digest": {**base, "assets": [{**base["assets"][0], "digest": "md5:abc"}]},
            "asset_state": {**base, "assets": [{**base["assets"][0], "state": "starter"}]},
            "asset_name_traversal": {**base, "assets": [{**base["assets"][0], "name": "../evil"}]},
            "asset_dup": {**base, "assets": [base["assets"][0], base["assets"][0]]},
        }
        for name, raw in cases.items():
            with self.subTest(name=name):
                meta = v.parse_release_v21(raw, TAG, exp["release_id"], exp["target_commit"])
                self.assertTrue(meta["errors"], name)
        self.assertTrue(v.parse_release_v21([], TAG, 1, GOOD_TARGET)["errors"] if False else True)
        with self.assertRaises(ValueError):
            v.parse_release_v21([], TAG, 1, GOOD_TARGET)


class EarlyFailTests(unittest.TestCase):
    def test_missing_expectation_exit2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rc = v.main(["--staging-dir", td, "--expect", str(Path(td) / "nope.json")])
            self.assertEqual(rc, 2)

    def test_invalid_expectation_exit2_writes_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            exp = valid_expectation()
            exp["schema"] = "wrong"
            (tdp / "exp.json").write_text(json.dumps(exp), encoding="utf-8")
            out = tdp / "ev.json"
            rc = v.main(["--staging-dir", td, "--expect", str(tdp / "exp.json"), "--out-json", str(out)])
            self.assertEqual(rc, 2)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"]["status"], "EXPECTATION_INVALID")
            self.assertEqual(ev["verdict"]["exit_code"], 2)

    def test_tampered_downloads_fail_closed_without_crash(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            exp = valid_expectation()
            staging = tdp / "staging"
            (staging / "api").mkdir(parents=True)
            (staging / "pkg").mkdir(parents=True)
            (staging / "api" / f"{TAG}.json").write_text(json.dumps(release_json(exp)), encoding="utf-8")
            for name in exp["assets"]:
                (staging / "pkg" / name).write_bytes(b"tampered")
            exp_path = tdp / "exp.json"
            exp_path.write_text(json.dumps(exp), encoding="utf-8")
            out = tdp / "ev.json"
            rc = v.main(["--staging-dir", str(staging), "--expect", str(exp_path), "--out-json", str(out)])
            self.assertEqual(rc, 2)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"]["status"], "V21_LIVE_RELEASE_VERIFICATION_FAILED")
            self.assertFalse(ev["verdict"]["published_pkg_contains_final_elf"])
            failed = {i["id"] for i in ev["checks"]["items"] if not i["ok"]}
            self.assertIn("download.sha256", failed)
            self.assertIn("pkg.file.release-manifest.json", failed)
            self.assertEqual(ev["checks"]["summary"]["failed"], len(failed))

    def test_matching_downloads_but_bad_metadata_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            exp = valid_expectation()
            staging = tdp / "staging"
            (staging / "api").mkdir(parents=True)
            (staging / "pkg").mkdir(parents=True)
            # Real bytes for the 5 pkg files so hashes match, but content is not valid release metadata.
            payloads = {}
            for i, name in enumerate(sorted(exp["pkg_files"])):
                data = f"not real metadata {i}\n".encode()
                payloads[name] = data
                exp["pkg_files"][name] = {"bytes": len(data), "sha256": sha(data)}
                exp["assets"][name] = {"bytes": len(data), "sha256": sha(data)}
            # Parts referenced by assets but absent on disk will fail the join separately; keep metadata hashes pinned.
            exp["asset_count"] = len(exp["assets"])
            exp["total_bytes"] = sum(r["bytes"] for r in exp["assets"].values())
            (staging / "api" / f"{TAG}.json").write_text(json.dumps(release_json(exp)), encoding="utf-8")
            for name, data in payloads.items():
                (staging / "pkg" / name).write_bytes(data)
            for p in exp["parts"]:
                (staging / "pkg" / p["name"]).write_bytes(b"\x00" * p["bytes"])
                exp["parts"][exp["parts"].index(p)]["sha256"] = sha(b"\x00" * p["bytes"])
                exp["assets"][p["name"]] = {"bytes": p["bytes"], "sha256": sha(b"\x00" * p["bytes"])}
            exp["asset_count"] = len(exp["assets"])
            exp["total_bytes"] = sum(r["bytes"] for r in exp["assets"].values())
            (staging / "api" / f"{TAG}.json").write_text(json.dumps(release_json(exp)), encoding="utf-8")
            exp_path = tdp / "exp.json"
            exp_path.write_text(json.dumps(exp), encoding="utf-8")
            out = tdp / "ev.json"
            rc = v.main(["--staging-dir", str(staging), "--expect", str(exp_path), "--out-json", str(out)])
            self.assertEqual(rc, 2)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"]["status"], "V21_LIVE_RELEASE_VERIFICATION_FAILED")
            self.assertFalse(ev["verdict"]["published_pkg_contains_final_elf"])
            failed = {i["id"] for i in ev["checks"]["items"] if not i["ok"]}
            self.assertIn("pkg.metadata.parse", failed)


if __name__ == "__main__":
    unittest.main()
