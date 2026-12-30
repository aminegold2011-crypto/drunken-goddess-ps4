#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/audit_v21_claims_agent25.py (p93 helper agent-25).

Everything here is synthetic: tiny temp directories and hand-built metadata,
no game payloads and no network. Run from the repository root:

  python tests/ps4/test_audit_v21_claims_agent25.py -v
  python -m unittest discover -s tests/ps4 -p "test_audit_v21_claims_agent25.py" -v
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
RELEASE_GATE = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(RELEASE_GATE) not in sys.path:
    sys.path.insert(0, str(RELEASE_GATE))

import audit_v21_claims_agent25 as aud  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_minimal_elf64(symbol_names: list[str], undefined: list[str] | None = None) -> bytes:
    """Build a tiny ELF64 with .symtab + .strtab so parse_elf_symbol_names can be tested."""
    undefined = undefined or []
    strtab = b"\x00"
    offs = []
    for name in symbol_names + undefined:
        offs.append(len(strtab))
        strtab += name.encode() + b"\x00"
    syms = b"\x00" * 24  # null symbol
    n = len(symbol_names) + len(undefined)
    for i in range(n):
        shndx = 1 if i < len(symbol_names) else 0
        syms += struct.pack("<IBBHQQ", offs[i], 0x12, 0, shndx, 0x1000 + i, 8)
    ehsize, shentsize = 64, 64
    symtab_off = ehsize
    strtab_off = symtab_off + len(syms)
    shoff = (strtab_off + len(strtab) + 7) & ~7
    buf = bytearray(shoff + shentsize * 3)
    buf[0:4] = b"\x7fELF"
    buf[4] = 2  # ELFCLASS64
    buf[5] = 1
    buf[6] = 1
    struct.pack_into("<HHIQQQIHHHHHH", buf, 16, 3, 0x3E, 1, 0, 0, shoff, 0, shentsize, 0, 0,
                     shentsize, 3, 0)
    # section 1: symtab (type 2), link = 2 (strtab), entsize = 24
    struct.pack_into("<IIQQQQIIQQ", buf, shoff + shentsize, 0, 2, 0, 0, symtab_off, len(syms), 2, 0, 8, 24)
    # section 2: strtab (type 3)
    struct.pack_into("<IIQQQQIIQQ", buf, shoff + 2 * shentsize, 0, 3, 0, 0, strtab_off, len(strtab), 0, 0, 1, 0)
    buf[symtab_off:symtab_off + len(syms)] = syms
    buf[strtab_off:strtab_off + len(strtab)] = strtab
    return bytes(buf)


class ParserTests(unittest.TestCase):
    def test_parse_build_info(self):
        text = "# comment\nelf_sha256 = abc\necho=hi\nempty\nrender_ps4_gnm=ON\n"
        self.assertEqual(aud.parse_build_info(text),
                         {"elf_sha256": "abc", "echo": "hi", "render_ps4_gnm": "ON"})

    def test_parse_sha256sums(self):
        h1, h2 = "a" * 64, "b" * 64
        text = (f"# full_package=IV0000.pkg bytes=123 sha256={h1}\n"
                f"{h1} *IV0000.pkg.part-aa\n{h2}  build-info.txt\n\n")
        r = aud.parse_sha256sums(text)
        self.assertEqual(r["comment"], {"name": "IV0000.pkg", "bytes": 123, "sha256": h1})
        self.assertEqual(r["entries"],
                         [{"sha256": h1, "name": "IV0000.pkg.part-aa"},
                          {"sha256": h2, "name": "build-info.txt"}])

    def test_parse_reproduce(self):
        text = ("# mode=full dry_run=0\n# observed.pkg_bytes=10\n"
                "# repo_commit_at_build='deadbeef'\n# observed.pkg_sha256=abc\n")
        r = aud.parse_reproduce(text)
        self.assertEqual(r["observed"]["pkg_bytes"], "10")
        self.assertEqual(r["observed"]["pkg_sha256"], "abc")
        self.assertEqual(r["raw_keys"]["repo_commit_at_build"], "deadbeef")

    def test_part_suffix(self):
        self.assertEqual([aud._part_suffix(i) for i in range(4)], ["aa", "ab", "ac", "ad"])
        self.assertEqual([aud._part_suffix(i) for i in range(25, 28)], ["az", "ba", "bb"])

    def test_elf_symbol_names(self):
        elf = make_minimal_elf64(["BootFlow", "MainGameSession_Tick"], ["undef_sym"])
        names = aud.parse_elf_symbol_names(elf)
        self.assertIn("BootFlow", names)
        self.assertIn("MainGameSession_Tick", names)
        self.assertNotIn("undef_sym", names)
        self.assertEqual(aud.parse_elf_symbol_names(b"not an elf"), set())

    def test_find_embedded_elf_path(self):
        blob = b"\x00junkC:/dgps4-a51/v21/rehearsal_out/drunken_goddess.elf\x00tail"
        self.assertEqual(aud.find_embedded_elf_path(blob),
                         ["C:/dgps4-a51/v21/rehearsal_out/drunken_goddess.elf"])
        blob2 = (b"x" + b"C:\\build\\a.elf\x00" + b"y" + b"D:/other/b.elf\x00")
        self.assertEqual(aud.find_embedded_elf_path(blob2),
                         ["C:\\build\\a.elf", "D:/other/b.elf"])
        self.assertEqual(aud.find_embedded_elf_path(b"no path here"), [])


