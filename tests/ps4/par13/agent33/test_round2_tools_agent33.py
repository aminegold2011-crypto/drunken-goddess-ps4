"""Offline unit/negative-control tests for the par13 agent-33 round-2 tools:

  tools/ps4/par13/agent33/audit_eboot_self_agent33.py
  tools/ps4/par13/agent33/audit_owner_report_agent33.py
  tools/ps4/par13/agent33/consolidate_mirror_runs_agent33.py

Run with:
  python -m unittest discover -s tests/ps4/par13/agent33 -p "test_*.py" -v
"""
from __future__ import annotations

import importlib.util
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
TOOLS = REPO / "tools" / "ps4" / "par13" / "agent33"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


eboot_audit = _load("audit_eboot_self_agent33", TOOLS / "audit_eboot_self_agent33.py")
owner_audit = _load("audit_owner_report_agent33", TOOLS / "audit_owner_report_agent33.py")
mirror_consolidate = _load("consolidate_mirror_runs_agent33",
                           TOOLS / "consolidate_mirror_runs_agent33.py")

ELF_EHDR_FMT = "<16sHHIQQQIHHHHHH"
ELF_PHDR_FMT = "<IIQQQQQQ"


def make_synthetic_eboot() -> bytes:
    """Build a minimal create-fself-shaped fake SELF with one wrapped PT_LOAD."""
    payload = bytes(range(256)) * 4
    seg_len = len(payload)
    num_entries = 2
    embedded_elf_off = 0x20 + num_entries * 0x20  # 0x60
    ex_info = 64
    npdrm = 48
    elf_header_table = 0x40 + 56  # e_phoff + 1 * phentsize
    header_size = eboot_audit.align_up(embedded_elf_off + elf_header_table, 16) + ex_info + npdrm
    meta_size = num_entries * 80 + 80 + 0x100
    meta_off = header_size + meta_size
    meta_filesz = 32  # one 0x4000 block -> one 32-byte empty digest
    data_off = eboot_audit.align_up(meta_off + meta_filesz, 16)
    file_size = data_off + seg_len

    elf = bytearray(elf_header_table)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
    struct.pack_into(
        ELF_EHDR_FMT, elf, 0, ident, 0xFE10, 0x3E, 1, 0x1000, 0x40, 0, 0,
        64, 56, 1, 64, 1, 0)
    struct.pack_into(ELF_PHDR_FMT, elf, 0x40, 1, 5, 0x100, 0, 0, seg_len, seg_len, 0x4000)

    common = struct.pack("<4s4B", b"\x4f\x15\x3d\x1d", 0, 1, 1, 0x12)
    ext = struct.pack("<I2HQ2H4x", 0x101, header_size, meta_size, file_size, num_entries, 0x22)
    meta_props = (1 << 16) | ((1) << 20)  # has_digests, segment_index = 1 (paired data entry)
    data_props = (1 << 11) | (2 << 12) | (0 << 20)  # has_blocks, block_size 0x4000, phdr 0
    entries = struct.pack("<4Q", meta_props, meta_off, meta_filesz, meta_filesz)
    entries += struct.pack("<4Q", data_props, data_off, seg_len, seg_len)

    buf = bytearray(file_size)
    buf[0:len(common)] = common
    buf[len(common):len(common) + len(ext)] = ext
    buf[0x20:0x20 + len(entries)] = entries
    buf[embedded_elf_off:embedded_elf_off + len(elf)] = elf
    buf[meta_off:meta_off + meta_filesz] = b"\x00" * meta_filesz
    buf[data_off:data_off + seg_len] = payload
    return bytes(buf)


def make_delivery_run(kind: str, **overrides) -> dict:
    observed = {
        "bytes": mirror_consolidate.EXPECT_BYTES,
        "sha256": mirror_consolidate.EXPECT_SHA,
        "md5": mirror_consolidate.EXPECT_MD5,
        "magic": "7f434e54",
    }
    if kind == "download":
        checks = [{"id": "gofile_page_code_parsed", "ok": True},
                  {"id": "resolved_file_id", "ok": True}]
        total = 19
        run = {
            "schema": "x", "tool": "verify_delivery_download.py", "tool_version": "1.3.0",
            "generated_utc": "2027-01-01T03:00:00Z", "mode": "final",
            "source": {"kind": "url", "url": "https://gofile.io/d/test"},
            "observed": observed, "checks": checks,
            "summary": {"total": total, "passed": total, "failed": 0},
            "failures": [], "elapsed_seconds": 17.2,
            "verdict": "DELIVERY_DOWNLOAD_PASS",
        }
    else:
        checks = [{"id": "local_file_exists", "ok": True},
                  {"id": "sha256_matches_expected", "ok": True}]
        total = 53
        manifest_row = {
            "rel": "assets/prepared_movies_manifest.json", "exists": True,
            "bytes": 292017, "sha256": mirror_consolidate.EXPECT_MANIFEST_SHA,
            "semantic_ok": True, "is_uniform720": True,
        }
        run = {
            "schema": "x", "tool": "verify_delivery_download.py", "tool_version": "1.3.0",
            "generated_utc": "2027-01-01T03:10:00Z", "mode": "final",
            "source": {"kind": "path"},
            "observed": observed, "checks": checks,
            "summary": {"total": total, "passed": total, "failed": 0},
            "failures": [], "elapsed_seconds": 33.0,
            "pkgtool": {"version": ["PkgTool (c) 2020 Maxton",
                                    "LibOrbisPkg version 0.2.231.0"]},
            "payload": {
                "total_files": 422,
                "boot_pins": [{"rel": f"boot{i}", "ok": True} for i in range(3)],
                "shaders": [{"rel": f"shader{i}", "ok": True} for i in range(7)],
                "movie_manifests": [dict(manifest_row) for _ in range(3)],
                "movie_manifest_parsed": {
                    "schema": "dgps4.prepared-movies.v1", "policy": "uniform720",
                    "inputs": 85, "outputs": 85, "passed": 85, "failed": 0,
                },
                "eboot": {"bytes": 6904240, "sha256": mirror_consolidate.EXPECT_EBOOT_SHA},
                "extras_total": 321, "asset_files": 96,
            },
            "verdict": "DELIVERY_DOWNLOAD_PASS",
        }
    for k, v in overrides.items():
        run[k] = v
    return run


