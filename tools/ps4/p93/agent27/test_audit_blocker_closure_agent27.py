#!/usr/bin/env python3
"""Unit tests for agent-27 P93-38 blocker evidence closure audit tool.

Run: python -m unittest discover -s tools/ps4/p93/agent27 -p "test_*.py" -v
(or) python tools/ps4/p93/agent27/test_audit_blocker_closure_agent27.py -v
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_blocker_closure_agent27 as audit  # noqa: E402


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_manifest(pins):
    videos = []
    lines = []
    for i in range(85):
        inp_sha = sha_bytes(f"input-{i}".encode())
        out_sha = sha_bytes(f"output-{i}".encode())
        out_bytes = 100
        videos.append({
            "index": i,
            "action": "transcode",
            "ok": True,
            "errors": [],
            "input": {"sha256": inp_sha},
            "output": {"sha256": out_sha, "bytes": out_bytes, "width": 1280, "height": 720},
        })
        lines.append(f"{i}\ttranscode\t{inp_sha}\t{out_sha}\t{out_bytes}")
    digest = sha_bytes(("\n".join(lines) + "\n").encode("ascii"))
    return {
        "schema": "dgps4.prepared-movies.v1",
        "policy": "uniform720",
        "source_manifest": {"sha256": pins["manifest_source_manifest_sha256"], "videos": 85},
        "summary": {
            "inputs": 85, "outputs": 85, "passed": 85, "failed": 0,
            "output_bytes": pins["manifest_output_bytes"],
            "output_resolutions": {pins["manifest_resolution"]: 85},
            "pack_digest_sha256": digest,
        },
        "videos": videos,
    }


def build_fixture(tmp_path: Path, elf_extra: bytes = b"", manifest_mutator=None):
    cdir = tmp_path / "out"
    cdir.mkdir(parents=True, exist_ok=True)
    uroot = tmp_path / "uroot"
    uroot.mkdir(parents=True, exist_ok=True)

    pins = copy.deepcopy(audit.CANONICAL)
    pins["manifest_source_manifest_sha256"] = sha_bytes(b"fixture-source-manifest")
    pins["manifest_output_bytes"] = 85 * 100

    pkg_name = pins["pkg_name"]
    pkg_data = bytes.fromhex("7f434e54") + b"\x00" * 12
    (cdir / pkg_name).write_bytes(pkg_data)
    elf_data = b"\x7fELF" + b"\x00" * 8 + b"/app0/assets/shaders\x00" + b"stage" + elf_extra
    (cdir / "drunken_goddess.elf").write_bytes(elf_data)
    eboot_data = (bytes.fromhex("4f153d1d") + b"\x00" * 8 + b"\x00/app0/assets/shaders\x00" +
                  b"C:/tmp/build/drunken_goddess.elf\x00")
    (cdir / "drunken_goddess.eboot.bin").write_bytes(eboot_data)

    pins["pkg_sha256"] = sha_bytes(pkg_data)
    pins["pkg_bytes"] = len(pkg_data)
    pins["elf_sha256"] = sha_bytes(elf_data)
    pins["elf_bytes"] = len(elf_data)
    pins["eboot_sha256"] = sha_bytes(eboot_data)
    pins["eboot_bytes"] = len(eboot_data)

    boot_contents = {
        "analysis/gameplay/blueprint_probe.json": b'{"fixture":"blueprint_probe"}',
        "analysis/gameplay/extracted/event_scripts/title.json": b'{"fixture":"title"}',
        "analysis/video/video_inventory.json": b'{"fixture":"video_inventory"}',
    }
    pins["boot_pins"] = {}
    for rel, content in boot_contents.items():
        p = uroot / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        pins["boot_pins"][rel] = (sha_bytes(content), len(content))

    manifest = make_manifest(pins)
    if manifest_mutator:
        manifest_mutator(manifest)
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    pins["manifest_sha256"] = sha_bytes(manifest_bytes)
    pins["manifest_bytes"] = len(manifest_bytes)
    pins["manifest_pack_digest"] = manifest["summary"]["pack_digest_sha256"]
    for rel in pins["manifest_paths"]:
        p = uroot / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(manifest_bytes)

    shader_dir = uroot / "assets" / "shaders"
    shader_dir.mkdir(parents=True, exist_ok=True)
    pins["shaders"] = {}
    for i in range(7):
        name = f"fixture_{i}.frag.sb"
        content = f"shader-bytes-{i}".encode()
        (shader_dir / name).write_bytes(content)
        pins["shaders"][name] = (sha_bytes(content), len(content))

    (uroot / "eboot.bin").write_bytes(eboot_data)
    (uroot / "movies").mkdir(parents=True, exist_ok=True)
    (uroot / "assets" / "video").mkdir(parents=True, exist_ok=True)
    for i in range(85):
        (uroot / "movies" / f"movie_{i:02d}.mp4").write_bytes(b"m")
        (uroot / "assets" / "video" / f"movie_{i:02d}.mp4").write_bytes(b"m")
    pins["uroot_file_count"] = sum(1 for p in uroot.rglob("*") if p.is_file())

    bi_lines = [
        "packaging=ok", "report_status=ok", "split_release=0", "package_mode=full",
        "render_ps4_gnm=ON", f"pkg_name={pkg_name}",
        f"pkg_sha256={pins['pkg_sha256']}", f"pkg_bytes={pins['pkg_bytes']}",
        f"elf_sha256={pins['elf_sha256']}", f"elf_bytes={pins['elf_bytes']}",
        f"eboot_sha256={pins['eboot_sha256']}", f"eboot_bytes={pins['eboot_bytes']}",
        f"extra_file_count={pins['extra_file_count']}",
        f"extra_asset_file_count={pins['extra_file_count']}",
        f"extra_asset_total_bytes={pins['extra_asset_total_bytes']}",
        f"prepared_movies_manifest_sha256={pins['manifest_sha256']}",
        "pkg_validate_ok_checks=28", "pkg_validate_fail_checks=0",
        "pkg_extract_checked_files=421", "pkg_extract_matched_files=421",
        "pkg_listentries_entries=14",
        f"bundle_manifest_sha256={pins['bundle_manifest_sha256']}",
        "bundle_budget_compliant=true",
    ]
    (cdir / "build-info.txt").write_text("\n".join(bi_lines) + "\n", encoding="utf-8")

    repro = ("#!/usr/bin/env bash\n"
             f"# repo_commit_at_build='{pins['source_commit']}'\n"
             "export PS4_SPLIT_RELEASE='0'\n"
             "echo reproduce\n")
    (cdir / "reproduce.sh").write_text(repro, encoding="utf-8")

    report = {
        "schema": "dg.ps4-package-report/1",
        "mode": "full",
        "status": "ok",
        "dry_run": False,
        "extra_asset_file_count": pins["extra_file_count"],
        "extra_asset_total_bytes": pins["extra_asset_total_bytes"],
        "metadata": {"title": pins["title"], "title_id": pins["title_id"],
                     "content_id": pins["target_commit_id"]},
        "app": {
            "elf": {"bytes": pins["elf_bytes"], "sha256": pins["elf_sha256"]},
            "eboot": {"bytes": pins["eboot_bytes"], "sha256": pins["eboot_sha256"]},
        },
        "package": {
            "bytes": pins["pkg_bytes"], "sha256": pins["pkg_sha256"], "magic": pins["pkg_magic"],
            "pkg_validate": {"exit_code": 0, "ok_checks": 28, "fail_checks": 0},
        },
        "validation": {
            "pkg_extract": {"exit_code": 0, "checked_files": 421, "matched_files": 421, "mismatches": []},
            "pkg_listentries": {"entries": 14},
            "budget": {"compliant": True},
        },
    }
    (cdir / "package-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    names = [pkg_name, "build-info.txt", "package-report.json", "reproduce.sh",
             "drunken_goddess.elf", "drunken_goddess.eboot.bin"]
    sums = "".join(f"{sha_bytes((cdir / n).read_bytes())} *{n}\n" for n in names)
    (cdir / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    return cdir, uroot, pins


def check_map(result):
    return {c["id"]: c for c in result["checks"]}


class CandidateAuditTests(unittest.TestCase):
    def test_positive_fixture_passes_all_artifact_checks(self):
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td))
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            for cid in ("A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08", "A09", "A10", "A11"):
                self.assertEqual(cm[cid]["status"], "PASS", f"{cid}: {cm[cid]['detail']}")
            self.assertEqual(res["summary"]["verdict"], "PASS")
            self.assertEqual(res["summary"]["failed"], 0)
            self.assertEqual(res["summary"]["open_gaps"], 0)
            msem = res["facts"]["uroot"]["manifest_semantics"]
            self.assertTrue(msem["evaluated"])
            self.assertEqual(msem["videos"], 85)
            self.assertEqual(msem["recomputed_pack_digest"], pins["manifest_pack_digest"])

    def test_negative_tampered_pkg_fails_a01(self):
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td))
            pkg = cdir / pins["pkg_name"]
            data = bytearray(pkg.read_bytes())
            data[-1] ^= 0xFF
            pkg.write_bytes(bytes(data))
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            self.assertEqual(cm["A01"]["status"], "FAIL")
            self.assertEqual(res["summary"]["verdict"], "FAIL")

    def test_negative_host_token_in_elf_fails_a04(self):
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(
                Path(td), elf_extra=b" C:/Program Files/Git/app0/assets/shaders\x00")
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            self.assertEqual(cm["A04"]["status"], "FAIL")
            self.assertIn("Program Files/Git", cm["A04"]["detail"])

    def test_negative_unknown_reproduce_commit_fails_a06(self):
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td))
            p = cdir / "reproduce.sh"
            text = p.read_text(encoding="utf-8").replace(
                f"# repo_commit_at_build='{pins['source_commit']}'",
                "# repo_commit_at_build='unknown'")
            p.write_text(text, encoding="utf-8")
            # SHA256SUMS now also mismatches reproduce.sh (both A06 and A08 fail)
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            self.assertEqual(cm["A06"]["status"], "FAIL")
            self.assertIn("unknown", cm["A06"]["detail"])
            self.assertEqual(cm["A08"]["status"], "FAIL")

    def test_negative_sums_mismatch_fails_a08(self):
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td))
            p = cdir / "SHA256SUMS.txt"
            lines = p.read_text(encoding="utf-8").splitlines()
            name = lines[0].split("*", 1)[1]
            lines[0] = "0" * 64 + " *" + name
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            self.assertEqual(cm["A08"]["status"], "FAIL")
            self.assertIn("hash mismatch", cm["A08"]["detail"])

    def test_negative_missing_boot_pin_fails_a10(self):
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td))
            (uroot / "analysis/gameplay/extracted/event_scripts/title.json").unlink()
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            self.assertEqual(cm["A10"]["status"], "FAIL")
            self.assertIn("title.json", cm["A10"]["detail"])

    def test_negative_semantic_pack_digest_mismatch_with_matching_file_hash_fails_a10(self):
        def mutate(manifest):
            manifest["summary"]["pack_digest_sha256"] = "f" * 64

        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td), manifest_mutator=mutate)
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            # file sha pins were recomputed on the mutated manifest, so only semantics fail
            self.assertEqual(cm["A10"]["status"], "FAIL")
            self.assertIn("recomputed_pack_digest", cm["A10"]["detail"])

    def test_gap_probe_openh264_off_marker_is_open_gap_not_artifact_fail(self):
        extra = (b"\x00PS4 decode hook factory returned null\x00"
                 b"DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in this build\x00")
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td), elf_extra=extra)
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            self.assertEqual(cm["A11"]["status"], "OPEN_GAP")
            self.assertTrue(res["facts"]["video_decode_gap"]["gap_observed"])
            self.assertEqual(res["summary"]["verdict"], "PASS")
            self.assertEqual(res["summary"]["open_gaps"], 1)

    def test_negative_eboot_host_shader_path_fails_a05(self):
        with tempfile.TemporaryDirectory() as td:
            cdir, uroot, pins = build_fixture(Path(td))
            ep = cdir / "drunken_goddess.eboot.bin"
            data = ep.read_bytes().replace(b"\x00/app0/assets/shaders\x00",
                                           b"\x00C:/Program Files/Git/app0/assets/shaders\x00")
            ep.write_bytes(data)
            pins["eboot_sha256"] = sha_bytes(data)
            pins["eboot_bytes"] = len(data)
            res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
            cm = check_map(res)
            self.assertEqual(cm["A05"]["status"], "FAIL")
            self.assertIn("Program Files", cm["A05"]["detail"])


def git(repo: Path, *args):
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr}")
    return proc.stdout.strip()


def init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "agent27@example.invalid")
    git(repo, "config", "user.name", "agent27")
    return repo


def write_and_commit(repo: Path, files: dict, message: str) -> str:
    for rel, content in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, (dict, list)):
            content = json.dumps(content, indent=2)
        p.write_text(content, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD")


class ClosureLedgerTests(unittest.TestCase):
    def _audit_doc(self, tmp_path):
        cdir, uroot, pins = build_fixture(tmp_path)
        res = audit.audit_candidate(cdir, uroot=uroot, pins=pins)
        return res, pins

    def test_closure_detects_stale_evidence_and_open_release_rows(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            audit_doc, pins = self._audit_doc(tmp / "cand")
            repo = init_repo(tmp)
            stale = {"verdict": "PASS", "pkg_sha256": "50899a05" + "0" * 56,
                     "elf_sha256": "be81fbd2" + "0" * 56}
            commit = write_and_commit(repo, {
                "reports/evidence/p93/verify_p30_release_v21_artifact.json": stale,
                "src/gameplay/search_collection.cpp": "v2-search-collection\n",
            }, "stale owner evidence")
            git(repo, "update-ref", "refs/remotes/origin/agent-51/p93", commit)
            git(repo, "update-ref", "refs/remotes/origin/main", commit)

            ledger = audit.build_closure(
                audit_doc, repo, refs=["origin/agent-51/p93", "origin/main"],
                source_ref=commit, pins=pins)
            rows = {r["id"]: r for r in ledger["rows"]}
            for rid in ("CR-1", "CR-2", "CR-3", "REL-1", "REL-2"):
                self.assertEqual(rows[rid]["status"], "CLOSED", rid)
            self.assertEqual(rows["REL-3"]["status"], "OPEN")
            self.assertEqual(rows["REL-4"]["status"], "OPEN")
            self.assertEqual(rows["REL-5"]["status"], "OPEN")
            self.assertEqual(rows["CR-4"]["status"], "OPEN")
            self.assertEqual(rows["GAP-2"]["status"], "OPEN")
            self.assertEqual(rows["GAP-1"]["status"], "CLOSED")
            stale_files = ledger["committed_evidence"]["stale_evidence_files"]
            self.assertTrue(any(f["path"].endswith("verify_p30_release_v21_artifact.json") and
                                f["status"] == "STALE" for f in stale_files))
            self.assertEqual(ledger["summary"]["overall"], "CANDIDATE_VERIFIED_PENDING_RELEASE_CLOSURE")

    def test_closure_closes_rows_with_canonical_live_console_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            audit_doc, pins = self._audit_doc(tmp / "cand")
            repo = init_repo(tmp)
            commit1 = write_and_commit(repo, {
                "reports/evidence/p93/verify_p30_release_v21_artifact.json":
                    {"verdict": "PASS", "pkg": "50899a05" + "0" * 56},
            }, "stale")
            commit2 = write_and_commit(repo, {
                "reports/evidence/p93/verify_p30_release_v21_artifact.json":
                    {"verdict": "PASS", "pkg_sha256": pins["pkg_sha256"],
                     "elf_sha256": pins["elf_sha256"]},
                "reports/evidence/p93/live_release_verification_agent27.json":
                    {"verdict": "PASS", "pkg_sha256": pins["pkg_sha256"],
                     "sha256": pins["pkg_sha256"], "gofile": "https://gofile.io/d/example"},
                "reports/evidence/p93/console_verification.json":
                    {"verdict": "PASS", "pkg_sha256": pins["pkg_sha256"]},
                "reports/tasks/p93.md":
                    f"# p93\ncanonical pkg {pins['pkg_sha256']} elf {pins['elf_sha256']}\n",
                "src/gameplay/search_native_rules.cpp": "rules\n",
                "src/gameplay/search_collection.cpp": "v3-search-collection\n",
            }, "canonical evidence")
            git(repo, "tag", "ps4-fake-pkg-v2.1", commit2)
            git(repo, "update-ref", "refs/remotes/origin/agent-51/p93", commit2)
            git(repo, "update-ref", "refs/remotes/origin/main", commit2)

            ledger = audit.build_closure(
                audit_doc, repo, refs=["origin/agent-51/p93", "origin/main"],
                source_ref=commit2, pins=pins)
            rows = {r["id"]: r for r in ledger["rows"]}
            for rid in ("CR-1", "CR-2", "CR-3", "CR-4", "REL-1", "REL-2", "REL-3", "REL-4",
                        "REL-5", "GAP-1", "GAP-2"):
                self.assertEqual(rows[rid]["status"], "CLOSED", f"{rid}: {rows[rid]['evidence']}")
            self.assertEqual(ledger["summary"]["overall"], "ALL_TRACKED_ROWS_CLOSED")
            self.assertTrue(ledger["summary"]["closed"])
            self.assertEqual(ledger["summary"]["open"], [])
            # commit1 stale evidence is no longer at ref tip -> not flagged stale
            self.assertEqual(ledger["committed_evidence"]["stale_evidence_files"], [])
            md = audit.render_closure_markdown(ledger)
            self.assertIn("ALL_TRACKED_ROWS_CLOSED", md)

    def test_closure_reports_artifact_fail_when_candidate_audit_fails(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            audit_doc, pins = self._audit_doc(tmp / "cand")
            audit_doc = copy.deepcopy(audit_doc)
            audit_doc["summary"]["verdict"] = "FAIL"
            for c in audit_doc["checks"]:
                if c["id"] == "A01":
                    c["status"] = "FAIL"
            repo = init_repo(tmp)
            commit = write_and_commit(repo, {"src/gameplay/search_collection.cpp": "v2\n"}, "x")
            git(repo, "update-ref", "refs/remotes/origin/main", commit)
            ledger = audit.build_closure(audit_doc, repo, refs=["origin/main"],
                                         source_ref=commit, pins=pins)
            rows = {r["id"]: r for r in ledger["rows"]}
            self.assertEqual(rows["REL-1"]["status"], "OPEN")
            self.assertEqual(ledger["summary"]["overall"], "CANDIDATE_ARTIFACT_FAIL")
            self.assertIn("REL-1", ledger["summary"]["open_release_rows"])
            self.assertEqual(rows["CR-1"]["status"], "CLOSED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
