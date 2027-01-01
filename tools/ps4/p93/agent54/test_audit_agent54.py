#!/usr/bin/env python3
"""Unit and negative-control tests for audit_embedded_elf_shaders_agent54.py.

Self-contained: builds synthetic ELF64 / fSELF / PSSA-GNM shader / PSF bytes so
the tests run on any machine without game data.  Real-artifact negative/positive
controls run when DG54_AUDIT_DATA points at a directory containing the known
local evidence copies (be81fbd2.elf, a50_stage_eboot.bin, a44_canonical_small,
a24_uroot_small); those tests are skipped when the files are absent.

Run:  python test_audit_agent54.py -v
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import struct
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_embedded_elf_shaders_agent54 as A  # noqa: E402

DATA = pathlib.Path(os.environ.get("DG54_AUDIT_DATA", r"C:\dgps4-a54\work\p93_agent54"))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build_synthetic_elf(host_mangled: bool = False) -> tuple[bytes, dict]:
    """Build a tiny ELF64 ET_EXEC with two PT_LOAD segments, a
    default_ps4_shader_dir() symbol whose LEA targets the shader-dir token, and
    the runtime marker strings the audit expects."""
    ehdr_size = 64
    phdr_size = 56
    phnum = 2
    phoff = ehdr_size
    data_start = 0x100
    seg0_off, seg0_size = 0x100, 0x400
    seg1_off, seg1_size = 0x500, 0x100
    total = seg1_off + seg1_size
    buf = bytearray(total)
    # payload segment 0 at vaddr 0x100000: code at +0, token at +0x100
    seg0_va = 0x100000
    seg1_va = 0x200000
    token_off = seg0_off + 0x100
    token_va = seg0_va + 0x100
    if host_mangled:
        token = b"C:/Program Files/Git/app0/assets/shaders"
    else:
        token = b"/app0/assets/shaders"
    buf[token_off:token_off + len(token)] = token
    # function at seg0 file offset 0x100: LEA rdi, [rip+disp32]
    func_off = seg0_off
    func_va = seg0_va
    disp = token_va - (func_va + 7)
    code = b"\x48\x8d\x3d" + struct.pack("<i", disp)
    buf[func_off:func_off + len(code)] = code
    # required runtime tokens in seg0 (avoid clobbering token/code)
    extra = (b"\x00DG_PS4_SHADER_DIR\x00clear.frag.sb\x00blueprint_probe.json\x00"
             b"title.json\x00video_inventory.json\x00prepared_movies_manifest\x00"
             b"/app0/a\x00/app0/b\x00/app0/c\x00/app0/d\x00")
    ex_off = seg0_off + 0x180
    assert ex_off + len(extra) <= seg0_off + seg0_size
    buf[ex_off:ex_off + len(extra)] = extra
    # segment 1: RW tail with an x86 byte pattern "F:\" inside code (not a
    # printable string) to prove drive-path scanning ignores raw code bytes.
    buf[seg1_off:seg1_off + 16] = b"\x46\x3a\x5c\x12\xff\x00\x00\x00\x90\x90\x90\x90\x90\x90\x90\x90"

    # sections: null, .text, .symtab, .strtab
    shoff = total
    shnum = 4
    shstr = b"\x00.text\x00.symtab\x00.strtab\x00"
    shstr_off = shoff + shnum * 64
    strtab = b"\x00" + b"_ZN2dg6render22default_ps4_shader_dirEv\x00"
    strtab_off = shstr_off + len(shstr)
    symtab_off = (strtab_off + len(strtab) + 7) & ~7
    sym = struct.pack("<IBBHQQ", 1, 0x12, 0, 1, func_va, 7)
    symtab = struct.pack("<IBBHQQ", 0, 0, 0, 0, 0, 0) + sym
    end = symtab_off + len(symtab)
    buf.extend(b"\x00" * (end - len(buf)))
    buf[symtab_off:symtab_off + len(symtab)] = symtab
    buf[strtab_off:strtab_off + len(strtab)] = strtab
    buf[shstr_off:shstr_off + len(shstr)] = shstr

    # ELF header
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
    struct.pack_into("<16sHHIQQQIHHHHHH", buf, 0, ident, 3, 62, 1, 0, phoff,
                     shoff, 0, ehdr_size, phdr_size, phnum, 64, shnum, 0)
    # program headers
    struct.pack_into("<2I6Q", buf, phoff, 1, 5, seg0_off, seg0_va, seg0_va,
                     seg0_size, seg0_size, 0x1000)
    struct.pack_into("<2I6Q", buf, phoff + 56, 1, 6, seg1_off, seg1_va, seg1_va,
                     seg1_size, seg1_size, 0x1000)
    # section headers (only type/offset/size/link/entsize matter to parse_elf)
    def sh(name, typ, flags, addr, off, size, link, info, align, entsize):
        return struct.pack("<IIQQQQIIQQ", name, typ, flags, addr, off, size,
                           link, info, align, entsize)
    buf[shoff:shoff + 64] = sh(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    buf[shoff + 64:shoff + 128] = sh(1, 1, 6, seg0_va, seg0_off, seg0_size, 0, 0, 16, 0)
    buf[shoff + 128:shoff + 192] = sh(11, 2, 0, 0, symtab_off, len(symtab), 3, 1, 8, 24)
    buf[shoff + 192:shoff + 256] = sh(19, 3, 0, 0, strtab_off, len(strtab), 0, 0, 1, 0)
    info = {
        "seg0": (seg0_off, seg0_size), "seg1": (seg1_off, seg1_size),
        "seg0_va": seg0_va, "token_off": token_off, "token_va": token_va,
        "func_va": func_va,
    }
    return bytes(buf), info


def build_synthetic_fself(elf: bytes, info: dict, in_path: str | None = None) -> bytes:
    """Build a minimal 4-entry fSELF whose data blobs are exact ELF slices."""
    in_path = in_path or "C:/dgps4-a30/work/synthetic/out/drunken_goddess.elf"
    n_entries = 4
    hdr = 32
    ehdr_off = hdr + n_entries * 32
    # embedded ELF header + phdrs copy
    ehdr = elf[:64 + 56 * 2]
    meta = bytearray(ehdr)
    meta_off = ehdr_off
    meta.extend(b"\x00\x00\x00\x00")
    path_off = meta_off + len(meta)
    path_blob = in_path.encode("ascii") + b"\x00"
    meta.extend(path_blob)
    blob0_off = (ehdr_off + len(meta) + 0x1F) & ~0x1F
    seg0_off, seg0_size = info["seg0"]
    seg1_off, seg1_size = info["seg1"]
    blob0 = elf[seg0_off:seg0_off + seg0_size]
    blob1 = elf[seg1_off:seg1_off + seg1_size]
    blob1_off = blob0_off + len(blob0)
    total = blob1_off + len(blob1)
    out = bytearray(total)
    # SELF header (32 bytes): magic, ver/mode/endian/attribs, key_type,
    # header_size, meta_size, file_size, num_entries, flags, 4 pad bytes.
    out[0:4] = A.FSELF_MAGIC
    out[4:8] = bytes([0, 1, 1, 0x12])
    struct.pack_into("<I2HQ2H", out, 8, 0x101, 64, 64, total, n_entries, 0x22)
    # entries: even = metadata (no blocks), odd = data blob (has_blocks bit 11)
    blob_flag = 1 << 11
    ents = [
        (0x110004, meta_off, 0x30, 0x30),
        (0x2804 | blob_flag, blob0_off, len(blob0), len(blob0)),
        (0x310004, path_off, len(path_blob), len(path_blob)),
        (0x102804 | blob_flag, blob1_off, len(blob1), len(blob1)),
    ]
    for i, (props, off, fsz, msz) in enumerate(ents):
        struct.pack_into("<4Q", out, 32 + i * 32, props, off, fsz, msz)
    out[ehdr_off:ehdr_off + len(ehdr)] = ehdr
    out[path_off:path_off + len(path_blob)] = path_blob
    out[blob0_off:blob0_off + len(blob0)] = blob0
    out[blob1_off:blob1_off + len(blob1)] = blob1
    # e_phoff inside embedded ehdr must make headers_in_bounds happy
    return bytes(out)


def build_synthetic_shader(stage: int, target: int = 1,
                          gcn_code: bytes = b"\x00" * 8 + bytes(range(1, 25))) -> bytes:
    """Build a valid PSSL+OrbShdr GNM .sb accepted by validate_shader_bytes."""
    pssl = bytearray(0x24)
    pssl[0] = 8       # ver major
    pssl[1] = 4       # ver minor must be 4
    pssl[13] = 1      # code type ISA
    struct.pack_into("<I", pssl, 16, len(gcn_code))
    gnm = struct.pack("<IIHBBBB", A.GNM_SHADER_FILE_HEADER_ID, 0, 0, stage, 0, 0, target)
    # GNM file header layout used by validate_shader_bytes: magic at +0 (4),
    # gnm_type at +8, target at +11 -> pad/arrange accordingly.
    gnm = bytearray(16)
    struct.pack_into("<I", gnm, 0, A.GNM_SHADER_FILE_HEADER_ID)
    gnm[8] = stage
    gnm[11] = target
    orbshdr_off = 0x24 + 16 + len(gcn_code)
    binfo = bytearray(0x1C)
    binfo[0:8] = b"OrbShdr\x00"
    struct.pack_into("<I", binfo, 8, (len(gcn_code) & 0xFFFFFF) << 8)
    binfo[12] = 0            # chunk_off
    binfo[13] = 0            # num slots
    struct.pack_into("<I", binfo, 16, 0x11111111)
    struct.pack_into("<I", binfo, 20, 0x22222222)
    pad = bytes((-len(gcn_code)) & 0x7)
    crc_region = bytes(gcn_code) + pad + bytes(binfo[:24])
    struct.pack_into("<I", binfo, 24, A.ps4_crc32(crc_region))
    return bytes(pssl) + bytes(gnm) + gcn_code + bytes(binfo)


def build_synthetic_sfo(entries: dict) -> bytes:
    """Build a PSF param.sfo (magic \\0PSF) from {key: (fmt, value)}."""
    key_blob = bytearray()
    data_blob = bytearray()
    index = bytearray()
    for key, (fmt, value) in entries.items():
        key_off = len(key_blob)
        key_blob += key.encode("utf-8") + b"\x00"
        if fmt == 0x204:
            raw = value.encode("utf-8") + b"\x00"
        elif fmt == 0x404:
            raw = struct.pack("<I", value)
        else:
            raw = bytes(value)
        data_off = len(data_blob)
        data_blob += raw
        index += struct.pack("<HHIII", key_off, fmt, len(raw), len(raw), data_off)
    key_table_off = 20 + len(index)
    data_table_off = key_table_off + len(key_blob)
    header = struct.pack("<4s4I", b"\x00PSF", 0x101, key_table_off, data_table_off, len(entries))
    return header + bytes(index) + bytes(key_blob) + bytes(data_blob)


class SyntheticTests(unittest.TestCase):
    def test_shader_token_scan_clean_and_mangled(self):
        good = A.scan_shader_tokens(b"\x00/app0/assets/shaders\x00")
        self.assertEqual(len(good["clean_token_offsets"]), 1)
        self.assertEqual(len(good["host_mangled_offsets"]), 0)
        bad = A.scan_shader_tokens(b"\x00C:/Program Files/Git/app0/assets/shaders\x00")
        self.assertEqual(len(bad["clean_token_offsets"]), 0)
        self.assertGreaterEqual(len(bad["host_mangled_offsets"]), 1)
        # raw code bytes that resemble F:\ must not count as a drive path
        code = A.scan_shader_tokens(b"\x00\x01\x46\x3a\x5c\x12\xff\x00")
        self.assertEqual(code["drive_path_offsets"], [])
        self.assertEqual(len(A.scan_shader_tokens(b"\x00C:/x/y\x00")["drive_path_offsets"]), 1)

    def test_synthetic_good_elf_passes(self):
        elf, info = build_synthetic_elf()
        s = sha(elf)
        c = A.Checks()
        r = A.audit_elf_bytes(c, elf, s, {s}, set())
        self.assertEqual([x["name"] for x in c.failed()], [], c.failed())
        self.assertEqual(r["info"]["clean_token_offsets"], [hex(info["token_off"])])
        self.assertGreaterEqual(len(r["info"]["default_ps4_shader_dir"]["clean_refs"]), 1)

    def test_synthetic_bad_elf_fails_all_shader_checks(self):
        elf, info = build_synthetic_elf(host_mangled=True)
        s = sha(elf)
        c = A.Checks()
        A.audit_elf_bytes(c, elf, s, {s}, set())
        failed = {x["name"] for x in c.failed()}
        self.assertIn("elf.shader_token.clean_exactly_one", failed)
        self.assertIn("elf.shader_token.no_host_mangled", failed)
        self.assertIn("elf.no_windows_drive_paths", failed)
        self.assertIn("elf.machine_code.refs_clean_shader_token", failed)

    def test_forbidden_elf_prefix_rejected(self):
        elf, _ = build_synthetic_elf()
        c = A.Checks()
        bad_sha = "be81fbd2" + "0" * 56
        A.audit_elf_bytes(c, elf, bad_sha, {bad_sha}, set())
        names = {x["name"] for x in c.failed()}
        self.assertIn("elf.not_forbidden", names)

    def test_synthetic_good_self_passes_and_reproduces_elf_match(self):
        elf, info = build_synthetic_elf()
        self_b = build_synthetic_fself(elf, info)
        c = A.Checks()
        parsed = A.parse_elf(elf)
        e = A.audit_eboot_bytes(c, self_b, sha(self_b), elf, parsed, None, False)
        self.assertEqual([x["name"] for x in c.failed()], [], c.failed())
        self.assertEqual(e["matched_exact_bytes"], info["seg0"][1] + info["seg1"][1])
        self.assertEqual(e["pt_load_coverage"]["uncovered"], 0)
        self.assertEqual(e["embedded_input_paths"][0]["value"],
                         "C:/dgps4-a30/work/synthetic/out/drunken_goddess.elf")

    def test_synthetic_bad_self_fails(self):
        elf, info = build_synthetic_elf(host_mangled=True)
        self_b = build_synthetic_fself(elf, info)
        c = A.Checks()
        parsed = A.parse_elf(elf)
        A.audit_eboot_bytes(c, self_b, sha(self_b), elf, parsed, None, False)
        failed = {x["name"] for x in c.failed()}
        self.assertIn("eboot.shader_token.no_host_mangled", failed)
        self.assertIn("eboot.shader_token.clean_exactly_one", failed)
        self.assertIn("eboot.windows_paths_only_in_input_path", failed)

    def test_self_rejects_elf_mismatch(self):
        elf, info = build_synthetic_elf()
        other, _ = build_synthetic_elf(host_mangled=False)
        # make other differ in 32 bytes of segment 0 (too many for the
        # create-fself-patched-tail tolerance -> blob unmatched)
        other_b = bytearray(other)
        for k in range(0x110, 0x130):
            other_b[k] ^= 0xFF
        other = bytes(other_b)
        self_b = build_synthetic_fself(elf, info)
        c = A.Checks()
        parsed = A.parse_elf(other)
        A.audit_eboot_bytes(c, self_b, sha(self_b), other, parsed, None, False)
        failed = {x["name"] for x in c.failed()}
        self.assertIn("eboot.embedded_elf.all_pt_load_covered", failed)

    def test_shader_validation_and_crc(self):
        vert = build_synthetic_shader(1)
        frag = build_synthetic_shader(2)
        r = A.validate_shader_bytes("x.vert.sb", vert)
        self.assertEqual(r["gnm_type"], 1)
        self.assertEqual(r["gnm_target"], 1)
        r = A.validate_shader_bytes("x.frag.sb", frag)
        self.assertEqual(r["gnm_type"], 2)
        bad = bytearray(frag)
        bad[52 + 8] ^= 0x01  # byte 8 of GCN code (non-skipped CRC index)
        with self.assertRaises(ValueError):
            A.validate_shader_bytes("x.frag.sb", bytes(bad))
        with self.assertRaises(ValueError):
            A.validate_shader_bytes("x.vert.sb", frag)  # wrong stage

    def test_shader_manifest_regeneration_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            for i, name in enumerate(A.SHADER_NAMES):
                d.joinpath(name).write_bytes(build_synthetic_shader(1 if ".vert." in name else 2))
            b1, entries1, errors1 = A.regenerate_shader_manifest(d)
            b2, entries2, errors2 = A.regenerate_shader_manifest(d)
            self.assertEqual(b1, b2)
            self.assertEqual(len(entries1), 7)
            self.assertEqual(errors1, [])
            m = json.loads(b1)
            self.assertEqual(m["schema"], 1)
            self.assertEqual(m["target"], "base")
            self.assertEqual(m["gnm_target_mode"], 1)
            self.assertEqual([e["file"] for e in m["shaders"]], sorted(A.SHADER_NAMES))

    def test_sfo_parser(self):
        sfo = build_synthetic_sfo({
            "APP_TYPE": (0x404, 1),
            "APP_VER": (0x204, "1.00"),
            "TITLE": (0x204, "Drunken Goddess Reflux"),
        })
        r = A.parse_param_sfo(sfo)
        self.assertEqual(r["entry_count"], 3)
        self.assertEqual(r["entries"]["APP_TYPE"]["value"], 1)
        self.assertEqual(r["entries"]["APP_VER"]["value"], "1.00")
        self.assertEqual(r["entries"]["TITLE"]["value"], "Drunken Goddess Reflux")
        with self.assertRaises(ValueError):
            A.parse_param_sfo(b"\x00PSF" + b"\x00" * 8)

    def test_listentries_parser(self):
        sample = (
            "Offset      Size      Flags      Index Enc? Name\n"
            "0x2C40      0x1C0     40000000   0          DIGESTS\n"
            "0x2800      0x100     E0000000   2     3    IMAGE_KEY\n"
            "0x2CF70     0x434     00000000   9          PARAM_SFO\n"
            "0x2F3B0     0x954D    00000000   13         ICON0_PNG\n"
        )
        entries = A.parse_listentries(sample)
        self.assertEqual([e["name"] for e in entries],
                         ["DIGESTS", "IMAGE_KEY", "PARAM_SFO", "ICON0_PNG"])
        self.assertEqual(entries[1]["index"], 2)
        self.assertTrue(entries[1]["encrypted"])
        self.assertEqual(entries[3]["size"], 0x954D)


@unittest.skipUnless(DATA.is_dir(), f"real evidence dir {DATA} absent")
class RealEvidenceTests(unittest.TestCase):
    def test_be81fbd2_fails_shader_dir_checks(self):
        p = DATA / "be81fbd2.elf"
        if not p.is_file():
            self.skipTest("be81fbd2.elf absent")
        b = p.read_bytes()
        s = sha(b)
        self.assertTrue(s.startswith("be81fbd2"))
        c = A.Checks()
        r = A.audit_elf_bytes(c, b, s, {s}, set())
        failed = {x["name"] for x in c.failed()}
        for name in ("elf.not_forbidden", "elf.shader_token.clean_exactly_one",
                     "elf.shader_token.no_host_mangled", "elf.no_windows_drive_paths",
                     "elf.machine_code.refs_clean_shader_token"):
            self.assertIn(name, failed)
        self.assertEqual(r["info"]["clean_token_offsets"], [])
        self.assertGreaterEqual(r["info"]["shader_tokens"]["host_mangled_offsets"], 1)

    def test_a1b86d9f_passes(self):
        p = DATA / "a44_canonical_small" / "drunken_goddess.elf"
        if not p.is_file():
            self.skipTest("a44 ELF absent")
        b = p.read_bytes()
        s = sha(b)
        self.assertEqual(s, "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7")
        c = A.Checks()
        A.audit_elf_bytes(c, b, s, set(), set())
        self.assertEqual([x["name"] for x in c.failed()], [], c.failed())

    def test_a50_bad_eboot_fails(self):
        p = DATA / "a50_stage_eboot.bin"
        if not p.is_file():
            self.skipTest("a50 eboot absent")
        b = p.read_bytes()
        c = A.Checks()
        A.audit_eboot_bytes(c, b, sha(b), None, None, None, False)
        failed = {x["name"] for x in c.failed()}
        self.assertIn("eboot.shader_token.clean_exactly_one", failed)
        self.assertIn("eboot.shader_token.no_host_mangled", failed)
        self.assertIn("eboot.embedded_elf_available", failed)

    def test_a44_eboot_and_create_fself_repro(self):
        d = DATA / "a44_canonical_small"
        tool = DATA / "toolchain" / "windows" / "create-fself.exe"
        if not (d / "drunken_goddess.eboot.bin").is_file() or not tool.is_file():
            self.skipTest("a44 eboot or create-fself absent")
        eb = (d / "drunken_goddess.eboot.bin").read_bytes()
        elf = (d / "drunken_goddess.elf").read_bytes()
        parsed = A.parse_elf(elf)
        c = A.Checks()
        e = A.audit_eboot_bytes(c, eb, sha(eb), elf, parsed, tool, True)
        self.assertEqual([x["name"] for x in c.failed()], [], c.failed())
        rep = e["create_fself_repro"]
        self.assertTrue(rep["eboot_byte_identical"])
        self.assertEqual(rep["reproduced_oelf_sha256"],
                         "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3")

    def test_shader_manifest_8cfd506e_from_real_shaders(self):
        d = DATA / "a24_uroot_small"
        if not (d / "assets" / "shaders").is_dir():
            self.skipTest("real shader dir absent")
        c = A.Checks()
        info = A.audit_shaders_tree(c, d)
        self.assertEqual([x["name"] for x in c.failed()], [], c.failed())
        self.assertEqual(info["regenerated_manifest"]["sha256"],
                         A.SHADER_MANIFEST_SHA256)
        self.assertEqual(info["regenerated_manifest"]["bytes"], 3059)

    def test_real_boot_pins_and_manifests_canonical(self):
        d = DATA / "a24_uroot_small"
        if not (d / "movies" / "prepared_movies_manifest.json").is_file():
            self.skipTest("real uroot subset absent")
        for rel, size, want in A.BOOT_FILES:
            p = d / rel
            self.assertTrue(p.is_file(), rel)
            self.assertEqual(p.stat().st_size, size)
            self.assertEqual(sha(p.read_bytes()), want)
        self.assertEqual(sha((d / "movies" / "prepared_movies_manifest.json").read_bytes()),
                         A.CANONICAL_MOVIE_MANIFEST_SHA)

    def test_real_a50_manifest_1251bc9d_accepted_semantics(self):
        d = DATA / "a50_stage_small"
        if not (d / "movies" / "prepared_movies_manifest.json").is_file():
            self.skipTest("a50 manifest subset absent")
        # No mp4 payload files locally: run semantic checks only by pointing at
        # a synthetic empty tree shape and asserting only payload checks fail.
        c = A.Checks()
        info = A.audit_movie_manifest(c, d, set())
        failed = {x["name"] for x in c.failed()}
        self.assertFalse(any(not n.startswith("movies.payload") and not n.startswith("movies.manifest.payload")
                             for n in failed), failed)
        self.assertEqual(info["staged_sha256"],
                         "1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9")


if __name__ == "__main__":
    unittest.main(verbosity=2)