class ClaimTests(unittest.TestCase):
    def test_report_shape(self):
        good = "# x\n## Summary\n## Findings\n## Changes\n## Verification\n## Handoff\n"
        self.assertEqual(aud.check_report_shape(good), [])
        bad = "## Summary\n- [ ] todo\n"
        probs = aud.check_report_shape(bad)
        self.assertTrue(any("- [ ]" in p for p in probs))
        self.assertTrue(any("Findings" in p for p in probs))

    def test_extract_report_claims(self):
        known = {"1" * 64}
        historic = {"2" * 64}
        text = f"known {'1'*64}\nold {'2'*64}\nextra {'3'*64}\nunknown {'4'*64}\n"
        r = aud.extract_report_claims(text, known, historic, {"3" * 64})
        cats = {e["token"]: e["category"] for e in r["entries"]}
        self.assertEqual(cats["1" * 64], "derived_or_pinned_v21")
        self.assertEqual(cats["2" * 64], "historic_anchor")
        self.assertEqual(cats["3" * 64], "explicitly_allowed")
        self.assertEqual(r["unknown"], ["4" * 64])
        self.assertEqual(r["total_tokens"], 4)

    def test_check_evidence_payload(self):
        known = {"a" * 64}
        obj = {"ok": True, "checks": [{"id": "x", "ok": True, "sha256": "a" * 64}],
               "failed": 0, "status": "PASS"}
        r = aud.check_evidence_payload(obj, known, set())
        self.assertEqual(r["unknown"], [])
        self.assertEqual(r["bad_status"], [])
        bad = {"ok": False, "failed": 2, "checks": [{"sha256": "b" * 64}],
               "status": "FAIL", "exit_code": 1}
        r2 = aud.check_evidence_payload(bad, known, set())
        self.assertEqual(r2["unknown"], ["b" * 64])
        self.assertTrue(any("ok=false" in x for x in r2["bad_status"]))
        self.assertTrue(any("failed=2" in x for x in r2["bad_status"]))
        self.assertTrue(any("status='FAIL'" in x for x in r2["bad_status"]))
        self.assertTrue(any("exit_code=1" in x for x in r2["bad_status"]))

    def test_report_claims_required_facts(self):
        known = {"a" * 64}
        text = ("# t\n## Summary\n## Findings\n## Changes\n## Verification\n## Handoff\n"
                f"pkg {'a'*64} bytes 42\nunknown {'b'*64}\n")
        a = aud.Audit()
        res = aud.check_report_claims(a, text, {}, known, set(),
                                      [("a" * 64, "pkg hash"), ("missing-fact", "missing")], set())
        self.assertEqual([m["fact"] for m in res["missing_facts"]], ["missing"])
        self.assertEqual(res["ledger"]["unknown"], ["b" * 64])
        ids = {c["id"]: c["ok"] for c in a.checks}
        self.assertFalse(ids["claims.report_hash_ledger"])
        self.assertFalse(ids["claims.report_required_facts"])
        self.assertTrue(ids["claims.report_shape"])


