#!/usr/bin/env python3
"""p48 deterministic boot/title probe for the shipping UE 5.8 executable.

What it does
------------
* Verifies the SHA-256 / size of the original shipping executable.
* Re-disassembles the boot/title native functions (BCS_BootFlowSubsystem,
  BCS_UserSettingsSubsystem, BCS_AsyncAction_FirstLanguageSelect,
  BCS_BootNoticeWidget, BCS_SkipButton) and the shared string helpers with
  capstone + pefile.
* Re-checks every recorded thunk -> implementation edge, every key string
  address, the BCS_BootNoticeWidget CDO float defaults (5.0 / 0.5 / 0.5) and
  the BootFlow gate constants directly from the PE bytes.
* Optionally re-derives the Kismet summary section from a kismet dump
  produced by tools/rev/ui_kismet_dump (CUE4Parse 1.2.2.202612).  The dump
  itself is not committed because it contains cooked-asset pseudocode; the
  committed JSON only carries the compact derived summary plus the input
  hash.
* Writes analysis/rev/boot_functions.json or, with --check, verifies that the
  committed JSON is byte-for-byte reproducible from the inputs.

Requirements: Python 3.10+, pefile, capstone (no numpy needed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys

try:
    import pefile
    import capstone
except Exception as exc:  # pragma: no cover
    print(f"missing dependency: {exc}; install pefile and capstone", file=sys.stderr)
    sys.exit(2)

SCHEMA = "dgps4.boot_functions/1"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
KISMET_SHA256 = "1b03f2a40ce2b8c03b14b2c73862e9426803aa16b79aa611635afdaec3b82785"
P02_TRACE_SHA256 = "333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620"

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

# ---------------------------------------------------------------------------
# Key string constants (VA, encoding, expected value, role)
# ---------------------------------------------------------------------------
STRINGS = [
    (0x146964608, "utf16", "From", "BootFlow gate option key (query-style option string)"),
    (0x14793DAC8, "utf16", "Menu", "BootFlow gate: From=Menu returns false"),
    (0x14719CFD4, "utf16", "ja", "GetLocalizedLogoMovie prefix -> LogoMovieJP (+0x348)"),
    (0x14793AAC0, "utf16", "zh-Hans", "GetLocalizedLogoMovie prefix -> LogoMovieSC (+0x358)"),
    (0x14793DB88, "utf16", "zh-CN", "GetLocalizedLogoMovie exact -> LogoMovieSC (+0x358)"),
    (0x14793DB98, "utf16", "zh-SG", "GetLocalizedLogoMovie exact -> LogoMovieSC (+0x358)"),
    (0x14793ABC0, "utf16", "NoLanguageSelect", "UserSettings setting forcing NeedsFirstLanguageSelect=false"),
    (0x14793DB58, "utf16", "BootNoticeAutoAdvance", "UserSettings setting read into BootNoticeWidget +0x379"),
    (0x14793DAD8, "ascii", "HandleLogoMovieEndReached", "media-player delegate bound by BeginLogoMovie"),
    (0x14793DAB0, "ascii", "HandleLanguageDecided", "widget delegate unbound by HandleLanguageDecided"),
    (0x14785D168, "utf16", "BCS_BootNoticeWidget", "native class name"),
    (0x1478590E0, "utf16", "BCS_AsyncAction_FirstLanguageSelect", "native class name"),
    (0x1478BC100, "utf16", "BCS_DeveloperSettings_UserSettings", "developer settings class read by BootFlow gate"),
    (0x14784C3D0, "ascii", "HoldTime", "BCS_BootNoticeWidget float property metadata"),
    (0x14784C3E0, "ascii", "FadeInEndTime", "BCS_BootNoticeWidget float property metadata"),
    (0x14784C3F0, "ascii", "MinInputTime", "BCS_BootNoticeWidget float property metadata"),
    (0x14784B280, "ascii", "ShouldPlayBootFlow", "BootFlow UFunction name"),
    (0x147869DD0, "ascii", "SkipBootFlow", "adjacent config/console token (semantics unresolved)"),
]

# ---------------------------------------------------------------------------
# Function table.  VA fields are absolute VAs in the shipping image.
#   thunk: UFunction exec thunk (NativeFunction pointer in the class table) or
#          public entry; impl: verified implementation body; gate: tail target.
# ---------------------------------------------------------------------------
FUNCTIONS = [
    # --- BCS_BootFlowSubsystem -------------------------------------------
    dict(id="bootflow_should_thunk", cls="BCS_BootFlowSubsystem", name="ShouldPlayBootFlow (exec thunk)",
         va=0x144CD22D0, expect_calls=[0x144E481B0], table_va=0x14785CBB0,
         summary="Parses FFrame, calls 0x144e481b0, writes bool result to [r8]."),
    dict(id="bootflow_should_impl", cls="BCS_BootFlowSubsystem", name="ShouldPlayBootFlow (impl)",
         va=0x144E481B0,
         expect_calls=[0x14304A500, 0x144CC4200, 0x142F072E0, 0x144E47D70],
         summary="Loads GEngine (global 0x1489a1348), calls 0x14304a500(GEngine, ctx, 1) (GetWorldFromContextObject), "
                 "reads [world+0x228], resolves BCS_BootFlowSubsystem class (0x144cc4200), looks up the subsystem "
                 "through 0x142f072e0([inst+0x100], class), then tail-jumps 0x144e47d70(subsystem, world). "
                 "Returns false if any lookup is null."),
    dict(id="bootflow_gate", cls="BCS_BootFlowSubsystem", name="ShouldPlayBootFlow (gate body)",
         va=0x144E47D70,
         expect_calls=[0x14115EC10, 0x142892FB0, 0x144CEC630, 0x1413126A0, 0x1411A8EB0],
         summary="Reads option string [[ctx+0x1a8]+0x2a8/+0x2b0], extracts query option 'From' (0x142892fb0), "
                 "reads FName from UBCS_DeveloperSettings_UserSettings (0x144cec630 -> [+0x118] -> [+0x270]) "
                 "via FName::ToString (0x1413126a0), compares against saved FString [+0x38]/[+0x40] "
                 "case-insensitively (0x1411a8eb0), then compares 'From' value with L\"Menu\": equal -> return "
                 "false; else if [+0x48]==0 or token matches -> [+0x48]=1, return true; else return false."),
    dict(id="bootflow_has_played", cls="BCS_BootFlowSubsystem", name="HasPlayedBootFlow (exec thunk)",
         va=0x144CCF540, table_va=0x14785CBB0, custom="has_played",
         summary="Returns byte [this+0x48] (boot-flow played flag) via [r8]; no separate impl body."),
    dict(id="bootflow_class", cls="BCS_BootFlowSubsystem", name="StaticClass (UClass accessor)",
         va=0x144CC4200, expect_calls=[0x1413EC640, 0x1414EDC40],
         summary="GetPrivateStaticClass for /Script/Bacchus.BCS_BootFlowSubsystem."),

    # --- BCS_AsyncAction_FirstLanguageSelect ------------------------------
    dict(id="langselect_show_thunk", cls="BCS_AsyncAction_FirstLanguageSelect",
         name="ShowFirstLanguageSelectIfNeeded (exec thunk)", va=0x144CD2360,
         expect_calls=[0x144E47C60], table_va=0x1478590B8,
         summary="Parses FFrame (widget class/object + timeout int) and calls impl 0x144e47c60."),
    dict(id="langselect_show_impl", cls="BCS_AsyncAction_FirstLanguageSelect",
         name="ShowFirstLanguageSelectIfNeeded (impl)", va=0x144E47C60,
         expect_calls=[0x144CC65A0, 0x1414E9AA0, 0x1414FDDA0],
         summary="Spawns UBCS_AsyncAction_FirstLanguageSelect (class accessor 0x144cc65a0, size 0x70), "
                 "stores widget/world context at +0x40, class/arg at +0x58, timeout at +0x68, calls virtual "
                 "[+0x2b0] (Activate path) and returns the async action object."),
    dict(id="langselect_class", cls="BCS_AsyncAction_FirstLanguageSelect", name="StaticClass (UClass accessor)",
         va=0x144CC65A0, expect_calls=[0x1413EC640, 0x1414EDC40],
         summary="GetPrivateStaticClass for /Script/Bacchus.BCS_AsyncAction_FirstLanguageSelect."),
    dict(id="langselect_decided_thunk", cls="BCS_AsyncAction_FirstLanguageSelect",
         name="HandleLanguageDecided (exec thunk)", va=0x144CCF200,
         expect_calls=[0x144E47A70], table_va=0x1478590B8,
         summary="Parses FFrame and calls impl 0x144e47a70."),
    dict(id="langselect_decided_impl", cls="BCS_AsyncAction_FirstLanguageSelect",
         name="HandleLanguageDecided (impl)", va=0x144E47A70,
         expect_calls=[0x144E47B50, 0x144C5A0F0, 0x144C98020],
         summary="Guard [+0x6c]: unbind delegate subobject at +0x60 (0x144e47b50 removes "
                 "'HandleLanguageDecided' from source+0x560 and calls virtual [+0x2c0]), release [+0x50], "
                 "clear timer [+0x30] via 0x144c98020, set [+0x6c]=1, tail-call virtual [+0x2b8]."),
    dict(id="langselect_unbind", cls="BCS_AsyncAction_FirstLanguageSelect", name="UnbindLanguageDecided helper",
         va=0x144E47B50, custom="unbind",
         summary="If [this+0x60]!=0: removes 'HandleLanguageDecided' from source+0x560, calls source virtual "
                 "[+0x2c0], clears [this+0x60]. (pdata lists only the 0x18-byte first chunk; body extends past it.)"),

    # --- BCS_UserSettingsSubsystem ----------------------------------------
    dict(id="settings_needs_lang_thunk", cls="BCS_UserSettingsSubsystem", name="NeedsFirstLanguageSelect (exec thunk)",
         va=0x144D35A80, expect_calls=[0x144DC0750], table_va=0x1479346D0,
         summary="Calls impl 0x144dc0750 and writes bool to [r8]."),
    dict(id="settings_needs_lang_impl", cls="BCS_UserSettingsSubsystem", name="NeedsFirstLanguageSelect (impl)",
         va=0x144DC0750, expect_calls=[0x1412842C0, 0x1412D38C0], custom="needs_lang",
         summary="0x1412842c0 returns config/settings object; 0x1412d38c0 reads bool 'NoLanguageSelect' "
                 "(0x14793abc0): true -> return false. Otherwise return ([this+0x70] <= 1)."),
    dict(id="settings_default_culture_thunk", cls="BCS_UserSettingsSubsystem",
         name="GetDefaultCulture (exec thunk)", va=0x144D34B40, expect_calls=[0x144DBDDB0],
         table_va=0x1479346D0, summary="Calls impl 0x144dbddb0 and copies FString result."),
    dict(id="settings_default_culture_impl", cls="BCS_UserSettingsSubsystem", name="GetDefaultCulture (impl)",
         va=0x144DBDDB0, expect_calls=[0x144DBF460, 0x1412842C0, 0x1412DCCD0],
         summary="Collects saved language candidates (0x144dbf460), reads config ('epiclocale='), maps "
                 "Hant -> zh-Hant and es-419 aliases; returns culture FString."),
    dict(id="settings_cur_lang_thunk", cls="BCS_UserSettingsSubsystem", name="GetCurrentLanguageIndex (exec thunk)",
         va=0x144D34990, expect_calls=[0x144DBDCD0], table_va=0x1479346D0,
         summary="Calls impl 0x144dbdcd0 and stores int result."),
    dict(id="settings_cur_lang_impl", cls="BCS_UserSettingsSubsystem", name="GetCurrentLanguageIndex (impl)",
         va=0x144DBDCD0, expect_calls=[0x144DBF460],
         summary="Resolves saved-language candidate array (0x144dbf460) and returns the active index."),
    dict(id="settings_set_lang_thunk", cls="BCS_UserSettingsSubsystem", name="SetLanguageByIndex (exec thunk)",
         va=0x144D36BC0, expect_calls=[0x144DC1EF0], table_va=0x1479346D0,
         summary="Parses int index and calls impl 0x144dc1ef0."),
    dict(id="settings_set_lang_impl", cls="BCS_UserSettingsSubsystem", name="SetLanguageByIndex (impl)",
         va=0x144DC1EF0, expect_calls=[0x144CEC630, 0x1413EE610, 0x14297B170, 0x144DC1920],
         summary="Applies language index: developer settings (0x144cec630), culture mapping helper, "
                 "apply-culture call (0x14297b170), in-memory update helper 0x144dc1920."),
    dict(id="settings_save_lang_thunk", cls="BCS_UserSettingsSubsystem",
         name="SaveCurrentLanguageIfNotSaved (exec thunk)", va=0x144D36600,
         expect_calls=[0x144DC19C0], table_va=0x1479346D0,
         summary="Parses FFrame and jumps/calls impl 0x144dc19c0."),
    dict(id="settings_save_lang_impl", cls="BCS_UserSettingsSubsystem",
         name="SaveCurrentLanguageIfNotSaved (impl)", va=0x144DC19C0,
         expect_calls=[0x144CEC630, 0x144DBF460, 0x144DB3C30, 0x144DC1920],
         summary="Returns immediately if [this+0x70] > 1. Otherwise reads UBCS_DeveloperSettings_UserSettings "
                 "subobject +0x118, queries the saved-culture candidate via 0x144dbf460; if non-empty, resolves "
                 "a language index with 0x144db3c30(keyed by current culture from 0x1411fe200/0x1411c7b60) and, "
                 "when -1 < index < [inst+0x210], calls 0x144dc1920(this, entry at [inst+0x208]+index*0x30) to "
                 "persist the language."),
    dict(id="settings_delete_lang_thunk", cls="BCS_UserSettingsSubsystem",
         name="DeleteSavedLanguage (exec thunk)", va=0x144D347F0,
         expect_calls=[0x144DBD7D0], table_va=0x1479346D0,
         summary="Parses FFrame and calls impl 0x144dbd7d0."),
    dict(id="settings_delete_lang_impl", cls="BCS_UserSettingsSubsystem", name="DeleteSavedLanguage (impl)",
         va=0x144DBD7D0, expect_calls=[0x141178AB0, 0x14115EC10, 0x14287C260, 0x14287B720],
         expect_strings=["SystemData"],
         summary="Removes the saved-language entry: builds key strings incl. 'SystemData' and invokes the "
                 "save-map removal helpers 0x14287c260 / 0x14287b720."),

    # --- BCS_BootNoticeWidget ---------------------------------------------
    dict(id="bootnotice_begin_thunk", cls="BCS_BootNoticeWidget", name="BeginLogoMovie (exec thunk)",
         va=0x144CCD5A0, expect_calls=[0x144E48530], table_va=0x14785D138,
         summary="Parses media source arg and calls impl 0x144e48530."),
    dict(id="bootnotice_begin_impl", cls="BCS_BootNoticeWidget", name="BeginLogoMovie (impl)",
         va=0x144E48530, custom="begin_logo",
         summary="Guards [+0x37c] (entry latch; already 1 -> return) and sets +0x37c=1. Stores the media "
                 "player arg at +0x360, reads BootNoticeAutoAdvance from +0x379, binds "
                 "HandleLogoMovieEndReached (0x14793dad8) on player+0x30 (0x144c97f10), invokes this "
                 "virtual +0x2c8 and the returned object's virtual +0xd40, then SkipButton (0x144e5bca0) "
                 "SetSkipAvailable(true). If BootNoticeAutoAdvance is true and +0x37d==0 it unlinks the "
                 "delegate, closes the player (0x143c25730), disables skip and dispatches the finish "
                 "event 0x144ccc4c0(this, 1). A null player dispatches 0x144ccc4c0(this, 0) once (+0x37d)."),
    dict(id="bootnotice_localized_thunk", cls="BCS_BootNoticeWidget", name="GetLocalizedLogoMovie (exec thunk)",
         va=0x144CCE4A0, expect_calls=[0x144E488C0], table_va=0x14785D138,
         summary="Calls impl 0x144e488c0 and stores the returned object."),
    dict(id="bootnotice_localized_impl", cls="BCS_BootNoticeWidget", name="GetLocalizedLogoMovie (impl)",
         va=0x144E488C0, expect_calls=[0x1411FE200, 0x1411C7B60, 0x14115D520, 0x14117B870, 0x1411A8EB0],
         expect_strings=["ja", "zh-Hans", "zh-CN", "zh-SG"], custom="localized_logo",
         summary="Copies current culture string (0x1411fe200 -> 0x1411c7b60). If StartsWith('ja', ignore "
                 "case) -> [+0x348] (JP). Else if StartsWith('zh-Hans') OR Stricmp=='zh-CN' OR Stricmp=='zh-SG' "
                 "-> [+0x358] (SC). Else [+0x350] (EN). Null result falls back to [+0x350]."),
    dict(id="bootnotice_end_thunk", cls="BCS_BootNoticeWidget", name="HandleLogoMovieEndReached (exec thunk)",
         va=0x144CCF220, expect_calls=[0x144E48AF0], table_va=0x14785D138,
         summary="Delegate target; calls 0x144e48af0 (which invokes common finish 0x144e48770 with skipped=0)."),
    dict(id="bootnotice_end_impl", cls="BCS_BootNoticeWidget", name="HandleLogoMovieEndReached (impl)",
         va=0x144E48AF0, expect_calls=[0x144E48770], expect_strings=["End"],
         summary="Lea r8=pointer to UTF-16 'End' (0x1469d5f00), zero dl, tail-jumps to common finish "
                 "0x144e48770 (dl=0 = natural end; r8 is not read by 0x144e48770)."),
    dict(id="bootnotice_skip_handler", cls="BCS_BootNoticeWidget", name="SkipButton handler (0x144e48b80)",
         va=0x144E48B80, expect_calls=[0x144E48770], expect_strings=["Skip"],
         summary="If +0x37c!=0, sets r8=pointer to UTF-16 'Skip' (0x146962c60), dl=1, and tail-jumps to "
                 "common finish 0x144e48770; otherwise returns (r8 is not read by 0x144e48770)."),
    dict(id="bootnotice_finish", cls="BCS_BootNoticeWidget", name="Common finish (0x144e48770)",
         va=0x144E48770, expect_calls=[0x144CCC4C0, 0x144E5BCA0], expect_strings=["HandleLogoMovieEndReached"],
         summary="If guard +0x37d==0: mark +0x37d=1; unbind HandleLogoMovieEndReached from player+0x30; if "
                 "dl!=0 close the player (0x143c25730); SetSkipAvailable(false) on SkipButton; dispatch "
                 "0x144ccc4c0(this, dl) (UFUNCTION dispatch by dynamic FName lookup 0x1414ca620 + vtable "
                 "+0x250). Callers: 0x144e48af0 (HandleLogoMovieEndReached: dl=0, r8='End'); 0x144e48b80 "
                 "(SkipButton handler: +0x37c!=0 -> dl=1, r8='Skip' @0x146962c60)."),
    dict(id="bootnotice_init", cls="BCS_BootNoticeWidget", name="Widget init (0x144e48c80)",
         va=0x144E48C80, expect_calls=[0x1412842C0, 0x1412D38C0, 0x143DCF130, 0x144B38A20, 0x144E5BCA0],
         expect_strings=["BootNoticeAutoAdvance"],
         summary="Sets +0x37a=0 and +0x360=0; reads BootNoticeAutoAdvance via 0x1412842c0/0x1412d38c0 into "
                 "+0x379; calls 0x143dcf130; if SkipButton ([+0x330]) exists: binds its delegate to the skip "
                 "handler 0x144e48b80 via 0x144b38a20, calls SetSkipAvailable(false) (0x144e5bca0) and "
                 "0x144e5baf0; remainder of the body wires the embedded auto-advance wait delegate (+0x328/"
                 "+0x368) when +0x379==0."),
    dict(id="bootnotice_class_init", cls="BCS_BootNoticeWidget", name="UFunctions init (0x144ccd0b0)",
         va=0x144CCD0B0, expect_calls=[0x144CC4710, 0x1413EFF20],
         summary="Registers BeginLogoMovie etc. via 0x1413eff20."),
    dict(id="bootnotice_class", cls="BCS_BootNoticeWidget", name="StaticClass (UClass accessor)",
         va=0x144CC4710, expect_calls=[0x1413EC640, 0x1414EDC40], custom="bootnotice_class",
         summary="GetPrivateStaticClass for /Script/Bacchus.BCS_BootNoticeWidget; passes class ctor "
                 "0x144cc9220 (CDO float defaults), init callback 0x144ccd0b0, class size 0x380."),
    dict(id="bootnotice_cdo_ctor", cls="BCS_BootNoticeWidget", name="CDO constructor (0x144cc9220)",
         va=0x144CC9220, expect_calls=[0x143DC1F60], custom="cdo_floats",
         summary="UObject CDO ctor: writes +0x338=5.0f (HoldTime), +0x33c=0.5f (FadeInEndTime), "
                 "+0x340=0.5f (MinInputTime); zeroes +0x348..+0x370 (logo movie/media player refs), "
                 "+0x378 dword, +0x37c word (guards)."),
    # --- BCS_SkipButton ----------------------------------------------------
    dict(id="skip_set_available_thunk", cls="BCS_SkipButton", name="SetSkipAvailable (exec thunk)",
         va=0x144D29950, expect_calls=[0x144E5BCA0], table_va=0x1479202A0,
         summary="Parses bool availability and calls impl 0x144e5bca0."),
    dict(id="skip_set_available_impl", cls="BCS_SkipButton", name="SetSkipAvailable (impl)",
         va=0x144E5BCA0,
         summary="Updates skip button availability widget state (called with true when logo movie starts, "
                 "false when the notice/logo phase finishes)."),
    # --- Helpers -----------------------------------------------------------
    dict(id="helper_stricmp", cls="Engine", name="Case-insensitive TCHAR string compare",
         va=0x1411A8EB0, custom="stricmp",
         summary="Compare two NUL-terminated UTF-16 strings; ASCII letters folded via table 0x14693a280. "
                 "Returns 0 on case-insensitive equality (used for 'Menu', 'zh-CN', 'zh-SG' and token compare)."),
    dict(id="helper_startswith", cls="Engine", name="FString prefix compare (StartsWith)",
         va=0x14117B870, expect_calls=[0x1411A9210],
         summary="Args (FString* this, TCHAR* prefix, int count, int mode): mode==1 -> case-insensitive "
                 "N-char compare via 0x1411a9210; otherwise case-sensitive via [0x1468f2d98]; returns true "
                 "when equal. Used for 'ja' (2) and 'zh-Hans' (7) prefix tests."),
    dict(id="helper_option_extract", cls="Engine", name="Query-style option extractor (0x142892fb0)",
         va=0x142892FB0, expect_calls=[0x1428861E0, 0x141167500, 0x141173B90, 0x14115F9E0, 0x1411A8EB0],
         summary="Scans an option string for '?Key=Value' entries (segment splitter 0x1428861e0 uses '?', "
                 "'=' search 0x141167500, key compare via 0x1411a8eb0), returns the value for key 'From'."),
    dict(id="helper_fname_tostring", cls="Engine", name="FName -> FString (0x1413126a0)",
         va=0x1413126A0,
         summary="Resolves FName (ComparisonIndex/Number) through the global name pool into an FString; "
                 "called on [[UBCS_DeveloperSettings_UserSettings+0x118]+0x270] by the BootFlow gate."),
    dict(id="helper_fstring_from_cstr", cls="Engine", name="FString copy from TCHAR* (0x14115ec10)",
         va=0x14115EC10,
         summary="Builds a local FString copy of a TCHAR* constant; used to materialise 'From' in the gate."),
    dict(id="helper_devsettings_get", cls="Engine", name="GetDefault<UBCS_DeveloperSettings_UserSettings>",
         va=0x144CEC630, expect_calls=[0x1413EC640, 0x1414EDC40],
         summary="Static CDO accessor for /Script/Bacchus.BCS_DeveloperSettings_UserSettings (size 0x340)."),
]


# ---------------------------------------------------------------------------
# PE / disassembly helpers
# ---------------------------------------------------------------------------
class Image:
    def __init__(self, path: str):
        self.path = path
        self.data = open(path, "rb").read()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)
        pe = pefile.PE(data=self.data, fast_load=True)
        self.base = pe.OPTIONAL_HEADER.ImageBase
        self.sections = [
            (s.Name.rstrip(b"\0").decode("latin1"), s.VirtualAddress, s.Misc_VirtualSize,
             s.PointerToRawData, s.SizeOfRawData)
            for s in pe.sections
        ]
        self._md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self._md.detail = True

    def va_to_off(self, va: int):
        rva = va - self.base
        for _n, rv, vs, raw, rs in self.sections:
            if rv <= rva < rv + max(vs, rs):
                off = raw + (rva - rv)
                if off < len(self.data):
                    return off
        return None

    def read_va(self, va: int, n: int):
        off = self.va_to_off(va)
        if off is None:
            return None
        return self.data[off:off + n]

    def cstr(self, va: int, maxlen: int = 160):
        raw = self.read_va(va, maxlen * 2)
        if raw is None:
            return None
        # utf16: decode one code unit at a time so trailing unrelated bytes
        # (or an unpaired surrogate past the terminator) cannot break the read.
        if len(raw) >= 4 and raw[1] == 0 and 0x20 <= raw[0] < 0x7F:
            units = bytearray()
            for i in range(0, min(len(raw), maxlen * 2) - 1, 2):
                if raw[i] == 0 and raw[i + 1] == 0:
                    break
                units += raw[i:i + 2]
            try:
                txt = units.decode("utf-16-le", "strict")
            except Exception:
                txt = ""
            if txt and all(0x20 <= ord(c) < 0x10000 for c in txt):
                return "utf16", txt
        raw_a = self.read_va(va, maxlen)
        if raw_a is None:
            return None
        cut = raw_a.split(b"\0")[0]
        if len(cut) >= 2:
            try:
                txt = cut.decode("ascii")
            except Exception:
                txt = ""
            if txt and all(0x20 <= ord(c) < 0x7F for c in txt):
                return "ascii", txt
        return None

    def disasm(self, va: int, max_bytes: int = 0x600):
        raw = self.read_va(va, max_bytes)
        if raw is None:
            return []
        out = []
        for ins in self._md.disasm(raw, va):
            if ins.mnemonic == "int3":
                break
            out.append(ins)
        return out


def disasm_info(img: Image, va: int, max_bytes: int = 0x600):
    insns = img.disasm(va, max_bytes)
    calls, rip_refs, rip_targets, mem_ops, imm_ops, text = [], [], [], [], [], []
    for ins in insns:
        text.append(f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}")
        if ins.mnemonic in ("call", "jmp") and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM:
            calls.append(ins.operands[0].imm)
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                tgt = ins.address + ins.size + op.mem.disp
                if tgt not in rip_targets:
                    rip_targets.append(tgt)
                s = img.cstr(tgt)
                if s and not re.fullmatch(r"[\x00-\x1f]+", s[1]):
                    rip_refs.append({"va": tgt, "encoding": s[0], "value": s[1]})
            if op.type == capstone.x86.X86_OP_MEM:
                mem_ops.append({
                    "insn_va": ins.address, "mnemonic": ins.mnemonic, "base": ins.reg_name(op.mem.base),
                    "index": ins.reg_name(op.mem.index), "scale": op.mem.scale, "disp": op.mem.disp,
                    "size": op.size,
                })
            if op.type == capstone.x86.X86_OP_IMM:
                imm_ops.append({"insn_va": ins.address, "mnemonic": ins.mnemonic,
                                "imm": op.imm & 0xFFFFFFFFFFFFFFFF, "size": op.size,
                                "op_str": ins.op_str})
    return {
        "insn_count": len(insns),
        "direct_calls_and_jmps": sorted(set(calls)),
        "rip_refs": rip_refs,
        "rip_targets": sorted(set(rip_targets)),
        "mem_ops": mem_ops,
        "imm_ops": imm_ops,
        "text": text,
    }


def find_mem(info, base=None, disp=None, mnemonic=None, min_size=None):
    for m in info["mem_ops"]:
        if base is not None and m["base"] != base:
            continue
        if disp is not None and m["disp"] != disp:
            continue
        if mnemonic is not None and m["mnemonic"] != mnemonic:
            continue
        if min_size is not None and m["size"] < min_size:
            continue
        return m
    return None


# ---------------------------------------------------------------------------
# Probe
# ---------------------------------------------------------------------------
def probe_exe(exe_path: str):
    img = Image(exe_path)
    assertions = []

    def check(name, ok, detail):
        assertions.append({"check": name, "ok": bool(ok), "detail": detail})

    check("exe.sha256", img.sha256 == EXE_SHA256, img.sha256)
    check("exe.size", img.size == EXE_SIZE, img.size)
    check("exe.image_base", img.base == 0x140000000, hex(img.base))

    # --- strings ---
    strings_out = []
    string_map = {}
    for va, enc, expect, role in STRINGS:
        got = img.cstr(va, maxlen=max(len(expect) + 8, 48))
        ok = bool(got and got[0] == enc and got[1] == expect)
        check(f"string.{enc}@{va:#x}", ok, got[1] if got else None)
        rec = {"va": va, "encoding": enc, "value": got[1] if got else None, "expected": expect, "role": role}
        strings_out.append(rec)
        string_map[va] = rec

    # --- functions ---
    funcs_out = []
    infos = {}
    for spec in FUNCTIONS:
        va = spec["va"]
        maxb = 0x600
        info = disasm_info(img, va, maxb)
        infos[spec["id"]] = info
        entry_sha = hashlib.sha256(img.read_va(va, 32) or b"").hexdigest()
        rec = {
            "id": spec["id"], "name": spec["name"], "class": spec["cls"], "va": va,
            "rva": va - img.base, "entry32_sha256": entry_sha,
            "table_va": spec.get("table_va"),
            "insn_count": info["insn_count"],
            "direct_calls_and_jmps": info["direct_calls_and_jmps"],
            "rip_refs": [r for r in info["rip_refs"] if len(r["value"]) <= 80][:40],
            "summary": spec["summary"],
        }
        # thunk -> impl verification
        if "expect_calls" in spec:
            missing = [c for c in spec["expect_calls"] if c not in info["direct_calls_and_jmps"]]
            check(f"fn.{spec['id']}.calls", not missing,
                  {"va": hex(va), "missing": [hex(m) for m in missing]})
            rec["verified_direct_targets"] = [c for c in spec["expect_calls"] if c in info["direct_calls_and_jmps"]]
        if "expect_strings" in spec:
            vals = {r["value"] for r in info["rip_refs"]}
            missing = [s for s in spec["expect_strings"] if s not in vals]
            check(f"fn.{spec['id']}.strings", not missing,
                  {"va": hex(va), "missing": missing, "seen": sorted(v for v in vals if len(v) <= 40)[:20]})
        if "impl" in spec:
            pass
        funcs_out.append(rec)

    # --- custom structural assertions + extracted constants ---
    cdo = {}
    # CDO ctor immediate stores
    ctor = infos["bootnotice_cdo_ctor"]
    imm_by_disp = {}
    for m in ctor["mem_ops"]:
        if m["mnemonic"] == "mov" and m["base"] == "rbx" and m["size"] == 4:
            for im in ctor["imm_ops"]:
                if im["insn_va"] == m["insn_va"]:
                    imm_by_disp[m["disp"]] = im
    for disp, name, expect in [(0x338, "HoldTime", 5.0), (0x33C, "FadeInEndTime", 0.5),
                               (0x340, "MinInputTime", 0.5)]:
        im = imm_by_disp.get(disp)
        val = struct.unpack("<f", struct.pack("<I", im["imm"] & 0xFFFFFFFF))[0] if im else None
        cdo[name] = {"offset": hex(disp), "value": val, "expected": expect,
                     "insn_va": hex(im["insn_va"]) if im else None,
                     "raw_imm": hex(im["imm"]) if im else None}
        check(f"cdo.{name}", val == expect, {"offset": hex(disp), "value": val})

    # bootnotice class registration: ctor 0x144cc9220 & init 0x144ccd0b0 targets + class name string
    cls_info = infos["bootnotice_class"]
    check("bootnotice.class.ctor_lea", 0x144CC9220 in cls_info["rip_targets"], sorted(hex(t) for t in cls_info["rip_targets"] if 0x144C0000 <= t < 0x14500000)[:12])
    check("bootnotice.class.init_lea", 0x144CCD0B0 in cls_info["rip_targets"], hex(0x144CCD0B0))
    check("bootnotice.class.name", any(r["value"] == "BCS_BootNoticeWidget" for r in cls_info["rip_refs"]), "BCS_BootNoticeWidget")

    # BootFlow gate: reads/writes and call graph
    gate = infos["bootflow_gate"]
    for disp in (0x1A8, 0x2A8, 0x2B0, 0x38, 0x40, 0x48, 0x118, 0x270):
        check(f"bootflow.gate.offset.{disp:#x}", find_mem(gate, disp=disp) is not None, None)
    check("bootflow.gate.reads_From", any(r["value"] == "From" and r["encoding"] == "utf16" for r in gate["rip_refs"]), None)
    check("bootflow.gate.compares_Menu", any(r["value"] == "Menu" and r["encoding"] == "utf16" for r in gate["rip_refs"]), None)
    check("bootflow.gate.write_0x48", find_mem(gate, base="r14", disp=0x48, mnemonic="mov") is not None, None)

    # HasPlayedBootFlow
    hp = img.disasm(0x144CCF540, 0x40)
    hp_ok = any(i.mnemonic == "movzx" and "byte ptr [rcx + 0x48]" in i.op_str for i in hp)
    check("bootflow.has_played.return_0x48", hp_ok, [f"{i.mnemonic} {i.op_str}" for i in hp][:8])

    # NeedsFirstLanguageSelect
    nl = infos["settings_needs_lang_impl"]
    check("settings.needs_lang.string", any(r["value"] == "NoLanguageSelect" for r in nl["rip_refs"]), None)
    nl_text = " ; ".join(cmp for cmp in [f"{i.mnemonic} {i.op_str}" for i in img.disasm(0x144DC0750, 0x40)])
    check("settings.needs_lang.cmp_0x70_le_1", "cmp dword ptr [rbx + 0x70], 1" in nl_text and "setle al" in nl_text, nl_text[-90:])

    # GetLocalizedLogoMovie: field selection and branch structure
    gl = infos["bootnotice_localized_impl"]
    for disp in (0x348, 0x350, 0x358):
        check(f"bootnotice.localized.field.{disp:#x}", find_mem(gl, disp=disp, mnemonic="mov") is not None, None)
    gl_text = " ; ".join(f"{i.mnemonic} {i.op_str}" for i in img.disasm(0x144E488C0, 0x160))
    check("bootnotice.localized.prefix_calls", gl_text.count("call 0x14117b870") == 2 and gl_text.count("call 0x1411a8eb0") == 2,
          {"startswith": gl_text.count("call 0x14117b870"), "stricmp": gl_text.count("call 0x1411a8eb0")})

    # BeginLogoMovie / finish / init
    bl = infos["bootnotice_begin_impl"]
    bl_text = " ; ".join(f"{i.mnemonic} {i.op_str}" for i in img.disasm(0x144E48530, 0x300))
    check("bootnotice.begin.string", any(r["value"] == "HandleLogoMovieEndReached" for r in bl["rip_refs"]), None)
    check("bootnotice.begin.skip_calls", "call 0x144e5bca0" in bl_text, None)
    for disp in (0x37C, 0x37D, 0x379, 0x360):
        check(f"bootnotice.begin.offset.{disp:#x}", find_mem(bl, disp=disp) is not None, None)
    check("bootnotice.begin.finish_call", "call 0x144ccc4c0" in bl_text, None)

    # helper option extractor strings / calls: the extractor itself owns the '='
    # split, while the segment splitter 0x1428861e0 owns the '?' delimiter.
    hx = infos["helper_option_extract"]
    split_info = disasm_info(img, 0x1428861E0, 0x300)
    check("helper.options.extract_equals",
          "=" in [r["value"] for r in hx["rip_refs"] if r["encoding"] == "utf16"],
          [r["value"] for r in hx["rip_refs"] if r["encoding"] == "utf16"])
    check("helper.options.split_q", "?" in [r["value"] for r in split_info["rip_refs"] if r["encoding"] == "utf16"],
          [r["value"] for r in split_info["rip_refs"] if r["encoding"] == "utf16"])
    check("helper.options.calls_splitter", 0x1428861E0 in hx["direct_calls_and_jmps"], None)

    # GetDefaultCulture strings
    gd = infos["settings_default_culture_impl"]
    gd_vals = [r["value"] for r in gd["rip_refs"]]
    check("settings.default_culture.epiclocale", any("epiclocale=" in v for v in gd_vals), [v for v in gd_vals if "epic" in v or "locale" in v.lower()][:5])
    check("settings.default_culture.mappings", any("Hant" in v for v in gd_vals) and any("es-419" in v for v in gd_vals),
          {"hant": any("Hant" in v for v in gd_vals), "es419": any("es-419" in v for v in gd_vals)})

    # stricmp helper: table lookup + ascii fold
    sc_text = " ; ".join(f"{i.mnemonic} {i.op_str}" for i in img.disasm(0x1411A8EB0, 0x80))
    check("helper.stricmp.ascii_fold", "test edx, 0xffffff80" in sc_text, None)

    # kismet input provenance
    counts = {
        "functions_probed": len(funcs_out),
        "strings_checked": len(strings_out),
        "assertions": len(assertions),
        "assertions_failed": sum(1 for a in assertions if not a["ok"]),
    }
    return img, {
        "exe": {"file": os.path.basename(exe_path), "sha256": img.sha256, "bytes": img.size,
                "image_base": hex(img.base), "pe_machine": "x86-64"},
        "cdo_defaults": {"class": "UBCS_BootNoticeWidget", "ctor_va": "0x144cc9220", "fields": cdo},
        "strings": strings_out,
        "functions": funcs_out,
        "assertions": assertions,
        "counts": counts,
    }


# ---------------------------------------------------------------------------
# Kismet summary extraction (from tools/rev/ui_kismet_dump JSON)
# ---------------------------------------------------------------------------
PSEUDO_KEY_RE = re.compile(
    r"ExecuteUbergraph_\w+\(\d+\)|RunScriptAsync|OpenLevelBySoftObjectPtr|LaunchURL|OpenConfirmDialog|"
    r"OpenDifficultySelect|OpenChoiceDialog|OpenCreditsDialog|OpenSettingMenu|RunSettingMenuScript|"
    r"StartChallenge(?:FromTitle|NewGame|Continue)?|StartNewGameWithDifficulty|PrepareNormalContinueFromTitle|"
    r"PrepareChallengeContinueFromTitle|GetChallengeContinueLabel|MarkChallengeSeen|GetChallengeStartMapOptions|"
    r"DoesChallengeSaveExist|IsChallengeUnlocked|IsChallengeNew|RefreshChallengeButton|ChallengeNewBadge|"
    r"Play Movie OpenDoor|OpenSourceLatent|OpenSource\(|ShouldPlayBootFlow|ShowFirstLanguageSelectIfNeeded|"
    r"Start Boot Flow|Show Title|RequestStart|BeginLogoMovie|OnFinishFadeOut|OnLogoMovieFinished|IsPlaying|"
    r"GetLocalizedLogoMovie|SetVisibility|Delay\(|PrintString|SetBGM|StopAllBGM|SetMenuInputLocked|QuitGame|"
    r"DeleteSavedLanguage|DeleteSaveData|AsyncSaveData|DoesSaveDataExist|SetIsEnabled|SetActorTickEnabled|"
    r"AddToPlayerScreen|LoadAsset|ExecuteConsoleCommand|Start Quit|Start New Game|Clear SaveData|"
    r"Construct|PreConstruct|NewPlayAnimationProxyObject|Close\(\)|SetInputMode_|SetIgnoreLookInput|"
    r"SetIgnoreMoveInput|bShowMouseCursor|GetPlayerController|ToggleDebugMenu|Conv_InputActionValueToBool|"
    r"Update Image|SetActiveWidgetIndex|GetCurrentCulture|OnCultureChanged|BranchByGameEdition|IsDemoBuild|"
    r"SetText|PlayManagedSE|Play Fade Out|SetNavigationRuleExplicit|NotEqual_StriStri|MakeLiteralText|"
    r"GetOwningPlayer|CallDelegate|BindDelegate|Play LogoMovie|OnLoaded|OnFinished_|Finished_|"
    r"Create\(|RemoveFromParent|IsValid|CallLocalVirtual"
)


def extract_kismet(path: str):
    raw = open(path, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    doc = json.loads(raw.decode("utf-8"))
    assert sha == KISMET_SHA256, f"unexpected kismet dump sha256 {sha}"
    packages = []
    for pkg in doc["packages"]:
        fns = []
        for fn in pkg["functions"]:
            pseudo = fn.get("pseudo", [])
            is_uber = fn["name"].startswith("ExecuteUbergraph_")
            if is_uber:
                lines = [ln for ln in pseudo if PSEUDO_KEY_RE.search(ln)]
            else:
                lines = pseudo[:32]
            rec = {
                "name": fn["name"],
                "export_index": fn.get("export_index"),
                "bytecode_count": fn.get("bytecode_count"),
                "calls": fn.get("calls", []),
                "pseudo_lines": lines[:260],
            }
            if not is_uber:
                m = None
                for ln in pseudo:
                    m = re.search(r"ExecuteUbergraph_\w+\((\d+)\)", ln)
                    if m:
                        break
                if m:
                    rec["ubergraph_entry_offset"] = int(m.group(1))
            fns.append(rec)
        packages.append({
            "package": pkg["package"], "file": pkg.get("file"),
            "generated_class": pkg.get("generated_class"),
            "function_count": pkg.get("function_count"),
            "ubergraph_entry_offsets": {
                f["name"]: f["ubergraph_entry_offset"]
                for f in fns if "ubergraph_entry_offset" in f
            },
            "functions": fns,
        })
    return {
        "provenance": {
            "input_file": os.path.basename(path),
            "input_sha256": sha,
            "input_bytes": len(raw),
            "tool": doc.get("tool"),
            "cue4parse_version": doc.get("cue4parse_version"),
            "engine": doc.get("engine"),
            "packages_scanned": doc.get("packages_scanned"),
            "packages_matched": doc.get("packages_matched"),
            "packages_with_functions": doc.get("packages_with_functions"),
            "functions_with_bytecode": doc.get("functions_with_bytecode"),
            "note": "Raw kismet dump is a derived extract of cooked .uasset bytecode and is not committed; "
                    "only this compact summary and the input hash are stored.",
        },
        "packages": packages,
    }


# ---------------------------------------------------------------------------
# Hand-curated analysis tables (state graph, WB_Title handler table, corrections)
# ---------------------------------------------------------------------------
STATE_GRAPH = {
    "source": "Boot.umap ExecuteUbergraph_Boot (127 bytecode; kismet summary below) + WB_Boot / WB_Title",
    "entry": "Boot map BeginPlay -> ExecuteUbergraph_Boot(1229) -> ShouldPlayBootFlow(self)",
    "nodes": [
        {
            "state": "Boot.BeginPlay",
            "evidence": "Boot.umap ReceiveBeginPlay -> ExecuteUbergraph_Boot(1229); ShouldPlayBootFlow call @1229",
            "transitions": [
                {"guard": "ShouldPlayBootFlow == true", "next": "FirstLanguageSelectIfNeeded",
                 "evidence": "@1250 if (!ret) goto @1269 else goto @575"},
                {"guard": "ShouldPlayBootFlow == false", "next": "ShowTitle",
                 "evidence": "@1269 CallLocalVirtual Show Title()"},
            ],
        },
        {
            "state": "FirstLanguageSelectIfNeeded",
            "evidence": "ExecuteUbergraph_Boot @575 ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000); "
                        "bind OnFinished -> @560 Start Boot Flow; @713 Activate(); handler OnFinished calls ExecuteUbergraph_Boot(560)",
            "native": "BCS_AsyncAction_FirstLanguageSelect::ShowFirstLanguageSelectIfNeeded "
                      "(thunk 0x144cd2360 -> 0x144e47c60); NeedsFirstLanguageSelect (thunk 0x144d35a80 -> 0x144dc0750)",
            "timeout_ms": 10000,
            "transitions": [
                {"guard": "OnFinished (language decided or 10 s timeout)", "next": "StartBootFlow",
                 "evidence": "OnFinished_EC93AC... -> ExecuteUbergraph_Boot(560) -> @939 Start Boot Flow()"},
            ],
        },
        {
            "state": "StartBootFlow",
            "evidence": "ExecuteUbergraph_Boot @1355: SetActorTickEnabled(false); GetPlayerController(0)->bShowMouseCursor=true; "
                        "Create(WB_Boot_C); bind WB_Boot.OnFinishFadeOut -> Show Title; AddToPlayerScreen(10000); "
                        "@484 IsValid(WB_Boot) -> @523 RequestStart(); DevelopmentBuild debug keys @1784/@1789/@1794/@1799",
            "transitions": [
                {"guard": "WB_Boot.OnFinishFadeOut", "next": "ShowTitle",
                 "evidence": "delegate bound @1512-1535 to 'Show Title'"},
            ],
        },
        {
            "state": "WB_Boot.RequestStart",
            "evidence": "WB_Boot ExecuteUbergraph @787: loop IsPlaying(FamMediaPlayer) -> true: NewPlayAnimationProxyObject(Start) "
                        "(@627, Finished -> ExecuteUbergraph_WB_Boot(73)); false: OpenSource(T_FAM_STANDBY_A_TYPEC_07) -> @627. "
                        "@73: FamMediaPlayer.Close(); Play LogoMovie -> @120 OpenSourceLatent(GetLocalizedLogoMovie(), "
                        "Tracks {0,-1,-1,-1,-1,-1,0}, TrackSelection=1, SeekTimeType=1, PlayOnOpen=0, Loop=0). "
                        "PreConstruct @15: SetVisibility(AA_logo,3); BeginLogoMovie(MediaPlayer). "
                        "BCS_BootNoticeWidget begins localized logo + wait/skip; natural end -> HandleLogoMovieEndReached -> "
                        "0x144e48af0 -> 0x144e48770(skipped=0); skip -> 0x144e48b80 -> 0x144e48770(skipped=1). "
                        "OnLogoMovieFinished -> ExecuteUbergraph_WB_Boot(904) -> @607 CallDelegate OnFinishFadeOut.",
            "timers": {
                "HoldTime_default_s": 5.0, "FadeInEndTime_default_s": 0.5, "MinInputTime_default_s": 0.5,
                "start_anim_ticks": "0/30000/300000/330000 @60000 ticks/s = 0/0.5/5.0/5.5 s",
                "evidence": "CDO ctor 0x144cc9220 (+0x338/+0x33c/+0x340); Start_INST timeline reported by b18",
            },
            "transitions": [
                {"guard": "OnFinishFadeOut", "next": "ShowTitle", "evidence": "WB_Boot @607 -> Boot ExecuteUbergraph @1729"},
            ],
        },
        {
            "state": "ShowTitle",
            "evidence": "ExecuteUbergraph_Boot @1729 Delay(0.2s) -> @15: RemoveFromParent(WB_Boot); Create(WB_Title_C); "
                        "AddToPlayerScreen(0); @193 Bind; @216 LoadAsset(LV_Sandbox_MainGame) -> OnLoaded @1114 PrintString "
                        "'Loaded MainGame Level'. The same offset-sorted ubergraph also contains @379 "
                        "OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, '') and DevelopmentBuild @1285 r.SetRes 1920x1080f, "
                        "but p02 observed the Title menu still displayed at +240.6 s; @379 is therefore not unconditional "
                        "ShowTitle behavior and its exact latent/DevelopmentBuild block chaining is open (p48_o3).",
            "title_widget": "WB_Title: PreConstruct sets Version text, branches by game edition and opens T_PRERENDER_TITLE "
                            "media source; Construct plays FadeInV2 1.0 s, sets Button_Continue enabled=DoesSaveDataExist, "
                            "SetBGM(0, bgm010) and RefreshChallengeButton(); NewGame/Continue open LV_Sandbox_MainGame with "
                            "'From=NewGame?' / 'From=Continue?'; Exit confirm runs CS_Title_Exit -> QuitGame",
            "transitions": [
                {"guard": "NewGame + difficulty selected", "next": "LV_Sandbox_MainGame (From=NewGame?)",
                 "evidence": "WB_Title @1935 OpenLevelBySoftObjectPtr(..., 'From=NewGame?'); OnDifficultySelected @8185 "
                             "StartNewGameWithDifficulty -> Start New Game -> CS_Title_NewGame"},
                {"guard": "Continue", "next": "LV_Sandbox_MainGame (From=Continue?)",
                 "evidence": "WB_Title @3968 PrepareNormalContinueFromTitle; @2120 OpenLevelBySoftObjectPtr(..., 'From=Continue?')"},
                {"guard": "Exit confirmed", "next": "QuitGame",
                 "evidence": "WB_Title @2306 QuitGame(self, NoObject, 0, false); CS_Title_Exit @1503"},
            ],
        },
    ],
}


WB_TITLE_HANDLERS = [
    {"widget": "Button_NewGame", "ubergraph_offset": 6681, "direct_actions": [
     "goto @2342: DoesSaveDataExist?",
     "true -> @2428 OpenConfirmDialog(WB_Setting_Confirm_C, NewGameConfirmMessage, 'NewGame', 120)",
     "false -> @2475 OpenDifficultySelect(WB_DifficultySelect_C, 120)"],
     "evidence": "WB_Title ExecuteUbergraph @6681, @2342-@2499"},
    {"widget": "Button_NewGame_1", "ubergraph_offset": 6912, "direct_actions": [
     "OpenConfirmDialog(WB_Setting_Confirm_C, DeleteSaveConfirmMessage, 'DeleteSaveData', 120)"],
     "evidence": "WB_Title ExecuteUbergraph @6912"},
    {"widget": "Button_Continue", "ubergraph_offset": 6686, "direct_actions": [
     "goto @3938: PrepareNormalContinueFromTitle(); false -> pop-flow (return)",
     "true -> @4020 SetMenuInputLocked(true); @4031 FadeInV2 1.5 s (bind Finished_D779... -> @6680); "
     "@4224 bStartNewGame=false; @4257 Play Movie OpenDoor; goto @727: StopAllBGM(3f), WB_Common_Frame.Play FadeOut, "
     "RunScriptAsync(CS_Title_Continue) @928",
     "OnCompleted_83CD... (@2101) -> @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?')"],
     "evidence": "WB_Title ExecuteUbergraph @6686, @3938-@4271, @727-@930, @2101-@2120"},
    {"widget": "Button_Challenge", "ubergraph_offset": 8271, "direct_actions": [
     "goto @4918: BCS_PlayerProgressSubsystem::MarkChallengeSeen; ChallengeNewBadge.SetVisibility(1); goto @4810",
     "@4810 DoesChallengeSaveExist? false -> @4901 SetMenuInputLocked(true); goto @3611 bStartNewGame=false; goto @3345 "
     "StartChallengeFromTitle; true -> @3431 FadeInV2 1.5 s (Finished_01AD... -> @2684), @2685 AsyncSaveData, "
     "@2757 Play Movie OpenDoor, @2972 RunScriptAsync(CS_Title_Continue), OnCompleted_640F... (@3719) -> "
     "@3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options); "
     "StartChallengeFromTitle false -> @3599 SetMenuInputLocked(false)",
     "@4810 true -> goto @4542 GetChallengeContinueLabel + TextConst SYS_05BTN_TTL_000 -> @4695 "
     "OpenChoiceDialog(WB_ChoiseSimple_C, [label, SYS_05BTN_TTL_000], 'ChallengeChoice', 120)"],
     "evidence": "WB_Title ExecuteUbergraph @8271, @4810-@5033, @4542-@4695, @3345-@3818, @2685-@3308"},
    {"widget": "Button_Setting", "ubergraph_offset": 6691, "direct_actions": [
     "goto @5970: OpenSettingMenu(GetOwningPlayer(), false) @6024; RunSettingMenuScript(self, CS_Title_Settings) @6106"],
     "evidence": "WB_Title ExecuteUbergraph @6691, @5970-@6106"},
    {"widget": "Button_Exit", "ubergraph_offset": 6696, "direct_actions": [
     "@6696 OpenConfirmDialog(WB_Setting_Confirm_C, ExitConfirmMessage, 'Exit', 120)",
     "OnConfirmDialogResult bConfirmed && RequestId=='Exit' -> @8144 Start Quit -> @8179 goto @7747: "
     "SetMenuInputLocked(true), FadeInV2 1.5 s (Finished_2173... -> @1301), @1302 StopAllBGM(3f), "
     "WB_Common_Frame.Play FadeOut, @1503 RunScriptAsync(CS_Title_Exit); OnCompleted_3252... (@2287) -> @2306 QuitGame(self, NoObject, 0, false)"],
     "evidence": "WB_Title ExecuteUbergraph @6696, @7926-@8144, @8179, @7747-@7921, @1302-@1503, @2287-@2306"},
    {"widget": "Button_Credits", "ubergraph_offset": 8276, "direct_actions": [
     "OpenCreditsDialog(WB_Credits_C, 120)"], "evidence": "WB_Title ExecuteUbergraph @8276"},
    {"widget": "Button_QQ", "ubergraph_offset": 6809, "direct_actions": [
     "LaunchURL('https://x.com/pukeygoddess')"], "evidence": "WB_Title ExecuteUbergraph @6809"},
    {"widget": "Button_Discord", "ubergraph_offset": 6743, "direct_actions": [
     "LaunchURL('https://alliance-arts.co.jp/redirect/whoyou_discord/ ')"],
     "evidence": "WB_Title ExecuteUbergraph @6743 (URL string carries a trailing space in bytecode)"},
    {"widget": "Button_X", "ubergraph_offset": 6848, "direct_actions": [
     "LaunchURL('https://steamcommunity.com/app/4150720/discussions/')"],
     "evidence": "WB_Title ExecuteUbergraph @6848"},
    {"widget": "Button_StreamGuide", "ubergraph_offset": 8716, "direct_actions": [
     "LaunchURL('https://alliance-arts.co.jp/news-detail/2793/')"],
     "evidence": "WB_Title ExecuteUbergraph @8716"},
    {"widget": "OnDifficultySelected", "ubergraph_offset": 8185, "direct_actions": [
     "@8185 BCS_PlayerProgressSubsystem::StartNewGameWithDifficulty(Difficulty); goto @8164 Start New Game; goto @7731 "
     "SetMenuInputLocked(true); goto @5033: PlayManagedSE(DoorBell), @5180 AsyncSaveData, @5252 bStartNewGame=true, "
     "@5286 FadeInV2 1.5 s, @5449 Play Movie OpenDoor, @5463 WB_Common_Frame.Play FadeOut, "
     "@5597 RunScriptAsync(CS_Title_NewGame); OnCompleted_FCE6... (@1916) -> @1935 "
     "OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?')"],
     "evidence": "WB_Title ExecuteUbergraph @8185-@8266, @8159-@8179, @7731, @5033-@5597, @1916-@1935"},
    {"widget": "OnConfirmDialogResult", "ubergraph_offset": 7926, "direct_actions": [
     "if !bConfirmed -> return",
     "RequestId 'ChallengeNewGame' -> @7992 StartChallengeNewGame -> @8301 goto @4901 (lock input, bStartNewGame=false, StartChallengeFromTitle path)",
     "RequestId 'NewGame' -> @8063 OpenDifficultySelect(WB_DifficultySelect_C, 120)",
     "RequestId 'Exit' -> @8144 Start Quit (CS_Title_Exit -> QuitGame)",
     "any other RequestId (DeleteSaveData) -> @2501 GetGameInstanceSubsystem(BCS_UserSettingsSubsystem).DeleteSavedLanguage() @2531; "
     "@2563 Clear SaveData() (DeleteSaveData -> refresh Button_Continue + RefreshChallengeButton); @2607 PlayManagedSE(ClickButton_Important, 'None')"],
     "evidence": "WB_Title ExecuteUbergraph @7926-@8158, @2501-@2683; Clear SaveData function"},
    {"widget": "OnChoiceDialogResult", "ubergraph_offset": 8429, "direct_actions": [
     "RequestId 'ChallengeChoice' else return",
     "ChoiceIndex==1 -> @8529 StartChallengeContinue -> @8306 PlayManagedSE(DoorBell), @8412 SetMenuInputLocked(true), "
     "goto @4742 bStartNewGame=false, goto @4276 PrepareChallengeContinueFromTitle; false -> @4530 SetMenuInputLocked(false); "
     "true -> @4362 FadeInV2 1.5 s (Finished_21F4... -> @4917), goto @2757 Play Movie OpenDoor, @2972 RunScriptAsync(CS_Title_Continue) "
     "with OnCompleted_640F... -> GetChallengeStartMapOptions -> OpenLevel options",
     "ChoiceIndex==2 -> @8588 MakeLiteralText(SYS_05BTN_TTL_081) -> @8669 OpenConfirmDialog(WB_Setting_Confirm_C, text, 'ChallengeNewGame', 120)"],
     "evidence": "WB_Title ExecuteUbergraph @8429-@8669, @8306-@8423, @4276-@4530, @2757-@3308"},
    {"widget": "Construct", "ubergraph_offset": 7348, "direct_actions": [
     "@7348 FadeInV2 1.0 s (bind Finished_3392... -> @8184); @7541 DoesSaveDataExist -> @7583 Button_Continue.SetIsEnabled; "
     "@7628 GetGameInstanceSubsystem(BCS_AudioSubsystem); @7658 SetBGM(0, bgm010); @7711 RefreshChallengeButton()"],
     "evidence": "WB_Title ExecuteUbergraph @7348-@7726"},
    {"widget": "PreConstruct", "ubergraph_offset": 7726, "direct_actions": [
     "goto @6959: @7149 Version.SetText(IsDemoBuild ? SYS_VERSION_DEMO_000 : SYS_VERSION_000); "
     "@7238 BranchByGameEdition: edition 0 -> @337, edition 1 -> @175 (Overlay_Issue + Box_StreamGuide SetVisibility(1); "
     "Button_Discord/Button_Credits explicit navigation), other -> pop-flow; @337/@175 -> @628 OpenSourceLatent(MediaPlayer, "
     "T_PRERENDER_TITLE, Tracks {0,-1,-1,-1,-1,-1,0}, TrackSelection=1, SeekTimeType=1, PlayOnOpen=1, Loop=1)"],
     "evidence": "WB_Title ExecuteUbergraph @7726, @6959-@7347, @175-@726"},
]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def build_document(exe_path: str, kismet_path: str | None, existing: dict | None):
    img, exe_doc = probe_exe(exe_path)
    if kismet_path:
        kismet_doc = extract_kismet(kismet_path)
    elif existing and "kismet" in existing:
        kismet_doc = existing["kismet"]
    else:
        kismet_doc = None
    doc = {
        "schema": SCHEMA,
        "task": "p48",
        "title": "Drunken Goddess Reflux shipping build boot/title/startup function & state evidence",
        "tool": {
            "name": "tools/rev/p48_boot_probe.py",
            "python": "3.12",
            "pefile": getattr(pefile, "__version__", "unknown"),
            "capstone": str(capstone.__version__),
        },
        "inputs": {
            "exe": exe_doc["exe"],
            "kismet_dump": kismet_doc["provenance"] if kismet_doc else None,
            "p02_trace": {
                "file": "trace.jsonl (p02 golden capture)",
                "sha256": P02_TRACE_SHA256,
                "bytes": 304001,
                "records": 1292,
                "session_utc": "2026-12-30T01:03:13.853Z..2026-12-30T02:07:37.705Z",
                "launch_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
                "source_report": "reports/tasks/p02.md / analysis/rev/captures/",
            },
        },
        "confidence_legend": {
            "confirmed": "Read directly from the shipping executable or committed kismet-derived bytecode dump",
            "p02_observed": "Observed in the live p02 Windows runtime capture (WARP, timestamps relative to launch)",
            "inferred": "Follows from confirmed code/data but exact runtime branch not captured",
            "open": "Not resolved by this probe",
        },
        "cdo_defaults": exe_doc["cdo_defaults"],
        "strings": exe_doc["strings"],
        "helper_semantics": [
            {"va": "0x1411a8eb0", "semantics": "case-insensitive NUL-terminated UTF-16 compare (stricmp); 0 == equal",
             "evidence": "ASCII fold via table 0x14693a280 when both chars < 0x80"},
            {"va": "0x14117b870", "semantics": "StartsWith(FString, TCHAR*, count, mode); mode==1 case-insensitive via 0x1411a9210, "
             "other mode case-sensitive via [0x1468f2d98]; true when equal",
             "evidence": "cmp r9d,1 / test r8d / call 0x1411a9210 / test eax,eax / setz"},
            {"va": "0x142892fb0", "semantics": "query-style option extractor: scans '?Key=Value' segments (split 0x1428861e0 on '?', "
             "find '=' 0x141167500), case-insensitive key match via 0x1411a8eb0; returns empty when absent",
             "evidence": "call graph + UTF-16 '?' and '=' string constants"},
            {"va": "0x1413126a0", "semantics": "FName::ToString using global FName pool (0x14884db00); FName index in low 32 bits, Number high 32 bits",
             "evidence": "chunk lookup [pool + (index>>16)*8 + 0x10] + (index&0xffff)*2"},
            {"va": "0x14115ec10", "semantics": "FString copy from NUL-terminated TCHAR*",
             "evidence": "strlen 0x1467d65fb, alloc 0x1411400d0, copy 0x14113f800/0x14119e000"},
            {"va": "0x144cec630", "semantics": "GetDefault<UBCS_DeveloperSettings_UserSettings> CDO accessor (class size 0x340)",
             "evidence": "GetPrivateStaticClass 0x1413ec640 with '/Script/Bacchus' + 'BCS_DeveloperSettings_UserSettings'"},
            {"va": "0x144cc4200", "semantics": "StaticClass accessor for UBCS_BootFlowSubsystem",
             "evidence": "called from ShouldPlayBootFlow impl 0x144e481b0 as subsystem lookup key"},
            {"va": "0x144cc65a0", "semantics": "StaticClass accessor for UBCS_AsyncAction_FirstLanguageSelect",
             "evidence": "called from ShowFirstLanguageSelectIfNeeded impl 0x144e47c60; object size 0x70"},
        ],
        "functions": exe_doc["functions"],
        "boot_umap_graph": STATE_GRAPH,
        "wb_title_handlers": WB_TITLE_HANDLERS,
        "wb_title_other_facts": {
            "title_background_video": "OpenSourceLatent(self, MediaPlayerOptions{TrackSelection=1, SeekTimeType=1, PlayOnOpen=1, "
                                      "Loop=1}, Object<T_PRERENDER_TITLE>) @628",
            "door_open_video": "OpenSourceLatent(..., Object<T_PRERENDER_DOOR_OPEN>) @6526 (Start New Game / Continue path)",
            "newgame_script": "RunScriptAsync(self, CS_Title_NewGame, self, ...) @5597",
            "continue_script": "RunScriptAsync(self, CS_Title_Continue, ...) @928 and @2972",
            "exit_script": "RunScriptAsync(self, CS_Title_Exit, ...) @1503",
            "setting_script": "RunSettingMenuScript(self, CS_Title_Settings) @6106",
            "title_logo_switch": "WB_Title_Logo Update Image: NotEqual_StriStri culture 'en'->0, 'ja'->1, 'zh-Hans'->2, default->0 "
                                 "(Source: WB_Title_Logo kismet dump; matches b18 u5)",
            "bp_playercontroller_boot": "OnRootWidgetAdded @306: bShowMouseCursor=true; SetIgnoreLookInput(true); "
                                        "SetIgnoreMoveInput(true); SetInputMode_GameAndUIEx(self, ActiveWidget, 1, true, false). "
                                        "OnRootWidgetRemoved @420: bShowMouseCursor=false; ignores false; SetInputMode_GameOnly(self,false). "
                                        "IA_ToggleDebugMenu @10 -> BCS_ImGuiEditorSubsystem::ToggleDebugMenu.",
        },
        "b15_b18_corrections": [
            {"id": "order_language_vs_notice_logo",
             "b15_b18_claim": "First-run flow: BCS_BootFlowSubsystem -> boot notice/logo sequence -> WB_LanguageSelect -> WB_Title "
                              "(docs/gameplay/boot_sequence.md section 1 item 5 and section 8; boot_state_machine.md loading -> boot_notice "
                              "-> boot_logo -> language_select)",
             "recovered": "Boot.umap BeginPlay calls ShouldPlayBootFlow; when true it FIRST calls "
                          "ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000) and only on OnFinished calls Start Boot Flow "
                          "(WB_Boot notice/splash + localized logo). p02 observed the same order: Language Select (~96.8 s) -> confirm -> "
                          "Alliance Arts splash (~143.0 s) -> 'A Request from Hell's Bar' notice (~183.7 s) -> Reflux logo (~190.4 s) -> Title (~240.6 s).",
             "confidence": "confirmed (static bytecode) + p02_observed"},
            {"id": "boot_flow_gate",
             "b15_b18_claim": "Exact branch logic of ShouldPlayBootFlow/HasPlayedBootFlow hypothesis (u5); HasPlayedBootFlow persisted flag assumed",
             "recovered": "HasPlayedBootFlow returns byte [+0x48] only (runtime flag, not loaded from a save in this function). "
                          "ShouldPlayBootFlow extracts 'From' from the world/startup option string, returns false when From=='Menu' (ignore case); "
                          "otherwise returns true and sets [+0x48]=1 when [+0x48]==0 or when saved token FString ([+0x38]/[+0x40]) equals the "
                          "UBCS_DeveloperSettings_UserSettings token (FName->FString). No save-file read happens in this path.",
             "confidence": "confirmed code; persistence mechanism of +0x38 open"},
            {"id": "notice_timer_defaults",
             "b15_b18_claim": "BCS_BootNoticeWidget HoldTime/FadeInEndTime/MinInputTime CDO defaults unresolved (u2); host timings synthetic",
             "recovered": "CDO constructor 0x144cc9220 writes +0x338=5.0f (HoldTime), +0x33c=0.5f (FadeInEndTime), +0x340=0.5f (MinInputTime). "
                          "The b18 Start_INST opacity keys are at ticks 0/30000/300000/330000 = 0/0.5/5.0/5.5 s (0.5 s fade-in, 4.5 s hold, 0.5 s fade-out). "
                          "FadeInEndTime and MinInputTime match 0.5 s, but HoldTime (5.0 s) is 0.5 s longer than the 4.5 s animation hold; whether "
                          "HoldTime counts from fade-in end or beginning is unresolved (p48_o2).",
             "confidence": "confirmed (values + property names); exact property-offset pairing high confidence; HoldTime/timeline 0.5 s relation open"},
            {"id": "logo_asset_selection",
             "b15_b18_claim": "b15 checklist item 9: localized logo 'SC for zh-Hans/zh-Hant'; b18 says WB_Boot b18 u7 logo phase uses MP4 or texture logo unresolved",
             "recovered": "GetLocalizedLogoMovie (0x144e488c0): culture StartsWith('ja') -> LogoMovieJP [+0x348]; StartsWith('zh-Hans') OR "
                          "stricmp 'zh-CN' OR 'zh-SG' -> LogoMovieSC [+0x358]; all others incl. zh-Hant -> LogoMovieEN [+0x350]. "
                          "WB_Boot opens the selected FileMediaSource with MediaPlayer OpenSourceLatent (Tracks {0,-1,-1,-1,-1,-1,0}, "
                          "TrackSelection=1, SeekTimeType=1, PlayOnOpen=0, Loop=0) and plays T_FAM_STANDBY_A_TYPEC_07 on FamMediaPlayer first.",
             "confidence": "confirmed code + kismet; zh-Hant exclusion is explicit"},
            {"id": "title_actions",
             "b15_b18_claim": "b15 title menu actions limited to New Game / Continue / Settings / Exit; Continue availability unverified",
             "recovered": "WB_Title has 11 button handlers: NewGame (save-exists confirm -> difficulty select, else difficulty select), "
                          "NewGame_1 (delete save confirm), Continue (enabled iff BCS_PlayerProgressSubsystem::DoesSaveDataExist), Challenge "
                          "(challenge flow/choice dialog), Setting (OpenSettingMenu + RunSettingMenuScript(CS_Title_Setting)), Exit (confirm "
                          "-> CS_Title_Exit -> QuitGame), Credits (OpenCreditsDialog WB_Credits_C), QQ/X/Discord/StreamGuide (LaunchURL). "
                          "NewGame/Continue load LV_Sandbox_MainGame with From=NewGame? / From=Continue?.",
             "confidence": "confirmed kismet handlers; some block chaining inferred"},
            {"id": "splash",
             "b15_b18_claim": "b15 host splash is optional/clean-room, synthetic 0.10 s, not linked to Boot.umap",
             "recovered": "The visible splash/branding during boot comes from WB_Boot: FamMediaPlayer opens T_FAM_STANDBY_A_TYPEC_07 then "
                          "MediaPlayer plays the localized T_PRERENDER_OP_* logo clip while BCS_BootNoticeWidget shows the notice and skip UI. "
                          "The engine Windows splash (-nosplash) is separate (FPlatformSplash::Show 0x75534b0).",
             "confidence": "confirmed kismet + p02_observed screenshots"},
        ],
        "open_questions": [
            {"id": "p48_o1", "question": "Source and persistence of BCS_BootFlowSubsystem [+0x38] saved token FString and what "
             "[[UBCS_DeveloperSettings_UserSettings+0x118]+0x270] FName names (candidate name for the skip config: 'SkipBootFlow' @0x147869dd0).",
             "next_probe": "Find writes to [+0x38]/[+0x40] and the CDO initializer of BCS_DeveloperSettings_UserSettings (0x144db1f30 / 0x144cec630 class layout); "
                           "xrefs to 0x147869dd0 via VTable/property registration."},
            {"id": "p48_o2", "question": "Exact semantics of BCS_BootNoticeWidget +0x379/+0x37a/+0x37b/+0x37c/+0x37d state flags, "
             "0x144e48290 input gating, and how CDO HoldTime=5.0 s composes with the b18 Start_INST 4.5 s animation hold.",
             "next_probe": "Decompile 0x144e48290/0x144e48c80 and 0x144e48290's wait/timeline consumers and BCS_WaitDelayOrInputDelegate to map each byte flag and timer."},
            {"id": "p48_o3", "question": "Exact WB_Title/Boot ubergraph block chaining for the CS_Title_NewGame/Continue/Exit scripts, the "
             "DeleteSaveData -> DeleteSavedLanguage -> AsyncSaveData sequence, and the Boot.umap ShowTitle latent/DevelopmentBuild blocks "
             "@379 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, '') / @1285 r.SetRes 1920x1080f (p02 shows Title remains displayed at "
             "+240.6 s, so @379 is not unconditional ShowTitle behavior).", "next_probe": "Lift the Boot/WB_Title ubergraph CFG with jump "
             "targets (push/pop-flow continuation stack) or run a live title capture using the p02/ueintrospect harness."},
            {"id": "p48_o4", "question": "The 10 s timeout in ShowFirstLanguageSelectIfNeeded: exact auto-decided language when no input arrives.",
             "next_probe": "Decompile the async action virtual +0x2b0/+0x2b8 and the timer set at +0x30 in 0x144e47c60/0x144e47a70."},
            {"id": "p48_o5", "question": "WB_LanguageSelect internal widget flow is not covered by the hash-pinned kismet dump: the dump "
             "scanned 4201 packages, matched 7, has functions for 5 packages (Boot, WB_Boot, WB_Title, WB_Title_Logo, "
             "BP_PlayerController_Boot) and contains no WB_LanguageSelect package; only p02 screenshot 002 (15 language buttons + Confirm) "
             "and the native UserSettings/Culture helpers are confirmed.",
             "next_probe": "Dump /Game/Bacchus/.../WB_LanguageSelect bytecode with tools/rev/ui_kismet_dump (extend the package filter) and "
             "lift its Construct/handlers and OnFinished dispatch."},
        ],
        "runtime_trace_p02": {
            "order": ["launch 01:03:13.85", "window title 'PUKEY GODDESS SHOT TRICK  ' at +1.4 s",
                      "first drawn frame probe_01 at +32.4 s (black, software WARP startup)",
                      "Language Select probe_02 at +96.8 s (15 language buttons + Confirm)",
                      "ENTER x2 at +136.5 s / +138.7 s -> Alliance Arts splash 003 at +143.0 s",
                      "liver artwork notice 'A Request from Hell's Bar' 004 at +183.8 s",
                      "Reflux logo 005 at +190.4 s",
                      "Title menu 006/video_05 at +240.6 s"],
            "events": [
                {"order": 1, "tag": "probe_01", "file": "shots/001_probe_01.png", "description":
                 "Initial frame right after launch: pure black (WARP startup)", "trace_seq": 8,
                 "ts_utc": "2026-12-30T01:03:45.771Z", "t_ms": 32399, "width": 960, "height": 540,
                 "bytes": 1586, "sha256": "3a693f9f9c1c0e9b7f64c92339813a291b629eddc90b3a2293e5b480cb90b66d"},
                {"order": 2, "tag": "probe_02", "file": "shots/002_probe_02.png", "description":
                 "Language select on first launch (15 language buttons, Confirm)", "trace_seq": 16,
                 "ts_utc": "2026-12-30T01:04:50.193Z", "t_ms": 96823, "width": 960, "height": 540,
                 "bytes": 58166, "sha256": "23833fcbd8a16056945f14e179a9b50eca13966b1aac9d2d3ad98c76935ece95"},
                {"order": 3, "tag": "after_lang_confirm", "file": "shots/003_after_lang_confirm.png", "description":
                 "Boot logo video frame 1: Alliance Arts splash with in-frame Skip button (after ENTER x2 at +136.5 s / +138.7 s)",
                 "trace_seq": 28, "ts_utc": "2026-12-30T01:05:36.382Z", "t_ms": 143010, "width": 960, "height": 540,
                 "bytes": 69415, "sha256": "ea52462c0a40bc2035f54f824504d711d10b2537f4c2a5f77721c06b518a6829"},
                {"order": 4, "tag": "after_splash_wait", "file": "shots/004_after_splash_wait.png", "description":
                 "Boot logo video frame 2: A Request from Hell's Bar (liver artwork) with Skip button", "trace_seq": 35,
                 "ts_utc": "2026-12-30T01:06:17.129Z", "t_ms": 183758, "width": 960, "height": 540,
                 "bytes": 700732, "sha256": "79906079505a024c32189c213ee229bca459fce858b838139b405f9df9863e4f"},
                {"order": 5, "tag": "after_splash_wait2", "file": "shots/005_after_splash_wait2.png", "description":
                 "Boot logo video frame 3: Drunken Goddess Reflux title logo with Skip button", "trace_seq": 42,
                 "ts_utc": "2026-12-30T01:06:23.736Z", "t_ms": 190364, "width": 960, "height": 540,
                 "bytes": 478457, "sha256": "805c463e7cdf22873c97f212be98fcc24fcc82dacb1ee589e986525158a8a0b6"},
                {"order": 6, "tag": "video_05", "file": "shots/006_video_05.png", "description":
                 "Title screen main menu (Ver.1.0.2): New Game, Continue (disabled), Settings, Quit Game, Delete Save Data (disabled)",
                 "trace_seq": 49, "ts_utc": "2026-12-30T01:07:13.926Z", "t_ms": 240554, "width": 960, "height": 540,
                 "bytes": 543313, "sha256": "7ceabb62d2ee56e62214db62eff50d7515ddabbdb45e85004c5c4d9d63f53dd3"},
            ],
            "screenshots": {
                "001_probe_01.png": "3a693f9f9c1c0e9b7f64c92339813a291b629eddc90b3a2293e5b480cb90b66d",
                "002_probe_02.png": "23833fcbd8a16056945f14e179a9b50eca13966b1aac9d2d3ad98c76935ece95",
                "003_after_lang_confirm.png": "ea52462c0a40bc2035f54f824504d711d10b2537f4c2a5f77721c06b518a6829",
                "004_after_splash_wait.png": "79906079505a024c32189c213ee229bca459fce858b838139b405f9df9863e4f",
                "005_after_splash_wait2.png": "805c463e7cdf22873c97f212be98fcc24fcc82dacb1ee589e986525158a8a0b6",
                "006_video_05.png": "7ceabb62d2ee56e62214db62eff50d7515ddabbdb45e85004c5c4d9d63f53dd3",
            },
            "source": "p02 golden manifest curated_screenshots (trace.jsonl committed blob 304,001 bytes, sha256 "
                      "333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620; manifest trace field quotes a stale "
                      "CRLF working-tree hash/length, so the committed-blob hash is cited)",
            "note": "First-run capture had no system save; the launch flags include -nosplash (engine platform splash).",
        },
        "counts": {
            **exe_doc["counts"],
            "strings": len(exe_doc["strings"]),
            "wb_title_handlers": len(WB_TITLE_HANDLERS),
            "kismet_packages": len(kismet_doc["packages"]) if kismet_doc else 0,
            "kismet_functions": sum(len(p["functions"]) for p in kismet_doc["packages"]) if kismet_doc else 0,
        },
        "assertions": exe_doc["assertions"],
    }
    if kismet_doc:
        doc["kismet"] = kismet_doc
    return doc


def dump(doc) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--kismet", default=None, help="path to kismet_boot.json from tools/rev/ui_kismet_dump")
    ap.add_argument("--out", default=os.path.join("analysis", "rev", "boot_functions.json"))
    ap.add_argument("--check", action="store_true", help="verify committed JSON matches the probe output")
    args = ap.parse_args()

    if not os.path.isfile(args.exe):
        print(f"missing exe: {args.exe}", file=sys.stderr)
        return 2
    existing = None
    if args.check:
        if not os.path.isfile(args.out):
            print(f"--check: missing {args.out}", file=sys.stderr)
            return 2
        existing = json.loads(open(args.out, encoding="utf-8").read())
    doc = build_document(args.exe, args.kismet, existing)
    text = dump(doc)

    failed = [a for a in doc["assertions"] if not a["ok"]]
    print(f"exe sha256={doc['inputs']['exe']['sha256']} bytes={doc['inputs']['exe']['bytes']}")
    print(f"functions={doc['counts']['functions_probed']} strings={doc['counts']['strings']} "
          f"assertions={len(doc['assertions'])} failed={len(failed)}")
    print("CDO defaults: " + ", ".join(f"{k}={v['value']}" for k, v in doc["cdo_defaults"]["fields"].items()))
    if failed:
        for a in failed:
            print(f"FAIL {a['check']}: {a['detail']}", file=sys.stderr)
        return 1

    if args.check:
        committed = open(args.out, "rb").read().decode("utf-8")
        if committed == text:
            print(f"PASS --check: {args.out} is byte-identical to regenerated probe output")
            return 0
        # locate first difference for a useful error
        for i, (a, b) in enumerate(zip(committed, text)):
            if a != b:
                print(f"FAIL --check: differs at char {i}: committed={committed[i:i+80]!r} regenerated={text[i:i+80]!r}",
                      file=sys.stderr)
                break
        else:
            print(f"FAIL --check: length differs committed={len(committed)} regenerated={len(text)}", file=sys.stderr)
        return 1

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(text.encode("utf-8"))
    print(f"wrote {args.out} ({len(text.encode('utf-8'))} bytes, sha256={hashlib.sha256(text.encode('utf-8')).hexdigest()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
