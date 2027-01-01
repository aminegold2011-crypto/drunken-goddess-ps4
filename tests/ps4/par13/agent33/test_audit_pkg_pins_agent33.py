"""Offline unit/negative-control tests for the P13-A PKG pin audit tool.

Run with:
  python -m unittest discover -s tests/ps4/par13/agent33 -p "test_*.py" -v
"""
from __future__ import annotations

import hashlib
import importlib.util
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
TOOL = REPO / "tools" / "ps4" / "par13" / "agent33" / "audit_pkg_pins_agent33.py"
spec = importlib.util.spec_from_file_location("audit_pkg_pins_agent33", TOOL)
audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit
spec.loader.exec_module(audit)


def make_sfo(fields: dict) -> bytes:
    keys = list(fields)
    key_blob = b"".join(k.encode("utf-8") + b"\x00" for k in keys)
    key_offsets = []
    off = 0
    for k in keys:
        key_offsets.append(off)
        off += len(k.encode("utf-8")) + 1
    data_blob = bytearray()
    data_meta = []
    for k in keys:
        v = fields[k]
        data_offsets = []
        if isinstance(v, str):
            raw = v.encode("utf-8") + b"\x00"
            fmt = 0x0204
        else:
            raw = struct.pack("<I", v)
            fmt = 0x0404
        # align data entries to 4 bytes
        while len(data_blob) % 4:
            data_blob.append(0)
        data_offsets.append(len(data_blob))
        data_blob.extend(raw)
        data_meta.append((fmt, len(raw), len(raw), data_offsets[0]))
    header_size = 0x14 + 16 * len(keys)
    key_start = header_size
    data_start = key_start + len(key_blob)
    while data_start % 4:
        data_start += 1
        key_blob += b"\x00"
    out = bytearray()
    out += b"\x00PSF" + struct.pack("<IIII", 0x101, key_start, data_start, len(keys))
    for (koff, (fmt, plen, pmax, doff)) in zip(key_offsets, data_meta):
        out += struct.pack("<HHIII", koff, fmt, plen, pmax, doff)
    out += key_blob
    while len(out) < data_start:
        out.append(0)
    out += data_blob
    return bytes(out)


def uniform720_manifest() -> dict:
    videos = []
    for i in range(85):
        videos.append(
            {
                "index": i,
                "filename": f"T_MOVIE_{i:02d}.mp4",
                "action": "transcode",
                "input": {"sha256": f"{i:064x}", "bytes": 1000 + i},
                "output": {
                    "sha256": hashlib.sha256(f"out-{i}".encode()).hexdigest(),
                    "bytes": 500 + i,
                    "width": 1280,
                    "height": 720,
                    "video_codec": "h264",
                },
            }
        )
    summary = {
        "inputs": 85,
        "outputs": 85,
        "passed": 85,
        "failed": 0,
        "actions": {"transcode": 85},
        "output_resolutions": {"1280x720": 85},
    }
    mf = {
        "schema": "dgps4.prepared-movies.v1",
        "policy": "uniform720",
        "summary": summary,
        "videos": videos,
    }
    summary["pack_digest_sha256"] = audit.movie_pack_digest(videos)
    return mf


class TestParsers(unittest.TestCase):
    def test_sfo_round_trip(self):
        raw = make_sfo(
            {
                "CONTENT_ID": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                "TITLE": "Drunken Goddess Reflux",
                "APP_TYPE": 1,
                "VERSION": "1.00",
            }
        )
        parsed = audit.parse_sfo_bytes(raw)
        self.assertEqual(parsed["version"], 0x101)
        self.assertEqual(parsed["fields"]["CONTENT_ID"], "IV0000-DGOD00001_00-DRUNKENGODDESS00")
        self.assertEqual(parsed["fields"]["TITLE"], "Drunken Goddess Reflux")
        self.assertEqual(parsed["fields"]["APP_TYPE"], 1)
        self.assertEqual(parsed["fields"]["VERSION"], "1.00")

    def test_sfo_rejects_non_sfo(self):
        with self.assertRaises(ValueError):
            audit.parse_sfo_bytes(b"NOT-A-SFO" + b"\x00" * 32)

    def test_build_info_and_sha256sums(self):
        bi = audit.parse_build_info("a=1\n# comment\n\nb = two words \n")
        self.assertEqual(bi, {"a": "1", "b": "two words"})
        rows = audit.parse_sha256sums(
            "# comment\n" + "a" * 64 + "  file.txt\n" + "B" * 64 + " *star.bin\n"
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["sha256"], "b" * 64)
        self.assertEqual(rows[1]["name"], "star.bin")

    def test_listentries_encrypted_and_plain(self):
        text = (
            "Offset      Size      Flags      Index Enc? Name\n"
            "0x2C40      0x1C0     40000000   0          DIGESTS\n"
            "0x2800      0x100     E0000000   2     3    IMAGE_KEY\n"
        )
        parsed = audit.parse_listentries_log(text)
        self.assertEqual(parsed["entry_count"], 2)
        self.assertEqual(parsed["entries"][0]["name"], "DIGESTS")
        self.assertFalse(parsed["entries"][0]["encrypted"])
        self.assertEqual(parsed["entries"][1]["name"], "IMAGE_KEY")
        self.assertTrue(parsed["entries"][1]["encrypted"])

    def test_diff_trees_detects_missing_and_changed(self):
        a = {"same": {"bytes": 1, "sha256": "aa"}, "changed": {"bytes": 1, "sha256": "a1"},
             "only_a": {"bytes": 2, "sha256": "bb"}}
        b = {"same": {"bytes": 1, "sha256": "aa"}, "changed": {"bytes": 1, "sha256": "b2"},
             "only_b": {"bytes": 3, "sha256": "cc"}}
        d = audit.diff_tree_maps(a, b)
        self.assertEqual(list(d["only_a"]), ["only_a"])
        self.assertEqual(list(d["only_b"]), ["only_b"])
        self.assertEqual(list(d["changed"]), ["changed"])
        self.assertEqual(d["changed"]["changed"]["b"]["sha256"], "b2")


