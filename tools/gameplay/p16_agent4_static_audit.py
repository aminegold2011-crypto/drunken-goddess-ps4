#!/usr/bin/env python3
"""Independent static audit for the p16 agent-4 result-UI slice (pure stdlib).

This script verifies, directly against the original shipping exe bytes and the
committed recovered evidence/layout JSONs:

* exe identity (size/sha256/image base) and PE section mapping;
* entry-16 byte fingerprints for the native functions in scope;
* BCS_OverkillBonusWidget constructor immediates, native OnPaint child names,
  Tick slide/fade SSE instruction order, ShowStart/Hide/SetText anchors;
* MakeSignedNumberText literals ("", " ", "+", "-", "{0}{1}{2}") and
  abs/sign/space selection instruction anchors;
* the 4-entry level-parameter descriptor table @0x14793c9e0 (including the LP
  fallback pointer 0x14793caf0 that p07's committed vectors got wrong);
* GetExcessAlcohol / IsFamOverkill anchors;
* extracted UMG layout facts for WB_OverkillBonus, WB_MainGame_DrinkDeckBonus,
  WB_GameOver, WB_Coin and WB_MainGame_Board_Score;
* p07 dossier (scoring_recovered.json) schema/summary/item/blocker/data-hash
  consistency and p07 vector metadata consistency.

If the original exe is not present (e.g. a clean CI checkout without the
copy at C:\\dgps4-cache\\original), exe-dependent checks are skipped with an
explicit reason while repository checks still run. Pass --require-exe to make
a missing exe a failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
LAYOUT_ROOT = REPO_ROOT / "analysis" / "ui" / "layouts" / "widgets" / "Bacchus" / "Art" / "UI"
SCORING_RECOVERED = REPO_ROOT / "analysis" / "gameplay" / "scoring_recovered.json"
P07_VECTORS = REPO_ROOT / "analysis" / "gameplay" / "scoring_vectors.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p16_agent4_result_ui_oracle as oracle  # noqa: E402  (same-directory oracle)

EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_IMAGE_BASE = 0x140000000


# ---------------------------------------------------------------------------
# Check collector
# ---------------------------------------------------------------------------


class Audit:
    def __init__(self) -> None:
        self.checks: List[Dict[str, Any]] = []

    def check(self, group: str, check_id: str, ok: bool, detail: Any = "") -> bool:
        self.checks.append(
            {
                "group": group,
                "id": check_id,
                "ok": bool(ok),
                "detail": detail if isinstance(detail, (str, int, float, bool, type(None))) else str(detail),
            }
        )
        return bool(ok)

    def equal(self, group: str, check_id: str, actual: Any, expected: Any) -> bool:
        ok = actual == expected
        detail = "" if ok else f"actual={actual!r} expected={expected!r}"
        return self.check(group, check_id, ok, detail)

    @property
    def failures(self) -> List[Dict[str, Any]]:
        return [c for c in self.checks if not c["ok"]]


# ---------------------------------------------------------------------------
# Minimal pure-stdlib PE reader
# ---------------------------------------------------------------------------


class PEImage:
    def __init__(self, data: bytes) -> None:
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not an MZ image")
        self.pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        if data[self.pe_offset:self.pe_offset + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = self.pe_offset + 4
        self.machine, self.n_sections = struct.unpack_from("<HH", data, coff)
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        self.magic = struct.unpack_from("<H", data, opt)[0]
        if self.magic != 0x20B:  # PE32+
            raise ValueError(f"unexpected optional-header magic {self.magic:#x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        sec_off = opt + opt_size
        self.sections: List[Tuple[int, int, int, int]] = []
        for idx in range(self.n_sections):
            off = sec_off + idx * 40
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append((vaddr, vsize, raw_ptr, raw_size))

    def va_to_offset(self, va: int) -> int:
        rva = va - self.image_base
        if rva < 0:
            raise KeyError(f"VA {va:#x} below image base")
        for vaddr, vsize, raw_ptr, raw_size in self.sections:
            if vaddr <= rva < vaddr + max(vsize, raw_size):
                delta = rva - vaddr
                if delta < raw_size:
                    return raw_ptr + delta
        raise KeyError(f"VA {va:#x} not backed by file bytes")

    def read(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va)
        chunk = self.data[off:off + size]
        if len(chunk) != size:
            raise KeyError(f"VA {va:#x} truncated ({len(chunk)} < {size})")
        return chunk

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def utf16z(self, va: int, max_chars: int = 260) -> str:
        raw = self.read(va, max_chars * 2)
        chars: List[str] = []
        for i in range(0, len(raw) - 1, 2):
            code = raw[i] | (raw[i + 1] << 8)
            if code == 0:
                break
            chars.append(chr(code))
        return "".join(chars)


# ---------------------------------------------------------------------------
# Exe byte expectations (independently observed with Capstone disassembly)
# ---------------------------------------------------------------------------

# name -> (VA, first 16 bytes hex)
FUNCTION_ENTRY16: Dict[str, Tuple[int, str]] = {
    "BCS_OverkillBonusWidget_ctor": (0x144D0F480, "40534883ec20488b194885db0f84db00"),
    "Overkill_OnPaint": (0x144E75A80, "405556574156488dac2478ffffff4881"),
    "Overkill_Tick": (0x144E76130, "40534883ec500f29742440488bd90f29"),
    "Overkill_ShowStart": (0x144E762C0, "40534883ec300f57c966c781a0040000"),
    "Overkill_Hide": (0x144E76320, "40534883ec20488bd966c781a0040000"),
    "Overkill_SetText": (0x144E76380, "48895c2410574883ec30488b99800400"),
    "ShowOverkillBonus": (0x144D8A290, "405356574883ec70488bf933f633c9e8"),
    "HideOverkillBonus": (0x144D8A200, "40534883ec20488bd933c9e830fff7ff"),
    "GetExcessAlcohol": (0x144DAA4D0, "8b912401000033c02b912c01000085d2"),
    "IsFamOverkill": (0x144DF26B0, "48895c24084889742410574883ec2048"),
    "CalcDrinkDeckBonus": (0x144DECDE0, "4c8bdc55498d6b884881ec7001000048"),
    "MakeSignedNumberText": (0x144E57270, "48895c240848896c2410565741564881"),
    "MakeSignedNumberTextWrapper": (0x144D24680, "48895c24084889742418574883ec4033"),
    "ResolveRetryButtonText": (0x144E65EC0, "48895c24084889742410574883ec2080"),
    "SetupChallengeGameOver": (0x144E65FD0, "48895c2408574883ec20488bf9e82e13"),
    "GetRetryOpenLevelOptions": (0x144E65A70, "48895c240848896c2410565741564883"),
    "ChallengeCheck": (0x144E0C370, "40534883ec20488bd9e8024367ff84c0"),
    "IsLevelUpOnly": (0x144D23AA0, "488b42204533c94885c0410f95c14c03"),
    "SetLevelUpOnly": (0x144E65F50, "889128030000c3cccccccccccccccccc"),
    "NotifyGrowthFinished": (0x144E65E80, "40534883ec2080b99003000000488bd9"),
    "ApplyGameOverGrowth": (0x144E05CE0, "48895c2408488974241048897c241855"),
    "GetLevelParams": (0x144E0B060, "48895c24084889742418574883ec4048"),
    "GetLevelUpParamDiff": (0x144E0B1C0, "48895c240848896c2410488974241857"),
    "MakeLevelParamsFromRow": (0x144E03BD0, "40534883ec204533c94c8bc2488bd9e8"),
    "MakeLevelUpParamDiff_raw": (0x144E03C10, "4c8bdc45884b204d8943184989531041"),
    "MakeLevelUpParamDiff": (0x144E03BF0, "40534883ec2041b101488bd9e80f0000"),
    "AddCoinHelper": (0x144E12820, "48895c2420565741564883ec20488b81"),
    "AddCoin_wrapper": (0x144E12810, "41b001e908000000cccccccccccccccc"),
    "AddCoin_thunk": (0x144D1B310, "48895c24104889742418574883ec2033"),
    "SetCoin_thunk": (0x144D28010, "48895c24084889742418574883ec2033"),
    "CalcVictoryCoinReward": (0x144DED2B0, "48895c240848896c2410488974241848"),
    "ShowLevelUp": (0x144D890B0, "40535741564881ec80000000488bd945"),
    "ShowGrowthScreen": (0x144D86F30, "405355574883ec70488bd933ede85eff"),
}

# Exact 0x60 bytes at VA 0x14793c9e0: four {fallback TCHAR*, key TCHAR*,
# rowOffset u32, pad u32} descriptors. Entry 4 fallback = 0x14793caf0.
LEVEL_DESCRIPTOR_TABLE_VA = 0x14793C9E0
LEVEL_DESCRIPTOR_TABLE_HEX = (
    "40ca93470100000050ca9347010000001000000000000000"
    "78ca93470100000090ca9347010000001400000000000000"
    "b8ca934701000000c8ca9347010000001800000000000000"
    "f0ca93470100000008cb9347010000001c00000000000000"
)

OVERKILL_CHILD_STRINGS = {
    0x14793F550: "OverkillRoot",
    0x14793F570: "OverkillBand",
    0x14793F590: "OverkillBackground",
    0x14793F5B8: "OverkillText",
}


def _bytes_checks(audit: Audit, pe: PEImage, group: str, anchors: Dict[str, Tuple[int, str]]) -> None:
    for name, (va, expected_hex) in anchors.items():
        try:
            actual = pe.read(va, len(bytes.fromhex(expected_hex))).hex()
        except Exception as exc:  # pragma: no cover - corrupt exe path
            audit.check(group, name, False, f"read failed at {va:#x}: {exc}")
            continue
        ok = actual == expected_hex
        audit.check(
            group,
            name,
            ok,
            "" if ok else f"VA {va:#x} actual={actual} expected={expected_hex}",
        )


def audit_exe_identity(audit: Audit, data: bytes, pe: PEImage) -> None:
    sha = hashlib.sha256(data).hexdigest()
    audit.equal("exe", "exe.size", len(data), EXPECTED_EXE_SIZE)
    audit.equal("exe", "exe.sha256", sha, EXPECTED_EXE_SHA256)
    audit.equal("exe", "exe.image_base", pe.image_base, EXPECTED_IMAGE_BASE)
    audit.check("exe", "exe.pe32plus", pe.magic == 0x20B, f"magic={pe.magic:#x}")
    audit.equal("exe", "exe.sections", pe.n_sections, 8)


def audit_function_entries(audit: Audit, pe: PEImage) -> None:
    for name, (va, expected) in FUNCTION_ENTRY16.items():
        try:
            actual = pe.read(va, 16).hex()
        except Exception as exc:  # pragma: no cover
            audit.check("functions", name, False, f"read failed at {va:#x}: {exc}")
            continue
        audit.check(
            "functions",
            name,
            actual == expected,
            "" if actual == expected else f"VA {va:#x} actual={actual} expected={expected}",
        )


def audit_constructor(audit: Audit, pe: PEImage) -> None:
    anchors = {
        "ctor.vtable_lea": (0x144D0F49D, "488d051c86c002"),  # lea rax,[rip+0x2c0861c] -> 0x147917ac0
        "ctor.slide_duration_0x470": (0x144D0F4E9, "c783700400009a99193e"),  # 0.15f 0x3e19999a
        "ctor.slide_offset_0x474": (0x144D0F4F3, "c783740400000000f0c2"),  # -120.0f 0xc2f00000
        "ctor.fade_duration_0x478": (0x144D0F54E, "c78378040000cdcc4c3e"),  # 0.2f 0x3e4ccccd
        "ctor.bandpos_x_24": (0x144D0F4DF, "48b80000000000003840"),  # movabs 24.0
        "ctor.bandpos_x_store": (0x144D0F504, "48898350040000"),  # [rbx+0x450]
        "ctor.bandpos_y_200": (0x144D0F50B, "48b80000000000006940"),  # movabs 200.0
        "ctor.bandpos_y_store": (0x144D0F515, "48898358040000"),  # [rbx+0x458]
        "ctor.bandsize_w_300": (0x144D0F51C, "48b80000000000c07240"),  # movabs 300.0
        "ctor.bandsize_w_store": (0x144D0F526, "48898360040000"),  # [rbx+0x460]
        "ctor.bandsize_h_40": (0x144D0F52D, "48b80000000000004440"),  # movabs 40.0
        "ctor.bandsize_h_store": (0x144D0F537, "48898368040000"),  # [rbx+0x468]
        "ctor.bonus_text_0x480_null": (0x144D0F540, "48898380040000"),
        "ctor.elapsed_0x488_null": (0x144D0F547, "48898388040000"),
        "ctor.saved_translation_zero": (0x144D0F566, "0f118390040000"),  # movups [rbx+0x490], xmm0 (zero)
        "ctor.state_word_0x4a0_zero": (0x144D0F55F, "668983a0040000"),  # mov word [rbx+0x4a0], ax (ax=0)
    }
    _bytes_checks(audit, pe, "ctor", anchors)
    try:
        vtable = pe.u64(0x147917AC0)
        audit.equal("ctor", "ctor.vtable_first_slot", vtable, 0x144D17000)
    except Exception as exc:  # pragma: no cover
        audit.check("ctor", "ctor.vtable_first_slot", False, str(exc))
    # Decode the float immediates independently.
    try:
        slide = struct.unpack("<f", pe.read(0x144D0F4E9 + 6, 4))[0]
        offset = struct.unpack("<f", pe.read(0x144D0F4F3 + 6, 4))[0]
        fade = struct.unpack("<f", pe.read(0x144D0F54E + 6, 4))[0]
        audit.check("ctor", "ctor.slide_duration_f32", slide == 0.15000000596046448, f"{slide!r}")
        audit.equal("ctor", "ctor.slide_offset_f32", offset, -120.0)
        audit.check("ctor", "ctor.fade_duration_f32", fade == 0.20000000298023224, f"{fade!r}")
    except Exception as exc:  # pragma: no cover
        audit.check("ctor", "ctor.float_decodes", False, str(exc))


def audit_overkill_methods(audit: Audit, pe: PEImage) -> None:
    anchors = {
        # Tick: state byte dispatch
        "tick.dispatch_slide_byte": (0x144E7614B, "80bba004000000"),
        "tick.dispatch_slide_jne": (0x144E76152, "0f85d1000000"),
        "tick.dispatch_fade_byte": (0x144E76158, "80bba104000000"),
        "tick.dispatch_fade_je": (0x144E7615F, "0f8446010000"),
        # Tick fade branch (0x144E76165..0x144E76222)
        "tick.fade_elapsed_addss": (0x144E76165, "f30f58bb88040000"),
        "tick.fade_elapsed_store": (0x144E76173, "f30f11bb88040000"),
        "tick.fade_divss": (0x144E7617B, "f30f5ebb78040000"),
        "tick.fade_minss": (0x144E7618B, "f30f5d3da501ab01"),
        "tick.fade_maxss": (0x144E76193, "f30f5ff8"),
        "tick.fade_opacity_mulss_subss": (0x144E76197, "0f28c1f30f59c7f30f5cc8"),
        "tick.fade_x_cvtss2sd": (0x144E761CD, "f30f5ad7"),
        "tick.fade_x_subsd_mulsd_addsd": (0x144E761D1, "f20f5cc1f20f59c2f20f58c1"),
        "tick.fade_complete_comiss": (0x144E761F9, "0f2f3d3801ab01"),
        "tick.fade_clear_byte": (0x144E7620C, "c683a104000000"),
        "tick.fade_remove_tailjmp": (0x144E76222, "48ffa0c0020000"),
        # Tick slide branch (0x144E76229..0x144E762A4)
        "tick.slide_elapsed_addss": (0x144E76229, "f30f58bb88040000"),
        "tick.slide_duration_load": (0x144E76231, "f30f108370040000"),
        "tick.slide_dur_comiss_zero": (0x144E7623C, "0f2fc1"),
        "tick.slide_dur_jbe": (0x144E7624F, "760e"),
        "tick.slide_divss": (0x144E76251, "f30f5ef8"),
        "tick.slide_minss": (0x144E76255, "f30f5dfe"),
        "tick.slide_maxss": (0x144E76259, "f30f5ff9"),
        "tick.slide_x_order_movaps_mov_mulss_subss": (0x144E7627A, "0f28c1488bcbf30f59c7f30f5cc8"),
        "tick.slide_x_cvtps2pd": (0x144E76288, "0f5ac1"),
        "tick.slide_complete_comiss": (0x144E7629F, "0f2ffe"),
        "tick.slide_complete_jb": (0x144E762A2, "7207"),
        "tick.slide_clear_byte": (0x144E762A4, "c683a004000000"),
        # ShowStart
        "show.word_0x4a0_eq_1": (0x144E762C9, "66c781a00400000100"),
        "show.elapsed_0x488_zero": (0x144E762D5, "c7818804000000000000"),
        "show.offset_load": (0x144E762E4, "f30f108374040000"),
        "show.cvtps2pd": (0x144E762F1, "0f5ac0"),
        "show.translation_setter_call": (0x144E76306, "e80582f2fe"),
        # Hide
        "hide.word_0x4a0_eq_0x100": (0x144E76329, "66c781a00400000001"),
        "hide.elapsed_0x488_zero": (0x144E76332, "c7818804000000000000"),
        "hide.opacity_getter_call": (0x144E7633C, "e83f1cf1fe"),
        "hide.saved_opacity_store": (0x144E76344, "f30f11838c040000"),
        "hide.translation_getter_call": (0x144E7634C, "e8cf6587fc"),
        "hide.fade_comiss_zero_order": (0x144E76354, "0f2f8b78040000"),
        "hide.saved_translation_store": (0x144E7635E, "0f118390040000"),
        "hide.fade_jb_return": (0x144E76365, "7213"),
        "hide.remove_call": (0x144E7636D, "ff90c0020000"),
        "hide.clear_fade_byte": (0x144E76373, "c683a104000000"),
        # SetText
        "settext.bonus_text_load": (0x144E7638A, "488b9980040000"),
        "settext.test_bonus_text": (0x144E76394, "4885db"),
        "settext.je_return": (0x144E76397, "7438"),
        "settext.vtable_slot_0x350": (0x144E763A9, "488bb050030000"),
        "settext.call_rsi": (0x144E763CA, "ffd6"),
        # OnPaint gate + child-name leas
        "onpaint.widget_tree_load": (0x144E75AAB, "4c8bb6c0020000"),
        "onpaint.root_null_gate": (0x144E75AB2, "49837e3000"),
        "onpaint.root_nonnull_jne": (0x144E75AB7, "0f85de050000"),
        "onpaint.lea_root": (0x144E75AC5, "488d15849aac02"),
        "onpaint.lea_band": (0x144E75BBF, "488d15aa99ac02"),
        "onpaint.lea_background": (0x144E75CDA, "488d15af98ac02"),
        "onpaint.lea_text": (0x144E75E0B, "488d15a697ac02"),
        "onpaint.lea_text_tail": (0x144E7609B, "488d151695ac02"),
    }
    _bytes_checks(audit, pe, "overkill", anchors)
    for va, expected in OVERKILL_CHILD_STRINGS.items():
        try:
            actual = pe.utf16z(va)
        except Exception as exc:  # pragma: no cover
            actual = f"<read failed: {exc}>"
        audit.equal("overkill", f"overkill.child_name_{expected}", actual, expected)


def audit_signed_text(audit: Audit, pe: PEImage) -> None:
    anchors = {
        "signed.abs_neg_rdx": (0x144E5729F, "48f7da"),
        "signed.abs_test_ebp": (0x144E572A2, "85ed"),
        "signed.abs_cmovns": (0x144E572AA, "480f49d5"),
        "signed.asnumber_call": (0x144E572B1, "e80ab139fc"),  # -> 0x1411f23c0
        "signed.lea_empty": (0x144E572B9, "488d1560b7ac01"),
        "signed.lea_space": (0x144E572C0, "488d05c1e4ac01"),
        "signed.test_bl_leading_space": (0x144E572C7, "84db"),
        "signed.cmovne_space": (0x144E572CE, "480f45d0"),
        "signed.lea_plus": (0x144E572DA, "488d15d7ffad01"),
        "signed.lea_minus": (0x144E572E1, "488d05c8ffad01"),
        "signed.test_ebp_sign": (0x144E572E8, "85ed"),
        "signed.cmovs_minus": (0x144E572EF, "480f48d0"),
        "signed.lea_format": (0x144E572F8, "488d1589912c02"),
        "signed.concat_left": (0x144E5731A, "e8b1e738fc"),  # -> 0x1411e5ad0
        "signed.concat_final": (0x144E57330, "e8db7344fc"),  # -> 0x14129e710
    }
    _bytes_checks(audit, pe, "signed", anchors)
    expected_strings = {
        0x146922A20: "",
        0x146925788: " ",
        0x1469372B8: "+",
        0x1469372B0: "-",
        0x147120488: "{0}{1}{2}",
    }
    for va, expected in expected_strings.items():
        try:
            actual = pe.utf16z(va)
        except Exception as exc:  # pragma: no cover
            actual = f"<read failed: {exc}>"
        audit.equal("signed", f"signed.literal_{va:#x}_{expected!r}", actual, expected)


def audit_level_descriptors(audit: Audit, pe: PEImage) -> None:
    try:
        raw = pe.read(LEVEL_DESCRIPTOR_TABLE_VA, 0x60)
    except Exception as exc:  # pragma: no cover
        audit.check("level", "level.table_read", False, str(exc))
        return
    audit.equal("level", "level.table_hex", raw.hex(), LEVEL_DESCRIPTOR_TABLE_HEX)
    entries = []
    for idx in range(4):
        fallback_va, key_va, row_offset, pad = struct.unpack_from("<QQII", raw, idx * 0x18)
        entries.append((fallback_va, key_va, row_offset, pad))
    for idx, desc in enumerate(oracle.LEVEL_PARAM_DESCRIPTORS):
        if idx >= len(entries):
            break
        fallback_va, key_va, row_offset, pad = entries[idx]
        try:
            fallback = pe.utf16z(fallback_va)
            key = pe.utf16z(key_va)
        except Exception as exc:  # pragma: no cover
            fallback = key = f"<read failed: {exc}>"
        audit.equal("level", f"level.entry{idx}.field", desc["field"], ["AlcoholMax", "TrickCount", "HandLimit", "LP"][idx])
        audit.equal("level", f"level.entry{idx}.row_offset", row_offset, desc["row_offset"])
        audit.equal("level", f"level.entry{idx}.pad", pad, 0)
        audit.equal("level", f"level.entry{idx}.fallback_va", fallback_va, desc["fallback_va"])
        audit.equal("level", f"level.entry{idx}.key_va", key_va, desc["key_va"])
        audit.equal("level", f"level.entry{idx}.fallback", fallback, desc["fallback"])
        audit.equal("level", f"level.entry{idx}.key", key, desc["key"])
    # Freeze the p07 typo evidence: 0x14793cae0 is an interior pointer into
    # HandLimit's key string, not the LP fallback.
    try:
        interior = pe.utf16z(0x14793CAE0)
    except Exception as exc:  # pragma: no cover
        interior = f"<read failed: {exc}>"
    audit.equal("level", "level.p07_wrong_va_0x14793cae0_interior", interior, "U_023")
    audit.check(
        "level",
        "level.p07_wrong_va_differs_from_oracle",
        oracle.LEVEL_PARAM_DESCRIPTORS[3]["fallback_va"] == 0x14793CAF0,
        f"oracle LP fallback_va={oracle.LEVEL_PARAM_DESCRIPTORS[3]['fallback_va']:#x}",
    )


def audit_excess_and_overkill(audit: Audit, pe: PEImage) -> None:
    anchors = {
        "excess.full_body_20_bytes": (
            0x144DAA4D0,
            "8b912401000033c02b912c01000085d20f4fc2c3",
        ),
        "overkill.fam_load_0xb8": (0x144DF26BF, "488b99b8000000"),
        "overkill.fam_ptr_0x340": (0x144DF26D7, "488b9b40030000"),
        "overkill.excess_call": (0x144DF26F5, "e8d67dfbff"),  # -> 0x144daa4d0
        "overkill.rule_field_0x2d0": (0x144DF2701, "488b87d0020000"),
        "overkill.margin_field_0xec": (0x144DF270D, "8b80ec000000"),
        "overkill.margin_clamp_min1_cmp": (0x144DF2718, "3bc1"),
        "overkill.margin_clamp_min1_cmovl": (0x144DF271A, "0f4cc1"),
        "overkill.margin_default_10": (0x144DF271F, "b80a000000"),
        "overkill.status_ptr_0x340": (0x144DF2730, "488b9140030000"),
        "overkill.status_byte_0x120_cmp": (0x144DF273C, "80ba2001000000"),
        "overkill.excess_ge_margin_cmp": (0x144DF275F, "3bf0"),
        "overkill.excess_lt_jl": (0x144DF2761, "7c16"),
        "overkill.status_test_dl": (0x144DF2763, "84d2"),
        "overkill.status_nonzero_jne": (0x144DF2765, "7512"),
        "overkill.return_true": (0x144DF2767, "b001"),
    }
    _bytes_checks(audit, pe, "overkill", anchors)


# ---------------------------------------------------------------------------
# Layout JSON audit
# ---------------------------------------------------------------------------


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _lname(loc: Any) -> str:
    if not isinstance(loc, str):
        return ""
    return loc.rsplit("/", 1)[-1]


def audit_layouts(audit: Audit) -> None:
    # --- WB_OverkillBonus -------------------------------------------------
    p = LAYOUT_ROOT / "MainGame" / "WB_OverkillBonus.json"
    d = _load_json(p)
    if d is None:
        audit.check("layout", "overkill.layout_present", False, str(p))
    else:
        audit.equal(
            "layout",
            "overkill.class_hierarchy",
            d.get("class_hierarchy"),
            ["WB_OverkillBonus_C", "BCS_OverkillBonusWidget", "UserWidget", "Widget", "Visual", "Object"],
        )
        counts = d.get("counts", {})
        audit.equal("layout", "overkill.counts.widgets", counts.get("widgets"), 0)
        audit.equal("layout", "overkill.counts.texts", counts.get("texts"), 0)
        audit.equal("layout", "overkill.counts.animations", counts.get("animations"), 0)
        audit.equal("layout", "overkill.root_widget_null", d.get("root_widget"), None)
        audit.equal("layout", "overkill.widgets_empty", d.get("widgets"), [])
        wp = d.get("widget_blueprint") or {}
        audit.equal("layout", "overkill.requires_native_tick", wp.get("b_class_requires_native_tick"), True)
        audit.equal("layout", "overkill.widget_tree_is_empty", wp.get("widget_tree_is_empty"), True)
        defaults = wp.get("defaults") or {}
        bb = defaults.get("BandBrush") or {}
        audit.equal("layout", "overkill.cdo.bandbrush_imagesize", bb.get("ImageSize"), {"x": 430.0, "y": 34.0})
        audit.equal(
            "layout",
            "overkill.cdo.bandbrush_resource",
            (bb.get("ResourceObject") or {}).get("name"),
            "Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi",
        )
        audit.equal("layout", "overkill.cdo.bandposition", defaults.get("BandPosition"), {"x": 36.0, "y": 290.0})
        audit.equal("layout", "overkill.cdo.bandsize", defaults.get("BandSize"), {"x": 430.0, "y": 34.0})
        tf = defaults.get("TextFont") or {}
        audit.equal("layout", "overkill.cdo.font_object", (tf.get("FontObject") or {}).get("name"), "Font_Heading")
        audit.equal("layout", "overkill.cdo.font_size", tf.get("Size"), 20.0)
        audit.equal("layout", "overkill.cdo.no_script_tick", defaults.get("bHasScriptImplementedTick"), False)
        audit.equal("layout", "overkill.cdo.no_script_paint", defaults.get("bHasScriptImplementedPaint"), False)
        # oracle contract agrees with layout facts
        cdo = oracle.OVERKILL_CONSTRUCTOR_CONTRACT["cdo_overrides"]
        audit.equal("layout", "overkill.oracle_cdo_bandposition", cdo["BandPosition"], [36.0, 290.0])
        audit.equal("layout", "overkill.oracle_cdo_bandsize", cdo["BandSize"], [430.0, 34.0])
        audit.equal("layout", "overkill.oracle_cdo_brush", cdo["BandBrush.ImageSize"], [430.0, 34.0])
        audit.equal("layout", "overkill.oracle_cdo_font", cdo["TextFont.FontObject"], "Font_Heading")
        audit.equal("layout", "overkill.oracle_cdo_font_size", cdo["TextFont.Size"], 20.0)

    # --- WB_MainGame_DrinkDeckBonus --------------------------------------
    p = LAYOUT_ROOT / "MainGame" / "WB_MainGame_DrinkDeckBonus.json"
    d = _load_json(p)
    if d is None:
        audit.check("layout", "deck.layout_present", False, str(p))
    else:
        counts = d.get("counts", {})
        audit.equal("layout", "deck.counts.widgets", counts.get("widgets"), 23)
        audit.equal("layout", "deck.counts.texts", counts.get("texts"), 2)
        names = [w.get("name") for w in d.get("widgets", [])]
        required = [
            "CanvasPanel_54", "Overlay_85", "DialogueBox", "VerticalBox_26", "DialogueBox_Obi",
            "Text_Heading", "HorizontalBox_57", "VerticalBox_74", "TextBlock_Basic",
            "TextBlock_Special", "VerticalBox", "TextBlock_SameAlcohol", "HorizontalBox_59",
            "Image_37", "TextBlock_CoinBonus", "HelpButton",
        ]
        for name in required:
            audit.check("layout", f"deck.widget_{name}", name in names, f"names={names}")
        by_name = {w.get("name"): w for w in d.get("widgets", [])}
        heading_text = (by_name.get("Text_Heading") or {}).get("text") or {}
        audit.equal("layout", "deck.heading_history_type", heading_text.get("history_type"), "StringTableEntry")
        audit.equal("layout", "deck.heading_table", heading_text.get("table"), "DA_LocalizeTextData_UI")
        audit.equal("layout", "deck.heading_key", heading_text.get("key"), "SYS_05BTN_ING_010")
        coin_text = (by_name.get("TextBlock_CoinBonus") or {}).get("text") or {}
        audit.equal("layout", "deck.coin_bonus_cdo_text", coin_text.get("text"), "+28")
        for n in ("TextBlock_Basic", "TextBlock_Special", "TextBlock_SameAlcohol"):
            t = (by_name.get(n) or {}).get("text")
            audit.check("layout", f"deck.{n}_no_cdo_text", t is None, f"text={t!r}")
        anim_names = [a.get("name") for a in d.get("animations", [])]
        audit.equal("layout", "deck.animation_names", sorted(anim_names), ["FadeIn_INST", "FadeOut_INST"])
        # Text entry locations
        locs = {_lname(t.get("location")): (t.get("key"), t.get("text")) for t in d.get("texts", [])}
        audit.equal("layout", "deck.text_location_heading", locs.get("Text_Heading.Text"), ("SYS_05BTN_ING_010", ""))
        audit.equal("layout", "deck.text_location_coin", locs.get("TextBlock_CoinBonus.Text"), ("396FFAF6495AB0CD11CEBD8431B0F68F", "+28"))
        # Oracle contract agrees
        audit.equal("layout", "deck.oracle_coin_cdo", oracle.DECK_DISPLAY_CONTRACT["coin_bonus_cdo_placeholder"], "+28")
        audit.equal("layout", "deck.oracle_labels", oracle.DECK_DISPLAY_CONTRACT["labels"], [
            "SYS_05BTN_ING_010", "SYS_05BTN_ING_011", "SYS_05BTN_ING_012", "SYS_05BTN_ING_013",
        ])

    # --- WB_GameOver ------------------------------------------------------
    p = LAYOUT_ROOT / "GameOver" / "WB_GameOver.json"
    d = _load_json(p)
    if d is None:
        audit.check("layout", "gameover.layout_present", False, str(p))
    else:
        counts = d.get("counts", {})
        audit.equal("layout", "gameover.counts.widgets", counts.get("widgets"), 7)
        audit.equal("layout", "gameover.counts.texts", counts.get("texts"), 0)
        audit.equal("layout", "gameover.counts.animations", counts.get("animations"), 2)
        names = [w.get("name") for w in d.get("widgets", [])]
        audit.equal(
            "layout",
            "gameover.widgets",
            names,
            ["CanvasPanel_19", "BK", "Frame", "VerticalBox_67", "WB_GameOver_Gauge", "VerticalBox_StatusUpRoot", "SkipButton"],
        )
        audit.equal("layout", "gameover.class_hierarchy", d.get("class_hierarchy"), [
            "WB_GameOver_C", "BCS_GrowthScreenWidget", "UserWidget", "Widget", "Visual", "Object",
        ])
        anims = {a.get("name"): a for a in d.get("animations", [])}
        audit.equal("layout", "gameover.animations", sorted(anims), ["FadeIn_INST", "FadeOut_INST"])
        for name, expected_end in (("FadeIn_INST", 30000), ("FadeOut_INST", 30001)):
            a = anims.get(name) or {}
            pr = a.get("playback_range") or {}
            audit.equal("layout", f"gameover.{name}.range_end", pr.get("end_frame"), expected_end)
            audit.equal("layout", f"gameover.{name}.display_rate", a.get("display_rate"), {"numerator": 20, "denominator": 1})

    # --- WB_Coin ----------------------------------------------------------
    p = LAYOUT_ROOT / "Common" / "WB_Coin.json"
    d = _load_json(p)
    if d is None:
        audit.check("layout", "coin.layout_present", False, str(p))
    else:
        counts = d.get("counts", {})
        audit.equal("layout", "coin.counts.widgets", counts.get("widgets"), 6)
        audit.equal("layout", "coin.counts.texts", counts.get("texts"), 2)
        audit.equal("layout", "coin.counts.animations", counts.get("animations"), 4)
        names = [w.get("name") for w in d.get("widgets", [])]
        audit.equal("layout", "coin.widgets", names, [
            "Overlay_24", "Money_obi", "Money_text", "Overlay_0", "Money_text_ChangeValue", "HelpButton",
        ])
        by_name = {w.get("name"): w for w in d.get("widgets", [])}
        audit.equal("layout", "coin.money_text_cdo", ((by_name.get("Money_text") or {}).get("text") or {}).get("text"), "100")
        audit.equal("layout", "coin.change_value_cdo", ((by_name.get("Money_text_ChangeValue") or {}).get("text") or {}).get("text"), "+50")
        audit.equal(
            "layout",
            "coin.change_value_visibility",
            (by_name.get("Money_text_ChangeValue") or {}).get("visibility"),
            "ESlateVisibility::Collapsed",
        )
        locs = {_lname(t.get("location")): (t.get("key"), t.get("text")) for t in d.get("texts", [])}
        audit.equal("layout", "coin.text_location_money", locs.get("Money_text.Text"), ("2FB36DF1432A8728691336B80C5346CB", "100"))
        audit.equal(
            "layout",
            "coin.text_location_change",
            locs.get("Money_text_ChangeValue.Text"),
            ("3CE1EDF3438A536672F9D08D9F67EB29", "+50"),
        )
        anims = {a.get("name"): a for a in d.get("animations", [])}
        audit.equal("layout", "coin.animation_names", sorted(anims), ["In_INST", "Out_INST", "ShowChangeValue_INST", "Update_INST"])
        expected_ranges = {
            "In_INST": (0, 39001, [("WB_Coin_C_12", True)]),
            "Out_INST": (0, 300001, []),
            "Update_INST": (0, 9001, [("Money_text", False)]),
            "ShowChangeValue_INST": (0, 60001, [("Overlay_0", False), ("Money_text_ChangeValue", False)]),
        }
        for name, (start, end, bindings) in expected_ranges.items():
            a = anims.get(name) or {}
            pr = a.get("playback_range") or {}
            audit.equal("layout", f"coin.{name}.range", (pr.get("start_frame"), pr.get("end_frame")), (start, end))
            audit.equal("layout", f"coin.{name}.display_rate", a.get("display_rate"), {"numerator": 20, "denominator": 1})
            got_bindings = [(b.get("widget_name"), b.get("is_root_widget")) for b in a.get("animation_bindings", [])]
            audit.equal("layout", f"coin.{name}.bindings", got_bindings, bindings)

    # --- WB_MainGame_Board_Score -----------------------------------------
    p = LAYOUT_ROOT / "MainGame" / "Board" / "WB_MainGame_Board_Score.json"
    d = _load_json(p)
    if d is None:
        audit.check("layout", "board.layout_present", False, str(p))
    else:
        counts = d.get("counts", {})
        audit.equal("layout", "board.counts.widgets", counts.get("widgets"), 6)
        audit.equal("layout", "board.counts.texts", counts.get("texts"), 4)
        audit.equal("layout", "board.counts.animations", counts.get("animations"), 2)
        names = [w.get("name") for w in d.get("widgets", [])]
        audit.equal("layout", "board.widgets", names, [
            "Overlay_Score", "VerticalBox", "TextBlock_Name", "TextBlock_Score", "Image_135", "TextBlock_MAX",
        ])
        texts = sorted((t.get("key"), t.get("text")) for t in d.get("texts", []))
        audit.equal("layout", "board.cdo_texts", texts, [
            ("3F9B73D64B23C288D671E2913899D9B1", "50"),
            ("D7038C9E4A8369E54E40EC988CCB9B8A", "47"),
            ("F5B0CF694C1B7C9D800D4CB9CC4C9073", "FAM"),
            ("FF01A0DE4CA7467046D6C1A44183BEC4", "FAM"),
        ])
        anims = {a.get("name"): a for a in d.get("animations", [])}
        audit.equal("layout", "board.animation_names", sorted(anims), ["Change_INST", "Change_OLD_INST"])
        for name in ("Change_INST", "Change_OLD_INST"):
            a = anims.get(name) or {}
            pr = a.get("playback_range") or {}
            audit.equal("layout", f"board.{name}.range", (pr.get("start_frame"), pr.get("end_frame")), (0, 30001))
            audit.equal("layout", f"board.{name}.display_rate", a.get("display_rate"), {"numerator": 20, "denominator": 1})
            got_bindings = [(b.get("widget_name"), b.get("is_root_widget")) for b in a.get("animation_bindings", [])]
            audit.equal("layout", f"board.{name}.bindings", got_bindings, [("TextBlock_Score", False)])
        audit.equal(
            "layout",
            "board.oracle_contract_animations",
            oracle.BOARD_PLAY_RATE_CONTRACT["layout_animations"],
            ["Change_INST", "Change_OLD_INST"],
        )
        audit.equal("layout", "board.oracle_contract_binding", oracle.BOARD_PLAY_RATE_CONTRACT["layout_binding"], "TextBlock_Score")
        audit.equal("layout", "board.oracle_contract_range", oracle.BOARD_PLAY_RATE_CONTRACT["layout_playback_range_frames"], [0, 30001])
        audit.equal("layout", "board.oracle_contract_rate", oracle.BOARD_PLAY_RATE_CONTRACT["layout_display_rate"], "20/1")


# ---------------------------------------------------------------------------
# Recovered dossier + p07 vector metadata audit
# ---------------------------------------------------------------------------


def audit_dossier(audit: Audit) -> None:
    d = _load_json(SCORING_RECOVERED)
    if d is None:
        audit.check("dossier", "dossier.present", False, str(SCORING_RECOVERED))
        return
    audit.equal("dossier", "dossier.schema", d.get("schema"), "dgps4.p07.scoring-recovered.v1")
    audit.equal("dossier", "dossier.task", d.get("task"), "p07")
    sot = d.get("source_of_truth", {})
    audit.equal("dossier", "dossier.exe_sha256", sot.get("exe_sha256"), EXPECTED_EXE_SHA256)
    audit.equal("dossier", "dossier.exe_size", sot.get("exe_size_bytes"), EXPECTED_EXE_SIZE)
    audit.equal("dossier", "dossier.image_base", sot.get("image_base"), "0x140000000")
    for rel, expected in sorted((sot.get("data_sources_sha256") or {}).items()):
        path = REPO_ROOT / rel
        if not path.exists():
            audit.check("dossier", f"dossier.data_sha256.{rel}", False, f"missing {rel}")
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        audit.equal("dossier", f"dossier.data_sha256.{rel}", actual, expected)
    summary = d.get("summary", {})
    audit.equal("dossier", "dossier.summary.items", summary.get("items"), 30)
    audit.equal("dossier", "dossier.summary.resolved", summary.get("resolved"), 18)
    audit.equal("dossier", "dossier.summary.partial", summary.get("partial"), 12)
    audit.equal("dossier", "dossier.summary.blockers", summary.get("blockers"), 15)
    audit.equal("dossier", "dossier.summary.vectors", summary.get("vectors"), 414)
    items = d.get("items", {})
    audit.equal("dossier", "dossier.items.count", len(items), 30)
    expected_items = {
        "H8": ("resolved", "high", []),
        "H9": ("partial", "medium-high", ["B_OVERKILL_RUNTIME"]),
        "U09": ("resolved", "high", []),
        "U10": ("partial", "medium-high", ["B_OVERKILL_RUNTIME"]),
        "U12": ("partial", "medium-high", ["B_COIN_END_SEMANTIC"]),
        "U13": ("partial", "medium", ["B_BOARD_DURATION"]),
        "U16": ("partial", "high", ["B_RETRY_OPTION_BYTES", "B_SHOW_GROWTH_LEFT"]),
        "U18": ("resolved", "high", []),
    }
    for item_id, (status, confidence, blockers) in expected_items.items():
        it = items.get(item_id)
        if not isinstance(it, dict):
            audit.check("dossier", f"dossier.item.{item_id}.present", False, "missing")
            continue
        audit.equal("dossier", f"dossier.item.{item_id}.status", it.get("status"), status)
        audit.equal("dossier", f"dossier.item.{item_id}.confidence", it.get("confidence"), confidence)
        audit.equal("dossier", f"dossier.item.{item_id}.blockers", sorted(it.get("blockers") or []), sorted(blockers))
        audit.check(
            "dossier",
            f"dossier.item.{item_id}.has_functions",
            bool(it.get("functions")),
            f"functions={it.get('functions')!r}",
        )
        audit.check(
            "dossier",
            f"dossier.item.{item_id}.has_evidence",
            bool(it.get("evidence")),
            "evidence list non-empty",
        )
        audit.check(
            "dossier",
            f"dossier.item.{item_id}.has_vectors",
            bool(it.get("vectors")),
            f"vectors={it.get('vectors')!r}",
        )
    # U18 grouping resolution evidence (agent-45 / B_SIGNED_ASNUMBER removal).
    u18 = items.get("U18") or {}
    u18_text = u18.get("recovered") or ""
    audit.check(
        "dossier",
        "dossier.item.U18.recovered_grouping",
        all(
            token in u18_text
            for token in (
                "UseGrouping=1",
                "NumberBuilder 0x1411ccb50",
                "+1,234",
                "-2,147,483,648",
                "p16_agent45_signed_number_exe_probe.py",
            )
        ),
        "U18 recovered text cites UseGrouping=1, NumberBuilder 0x1411ccb50, grouped vectors and probe tool",
    )
    catalog = d.get("blocker_catalog", {})
    global_blockers = d.get("global_blockers") or []
    audit.check(
        "dossier",
        "dossier.blocker.B_SIGNED_ASNUMBER_absent",
        "B_SIGNED_ASNUMBER" not in catalog and "B_SIGNED_ASNUMBER" not in global_blockers,
        "B_SIGNED_ASNUMBER removed from blocker_catalog and global_blockers",
    )
    required_blockers = [
        "B_OVERKILL_RUNTIME",
        "B_COIN_END_SEMANTIC",
        "B_BOARD_DURATION",
        "B_RETRY_OPTION_BYTES",
        "B_SHOW_GROWTH_LEFT",
    ]
    for bid in required_blockers:
        audit.check("dossier", f"dossier.blocker.{bid}", bid in catalog, f"catalog keys={sorted(catalog)[:30]}")
    # Oracle blocker list must be exactly within the dossier's blocker catalog.
    for bid in oracle.build_vectors_doc(REPO_ROOT).get("blockers", []):
        audit.check("dossier", f"dossier.oracle_blocker_known.{bid}", bid in catalog, f"blocker={bid}")

    # p07 committed vectors metadata consistency used by the oracle crosscheck.
    p07 = _load_json(P07_VECTORS)
    if p07 is None:
        audit.check("dossier", "dossier.p07_vectors_present", False, str(P07_VECTORS))
    else:
        vecs = p07.get("vectors", [])
        audit.equal("dossier", "dossier.p07_vectors_count", len(vecs), 414)
        audit.check(
            "dossier",
            "dossier.p07_vectors_have_ids",
            all(isinstance(v, dict) and isinstance(v.get("id"), str) and v.get("runner") for v in vecs),
            "every vector has id/runner",
        )
        ids = [v.get("id") for v in vecs]
        audit.equal("dossier", "dossier.p07_vectors_unique_ids", len(set(ids)), len(ids))
        # The exact p07 vectors the oracle crosschecks must still be present.
        present = set(ids)
        for known in oracle.P07_KNOWN_DEVIATIONS:
            audit.check(
                "dossier",
                f"dossier.p07_known_deviation_vector_present.{known['vector']}",
                known["vector"] in present,
                f"vector={known['vector']}",
            )
        # U18 grouped-number vectors (B_SIGNED_ASNUMBER resolution).
        by_vec_id = {v.get("id"): v for v in vecs if isinstance(v, dict)}
        expected_u18 = {
            "U18_007_signed_1234": "+1,234",
            "U18_008_signed_intmin": "-2,147,483,648",
            "U18_009_signed_intmax_space": "+ 2,147,483,647",
        }
        for vid, expected_text in expected_u18.items():
            vec = by_vec_id.get(vid) or {}
            audit.equal(
                "dossier",
                f"dossier.p07_{vid}_expected",
                vec.get("expected"),
                expected_text,
            )
        # Confirmed fixed: p07 committed LP fallback VA now matches the exe
        # descriptor table entry 4 q0 value 0x14793CAF0 (not 0x14793CAE0).
        find_vec = next(
            (v for v in vecs if v.get("id") == "H4_U04_007_descriptor_table_and_canonical_params"),
            None,
        )
        if isinstance(find_vec, dict):
            lp = (find_vec.get("expected", {}).get("descriptors") or [None, None, None, None])[3]
            audit.equal(
                "dossier",
                "dossier.p07_lp_fallback_va_recovered",
                (lp or {}).get("fallback_va"),
                0x14793CAF0,
            )


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def run_audit(exe_path: Path = DEFAULT_EXE, require_exe: bool = False) -> Dict[str, Any]:
    audit = Audit()
    repo_checks: List[str] = []

    audit_layouts(audit)
    repo_checks.append("layouts")
    audit_dossier(audit)
    repo_checks.append("dossier")

    exe_present = exe_path.exists()
    skipped_reason: Optional[str] = None
    exe_info: Optional[Dict[str, Any]] = None
    if not exe_present:
        skipped_reason = f"original exe not found at {exe_path}"
        if require_exe:
            audit.check("exe", "exe.present", False, skipped_reason)
    else:
        data = exe_path.read_bytes()
        try:
            pe = PEImage(data)
        except Exception as exc:
            audit.check("exe", "exe.pe_parse", False, str(exc))
            pe = None
        if pe is not None:
            exe_info = {
                "path": str(exe_path),
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "image_base": pe.image_base,
                "sections": pe.n_sections,
            }
            audit_exe_identity(audit, data, pe)
            audit_function_entries(audit, pe)
            audit_constructor(audit, pe)
            audit_overkill_methods(audit, pe)
            audit_signed_text(audit, pe)
            audit_level_descriptors(audit, pe)
            audit_excess_and_overkill(audit, pe)

    groups: Dict[str, Dict[str, int]] = {}
    for c in audit.checks:
        g = groups.setdefault(c["group"], {"ok": 0, "failed": 0})
        if c["ok"]:
            g["ok"] += 1
        else:
            g["failed"] += 1
    return {
        "schema": "dgps4.p16_agent4.static-audit.v1",
        "exe_present": exe_present,
        "exe": exe_info,
        "skipped_reason": skipped_reason,
        "groups": groups,
        "checks": audit.checks,
        "failures": audit.failures,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=None, help="override original exe path")
    parser.add_argument("--require-exe", action="store_true", help="fail when the exe is absent")
    parser.add_argument("--json", action="store_true", help="emit full JSON report")
    parser.add_argument("--out", type=Path, default=None, help="write JSON report to this path")
    args = parser.parse_args(argv)

    exe_path = args.exe if args.exe is not None else DEFAULT_EXE
    report = run_audit(exe_path, require_exe=args.require_exe)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True))
    else:
        if report["skipped_reason"]:
            print(f"SKIP exe checks: {report['skipped_reason']}")
        if report["exe"]:
            e = report["exe"]
            print(f"exe: {e['path']} size={e['size']} sha256={e['sha256']} image_base={e['image_base']:#x}")
        for group, counts in report["groups"].items():
            print(f"  {group}: {counts['ok']} ok, {counts['failed']} failed")
        for f in report["failures"]:
            print(f"FAIL [{f['group']}] {f['id']}: {f['detail']}")
        print(f"total: {len(report['checks'])} checks, {len(report['failures'])} failed")
    return 1 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