def write_runs(tmp: Path, specs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    pairs = []
    for name, kind in specs:
        base, k = name.split(".")
        path = tmp / f"{name}.json"
        path.write_text(json.dumps(make_delivery_run(kind)), encoding="utf-8")
        pairs.append((name, str(path)))
    return pairs


class EbootSelfAuditTests(unittest.TestCase):
    def test_decode_entry_real_artifact_props(self):
        # props observed in the shipped eboot (see r2_eboot_embedding.json)
        meta = eboot_audit.decode_self_entry(0, 0x110004, 1952, 12704, 12704)
        self.assertTrue(meta["is_meta"])
        self.assertFalse(meta["has_blocks"])
        self.assertEqual(meta["seg_idx"], 1)
        self.assertEqual(meta["signed"], 1)
        self.assertEqual(meta["encrypted"], 0)
        data = eboot_audit.decode_self_entry(1, 0x2804, 14656, 6504448, 6504448)
        self.assertFalse(data["is_meta"])
        self.assertTrue(data["has_blocks"])
        self.assertEqual(data["block_size"], 0x4000)
        self.assertEqual(data["seg_idx"], 0)
        data8 = eboot_audit.decode_self_entry(7, 0x802804, 6668480, 235760, 235760)
        self.assertEqual(data8["seg_idx"], 8)
        self.assertTrue(data8["has_blocks"])

    def test_parse_self_embedded_elf_and_loaded_view(self):
        data = make_synthetic_eboot()
        si = eboot_audit.parse_self(data)
        self.assertTrue(si["magic_ok"])
        self.assertEqual(si["embedded_elf_offset"], 0x60)
        self.assertEqual(len(si["entries"]), 2)
        self.assertEqual(si["file_size"], len(data))
        elf = eboot_audit.parse_embedded_elf(data, si["embedded_elf_offset"])
        self.assertEqual(elf["e_type"], 0xFE10)
        self.assertEqual(elf["e_phnum"], 1)
        self.assertEqual(elf["phdrs"][0]["type_name"], "PT_LOAD")
        loaded = eboot_audit.build_loaded_view(elf, si, data, elf["phdrs"][0]["offset"] + elf["phdrs"][0]["filesz"])
        self.assertEqual(len(loaded["segments"]), 1)
        seg = loaded["segments"][0]
        self.assertEqual(seg["seg_idx"], 0)
        self.assertEqual(seg["elf_offset"], 0x100)
        self.assertEqual(loaded["view"][0x100:0x100 + 1024], bytes(range(256)) * 4)
        # token-region mapping: a byte inside SELF data entry maps to ELF offset
        loc = eboot_audit.region_for_eboot_offset(seg["self_offset"] + 5, si, loaded["segments"])
        self.assertEqual(loc["region"], "self_data_segment")
        self.assertEqual(loc["seg_idx"], 0)
        self.assertEqual(loc["elf_offset"], 0x105)

    def test_parse_negative_controls(self):
        data = bytearray(make_synthetic_eboot())
        with self.assertRaises(ValueError):
            eboot_audit.parse_self(bytes(data[:40]))
        bad = bytearray(data)
        bad[0x60:0x64] = b"NOPE"
        si = eboot_audit.parse_self(bytes(data))
        with self.assertRaises(ValueError):
            eboot_audit.parse_embedded_elf(bytes(bad), si["embedded_elf_offset"])

    def test_helpers(self):
        self.assertEqual(eboot_audit.align_up(0x1001, 0x10), 0x1010)
        self.assertEqual(eboot_audit.merge_ranges([(0, 10), (5, 12), (20, 30)]),
                         [(0, 12), (20, 30)])
        self.assertEqual(eboot_audit.find_all(b"ababa", b"aba"), [0, 2])
        self.assertEqual(eboot_audit.sha256_bytes(b""),
                         "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")


class MirrorConsolidateTests(unittest.TestCase):
    def test_pass_case(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            pairs = write_runs(tmp, [
                ("official.download", "download"), ("official.local", "local"),
                ("agent25.download", "download"), ("agent25.local", "local"),
                ("agent38.download", "download"),
            ])
            report = mirror_consolidate.consolidate(pairs)
            self.assertEqual(report["verdict"], "PASS")
            self.assertEqual(report["summary"], {"total": 7, "passed": 7, "failed": 0})
            self.assertEqual(len(report["mirrors"]), 2)
            a25 = next(m for m in report["mirrors"] if m["mirror"] == "agent25")
            a38 = next(m for m in report["mirrors"] if m["mirror"] == "agent38")
            self.assertTrue(a25["raw_download_byte_identical"])
            self.assertTrue(a25["full_payload_verified"])
            self.assertTrue(a38["raw_download_byte_identical"])
            self.assertIsNone(a38["full_payload_verified"])

    def test_mismatched_mirror_sha_fails(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            pairs = write_runs(tmp, [
                ("official.download", "download"), ("official.local", "local"),
                ("agent25.download", "download"), ("agent25.local", "local"),
                ("agent38.download", "download"),
            ])
            bad = json.loads(Path(pairs[4][1]).read_text(encoding="utf-8"))
            bad["observed"]["sha256"] = "0" * 64
            Path(pairs[4][1]).write_text(json.dumps(bad), encoding="utf-8")
            report = mirror_consolidate.consolidate(pairs)
            self.assertEqual(report["verdict"], "FAIL")
            self.assertIn("R3_mirror_agent38_raw_download_byte_identical", report["failures"])
            self.assertIn("R5_all_runs_identical", report["failures"])

    def test_bad_payload_pins_fail(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            pairs = write_runs(tmp, [
                ("official.download", "download"), ("official.local", "local"),
                ("agent25.download", "download"), ("agent25.local", "local"),
                ("agent38.download", "download"),
            ])
            bad = json.loads(Path(pairs[1][1]).read_text(encoding="utf-8"))
            bad["payload"]["total_files"] = 421
            bad["payload"]["movie_manifests"][0]["sha256"] = "1" * 64
            Path(pairs[1][1]).write_text(json.dumps(bad), encoding="utf-8")
            report = mirror_consolidate.consolidate(pairs)
            self.assertEqual(report["verdict"], "FAIL")
            self.assertIn("R2_official_local_payload_pass", report["failures"])

    def test_missing_run_file_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            pairs = write_runs(tmp, [
                ("official.download", "download"), ("official.local", "local"),
                ("agent25.download", "download"), ("agent38.download", "download"),
            ])
            pairs.append(("agent25.local", str(tmp / "does_not_exist.json")))
            report = mirror_consolidate.consolidate(pairs)
            self.assertEqual(report["verdict"], "FAIL")
            self.assertIn("R0_runs_present", report["failures"])


class OwnerReportAuditHelperTests(unittest.TestCase):
    def test_pure_helpers(self):
        self.assertEqual(owner_audit.count_token(b"ababa", b"aba"), 2)
        self.assertEqual(owner_audit.parse_kv("# c\nA=1\nB = 2 \nnoeq\n"), {"A": "1", "B": "2"})
        self.assertEqual(owner_audit.norm_ws("a  b\n c"), "a b c")
        self.assertEqual(owner_audit.markdown_headings("# T\n## Summary\ntext\n### Sub"),
                         ["# T", "## Summary", "### Sub"])
        self.assertEqual(owner_audit.git_blob_sha1(b""),
                         "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
        self.assertEqual(owner_audit.git_blob_sha1(b"hello\n"),
                         "ce013625030ba8dba906f756967f9e9ca394464a")

    def test_audit_on_missing_inputs_fails_gracefully(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            owner = tmp / "owner.md"
            owner.write_text(
                "# par13\n\n## Summary\n" + ("filler " * 200) + "\n## Changes\n- x\n"
                "## Verification\n- y\n- [ ] unchecked\n", encoding="utf-8")
            report = owner_audit.audit(tmp / "not_a_git_repo", owner)
            self.assertEqual(report["verdict"], "FAIL")
            self.assertGreater(report["summary"]["checks_total"], 10)
            self.assertGreaterEqual(report["summary"]["checks_failed"], 1)
            ids = {c["id"] for c in report["checks"]}
            self.assertIn("O1_owner_report_shape", ids)
            self.assertIn("C1_agent33_claim_contradicted", ids)
            o1 = next(c for c in report["checks"] if c["id"] == "O1_owner_report_shape")
            # O1 only checks the required section headings/length; unchecked box is
            # caught by report validation, not this audit.
            self.assertTrue(o1["ok"])


if __name__ == "__main__":
    unittest.main()