class TestNegativeControls(unittest.TestCase):
    def test_pin_check_detects_wrong_hash_and_missing(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "blob.bin"
            p.write_bytes(b"abc123")
            real_sha = hashlib.sha256(b"abc123").hexdigest()
            actual = {"bytes": 6, "sha256": real_sha}
            ok = audit.pin_check("x", actual, 6, real_sha)
            self.assertTrue(ok["ok"])
            # tampered expected sha must fail
            bad = audit.pin_check("x", actual, 6, "0" * 64)
            self.assertFalse(bad["ok"])
            # tampered size must fail
            bad_size = audit.pin_check("x", actual, 7, real_sha)
            self.assertFalse(bad_size["ok"])
            # missing file must fail
            missing = audit.pin_check("x", None, 6, real_sha)
            self.assertFalse(missing["ok"])

    def test_eboot_token_scan_clean_vs_msys_mangled(self):
        clean = b"\x00VoiceRejected\x00/app0/assets/shaders\x00ps4 gnm\x00"
        res = audit.scan_eboot_tokens(clean)
        self.assertTrue(res["clean_nul_delimited_app0_shader_token"])
        self.assertFalse(res["bad_git_shader_path_present"])
        self.assertEqual(res["bad_git_prefix_count"], 0)

        mangled = b"\x00C:/Program Files/Git/app0/assets/shaders\x00ps4 gnm\x00"
        res = audit.scan_eboot_tokens(mangled)
        self.assertFalse(res["clean_nul_delimited_app0_shader_token"])
        self.assertTrue(res["bad_git_shader_path_present"])
        self.assertEqual(res["bad_git_prefix_count"], 1)
        self.assertEqual(res["drive_qualified_app0_shader_paths"], 1)

        # token without NUL boundary must not count as clean
        no_boundary = b"prefix/app0/assets/shaders\x00"
        res = audit.scan_eboot_tokens(no_boundary)
        self.assertFalse(res["clean_nul_delimited_app0_shader_token"])

    def test_movie_pack_digest_detects_tampering(self):
        videos = [
            {"index": 0, "action": "transcode", "input": {"sha256": "a" * 64},
             "output": {"sha256": "b" * 64, "bytes": 10}},
            {"index": 1, "action": "transcode", "input": {"sha256": "c" * 64},
             "output": {"sha256": "d" * 64, "bytes": 20}},
        ]
        expected = hashlib.sha256(
            f"0\ttranscode\t{'a'*64}\t{'b'*64}\t10\n"
            f"1\ttranscode\t{'c'*64}\t{'d'*64}\t20\n".encode("ascii")
        ).hexdigest()
        self.assertEqual(audit.movie_pack_digest(videos), expected)
        videos[1]["output"]["sha256"] = "e" * 64
        self.assertNotEqual(audit.movie_pack_digest(videos), expected)

    def test_uniform720_semantics_accepts_shipped_shape_and_rejects_stale(self):
        mf = uniform720_manifest()
        sem = audit.movie_manifest_semantics(mf)
        self.assertTrue(sem["uniform720"], sem["problems"])
        self.assertEqual(sem["pack_digest_recomputed"], mf["summary"]["pack_digest_sha256"])

        # stale action-policy manifest (interim 1df0c144 shape) must be rejected
        stale = uniform720_manifest()
        stale["policy"] = "action"
        stale["summary"]["actions"] = {"copy": 18, "remux_faststart": 1, "transcode": 66}
        stale["summary"]["output_resolutions"] = {
            "1280x720": 66, "1320x600": 1, "1920x1080": 18
        }
        stale["videos"][0]["action"] = "copy"
        stale["summary"]["pack_digest_sha256"] = audit.movie_pack_digest(stale["videos"])
        sem = audit.movie_manifest_semantics(stale)
        self.assertFalse(sem["uniform720"])
        self.assertTrue(any("policy" in p for p in sem["problems"]))
        self.assertTrue(any("actions" in p for p in sem["problems"]))

        # tampered pack digest must be reported
        tampered = uniform720_manifest()
        tampered["summary"]["pack_digest_sha256"] = "f" * 64
        sem = audit.movie_manifest_semantics(tampered)
        self.assertFalse(sem["uniform720"])
        self.assertTrue(any("pack_digest" in p for p in sem["problems"]))

    def test_pkg_digest_negative_control(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.pkg"
            p.write_bytes(b"\x7fCNT" + b"payload")
            d = audit.pkg_digests(p)
            self.assertEqual(d["bytes"], 11)
            self.assertEqual(d["magic"], "7f434e54")
            self.assertEqual(d["sha256"], hashlib.sha256(b"\x7fCNTpayload").hexdigest())
            self.assertEqual(d["md5"], hashlib.md5(b"\x7fCNTpayload").hexdigest())


if __name__ == "__main__":
    unittest.main()
