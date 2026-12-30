#!/usr/bin/env python3
"""Raw-PE anchor probe for p06 agent-44 slice (U11 + U20).

Verifies, against the shipping executable
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, every function body decoded for
the U11/U20 slice (size + sha256 + first 16 bytes), the reflected
BCS_MainGameRuleDataAsset field descriptors (name + offset), and class-name
strings referenced by the decode.  No Ghidra/IDA files are needed: the probe
maps VA -> file offset from the PE section table itself.

Usage:
  python tools/rev/p06_agent44_probe.py [--exe PATH] [--json] [--check]

Default exe path:
  C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\
      PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys

DEFAULT_EXE = os.path.join(
    r"C:\dgps4-cache\original",
    "PUKEY_GODDESS_SHOT_TRICK",
    "Binaries",
    "Win64",
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
)

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064

# (name, va, end, size, sha256, head16)  -- decoded ranges in this slice.
FUNCTIONS = [
    ("U11_cond_HasEscapeSpecialSoul", 0x144d91a70, 0x144d91c61, 497,
     "a5225931f96ebbd10459cd77a9a995b2d64f5975ecff9cf669e0c479d8eb26ca",
     "48895c240848896c2410488974241848"),
    ("U11_cond_SoulEnduresRecall", 0x144d92950, 0x144d92a26, 214,
     "eeb2e446daa2aabb5ce5ff0381179ed2e8f19175c8cff744b328b7f32318120d",
     "48895c2410574883ec20488b01ff9070"),
    ("U11_HasAcquiredSoulCount", 0x144e2ea20, 0x144e2ea51, 49,
     "9092e55b61ac2af22133f9d6ebb7a758d289e470c8d52fc6715de14c59343168",
     "4883ec284883c178e8a38a9ffc33c948"),
    ("U11_CheckSkillItem_consumerA", 0x144dd2e50, 0x144dd37ff, 2479,
     "3e89bc5ebc24fc87f122a1d12d7e089c19c22379f63b193dccca2c4dd26d6f7c",
     "4055535641564157488d6c24c94881ec"),
    ("U11_CheckSkillItem_consumerB", 0x144dd5ff0, 0x144dd6683, 1683,
     "1e9721b930b7a23a59074a8ecef9fa1f340a2c57dc2f49446a28b44ca42baad3",
     "40555356488d6c24b94881ece0000000"),
    ("GameRule_Get", 0x144e03a70, 0x144e03afd, 141,
     "ae0e52449c8b26d94014f8d6a106e5d11fdbf4315fd5ae46b6e0368057293fed",
     "40534883ec2033c9e89367eeff488bd8"),
    ("U20_TryAdvanceGameLevelOnRoundStart", 0x144e35b20, 0x144e35d1d, 509,
     "fd989dd18cc163122f586d2e5377b3a8b844004cbf105f9695719b11a53df904",
     "48894c24085356574883ec6080b91903"),
    ("U20_TryAdvance_wrapper", 0x144d2aa70, 0x144d2aa9b, 43,
     "e9bb00ee7cade3b16ae4004e95afe3ea1cabaaa3ef6322d8f5cdd8b2a94e2f1e",
     "40534883ec20488b42204533c94885c0"),
    ("U20_ReturnKeyItemOnCurrentWin", 0x144e35a30, 0x144e35b12, 226,
     "2dc219d9d465df67b5888a1b0f556448bc5fc794e1a7cc6748c2860a57a51abb",
     "48895c24084889742420488954241057"),
    ("U20_ReturnKeyItem_wrapper", 0x144d27660, 0x144d276f4, 148,
     "b6d9d13e30e8de1f19536dd0ecb04bcfd4ee722d52a4d5ca77bdc97e8c98c314",
     "48895c240848896c2418488974242057"),
    ("U20_cond_KeyItemsReturnOnWin", 0x144d921a0, 0x144d92254, 180,
     "5cc12343e769fd92262659eef1a24ba9ffde115834eaf83c9d791151faeefe21",
     "40574883ec20488b01ff907001000048"),
    ("U20_KeyItemsReturnOnWin_impl", 0x144e35d20, 0x144e35ddc, 188,
     "8f154a0967b66def7ea7d03f0bf729a7124863af45a73d362a039b78e5875c8f",
     "40534883ec30488d542420488bd9e82d"),
    ("U20_cond_KeyItemSpitOnWin", 0x144d91dc0, 0x144d92168, 936,
     "9bbe5a50e84e75eb589cee2ed5eb311554a3367f1b2e582d91bbf9aee6d5d65e",
     "48895c2410488974241848897c242055"),
    ("U20_KeyItemSpitOnWin_impl", 0x144e35de0, 0x144e35e34, 84,
     "b477a3292b483a9fcc3d71894b5655503eac094d868807c20a829ddab359d031",
     "40534883ec304533c044894424404439"),
    ("U20_RemoveKeyItem", 0x144e342a0, 0x144e343b3, 275,
     "edc8b24baec80c803d5d7561ba434c3ec41eb9329ac24b2b0bcca3a1806385e0",
     "4c8bdc49894b08534883ec50486381d0"),
    ("U20_RemoveKeyItem_wrapper", 0x144d26e70, 0x144d26f04, 148,
     "5ce62fc14c5882e3d063b1cddb8cb820175cece2a618f761bf7d568ed1c1a7ca",
     "48895c240848896c2418488974242057"),
    ("U20_GatherReturnKeys", 0x144e2b060, 0x144e2b255, 501,
     "3aa6fceca79dba27327bd196ce6377881ac9240a99743bad3da52dfd48e95c3a",
     "405356415541564883ec384533ed488b"),
    ("U20_ExtractKeyId", 0x144e34710, 0x144e347ba, 170,
     "d2ed60dc806009d740532f2b61c65b3e41f221ba720d5f541fbbd81f1705b9c0",
     "48895c240848896c2410488974241857"),
    ("U20_GrantKeyItem", 0x144e2e240, 0x144e2e419, 473,
     "93e9a769ddc9ac15c86a7a98e0b77f3fc4e932f69ecd1efd4e923d0a6c88eb89",
     "40535541564883ec20488bda488be9e8"),
    ("U20_SoulAdvancePrereq", 0x144e2e820, 0x144e2e9ab, 395,
     "35606ba8d4efb3625336dca391ebaf8d1c87716b1a273d29b679c2f374a737a8",
     "48895c240848896c2418488974242057"),
    ("U20_CollectReturnCandidates", 0x144e2b260, 0x144e2b513, 691,
     "d2ca57a71e447b2474cd8432170b58eaaa7ecc708302ccb9d746e8b156fe548c",
     "4055565741564157488bec4883ec7033"),
]
STRICT_FUNCTIONS = FUNCTIONS

# Reflected BCS_MainGameRuleDataAsset field descriptors (descriptor VA, name,
# expected property offset, expected metadata low dword 0x...0001).
# Offset formula recovered from UHT descriptors: (qword[desc+0x30] >> 16) & 0xffff.
DESCRIPTORS = [
    (0x1478e6480, "GameLevelDatas", 0x118),
    (0x1478e6b10, "CheckSkillItem", 0x1d0),
    (0x1478e6d00, "MaxSearchAvailableCount", 0x204),
    (0x1478e6dc0, "SearchAvailableCountDenominator", 0x208),
    (0x1478e70e0, "EscapeSpecialSouls", 0x238),
    (0x1478e7200, "SelfDestructTrick", 0x258),
    (0x1478e7240, "SelfDestructUseCount", 0x280),
]

# Class name strings (UTF-16LE) in the executable.
CLASS_STRINGS = [
    (0x1478ea0fa, "BCS_KeyItemDataAsset"),
    (0x1478f05f2, "BCS_SkillItemDataAsset"),
    (0x1478fbdc2, "BCS_SoulSubsystem"),
    (0x1478fbed2, "BCS_PlayerProgress"),
    (0x1478e9a42, "BCS_MainGameRuleDataAsset"),
    (0x1478d0cb2, "BCS_SoulDataAsset"),
]

# ASCII reflected UFunction names used by event scripts / wrappers.
ASCII_ANCHORS = [
    ("ReturnKeyItemOnCurrentWin", 0x1478f4f68),
    ("RemoveKeyItem", 0x1478f3aa0),
    ("TryAdvanceGameLevelOnRoundStart", 0x1478f6580),
]


class PeImage:
    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE (no MZ)")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe + 20)[0]
        opt = pe + 24
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.headers_size = struct.unpack_from("<I", data, opt + 60)[0]
        sec = opt + opt_size
        self.sections = []
        for i in range(nsec):
            off = sec + 40 * i
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append((vaddr, max(vsize, rsize), rptr, rsize))

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        if rva < self.headers_size:
            return rva
        for vaddr, span, rptr, rsize in self.sections:
            if vaddr <= rva < vaddr + span:
                delta = rva - vaddr
                if delta >= rsize:
                    raise ValueError(f"VA 0x{va:x} in uninitialized tail")
                return rptr + delta
        raise ValueError(f"VA 0x{va:x} not mapped")

    def read(self, va: int, n: int) -> bytes:
        o = self.va_to_off(va)
        return self.data[o:o + n]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def az(self, va: int, limit: int = 256) -> str:
        b = self.read(va, limit)
        end = b.find(b"\x00")
        return b[:end if end >= 0 else len(b)].decode("ascii", errors="replace")

    def u16z(self, va: int, limit: int = 256) -> str:
        b = self.read(va, limit)
        end = b.find(b"\x00\x00")
        if end >= 0 and end % 2:
            end += 1
        if end < 0:
            end = len(b) - (len(b) % 2)
        return b[:end].decode("utf-16le", errors="replace")


def run_probe(exe_path: str) -> dict:
    with open(exe_path, "rb") as f:
        data = f.read()
    sha = hashlib.sha256(data).hexdigest()
    img = PeImage(data)
    report: dict = {
        "tool": "p06_agent44_probe.py",
        "exe_path": exe_path,
        "exe_size": len(data),
        "exe_sha256": sha,
        "image_base": hex(img.image_base),
        "size_of_image": hex(img.size_of_image),
        "expected": {"sha256": EXPECTED_SHA256, "size": EXPECTED_SIZE},
        "exe_ok": sha == EXPECTED_SHA256 and len(data) == EXPECTED_SIZE,
        "functions": [],
        "descriptors": [],
        "class_strings": [],
        "ascii_anchors": [],
    }
    for name, va, end, size, want_sha, want_head in STRICT_FUNCTIONS:
        try:
            blob = img.read(va, size)
        except ValueError as e:
            report["functions"].append({"name": name, "va": hex(va), "ok": False,
                                        "error": str(e)})
            continue
        got_sha = hashlib.sha256(blob).hexdigest()
        got_head = blob[:16].hex()
        ok = (len(blob) == size and got_sha == want_sha and got_head == want_head
              and end - va == size)
        report["functions"].append({
            "name": name, "va": hex(va), "end": hex(end), "size": size,
            "sha256": got_sha, "head16": got_head, "ok": ok,
        })
    for desc_va, name, want_off in DESCRIPTORS:
        try:
            name_ptr = img.u64(desc_va)
            got_name = img.az(name_ptr)
            meta = img.u64(desc_va + 0x30)
            off = (meta >> 16) & 0xFFFF
            ok = (got_name == name and off == want_off and (meta & 0xFFFF) == 1)
        except Exception as e:  # noqa: BLE001
            report["descriptors"].append({"va": hex(desc_va), "name": name,
                                          "ok": False, "error": str(e)})
            continue
        report["descriptors"].append({
            "va": hex(desc_va), "name": got_name, "offset": hex(off),
            "metadata": hex(meta), "ok": ok,
        })
    for str_va, want in CLASS_STRINGS:
        try:
            got = img.u16z(str_va)
            ok = got.startswith(want)
        except Exception as e:  # noqa: BLE001
            got = f"<error {e}>"
            ok = False
        report["class_strings"].append({"va": hex(str_va), "expected": want,
                                        "got": got[:80], "ok": ok})
    for want, va in ASCII_ANCHORS:
        try:
            b = img.read(va, len(want) + 2)
            got = b.split(b"\x00", 1)[0].decode("ascii", errors="replace")
            ok = b[:len(want)].decode("ascii", errors="replace") == want
        except Exception as e:  # noqa: BLE001
            got = f"<error {e}>"
            ok = False
        report["ascii_anchors"].append({"va": hex(va), "expected": want,
                                        "got": got, "ok": ok})

    # Summary counts
    groups = {
        "functions": report["functions"],
        "descriptors": report["descriptors"],
        "class_strings": report["class_strings"],
        "ascii_anchors": report["ascii_anchors"],
    }
    summary = {
        "functions_total": len(report["functions"]),
        "functions_ok": sum(1 for x in report["functions"] if x.get("ok")),
        "descriptors_total": len(report["descriptors"]),
        "descriptors_ok": sum(1 for x in report["descriptors"] if x.get("ok")),
        "class_strings_total": len(report["class_strings"]),
        "class_strings_ok": sum(1 for x in report["class_strings"] if x.get("ok")),
        "ascii_anchors_total": len(report["ascii_anchors"]),
        "ascii_anchors_ok": sum(1 for x in report["ascii_anchors"] if x.get("ok")),
    }
    report["summary"] = summary
    report["ok"] = bool(report["exe_ok"] and all(
        x.get("ok") for items in groups.values() for x in items))
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=os.environ.get("P06_AGENT44_EXE", DEFAULT_EXE))
    ap.add_argument("--json", action="store_true", help="print full JSON report")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 unless all anchors verify")
    args = ap.parse_args(argv)
    if not os.path.isfile(args.exe):
        print(f"exe not found: {args.exe}", file=sys.stderr)
        return 2
    rep = run_probe(args.exe)
    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        print(f"exe {rep['exe_path']}")
        print(f"size {rep['exe_size']} sha256 {rep['exe_sha256']} ok={rep['exe_ok']}")
        for x in rep["functions"]:
            print(f"  FUNC {'OK' if x.get('ok') else 'FAIL'} {x['name']} "
                  f"{x['va']}..{x.get('end', '?')} size={x.get('size', '?')} "
                  f"sha256={x.get('sha256', '?')}")
        for x in rep["descriptors"]:
            print(f"  DESC {'OK' if x.get('ok') else 'FAIL'} {x['name']} "
                  f"va={x['va']} off={x.get('offset', '?')}")
        for x in rep["class_strings"]:
            print(f"  STR  {'OK' if x.get('ok') else 'FAIL'} {x['expected']} "
                  f"va={x['va']} ok={x.get('ok')}")
        for x in rep["ascii_anchors"]:
            print(f"  ASCII {'OK' if x.get('ok') else 'FAIL'} {x['expected']} "
                  f"va={x['va']} ok={x.get('ok')}")
        print("summary " + json.dumps(rep["summary"], sort_keys=True))
        print("RESULT", "PASS" if rep["ok"] else "FAIL")
    if args.check:
        return 0 if rep["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