class ReleaseDirTests(unittest.TestCase):
    def _fixture(self, tmp: Path, tamper_sums: bool = False):
        pkg = b"PKG-FAKE-CONTENT-" + b"x" * 100
        parts = [("aa", pkg[:40]), ("ab", pkg[40:])]
        pkg_sha = sha(pkg)
        manifest = {
            "schema": "dg.ps4-release-split/1",
            "package": {"name": aud.PKG_NAME, "bytes": len(pkg), "sha256": pkg_sha, "magic": "7f434e54"},
            "split": {"part_count": 2, "chunk_bytes": 40, "max_part_bytes": 40},
            "parts": [{"name": f"{aud.PKG_NAME}.part-{s}", "bytes": len(b), "sha256": sha(b)}
                      for s, b in parts],
            "files": [],
        }
        files = {}
        for s, b in parts:
            (tmp / f"{aud.PKG_NAME}.part-{s}").write_bytes(b)
            files[f"{aud.PKG_NAME}.part-{s}"] = sha(b)
        mbytes = json.dumps(manifest, indent=1).encode()
        (tmp / "release-manifest.json").write_bytes(mbytes)
        files["release-manifest.json"] = sha(mbytes)
        lines = [f"# full_package={aud.PKG_NAME} bytes={len(pkg)} sha256={pkg_sha}"]
        for n, h in files.items():
            lines.append(f"{h} *{n}")
        if tamper_sums:
            lines[1] = f"{'0'*64} *{aud.PKG_NAME}.part-aa"
        sbytes = ("\n".join(lines) + "\n").encode()
        (tmp / "SHA256SUMS.txt").write_bytes(sbytes)
        return pkg, manifest, files

    def test_release_dir_ok(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._fixture(tmp)
            a = aud.Audit()
            r = aud.check_release_dir(a, tmp, aud.PKG_NAME)
            failed = [c["id"] for c in a.checks if not c["ok"]]
            self.assertEqual(failed, [])
            self.assertEqual(len(r["files"]), 4)
            self.assertEqual(r["manifest"]["schema"], "dg.ps4-release-split/1")

    def test_release_dir_tampered_sums(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._fixture(tmp, tamper_sums=True)
            a = aud.Audit()
            aud.check_release_dir(a, tmp, aud.PKG_NAME)
            ids = {c["id"]: c["ok"] for c in a.checks}
            self.assertFalse(ids["release.sha256sums"])
            self.assertTrue(ids["release.files_exact"])


class ShaderTests(unittest.TestCase):
    def test_resolve_shaders_and_checks(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            sdir = tmp / "shaders"
            sdir.mkdir()
            man = {"shaders": []}
            for name, (sz, h) in aud.BASELINE_SHADERS.items():
                # create a dummy file and override pin to its actual hash/size
                data = (name * 10).encode()[:sz]
                (sdir / name).write_bytes(data)
                man["shaders"].append({"file": name, "bytes": len(data), "size": len(data), "sha256": sha(data)})
            mpath = tmp / "shader-manifest.json"
            mpath.write_text(json.dumps(man), encoding="utf-8")
            info = aud.resolve_shaders(sdir, mpath)
            self.assertEqual(info["count"], 5)
            self.assertEqual(info["shader_dir_files"], sorted(aud.BASELINE_SHADERS))
            self.assertFalse(info["manifest_baseline_ok"])  # synthetic hashes differ from pinned
            a = aud.Audit()
            aud.check_shader_info(a, info)
            ids = {c["id"]: c["ok"] for c in a.checks}
            self.assertTrue(ids["shaders.present"])
            self.assertFalse(ids["shaders.baseline5"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
