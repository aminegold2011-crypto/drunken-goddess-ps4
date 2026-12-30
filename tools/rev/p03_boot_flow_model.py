#!/usr/bin/env python3
"""Deterministic builder + validator for the p03 recovered boot/title flow.

The model in ``analysis/gameplay/boot_flow_recovered.json`` is recovered from
the original Windows UE 5.8 shipping build (never committed), its cooked
Blueprint/layout data, the committed p03 PE probe
(``analysis/rev/p03_exe_probe.json``), the committed b15/b18 evidence and the
pinned external p48 decompilation dossier / p02 live capture on their fleet
branches.  This tool rebuilds the JSON byte-for-byte from those sources and
validates it against ``schemas/gameplay/boot_flow_recovered.schema.json`` with
a stdlib validator (and optionally ``jsonschema`` when installed).

Usage (from the repo root):
    python -X utf8 tools/rev/p03_boot_flow_model.py --write
    python -X utf8 tools/rev/p03_boot_flow_model.py --check
    python -X utf8 tools/rev/p03_boot_flow_model.py --check --jsonschema

No original game binary, extracted media or host-specific path is read by
``--check``; only committed derived evidence is required.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_REL = "analysis/gameplay/boot_flow_recovered.json"
SCHEMA_REL = "schemas/gameplay/boot_flow_recovered.schema.json"
PROBE_REL = "analysis/rev/p03_exe_probe.json"
P48_FACTS_REL = "analysis/rev/p03_p48_facts.json"
SCHEMA_ID = "dgps4.gameplay.boot-flow-recovered/1"
TASK = "p03"
AGENT = "agent-10"
GENERATOR = "tools/rev/p03_boot_flow_model.py"
EXPECTED_PROBE_SCHEMA = "dgps4.rev.boot-flow-exe-probe.v1"
EXPECTED_PROBE_SHA256 = "bef49c69f455108d1e7e40dcca8c595c8e88c6f098eab7164a7585c61da5b17d"
EXPECTED_P48_FACTS_SCHEMA = "dgps4.rev.p48-derived-facts/1"
EXPECTED_P48_FACTS_SHA256 = "3c004b39a1a40da36df7d7a7600dc0fd2103bae7a55fa823c868f7b4b03cb0b7"
P48_FACTS_SOURCE_SHA256 = "a1b90aabd2827f5b4e2537a976d15fa184ad392c06180945d312815d8232a642"

P48_BRANCH = "agent-21/p48"
P48_COMMIT = "a12b6a99c443401282b88d4422f0a2e58792d2c3"
P02_BRANCH = "agent-6/p02"
P02_COMMIT = "cd65c4ac595ba5c4a741fbc042bd1a9d554f4f44"


class ModelError(RuntimeError):
    pass


def _load_json(rel: str):
    path = REPO_ROOT / rel
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(rel: str) -> tuple[int, str]:
    data = (REPO_ROOT / rel).read_bytes()
    return len(data), _sha256_bytes(data)


def _artifact(rel: str, role: str) -> dict:
    size, sha = _sha256_file(rel)
    return {"path": rel, "bytes": size, "sha256": sha, "role": role}


def _ev(kind: str, ref: str) -> dict:
    return {"kind": kind, "ref": ref}


def _hf(va: int) -> str:
    return f"0x{va:x}"


# ---------------------------------------------------------------------------
# Pinned external facts (not present on main; hashes verified on the branch)
# ---------------------------------------------------------------------------

EXTERNAL_REFS = [
    {
        "branch": P48_BRANCH,
        "commit": P48_COMMIT,
        "path": "analysis/rev/boot_functions.json",
        "bytes": 168669,
        "sha256": "a1b90aabd2827f5b4e2537a976d15fa184ad392c06180945d312815d8232a642",
        "role": "p48 native/Blueprint decompilation evidence: 43 functions, 18 strings, 100 assertions, Boot.umap graph, 16 WB_Title handlers, 6 b15/b18 corrections, 5 open questions",
    },
    {
        "branch": P48_BRANCH,
        "commit": P48_COMMIT,
        "path": "docs/rev/boot_dossier.md",
        "bytes": 34839,
        "sha256": "953096bc5d2621e2cea64c68f22bfc3bc62d5caa66a7b67777de862c93712e37",
        "role": "p48 boot/title decompilation dossier with pseudocode and citations",
    },
    {
        "branch": P48_BRANCH,
        "commit": P48_COMMIT,
        "path": "tools/rev/p48_boot_probe.py",
        "bytes": 74006,
        "sha256": "7658a4e4c92bbd2139ddb014935f1c7dfae41d49710e2bb7ea49541c08310868",
        "role": "p48 deterministic probe script",
    },
    {
        "branch": P48_BRANCH,
        "commit": P48_COMMIT,
        "path": "reports/tasks/p48.md",
        "bytes": 15813,
        "sha256": "c399b818c2fa27f98a4a8452c7101e1ab53fe9b433ea948b59b92585799a2596",
        "role": "p48 report",
    },
    {
        "branch": "agent-16/p40",
        "commit": "28f0cb1ea51647056b9b68edfb20375346ffce79",
        "path": "reports/tasks/p40.md",
        "bytes": 17232,
        "sha256": "ea6f8751025cff352069081f872d01c90f33c5df998eab990a3ae8657d9e1396",
        "role": "p40 corroboration: Boot.umap ShowTitle block chaining, normal startup executes LoadAsset @216, @379 OpenLevel / @1285 r.SetRes are latent/DevelopmentBuild blocks",
    },
    {
        "branch": P02_BRANCH,
        "commit": P02_COMMIT,
        "path": "analysis/rev/captures/trace.jsonl",
        "bytes": 304001,
        "sha256": "333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620",
        "role": "p02 live capture trace, 1,292 records, committed LF blob (working-tree CRLF 305,293 bytes sha256 7f344ddb89cf73524443eac1a7420bfce15f7569041bce119124f4053b302aa9; difference is exactly 1,292 CR bytes)",
    },
    {
        "branch": P02_BRANCH,
        "commit": P02_COMMIT,
        "path": "analysis/rev/captures/golden_manifest.json",
        "bytes": 57671,
        "sha256": "83376820c78163e21629d0cc1ca2f01eb91c244b9dbf2211b32901c494e5841f",
        "role": "p02 golden manifest (curated screenshots, trace segments)",
    },
    {
        "branch": P02_BRANCH,
        "commit": P02_COMMIT,
        "path": "reports/tasks/p02.md",
        "bytes": 10889,
        "sha256": "7b3cc73c4f8a519ff968ae63be5aecd125766fd3c434597b7b8166f8672e3b17",
        "role": "p02 report (launch command, WARP timings, live flow narrative)",
    },
]

P48_HELPERS = [
    {
        "id": "helper_stricmp",
        "symbol": "Case-insensitive TCHAR string compare",
        "va": "0x1411a8eb0",
        "insn_count": 36,
        "summary": "Compare two NUL-terminated UTF-16 strings; ASCII letters folded via table 0x14693a280. Returns 0 on case-insensitive equality (used for 'Menu', 'zh-CN', 'zh-SG' and token compare).",
    },
    {
        "id": "helper_startswith",
        "symbol": "FString prefix compare (StartsWith)",
        "va": "0x14117b870",
        "insn_count": 32,
        "summary": "Args (FString* this, TCHAR* prefix, int count, int mode): mode==1 -> case-insensitive N-char compare via 0x1411a9210; otherwise case-sensitive via [0x1468f2d98]; returns true when equal. Used for 'ja' (2) and 'zh-Hans' (7) prefix tests.",
    },
    {
        "id": "helper_option_extract",
        "symbol": "Query-style option extractor (0x142892fb0)",
        "va": "0x142892fb0",
        "insn_count": 184,
        "summary": "Scans an option string for '?Key=Value' entries (segment splitter 0x1428861e0 uses '?', '=' search 0x141167500, key compare via 0x1411a8eb0), returns the value for key 'From'.",
    },
    {
        "id": "helper_fname_tostring",
        "symbol": "FName -> FString (0x1413126a0)",
        "va": "0x1413126a0",
        "insn_count": 90,
        "summary": "Resolves FName (ComparisonIndex/Number) through the global name pool (0x14884db00) into an FString; called on [[UBCS_DeveloperSettings_UserSettings+0x118]+0x270] by the BootFlow gate.",
    },
    {
        "id": "helper_fstring_from_cstr",
        "symbol": "FString copy from TCHAR* (0x14115ec10)",
        "va": "0x14115ec10",
        "insn_count": 55,
        "summary": "Builds a local FString copy of a TCHAR* constant; used to materialise 'From' in the gate.",
    },
    {
        "id": "helper_devsettings_get",
        "symbol": "GetDefault<UBCS_DeveloperSettings_UserSettings>",
        "va": "0x144cec630",
        "insn_count": 42,
        "summary": "Static CDO accessor for /Script/Bacchus.BCS_DeveloperSettings_UserSettings (size 0x340); the BootFlow gate reads FName at [[CDO+0x118]+0x270] as the replay/skip token.",
    },
]

# p03-verified summary overrides for functions whose p48 summary is stale or
# ambiguous (keyed by VA; tuple is (p48 id, p48 insn_count, corrected summary)).
# settings_needs_lang 0x144dc0750 and settings_delete_lang 0x144dbd7d0 were
# re-disassembled by p03: [settings+0x68] is the saved-language FString and
# [+0x70] is its Num (length incl. NUL), not an installed-language count.
P48_SUMMARY_OVERRIDES = {
    0x144cc4200: ("bootflow_class", 42, "GetPrivateStaticClass for /Script/Bacchus.BCS_BootFlowSubsystem."),
    0x144cc4710: ("bootnotice_class", 42, "GetPrivateStaticClass for /Script/Bacchus.BCS_BootNoticeWidget; passes class ctor 0x144cc9220 (CDO float defaults), init callback 0x144ccd0b0, class size 0x380."),
    0x144cc9220: ("bootnotice_cdo_ctor", 31, "UObject CDO ctor: writes +0x338=5.0f (HoldTime), +0x33c=0.5f (FadeInEndTime), +0x340=0.5f (MinInputTime); zeroes +0x348..+0x370 (logo movie/media player refs), +0x378 dword, +0x37c word (guards)."),
    0x144ccd5a0: ("bootnotice_begin_thunk", 34, "Parses media source arg and calls impl 0x144e48530."),
    0x144ccf200: ("langselect_decided_thunk", 7, "Parses FFrame and calls impl 0x144e47a70."),
    0x144ccf220: ("bootnotice_end_thunk", 7, "Delegate target; calls 0x144e48af0 (which invokes common finish 0x144e48770 with skipped=0)."),
    0x144ccf540: ("bootflow_has_played", 9, "Returns byte [this+0x48] (boot-flow played flag) via [r8]; no separate impl body."),
    0x144cd22d0: ("bootflow_should_thunk", 34, "Parses FFrame, calls 0x144e481b0, writes bool result to [r8]."),
    0x144cd2360: ("langselect_show_thunk", 72, "Parses FFrame (widget class/object + timeout int) and calls impl 0x144e47c60."),
    0x144dbd7d0: ("settings_delete_lang_impl", 31, "Clears the saved-language FString at this+0x68 (FString reset 0x141178ab0), then removes config entries under 'SystemData' using the save-map removal helpers 0x14287c260 / 0x14287b720."),
    0x144dbdcd0: ("settings_cur_lang_impl", 53, "Resolves saved-language candidate array (0x144dbf460) and returns the active index."),
    0x144dbddb0: ("settings_default_culture_impl", 422, "Collects saved language candidates (0x144dbf460), reads config ('epiclocale='), maps Hant -> zh-Hant and es-419 aliases; returns culture FString."),
    0x144dc0750: ("settings_needs_lang_impl", 18, "0x1412842c0 returns settings object; 0x1412d38c0 reads bool 'NoLanguageSelect' (0x14793abc0): true -> return false. Otherwise compare dword [this+0x70] with 1 and return <= 1. [this+0x68] is an FString (confirmed by FString operator= 0x14115f950 at 0x144dc1987 in settings_apply_lang_entry and FString reset at 0x144dbd7d6 in settings_delete_lang_impl), so +0x70 is FString Num: <= 1 means no saved language yet."),
    0x144dc19c0: ("settings_save_lang_impl", 86, "Returns immediately if saved-language FString Num [this+0x70] > 1 (already saved). Otherwise reads UBCS_DeveloperSettings_UserSettings subobject +0x118, queries the saved-culture candidate via 0x144dbf460; if non-empty, resolves a language index with 0x144db3c30 and, when -1 < index < [inst+0x210], calls 0x144dc1920(this, entry at [inst+0x208]+index*0x30) which assigns the entry string to FString this+0x68 (0x144dc1987) and persists the language."),
    0x144dc1ef0: ("settings_set_lang_impl", 32, "Applies language index: developer settings (0x144cec630), culture mapping helper, apply-culture call (0x14297b170), in-memory update helper 0x144dc1920 (assigns saved-language FString at this+0x68 on success)."),
    0x144e47a70: ("langselect_decided_impl", 24, "Guard [+0x6c]: unbind delegate subobject at +0x60 (0x144e47b50 removes 'HandleLanguageDecided' from source+0x560 and calls virtual [+0x2c0]), release [+0x50], clear timer [+0x30] via 0x144c98020, set [+0x6c]=1, tail-call virtual [+0x2b8]."),
    0x144e47b50: ("langselect_unbind", 73, "If [this+0x60]!=0: removes 'HandleLanguageDecided' from source+0x560, calls source virtual [+0x2c0], clears [this+0x60]. (pdata lists only the 0x18-byte first chunk; body extends past it.)"),
    0x144e47c60: ("langselect_show_impl", 66, "Spawns UBCS_AsyncAction_FirstLanguageSelect (class accessor 0x144cc65a0, size 0x70), stores widget/world context at +0x40, class/arg at +0x58, timeout at +0x68, calls virtual [+0x2b0] (Activate path) and returns the async action object."),
    0x144e47d70: ("bootflow_gate", 211, "Reads option string [[ctx+0x1a8]+0x2a8/+0x2b0], extracts query option 'From' (0x142892fb0), reads FName from UBCS_DeveloperSettings_UserSettings (0x144cec630 -> [+0x118] -> [+0x270]) via FName::ToString (0x1413126a0), compares against saved FString [+0x38]/[+0x40] case-insensitively (0x1411a8eb0), then compares 'From' value with L\"Menu\": equal -> return false; else if [+0x48]==0 or token matches -> [+0x48]=1, return true; else return false."),
    0x144e481b0: ("bootflow_should_impl", 63, "Loads GEngine (global 0x1489a1348), calls 0x14304a500(GEngine, ctx, 1) (GetWorldFromContextObject), reads [world+0x228], resolves BCS_BootFlowSubsystem class (0x144cc4200), looks the subsystem up through 0x142f072e0([inst+0x100], class), then tail-jumps 0x144e47d70(subsystem, world). Returns false if any lookup is null."),
    0x144e48530: ("bootnotice_begin_impl", 225, "Guards [+0x37c] (entry latch; already 1 -> return) and sets +0x37c=1. Stores the media player arg at +0x360, reads BootNoticeAutoAdvance from +0x379, binds HandleLogoMovieEndReached (0x14793dad8) on player+0x30 (0x144c97f10), invokes this virtual +0x2c8 and the returned object's virtual +0xd40, then SkipButton (0x144e5bca0) SetSkipAvailable(true). If BootNoticeAutoAdvance is true and +0x37d==0 it unlinks the delegate, closes the player (0x143c25730), disables skip and dispatches 0x144ccc4c0(this, 1). A null player dispatches 0x144ccc4c0(this, 0) once (+0x37d)."),
    0x144e48770: ("bootnotice_finish", 85, "If guard +0x37d==0: mark +0x37d=1; unbind HandleLogoMovieEndReached from player+0x30; if dl!=0 close the player (0x143c25730); SetSkipAvailable(false) on SkipButton; dispatch 0x144ccc4c0(this, dl) (UFUNCTION dispatch by dynamic FName lookup 0x1414ca620 + vtable +0x250). Callers: 0x144e48af0 (HandleLogoMovieEndReached: dl=0, r8='End'); 0x144e48b80 (SkipButton handler: +0x37c!=0 -> dl=1, r8='Skip' @0x146962c60). r8 is never read by 0x144e48770."),
    0x144e488c0: ("bootnotice_localized_impl", 85, "Copies current culture string (0x1411fe200 -> 0x1411c7b60). If StartsWith('ja', ignore case) -> [+0x348] (JP). Else if StartsWith('zh-Hans') OR Stricmp=='zh-CN' OR Stricmp=='zh-SG' -> [+0x358] (SC). Else [+0x350] (EN). Null result falls back to [+0x350]."),
    0x144e48af0: ("bootnotice_end_impl", 3, "Lea r8=pointer to UTF-16 'End' (0x1469d5f00), zero dl, tail-jumps to common finish 0x144e48770 (dl=0 = natural end; r8 is not read by 0x144e48770)."),
    0x144e48b80: ("bootnotice_skip_handler", 6, "If +0x37c!=0, sets r8=pointer to UTF-16 'Skip' (0x146962c60), dl=1, and tail-jumps to common finish 0x144e48770; otherwise returns (r8 is not read by 0x144e48770)."),
    0x144e48c80: ("bootnotice_init", 108, "Sets +0x37a=0 and +0x360=0; reads BootNoticeAutoAdvance via 0x1412842c0/0x1412d38c0 into +0x379; calls 0x143dcf130; if SkipButton ([+0x330]) exists: binds its delegate to the skip handler 0x144e48b80 via 0x144b38a20, calls SetSkipAvailable(false) (0x144e5bca0) and 0x144e5baf0; remainder of the body wires the embedded auto-advance wait delegate (+0x328/+0x368) when +0x379==0."),
    0x144e5bca0: ("skip_set_available_impl", 173, "Updates skip button availability widget state (called with true when logo movie starts, false when the notice/logo phase finishes)."),
}

PROBE_ONLY_SUMMARIES = {
    "bootnotice_finish_helper": "Finishing UFUNCTION dispatch target (0x144ccc4c0): called by common finish 0x144e48770 and by BeginLogoMovie auto-advance/null-media paths with (widget, skipped_flag); p48 reports dynamic FName dispatch 0x1414ca620 via vtable +0x250.",
    "langselect_class": "StaticClass accessor for /Script/Bacchus.BCS_LanguageSelectWidget (class 0x144d05fa0); validated by langselect_validate_class 0x144e47750.",
    "langselect_ctor": "Constructor for BCS_LanguageSelectWidget (class size/field layout not decompiled; see p48_o5).",
    "settings_find_culture": "Helper finding a language/culture index; called from SaveCurrentLanguageIfNotSaved (0x144dc19c0) and related settings paths. Exact body not decompiled in p48.",
    "settings_get": "UserSettings getter invoked 32x across language paths (including langselect_activate/commit); exact return semantics not decompiled (p48_o5).",
    "settings_candidate_list": "Resolves the saved-language candidate list (called by GetDefaultCulture, GetCurrentLanguageIndex, SaveCurrentLanguageIfNotSaved, DeleteSavedLanguage paths).",
    "settings_apply_lang_entry": "Applies a language entry / in-memory culture update (0x144dc1920): saves config via 0x144dbc590/0x14289af20, and on success assigns the entry FString to this+0x68 via FString::operator= 0x14115f950 (0x144dc1987) and returns true; called by SetLanguageByIndex 0x144dc1ef0 and SaveCurrentLanguageIfNotSaved 0x144dc19c0.",
    "langselect_validate_class": "Validates a widget class against BCS_LanguageSelectWidget::StaticClass 0x144d05fa0.",
    "langselect_activate": "Async action Activate (virtual +0x2b0): calls settings_get 0x144dbdc30, NeedsFirstLanguageSelect 0x144dc0750, validate_class 0x144e47750, CreateWidget 0x143dc77f0, AddDelegateToMulticast 0x144c9b3c0, SetWidgetTimeout 0x143dc4f40, unbind 0x144e47b50 and complete 0x144e47a10. Timeout argument was stored at +0x68 by ShowFirstLanguageSelectIfNeeded (Boot.umap passes 10000).",
    "langselect_complete": "Completion helper: clears timer via 0x144c98020 and tail-calls virtual +0x2b8 (completion broadcast path).",
    "langselect_cleanup": "Cleanup helper: calls langselect_unbind 0x144e47b50.",
    "langselect_construct_tail": "Construct tail after BindDynamicDelegate: initializes/populates the BCS_LanguageSelectWidget language controls. Exact 15-button population and OnLanguageDecided dispatch are not covered by the b18 kismet dump (p48_o5).",
    "langselect_commit": "CommitLanguage: reads BCS_DeveloperSettings_UserSettings (0x144cec630), settings_get (0x144dbdc30) and selected index [rbx+0x5b0] (checked at 0x144e49762), then calls SetLanguageByIndex 0x144dc1ef0. Exact button event wiring is p48_o5.",
    "langselect_construct_bind": "Construct prologue: BindDynamicDelegate then tail-jump to langselect_construct_tail 0x144e493d0.",
}

# ---------------------------------------------------------------------------
# Committed derived evidence loaders
# ---------------------------------------------------------------------------

EXE = {
    "file_name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    "bytes": 151393064,
    "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
    "image_base": "0x140000000",
    "entry_rva": "0x67cb628",
    "pe_machine": "x86-64",
}


def _load_json_checked(rel: str, expected_sha: str, expected_schema: str):
    path = REPO_ROOT / rel
    raw = path.read_bytes()
    actual = _sha256_bytes(raw)
    if actual != expected_sha:
        raise ModelError(
            f"{rel}: sha256 {actual} does not match pinned {expected_sha}; update tool + report deliberately"
        )
    try:
        doc = json.loads(raw.decode("utf-8"))
    except Exception as exc:  # pragma: no cover - defensive
        raise ModelError(f"{rel}: invalid JSON: {exc}") from exc
    if doc.get("schema") != expected_schema:
        raise ModelError(f"{rel}: schema {doc.get('schema')!r} != {expected_schema!r}")
    return doc


def load_probe() -> dict:
    doc = _load_json_checked(PROBE_REL, EXPECTED_PROBE_SHA256, EXPECTED_PROBE_SCHEMA)
    if doc["exe"]["sha256"] != EXE["sha256"] or doc["exe"]["size"] != EXE["bytes"]:
        raise ModelError(f"{PROBE_REL}: exe identity mismatch")
    return doc


def load_p48() -> dict:
    doc = _load_json_checked(P48_FACTS_REL, EXPECTED_P48_FACTS_SHA256, EXPECTED_P48_FACTS_SCHEMA)
    src = doc["source"]
    if src["sha256"] != P48_FACTS_SOURCE_SHA256 or src["bytes"] != 168669:
        raise ModelError(f"{P48_FACTS_REL}: p48 source blob identity mismatch")
    if len(doc["functions"]) != 43 or len(doc["wb_title_handlers"]) != 16:
        raise ModelError(f"{P48_FACTS_REL}: unexpected fact counts")
    return doc


# ---------------------------------------------------------------------------
# Evidence constructors
# ---------------------------------------------------------------------------

def E_function(fid: str) -> dict:
    return {"kind": "exe_function", "ref": fid}


def E_inst(va: str, note: str | None = None) -> dict:
    d = {"kind": "exe_instruction", "ref": va}
    if note:
        d["note"] = note
    return d


def E_string(sid: str) -> dict:
    return {"kind": "exe_string", "ref": sid}


def E_string_va(va: str, note: str) -> dict:
    return {"kind": "exe_string_va", "ref": va, "note": note}


def E_pseudo(ref: str) -> dict:
    return {"kind": "pseudocode", "ref": ref}


def E_bytecode(ref: str, note: str | None = None) -> dict:
    d = {"kind": "bytecode", "ref": ref}
    if note:
        d["note"] = note
    return d


def E_layout(rel: str, selector: str) -> dict:
    return {"kind": "layout", "ref": f"{rel}#{selector}"}


def E_config(selector: str) -> dict:
    return {"kind": "config", "ref": f"data/config/boot_config.json#{selector}"}


def E_script(asset: str) -> dict:
    return {"kind": "event_script", "ref": f"analysis/gameplay/event_scripts_decoded.json#{asset}"}


def E_text(table: str, key: str) -> dict:
    return {"kind": "localized_text", "ref": f"{table}#{key}"}


def E_trace(ref: str) -> dict:
    return {"kind": "trace", "ref": ref}


def E_p48(selector: str) -> dict:
    return {"kind": "p48", "ref": selector}


def E_b18(selector: str) -> dict:
    return {"kind": "b18_evidence", "ref": selector}


def E_report(selector: str) -> dict:
    return {"kind": "report", "ref": selector}


def E_boot_sequence(selector: str) -> dict:
    return {"kind": "boot_sequence", "ref": f"analysis/gameplay/boot_sequence.json#{selector}"}


LAYOUT_PATHS = {
    "WB_Boot": "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json",
    "WB_LanguageSelect": "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_LanguageSelect.json",
    "WB_Title": "analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json",
    "WB_Title_Logo": "analysis/ui/layouts/widgets/Bacchus/Art/UI/Logo/WB_Title_Logo.json",
}
TEXT_TABLES = {
    "UI": "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json",
    "System": "analysis/gameplay/extracted/text/DA_LocalizeTextData_System.json",
}

# p02 live capture events pinned from origin/agent-6/p02 committed blobs.
P02_EVENTS = [
    {
        "order": 1,
        "tag": "probe_01",
        "file": "shots/001_probe_01.png",
        "description": "Initial frame right after launch: pure black (WARP startup)",
        "trace_seq": 8,
        "t_ms": 32399,
        "width": 960,
        "height": 540,
        "bytes": 1586,
        "sha256": "3a693f9f9c1c0e9b7f64c92339813a291b629eddc90b3a2293e5b480cb90b66d",
    },
    {
        "order": 2,
        "tag": "probe_02",
        "file": "shots/002_probe_02.png",
        "description": "Language select on first launch (15 language buttons, Confirm)",
        "trace_seq": 16,
        "t_ms": 96823,
        "width": 960,
        "height": 540,
        "bytes": 58166,
        "sha256": "23833fcbd8a16056945f14e179a9b50eca13966b1aac9d2d3ad98c76935ece95",
    },
    {
        "order": 3,
        "tag": "after_lang_confirm",
        "file": "shots/003_after_lang_confirm.png",
        "description": "Boot logo video frame 1: Alliance Arts splash with in-frame Skip button (after ENTER x2 at +136.5 s / +138.7 s)",
        "trace_seq": 28,
        "t_ms": 143010,
        "width": 960,
        "height": 540,
        "bytes": 69415,
        "sha256": "ea52462c0a40bc2035f54f824504d711d10b2537f4c2a5f77721c06b518a6829",
    },
    {
        "order": 4,
        "tag": "after_splash_wait",
        "file": "shots/004_after_splash_wait.png",
        "description": "Boot logo video frame 2: A Request from Hell's Bar (liver artwork) with Skip button",
        "trace_seq": 35,
        "t_ms": 183758,
        "width": 960,
        "height": 540,
        "bytes": 700732,
        "sha256": "79906079505a024c32189c213ee229bca459fce858b838139b405f9df9863e4f",
    },
    {
        "order": 5,
        "tag": "after_splash_wait2",
        "file": "shots/005_after_splash_wait2.png",
        "description": "Boot logo video frame 3: Drunken Goddess Reflux title logo with Skip button",
        "trace_seq": 42,
        "t_ms": 190364,
        "width": 960,
        "height": 540,
        "bytes": 478457,
        "sha256": "805c463e7cdf22873c97f212be98fcc24fcc82dacb1ee589e986525158a8a0b6",
    },
    {
        "order": 6,
        "tag": "video_05",
        "file": "shots/006_video_05.png",
        "description": "Title screen main menu (Ver.1.0.2): New Game, Continue (disabled), Settings, Quit Game, Delete Save Data (disabled)",
        "trace_seq": 49,
        "t_ms": 240554,
        "width": 960,
        "height": 540,
        "bytes": 543313,
        "sha256": "7ceabb62d2ee56e62214db62eff50d7515ddabbdb45e85004c5c4d9d63f53dd3",
    },
]

# Extra p03 open items (beyond the 5 p48 open questions).
P03_OPEN_ITEMS = [
    {
        "id": "p03_o1_title_dialog_returns",
        "question": "Return/dismiss transitions after title sub-dialogs: closing or timing out WB_Setting_Menu (OpenSettingMenu + CS_Title_Settings), WB_Credits (OpenCreditsDialog), WB_DifficultySelect (OpenDifficultySelect), WB_Setting_Confirm (OpenConfirmDialog) and WB_ChoiseSimple (OpenChoiceDialog) are not present in the p48 WB_Title handler summary. The Open*Dialog calls pass literal 120 (timeout unit unconfirmed).",
        "next_probe": "Dump kismet for WB_Setting_Menu, WB_Credits, WB_Setting_Confirm, WB_DifficultySelect, WB_ChoiseSimple and WB_Common_Frame; lift their close/cancel callbacks and UINav widget timeout binding (Open*Dialog caller 0x143... helpers) and check whether the 120 literal is seconds or frames.",
        "impact": "Sub-dialog states are modelled as modal reachable states; their return-to-title edges are intentionally omitted rather than invented.",
        "confidence": "open",
    },
    {
        "id": "p03_o2_engine_platform_splash_visual",
        "question": "The Windows engine platform splash (boot_sequence.md cites FPlatformSplash::Show label at file offset 0x75534b0, CVar WindowsApplication.ShowSplash and -nosplash switch) is separate from WB_Boot. p02 launched with -nosplash, so its visual appearance and interaction with the first map load are unobserved; p03 did not disassemble the FPlatformSplash implementation.",
        "next_probe": "Launch the shipping exe without -nosplash in the interactive WARP session and capture the first frames between process start and boot map load; locate the FPlatformSplash::Show implementation via p01 index and confirm whether it reads any project splash asset.",
        "impact": "engine_preinit state records only the documented engine ordering and the -nosplash observation; no visual timing is claimed.",
        "confidence": "open",
    },
    {
        "id": "p03_o3_window_title_override",
        "question": "p02 trace record seq 4 at t_ms 1410 reports window_found title 'PUKEY GODDESS SHOT TRICK  ' (UnrealWindow), while reports/tasks/p02.md describes the live window title as 'Drunken Goddess Reflux'. Exe strings BacchusBootWindowTitle 0x7554af0, BacchusBoot 0x7554b20, LastWindowTitle 0x7554a70/0x7939c68, SYS_WINDOW_TITLE_010 0x7939be0 (UTF-16 localisation key) and SystemData 0x7939c88 exist, but the override/restore code path is unproven (b18 u6).",
        "next_probe": "Xref 0x7554af0 / 0x7554b20 / 0x7939be0 and decompile the window-title override/restore helpers; log GetWindowText across a live run through language select and title to see if the title changes from the project title to the localized SYS_WINDOW_TITLE_010 string.",
        "impact": "Window title is recorded as two conflicting observations; no override/restore rule is asserted.",
        "confidence": "open",
    },
    {
        "id": "p03_o4_user_settings_defaults",
        "question": "Default values of the UBCS_DeveloperSettings_UserSettings config keys read by boot code (NoLanguageSelect at 0x14793abc0, BootNoticeAutoAdvance at 0x14793db58 and the FName token at [[CDO+0x118]+0x270]) are not proven from the exe/ini; data/config/boot_config.json notice_auto_advance=true is a prior host projection, not a recovered CDO value.",
        "next_probe": "Locate UBCS_DeveloperSettings_UserSettings CDO/ini defaults (properties under [/Script/Bacchus.BCS_DeveloperSettings_UserSettings] in shipped ini / cooked config) and xref the FName token property name; record the default for each key.",
        "impact": "Model records the code branches; simulator requires explicit initial values for these settings instead of assuming defaults.",
        "confidence": "open",
    },
]

# ---------------------------------------------------------------------------
# Data-asset extractors (read committed layout/script/text/config evidence)
# ---------------------------------------------------------------------------

def _compact_default_value(value):
    if isinstance(value, dict):
        if "table" in value and "key" in value:
            return {"table": value.get("table"), "key": value.get("key")}
        if "name" in value and "class" in value:
            return {"name": value.get("name"), "class": value.get("class")}
        if not value:
            return {}
        return value
    return value


def _layout_summary(rel: str) -> dict:
    d = _load_json(rel)
    defaults = d.get("widget_blueprint", {}).get("defaults", {})
    compact_defaults = {k: _compact_default_value(v) for k, v in sorted(defaults.items())}
    anims = []
    for a in d.get("animations", []):
        anims.append(
            {
                "name": a.get("name"),
                "export_index": a.get("export_index"),
                "display_label": a.get("display_label"),
                "playback_range": a.get("playback_range"),
                "display_rate": a.get("display_rate"),
                "binding_widgets": [b.get("widget_name") for b in a.get("animation_bindings", [])],
            }
        )
    return {
        "package": d.get("package"),
        "file": d.get("file"),
        "asset_name": d.get("asset_name"),
        "counts": d.get("counts"),
        "class_hierarchy": d.get("class_hierarchy"),
        "root_widget": d.get("root_widget"),
        "screens": d.get("screens"),
        "widgets": [{"path": w.get("path"), "class": w.get("class")} for w in d.get("widgets", [])],
        "text_keys": [t.get("key") for t in d.get("texts", [])],
        "animations": anims,
        "asset_refs": [
            {"name": r.get("name"), "class": r.get("class"), "path": r.get("path")}
            for r in d.get("asset_refs", [])
        ],
        "defaults": compact_defaults,
        "unresolved_refs": d.get("unresolved_refs"),
        "issues": d.get("issues"),
    }


def _compact_prop_value(value):
    if isinstance(value, dict):
        if value.get("history_type") == "StringTableEntry" or "key" in value and "table_id" in value:
            return {"table": value.get("table_id") or value.get("table"), "key": value.get("key")}
        if "instanced_struct" in value:
            props = value["instanced_struct"].get("properties", {})
            return {"instanced_struct": props}
        if "package_index" in value and "name" in value:
            return {"ref": value.get("name")}
        if "Candidates" in value:
            return [c.get("name") for c in value.get("Candidates", [])]
        return {k: _compact_prop_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_compact_prop_value(v) for v in value]
    return value


def _event_script_summary(asset_path_suffix: str) -> dict:
    d = _load_json("analysis/gameplay/event_scripts_decoded.json")
    matches = [a for a in d["assets"] if a["asset_path"].endswith("/" + asset_path_suffix)]
    if len(matches) != 1:
        raise ModelError(f"event script {asset_path_suffix}: expected 1 match, got {len(matches)}")
    a = matches[0]
    # package_index inside decoded property references is a 1-based index into
    # the asset's exports list (verified on CS_Title_NewGame: root Commands
    # package_index 2 -> exports[1] Comment, 1 -> exports[0] Dialogue).
    by_pkg = {i + 1: e for i, e in enumerate(a["exports"])}

    def brief(ex: dict, depth: int = 0) -> dict:
        props = {}
        for p in ex.get("properties", []):
            props[p["name"]] = resolve(p.get("value"), depth + 1)
        return {
            "export_index": ex.get("export_index"),
            "name": ex.get("name"),
            "class_name": ex.get("class_name"),
            "properties": props,
        }

    def resolve(value, depth: int = 0):
        if depth > 10:
            return {"depth_limit": True}
        if isinstance(value, dict):
            if "package_index" in value and "name" in value:
                ex = by_pkg.get(value.get("package_index"))
                if ex is None:
                    return {"unresolved_ref": value.get("name"), "package_index": value.get("package_index")}
                return brief(ex, depth + 1)
            if value.get("history_type") == "StringTableEntry" or ("key" in value and "table_id" in value):
                return {"table": value.get("table_id") or value.get("table"), "key": value.get("key")}
            if "instanced_struct" in value:
                return {"instanced_struct": resolve(value["instanced_struct"].get("properties", {}), depth + 1)}
            return {k: resolve(v, depth + 1) for k, v in value.items()}
        if isinstance(value, list):
            return [resolve(v, depth + 1) for v in value]
        return value

    root = next(e for e in a["exports"] if e["export_index"] == a["root_export_index"])
    root_cmd_refs = []
    for p in root.get("properties", []):
        if p.get("name") == "Commands":
            root_cmd_refs = p.get("value", [])
    commands = [resolve(ref) for ref in root_cmd_refs]
    order_exports = []
    for pos in a.get("execution_order_export_indices", []):
        if 0 <= pos < len(a["exports"]):
            order_exports.append(brief(a["exports"][pos]))
    return {
        "asset_path": a["asset_path"],
        "event_script_relative_path": a["event_script_relative_path"],
        "event_script_category": a["event_script_category"],
        "root_export_index": a["root_export_index"],
        "root_command_refs": root_cmd_refs,
        "execution_order_names": a["execution_order_names"],
        "execution_order_exports": order_exports,
        "commands": commands,
        "source": "analysis/gameplay/event_scripts_decoded.json",
    }


def _text_keys_summary(table: str, keys: list[str]) -> list[dict]:
    d = _load_json(TEXT_TABLES[table])
    by_key = {e["key"]: e for e in d["entries"]}
    out = []
    for key in keys:
        e = by_key.get(key)
        if e is None:
            out.append({"key": key, "present": False})
            continue
        texts = e.get("texts", {})
        out.append(
            {
                "key": key,
                "present": True,
                "en": texts.get("en"),
                "ja": texts.get("ja"),
                "languages_present": len(texts),
            }
        )
    return out


def _boot_config_summary() -> dict:
    d = _load_json("data/config/boot_config.json")
    keep = [
        "maps",
        "maps_status",
        "default_language",
        "default_language_status",
        "languages",
        "logo_variant_rules",
        "logo_variant_for_language",
        "notice_timeline",
        "notice_text",
        "notice_auto_advance",
        "timing_seconds",
        "timing_status",
        "switches",
        "window_title",
        "save_system_class",
        "show_splash",
        "splash_skippable",
    ]
    out = {k: d.get(k) for k in keep}
    out["note"] = (
        "Prior b15/b18 projection compiled into data/config/boot_config.json. Its timing_seconds 0.25/0.75/0.1/0.05 "
        "and timeout_seconds 5.0 are host synthetic values (timing_status), NOT recovered exe defaults; recovered "
        "BCS_BootNoticeWidget CDO values are in timers (5.0/0.5/0.5) and WB_Boot Start_INST is 0.5/4.5/0.5 s."
    )
    out["questions"] = [
        {
            "id": q.get("id"),
            "status": q.get("status"),
            "summary": q.get("summary"),
            "remaining": q.get("remaining"),
        }
        for q in _load_json("analysis/gameplay/boot_b18_evidence.json").get("questions", [])
    ]
    return out


def _repo_evidence_artifacts() -> list[dict]:
    rels = [
        ("analysis/rev/p03_exe_probe.json", "p03 deterministic PE probe output (41 functions, 21 strings, 5 immediate checks, 211 call sites, 36 lea refs)"),
        ("analysis/rev/p03_p48_facts.json", "compact derived p48 facts with pinned source hash/commit"),
        ("tools/rev/p03_boot_flow_probe.py", "p03 deterministic PE probe script (pefile+capstone)"),
        ("analysis/gameplay/boot_b18_evidence.json", "b18 evidence + u1..u7 questions"),
        ("analysis/gameplay/boot_b18_state_probe.json", "b18 reflected-property mappings + kismet summaries"),
        ("data/config/boot_config.json", "prior host boot config projection (corrected where noted)"),
        ("schemas/config/boot_config.schema.json", "boot_config schema"),
        ("analysis/gameplay/boot_sequence.json", "b15 engine pre-init / boot sequence evidence"),
        ("analysis/gameplay/event_scripts_decoded.json", "decoded CS_Title_* EventScripts"),
        (TEXT_TABLES["UI"], "DA_LocalizeTextData_UI extracted texts"),
        (TEXT_TABLES["System"], "DA_LocalizeTextData_System extracted texts"),
        (LAYOUT_PATHS["WB_Boot"], "WB_Boot UMG layout"),
        (LAYOUT_PATHS["WB_LanguageSelect"], "WB_LanguageSelect UMG layout"),
        (LAYOUT_PATHS["WB_Title"], "WB_Title UMG layout"),
        (LAYOUT_PATHS["WB_Title_Logo"], "WB_Title_Logo UMG layout"),
        ("docs/gameplay/boot_sequence.md", "b15 doc containing legacy claims corrected by legacy_corrections"),
        ("docs/gameplay/boot_state_machine.md", "b18 doc containing legacy claims corrected by legacy_corrections"),
    ]
    return [_artifact(rel, role) for rel, role in rels]


# ---------------------------------------------------------------------------
# Native functions + strings
# ---------------------------------------------------------------------------

def build_native_functions(probe: dict, p48: dict) -> list[dict]:
    p48_by_va = {int(f["va"], 16): f for f in p48["functions"]}
    probe_vas = set()
    out = []
    for f in probe["functions"]:
        va = int(f["va"], 16)
        probe_vas.add(va)
        g = p48_by_va.get(va)
        fid = f["id"]
        override = P48_SUMMARY_OVERRIDES.get(va)
        if override and g:
            summary = override[2]
        elif g:
            summary = g["summary"]
        else:
            summary = PROBE_ONLY_SUMMARIES.get(fid)
        if not summary:
            raise ModelError(f"probe function {fid} ({f['va']}) has no summary")
        out.append(
            {
                "id": fid,
                "probe_id": fid,
                "p48_id": g["id"] if g else None,
                "va": f["va"],
                "symbol": f["symbol"],
                "size": f["size"],
                "insn_count": g["insn_count"] if g else None,
                "p48_name": g["name"] if g else None,
                "p48_class": g.get("class") if g else None,
                "probe_code_sha256": f.get("code_sha256"),
                "pdata_entry": f.get("pdata_entry"),
                "source": "p03_probe+p48" if g else "p03_probe_only",
                "summary": summary,
            }
        )
    for g in p48["functions"]:
        va = int(g["va"], 16)
        if va in probe_vas:
            continue
        fid = "p48_" + g["id"]
        if g["id"] == "langselect_class":
            fid = "p48_async_langselect_class"
        out.append(
            {
                "id": fid,
                "probe_id": None,
                "p48_id": g["id"],
                "va": g["va"],
                "symbol": g["name"],
                "size": None,
                "insn_count": g["insn_count"],
                "p48_name": g["name"],
                "p48_class": g.get("class"),
                "p48_entry32_sha256": g.get("entry32_sha256"),
                "source": "p48_only",
                "summary": g["summary"],
            }
        )
    ids = [f["id"] for f in out]
    if len(ids) != len(set(ids)):
        raise ModelError("duplicate native function ids")
    return out


def build_strings(probe: dict, p48: dict) -> list[dict]:
    out = []
    seen = set()
    for s in probe["strings"]:
        key = (int(s["va"], 16), s["text"])
        seen.add(key)
        out.append(
            {
                "id": s["id"],
                "va": s["va"],
                "encoding": s["encoding"],
                "text": s["text"],
                "source": "p03_probe",
                "role": None,
            }
        )
    for idx, s in enumerate(p48["strings"], 1):
        key = (int(s["va"], 16), s["value"])
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "id": f"p48_s{idx:02d}",
                "va": s["va"],
                "encoding": s["encoding"],
                "text": s["value"],
                "source": "p48",
                "role": s["role"],
            }
        )
    return out


# <<<SECTION_A2>>>
# ---------------------------------------------------------------------------
# States
# ---------------------------------------------------------------------------

P02_TRACE_REF = "origin/agent-6/p02 analysis/rev/captures/trace.jsonl (304,001 bytes, sha256 333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620)"


def build_states() -> list[dict]:
    WB_BOOT = LAYOUT_PATHS["WB_Boot"]
    WB_TITLE = LAYOUT_PATHS["WB_Title"]
    WB_LANG = LAYOUT_PATHS["WB_LanguageSelect"]
    WB_LOGO = LAYOUT_PATHS["WB_Title_Logo"]
    return [
        {
            "id": "engine_preinit",
            "name": "Engine pre-init and separate Windows platform splash",
            "phase": "engine",
            "owner": "FEngineLoop::PreInitPreStartupScreen / FPlatformSplash::Show",
            "confidence": "inferred",
            "summary": "Engine boot order recorded by b15/boot_sequence (launch, configs, RHI, FPlatformSplash::Show, Slate, MoviePlayer, PostInitRHI, fonts, first PreLoadScreen) precedes the first map. The Windows platform splash is separate from WB_Boot; p02 launched with -nosplash and p03 did not disassemble FPlatformSplash.",
            "entry_evidence": [
                E_string_va("0x75534b0", "FPlatformSplash::Show label in .rdata (boot_sequence.json; not disassembled by p03)"),
                E_string_va("0x69e8698", "-NOSPLASH switch string (boot_sequence.json)"),
                E_boot_sequence("sequence[2] engine_preinit"),
                E_boot_sequence("exe_string_evidence group engine_loop_preinit"),
                E_config("show_splash"),
                E_config("switches.skip_splash"),
                E_trace("p02 trace seq 1 session_start game_args '-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash'"),
                E_report("analysis/gameplay/boot_sequence.md#engine-preinit"),
            ],
            "data_fields": [
                "show_splash (prior host projection; p02 used -nosplash)",
                "switches.skip_splash",
                "window_title.exe_string_offsets (BacchusBootWindowTitle/BacchusBoot/LastWindowTitle/SYS_WINDOW_TITLE_010)",
            ],
            "guards": [],
            "timers": [],
            "exits": ["t_engine_to_boot_map"],
            "open_items": ["p03_o2_engine_platform_splash_visual", "p03_o3_window_title_override"],
        },
        {
            "id": "boot_beginplay",
            "name": "Boot map BeginPlay and ShouldPlayBootFlow gate",
            "phase": "boot",
            "owner": "/Game/Bacchus/Maps/Boot.Boot ExecuteUbergraph_Boot @1229 + BCS_BootFlowSubsystem::ShouldPlayBootFlow",
            "confidence": "confirmed",
            "summary": "Boot.umap ReceiveBeginPlay runs ExecuteUbergraph_Boot(1229) and calls ShouldPlayBootFlow(self). The gate resolves world->BCS_BootFlowSubsystem, extracts the From option from the world startup option string, returns false for From=Menu, otherwise sets [subsys+0x48]=1 and returns true if [+0x48] was 0 or the saved token FString matches the developer-settings FName token; otherwise returns false. No save-file I/O occurs here.",
            "entry_evidence": [
                E_bytecode("Boot.umap ReceiveBeginPlay -> ExecuteUbergraph_Boot(1229); ShouldPlayBootFlow call @1229; branch @1250 (!ret -> @1269, true -> @575)"),
                E_function("bootflow_should_thunk"),
                E_function("bootflow_should_impl"),
                E_function("bootflow_gate"),
                E_function("bootflow_has_played_thunk"),
                E_string("name_from_utf16"),
                E_string("name_menu_utf16"),
                E_pseudo("0x144e481b0: world=GetWorldFromContextObject(GEngine,ctx,1); subsys=FindSubsystem([world+0x100], BCS_BootFlowSubsystem::StaticClass 0x144cc4200); null -> false; tail 0x144e47d70(subsys, world)"),
                E_pseudo("0x144e47d70: From=ExtractOption([[ctx+0x1a8]+0x2a8], 'From'); if stricmp(From,'Menu')==0 -> false; token=FName::ToString([[GetDefault<UserSettings>+0x118]+0x270]); if byte[subsys+0x48]==0 || stricmp(saved FString [+0x38]/[+0x40], token)==0 -> byte[+0x48]=1, return true; else return false"),
                E_p48("boot_umap_graph.nodes[0]"),
                E_p48("functions[bootflow_gate]"),
                E_config("maps.boot_map"),
                E_trace("p02 trace seq 8 t_ms 32399 black frame (first launch before boot widgets)"),
                E_report("analysis/gameplay/boot_sequence.md#boot-map"),
            ],
            "data_fields": [
                "world option string at [[ctx+0x1a8]+0x2a8], length +0x2b0",
                "query-style key 'From' (0x142892fb0 option extractor)",
                "From=Menu (0x14793dac8) -> false (case-insensitive)",
                "subsystem token FString at +0x38/+0x40",
                "UBCS_DeveloperSettings_UserSettings CDO (0x144cec630), subobject +0x118, FName +0x270",
                "runtime flag byte [subsys+0x48] (HasPlayedBootFlow returns it)",
            ],
            "guards": [
                "g_should_play_boot_flow",
                "g_boot_flow_from_menu",
                "g_boot_flow_token_match",
                "g_boot_flow_first_play",
                "g_has_played_boot_flow_flag",
            ],
            "timers": [],
            "exits": ["t_boot_begin_gate_true", "t_boot_begin_gate_false"],
            "open_items": ["p48_o1"],
        },
        {
            "id": "language_select",
            "name": "First-language selection async action and WB_LanguageSelect",
            "phase": "boot",
            "owner": "UBCS_AsyncAction_FirstLanguageSelect (class 0x144cc65a0) + WB_LanguageSelect_C (BCS_LanguageSelectWidget)",
            "confidence": "confirmed",
            "summary": "When the Boot.umap gate is true, Boot calls ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000), binds OnFinished -> Start Boot Flow, and calls Activate. The async action checks NeedsFirstLanguageSelect (NoLanguageSelect config false and saved-language FString at [settings+0x68] empty: Num [settings+0x70] <= 1); if false it completes immediately. Otherwise it validates the widget class, creates WB_LanguageSelect_C, binds the decision delegate, sets the 10,000 ms timeout and waits. Confirm commits SetLanguageByIndex([widget+0x5b0]). WB_LanguageSelect's own bytecode is absent from the p48 kismet dump (p48_o5).",
            "entry_evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @575 ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000); bind OnFinished -> @560; @713 Activate(); OnFinished -> @560 -> @939 Start Boot Flow"),
                E_function("langselect_show_thunk"),
                E_function("langselect_show_impl"),
                E_function("langselect_activate"),
                E_function("langselect_validate_class"),
                E_function("langselect_decided_thunk"),
                E_function("langselect_decided_impl"),
                E_function("langselect_complete"),
                E_function("langselect_unbind"),
                E_function("langselect_cleanup"),
                E_function("langselect_commit"),
                E_function("langselect_construct_bind"),
                E_function("langselect_construct_tail"),
                E_function("langselect_ctor"),
                E_function("p48_async_langselect_class"),
                E_function("settings_needs_lang"),
                E_function("p48_settings_needs_lang_thunk"),
                E_function("settings_set_lang"),
                E_function("settings_get"),
                E_string("class_langselect_utf16"),
                E_string("fname_handle_lang_decided"),
                E_string("name_on_lang_decided"),
                E_string("name_decide_button"),
                E_string("fname_set_lang_index"),
                E_inst("0x144dc0779", "cmp [rbx+0x70],1; setle al"),
                E_inst("0x144e49762", "mov ecx,[rbx+0x5b0] (selected language index)"),
                E_layout(WB_LANG, "counts"),
                E_layout(WB_LANG, "widgets"),
                E_text("UI", "SYS_05BTN_SET_051"),
                E_trace("p02 trace seq 16 t_ms 96823 screenshot 002_probe_02.png sha256 23833fcbd8a16056945f14e179a9b50eca13966b1aac9d2d3ad98c76935ece95 (15 language buttons + Confirm)"),
                E_trace("p02 trace seq 20 t_ms 136524 ENTER; seq 24 t_ms 138695 ENTER; seq 28 t_ms 143010 screenshot 003_after_lang_confirm.png"),
                E_p48("open_questions[p48_o5]"),
            ],
            "data_fields": [
                "async object size 0x70: +0x40 widget/world context, +0x58 widget class/arg, +0x60 decision delegate, +0x68 timeout ms, +0x6c decided guard, +0x30 timer",
                "NeedsFirstLanguageSelect: NoLanguageSelect config key 0x14793abc0 true -> false; else saved-language FString [settings+0x68] Num [+0x70] <= 1 (no saved language yet)",
                "saved-language FString assignment at 0x144dc1987 (settings_apply_lang_entry: lea rcx,[rsi+0x68]; call 0x14115f950 FString::operator=); delete clears +0x68 via 0x141178ab0 at 0x144dbd7d6",
                "settings_save_lang 0x144dc19c0 returns early when [+0x70] > 1 (already saved)",
                "SetWidgetTimeout 0x143dc4f40; HandleLanguageDecided clears timer via 0x144c98020",
                "selected index [rbx+0x5b0] -> settings_set_lang 0x144dc1ef0",
                "WB_LanguageSelect layout: class hierarchy WB_LanguageSelect_C/BCS_LanguageSelectWidget/BCS_MenuRootWidget/UINavWidget/UserWidget; 7 widgets; 1 text SYS_05BTN_SET_051 (Confirm); defaults LanguageButtonClass=WB_Setting_ChoiceButtonLang_C, FamMediaPlayer=MP_Boot_Fam, FamMediaSource=T_FAM_STANDBY_A_TYPEC_07",
                "15 language display keys SYS_05BTN_LNG_000..140 (boot_config)",
            ],
            "guards": ["g_needs_first_language_select", "g_no_language_select_config", "g_langselect_decided_guard"],
            "timers": ["timer_language_select_timeout"],
            "exits": ["t_lang_bypass_immediate", "t_lang_decided", "t_lang_timeout"],
            "open_items": ["p48_o4", "p48_o5", "p03_o4_user_settings_defaults"],
        },
        {
            "id": "boot_notice_logo",
            "name": "WB_Boot notice + Fam transition + localized logo movie",
            "phase": "boot",
            "owner": "WB_Boot_C : BCS_BootNoticeWidget",
            "confidence": "confirmed",
            "summary": "Start Boot Flow disables actor tick, enables mouse cursor, creates WB_Boot_C, binds OnFinishFadeOut -> Show Title, adds it with ZOrder 10000 and calls RequestStart. WB_Boot opens/closes the Fam media player, plays Start_INST (0.5 s fade-in, 4.5 s hold, 0.5 s fade-out) and starts the localized logo movie via BeginLogoMovie. BCS_BootNoticeWidget binds HandleLogoMovieEndReached, enables Skip, and finishes once (natural End or Skip) -> OnLogoMovieFinished -> OnFinishFadeOut.",
            "entry_evidence": [
                E_bytecode("Boot.umap @1355 SetActorTickEnabled(false); GetPlayerController(0)->bShowMouseCursor=true; Create(WB_Boot_C); bind OnFinishFadeOut -> Show Title @1512-1535; AddToPlayerScreen(10000); @484 IsValid(WB_Boot) -> @523 RequestStart()"),
                E_bytecode("WB_Boot ExecuteUbergraph_Boot @787 RequestStart loop IsPlaying(FamMediaPlayer) -> true NewPlayAnimationProxyObject(Start) @627 Finished->@73; false OpenSource(T_FAM_STANDBY_A_TYPEC_07) -> @627; @73 FamMediaPlayer.Close(); @120 OpenSourceLatent(GetLocalizedLogoMovie(), Tracks {0,-1,-1,-1,-1,-1,0}, TrackSelection=1, SeekTimeType=1, PlayOnOpen=0, Loop=0); PreConstruct @15 SetVisibility(AA_logo,3), BeginLogoMovie(MediaPlayer); OnLogoMovieFinished @904 -> @607 OnFinishFadeOut"),
                E_function("bootnotice_cdo_ctor"),
                E_function("bootnotice_static_class"),
                E_function("p48_bootnotice_class_init"),
                E_function("bootnotice_init"),
                E_function("p48_bootnotice_localized_thunk"),
                E_function("bootnotice_localized_movie"),
                E_function("bootnotice_begin_thunk"),
                E_function("bootnotice_begin_impl"),
                E_function("bootnotice_end_thunk"),
                E_function("bootnotice_end_impl"),
                E_function("bootnotice_skip_handler"),
                E_function("bootnotice_common_finish"),
                E_function("bootnotice_finish_helper"),
                E_function("skip_set_available"),
                E_function("p48_skip_set_available_thunk"),
                E_function("p48_helper_stricmp"),
                E_function("p48_helper_startswith"),
                E_inst("0x144cc9244", "mov dword ptr [rbx+0x338], 0x40a00000 (HoldTime 5.0f)"),
                E_inst("0x144cc92b1", "mov dword ptr [rbx+0x33c], 0x3f000000 (FadeInEndTime 0.5f)"),
                E_inst("0x144cc92bb", "mov dword ptr [rbx+0x340], 0x3f000000 (MinInputTime 0.5f)"),
                E_string("lang_ja_utf16"),
                E_string("lang_zh_hans_utf16"),
                E_string("lang_zh_cn_utf16"),
                E_string("lang_zh_sg_utf16"),
                E_string("name_boot_notice_autoadvance_utf16"),
                E_string("fname_handle_logo_movie_end"),
                E_string_va("0x1469d5f00", "UTF-16 'End' (HandleLogoMovieEndReached)"),
                E_string_va("0x146962c60", "UTF-16 'Skip' (skip handler)"),
                E_pseudo("0x144e48530 BeginLogoMovie: if [+0x37c]!=0 return; [+0x37c]=1; store player +0x360; read BootNoticeAutoAdvance -> +0x379; bind HandleLogoMovieEndReached on player+0x30; virtual +0x2c8; [ret+0xd40]; SkipButton.SetSkipAvailable(true); if auto && [+0x37d]==0: unlink, close player 0x143c25730, skip false, dispatch 0x144ccc4c0(this,1)"),
                E_pseudo("0x144e48770 common finish: if [+0x37d]==0 { [+0x37d]=1; unbind HandleLogoMovieEndReached; if dl!=0 close player 0x143c25730; SkipButton.SetSkipAvailable(false); dispatch 0x144ccc4c0(this, dl) }"),
                E_pseudo("0x144e488c0 GetLocalizedLogoMovie: culture=CurrentCulture; if StartsWith('ja', ignore case) -> [+0x348] JP; else if StartsWith('zh-Hans') || stricmp('zh-CN') || stricmp('zh-SG') -> [+0x358] SC; else [+0x350] EN; null result -> EN"),
                E_pseudo("0x144e48c80 init: [+0x37a]=0; [+0x360]=0; read BootNoticeAutoAdvance -> +0x379; 0x143dcf130; if SkipButton [+0x330]: bind delegate 0x144b38a20 -> skip handler 0x144e48b80, SetSkipAvailable(false), 0x144e5baf0"),
                E_layout(WB_BOOT, "counts"),
                E_layout(WB_BOOT, "widgets"),
                E_layout(WB_BOOT, "animations"),
                E_layout(WB_BOOT, "asset_refs"),
                E_layout(WB_BOOT, "defaults"),
                E_config("notice_timeline"),
                E_config("logo_variant_rules"),
                E_config("notice_text"),
                E_text("UI", "SYS_ATTENTION_010"),
                E_text("UI", "SYS_ATTENTION_020"),
                E_trace("p02 trace seq 28 t_ms 143010 screenshot 003_after_lang_confirm.png (Alliance Arts splash + Skip)"),
                E_trace("p02 trace seq 35 t_ms 183758 screenshot 004_after_splash_wait.png (A Request from Hell's Bar + Skip)"),
                E_trace("p02 trace seq 42 t_ms 190364 screenshot 005_after_splash_wait2.png (Reflux logo + Skip)"),
                E_p48("boot_umap_graph.nodes[3]"),
                E_b18("questions[u2]"),
            ],
            "data_fields": [
                "CDO: +0x338 HoldTime=5.0f, +0x33c FadeInEndTime=0.5f, +0x340 MinInputTime=0.5f; refs +0x348 LogoMovieJP, +0x350 LogoMovieEN, +0x358 LogoMovieSC, +0x360 LogoMediaPlayer; flags +0x379..+0x37d",
                "WB_Boot defaults: MediaPlayer=MP_Logo, FamMediaPlayer=MP_Boot_Fam, LogoMovieJP=T_PRERENDER_OP_JP, LogoMovieEN=T_PRERENDER_OP_EN, LogoMovieSC=T_PRERENDER_OP_SC, OnFinishFadeOut delegate",
                "Start_INST: playback_range 0..330001 exclusive, display_rate 20/1, 60000 ticks/s => opacity keys at 0/30000/300000/330000 ticks = 0/0.5/5.0/5.5 s (0.5 fade-in, 4.5 hold, 0.5 fade-out); Fam rotation 0->0->90, scale 1->1->0",
                "AA_logo collapsed at PreConstruct then material MP_Logo_Video_Mat; Fam material MI_Boot_Fam_ChromaKey; SkipButton WB_Common_SkipButton_C",
                "Notice texts UI SYS_ATTENTION_010 'A Request from Hell's Bar' and SYS_ATTENTION_020 (en)",
                "Logo media refs T_PRERENDER_OP_EN/JP/SC (FileMediaSource) + MP_Logo, MP_Logo_Video_Mat",
            ],
            "guards": [
                "g_boot_notice_auto_advance",
                "g_notice_entry_latch",
                "g_notice_finish_once",
                "g_logo_rule_ja",
                "g_logo_rule_sc",
                "g_logo_rule_en_fallback",
            ],
            "timers": [
                "timer_notice_hold",
                "timer_notice_fade_in_end",
                "timer_notice_min_input",
                "timer_start_animation",
                "timer_fam_clip",
            ],
            "exits": [
                "t_notice_natural_end",
                "t_notice_skip",
                "t_notice_autoadvance",
                "t_notice_null_player",
            ],
            "open_items": ["p48_o2", "p03_o4_user_settings_defaults"],
        },
        {
            "id": "title_wait_delay",
            "name": "Show Title block: 0.2 s delay, WB_Boot removal, WB_Title creation, background asset load",
            "phase": "boot",
            "owner": "Boot.umap ExecuteUbergraph_Boot ShowTitle @1729/@15/@193/@216/@1114",
            "confidence": "confirmed",
            "summary": "On WB_Boot.OnFinishFadeOut, Show Title waits 0.2 s, removes WB_Boot, creates WB_Title_C and adds it with ZOrder 0, binds title events and starts LoadAsset(LV_Sandbox_MainGame). OnLoaded prints 'Loaded MainGame Level'. The offset-sorted bytecode also contains @379 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, '') and DevelopmentBuild @1285 r.SetRes 1920x1080f; p02 shows the Title menu remaining at +240.6 s, so these are not unconditional ShowTitle actions (p48_o3; p40 agrees normal path is LoadAsset @216).",
            "entry_evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @1729 Delay(0.2 s) -> @15; @15 RemoveFromParent(WB_Boot), Create(WB_Title_C), AddToPlayerScreen(0); @193 bind title events; @216 LoadAsset(LV_Sandbox_MainGame); @1114 OnLoaded PrintString 'Loaded MainGame Level'"),
                E_bytecode("Boot.umap @379 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, '') and @1285 ExecuteConsoleCommand('r.SetRes 1920x1080f') lie in DevelopmentBuild/latent blocks (@1319/@1659/@1694/@1724/@1222); normal first-run trace does not leave Title"),
                E_p48("boot_umap_graph.nodes[4]"),
                E_p48("open_questions[p48_o3]"),
                E_report("origin/agent-16/p40 reports/tasks/p40.md (corroboration: @216 normal, @379/@1285 dev/latent)"),
                E_layout(WB_TITLE, "screens"),
                E_config("maps.main_game_map"),
                E_trace("p02 trace seq 49 t_ms 240554 screenshot 006_video_05.png sha256 7ceabb62d2ee56e62214db62eff50d7515ddabbdb45e85004c5c4d9d63f53dd3 (Title displayed, not gameplay)"),
            ],
            "data_fields": [
                "Delay 0.2 s",
                "RemoveFromParent(WB_Boot)",
                "Create(WB_Title_C); AddToPlayerScreen(0)",
                "bind WB_Title events",
                "LoadAsset(LV_Sandbox_MainGame) -> OnLoaded PrintString 'Loaded MainGame Level'",
                "@379 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame,true,'') / @1285 r.SetRes 1920x1080f: dev/latent blocks, not normal ShowTitle",
            ],
            "guards": [],
            "timers": ["timer_title_show_delay"],
            "exits": ["t_title_show"],
            "open_items": ["p48_o3"],
        },
        {
            "id": "title_menu",
            "name": "WB_Title main menu (PreConstruct/Construct + 11 button handlers)",
            "phase": "title",
            "owner": "WB_Title_C : BCS_MenuRootWidget",
            "confidence": "confirmed",
            "summary": "WB_Title PreConstruct sets Version (SYS_VERSION_000 or SYS_VERSION_DEMO_000 for demo), branches by game edition and opens looping T_PRERENDER_TITLE on MP_EventScript. Construct plays FadeInV2, sets Button_Continue enabled from DoesSaveDataExist, sets BGM bgm010 and RefreshChallengeButton. Eleven button handlers cover New Game, Delete Save Data, Continue, Challenge, Settings, Exit, Credits and four URL links; p02 first run shows Ver.1.0.2, New Game, Continue disabled, Settings, Quit Game, Delete Save Data disabled.",
            "entry_evidence": [
                E_bytecode("WB_Title ExecuteUbergraph_WB_Title PreConstruct @7726/@6959: @7149 Version.SetText(IsDemoBuild ? SYS_VERSION_DEMO_000 : SYS_VERSION_000); @7238 BranchByGameEdition (edition 0 -> @337, edition 1 -> @175 version overlay + Box_StreamGuide visible); @628 OpenSourceLatent(MediaPlayer, T_PRERENDER_TITLE, Tracks {0,-1,-1,-1,-1,-1,0}, TrackSelection=1, SeekTimeType=1, PlayOnOpen=1, Loop=1)"),
                E_bytecode("WB_Title ExecuteUbergraph_WB_Title Construct @7348: FadeInV2; @7541 DoesSaveDataExist -> @7583 Button_Continue.SetIsEnabled; @7628 GetGameInstanceSubsystem(BCS_AudioSubsystem); @7658 SetBGM(0, bgm010); @7711 RefreshChallengeButton()"),
                E_p48("wb_title_handlers[0..15]"),
                E_p48("wb_title_other_facts"),
                E_layout(WB_TITLE, "counts"),
                E_layout(WB_TITLE, "widgets"),
                E_layout(WB_TITLE, "text_keys"),
                E_layout(WB_TITLE, "animations"),
                E_layout(WB_TITLE, "asset_refs"),
                E_layout(WB_TITLE, "defaults"),
                E_layout(WB_LOGO, "widgets"),
                E_layout(WB_LOGO, "asset_refs"),
                E_text("System", "SYS_VERSION_000"),
                E_text("UI", "SYS_05BTN_TTL_000"),
                E_text("UI", "SYS_05BTN_TTL_010"),
                E_text("UI", "SYS_05BTN_TTL_020"),
                E_text("UI", "SYS_05BTN_TTL_030"),
                E_text("UI", "SYS_05BTN_TTL_070"),
                E_config("languages"),
                E_trace("p02 trace seq 49 t_ms 240554 screenshot 006_video_05.png (Title: Ver.1.0.2, New Game, Continue disabled, Settings, Quit Game, Delete Save Data disabled)"),
            ],
            "data_fields": [
                "layout: 231 exports, 29 widgets, 17 texts, 3 animations (FadeOut_INST 0..180001, FadeInV2_INST 0..72001, BlackIn_INST 0..60001; display_rate 20/1), 11 asset_refs, 0 unresolved",
                "defaults: DeleteSaveConfirmMessage=SYS_05BTN_TTL_071, NewGameConfirmMessage=SYS_05BTN_TTL_080, ExitConfirmMessage=SYS_05BTN_TTL_090 (DA_LocalizeTextData_UI), MediaPlayer=MP_EventScript",
                "asset refs: ClickButton, DoorBell, Font_Main, MP_EventScript, M_EventScript, Base_Button_*/title03_Button_* textures",
                "buttons: Button_NewGame, Button_Continue, Button_Challenge (+ChallengeNewBadge), Button_Setting, Button_Exit, Button_Credits, Button_Discord, Button_Twitter/QQ/X, Button_Issue, Button_StreamGuide, Button_DeleteSaveGame",
                "WB_Title_Logo: WidgetSwitcher_20 with LogoEn (BACCHUS_logo_mihon_EN), LogoJp (BACCHUS_logo_mihon_JP_fix), Logozn (BACCHUS_logo_A_RGB_SC_20260416); Update Image index en=0, ja=1, zh-Hans=2, default=0",
                "version text SYS_VERSION_000 = 'Ver.1.0.2', SYS_VERSION_DEMO_000 = 'DEMO' in extracted System text table",
                "BGM: bgm010; background movie T_PRERENDER_TITLE (Loop=1, PlayOnOpen=1); door movie T_PRERENDER_DOOR_OPEN",
            ],
            "guards": ["g_save_data_exists", "g_challenge_save_exists", "g_continue_allowed"],
            "timers": [
                "timer_title_construct_fadein_call",
                "timer_title_anim_fadeinv2",
                "timer_title_anim_fadeout",
                "timer_title_anim_blackin",
            ],
            "exits": [
                "t_title_newgame_nosave",
                "t_title_newgame_hassave",
                "t_title_delete_save",
                "t_title_continue_blocked",
                "t_title_continue",
                "t_title_challenge_nosave",
                "t_title_challenge_choice",
                "t_title_setting",
                "t_title_exit",
                "t_title_credits",
                "t_title_link_qq",
                "t_title_link_discord",
                "t_title_link_x",
                "t_title_link_streamguide",
            ],
            "open_items": ["p03_o1_title_dialog_returns", "p03_o3_window_title_override"],
        },
        {
            "id": "title_difficulty_select",
            "name": "Difficulty select modal (OpenDifficultySelect WB_DifficultySelect_C)",
            "phase": "title_dialog",
            "owner": "WB_DifficultySelect_C modal",
            "confidence": "confirmed",
            "summary": "Opened from Button_NewGame when no save exists or from a confirmed NewGame overwrite request: OpenDifficultySelect(WB_DifficultySelect_C, 120). Selecting a difficulty invokes OnDifficultySelected(Difficulty) @8185 -> StartNewGameWithDifficulty(Difficulty). The modal's internal widget/layout is not dumped; return/dismiss handling is open (p03_o1).",
            "entry_evidence": [
                E_bytecode("WB_Title @2475 OpenDifficultySelect(WB_DifficultySelect_C, 120) (NewGame no save); @8063 OpenDifficultySelect(WB_DifficultySelect_C, 120) (confirm result NewGame); @8185 OnDifficultySelected(Difficulty)"),
                E_p48("wb_title_handlers[0]"),
                E_p48("wb_title_handlers[11]"),
                E_p48("wb_title_handlers[12]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_000"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md (live capture observed difficulty selection after New Game)"),
            ],
            "data_fields": ["OpenDifficultySelect(WB_DifficultySelect_C, 120)", "OnDifficultySelected(Difficulty) @8185", "StartNewGameWithDifficulty(Difficulty) @8185"],
            "guards": [],
            "timers": ["timer_dialog_timeout"],
            "exits": ["t_difficulty_selected"],
            "open_items": ["p03_o1_title_dialog_returns"],
        },
        {
            "id": "title_confirm_dialogs",
            "name": "Generic confirmation modal (OpenConfirmDialog WB_Setting_Confirm_C)",
            "phase": "title_dialog",
            "owner": "WB_Setting_Confirm_C modal",
            "confidence": "confirmed",
            "summary": "WB_Title opens WB_Setting_Confirm_C with request IDs NewGame (NewGameConfirmMessage SYS_05BTN_TTL_080), DeleteSaveData (DeleteSaveConfirmMessage SYS_05BTN_TTL_071), Exit (ExitConfirmMessage SYS_05BTN_TTL_090) or ChallengeNewGame (MakeLiteralText SYS_05BTN_TTL_081), always with literal 120. OnConfirmDialogResult @7926 dispatches on bConfirmed and RequestId.",
            "entry_evidence": [
                E_bytecode("WB_Title @2428 OpenConfirmDialog(WB_Setting_Confirm_C, NewGameConfirmMessage, 'NewGame', 120); @6912 OpenConfirmDialog(..., DeleteSaveConfirmMessage, 'DeleteSaveData', 120); @6696 OpenConfirmDialog(..., ExitConfirmMessage, 'Exit', 120); @8669 OpenConfirmDialog(..., MakeLiteralText(SYS_05BTN_TTL_081), 'ChallengeNewGame', 120); @7926 OnConfirmDialogResult"),
                E_p48("wb_title_handlers[15]"),
                E_p48("wb_title_handlers[1]"),
                E_p48("wb_title_handlers[5]"),
                E_layout(WB_TITLE, "defaults"),
                E_layout(WB_TITLE, "text_keys"),
                E_text("UI", "SYS_05BTN_TTL_071"),
                E_text("UI", "SYS_05BTN_TTL_080"),
                E_text("UI", "SYS_05BTN_TTL_081"),
                E_text("UI", "SYS_05BTN_TTL_090"),
            ],
            "data_fields": [
                "OpenConfirmDialog(WB_Setting_Confirm_C, message text, RequestId, 120)",
                "requests: NewGame (SYS_05BTN_TTL_080), DeleteSaveData (SYS_05BTN_TTL_071), Exit (SYS_05BTN_TTL_090), ChallengeNewGame (SYS_05BTN_TTL_081)",
                "OnConfirmDialogResult: bConfirmed, RequestId",
            ],
            "guards": [
                "g_confirm_confirmed",
                "g_request_id_newgame",
                "g_request_id_exit",
                "g_request_id_challenge_newgame",
                "g_request_id_delete_or_other",
            ],
            "timers": ["timer_dialog_timeout"],
            "exits": [
                "t_confirm_cancelled",
                "t_confirm_newgame",
                "t_confirm_exit",
                "t_confirm_challenge_newgame",
                "t_confirm_delete_save",
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
        },
        {
            "id": "title_choice_dialog",
            "name": "Challenge choice modal (OpenChoiceDialog WB_ChoiseSimple_C)",
            "phase": "title_dialog",
            "owner": "WB_ChoiseSimple_C modal",
            "confidence": "confirmed",
            "summary": "Button_Challenge with an existing challenge save opens WB_ChoiseSimple_C with [GetChallengeContinueLabel(), SYS_05BTN_TTL_000] and request ID ChallengeChoice (literal 120). OnChoiceDialogResult @8429 handles ChoiceIndex==1 (continue challenge) and ChoiceIndex==2 (ChallengeNewGame confirm).",
            "entry_evidence": [
                E_bytecode("WB_Title @4542 GetChallengeContinueLabel + TextConst SYS_05BTN_TTL_000; @4695 OpenChoiceDialog(WB_ChoiseSimple_C, [label, SYS_05BTN_TTL_000], 'ChallengeChoice', 120); @8429 OnChoiceDialogResult"),
                E_p48("wb_title_handlers[3]"),
                E_p48("wb_title_handlers[13]"),
                E_layout(WB_TITLE, "widgets"),
                E_layout(WB_TITLE, "text_keys"),
                E_text("UI", "SYS_05BTN_TTL_000"),
            ],
            "data_fields": [
                "OpenChoiceDialog(WB_ChoiseSimple_C, [GetChallengeContinueLabel(), SYS_05BTN_TTL_000], 'ChallengeChoice', 120)",
                "OnChoiceDialogResult(RequestId, ChoiceIndex): 1 -> StartChallengeContinue, 2 -> confirm ChallengeNewGame",
            ],
            "guards": ["g_choice_index_1", "g_choice_index_2", "g_choice_request_id_match"],
            "timers": ["timer_dialog_timeout"],
            "exits": ["t_choice_continue_challenge", "t_choice_newgame", "t_choice_dismissed"],
            "open_items": ["p03_o1_title_dialog_returns"],
        },
        {
            "id": "title_settings_menu",
            "name": "Settings menu (OpenSettingMenu + CS_Title_Settings)",
            "phase": "title_dialog",
            "owner": "WB_Setting_Menu (OpenSettingMenu)",
            "confidence": "confirmed",
            "summary": "Button_Setting calls OpenSettingMenu(GetOwningPlayer(), false) @6024 and RunSettingMenuScript(self, CS_Title_Settings) @6106. The decoded script runs Comment, Random(4 weighted Dialogue variants SYS_SETTINGS_000/010/020/030), Wait 0.5 s, Dialogue_1. Closing the settings menu back to WB_Title is not recovered (p03_o1).",
            "entry_evidence": [
                E_bytecode("WB_Title @6691 Button_Setting -> @5970; @6024 OpenSettingMenu(GetOwningPlayer(), false); @6106 RunSettingMenuScript(self, CS_Title_Settings)"),
                E_p48("wb_title_handlers[4]"),
                E_p48("wb_title_other_facts.setting_script"),
                E_script("CS_Title_Settings"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_020"),
                E_text("System", "SYS_SETTINGS_000"),
                E_text("System", "SYS_SETTINGS_010"),
                E_text("System", "SYS_SETTINGS_020"),
                E_text("System", "SYS_SETTINGS_030"),
            ],
            "data_fields": [
                "OpenSettingMenu(GetOwningPlayer(), false)",
                "RunSettingMenuScript(self, CS_Title_Settings)",
                "CS_Title_Settings: Comment; Random(Weight->Dialogue SYS_SETTINGS_000/010/020/030, Auto=true); Wait 0.5 s; Dialogue_1",
            ],
            "guards": [],
            "timers": ["timer_cs_settings_wait"],
            "exits": [],
            "open_items": ["p03_o1_title_dialog_returns"],
        },
        {
            "id": "title_credits_dialog",
            "name": "Credits dialog (OpenCreditsDialog WB_Credits_C)",
            "phase": "title_dialog",
            "owner": "WB_Credits_C modal",
            "confidence": "confirmed",
            "summary": "Button_Credits calls OpenCreditsDialog(WB_Credits_C, 120) @8276. Closing the credits dialog back to WB_Title is not recovered (p03_o1).",
            "entry_evidence": [
                E_bytecode("WB_Title @8276 OpenCreditsDialog(WB_Credits_C, 120)"),
                E_p48("wb_title_handlers[6]"),
                E_layout(WB_TITLE, "widgets"),
                E_layout(WB_TITLE, "text_keys"),
                E_text("UI", "SYS_05BTN_TTL_061"),
            ],
            "data_fields": ["OpenCreditsDialog(WB_Credits_C, 120)", "Button_Credits label SYS_05BTN_TTL_061 = 'CREDITS'"],
            "guards": [],
            "timers": ["timer_dialog_timeout"],
            "exits": [],
            "open_items": ["p03_o1_title_dialog_returns"],
        },
        {
            "id": "title_transition_newgame",
            "name": "New Game transition: DoorBell, save, fade, CS_Title_NewGame, OpenLevel From=NewGame?",
            "phase": "title_transition",
            "owner": "WB_Title OnDifficultySelected/new-game blocks",
            "confidence": "confirmed",
            "summary": "After difficulty selection, StartNewGameWithDifficulty -> Start New Game -> SetMenuInputLocked(true); PlayManagedSE(DoorBell); AsyncSaveData; bStartNewGame=true; FadeInV2 1.5 s; OpenDoor movie T_PRERENDER_DOOR_OPEN; WB_Common_Frame.Play FadeOut; RunScriptAsync(CS_Title_NewGame). OnCompleted @1916 -> @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?').",
            "entry_evidence": [
                E_bytecode("WB_Title @8185 OnDifficultySelected(Difficulty) -> StartNewGameWithDifficulty -> @8164 Start New Game -> @7731 SetMenuInputLocked(true) -> @5033 PlayManagedSE(DoorBell); @5180 AsyncSaveData; @5252 bStartNewGame=true; @5286 FadeInV2 1.5 s; @5449 Play Movie OpenDoor; @5463 WB_Common_Frame.Play FadeOut; @5597 RunScriptAsync(CS_Title_NewGame); OnCompleted @1916 -> @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?')"),
                E_p48("wb_title_handlers[11]"),
                E_p48("wb_title_other_facts.newgame_script"),
                E_script("CS_Title_NewGame"),
                E_layout(WB_TITLE, "asset_refs"),
                E_layout(WB_TITLE, "animations"),
                E_text("System", "SYS_NEWGAME_000"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md (live capture observed difficulty -> cutscene after New Game)"),
            ],
            "data_fields": [
                "PlayManagedSE(DoorBell); AsyncSaveData; bStartNewGame=true",
                "FadeInV2 1.5 s; OpenDoor movie T_PRERENDER_DOOR_OPEN; WB_Common_Frame.Play FadeOut",
                "RunScriptAsync(CS_Title_NewGame): Comment; Dialogue SYS_NEWGAME_000 Auto=true",
                "OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?')",
            ],
            "guards": [],
            "timers": [
                "timer_title_transition_fadein_call",
                "timer_title_anim_fadeinv2",
                "timer_title_anim_fadeout",
            ],
            "exits": ["t_newgame_load"],
            "open_items": ["p48_o3"],
        },
        {
            "id": "title_transition_continue",
            "name": "Continue transition: PrepareNormalContinueFromTitle, fade, CS_Title_Continue, OpenLevel From=Continue?",
            "phase": "title_transition",
            "owner": "WB_Title Button_Continue blocks",
            "confidence": "confirmed",
            "summary": "Button_Continue calls PrepareNormalContinueFromTitle(); false -> pop-flow return; true -> SetMenuInputLocked(true), FadeInV2 1.5 s, bStartNewGame=false, OpenDoor movie, StopAllBGM(3f), FadeOut, RunScriptAsync(CS_Title_Continue). OnCompleted @2101 -> @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?').",
            "entry_evidence": [
                E_bytecode("WB_Title @6686 Button_Continue -> @3938 PrepareNormalContinueFromTitle(); false -> pop-flow return; true -> @4020 SetMenuInputLocked(true); @4031 FadeInV2 1.5 s; @4224 bStartNewGame=false; @4257 Play Movie OpenDoor; @727 StopAllBGM(3f); WB_Common_Frame.Play FadeOut; @928 RunScriptAsync(CS_Title_Continue); OnCompleted @2101 -> @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?')"),
                E_p48("wb_title_handlers[2]"),
                E_p48("wb_title_other_facts.continue_script"),
                E_script("CS_Title_Continue"),
                E_layout(WB_TITLE, "animations"),
                E_text("UI", "SYS_05BTN_TTL_010"),
                E_text("System", "SYS_CONTINUE_000"),
                E_text("System", "SYS_CONTINUE_010"),
                E_text("System", "SYS_CONTINUE_020"),
            ],
            "data_fields": [
                "PrepareNormalContinueFromTitle() bool",
                "SetMenuInputLocked(true); FadeInV2 1.5 s; bStartNewGame=false",
                "OpenDoor T_PRERENDER_DOOR_OPEN; StopAllBGM(3f); WB_Common_Frame.Play FadeOut",
                "RunScriptAsync(CS_Title_Continue): Comments; SetBGMVolume(0.3, 0.3 s); PlaySE me001; Random(3 weighted Dialogue SYS_CONTINUE_000/010/020 Auto=true)",
                "OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?')",
            ],
            "guards": ["g_save_data_exists", "g_continue_allowed"],
            "timers": [
                "timer_title_transition_fadein_call",
                "timer_title_anim_fadeinv2",
                "timer_title_anim_fadeout",
                "timer_cs_continue_bgm_fade",
            ],
            "exits": ["t_continue_load"],
            "open_items": ["p48_o3"],
        },
        {
            "id": "title_transition_challenge",
            "name": "Challenge start/continue transition (StartChallengeFromTitle / StartChallengeContinue / StartChallengeNewGame)",
            "phase": "title_transition",
            "owner": "WB_Title Button_Challenge / OnChoiceDialogResult / OnConfirmDialogResult blocks",
            "confidence": "inferred",
            "summary": "Challenge with no challenge save: MarkChallengeSeen, badge hidden, lock input, bStartNewGame=false, StartChallengeFromTitle. Continue choice (ChoiceIndex 1): StartChallengeContinue -> SetMenuInputLocked(true), bStartNewGame=false, PrepareChallengeContinueFromTitle; if true FadeInV2 1.5 s, OpenDoor, CS_Title_Continue, OnCompleted @3719 -> @3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options). Confirm ChallengeNewGame: StartChallengeNewGame -> @8301 -> @4901 StartChallengeFromTitle path. Exact CFG chaining of these blocks is open (p48_o3).",
            "entry_evidence": [
                E_bytecode("WB_Title @8271 Button_Challenge: @4918 MarkChallengeSeen; ChallengeNewBadge.SetVisibility(1); @4810 DoesChallengeSaveExist; false -> @4901 SetMenuInputLocked(true); @3611 bStartNewGame=false; @3345 StartChallengeFromTitle; true -> @4542 choice dialog"),
                E_bytecode("WB_Title @8429 OnChoiceDialogResult ChoiceIndex==1 -> @8529 StartChallengeContinue; @8306 PlayManagedSE(DoorBell); @8412 SetMenuInputLocked(true); @4742 bStartNewGame=false; @4276 PrepareChallengeContinueFromTitle; false -> @4530 SetMenuInputLocked(false); true -> @4362 FadeInV2 1.5 s; @2757 Play Movie OpenDoor; @2972 RunScriptAsync(CS_Title_Continue); OnCompleted @3719 -> @3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options)"),
                E_bytecode("WB_Title @7992 OnConfirmDialogResult RequestId 'ChallengeNewGame' -> StartChallengeNewGame; @8301 goto @4901"),
                E_p48("wb_title_handlers[3]"),
                E_p48("wb_title_handlers[12]"),
                E_p48("wb_title_handlers[13]"),
                E_p48("wb_title_other_facts.continue_script"),
                E_script("CS_Title_Continue"),
                E_layout(WB_TITLE, "widgets"),
                E_layout(WB_TITLE, "asset_refs"),
            ],
            "data_fields": [
                "MarkChallengeSeen; ChallengeNewBadge.SetVisibility(1 on press; hidden after)",
                "StartChallengeFromTitle / StartChallengeContinue / StartChallengeNewGame",
                "PrepareChallengeContinueFromTitle() bool",
                "FadeInV2 1.5 s; OpenDoor; RunScriptAsync(CS_Title_Continue); GetChallengeStartMapOptions -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options)",
            ],
            "guards": [],
            "timers": [
                "timer_title_transition_fadein_call",
                "timer_title_anim_fadeinv2",
                "timer_title_anim_fadeout",
            ],
            "exits": ["t_challenge_load"],
            "open_items": ["p48_o3"],
        },
        {
            "id": "title_transition_exit",
            "name": "Exit transition: lock, fade, StopAllBGM, CS_Title_Exit, QuitGame",
            "phase": "title_transition",
            "owner": "WB_Title Start Quit / OnConfirmDialogResult Exit blocks",
            "confidence": "confirmed",
            "summary": "Confirmed Exit: Start Quit -> SetMenuInputLocked(true), FadeInV2 1.5 s, StopAllBGM(3f), WB_Common_Frame.Play FadeOut, RunScriptAsync(CS_Title_Exit). OnCompleted @2287 -> @2306 QuitGame(self, NoObject, 0, false).",
            "entry_evidence": [
                E_bytecode("WB_Title @8144 Start Quit -> @8179 -> @7747 SetMenuInputLocked(true); FadeInV2 1.5 s; @1302 StopAllBGM(3f); WB_Common_Frame.Play FadeOut; @1503 RunScriptAsync(CS_Title_Exit); OnCompleted @2287 -> @2306 QuitGame(self, NoObject, 0, false)"),
                E_p48("wb_title_handlers[5]"),
                E_p48("wb_title_other_facts.exit_script"),
                E_script("CS_Title_Exit"),
                E_layout(WB_TITLE, "animations"),
                E_text("UI", "SYS_05BTN_TTL_030"),
                E_text("UI", "SYS_05BTN_TTL_090"),
                E_text("System", "SYS_EXIT_000"),
            ],
            "data_fields": [
                "SetMenuInputLocked(true); FadeInV2 1.5 s; StopAllBGM(3f); WB_Common_Frame.Play FadeOut",
                "RunScriptAsync(CS_Title_Exit): Comments; SetBGMVolume(0.0, 0.3 s); PlaySE me007; FadeOut(3.0, Wait=false); Random(3 weighted Dialogue SYS_EXIT_000/010/020 Auto=true); Wait 1.25 s",
                "QuitGame(self, NoObject, 0, false)",
            ],
            "guards": [],
            "timers": [
                "timer_title_transition_fadein_call",
                "timer_title_anim_fadeinv2",
                "timer_title_anim_fadeout",
                "timer_cs_exit_wait",
                "timer_cs_exit_fadeout",
                "timer_cs_exit_bgm_fade",
            ],
            "exits": ["t_exit_quit"],
            "open_items": ["p48_o3"],
        },
        {
            "id": "quit_game",
            "name": "Process quit (QuitGame call after CS_Title_Exit)",
            "phase": "terminal",
            "owner": "QuitGame(self, NoObject, 0, false)",
            "confidence": "confirmed",
            "summary": "CS_Title_Exit OnCompleted calls QuitGame(self, NoObject, 0, false) @2306. p02 trace later records process_terminated at the end of the long capture session.",
            "entry_evidence": [
                E_bytecode("WB_Title @2287 OnCompleted(CS_Title_Exit) -> @2306 QuitGame(self, NoObject, 0, false)"),
                E_p48("wb_title_handlers[5]"),
                E_script("CS_Title_Exit"),
                E_trace("p02 trace process_terminated (end of 3,864 s capture session, not an exit-menu action)"),
            ],
            "data_fields": ["QuitGame(self, NoObject, 0, false)"],
            "guards": [],
            "timers": [],
            "exits": [],
            "open_items": [],
        },
        {
            "id": "main_game_level",
            "name": "Main game level load (LV_Sandbox_MainGame)",
            "phase": "terminal",
            "owner": "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame",
            "confidence": "confirmed",
            "summary": "NewGame and Continue open LV_Sandbox_MainGame with TravelOptions 'From=NewGame?' and 'From=Continue?'; the challenge path opens the same map with options from GetChallengeStartMapOptions (value unresolved). Downstream gameplay is owned by other tasks.",
            "entry_evidence": [
                E_bytecode("WB_Title @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?'); @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?'); @3818 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, GetChallengeStartMapOptions())"),
                E_p48("boot_umap_graph.nodes[4]"),
                E_p48("wb_title_handlers[11]"),
                E_p48("wb_title_handlers[2]"),
                E_p48("wb_title_handlers[3]"),
                E_script("CS_Title_NewGame"),
                E_script("CS_Title_Continue"),
                E_config("maps.main_game_map"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md (live capture continued into gameplay after title New Game)"),
            ],
            "data_fields": [
                "LV_Sandbox_MainGame = /Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame",
                "NewGame options 'From=NewGame?'",
                "Continue options 'From=Continue?'",
                "Challenge options GetChallengeStartMapOptions() (unresolved value)",
            ],
            "guards": [],
            "timers": [],
            "exits": [],
            "open_items": ["p48_o3"],
        },
    ]


# ---------------------------------------------------------------------------
# Transitions
# ---------------------------------------------------------------------------

def build_transitions() -> list[dict]:
    WB_BOOT = LAYOUT_PATHS["WB_Boot"]
    WB_TITLE = LAYOUT_PATHS["WB_Title"]
    WB_LANG = LAYOUT_PATHS["WB_LanguageSelect"]
    WB_LOGO = LAYOUT_PATHS["WB_Title_Logo"]
    return [
        {
            "id": "t_engine_to_boot_map",
            "from_state": "engine_preinit",
            "to_state": "boot_beginplay",
            "trigger": "Engine PreInit completes and /Game/Bacchus/Maps/Boot.Boot begins play",
            "event": "engine_boot_done",
            "guard": None,
            "guards": [],
            "action": "Load Boot.umap: ReceiveBeginPlay -> ExecuteUbergraph_Boot(1229) -> ShouldPlayBootFlow(self)",
            "confidence": "confirmed",
            "evidence": [
                E_boot_sequence("sequence[2] engine_preinit"),
                E_boot_sequence("sequence[3] first_map_load"),
                E_bytecode("Boot.umap ReceiveBeginPlay -> ExecuteUbergraph_Boot(1229)"),
                E_config("maps.boot_map"),
                E_trace("p02 trace seq 8 t_ms 32399 first drawn frame 001_probe_01.png (black; WARP startup)"),
            ],
            "open_items": ["p03_o2_engine_platform_splash_visual"],
            "notes": "Boot.umap path confirmed in DefaultEngine.ini by b15 and in boot_config maps.boot_map; platform splash appearance is not observed because p02 passed -nosplash.",
        },
        {
            "id": "t_boot_begin_gate_true",
            "from_state": "boot_beginplay",
            "to_state": "language_select",
            "trigger": "ShouldPlayBootFlow(self) returns true",
            "event": "gate_true",
            "guard": "ShouldPlayBootFlow() == true",
            "guards": ["g_should_play_boot_flow"],
            "action": "ExecuteUbergraph_Boot @575: ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000); bind OnFinished -> @560; @713 Activate()",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @1229 ShouldPlayBootFlow; @1250 branch; true -> @575 ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000), bind OnFinished -> @560, @713 Activate()"),
                E_function("bootflow_should_thunk"),
                E_function("bootflow_should_impl"),
                E_function("bootflow_gate"),
                E_string("name_from_utf16"),
                E_string("name_menu_utf16"),
                E_pseudo("0x144e481b0 -> 0x144e47d70 gate (see guards g_boot_flow_from_menu/g_boot_flow_token_match/g_boot_flow_first_play)"),
                E_layout(WB_LANG, "class_hierarchy"),
                E_config("maps.boot_map"),
                E_trace("p02 trace seq 16 t_ms 96823 screenshot 002_probe_02.png: language select shown on first launch (no system save)"),
                E_p48("boot_umap_graph.nodes[0].transitions[0]"),
            ],
            "open_items": ["p48_o1"],
            "notes": "First launch has [subsys+0x48]==0, so the gate takes the true branch irrespective of the open token persistence (p48_o1).",
        },
        {
            "id": "t_boot_begin_gate_false",
            "from_state": "boot_beginplay",
            "to_state": "title_wait_delay",
            "trigger": "ShouldPlayBootFlow(self) returns false",
            "event": "gate_false",
            "guard": "ShouldPlayBootFlow() == false",
            "guards": ["g_boot_flow_from_menu", "g_boot_flow_token_match", "g_boot_flow_first_play", "g_has_played_boot_flow_flag"],
            "action": "ExecuteUbergraph_Boot @1269 CallLocalVirtual Show Title()",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @1250 if (!ret) goto @1269; @1269 CallLocalVirtual Show Title()"),
                E_function("bootflow_gate"),
                E_function("bootflow_should_impl"),
                E_string("name_from_utf16"),
                E_string("name_menu_utf16"),
                E_pseudo("0x144e47d70: From==Menu (stricmp) -> return false; or ([subsys+0x48]!=0 && token mismatch) -> return false"),
                E_layout(WB_TITLE, "screens"),
                E_config("maps.title_map"),
                E_p48("boot_umap_graph.nodes[0].transitions[1]"),
            ],
            "open_items": ["p48_o1"],
            "notes": "Static branch confirmed; p02 first-run observed only the true branch. The saved-token source/persistence is open (p48_o1), and no save-file read exists in this gate.",
        },
        {
            "id": "t_lang_bypass_immediate",
            "from_state": "language_select",
            "to_state": "boot_notice_logo",
            "trigger": "Async action activates and NeedsFirstLanguageSelect() == false",
            "event": "immediate_finish",
            "guard": "NeedsFirstLanguageSelect() == false (either NoLanguageSelect config true, or a non-empty saved-language FString exists at settings+0x68 so Num [+0x70] > 1)",
            "guards": ["g_needs_first_language_select"],
            "action": "No WB_LanguageSelect shown; Activate calls langselect_complete 0x144e47a10 when widget [+0x60] is null; OnFinished -> Boot.umap @560 -> @939 Start Boot Flow @1355",
            "confidence": "inferred",
            "evidence": [
                E_function("langselect_activate"),
                E_function("langselect_complete"),
                E_function("settings_needs_lang"),
                E_function("p48_settings_needs_lang_thunk"),
                E_layout(WB_LANG, "widgets"),
                E_inst("0x144dc0779", "cmp [rbx+0x70],1; setle al"),
                E_string("name_no_language_select_utf16"),
                E_bytecode("Boot.umap @575 ShowFirstLanguageSelectIfNeeded; OnFinished @560 -> @939 Start Boot Flow @1355"),
                E_layout(WB_LANG, "counts"),
                E_config("maps.boot_map"),
                E_p48("boot_umap_graph.nodes[1]"),
            ],
            "open_items": ["p48_o5", "p03_o4_user_settings_defaults"],
            "notes": "p48 node summary states NeedsFirstLanguageSelect false -> immediate finish. Verified in langselect_activate 0x144e4789b: NeedsFirstLanguageSelect 0x144dc0750 returns false -> jump 0x144e479b6; if widget [+0x60]==0 then 0x144e479f7 calls langselect_complete 0x144e47a10. Label remains inferred because the broadcast handler chain to Boot.umap @560 is not fully lifted (p48_o5).",
        },
        {
            "id": "t_lang_decided",
            "from_state": "language_select",
            "to_state": "boot_notice_logo",
            "trigger": "User confirms a language; HandleLanguageDecided fires",
            "event": "language_decided",
            "guard": "decided guard [this+0x6c] == 0",
            "guards": ["g_langselect_decided_guard"],
            "action": "HandleLanguageDecided 0x144e47a70: unbind HandleLanguageDecided from source+0x560 (0x144e47b50), release +0x50, clear timer +0x30 (0x144c98020), set +0x6c=1, virtual +0x2b8; CommitLanguage 0x144e49730 sets SetLanguageByIndex([rbx+0x5b0]) via 0x144dc1ef0; OnFinished -> @560 -> Start Boot Flow @1355",
            "confidence": "confirmed",
            "evidence": [
                E_function("langselect_decided_thunk"),
                E_function("langselect_decided_impl"),
                E_function("langselect_unbind"),
                E_function("langselect_commit"),
                E_function("langselect_complete"),
                E_function("langselect_cleanup"),
                E_function("settings_set_lang"),
                E_function("settings_get"),
                E_function("settings_apply_lang_entry"),
                E_string("fname_handle_lang_decided"),
                E_string("fname_set_lang_index"),
                E_inst("0x144e49762", "mov ecx,[rbx+0x5b0]"),
                E_bytecode("Boot.umap OnFinished @560 -> @939 Start Boot Flow @1355"),
                E_layout(WB_LANG, "defaults"),
                E_text("UI", "SYS_05BTN_SET_051"),
                E_trace("p02 trace seq 20 t_ms 136524 ENTER; seq 24 t_ms 138695 ENTER -> seq 28 t_ms 143010 screenshot 003 (WB_Boot begins)"),
                E_p48("open_questions[p48_o5]"),
            ],
            "open_items": ["p48_o5"],
            "notes": "Native decision/commit functions and layout defaults confirmed; WB_LanguageSelect button bytecode (15 buttons + Confirm) is not in the p48 kismet dump (p48_o5).",
        },
        {
            "id": "t_lang_timeout",
            "from_state": "language_select",
            "to_state": "boot_notice_logo",
            "trigger": "10,000 ms language-select timeout elapses with no decision",
            "event": "timeout",
            "guard": "timeout fires while [this+0x6c] == 0",
            "guards": ["g_langselect_decided_guard"],
            "action": "SetWidgetTimeout (0x143dc4f40) timer fires; completion path invokes virtual +0x2b8 -> OnFinished -> @560 -> Start Boot Flow; auto-decided language is unresolved (p48_o4)",
            "confidence": "open",
            "evidence": [
                E_bytecode("Boot.umap @575 ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000)"),
                E_function("langselect_show_impl"),
                E_function("langselect_activate"),
                E_function("langselect_decided_impl"),
                E_pseudo("0x144e47c60 stores timeout 10000 at +0x68; 0x144e47a70 clears +0x30 timer via 0x144c98020; SetWidgetTimeout call 0x143dc4f40 observed inside activate"),
                E_layout(WB_LANG, "counts"),
                E_p48("open_questions[p48_o4]"),
                E_config("maps.boot_map"),
            ],
            "open_items": ["p48_o4", "p48_o5"],
            "notes": "The 10 s timeout argument is confirmed; which language is auto-selected and the exact timer callback are not decompiled (p48_o4).",
        },
        {
            "id": "t_notice_natural_end",
            "from_state": "boot_notice_logo",
            "to_state": "title_wait_delay",
            "trigger": "Logo movie reaches natural end (HandleLogoMovieEndReached)",
            "event": "natural_end",
            "guard": "finish guard [this+0x37d] == 0 (and entry latch [+0x37c] set by BeginLogoMovie)",
            "guards": ["g_notice_finish_once", "g_notice_entry_latch"],
            "action": "0x144e48af0: r8='End', dl=0 -> 0x144e48770 common finish: [+0x37d]=1; unbind HandleLogoMovieEndReached from player+0x30; dl==0 so player kept open (then closed by WB_Boot @73 after OnLogoMovieFinished); SetSkipAvailable(false); dispatch 0x144ccc4c0(this,0); WB_Boot OnLogoMovieFinished @904 -> @607 OnFinishFadeOut -> Boot @1729 Show Title",
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_end_thunk"),
                E_function("bootnotice_end_impl"),
                E_function("bootnotice_common_finish"),
                E_function("bootnotice_finish_helper"),
                E_function("bootnotice_begin_impl"),
                E_function("skip_set_available"),
                E_function("p48_skip_set_available_thunk"),
                E_string_va("0x1469d5f00", "UTF-16 'End'"),
                E_bytecode("WB_Boot @904 OnLogoMovieFinished -> @607 OnFinishFadeOut; Boot.umap Show Title @1729"),
                E_layout(WB_BOOT, "widgets"),
                E_layout(WB_BOOT, "animations"),
                E_config("notice_timeline"),
                E_trace("p02 trace seq 35/42 boot logo frames; seq 49 Title at t_ms 240554"),
            ],
            "open_items": ["p48_o2"],
            "notes": "r8='End' is passed to the finish helper but is never read by 0x144e48770.",
        },
        {
            "id": "t_notice_skip",
            "from_state": "boot_notice_logo",
            "to_state": "title_wait_delay",
            "trigger": "Skip button pressed (skip handler 0x144e48b80)",
            "event": "skip",
            "guard": "entry latch [this+0x37c] != 0 && finish guard [this+0x37d] == 0",
            "guards": ["g_notice_entry_latch", "g_notice_finish_once"],
            "action": "0x144e48b80: if [+0x37c]!=0 set r8='Skip', dl=1 -> 0x144e48770: [+0x37d]=1; unbind delegate; dl!=0 -> close player 0x143c25730; SetSkipAvailable(false); dispatch 0x144ccc4c0(this,1); WB_Boot OnLogoMovieFinished @904 -> @607 OnFinishFadeOut -> Show Title",
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_skip_handler"),
                E_function("bootnotice_common_finish"),
                E_function("bootnotice_finish_helper"),
                E_function("bootnotice_begin_impl"),
                E_function("skip_set_available"),
                E_string_va("0x146962c60", "UTF-16 'Skip'"),
                E_bytecode("WB_Boot @904 OnLogoMovieFinished -> @607 OnFinishFadeOut; Boot.umap Show Title @1729"),
                E_layout(WB_BOOT, "widgets"),
                E_config("notice_timeline"),
                E_config("splash_skippable"),
                E_trace("p02 trace seq 28/35/42 screenshots 003-005 show the in-frame Skip button during the boot logo video"),
            ],
            "open_items": ["p48_o2"],
            "notes": "Skip calls the same common finish with dl=1, which additionally closes the MediaPlayer via 0x143c25730. r8='Skip' is never read by 0x144e48770.",
        },
        {
            "id": "t_notice_autoadvance",
            "from_state": "boot_notice_logo",
            "to_state": "title_wait_delay",
            "trigger": "BeginLogoMovie called with BootNoticeAutoAdvance flag +0x379 == true and finish guard [+0x37d] == 0",
            "event": "autoadvance",
            "guard": "BootNoticeAutoAdvance == true && [this+0x37d] == 0",
            "guards": ["g_boot_notice_auto_advance", "g_notice_finish_once"],
            "action": "0x144e48530: unlink HandleLogoMovieEndReached, close player 0x143c25730, SkipButton.SetSkipAvailable(false), dispatch 0x144ccc4c0(this,1) immediately -> WB_Boot OnFinishFadeOut -> Show Title",
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_begin_thunk"),
                E_function("bootnotice_begin_impl"),
                E_function("bootnotice_init"),
                E_function("bootnotice_finish_helper"),
                E_function("skip_set_available"),
                E_string("name_boot_notice_autoadvance_utf16"),
                E_layout(WB_BOOT, "defaults"),
                E_config("notice_auto_advance"),
                E_config("notice_timeline"),
                E_trace("p02 trace seq 28/35/42: live run displayed 3 logo video frames + Skip, so the immediate auto-advance branch was not taken in p02"),
            ],
            "open_items": ["p48_o2", "p03_o4_user_settings_defaults"],
            "notes": "Code path confirmed, but the UserSettings default for BootNoticeAutoAdvance is open. boot_config.json notice_auto_advance=true was a prior host projection and is contradicted by p02 displaying the full logo video with Skip; the live run behaved as false.",
        },
        {
            "id": "t_notice_null_player",
            "from_state": "boot_notice_logo",
            "to_state": "title_wait_delay",
            "trigger": "BeginLogoMovie invoked with a null MediaPlayer",
            "event": "null_player",
            "guard": "player == null && [this+0x37d] == 0",
            "guards": ["g_notice_finish_once"],
            "action": "0x144e48530 null-player path dispatches 0x144ccc4c0(this,0) once and latches +0x37d",
            "confidence": "inferred",
            "evidence": [
                E_function("bootnotice_begin_impl"),
                E_function("bootnotice_finish_helper"),
                E_layout(WB_BOOT, "defaults"),
                E_config("notice_timeline"),
                E_p48("functions[bootnotice_begin_impl]"),
            ],
            "open_items": ["p48_o2"],
            "notes": "Edge path summarised by p48 BeginLogoMovie; not observed in p02.",
        },
        {
            "id": "t_title_show",
            "from_state": "title_wait_delay",
            "to_state": "title_menu",
            "trigger": "Show Title Delay(0.2 s) completes; WB_Title created, added and background LoadAsset started",
            "event": "title_show",
            "guard": None,
            "guards": [],
            "action": "@15 RemoveFromParent(WB_Boot); Create(WB_Title_C); AddToPlayerScreen(0); @193 bind; @216 LoadAsset(LV_Sandbox_MainGame); @1114 OnLoaded PrintString 'Loaded MainGame Level'; WB_Title PreConstruct/Construct runs",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @1729 Delay(0.2 s) -> @15 RemoveFromParent(WB_Boot), Create(WB_Title_C), AddToPlayerScreen(0); @193 bind; @216 LoadAsset(LV_Sandbox_MainGame); @1114 OnLoaded PrintString 'Loaded MainGame Level'"),
                E_bytecode("WB_Title PreConstruct @7726/@628 OpenSourceLatent(T_PRERENDER_TITLE, PlayOnOpen=1, Loop=1); Construct @7348 FadeInV2, DoesSaveDataExist, SetBGM bgm010, RefreshChallengeButton"),
                E_layout(WB_TITLE, "widgets"),
                E_layout(WB_TITLE, "asset_refs"),
                E_config("maps.main_game_map"),
                E_trace("p02 trace seq 49 t_ms 240554 screenshot 006_video_05.png (Title menu)"),
                E_report("origin/agent-16/p40 reports/tasks/p40.md (normal ShowTitle path is LoadAsset @216; @379/@1285 are dev/latent)"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Normal path confirmed; latent/DevelopmentBuild @379 OpenLevel and @1285 r.SetRes are not part of the observed first-run flow (p48_o3, p40).",
        },
        # ---- Title menu handlers ----
        {
            "id": "t_title_newgame_nosave",
            "from_state": "title_menu",
            "to_state": "title_difficulty_select",
            "trigger": "Button_NewGame pressed while DoesSaveDataExist() == false",
            "event": "new_game",
            "guard": "DoesSaveDataExist() == false",
            "guards": ["g_save_data_exists"],
            "action": "WB_Title @6681 -> @2342 DoesSaveDataExist; false -> @2475 OpenDifficultySelect(WB_DifficultySelect_C, 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title ExecuteUbergraph @6681 Button_NewGame -> @2342 DoesSaveDataExist; false -> @2475 OpenDifficultySelect(WB_DifficultySelect_C, 120)"),
                E_p48("wb_title_handlers[0]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_000"),
                E_trace("p02 trace seq 49 Title screenshot shows New Game enabled and Continue/Delete Save Data disabled on first run"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_title_newgame_hassave",
            "from_state": "title_menu",
            "to_state": "title_confirm_dialogs",
            "trigger": "Button_NewGame pressed while DoesSaveDataExist() == true",
            "event": "new_game",
            "guard": "DoesSaveDataExist() == true",
            "guards": ["g_save_data_exists"],
            "action": "WB_Title @2342 true -> @2428 OpenConfirmDialog(WB_Setting_Confirm_C, NewGameConfirmMessage SYS_05BTN_TTL_080, 'NewGame', 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6681 -> @2342 DoesSaveDataExist; true -> @2428 OpenConfirmDialog(WB_Setting_Confirm_C, NewGameConfirmMessage, 'NewGame', 120)"),
                E_p48("wb_title_handlers[0]"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_080"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_title_delete_save",
            "from_state": "title_menu",
            "to_state": "title_confirm_dialogs",
            "trigger": "Button_NewGame_1 (Delete Save Data) pressed",
            "event": "delete_save",
            "guard": "save present (button observed disabled on first run in p02)",
            "guards": ["g_save_data_exists"],
            "action": "WB_Title @6912 OpenConfirmDialog(WB_Setting_Confirm_C, DeleteSaveConfirmMessage SYS_05BTN_TTL_071, 'DeleteSaveData', 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6912 Button_NewGame_1 -> OpenConfirmDialog(WB_Setting_Confirm_C, DeleteSaveConfirmMessage, 'DeleteSaveData', 120)"),
                E_p48("wb_title_handlers[1]"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_071"),
                E_trace("p02 trace seq 49 Title screenshot shows Delete Save Data disabled with no save"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": "Handler bytecode at @6912 opens the confirm dialog unconditionally; p02 shows the button disabled on a first run, so UI enabling of Button_DeleteSaveGame is inferred from p02.",
        },
        {
            "id": "t_title_continue_blocked",
            "from_state": "title_menu",
            "to_state": "title_menu",
            "trigger": "Button_Continue pressed and PrepareNormalContinueFromTitle() returns false",
            "event": "continue",
            "guard": "PrepareNormalContinueFromTitle() == false",
            "guards": ["g_continue_allowed"],
            "action": "pop-flow return; title remains",
            "confidence": "inferred",
            "evidence": [
                E_bytecode("WB_Title @6686 Button_Continue -> @3938 PrepareNormalContinueFromTitle(); false -> pop-flow return"),
                E_p48("wb_title_handlers[2]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_010"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Return/set-lock details are represented in the handler summary; page/lock state left as-is.",
        },
        {
            "id": "t_title_continue",
            "from_state": "title_menu",
            "to_state": "title_transition_continue",
            "trigger": "Button_Continue pressed with prepare normal continue returning true",
            "event": "continue",
            "guard": "DoesSaveDataExist()==true && PrepareNormalContinueFromTitle()==true",
            "guards": ["g_save_data_exists", "g_continue_allowed"],
            "action": "SetMenuInputLocked(true); FadeInV2 1.5 s; bStartNewGame=false; Play Movie OpenDoor; StopAllBGM(3f); FadeOut; RunScriptAsync(CS_Title_Continue); OnCompleted -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?')",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6686 Button_Continue @4020-@4271, @727-@930, @2101-@2120"),
                E_p48("wb_title_handlers[2]"),
                E_script("CS_Title_Continue"),
                E_layout(WB_TITLE, "animations"),
                E_text("UI", "SYS_05BTN_TTL_010"),
            ],
            "open_items": ["p48_o3"],
            "notes": None,
        },
        {
            "id": "t_title_challenge_nosave",
            "from_state": "title_menu",
            "to_state": "title_transition_challenge",
            "trigger": "Button_Challenge pressed with DoesChallengeSaveExist() == false",
            "event": "challenge",
            "guard": "DoesChallengeSaveExist() == false",
            "guards": ["g_challenge_save_exists"],
            "action": "MarkChallengeSeen; ChallengeNewBadge.SetVisibility(1); SetMenuInputLocked(true); bStartNewGame=false; StartChallengeFromTitle",
            "confidence": "inferred",
            "evidence": [
                E_bytecode("WB_Title @8271 Button_Challenge -> @4918 MarkChallengeSeen; ChallengeNewBadge.SetVisibility(1); @4810 DoesChallengeSaveExist false -> @4901 SetMenuInputLocked(true); @3611 bStartNewGame=false; @3345 StartChallengeFromTitle"),
                E_p48("wb_title_handlers[3]"),
                E_layout(WB_TITLE, "widgets"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Handler dispatch confirmed; the StartChallengeFromTitle target block chaining is inferred (p48_o3).",
        },
        {
            "id": "t_title_challenge_choice",
            "from_state": "title_menu",
            "to_state": "title_choice_dialog",
            "trigger": "Button_Challenge pressed with DoesChallengeSaveExist() == true",
            "event": "challenge",
            "guard": "DoesChallengeSaveExist() == true",
            "guards": ["g_challenge_save_exists"],
            "action": "MarkChallengeSeen; badge hidden; GetChallengeContinueLabel + TextConst SYS_05BTN_TTL_000 -> OpenChoiceDialog(WB_ChoiseSimple_C, [label, SYS_05BTN_TTL_000], 'ChallengeChoice', 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8271 -> @4810 true -> @4542 GetChallengeContinueLabel + SYS_05BTN_TTL_000; @4695 OpenChoiceDialog(WB_ChoiseSimple_C, [label, SYS_05BTN_TTL_000], 'ChallengeChoice', 120)"),
                E_p48("wb_title_handlers[3]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_000"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_title_setting",
            "from_state": "title_menu",
            "to_state": "title_settings_menu",
            "trigger": "Button_Setting pressed",
            "event": "setting",
            "guard": None,
            "guards": [],
            "action": "OpenSettingMenu(GetOwningPlayer(), false) @6024; RunSettingMenuScript(self, CS_Title_Settings) @6106",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6691 Button_Setting -> @5970; @6024 OpenSettingMenu(GetOwningPlayer(), false); @6106 RunSettingMenuScript(self, CS_Title_Settings)"),
                E_p48("wb_title_handlers[4]"),
                E_script("CS_Title_Settings"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_020"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_title_exit",
            "from_state": "title_menu",
            "to_state": "title_confirm_dialogs",
            "trigger": "Button_Exit pressed",
            "event": "exit",
            "guard": None,
            "guards": [],
            "action": "OpenConfirmDialog(WB_Setting_Confirm_C, ExitConfirmMessage SYS_05BTN_TTL_090, 'Exit', 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6696 Button_Exit -> OpenConfirmDialog(WB_Setting_Confirm_C, ExitConfirmMessage, 'Exit', 120)"),
                E_p48("wb_title_handlers[5]"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_090"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_title_credits",
            "from_state": "title_menu",
            "to_state": "title_credits_dialog",
            "trigger": "Button_Credits pressed",
            "event": "credits",
            "guard": None,
            "guards": [],
            "action": "OpenCreditsDialog(WB_Credits_C, 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8276 Button_Credits -> OpenCreditsDialog(WB_Credits_C, 120)"),
                E_p48("wb_title_handlers[6]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_061"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_title_link_qq",
            "from_state": "title_menu",
            "to_state": "title_menu",
            "trigger": "Button_QQ pressed",
            "event": "link_qq",
            "guard": None,
            "guards": [],
            "action": "LaunchURL('https://x.com/pukeygoddess')",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6809 Button_QQ -> LaunchURL('https://x.com/pukeygoddess')"),
                E_p48("wb_title_handlers[7]"),
                E_layout(WB_TITLE, "widgets"),
            ],
            "open_items": [],
            "notes": None,
        },
        {
            "id": "t_title_link_discord",
            "from_state": "title_menu",
            "to_state": "title_menu",
            "trigger": "Button_Discord pressed",
            "event": "link_discord",
            "guard": None,
            "guards": [],
            "action": "LaunchURL('https://alliance-arts.co.jp/redirect/whoyou_discord/ ')",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6743 Button_Discord -> LaunchURL('https://alliance-arts.co.jp/redirect/whoyou_discord/ ') (bytecode string carries a trailing space)"),
                E_p48("wb_title_handlers[8]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_040"),
            ],
            "open_items": [],
            "notes": "URL kept verbatim including the trailing space observed in bytecode.",
        },
        {
            "id": "t_title_link_x",
            "from_state": "title_menu",
            "to_state": "title_menu",
            "trigger": "Button_X pressed",
            "event": "link_x",
            "guard": None,
            "guards": [],
            "action": "LaunchURL('https://steamcommunity.com/app/4150720/discussions/')",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @6848 Button_X -> LaunchURL('https://steamcommunity.com/app/4150720/discussions/')"),
                E_p48("wb_title_handlers[9]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_050"),
            ],
            "open_items": [],
            "notes": None,
        },
        {
            "id": "t_title_link_streamguide",
            "from_state": "title_menu",
            "to_state": "title_menu",
            "trigger": "Button_StreamGuide pressed",
            "event": "link_streamguide",
            "guard": None,
            "guards": [],
            "action": "LaunchURL('https://alliance-arts.co.jp/news-detail/2793/')",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8716 Button_StreamGuide -> LaunchURL('https://alliance-arts.co.jp/news-detail/2793/')"),
                E_p48("wb_title_handlers[10]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_063"),
            ],
            "open_items": [],
            "notes": None,
        },
        # ---- Confirm dialog results ----
        {
            "id": "t_confirm_cancelled",
            "from_state": "title_confirm_dialogs",
            "to_state": "title_menu",
            "trigger": "OnConfirmDialogResult with bConfirmed == false",
            "event": "confirm_result",
            "guard": "bConfirmed == false",
            "guards": ["g_confirm_confirmed"],
            "action": "return; no save deletion, no transition",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult: if !bConfirmed -> return"),
                E_p48("wb_title_handlers[12]"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_090"),
            ],
            "open_items": [],
            "notes": None,
        },
        {
            "id": "t_confirm_newgame",
            "from_state": "title_confirm_dialogs",
            "to_state": "title_difficulty_select",
            "trigger": "OnConfirmDialogResult(bConfirmed=true, RequestId='NewGame')",
            "event": "confirm_result",
            "guard": "bConfirmed && RequestId == 'NewGame'",
            "guards": ["g_confirm_confirmed", "g_request_id_newgame"],
            "action": "WB_Title @8063 OpenDifficultySelect(WB_DifficultySelect_C, 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult RequestId 'NewGame' -> @8063 OpenDifficultySelect(WB_DifficultySelect_C, 120)"),
                E_p48("wb_title_handlers[12]"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_080"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_confirm_exit",
            "from_state": "title_confirm_dialogs",
            "to_state": "title_transition_exit",
            "trigger": "OnConfirmDialogResult(bConfirmed=true, RequestId='Exit')",
            "event": "confirm_result",
            "guard": "bConfirmed && RequestId == 'Exit'",
            "guards": ["g_confirm_confirmed", "g_request_id_exit"],
            "action": "WB_Title @8144 Start Quit -> @8179 goto @7747 (lock, FadeInV2 1.5 s, StopAllBGM(3f), FadeOut, CS_Title_Exit, QuitGame)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult RequestId 'Exit' -> @8144 Start Quit -> @8179 -> @7747"),
                E_p48("wb_title_handlers[12]"),
                E_script("CS_Title_Exit"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_090"),
            ],
            "open_items": [],
            "notes": None,
        },
        {
            "id": "t_confirm_challenge_newgame",
            "from_state": "title_confirm_dialogs",
            "to_state": "title_transition_challenge",
            "trigger": "OnConfirmDialogResult(bConfirmed=true, RequestId='ChallengeNewGame')",
            "event": "confirm_result",
            "guard": "bConfirmed && RequestId == 'ChallengeNewGame'",
            "guards": ["g_confirm_confirmed", "g_request_id_challenge_newgame"],
            "action": "StartChallengeNewGame @7992 -> @8301 goto @4901 (SetMenuInputLocked(true), bStartNewGame=false, StartChallengeFromTitle path)",
            "confidence": "inferred",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult RequestId 'ChallengeNewGame' -> @7992 StartChallengeNewGame -> @8301 goto @4901"),
                E_p48("wb_title_handlers[12]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_081"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Block chaining into StartChallengeFromTitle is inferred (p48_o3).",
        },
        {
            "id": "t_confirm_delete_save",
            "from_state": "title_confirm_dialogs",
            "to_state": "title_menu",
            "trigger": "OnConfirmDialogResult(bConfirmed=true, RequestId='DeleteSaveData' or any other non-special request)",
            "event": "confirm_result",
            "guard": "bConfirmed && RequestId not in {'NewGame','Exit','ChallengeNewGame'}",
            "guards": ["g_confirm_confirmed", "g_request_id_delete_or_other"],
            "action": "@2501 GetGameInstanceSubsystem(BCS_UserSettingsSubsystem).DeleteSavedLanguage() @2531; @2563 Clear SaveData() (DeleteSaveData -> refresh Button_Continue + RefreshChallengeButton); @2607 PlayManagedSE(ClickButton_Important, 'None')",
            "confidence": "inferred",
            "evidence": [
                E_bytecode("WB_Title @7926-@8158 OnConfirmDialogResult other RequestId -> @2501 DeleteSavedLanguage; @2563 Clear SaveData; @2607 PlayManagedSE(ClickButton_Important, 'None'); Clear SaveData function refresh Continue + Challenge"),
                E_function("settings_delete_lang"),
                E_function("p48_settings_delete_lang_thunk"),
                E_p48("wb_title_handlers[12]"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_071"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Order of DeleteSavedLanguage, Clear SaveData and AsyncSaveData interactions is open (p48_o3); p48 states no AsyncSaveData on this path.",
        },
        # ---- Choice dialog results ----
        {
            "id": "t_choice_continue_challenge",
            "from_state": "title_choice_dialog",
            "to_state": "title_transition_challenge",
            "trigger": "OnChoiceDialogResult(RequestId='ChallengeChoice', ChoiceIndex=1)",
            "event": "choice_result",
            "guard": "RequestId == 'ChallengeChoice' && ChoiceIndex == 1",
            "guards": ["g_choice_request_id_match", "g_choice_index_1"],
            "action": "StartChallengeContinue -> PlayManagedSE(DoorBell); SetMenuInputLocked(true); bStartNewGame=false; PrepareChallengeContinueFromTitle; false -> SetMenuInputLocked(false); true -> FadeInV2 1.5 s; OpenDoor; CS_Title_Continue; OnCompleted -> GetChallengeStartMapOptions -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options)",
            "confidence": "inferred",
            "evidence": [
                E_bytecode("WB_Title @8429 OnChoiceDialogResult RequestId 'ChallengeChoice' ChoiceIndex==1 -> @8529 StartChallengeContinue; @8306-@8423; @4742 bStartNewGame=false; @4276 PrepareChallengeContinueFromTitle; @4362 FadeInV2 1.5 s; @2757 OpenDoor; @2972 RunScriptAsync(CS_Title_Continue); @3719-@3818 GetChallengeStartMapOptions -> OpenLevelBySoftObjectPtr"),
                E_p48("wb_title_handlers[13]"),
                E_script("CS_Title_Continue"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_000"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Choice dispatch and block actions confirmed from handler summary; push/pop CFG chaining and GetChallengeStartMapOptions value are open (p48_o3).",
        },
        {
            "id": "t_choice_newgame",
            "from_state": "title_choice_dialog",
            "to_state": "title_confirm_dialogs",
            "trigger": "OnChoiceDialogResult(RequestId='ChallengeChoice', ChoiceIndex=2)",
            "event": "choice_result",
            "guard": "RequestId == 'ChallengeChoice' && ChoiceIndex == 2",
            "guards": ["g_choice_request_id_match", "g_choice_index_2"],
            "action": "MakeLiteralText(SYS_05BTN_TTL_081) -> OpenConfirmDialog(WB_Setting_Confirm_C, text, 'ChallengeNewGame', 120)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8429 OnChoiceDialogResult ChoiceIndex==2 -> @8588 MakeLiteralText(SYS_05BTN_TTL_081) -> @8669 OpenConfirmDialog(WB_Setting_Confirm_C, text, 'ChallengeNewGame', 120)"),
                E_p48("wb_title_handlers[13]"),
                E_layout(WB_TITLE, "defaults"),
                E_text("UI", "SYS_05BTN_TTL_081"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": None,
        },
        {
            "id": "t_choice_dismissed",
            "from_state": "title_choice_dialog",
            "to_state": "title_menu",
            "trigger": "OnChoiceDialogResult with RequestId != 'ChallengeChoice'",
            "event": "choice_result",
            "guard": "RequestId != 'ChallengeChoice'",
            "guards": ["g_choice_request_id_match"],
            "action": "return",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8429 OnChoiceDialogResult RequestId 'ChallengeChoice' else return"),
                E_p48("wb_title_handlers[13]"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_000"),
            ],
            "open_items": [],
            "notes": None,
        },
        # ---- Difficulty and transition completion ----
        {
            "id": "t_difficulty_selected",
            "from_state": "title_difficulty_select",
            "to_state": "title_transition_newgame",
            "trigger": "OnDifficultySelected(Difficulty) callback",
            "event": "difficulty_selected",
            "guard": None,
            "guards": [],
            "action": "StartNewGameWithDifficulty(Difficulty); Start New Game; SetMenuInputLocked(true); PlayManagedSE(DoorBell); AsyncSaveData; bStartNewGame=true; FadeInV2 1.5 s; OpenDoor; FadeOut; RunScriptAsync(CS_Title_NewGame)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8185 OnDifficultySelected(Difficulty) -> StartNewGameWithDifficulty -> @8164 Start New Game -> @7731 -> @5033 PlayManagedSE(DoorBell), @5180 AsyncSaveData, @5252 bStartNewGame=true, @5286 FadeInV2 1.5 s, @5449 OpenDoor, @5463 FadeOut, @5597 RunScriptAsync(CS_Title_NewGame)"),
                E_p48("wb_title_handlers[11]"),
                E_script("CS_Title_NewGame"),
                E_layout(WB_TITLE, "widgets"),
                E_text("System", "SYS_NEWGAME_000"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md (live capture observed difficulty -> event-scene cutscene after New Game)"),
            ],
            "open_items": ["p48_o3"],
            "notes": None,
        },
        {
            "id": "t_newgame_load",
            "from_state": "title_transition_newgame",
            "to_state": "main_game_level",
            "trigger": "CS_Title_NewGame OnCompleted",
            "event": "script_completed",
            "guard": None,
            "guards": [],
            "action": "OnCompleted @1916 -> @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?')",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title OnCompleted_FCE6... @1916 -> @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?')"),
                E_p48("wb_title_handlers[11]"),
                E_script("CS_Title_NewGame"),
                E_config("maps.main_game_map"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md (live capture New Game -> cutscene/gameplay)"),
            ],
            "open_items": [],
            "notes": None,
        },
        {
            "id": "t_continue_load",
            "from_state": "title_transition_continue",
            "to_state": "main_game_level",
            "trigger": "CS_Title_Continue OnCompleted",
            "event": "script_completed",
            "guard": None,
            "guards": [],
            "action": "OnCompleted @2101 -> @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?')",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title OnCompleted_83CD... @2101 -> @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=Continue?')"),
                E_p48("wb_title_handlers[2]"),
                E_script("CS_Title_Continue"),
                E_config("maps.main_game_map"),
            ],
            "open_items": [],
            "notes": None,
        },
        {
            "id": "t_challenge_load",
            "from_state": "title_transition_challenge",
            "to_state": "main_game_level",
            "trigger": "Challenge start/continue path completes (CS_Title_Continue OnCompleted or StartChallengeFromTitle continuation)",
            "event": "script_completed",
            "guard": None,
            "guards": [],
            "action": "OnCompleted @3719 -> @3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options); StartChallengeFromTitle path chaining is open (p48_o3)",
            "confidence": "inferred",
            "evidence": [
                E_bytecode("WB_Title @3719 OnCompleted_640F... -> @3768 GetChallengeStartMapOptions -> @3818 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options); @3345 StartChallengeFromTitle"),
                E_p48("wb_title_handlers[3]"),
                E_p48("wb_title_handlers[13]"),
                E_script("CS_Title_Continue"),
                E_config("maps.main_game_map"),
            ],
            "open_items": ["p48_o3"],
            "notes": "TravelOptions come from GetChallengeStartMapOptions; the concrete option string is not recovered.",
        },
        {
            "id": "t_exit_quit",
            "from_state": "title_transition_exit",
            "to_state": "quit_game",
            "trigger": "CS_Title_Exit OnCompleted",
            "event": "script_completed",
            "guard": None,
            "guards": [],
            "action": "OnCompleted @2287 -> @2306 QuitGame(self, NoObject, 0, false)",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title OnCompleted_3252... @2287 -> @2306 QuitGame(self, NoObject, 0, false)"),
                E_p48("wb_title_handlers[5]"),
                E_script("CS_Title_Exit"),
                E_layout(WB_TITLE, "widgets"),
                E_text("UI", "SYS_05BTN_TTL_030"),
            ],
            "open_items": [],
            "notes": None,
        },
    ]


# ---------------------------------------------------------------------------
# Guards
# ---------------------------------------------------------------------------

def build_guards() -> list[dict]:
    return [
        {
            "id": "g_should_play_boot_flow",
            "expression": "UBCS_BootFlowSubsystem::ShouldPlayBootFlow(self) == true",
            "kind": "boolean_call",
            "description": "Result of Boot.umap ShouldPlayBootFlow(self); true selects first-language-select/boot notice, false skips directly to ShowTitle.",
            "evaluated_in": ["boot_beginplay", "t_boot_begin_gate_true", "t_boot_begin_gate_false"],
            "guards_combined": ["g_boot_flow_from_menu", "g_boot_flow_first_play", "g_boot_flow_token_match"],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootflow_should_thunk"),
                E_function("bootflow_should_impl"),
                E_function("bootflow_gate"),
                E_bytecode("Boot.umap ReceiveBeginPlay @1229 Call ShouldPlayBootFlow; @1250 branch; true @575, false @1269"),
                E_p48("boot_umap_graph.nodes[0]"),
            ],
            "open_items": ["p48_o1"],
        },
        {
            "id": "g_boot_flow_from_menu",
            "expression": "stricmp(ExtractOption(WorldStartupOptions, 'From'), 'Menu') == 0 -> gate returns false",
            "kind": "string_compare_ignore_case",
            "description": "If the world/startup option string contains From=Menu (case-insensitive), ShouldPlayBootFlow returns false immediately, bypassing language select and boot notice.",
            "evaluated_in": ["boot_beginplay", "t_boot_begin_gate_false"],
            "guards_combined": ["g_should_play_boot_flow"],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootflow_gate"),
                E_function("p48_helper_option_extract"),
                E_function("p48_helper_stricmp"),
                E_string("name_from_utf16"),
                E_string("name_menu_utf16"),
                E_inst("0x144e47d70", "gate entry; From option read from [[ctx+0x1a8]+0x2a8/+0x2b0]"),
            ],
            "open_items": [],
        },
        {
            "id": "g_boot_flow_token_match",
            "expression": "stricmp(saved_token_fstring([subsys+0x38]/[+0x40]), FName::ToString([[GetDefault<UBCS_DeveloperSettings_UserSettings>+0x118]+0x270])) == 0",
            "kind": "string_compare_ignore_case",
            "description": "Replay-token comparison: compares the subsystem's saved token FString with the developer-settings FName converted to FString. Token name and population are open (p48_o1).",
            "evaluated_in": ["boot_beginplay", "t_boot_begin_gate_false"],
            "guards_combined": ["g_boot_flow_first_play", "g_should_play_boot_flow"],
            "confidence": "confirmed_code_value_open",
            "evidence": [
                E_function("bootflow_gate"),
                E_function("p48_helper_fname_tostring"),
                E_function("p48_helper_stricmp"),
                E_function("p48_helper_devsettings_get"),
                E_pseudo("0x144e47d70: token=FName::ToString([[0x144cec630+0x118]+0x270]); match = stricmp(saved, token)==0"),
                E_p48("open_questions[p48_o1]"),
                E_string_va("0x147869dd0", "candidate FName 'SkipBootFlow' (p48_o1; not confirmed as the +0x270 property)"),
            ],
            "open_items": ["p48_o1"],
        },
        {
            "id": "g_boot_flow_first_play",
            "expression": "byte[subsys+0x48] == 0",
            "kind": "byte_flag",
            "description": "Runtime flag byte at BCS_BootFlowSubsystem+0x48; HasPlayedBootFlow thunk 0x144ccf540 returns this byte. On a fresh process it is 0, so the gate returns true and sets it to 1.",
            "evaluated_in": ["boot_beginplay", "t_boot_begin_gate_true", "t_boot_begin_gate_false"],
            "guards_combined": ["g_boot_flow_token_match", "g_should_play_boot_flow"],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootflow_gate"),
                E_function("bootflow_has_played_thunk"),
                E_p48("functions[bootflow_gate]"),
            ],
            "open_items": ["p48_o1"],
        },
        {
            "id": "g_has_played_boot_flow_flag",
            "expression": "bool HasPlayedBootFlow() == byte[subsys+0x48]",
            "kind": "byte_flag",
            "description": "HasPlayedBootFlow thunk simply returns the byte at subsystem+0x48; no save-file read occurs in this function.",
            "evaluated_in": ["boot_beginplay"],
            "guards_combined": ["g_boot_flow_first_play"],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootflow_has_played_thunk"),
                E_p48("functions[bootflow_has_played]"),
            ],
            "open_items": ["p48_o1"],
        },
        {
            "id": "g_needs_first_language_select",
            "expression": "NeedsFirstLanguageSelect(): NoLanguageSelect == true -> false; else return (saved_language_num [settings+0x70] <= 1), i.e. saved-language FString [settings+0x68] is empty/unset",
            "kind": "boolean_call",
            "description": "UBCS_UserSettingsSubsystem::NeedsFirstLanguageSelect (impl 0x144dc0750, thunk 0x144d35a80): if config bool NoLanguageSelect is true returns false; otherwise loads dword [this+0x70] and returns it <= 1. Verified disassembly: [this+0x68] is an FString (settings_apply_lang_entry 0x144dc1987 assigns an FString via 0x14115f950 to this+0x68; settings_delete_lang_impl 0x144dbd7d6 resets the FString at this+0x68), so +0x70 is its Num: <= 1 means no saved language yet -> needs first language select.",
            "evaluated_in": ["language_select", "t_lang_bypass_immediate"],
            "guards_combined": ["g_no_language_select_config"],
            "confidence": "confirmed",
            "evidence": [
                E_function("settings_needs_lang"),
                E_function("p48_settings_needs_lang_thunk"),
                E_function("settings_apply_lang_entry"),
                E_function("settings_delete_lang"),
                E_function("settings_save_lang"),
                E_string("name_no_language_select_utf16"),
                E_inst("0x144dc0779", "cmp [rbx+0x70],1; setle al"),
                E_inst("0x144dc1987", "lea rcx,[rsi+0x68]; mov rdx,rdi; call 0x14115f950 (FString::operator= saved-language at +0x68)"),
                E_inst("0x144dbd7d6", "add rcx,0x68; xor edx,edx; call 0x141178ab0 (FString reset on DeleteSavedLanguage)"),
                E_inst("0x144dc19c6", "cmp dword ptr [rcx+0x70],1; jg return (SaveCurrentLanguageIfNotSaved skips if already set)"),
            ],
            "open_items": ["p03_o4_user_settings_defaults"],
        },
        {
            "id": "g_no_language_select_config",
            "expression": "bool NoLanguageSelect == true -> NeedsFirstLanguageSelect() false",
            "kind": "config_bool",
            "description": "Developer-settings bool read by name 'NoLanguageSelect' (0x14793abc0) via 0x1412d38c0 inside 0x144dc0750. Default value is open (p03_o4).",
            "evaluated_in": ["language_select", "t_lang_bypass_immediate"],
            "guards_combined": ["g_needs_first_language_select"],
            "confidence": "confirmed_code_default_open",
            "evidence": [
                E_function("settings_needs_lang"),
                E_string("name_no_language_select_utf16"),
                E_p48("functions[settings_needs_lang_impl]"),
            ],
            "open_items": ["p03_o4_user_settings_defaults"],
        },
        {
            "id": "g_langselect_decided_guard",
            "expression": "byte[async+0x6c] == 0",
            "kind": "byte_flag",
            "description": "Decision guard on UBCS_AsyncAction_FirstLanguageSelect (+0x6c). HandleLanguageDecided sets it to 1 after unbinding/clearing timer and before virtual +0x2b8; timeout path fires while still 0.",
            "evaluated_in": ["language_select", "t_lang_decided", "t_lang_timeout"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_function("langselect_decided_impl"),
                E_function("langselect_show_impl"),
                E_p48("functions[langselect_decided_impl]"),
            ],
            "open_items": ["p48_o4"],
        },
        {
            "id": "g_boot_notice_auto_advance",
            "expression": "BootNoticeAutoAdvance == true && byte[this+0x37d] == 0",
            "kind": "config_bool",
            "description": "If developer-settings bool BootNoticeAutoAdvance is true, BeginLogoMovie (0x144e48530) unlinks the end delegate, closes the player, disables Skip and immediately dispatches finish. p02 live run displayed the logo video and Skip, so the default/observed behavior was false despite boot_config.json notice_auto_advance=true prior projection.",
            "evaluated_in": ["boot_notice_logo", "t_notice_autoadvance"],
            "guards_combined": ["g_notice_finish_once"],
            "confidence": "confirmed_code_default_open_p02_observed_false",
            "evidence": [
                E_function("bootnotice_begin_impl"),
                E_function("bootnotice_init"),
                E_string("name_boot_notice_autoadvance_utf16"),
                E_config("notice_auto_advance"),
                E_trace("p02 trace seq 28/35/42 show logo video frames and Skip button"),
            ],
            "open_items": ["p48_o2", "p03_o4_user_settings_defaults"],
        },
        {
            "id": "g_notice_entry_latch",
            "expression": "byte[this+0x37c] == 0 (entry), set to 1 on begin; skip handler requires != 0",
            "kind": "byte_flag",
            "description": "BCS_BootNoticeWidget entry latch written by BeginLogoMovie; Skip handler 0x144e48b80 only dispatches when it is non-zero.",
            "evaluated_in": ["boot_notice_logo", "t_notice_natural_end", "t_notice_skip"],
            "guards_combined": ["g_notice_finish_once"],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_begin_impl"),
                E_function("bootnotice_skip_handler"),
                E_function("bootnotice_cdo_ctor"),
            ],
            "open_items": ["p48_o2"],
        },
        {
            "id": "g_notice_finish_once",
            "expression": "byte[this+0x37d] == 0 (first finish), set to 1 by finish",
            "kind": "byte_flag",
            "description": "BCS_BootNoticeWidget one-shot finish guard checked by BeginLogoMovie/autoadvance, natural end, skip, and null-player paths in common finish 0x144e48770.",
            "evaluated_in": ["boot_notice_logo", "t_notice_natural_end", "t_notice_skip", "t_notice_autoadvance", "t_notice_null_player"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_common_finish"),
                E_function("bootnotice_finish_helper"),
                E_function("bootnotice_begin_impl"),
            ],
            "open_items": ["p48_o2"],
        },
        {
            "id": "g_logo_rule_ja",
            "expression": "culture.StartsWith('ja', ignore-case mode=1, count=2) -> LogoMovieJP [+0x348]",
            "kind": "culture_prefix",
            "description": "GetLocalizedLogoMovie first rule: case-insensitive 'ja' prefix selects LogoMovieJP; disassembly 0x144e48953 sets r9d=1 (case-insensitive mode).",
            "evaluated_in": ["boot_notice_logo"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_localized_movie"),
                E_string("lang_ja_utf16"),
                E_function("p48_helper_startswith"),
                E_inst("0x144e48953", "mov r9d,1; lea rdx,'ja'; mov r8d,2; call StartsWith"),
            ],
            "open_items": [],
        },
        {
            "id": "g_logo_rule_sc",
            "expression": "culture.StartsWith('zh-Hans', ignore-case mode=1, count=7) || stricmp(culture,'zh-CN')==0 || stricmp(culture,'zh-SG')==0 -> LogoMovieSC [+0x358]",
            "kind": "culture_prefix",
            "description": "Second rule selects LogoMovieSC for zh-Hans prefix (case-insensitive) or exact zh-CN / zh-SG (case-insensitive). zh-Hant is deliberately not matched and falls back to EN.",
            "evaluated_in": ["boot_notice_logo"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_localized_movie"),
                E_string("lang_zh_hans_utf16"),
                E_string("lang_zh_cn_utf16"),
                E_string("lang_zh_sg_utf16"),
                E_function("p48_helper_startswith"),
                E_function("p48_helper_stricmp"),
                E_inst("0x144e4897d", "mov r9d,1; 'zh-Hans' count 7; StartsWith mode 1"),
                E_inst("0x144e4899e", "stricmp candidates against 'zh-CN' and 'zh-SG'"),
            ],
            "open_items": [],
        },
        {
            "id": "g_logo_rule_en_fallback",
            "expression": "otherwise or null result -> LogoMovieEN [+0x350]",
            "kind": "culture_fallback",
            "description": "All other cultures (en, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th) and null results select LogoMovieEN.",
            "evaluated_in": ["boot_notice_logo"],
            "guards_combined": ["g_logo_rule_ja", "g_logo_rule_sc"],
            "confidence": "confirmed",
            "evidence": [
                E_function("bootnotice_localized_movie"),
                E_inst("0x144e489ed", "mov rbx,[rdi+0x350] fallback EN"),
                E_config("logo_variant_for_language"),
            ],
            "open_items": [],
        },
        {
            "id": "g_save_data_exists",
            "expression": "BCS_PlayerProgressSubsystem::DoesSaveDataExist()",
            "kind": "boolean_call",
            "description": "Save-data existence check used by Button_NewGame (confirm vs difficulty select) and Construct (Continue enabled state). Save slot/filename mapping is open (b18 u4).",
            "evaluated_in": ["title_menu", "t_title_newgame_nosave", "t_title_newgame_hassave", "t_title_delete_save", "t_title_continue"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @2342 DoesSaveDataExist (Button_NewGame); @7541 DoesSaveDataExist -> Button_Continue.SetIsEnabled (Construct)"),
                E_p48("wb_title_handlers[0]"),
                E_p48("wb_title_other_facts.construct"),
                E_b18("questions[u4]"),
            ],
            "open_items": ["p03_o4_user_settings_defaults"],
        },
        {
            "id": "g_challenge_save_exists",
            "expression": "DoesChallengeSaveExist()",
            "kind": "boolean_call",
            "description": "Challenge save existence check in Button_Challenge: false -> StartChallengeFromTitle directly; true -> choice dialog (continue challenge / new challenge).",
            "evaluated_in": ["title_menu", "t_title_challenge_nosave", "t_title_challenge_choice"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @4810 DoesChallengeSaveExist? false -> @4901; true -> @4542 choice dialog"),
                E_p48("wb_title_handlers[3]"),
            ],
            "open_items": ["p48_o3"],
        },
        {
            "id": "g_continue_allowed",
            "expression": "BCS_PlayerProgressSubsystem::PrepareNormalContinueFromTitle()",
            "kind": "boolean_call",
            "description": "PrepareNormalContinueFromTitle returns false -> pop-flow return (title remains); true -> lock menu input and run CS_Title_Continue transition.",
            "evaluated_in": ["title_menu", "t_title_continue_blocked", "t_title_continue", "title_transition_continue"],
            "guards_combined": ["g_save_data_exists"],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @3938 PrepareNormalContinueFromTitle(); false -> return; true -> @4020 ..."),
                E_p48("wb_title_handlers[2]"),
            ],
            "open_items": ["p48_o3"],
        },
        {
            "id": "g_confirm_confirmed",
            "expression": "bConfirmed == true",
            "kind": "callback_bool",
            "description": "OnConfirmDialogResult guard: false returns immediately without action; true dispatches on RequestId.",
            "evaluated_in": ["title_confirm_dialogs", "t_confirm_cancelled", "t_confirm_newgame", "t_confirm_exit", "t_confirm_challenge_newgame", "t_confirm_delete_save"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult: if !bConfirmed -> return"),
                E_p48("wb_title_handlers[12]"),
            ],
            "open_items": [],
        },
        {
            "id": "g_request_id_newgame",
            "expression": "RequestId == 'NewGame'",
            "kind": "string_equality",
            "description": "Confirmed NewGame dialog (message SYS_05BTN_TTL_080) opens difficulty select.",
            "evaluated_in": ["title_confirm_dialogs", "t_confirm_newgame"],
            "guards_combined": ["g_confirm_confirmed"],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult RequestId 'NewGame' -> @8063 OpenDifficultySelect(WB_DifficultySelect_C, 120)"),
                E_p48("wb_title_handlers[12]"),
                E_text("UI", "SYS_05BTN_TTL_080"),
            ],
            "open_items": [],
        },
        {
            "id": "g_request_id_exit",
            "expression": "RequestId == 'Exit'",
            "kind": "string_equality",
            "description": "Confirmed Exit dialog (message SYS_05BTN_TTL_090) starts the quit transition.",
            "evaluated_in": ["title_confirm_dialogs", "t_confirm_exit"],
            "guards_combined": ["g_confirm_confirmed"],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult RequestId 'Exit' -> @8144 Start Quit"),
                E_p48("wb_title_handlers[12]"),
                E_text("UI", "SYS_05BTN_TTL_090"),
            ],
            "open_items": [],
        },
        {
            "id": "g_request_id_challenge_newgame",
            "expression": "RequestId == 'ChallengeNewGame'",
            "kind": "string_equality",
            "description": "Confirmed challenge overwrite dialog (message SYS_05BTN_TTL_081) calls StartChallengeNewGame -> StartChallengeFromTitle path.",
            "evaluated_in": ["title_confirm_dialogs", "t_confirm_challenge_newgame"],
            "guards_combined": ["g_confirm_confirmed"],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @7926 OnConfirmDialogResult RequestId 'ChallengeNewGame' -> @7992 StartChallengeNewGame -> @8301 goto @4901"),
                E_p48("wb_title_handlers[12]"),
                E_text("UI", "SYS_05BTN_TTL_081"),
            ],
            "open_items": ["p48_o3"],
        },
        {
            "id": "g_request_id_delete_or_other",
            "expression": "RequestId not in {'NewGame','Exit','ChallengeNewGame'} (DeleteSaveData or other)",
            "kind": "string_dispatch_else",
            "description": "Confirmed DeleteSaveData (or any other RequestId) calls DeleteSavedLanguage, Clear SaveData, refreshes Continue/Challenge buttons and plays ClickButton_Important SE.",
            "evaluated_in": ["title_confirm_dialogs", "t_confirm_delete_save"],
            "guards_combined": ["g_confirm_confirmed"],
            "confidence": "confirmed_dispatch_order_open",
            "evidence": [
                E_bytecode("WB_Title @7926-@8158 other RequestId -> @2501 DeleteSavedLanguage; @2563 Clear SaveData; @2607 PlayManagedSE(ClickButton_Important,'None')"),
                E_p48("wb_title_handlers[12]"),
                E_text("UI", "SYS_05BTN_TTL_071"),
            ],
            "open_items": ["p48_o3"],
        },
        {
            "id": "g_choice_request_id_match",
            "expression": "RequestId == 'ChallengeChoice'",
            "kind": "string_equality",
            "description": "OnChoiceDialogResult ignores any RequestId other than 'ChallengeChoice'.",
            "evaluated_in": ["title_choice_dialog", "t_choice_continue_challenge", "t_choice_newgame", "t_choice_dismissed"],
            "guards_combined": [],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8429 OnChoiceDialogResult RequestId 'ChallengeChoice' else return"),
                E_p48("wb_title_handlers[13]"),
            ],
            "open_items": [],
        },
        {
            "id": "g_choice_index_1",
            "expression": "ChoiceIndex == 1",
            "kind": "int_equality",
            "description": "Choice 1 continues challenge: StartChallengeContinue, PlayManagedSE(DoorBell), lock, PrepareChallengeContinueFromTitle, CS_Title_Continue, GetChallengeStartMapOptions -> OpenLevel.",
            "evaluated_in": ["title_choice_dialog", "t_choice_continue_challenge"],
            "guards_combined": ["g_choice_request_id_match"],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8429 OnChoiceDialogResult ChoiceIndex==1 -> @8529 StartChallengeContinue ..."),
                E_p48("wb_title_handlers[13]"),
            ],
            "open_items": ["p48_o3"],
        },
        {
            "id": "g_choice_index_2",
            "expression": "ChoiceIndex == 2",
            "kind": "int_equality",
            "description": "Choice 2 opens the ChallengeNewGame confirm dialog with text SYS_05BTN_TTL_081.",
            "evaluated_in": ["title_choice_dialog", "t_choice_newgame"],
            "guards_combined": ["g_choice_request_id_match"],
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("WB_Title @8429 OnChoiceDialogResult ChoiceIndex==2 -> @8588 MakeLiteralText(SYS_05BTN_TTL_081) -> @8669 OpenConfirmDialog(...,'ChallengeNewGame',120)"),
                E_p48("wb_title_handlers[13]"),
                E_text("UI", "SYS_05BTN_TTL_081"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
        },
    ]


# ---------------------------------------------------------------------------
# Timers and timed animations
# ---------------------------------------------------------------------------

def build_timers() -> list[dict]:
    return [
        {
            "id": "timer_language_select_timeout",
            "owner": "UBCS_AsyncAction_FirstLanguageSelect (class 0x144cc65a0)",
            "kind": "timeout_ms",
            "value_ms": 10000,
            "value_seconds": 10.0,
            "source": "Boot.umap @575 ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000) stores timeout at [async+0x68]; SetWidgetTimeout 0x143dc4f40; timer handle at +0x30 cleared by 0x144c98020.",
            "confidence": "value_confirmed_callback_open",
            "evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @575 ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000)"),
                E_function("langselect_show_impl"),
                E_function("langselect_activate"),
                E_function("langselect_decided_impl"),
                E_p48("open_questions[p48_o4]"),
            ],
            "open_items": ["p48_o4", "p48_o5"],
            "notes": "Auto-decided language on timeout is unresolved (p48_o4).",
        },
        {
            "id": "timer_notice_hold",
            "owner": "BCS_BootNoticeWidget CDO",
            "kind": "cdo_float_seconds",
            "property": "HoldTime",
            "offset": "0x338",
            "value_seconds": 5.0,
            "raw_imm": "0x40a00000",
            "insn_va": "0x144cc9244",
            "confidence": "value_confirmed_semantics_open",
            "evidence": [
                E_inst("0x144cc9244", "mov dword ptr [rbx+0x338], 0x40a00000"),
                E_function("bootnotice_cdo_ctor"),
                E_p48("cdo_defaults.fields.HoldTime"),
            ],
            "open_items": ["p48_o2"],
            "notes": "HoldTime 5.0 s vs Start_INST 4.5 s hold: whether counted from begin or fade-in end is open (p48_o2).",
        },
        {
            "id": "timer_notice_fade_in_end",
            "owner": "BCS_BootNoticeWidget CDO",
            "kind": "cdo_float_seconds",
            "property": "FadeInEndTime",
            "offset": "0x33c",
            "value_seconds": 0.5,
            "raw_imm": "0x3f000000",
            "insn_va": "0x144cc92b1",
            "confidence": "value_confirmed",
            "evidence": [
                E_inst("0x144cc92b1", "mov dword ptr [rbx+0x33c], 0x3f000000"),
                E_function("bootnotice_cdo_ctor"),
                E_p48("cdo_defaults.fields.FadeInEndTime"),
            ],
            "open_items": ["p48_o2"],
        },
        {
            "id": "timer_notice_min_input",
            "owner": "BCS_BootNoticeWidget CDO",
            "kind": "cdo_float_seconds",
            "property": "MinInputTime",
            "offset": "0x340",
            "value_seconds": 0.5,
            "raw_imm": "0x3f000000",
            "insn_va": "0x144cc92bb",
            "confidence": "value_confirmed",
            "evidence": [
                E_inst("0x144cc92bb", "mov dword ptr [rbx+0x340], 0x3f000000"),
                E_function("bootnotice_cdo_ctor"),
                E_p48("cdo_defaults.fields.MinInputTime"),
            ],
            "open_items": ["p48_o2"],
        },
        {
            "id": "timer_start_animation",
            "owner": "WB_Boot UMG animation Start_INST",
            "kind": "umg_animation",
            "playback_range_ticks": [0, 330001],
            "display_rate": "20/1",
            "ticks_per_second_assumed": 60000,
            "derived_seconds": 5.5,
            "derived_key_times_seconds": {
                "start": 0.0,
                "fade_in_end": 0.5,
                "fade_out_start": 5.0,
                "end_exclusive": 5.5000167,
            },
            "derived_segments_seconds": {"fade_in": 0.5, "hold": 4.5, "fade_out": 0.5},
            "confidence": "layout_confirmed",
            "evidence": [
                E_layout(LAYOUT_PATHS["WB_Boot"], "animations[Start_INST]"),
                E_layout(LAYOUT_PATHS["WB_Boot"], "animation_tracks[Start_INST]"),
                E_config("notice_timeline"),
                E_b18("questions[u2]"),
            ],
            "open_items": ["p48_o2"],
            "notes": "Range 0..330001 ticks is Exclusive at end_frame; opacity/Fam keys at 0/30000/300000/330000 ticks per boot_config notice_timeline.",
        },
        {
            "id": "timer_fam_clip",
            "owner": "WB_Boot FamMediaPlayer animation T_FAM_STANDBY_A_TYPEC_07",
            "kind": "media_clip_seconds",
            "value_seconds": 1.0,
            "confidence": "config_prior_projection",
            "evidence": [
                E_config("notice_timeline"),
                E_layout(LAYOUT_PATHS["WB_Boot"], "defaults.FamMediaSource"),
            ],
            "open_items": ["p48_o2"],
            "notes": "1.0 s comes from b18/boot_config notice_timeline.fam_clip_seconds; raw media clip duration not re-probed by p03.",
        },
        {
            "id": "timer_title_show_delay",
            "owner": "Boot.umap ExecuteUbergraph_Boot ShowTitle @1729",
            "kind": "delay_seconds",
            "value_seconds": 0.2,
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @1729 Delay(0.2 s) -> @15 RemoveFromParent(WB_Boot), Create(WB_Title_C)"),
                E_p48("boot_umap_graph.nodes[4]"),
            ],
            "open_items": ["p48_o3"],
        },
        {
            "id": "timer_title_construct_fadein_call",
            "owner": "WB_Title Construct @7348",
            "kind": "umg_animation_call",
            "animation": "FadeInV2_INST",
            "reported_call_duration_seconds": 1.0,
            "intrinsic_range_ticks": [0, 72001],
            "intrinsic_seconds_at_60000_tps": 1.2000167,
            "confidence": "call_confirmed_duration_mapping_open",
            "evidence": [
                E_bytecode("WB_Title Construct @7348 FadeInV2 1.0 s (Finished_3392 -> @8184)"),
                E_p48("wb_title_handlers[14]"),
                E_layout(LAYOUT_PATHS["WB_Title"], "animations[FadeInV2_INST]"),
            ],
            "open_items": ["p48_o3"],
            "notes": "p48 handler summary reports a 1.0 s call; layout FadeInV2_INST intrinsic range is 0..72001 ticks (1.2 s at 60000 ticks/s). How the call duration maps to playback rate is not disassembled.",
        },
        {
            "id": "timer_title_anim_fadeinv2",
            "owner": "WB_Title UMG animation FadeInV2_INST",
            "kind": "umg_animation",
            "playback_range_ticks": [0, 72001],
            "display_rate": "20/1",
            "ticks_per_second_assumed": 60000,
            "derived_seconds": 1.2000167,
            "confidence": "layout_confirmed",
            "evidence": [
                E_layout(LAYOUT_PATHS["WB_Title"], "animations[FadeInV2_INST]"),
                E_function("p48_helper_stricmp"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Animation binding includes WB_Title_Logo, Button_NewGame, Button_Continue, Button_Credits, Button_Discord, Overlay_StreamGuide, Overlay_Issue, ©Alliance Arts Inc. Call sites report FadeInV2 1.5 s (Continue/Exit/Challenge/NewGame) or 1.0 s (Construct).",
        },
        {
            "id": "timer_title_anim_fadeout",
            "owner": "WB_Title UMG animation FadeOut_INST",
            "kind": "umg_animation",
            "playback_range_ticks": [0, 180001],
            "display_rate": "20/1",
            "ticks_per_second_assumed": 60000,
            "derived_seconds": 3.0000167,
            "confidence": "layout_confirmed",
            "evidence": [
                E_layout(LAYOUT_PATHS["WB_Title"], "animations[FadeOut_INST]"),
            ],
            "open_items": ["p48_o3"],
            "notes": "WB_Common_Frame.Play FadeOut called on transition paths; layout FadeOut_INST is 0..180001 ticks (3.0 s).",
        },
        {
            "id": "timer_title_anim_blackin",
            "owner": "WB_Title UMG animation BlackIn_INST",
            "kind": "umg_animation",
            "playback_range_ticks": [0, 60001],
            "display_rate": "20/1",
            "ticks_per_second_assumed": 60000,
            "derived_seconds": 1.0000167,
            "confidence": "layout_confirmed",
            "evidence": [
                E_layout(LAYOUT_PATHS["WB_Title"], "animations[BlackIn_INST]"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Layout animation on Black widget; no call site identified in the p48 WB_Title handler summary.",
        },
        {
            "id": "timer_dialog_timeout",
            "owner": "WB_Title Open*Dialog calls (WB_DifficultySelect_C, WB_Setting_Confirm_C, WB_ChoiseSimple_C, WB_Credits_C, 120 literal)",
            "kind": "dialog_timeout_literal",
            "literal": 120,
            "unit": "unconfirmed",
            "confidence": "call_confirmed_unit_open",
            "evidence": [
                E_bytecode("WB_Title @2428/@2475/@4695/@6912/@6696/@8063/@8276/@8669 Open*Dialog(..., 120)"),
                E_p48("wb_title_handlers"),
            ],
            "open_items": ["p03_o1_title_dialog_returns"],
            "notes": "Whether 120 is seconds, frames or ticks is not recovered; handlers only show the literal argument.",
        },
        {
            "id": "timer_cs_settings_wait",
            "owner": "CS_Title_Settings EventScript",
            "kind": "event_script_wait",
            "value_seconds": 0.5,
            "confidence": "confirmed",
            "evidence": [
                E_script("CS_Title_Settings"),
                E_p48("wb_title_other_facts.setting_script"),
            ],
            "open_items": [],
            "notes": "Script order: Comment; Random(4 weighted Dialogue SYS_SETTINGS_000/010/020/030); Wait_0(Seconds=0.5); Dialogue_1.",
        },
        {
            "id": "timer_title_transition_fadein_call",
            "owner": "WB_Title Continue/Exit/Challenge/NewGame transition blocks",
            "kind": "umg_animation_call",
            "animation": "FadeInV2_INST",
            "reported_call_duration_seconds": 1.5,
            "confidence": "call_confirmed_duration_mapping_open",
            "evidence": [
                E_bytecode("WB_Title @4031/@8533/@7747/@5286 FadeInV2 1.5 s"),
                E_p48("wb_title_handlers"),
            ],
            "open_items": ["p48_o3"],
            "notes": "Literal call duration 1.5 s per p48 handler summary; asset range 0..72001 ticks.",
        },
        {
            "id": "timer_cs_continue_bgm_fade",
            "owner": "CS_Title_Continue EventScript SetBGMVolume_0",
            "kind": "event_script_audio_fade",
            "value_seconds": 0.3,
            "confidence": "confirmed",
            "evidence": [
                E_script("CS_Title_Continue"),
            ],
            "open_items": [],
            "notes": "SetBGMVolume(0.3, 0.3); PlaySE me001; Random(3 weighted Dialogue SYS_CONTINUE_000/010/020 Auto=true).",
        },
        {
            "id": "timer_cs_exit_bgm_fade",
            "owner": "CS_Title_Exit EventScript SetBGMVolume_1",
            "kind": "event_script_audio_fade",
            "value_seconds": 0.3,
            "confidence": "confirmed",
            "evidence": [
                E_script("CS_Title_Exit"),
            ],
            "open_items": [],
            "notes": "SetBGMVolume(0.0, 0.3).",
        },
        {
            "id": "timer_cs_exit_fadeout",
            "owner": "CS_Title_Exit EventScript FadeOut_1",
            "kind": "event_script_fade",
            "value_seconds": 3.0,
            "wait_playback": False,
            "confidence": "confirmed",
            "evidence": [
                E_script("CS_Title_Exit"),
            ],
            "open_items": [],
            "notes": "FadeOut(Duration=3.0, Wait=false).",
        },
        {
            "id": "timer_cs_exit_wait",
            "owner": "CS_Title_Exit EventScript Wait_1",
            "kind": "event_script_wait",
            "value_seconds": 1.25,
            "confidence": "confirmed",
            "evidence": [
                E_script("CS_Title_Exit"),
            ],
            "open_items": [],
            "notes": "Execution order ends with Wait_1(Seconds=1.25) before OnCompleted -> QuitGame.",
        },
    ]


# ---------------------------------------------------------------------------
# Logo selection rules and matrix
# ---------------------------------------------------------------------------

def build_logo_selection() -> dict:
    config = _load_json("data/config/boot_config.json")
    languages = [l["code"] for l in config["languages"]]
    matrix = []
    for culture in languages:
        if culture.lower().startswith("ja"):
            variant, rule = "JP", "g_logo_rule_ja"
        elif culture.lower().startswith("zh-hans") or culture.lower() in ("zh-cn", "zh-sg"):
            variant, rule = "SC", "g_logo_rule_sc"
        else:
            variant, rule = "EN", "g_logo_rule_en_fallback"
        if culture.lower() == "en":
            title_index = 0
        elif culture.lower() == "ja":
            title_index = 1
        elif culture.lower() == "zh-hans":
            title_index = 2
        else:
            title_index = 0
        matrix.append(
            {
                "culture": culture,
                "boot_logo_variant": variant,
                "boot_logo_rule": rule,
                "title_logo_switcher_index": title_index,
                "config_expected_boot_variant": config["logo_variant_for_language"].get(culture),
            }
        )
    return {
        "boot_logo_rules": [
            {
                "order": 1,
                "rule_id": "g_logo_rule_ja",
                "predicate": "culture.StartsWith('ja', ignore-case, count=2)",
                "result": "LogoMovieJP (property +0x348, asset T_PRERENDER_OP_JP)",
                "evidence": [
                    E_function("bootnotice_localized_movie"),
                    E_inst("0x144e48953", "r9d=1 mode; 'ja'; count=2; StartsWith"),
                    E_string("lang_ja_utf16"),
                    E_layout(LAYOUT_PATHS["WB_Boot"], "defaults.LogoMovieJP"),
                ],
            },
            {
                "order": 2,
                "rule_id": "g_logo_rule_sc",
                "predicate": "culture.StartsWith('zh-Hans', ignore-case, count=7) || stricmp(culture,'zh-CN')==0 || stricmp(culture,'zh-SG')==0",
                "result": "LogoMovieSC (property +0x358, asset T_PRERENDER_OP_SC)",
                "evidence": [
                    E_function("bootnotice_localized_movie"),
                    E_inst("0x144e4897d", "r9d=1 mode; 'zh-Hans'; count=7; StartsWith"),
                    E_inst("0x144e489ba", "stricmp 'zh-CN'"),
                    E_inst("0x144e489d8", "stricmp 'zh-SG'"),
                    E_string("lang_zh_hans_utf16"),
                    E_string("lang_zh_cn_utf16"),
                    E_string("lang_zh_sg_utf16"),
                    E_layout(LAYOUT_PATHS["WB_Boot"], "defaults.LogoMovieSC"),
                ],
            },
            {
                "order": 3,
                "rule_id": "g_logo_rule_en_fallback",
                "predicate": "otherwise or null result",
                "result": "LogoMovieEN (property +0x350, asset T_PRERENDER_OP_EN)",
                "evidence": [
                    E_function("bootnotice_localized_movie"),
                    E_inst("0x144e489ed", "mov rbx,[rdi+0x350]"),
                    E_layout(LAYOUT_PATHS["WB_Boot"], "defaults.LogoMovieEN"),
                    E_config("logo_variant_rules"),
                ],
            },
        ],
        "boot_logo_assets": {
            "LogoMovieJP": "T_PRERENDER_OP_JP",
            "LogoMovieEN": "T_PRERENDER_OP_EN",
            "LogoMovieSC": "T_PRERENDER_OP_SC",
            "FamMediaSource": "T_FAM_STANDBY_A_TYPEC_07",
            "source": "WB_Boot layout defaults + GetLocalizedLogoMovie 0x144e488c0",
            "evidence": [
                E_layout(LAYOUT_PATHS["WB_Boot"], "defaults"),
                E_layout(LAYOUT_PATHS["WB_Boot"], "asset_refs"),
            ],
        },
        "title_logo_switcher": {
            "rule": "WB_Title_Logo Update Image: NotEqual_StriStri(culture,'en')->0, 'ja'->1, 'zh-Hans'->2, default->0 (zh-Hant -> EN logo index 0)",
            "widget_switcher": "WidgetSwitcher_20",
            "children": [
                {"index": 0, "name": "LogoEn", "asset": "BACCHUS_logo_mihon_EN"},
                {"index": 1, "name": "LogoJp", "asset": "BACCHUS_logo_mihon_JP_fix"},
                {"index": 2, "name": "Logozn", "asset": "BACCHUS_logo_A_RGB_SC_20260416"},
            ],
            "evidence": [
                E_p48("wb_title_other_facts.title_logo_switch"),
                E_layout(LAYOUT_PATHS["WB_Title_Logo"], "widgets"),
                E_layout(LAYOUT_PATHS["WB_Title_Logo"], "asset_refs"),
            ],
            "confidence": "confirmed kismet summary (WB_Title_Logo dump), zh-Hant fallback observed in b18 u7",
        },
        "language_matrix": matrix,
        "language_matrix_notes": "15 languages from data/config/boot_config.json; config_expected_boot_variant matches the recovered rule for every language (checked in semantic_checks). Title switcher index is case-insensitive equality per WB_Title_Logo kismet.",
        "evidence": [
            E_config("languages"),
            E_config("logo_variant_rules"),
            E_config("logo_variant_for_language"),
            E_function("bootnotice_localized_movie"),
            E_function("p48_helper_startswith"),
            E_function("p48_helper_stricmp"),
        ],
    }


# ---------------------------------------------------------------------------
# Event scripts and localized text
# ---------------------------------------------------------------------------

def build_event_scripts() -> dict:
    return {
        "CS_Title_NewGame": _event_script_summary("CS_Title_NewGame"),
        "CS_Title_Continue": _event_script_summary("CS_Title_Continue"),
        "CS_Title_Exit": _event_script_summary("CS_Title_Exit"),
        "CS_Title_Settings": _event_script_summary("CS_Title_Settings"),
        "source": "analysis/gameplay/event_scripts_decoded.json (decoded original EventScript Blueprint assets)",
    }


# ---------------------------------------------------------------------------
# Title handlers, other facts, input gating, p02 trace, corrections, opens
# ---------------------------------------------------------------------------

TITLE_HANDLER_TRANSITIONS = {
    "Button_NewGame": ["t_title_newgame_nosave", "t_title_newgame_hassave"],
    "Button_NewGame_1": ["t_title_delete_save"],
    "Button_Continue": ["t_title_continue_blocked", "t_title_continue"],
    "Button_Challenge": ["t_title_challenge_nosave", "t_title_challenge_choice"],
    "Button_Setting": ["t_title_setting"],
    "Button_Exit": ["t_title_exit", "t_confirm_exit", "t_exit_quit"],
    "Button_Credits": ["t_title_credits"],
    "Button_QQ": ["t_title_link_qq"],
    "Button_Discord": ["t_title_link_discord"],
    "Button_X": ["t_title_link_x"],
    "Button_StreamGuide": ["t_title_link_streamguide"],
    "OnDifficultySelected": ["t_difficulty_selected"],
    "OnConfirmDialogResult": [
        "t_confirm_cancelled",
        "t_confirm_newgame",
        "t_confirm_exit",
        "t_confirm_challenge_newgame",
        "t_confirm_delete_save",
    ],
    "OnChoiceDialogResult": ["t_choice_continue_challenge", "t_choice_newgame", "t_choice_dismissed"],
    "Construct": ["t_title_show"],
    "PreConstruct": ["t_title_show"],
}


def build_title_handlers(p48: dict) -> list[dict]:
    out = []
    for idx, h in enumerate(p48["wb_title_handlers"]):
        widget = h["widget"]
        if widget not in TITLE_HANDLER_TRANSITIONS:
            raise ModelError(f"unexpected title handler widget {widget!r}")
        out.append(
            {
                "index": idx,
                "id": "wb_title_" + widget,
                "widget": widget,
                "ubergraph_offset": h["ubergraph_offset"],
                "direct_actions": h["direct_actions"],
                "evidence": h["evidence"],
                "transition_ids": TITLE_HANDLER_TRANSITIONS[widget],
                "source": "p48 WB_Title ExecuteUbergraph lifting (analysis/rev/p03_p48_facts.json#wb_title_handlers)",
            }
        )
    return out


def build_title_other_facts(p48: dict) -> dict:
    facts = dict(p48["wb_title_other_facts"])
    facts["version_strings"] = {
        "release": "SYS_VERSION_000 = 'Ver.1.0.2' (System table; p02 title screenshot confirms)",
        "demo": "SYS_VERSION_DEMO_000 (referenced by PreConstruct IsDemoBuild branch; present in extracted System table as 'DEMO')",
    }
    facts["title_bgm"] = "Construct @7658 SetBGM(0, bgm010)"
    facts["challenge_badge"] = "Button_Challenge @4918 MarkChallengeSeen; ChallengeNewBadge.SetVisibility(1); RefreshChallengeButton() in Construct @7711"
    facts["challenge_continue_label"] = "GetChallengeContinueLabel + TextConst SYS_05BTN_TTL_000 used as first choice label"
    facts["event_script_refs"] = {
        "CS_Title_NewGame": "RunScriptAsync @5597 -> OnCompleted @1916 -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, 'From=NewGame?') @1935",
        "CS_Title_Continue": "RunScriptAsync @928 (Button_Continue) and @2972 (Challenge continue) -> OnCompleted @2101 -> OpenLevel 'From=Continue?' @2120; Challenge OnCompleted @3719 -> GetChallengeStartMapOptions @3768 -> OpenLevel @3818",
        "CS_Title_Exit": "RunScriptAsync @1503 -> OnCompleted @2287 -> QuitGame(self, NoObject, 0, false) @2306",
        "CS_Title_Settings": "RunSettingMenuScript @6106",
    }
    facts["fade_duration_observations"] = (
        "p48 handler summary reports FadeInV2 calls of 1.0 s (Construct @7348) and 1.5 s (Continue @4031, Challenge @3431/@4362, NewGame @5286, Exit @7747); "
        "layout WB_Title FadeInV2_INST playback_range is 0..72001 ticks (1.2 s at 60000 ticks/s). Call-duration to playback mapping is not disassembled (p48_o3)."
    )
    facts["source"] = "p48 WB_Title facts + p03 layout/decoded EventScript cross-check"
    return facts


def build_input_gating() -> dict:
    return {
        "boot_map_start": {
            "action": "Boot.umap Start Boot Flow @1355 GetPlayerController(0)->bShowMouseCursor = true",
            "evidence": [E_bytecode("Boot.umap @1355 SetActorTickEnabled(false); GetPlayerController(0)->bShowMouseCursor=true; Create WB_Boot")],
        },
        "player_controller_boot": {
            "class": "BP_PlayerController_Boot",
            "on_root_widget_added": "OnRootWidgetAdded @306: bShowMouseCursor=true; SetIgnoreLookInput(true); SetIgnoreMoveInput(true); SetInputMode_GameAndUIEx(self, ActiveWidget, 1, true, false)",
            "on_root_widget_removed": "OnRootWidgetRemoved @420: bShowMouseCursor=false; SetIgnoreLookInput(false); SetIgnoreMoveInput(false); SetInputMode_GameOnly(self, false)",
            "debug_action": "IA_ToggleDebugMenu @10 -> BCS_ImGuiEditorSubsystem::ToggleDebugMenu",
            "evidence": [
                E_p48("wb_title_other_facts.bp_playercontroller_boot"),
                E_bytecode("BP_PlayerController_Boot OnRootWidgetAdded @306; OnRootWidgetRemoved @420"),
            ],
            "confidence": "confirmed kismet summary (BP_PlayerController_Boot package)",
        },
        "boot_notice_input_gating": {
            "status": "open",
            "description": "Skip button bound in BCS_BootNoticeWidget init 0x144e48c80 (SetSkipAvailable(false), then BeginLogoMovie enables it via 0x144e5bca0). HoldTime/FadeInEndTime/MinInputTime CDO floats and 0x144e48290 input gating are not fully decompiled; MinInputTime 0.5 s and input gating open (p48_o2).",
            "evidence": [
                E_function("bootnotice_init"),
                E_function("bootnotice_begin_impl"),
                E_function("skip_set_available"),
                E_p48("open_questions[p48_o2]"),
            ],
            "open_items": ["p48_o2"],
        },
        "title_input_locking": {
            "description": "WB_Title title transitions call SetMenuInputLocked(true) before fade/script; PrepareNormalContinueFromTitle false leaves menu unlocked (pop-flow); PrepareChallengeContinueFromTitle false calls SetMenuInputLocked(false).",
            "evidence": [
                E_bytecode("WB_Title @4020/@7731/@8412 SetMenuInputLocked(true); @4530 SetMenuInputLocked(false)"),
                E_p48("wb_title_handlers[2]"),
                E_p48("wb_title_handlers[3]"),
                E_p48("wb_title_handlers[11]"),
                E_p48("wb_title_handlers[13]"),
            ],
            "open_items": ["p48_o3"],
        },
        "language_select_input": {
            "description": "WB_LanguageSelect class hierarchy WB_LanguageSelect_C -> BCS_LanguageSelectWidget -> BCS_MenuRootWidget -> UINavWidget -> UserWidget; Confirm button text SYS_05BTN_SET_051; 15 language choice buttons use LanguageButtonClass WB_Setting_ChoiceButtonLang_C. p02 confirmed via two ENTER key presses (seq 20 t_ms 136524, seq 24 t_ms 138695) followed by boot logo at seq 28 t_ms 143010.",
            "evidence": [
                E_layout(LAYOUT_PATHS["WB_LanguageSelect"], "class_hierarchy"),
                E_layout(LAYOUT_PATHS["WB_LanguageSelect"], "defaults"),
                E_text("UI", "SYS_05BTN_SET_051"),
                E_trace("p02 trace seq 20/24 input key ENTER; seq 28 screenshot 003_after_lang_confirm.png"),
            ],
            "open_items": ["p48_o5"],
        },
        "p02_live_inputs_after_title": {
            "description": "After the Title screenshot at seq 49 (t_ms 240554), p02 sent mouse clicks: seq 74 t_ms 314767 (479,387), seq 82 t_ms 351154 (479,157), seq 90 t_ms 355484 (744,157), seq 98 t_ms 364084 (811,449), seq 106 t_ms 435357 (479,322), etc. The full 3,864 s capture explored menu, cutscene and gameplay; p03 uses only the boot/title segment for flow confirmation.",
            "evidence": [
                E_trace("origin/agent-6/p02 analysis/rev/captures/trace.jsonl seq 74,82,90,98,106 inputs"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md"),
            ],
        },
    }


def build_runtime_trace_p02() -> dict:
    return {
        "source": {
            "branch": P02_BRANCH,
            "commit": P02_COMMIT,
            "path": "analysis/rev/captures/trace.jsonl",
            "bytes": 304001,
            "sha256": "333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620",
            "record_count": 1292,
            "record_types": {
                "ctl_step": 339,
                "step_begin": 331,
                "step_end": 331,
                "screenshot": 162,
                "input": 122,
                "session_start": 2,
                "process_launch": 1,
                "window_found": 1,
                "window_positioned": 1,
                "step_result": 1,
                "process_terminated": 1,
            },
        },
        "launch": {
            "seq": 1,
            "t_ms": 482,
            "exe_sha256": EXE["sha256"],
            "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
            "cwd": "C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64",
            "host": "runnervm4wwbs",
            "mode": "interactive",
            "pid": 4304,
            "process_launch_seq": 3,
            "process_launch_t_ms": 641,
        },
        "window": {
            "seq": 4,
            "t_ms": 1410,
            "title": "PUKEY GODDESS SHOT TRICK  ",
            "class": "UnrealWindow",
            "client_size": [960, 540],
            "window_positioned_seq": 5,
            "note": "Trace record reports title 'PUKEY GODDESS SHOT TRICK  ' (two trailing spaces); p02 report narrative calls the window 'Drunken Goddess Reflux'. Discrepancy recorded as open p03_o3; no override/restore rule is asserted.",
        },
        "events": P02_EVENTS,
        "observed_order": [
            {"t_ms": 482, "event": "session_start", "state_observed": "engine_preinit"},
            {"t_ms": 1410, "event": "window_found", "state_observed": "engine_preinit"},
            {"t_ms": 32399, "event": "black frame 001_probe_01.png", "state_observed": "boot_beginplay/language_select pending"},
            {"t_ms": 96823, "event": "language select 002_probe_02.png", "state_observed": "language_select"},
            {"t_ms": 136524, "event": "ENTER key", "state_observed": "language_select"},
            {"t_ms": 138695, "event": "ENTER key", "state_observed": "language_select"},
            {"t_ms": 143010, "event": "Alliance Arts splash 003_after_lang_confirm.png", "state_observed": "boot_notice_logo"},
            {"t_ms": 183758, "event": "Hell's Bar notice artwork 004_after_splash_wait.png", "state_observed": "boot_notice_logo"},
            {"t_ms": 190364, "event": "Reflux title logo 005_after_splash_wait2.png", "state_observed": "boot_notice_logo"},
            {"t_ms": 240554, "event": "Title menu 006_video_05.png", "state_observed": "title_menu"},
            {"t_ms": 314767, "event": "first mouse click after Title (seq 74)", "state_observed": "title_menu+"},
        ],
        "termination": {
            "seq": 1292,
            "t_ms": 3864333,
            "rc": 1,
            "note": "Capture harness exit step (ctl_step id 72 op exit at seq 1291); NOT a Quit Game menu action, so it does not validate t_exit_quit. p02's report described post-title exploration up to gameplay.",
        },
        "initial_run_evidence": {
            "language_select_shown": True,
            "gate_token_state": "[subsys+0x48]==0 (fresh process), so gate true independent of p48_o1 token persistence",
            "continue_enabled": False,
            "delete_save_enabled": False,
            "title_version_text": "Ver.1.0.2",
            "evidence": [
                E_trace("p02 trace seq 16 screenshot 002_probe_02.png; seq 49 screenshot 006_video_05.png"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md"),
            ],
        },
        "evidence": [
            E_trace("origin/agent-6/p02 analysis/rev/captures/trace.jsonl (all records parsed: 1,292)"),
            E_trace("origin/agent-6/p02 analysis/rev/captures/golden_manifest.json (57,671 bytes sha256 83376820c78163e21629d0cc1ca2f01eb91c244b9dbf2211b32901c494e5841f)"),
            E_report("origin/agent-6/p02 reports/tasks/p02.md"),
        ],
    }


def build_legacy_corrections(p48: dict) -> list[dict]:
    out = []
    for c in p48["b15_b18_corrections"]:
        out.append(
            {
                "id": c["id"],
                "source": "p48",
                "b15_b18_claim": c["b15_b18_claim"],
                "recovered": c["recovered"],
                "confidence": c["confidence"],
                "evidence": [E_p48(f"b15_b18_corrections[{c['id']}]")],
            }
        )
    out.append(
        {
            "id": "showtitle_latent_dev_blocks",
            "source": "p03",
            "b15_b18_claim": "Boot.umap ShowTitle offset-sorted bytecode shows @379 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, '') and @1285 r.SetRes 1920x1080f alongside @216 LoadAsset.",
            "recovered": "Normal ShowTitle executes Delay(0.2 s) -> RemoveFromParent(WB_Boot) -> Create/Add WB_Title -> bind -> @216 LoadAsset(LV_Sandbox_MainGame) -> OnLoaded @1114 PrintString. @379 OpenLevel and @1285 r.SetRes belong to DevelopmentBuild/latent blocks (@1319/@1659/@1694/@1724/@1222); p02 observed WB_Title still displayed at +240.6 s. Exact block guarding is open (p48_o3).",
            "confidence": "confirmed normal path (p02 + p40 corroboration); dev/latent guard chaining open",
            "evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @1729/@15/@193/@216/@1114 normal ShowTitle; @379/@1285 in dev/latent blocks"),
                E_p48("open_questions[p48_o3]"),
                E_trace("p02 trace seq 49 t_ms 240554 screenshot 006_video_05.png Title remains displayed"),
                E_report("origin/agent-16/p40 reports/tasks/p40.md"),
                E_report("analysis/gameplay/boot_sequence.md"),
            ],
        }
    )
    out.append(
        {
            "id": "boot_config_timing_and_autoadvance",
            "source": "p03",
            "b15_b18_claim": "data/config/boot_config.json timing_seconds = fade_in 0.25, hold 0.75, splash 0.1, timeout 5.0, load_timeout 10.0, logo_fallback 40.541667, min_input 0.5, min_loading 0.05; notice_auto_advance = true.",
            "recovered": "Those timing_seconds are host synthetic (config timing_status says so). Recovered WB_Boot Start_INST is 0.5 s fade-in, 4.5 s hold, 0.5 s fade-out (5.5 s range); CDO HoldTime 5.0 s, FadeInEndTime 0.5 s, MinInputTime 0.5 s; language timeout 10,000 ms; title show delay 0.2 s. BootNoticeAutoAdvance immediate path exists in code, but p02 displayed the logo video frames and Skip, so observed run did not take it; default value remains open (p03_o4).",
            "confidence": "confirmed code/layout values; UserSettings defaults open",
            "evidence": [
                E_config("timing_status"),
                E_config("timing_seconds"),
                E_config("notice_auto_advance"),
                E_config("notice_timeline"),
                E_layout(LAYOUT_PATHS["WB_Boot"], "animations[Start_INST]"),
                E_trace("p02 trace seq 28/35/42 screenshots 003-005"),
                E_function("bootnotice_cdo_ctor"),
                E_function("bootnotice_begin_impl"),
            ],
        }
    )
    out.append(
        {
            "id": "language_select_after_notice_order",
            "source": "p03",
            "b15_b18_claim": "b15/b18 may imply boot notice/logo before language select.",
            "recovered": "Confirmed again from Boot.umap bytecode: gate true -> ShowFirstLanguageSelectIfNeeded @575 -> OnFinished @560 -> Start Boot Flow @1355 (WB_Boot). p02 observed Language Select ~96.8 s -> confirm ~138.7 s -> logo frames 143.0-190.4 s -> Title 240.6 s.",
            "confidence": "confirmed",
            "evidence": [
                E_bytecode("Boot.umap ExecuteUbergraph_Boot @575 -> OnFinished @560 -> @939 Start Boot Flow @1355"),
                E_trace("p02 trace seq 16/20/24/28/35/42/49"),
            ],
        }
    )
    out.append(
        {
            "id": "window_title_observation_conflict",
            "source": "p03",
            "b15_b18_claim": "b18 u6 window title override strings exist (BacchusBootWindowTitle, SYS_WINDOW_TITLE_010) but override/restore code unproven.",
            "recovered": "p02 trace window_found/window_positioned records report title 'PUKEY GODDESS SHOT TRICK  ' (two trailing spaces), while p02 report narrative says 'Drunken Goddess Reflux'. Both observations are recorded; override/restore code path remains unproven (p03_o3).",
            "confidence": "conflict_open",
            "evidence": [
                E_trace("p02 trace seq 4 window_found title 'PUKEY GODDESS SHOT TRICK  '; seq 5 window_positioned same title"),
                E_report("origin/agent-6/p02 reports/tasks/p02.md"),
                E_b18("questions[u6]"),
                E_string_va("0x7554af0", "BacchusBootWindowTitle (boot_sequence exe string offset, not disassembled by p03)"),
                E_string_va("0x7939be0", "SYS_WINDOW_TITLE_010 UTF-16 localisation key"),
            ],
        }
    )
    return out


def build_open_items(p48: dict) -> list[dict]:
    out = []
    for q in p48["open_questions"]:
        item = dict(q)
        item.setdefault("impact", "See question; model does not assert a rule beyond the confirmed code path.")
        item.setdefault("confidence", "open")
        item["source"] = "p48"
        item["evidence"] = [E_p48(f"open_questions[{q['id']}]")]
        out.append(item)
    for q in P03_OPEN_ITEMS:
        item = dict(q)
        item["source"] = "p03"
        item["evidence"] = [
            E_p48("open_questions") if item["id"] == "p03_o4_user_settings_defaults" else E_b18("questions[u6]"),
            E_p48("wb_title_handlers"),
            E_function("bootnotice_begin_impl"),
        ]
        out.append(item)
    for it in out:
        for k in ("id", "question", "next_probe", "impact", "confidence", "source", "evidence"):
            if k not in it:
                raise ModelError(f"open item missing {k}: {it.get('id')}")
    return out


EVENTS = [
    {"event": "engine_boot_done", "type": "auto", "description": "Engine preinit completes; Boot.umap begins play."},
    {"event": "gate_true", "type": "auto", "description": "ShouldPlayBootFlow returns true (derived internally by simulator from From/settings)."},
    {"event": "gate_false", "type": "auto", "description": "ShouldPlayBootFlow returns false; ShowTitle directly."},
    {"event": "immediate_finish", "type": "auto", "description": "Language async action finishes immediately because NeedsFirstLanguageSelect() is false."},
    {"event": "language_decided", "type": "external", "payload": ["index"], "description": "User confirms language index; HandleLanguageDecided + CommitLanguage."},
    {"event": "timeout", "type": "external", "description": "10,000 ms language select timeout; auto-decided language open (p48_o4)."},
    {"event": "natural_end", "type": "external", "description": "Logo movie reaches natural end (HandleLogoMovieEndReached)."},
    {"event": "skip", "type": "external", "description": "Skip button pressed during boot notice/logo."},
    {"event": "autoadvance", "type": "auto", "description": "BootNoticeAutoAdvance true -> immediate finish in BeginLogoMovie."},
    {"event": "null_player", "type": "external", "description": "BeginLogoMovie receives null MediaPlayer."},
    {"event": "title_show", "type": "auto", "description": "ShowTitle 0.2 s delay completes; WB_Title shown."},
    {"event": "new_game", "type": "external", "description": "Button_NewGame pressed."},
    {"event": "delete_save", "type": "external", "description": "Button_NewGame_1 (Delete Save Data) pressed."},
    {"event": "continue", "type": "external", "description": "Button_Continue pressed."},
    {"event": "challenge", "type": "external", "description": "Button_Challenge pressed."},
    {"event": "setting", "type": "external", "description": "Button_Setting pressed."},
    {"event": "exit", "type": "external", "description": "Button_Exit pressed."},
    {"event": "credits", "type": "external", "description": "Button_Credits pressed."},
    {"event": "link_qq", "type": "external", "description": "Button_QQ pressed."},
    {"event": "link_discord", "type": "external", "description": "Button_Discord pressed."},
    {"event": "link_x", "type": "external", "description": "Button_X pressed."},
    {"event": "link_streamguide", "type": "external", "description": "Button_StreamGuide pressed."},
    {"event": "confirm_result", "type": "external", "payload": ["confirmed", "request_id"], "description": "OnConfirmDialogResult(bConfirmed, RequestId)."},
    {"event": "choice_result", "type": "external", "payload": ["request_id", "choice_index"], "description": "OnChoiceDialogResult(RequestId, ChoiceIndex)."},
    {"event": "difficulty_selected", "type": "external", "payload": ["difficulty"], "description": "OnDifficultySelected(Difficulty)."},
    {"event": "script_completed", "type": "external", "description": "EventScript OnCompleted fires (CS_Title_NewGame / CS_Title_Continue / CS_Title_Exit)."},
]


# ---------------------------------------------------------------------------
# Assemble model
# ---------------------------------------------------------------------------

def build_model() -> dict:
    probe = load_probe()
    p48 = load_p48()
    native_functions = build_native_functions(probe, p48)
    strings = build_strings(probe, p48)
    states = build_states()
    transitions = build_transitions()
    guards = build_guards()
    timers = build_timers()
    logo_selection = build_logo_selection()
    title_handlers = build_title_handlers(p48)
    title_other_facts = build_title_other_facts(p48)
    event_scripts = build_event_scripts()
    input_gating = build_input_gating()
    runtime_trace_p02 = build_runtime_trace_p02()
    legacy_corrections = build_legacy_corrections(p48)
    open_items = build_open_items(p48)

    ui_keys = [
        "SYS_ATTENTION_010",
        "SYS_ATTENTION_020",
        "SYS_05BTN_SET_051",
        "SYS_05BTN_TTL_000",
        "SYS_05BTN_TTL_005",
        "SYS_05BTN_TTL_010",
        "SYS_05BTN_TTL_020",
        "SYS_05BTN_TTL_030",
        "SYS_05BTN_TTL_040",
        "SYS_05BTN_TTL_050",
        "SYS_05BTN_TTL_060",
        "SYS_05BTN_TTL_061",
        "SYS_05BTN_TTL_063",
        "SYS_05BTN_TTL_070",
        "SYS_05BTN_TTL_071",
        "SYS_05BTN_TTL_080",
        "SYS_05BTN_TTL_081",
        "SYS_05BTN_TTL_090",
        "SYS_05BTN_MNU_030",
    ]
    system_keys = [
        "SYS_VERSION_000",
        "SYS_VERSION_DEMO_000",
        "SYS_VERSION_DEMO_010",
        "SYS_COPYRIGHT",
        "SYS_WINDOW_TITLE_010",
        "SYS_WINDOW_TITLE_020",
        "SYS_NEWGAME_000",
        "SYS_CONTINUE_000",
        "SYS_CONTINUE_010",
        "SYS_CONTINUE_020",
        "SYS_EXIT_000",
        "SYS_EXIT_010",
        "SYS_EXIT_020",
        "SYS_SETTINGS_000",
        "SYS_SETTINGS_010",
        "SYS_SETTINGS_020",
        "SYS_SETTINGS_030",
        "SYS_STARTUP_000",
        "SYS_STARTUP_010",
    ]
    data_assets = {
        "layouts": {
            "WB_Boot": _layout_summary(LAYOUT_PATHS["WB_Boot"]),
            "WB_LanguageSelect": _layout_summary(LAYOUT_PATHS["WB_LanguageSelect"]),
            "WB_Title": _layout_summary(LAYOUT_PATHS["WB_Title"]),
            "WB_Title_Logo": _layout_summary(LAYOUT_PATHS["WB_Title_Logo"]),
        },
        "localized_texts": {
            "UI": _text_keys_summary("UI", ui_keys),
            "System": _text_keys_summary("System", system_keys),
            "notes": "WB_Title references SYS_VERSION_000/SYS_VERSION_DEMO_000, SYS_COPYRIGHT and SYS_WINDOW_TITLE_010; these live in DA_LocalizeTextData_System (verified present there: SYS_VERSION_000='Ver.1.0.2', SYS_VERSION_DEMO_000='DEMO', SYS_COPYRIGHT='©Alliance Arts Inc.', SYS_WINDOW_TITLE_010 en='Drunken Goddess Reflux' / ja='PUKEY GODDESS SHOT TRICK'), not in the UI table. The UI table holds SYS_05BTN_TTL_000..090 labels and SYS_05BTN_MNU_030 ('NEW').",
        },
        "boot_config": _boot_config_summary(),
        "boot_umap_graph": p48["boot_umap_graph"],
        "wb_boot_cdo": {
            "class": "UBCS_BootNoticeWidget",
            "ctor_va": "0x144cc9220",
            "fields": p48["cdo_defaults"]["fields"],
            "fields_semantics": "HoldTime +0x338=5.0f; FadeInEndTime +0x33c=0.5f; MinInputTime +0x340=0.5f (CDO ctor 0x144cc9220). Flag bytes +0x379..+0x37d initialized/used by init/begin/finish functions.",
            "evidence": [
                E_function("bootnotice_cdo_ctor"),
                E_inst("0x144cc9244", "mov dword ptr [rbx+0x338], 0x40a00000"),
                E_inst("0x144cc92b1", "mov dword ptr [rbx+0x33c], 0x3f000000"),
                E_inst("0x144cc92bb", "mov dword ptr [rbx+0x340], 0x3f000000"),
                E_p48("cdo_defaults"),
            ],
        },
        "native_helpers": p48["helper_semantics"],
        "title_widget_layout_facts": {
            "widget_names_checked": [
                "Button_NewGame",
                "Button_Continue",
                "Button_Challenge",
                "Button_Setting",
                "Button_Exit",
                "Button_Credits",
                "Button_Discord",
                "Button_X",
                "Button_Issue",
                "Button_StreamGuide",
                "Button_DeleteSaveGame",
                "WB_Title_Logo",
                "WB_MainGame_DialogueText",
                "Movie",
            ],
            "note": "Full widget/ref/default lists are in layouts.WB_Title.",
            "evidence": [E_layout(LAYOUT_PATHS["WB_Title"], "widgets"), E_layout(LAYOUT_PATHS["WB_Title"], "asset_refs")],
        },
    }

    model = {
        "schema": SCHEMA_ID,
        "task": TASK,
        "agent": AGENT,
        "title": "Drunken Goddess Reflux — recovered boot/title screen flow (UE 5.8 shipping build)",
        "generator": GENERATOR,
        "provenance": {
            "exe": EXE,
            "method": "Static PE disassembly of native functions (p03 probe + p48 43-function lifting), Blueprint/kismet summary lifting of Boot/WB_Boot/WB_Title/WB_Title_Logo/BP_PlayerController_Boot, decoded EventScript Blueprint assets, extracted UMG layout data, localized text tables, and the pinned p02 live capture trace. No original binary/media is committed; --check reads committed derived evidence only.",
            "repo_inputs": _repo_evidence_artifacts(),
            "external_refs": EXTERNAL_REFS,
            "p48_compact_facts_source": p48["source"],
            "p03_probe_summary": {
                "schema": probe.get("schema"),
                "generator": probe.get("generator"),
                "exe": probe.get("exe"),
                "function_count": len(probe["functions"]),
                "string_count": len(probe["strings"]),
                "immediate_check_count": len(probe["immediate_checks"]),
                "call_site_count": len(probe["call_sites"]),
                "ref_site_count": len(probe["ref_sites"]),
                "probe_overlap_with_p48": sum(1 for f in native_functions if f["source"] == "p03_probe+p48"),
                "probe_only": sum(1 for f in native_functions if f["source"] == "p03_probe_only"),
                "p48_only": sum(1 for f in native_functions if f["source"] == "p48_only"),
            },
            "id_disambiguation": {
                "langselect_class": {
                    "p03_probe": "langselect_class = 0x144d05fa0 (widget BCS_LanguageSelectWidget class used in ShowFirstLanguageSelectIfNeeded)",
                    "p48": "langselect_class = 0x144cc65a0 (async action UBCS_AsyncAction_FirstLanguageSelect static class)",
                    "canonical_model_ids": {
                        "0x144d05fa0": "langselect_class",
                        "0x144cc65a0": "p48_async_langselect_class",
                    },
                }
            },
            "determinism": "No timestamps, hostnames or absolute paths in the generated model; artifacts are hashed with SHA-256.",
        },
        "confidence_legend": {
            "confirmed": "Directly supported by disassembly/pseudocode, decoded Blueprint bytecode/layout/script or live p02 observation.",
            "inferred": "Follows from confirmed call/branch structure but one CFG/latent link is not fully lifted (open item cited).",
            "open": "Explicitly unresolved; no rule is asserted and next probe is listed.",
            "confirmed_code_default_open": "Code branch confirmed; default/input value not proven from CDO/ini.",
        },
        "recovered_flow": [
            {"step": 1, "state": "engine_preinit", "phase": "engine", "summary": "Engine preinit; platform splash separate (p03_o2)."},
            {"step": 2, "state": "boot_beginplay", "phase": "boot", "summary": "Boot.umap BeginPlay -> ShouldPlayBootFlow gate."},
            {"step": 3, "state": "language_select", "phase": "boot", "summary": "ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect_C, 10000); immediate bypass possible."},
            {"step": 4, "state": "boot_notice_logo", "phase": "boot", "summary": "WB_Boot Fam -> localized logo movie -> natural end or Skip -> OnFinishFadeOut."},
            {"step": 5, "state": "title_wait_delay", "phase": "boot", "summary": "ShowTitle: Delay 0.2 s; remove WB_Boot; create WB_Title; LoadAsset LV_Sandbox_MainGame."},
            {"step": 6, "state": "title_menu", "phase": "title", "summary": "WB_Title menu with 11 button handlers + Construct/PreConstruct."},
            {"step": 7, "state": "title_confirm_dialogs", "phase": "title_dialog", "summary": "Confirm modal for NewGame/DeleteSaveData/Exit/ChallengeNewGame."},
            {"step": 8, "state": "title_difficulty_select", "phase": "title_dialog", "summary": "Difficulty select modal before New Game."},
            {"step": 9, "state": "title_choice_dialog", "phase": "title_dialog", "summary": "Challenge choice modal when challenge save exists."},
            {"step": 10, "state": "title_settings_menu", "phase": "title_dialog", "summary": "OpenSettingMenu + CS_Title_Settings."},
            {"step": 11, "state": "title_credits_dialog", "phase": "title_dialog", "summary": "OpenCreditsDialog(WB_Credits_C, 120)."},
            {"step": 12, "state": "title_transition_newgame", "phase": "title_transition", "summary": "DoorBell, AsyncSaveData, fade, CS_Title_NewGame, OpenLevel From=NewGame?."},
            {"step": 13, "state": "title_transition_continue", "phase": "title_transition", "summary": "PrepareNormalContinueFromTitle, fade, CS_Title_Continue, OpenLevel From=Continue?."},
            {"step": 14, "state": "title_transition_challenge", "phase": "title_transition", "summary": "StartChallengeFromTitle/Continue/NewGame, CS_Title_Continue, OpenLevel GetChallengeStartMapOptions."},
            {"step": 15, "state": "title_transition_exit", "phase": "title_transition", "summary": "Fade, StopAllBGM, CS_Title_Exit, QuitGame."},
            {"step": 16, "state": "quit_game", "phase": "terminal", "summary": "QuitGame(self, NoObject, 0, false)."},
            {"step": 17, "state": "main_game_level", "phase": "terminal", "summary": "LV_Sandbox_MainGame loaded with option string."},
        ],
        "states": states,
        "transitions": transitions,
        "guards": guards,
        "timers": timers,
        "events": EVENTS,
        "native_functions": native_functions,
        "strings": strings,
        "logo_selection": logo_selection,
        "title_handlers": title_handlers,
        "title_other_facts": title_other_facts,
        "event_scripts": event_scripts,
        "data_assets": data_assets,
        "input_gating": input_gating,
        "runtime_trace_p02": runtime_trace_p02,
        "legacy_corrections": legacy_corrections,
        "open_items": open_items,
        "counts": {
            "states": len(states),
            "transitions": len(transitions),
            "guards": len(guards),
            "timers": len(timers),
            "events": len(EVENTS),
            "native_functions": len(native_functions),
            "native_functions_probe": len(probe["functions"]),
            "native_functions_probe_only": sum(1 for f in native_functions if f["source"] == "p03_probe_only"),
            "native_functions_p48_only": sum(1 for f in native_functions if f["source"] == "p48_only"),
            "native_functions_overlap": sum(1 for f in native_functions if f["source"] == "p03_probe+p48"),
            "strings": len(strings),
            "strings_probe": len(probe["strings"]),
            "title_handlers": len(title_handlers),
            "event_scripts": len(event_scripts) - 1,
            "logo_matrix_rows": len(logo_selection["language_matrix"]),
            "open_items": len(open_items),
            "legacy_corrections": len(legacy_corrections),
            "p02_screens": len(P02_EVENTS),
        },
    }
    return model


def serialize(model: dict) -> str:
    return json.dumps(model, ensure_ascii=False, indent=2) + "\n"


# ---------------------------------------------------------------------------
# Builtin JSON Schema subset validator (adapted from tools/ps4/validate_asset_manifest.py)
# ---------------------------------------------------------------------------

class SchemaError(RuntimeError):
    pass


def _resolve_ref(root: dict, ref: str) -> dict:
    if not ref.startswith("#/"):
        raise SchemaError(f"only local $ref supported, got {ref!r}")
    node = root
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise SchemaError(f"unresolvable $ref {ref!r}")
        node = node[part]
    return node


def _type_ok(value, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    raise SchemaError(f"unsupported schema type {expected!r}")


def _validate_node(value, schema: dict, root: dict, path: str, errors: list[str]) -> None:
    if "$ref" in schema:
        _validate_node(value, _resolve_ref(root, schema["$ref"]), root, path, errors)
        return
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} not in enum {schema['enum']!r}")
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, t) for t in types):
            errors.append(f"{path}: expected type {schema['type']!r}, got {type(value).__name__}")
            return
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: string longer than maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: string {value!r} does not match pattern {schema['pattern']!r}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: array has fewer than minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: array has more than maxItems {schema['maxItems']}")
        if schema.get("uniqueItems"):
            seen = []
            for item in value:
                if item in seen:
                    errors.append(f"{path}: duplicate array item {item!r}")
                    break
                seen.append(item)
        if "items" in schema:
            for idx, item in enumerate(value):
                _validate_node(item, schema["items"], root, f"{path}[{idx}]", errors)
    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{path}: missing required property {req!r}")
        props = schema.get("properties", {})
        for key, sub in props.items():
            if key in value:
                _validate_node(value[key], sub, root, f"{path}.{key}", errors)
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: unexpected property {key!r}")
        elif isinstance(schema.get("additionalProperties"), dict):
            for key, val in value.items():
                if key not in props:
                    _validate_node(val, schema["additionalProperties"], root, f"{path}.{key}", errors)
    for sub in schema.get("allOf", []):
        _validate_node(value, sub, root, path, errors)
    if "anyOf" in schema:
        branch_errors = []
        for sub in schema["anyOf"]:
            errs: list[str] = []
            _validate_node(value, sub, root, path, errs)
            if not errs:
                branch_errors = []
                break
            branch_errors = errs
        if branch_errors:
            errors.append(f"{path}: does not match anyOf ({branch_errors[0]})")
    if "not" in schema:
        errs: list[str] = []
        _validate_node(value, schema["not"], root, path, errs)
        if not errs:
            errors.append(f"{path}: value matches a forbidden 'not' schema")
    if "if" in schema:
        cond_errs: list[str] = []
        _validate_node(value, schema["if"], root, path, cond_errs)
        if not cond_errs:
            if "then" in schema:
                _validate_node(value, schema["then"], root, path, errors)
        elif "else" in schema:
            _validate_node(value, schema["else"], root, path, errors)


def validate_with_builtin(model: dict, schema: dict) -> list[str]:
    errors: list[str] = []
    try:
        _validate_node(model, schema, schema, "$", errors)
    except SchemaError as exc:
        errors.append(str(exc))
    return errors


def validate_with_jsonschema(model: dict, schema: dict) -> list[str] | None:
    try:
        import jsonschema  # type: ignore
        from jsonschema import Draft202012Validator  # type: ignore
    except Exception:
        return None
    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:
        return [f"$: schema itself is not valid Draft 2020-12: {exc}"]
    validator = Draft202012Validator(schema)
    out: list[str] = []
    for err in sorted(validator.iter_errors(model), key=lambda e: list(e.absolute_path)):
        loc = "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in err.absolute_path)
        out.append(f"jsonschema {loc}: {err.message}")
    return out


# ---------------------------------------------------------------------------
# Semantic validation
# ---------------------------------------------------------------------------

HEX_RE = re.compile(r"^0x[0-9a-f]+$")
DATA_EVIDENCE_KINDS = {
    "layout",
    "config",
    "event_script",
    "localized_text",
    "trace",
    "b18_evidence",
    "boot_sequence",
    "report",
    "p48",
}
EXE_EVIDENCE_KINDS = {
    "exe_function",
    "exe_instruction",
    "exe_string",
    "exe_string_va",
    "pseudocode",
    "bytecode",
    "p48",
}


def _iter_evidence_refs(node, path="$"):
    if isinstance(node, dict):
        if "kind" in node and "ref" in node and isinstance(node["kind"], str):
            yield path, node
        for k, v in node.items():
            yield from _iter_evidence_refs(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _iter_evidence_refs(v, f"{path}[{i}]")


def semantic_checks(model: dict) -> list[str]:
    errors: list[str] = []

    def err(msg: str) -> None:
        errors.append(msg)

    if model.get("schema") != SCHEMA_ID:
        err(f"schema mismatch: {model.get('schema')}")
    states = model["states"]
    transitions = model["transitions"]
    guards = model["guards"]
    timers = model["timers"]
    funcs = model["native_functions"]
    strings = model["strings"]
    open_items = model["open_items"]
    events = [e["event"] for e in model["events"]]

    def unique(ids, label):
        seen = set()
        for i in ids:
            if i in seen:
                err(f"duplicate {label} id {i}")
            seen.add(i)
        return seen

    state_ids = unique([s["id"] for s in states], "state")
    trans_ids = unique([t["id"] for t in transitions], "transition")
    guard_ids = unique([g["id"] for g in guards], "guard")
    timer_ids = unique([t["id"] for t in timers], "timer")
    func_ids = unique([f["id"] for f in funcs], "native function")
    unique([s["id"] for s in strings], "string")
    open_ids = unique([o["id"] for o in open_items], "open item")
    unique([e["event"] for e in model["events"]], "event")

    # native function VA / summary checks
    va_ranges = []
    for f in funcs:
        if f["va"] != f["va"].lower() or not HEX_RE.match(f["va"]):
            err(f"native function {f['id']}: bad va {f['va']}")
        if f["source"] in ("p03_probe", "p03_probe+p48", "p03_probe_only") and not f.get("probe_code_sha256"):
            err(f"native function {f['id']}: missing probe code hash")
        if not f.get("summary"):
            err(f"native function {f['id']}: missing summary")
        start = int(f["va"], 16)
        size = f.get("size") or 0x1000
        if size <= 0:
            size = 0x1000
        va_ranges.append((start, start + size, f["id"]))
    va_ranges_sorted = sorted(va_ranges)
    for (s1, e1, id1), (s2, e2, id2) in zip(va_ranges_sorted, va_ranges_sorted[1:]):
        if s2 < e1:
            # probe pdata chunks can be non-overlapping; p48-only entries use a 0x1000 window so only flag real overlap of exact starts
            if s1 == s2:
                err(f"native functions share VA: {id1} and {id2}")

    # evidence indexes
    probe = load_probe()
    p48 = load_p48()
    string_vas = {s["va"] for s in strings}
    call_targets = {c.get("target") for c in probe.get("call_sites", []) if isinstance(c, dict)}
    required_strings = {
        "0x14793dac8": "Menu",
        "0x146964608": "From",
        "0x14793abc0": "NoLanguageSelect",
        "0x14793db58": "BootNoticeAutoAdvance",
        "0x14719cfd4": "ja",
        "0x14793aac0": "zh-Hans",
        "0x14793db88": "zh-CN",
        "0x14793db98": "zh-SG",
        "0x14793dab0": "HandleLanguageDecided",
        "0x14793dad8": "HandleLogoMovieEndReached",
    }
    by_va = {s["va"]: s["text"] for s in strings}
    for va, text in required_strings.items():
        if by_va.get(va) != text:
            err(f"string {va}: expected {text!r}, got {by_va.get(va)!r}")

    # event script / layouts / texts / b18 indexes
    es_doc = _load_json("analysis/gameplay/event_scripts_decoded.json")
    es_paths = {a["asset_path"].rsplit("/", 1)[-1] for a in es_doc["assets"]}
    for name in ("CS_Title_NewGame", "CS_Title_Continue", "CS_Title_Exit", "CS_Title_Settings"):
        if name not in es_paths:
            err(f"event script missing in decoder output: {name}")
        if name not in model["event_scripts"]:
            err(f"event script missing in model: {name}")
        else:
            node = model["event_scripts"][name]
            if not node.get("commands"):
                err(f"event script {name}: no commands")
            if not node.get("execution_order_names"):
                err(f"event script {name}: no execution_order_names")
    b18 = _load_json("analysis/gameplay/boot_b18_evidence.json")
    b18_qids = {q["id"] for q in b18.get("questions", [])}
    config_doc = _load_json("data/config/boot_config.json")
    text_cache = {}
    for table, rel in TEXT_TABLES.items():
        d = _load_json(rel)
        text_cache[table] = {e["key"] for e in d["entries"]}

    for path, ev in _iter_evidence_refs(model):
        kind = ev["kind"]
        ref = ev["ref"]
        if kind == "exe_function":
            if ref not in func_ids:
                err(f"{path}: exe_function ref {ref!r} not in native_functions")
        elif kind == "exe_instruction":
            if not HEX_RE.match(ref) or ref != ref.lower():
                err(f"{path}: bad exe_instruction ref {ref!r}")
            else:
                addr = int(ref, 16)
                if not any(s <= addr < e for s, e, _ in va_ranges):
                    err(f"{path}: exe_instruction {ref} outside known function ranges")
        elif kind == "exe_string":
            if ref not in {s["id"] for s in strings}:
                err(f"{path}: exe_string ref {ref!r} not found")
        elif kind == "exe_string_va":
            if not HEX_RE.match(ref):
                err(f"{path}: bad exe_string_va ref {ref!r}")
        elif kind in ("pseudocode", "bytecode"):
            if not isinstance(ref, str) or len(ref) < 3:
                err(f"{path}: empty {kind} ref")
        elif kind == "layout":
            base = ref.split("#", 1)[0]
            if base not in set(LAYOUT_PATHS.values()):
                err(f"{path}: layout path {base!r} not in recovered layout set")
            else:
                _load_json(base)
        elif kind == "config":
            base, _, sel = ref.partition("#")
            if base != "data/config/boot_config.json":
                err(f"{path}: unexpected config path {base!r}")
            else:
                top = sel.split(".", 1)[0].split("[", 1)[0]
                if top not in config_doc:
                    err(f"{path}: config selector top key {top!r} not in boot_config.json")
        elif kind == "event_script":
            base, _, sel = ref.partition("#")
            if base != "analysis/gameplay/event_scripts_decoded.json":
                err(f"{path}: unexpected event_script path {base!r}")
            elif sel not in es_paths:
                err(f"{path}: event_script {sel!r} not in decoder output")
        elif kind == "localized_text":
            table, _, key = ref.partition("#")
            if table not in TEXT_TABLES:
                err(f"{path}: unexpected localized_text table {table!r}")
            elif key not in text_cache[table]:
                err(f"{path}: localized_text key {key!r} absent from {table} table")
        elif kind == "p48":
            top = ref.split("[", 1)[0].split(".", 1)[0]
            if top not in p48:
                err(f"{path}: p48 selector top key {top!r} not in p48 facts")
            if ref.startswith("functions["):
                fid = ref[len("functions["):].rstrip("]")
                if fid not in {f["id"] for f in p48["functions"]}:
                    # p48 ids may be mapped to p48_<id> in native_functions; handler check below
                    if "p48_" + fid not in func_ids and fid not in func_ids:
                        err(f"{path}: p48 function {fid!r} not found")
        elif kind == "b18_evidence":
            top = ref.split("[", 1)[0].split(":", 1)[0]
            if top not in b18:
                err(f"{path}: b18 top key {top!r} missing")
            if ref.startswith("questions["):
                qid = ref[len("questions["):].rstrip("]")
                if qid not in b18_qids:
                    err(f"{path}: b18 question {qid!r} missing")
        elif kind in ("boot_sequence", "trace", "report"):
            if not isinstance(ref, str) or not ref:
                err(f"{path}: empty {kind} ref")
        else:
            err(f"{path}: unknown evidence kind {kind!r}")

    # states
    for s in states:
        if not s.get("summary") or not s.get("owner"):
            err(f"state {s['id']}: missing summary/owner")
        if not s.get("entry_evidence"):
            err(f"state {s['id']}: no entry_evidence")
        evs = s.get("entry_evidence", [])
        if not any(e["kind"] in EXE_EVIDENCE_KINDS for e in evs):
            err(f"state {s['id']}: no exe evidence")
        if not any(e["kind"] in DATA_EVIDENCE_KINDS for e in evs):
            err(f"state {s['id']}: no data evidence")
        for g in s.get("guards", []):
            if g not in guard_ids:
                err(f"state {s['id']}: unknown guard {g!r}")
        for t in s.get("timers", []):
            if t not in timer_ids:
                err(f"state {s['id']}: unknown timer {t!r}")
        for e in s.get("exits", []):
            if e not in trans_ids:
                err(f"state {s['id']}: unknown exit transition {e!r}")
        for o in s.get("open_items", []):
            if o not in open_ids:
                err(f"state {s['id']}: unknown open item {o!r}")

    # transitions
    outgoing = {s: set() for s in state_ids}
    for t in transitions:
        tid = t["id"]
        if t["from_state"] not in state_ids:
            err(f"transition {tid}: bad from_state {t['from_state']!r}")
        else:
            outgoing[t["from_state"]].add(t["to_state"])
        if t["to_state"] not in state_ids:
            err(f"transition {tid}: bad to_state {t['to_state']!r}")
        if t["event"] not in events:
            err(f"transition {tid}: event {t['event']!r} not in events")
        if not t.get("trigger") or not t.get("action"):
            err(f"transition {tid}: missing trigger/action")
        evs = t.get("evidence", [])
        if not evs:
            err(f"transition {tid}: no evidence")
        if not any(e["kind"] in EXE_EVIDENCE_KINDS for e in evs):
            err(f"transition {tid}: no exe evidence")
        if not any(e["kind"] in DATA_EVIDENCE_KINDS for e in evs):
            err(f"transition {tid}: no data evidence")
        for g in t.get("guards", []):
            if g not in guard_ids:
                err(f"transition {tid}: unknown guard {g!r}")
        for o in t.get("open_items", []):
            if o not in open_ids:
                err(f"transition {tid}: unknown open item {o!r}")

    # state exits must match transition outgoing edges
    for s in states:
        expected = set(s.get("exits", []))
        actual = {t["id"] for t in transitions if t["from_state"] == s["id"]}
        if expected != actual:
            # states with no declared exits must have no outgoing transitions
            if expected or actual:
                err(f"state {s['id']}: exits {sorted(expected)} != outgoing transitions {sorted(actual)}")
    # every transition id listed exactly once in from state's exits
    listed = [e for s in states for e in s.get("exits", [])]
    if sorted(listed) != sorted(trans_ids):
        missing = sorted(trans_ids - set(listed))
        extra = sorted(set(listed) - trans_ids)
        err(f"transition exit listing mismatch: missing={missing} extra={extra}")

    # reachability
    seen = set()
    stack = ["engine_preinit"]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(outgoing.get(cur, ()))
    if seen != state_ids:
        err(f"unreachable states: {sorted(state_ids - seen)}")

    # guards/timers/open references
    used_guards = set()
    used_timers = set()
    used_open = set()
    for s in states:
        used_guards.update(s.get("guards", []))
        used_timers.update(s.get("timers", []))
        used_open.update(s.get("open_items", []))
    for t in transitions:
        used_guards.update(t.get("guards", []))
        used_open.update(t.get("open_items", []))
    for g in guards:
        if not g.get("expression") or not g.get("evidence"):
            err(f"guard {g['id']}: missing expression/evidence")
        if g["id"] not in used_guards:
            err(f"guard {g['id']}: never referenced by state/transition")
        for o in g.get("open_items", []):
            if o not in open_ids:
                err(f"guard {g['id']}: unknown open item {o!r}")
    for tm in timers:
        if not tm.get("evidence"):
            err(f"timer {tm['id']}: missing evidence")
        if tm["id"] not in used_timers:
            err(f"timer {tm['id']}: never referenced by state")
        for o in tm.get("open_items", []):
            if o not in open_ids:
                err(f"timer {tm['id']}: unknown open item {o!r}")
    for o in open_items:
        if o["id"] not in used_open:
            err(f"open item {o['id']}: never referenced by state/transition")
        if len(o.get("question", "")) < 20 or len(o.get("next_probe", "")) < 20:
            err(f"open item {o['id']}: question/next_probe too short")
    for required_id in ("p48_o1", "p48_o2", "p48_o3", "p48_o4", "p48_o5"):
        if required_id not in open_ids:
            err(f"missing p48 open question {required_id}")

    # title handlers
    handlers = model["title_handlers"]
    if len(handlers) != 16:
        err(f"expected 16 title handlers, got {len(handlers)}")
    for h in handlers:
        for tr in h["transition_ids"]:
            if tr not in trans_ids:
                err(f"title handler {h['id']}: unknown transition {tr!r}")
        if not h.get("direct_actions") or not h.get("evidence"):
            err(f"title handler {h['id']}: missing actions/evidence")
    for required_widget in ("Button_NewGame", "Button_Continue", "Button_Challenge", "Button_Setting", "Button_Exit", "Construct", "PreConstruct"):
        if required_widget not in {h["widget"] for h in handlers}:
            err(f"missing title handler {required_widget}")

    # logo matrix
    ls = model["logo_selection"]
    for row in ls["language_matrix"]:
        if row["boot_logo_variant"] != row["config_expected_boot_variant"]:
            err(
                f"logo matrix mismatch for {row['culture']}: recovered {row['boot_logo_variant']} "
                f"vs boot_config {row['config_expected_boot_variant']}"
            )
    if len(ls["language_matrix"]) != 15:
        err(f"expected 15 languages in logo matrix, got {len(ls['language_matrix'])}")
    for code in ("zh-Hant", "ko", "en"):
        row = next((r for r in ls["language_matrix"] if r["culture"] == code), None)
        if not row or row["boot_logo_variant"] != "EN":
            err(f"expected {code} -> EN boot logo")
    row_ja = next((r for r in ls["language_matrix"] if r["culture"] == "ja"), None)
    row_sc = next((r for r in ls["language_matrix"] if r["culture"] == "zh-Hans"), None)
    if not row_ja or row_ja["boot_logo_variant"] != "JP" or row_ja["title_logo_switcher_index"] != 1:
        err("ja must map to JP boot logo and title index 1")
    if not row_sc or row_sc["boot_logo_variant"] != "SC" or row_sc["title_logo_switcher_index"] != 2:
        err("zh-Hans must map to SC boot logo and title index 2")
    if not row_ja or row_ja["title_logo_switcher_index"] != 1:
        err("ja title index must be 1")

    # legacy corrections
    corr_ids = {c["id"] for c in model["legacy_corrections"]}
    for required in (
        "order_language_vs_notice_logo",
        "boot_flow_gate",
        "notice_timer_defaults",
        "logo_asset_selection",
        "title_actions",
        "splash",
        "showtitle_latent_dev_blocks",
        "boot_config_timing_and_autoadvance",
    ):
        if required not in corr_ids:
            err(f"missing legacy correction {required}")

    # p02 trace
    p02 = model["runtime_trace_p02"]
    if p02["source"]["record_count"] != 1292 or sum(p02["source"]["record_types"].values()) != 1292:
        err("p02 trace record type counts do not sum to 1292")
    if len(p02["events"]) != 6:
        err(f"expected 6 p02 screen events, got {len(p02['events'])}")
    for ev in p02["events"]:
        for k in ("tag", "file", "description", "trace_seq", "t_ms", "width", "height", "bytes", "sha256"):
            if k not in ev:
                err(f"p02 event {ev.get('tag')}: missing {k}")
        if len(ev.get("sha256", "")) != 64:
            err(f"p02 event {ev['tag']}: bad sha256")

    # artifacts and pinned hashes
    try:
        load_probe()
        load_p48()
    except ModelError as exc:
        err(str(exc))
    for a in model["provenance"]["repo_inputs"]:
        p = REPO_ROOT / a["path"]
        if not p.exists():
            err(f"artifact missing: {a['path']}")
        else:
            raw = p.read_bytes()
            if len(raw) != a["bytes"] or _sha256_bytes(raw) != a["sha256"]:
                err(f"artifact hash mismatch: {a['path']} (regenerate provenance)")
    for er in EXTERNAL_REFS:
        if len(er["sha256"]) != 64 or er["bytes"] <= 0:
            err(f"bad external ref {er['path']}")

    # counts consistency
    c = model["counts"]
    checks = {
        "states": len(states),
        "transitions": len(transitions),
        "guards": len(guards),
        "timers": len(timers),
        "events": len(events),
        "native_functions": len(funcs),
        "strings": len(strings),
        "title_handlers": len(handlers),
        "event_scripts": len(model["event_scripts"]) - 1,
        "logo_matrix_rows": len(ls["language_matrix"]),
        "open_items": len(open_items),
        "legacy_corrections": len(model["legacy_corrections"]),
        "p02_screens": len(p02["events"]),
    }
    for k, v in checks.items():
        if c.get(k) != v:
            err(f"counts.{k}={c.get(k)} != {v}")
    if c.get("native_functions_overlap") != 27 or c.get("native_functions_p48_only") != 16 or c.get("native_functions_probe_only") != 14:
        err(
            "native function overlap accounting changed: "
            f"overlap={c.get('native_functions_overlap')} probe_only={c.get('native_functions_probe_only')} p48_only={c.get('native_functions_p48_only')}"
        )
    return errors


# <<<SECTION_A6>>>


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the recovered JSON")
    parser.add_argument("--check", action="store_true", help="regenerate and verify committed JSON + schema")
    parser.add_argument("--jsonschema", action="store_true", help="also validate with the optional jsonschema package")
    parser.add_argument("--print", dest="print_only", action="store_true", help="print the generated JSON to stdout")
    args = parser.parse_args()
    if not (args.write or args.check or args.print_only):
        parser.error("choose --write, --check or --print")
    model = build_model()
    text = serialize(model)
    if args.print_only:
        sys.stdout.write(text)
        return 0
    out_path = REPO_ROOT / OUTPUT_REL
    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"wrote {OUTPUT_REL} ({len(text.encode('utf-8'))} bytes, sha256 {_sha256_bytes(text.encode('utf-8'))})")
        return 0
    errors: list[str] = []
    if not out_path.exists():
        errors.append(f"missing {OUTPUT_REL}")
    elif out_path.read_bytes() != text.encode("utf-8"):
        errors.append(f"{OUTPUT_REL} is not byte-identical to regenerated model (run --write)")
    schema_path = REPO_ROOT / SCHEMA_REL
    if not schema_path.exists():
        errors.append(f"missing {SCHEMA_REL}")
    else:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        errors.extend(validate_with_builtin(model, schema))
        if args.jsonschema:
            errors.extend(validate_with_jsonschema(model, schema) or [])
    errors.extend(semantic_checks(model))
    if errors:
        for err in errors[:80]:
            print("FAIL:", err)
        if len(errors) > 80:
            print(f"... and {len(errors) - 80} more")
        return 1
    print(
        "OK: boot_flow_recovered.json deterministic + schema-valid; "
        f"{len(model['states'])} states, {len(model['transitions'])} transitions, "
        f"{len(model['guards'])} guards, {len(model['timers'])} timers, "
        f"{len(model['title_handlers'])} title handlers, {len(model['open_items'])} open items, "
        f"{len(model['native_functions'])} native functions, {len(model['strings'])} strings"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
