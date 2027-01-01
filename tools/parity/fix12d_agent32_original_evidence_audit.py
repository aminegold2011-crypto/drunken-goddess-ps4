#!/usr/bin/env python3
"""fix12d independent original-game evidence audit (helper agent-32).

Re-derives the fix12d original-artifact evidence from the shipped Windows
UE 5.8 build and the committed derived analysis, then cross-checks the current
repository tree implementation.  Stdlib only (a tiny PE32+ section reader is
used instead of pefile); no original game bytes are copied into the repo.

What is checked:
  A. Original shipping executable (sha256/size/PE image base):
     - p15 ending-closure key instruction bytes (49) at their VAs;
     - the 8 closing anchors (entry bytes, executable section);
     - AchieveEnding wrapper/thunk `call rel32` targets -> 0x144e051a0;
     - ShowEnding ctor default FadeSeconds 0.5f @+0xd8 / Wait=false @+0xdc /
       1.0f @+0xe0 (0x144d86520) and Execute fade load [rbx+0xd8]
       (0x144d86610);
     - HideEnding Execute loads [rbx+0x9c] and [rbx+0x98] (0x144d7f010);
     - present/absent engine string evidence (AchieveEnding/ShowEnding/...).
  B. Original containers (pak/ucas/utoc/global.ucas/global.utoc) sha256/size
     against analysis/extraction/summary.json.
  C. Original EventScript data:
     - analysis/gameplay/p15_agent34_ending_closure.json facts (11 endings,
       AchieveEnding/ShowEnding/HideEnding command counts 11/11/11,
       END_HEADING_BAD/END_000/END_000_VOICE, T_ENDING_000, WB_Ending_Kari);
     - analysis/gameplay/story_bundle.json cs_battle_gameover: sha256, 20
       nodes / 19 commands, root Commands order, exact command properties
       (AchieveEnding 1, ShowEnding T_ENDING_000 + keys + FadeSeconds 0.3,
       FadeIn 0.5, SetBGMVolume 0.3/0.3, Wait 2.0, WaitNext, HideEnding
       0.3/0.2).
  D. Original UI data:
     - WB_Ending_Kari / WB_GameOver / WB_Ending layout metadata (widget/text/
       animation counts, keys, localized Ending_01 message);
     - umg_bytecode_lift.json WB_Ending_Kari / WB_GameOver pseudocode facts
       (RunScript CS_Battle_GameOver, Format key A277EB..., Delay 5,
       AchieveEnding, Create WB_GameOver_C, AddToPlayerScreen(0),
       RemoveFromParent; WB_GameOver On Retry @3956 / On Title @4116 FadeOut
       0.5, ResetProgressForNewGame, AsyncSaveData, OpenLevel options).
  E. Optional fresh CUE4Parse re-extractions (temp dumps, never committed):
     - --fresh-ui-dir / --fresh-ui-dir2: layout JSON sha256 equality;
     - --fresh-lift: canonical package equality against committed lift;
     - --fresh-event-dump: every CS_Battle_GameOver export/property equals
       story_bundle.json (fresh C# decoder vs committed Python decoder).
  F. Repository tree at the checked-out head:
     - legacy T29 MainGameSession::enter_ending removed (src/tests docs),
       no ending_trigger emit, T28/T29 evidence rows kept and pinned;
     - Ending_01/Ending_02 run_ending_family: one sync CS_Battle_GameOver,
       WB_Ending_Kari message/key, direct WB_GameOver show, no GameOver
       transition; Ending_02 decoded-effect suppression guard;
     - shared handle_wb_gameover_navigation used by GameOver/Ending_01/
       Ending_02, clears pending_script_effects at Retry and Title exits;
     - separate ShowEnding/HideEnding fade fields + AchieveEnding dedup
       counters in event_runtime;
     - T28 UI residual `ending_kari_finished -> game_over` inventory (kept).

Usage:
  python tools/parity/fix12d_agent32_original_evidence_audit.py \
      --out-json reports/evidence/fix12d/agent-32/a32_original_evidence_audit.json \
      --out-txt  reports/evidence/fix12d/agent-32/a32_original_evidence_audit.txt
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

EXPECTED_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000

ANCHOR_ENTRY_BYTES = {
    "achieve_ending_command_wrapper": ("0x144d72190", "48895c241048896c"),
    "achieve_ending_exec_thunk": ("0x144d1ab70", "48895c240848897424"),
    "achieve_ending_impl": ("0x144e051a0", "85d20f84df010000"),
    "show_ending": ("0x144d86610", "405553574156488d"),
    "hide_ending": ("0x144d7f010", "48895c2420574883"),
    "transition_resolver": ("0x144d38f20", "4053565741564157"),
    "transition_to_next_state": ("0x144e03940", "48895c241848897c"),
    "resolver_exec_thunk": ("0x144ccea50", "48895c2408488974"),
}

EXE_PATTERN_CHECKS = [
    ("0x144d8656a", "c783d80000000000003f", "ShowEnding ctor mov dword [rbx+0xd8],0x3f000000 (FadeSeconds default 0.5f)"),
    ("0x144d86585", "c683dc00000000", "ShowEnding ctor mov byte [rbx+0xdc],0 (Wait=false)"),
    ("0x144d8658c", "c783e00000000000803f", "ShowEnding ctor mov dword [rbx+0xe0],0x3f800000 (1.0f)"),
    ("0x144d868aa", "f30f1083d8000000", "ShowEnding Execute movss xmm0,[rbx+0xd8]"),
    ("0x144d7f15f", "f30f10939c000000", "HideEnding Execute movss xmm2,[rbx+0x9c]"),
    ("0x144d7f16a", "f30f108b98000000", "HideEnding Execute movss xmm1,[rbx+0x98]"),
]

ACHIEVE_CALL_SITES = [
    ("0x144d72391", "0x144e051a0", "AchieveEnding command wrapper -> impl"),
    ("0x144d1abde", "0x144e051a0", "AchieveEnding exec thunk -> impl"),
]

ENDING_MESSAGE_KEY = "D7C4F3C04187C6B2839848BE2A35306E"
KARI_MESSAGE_WIDGET_KEY = "FC3AE0394E9E2485770CACB7705C3FAB"
KARI_ID_WIDGET_KEY = "BF5622FB4B11B6FD8C26588252C123FD"
KARI_ID_FORMAT_KEY = "A277EB524F4944BE08AEC28EB59328A1"


class PEFile:
    """Minimal PE32+ reader (DOS/COFF/optional headers + section table)."""

    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        d = self.data
        if d[:2] != b"MZ":
            raise ValueError("not MZ")
        self.e_lfanew = struct.unpack_from("<I", d, 0x3C)[0]
        if d[self.e_lfanew:self.e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not PE")
        coff = self.e_lfanew + 4
        self.machine = struct.unpack_from("<H", d, coff)[0]
        self.num_sections = struct.unpack_from("<H", d, coff + 2)[0]
        opt_size = struct.unpack_from("<H", d, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", d, opt)[0]
        if magic != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.sections = []
        sect_off = opt + opt_size
        for i in range(self.num_sections):
            s = sect_off + i * 40
            name = d[s:s + 8].split(b"\0", 1)[0].decode("ascii", "replace")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", d, s + 8)
            chars = struct.unpack_from("<I", d, s + 36)[0]
            self.sections.append({
                "name": name, "vsize": vsize, "vaddr": vaddr,
                "rawsize": rawsize, "rawptr": rawptr, "chars": chars,
            })

    def section_for_va(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            size = max(s["vsize"], s["rawsize"])
            if s["vaddr"] <= rva < s["vaddr"] + size:
                return s, rva - s["vaddr"]
        return None, None

    def read_va(self, va: int, n: int) -> bytes:
        s, delta = self.section_for_va(va)
        if s is None or delta + n > s["rawsize"]:
            raise ValueError("VA 0x%x outside raw section data" % va)
        off = s["rawptr"] + delta
        return self.data[off:off + n]

    def is_executable_va(self, va: int) -> bool:
        s, _ = self.section_for_va(va)
        return s is not None and bool(s["chars"] & 0x20000000)


class Audit:
    def __init__(self):
        self.checks = []
        self.skipped = []
        self.facts = {}

    def add(self, cid: str, ok: bool, detail: str):
        self.checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def add_eq(self, cid: str, got, expected, label: str):
        ok = got == expected
        detail = "%s: got %r expected %r" % (label, got, expected)
        return self.add(cid, ok, detail)

    def skip(self, cid: str, reason: str):
        self.skipped.append({"id": cid, "reason": reason})

    def passed(self):
        return sum(1 for c in self.checks if c["ok"])

    def failed(self):
        return [c for c in self.checks if not c["ok"]]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def values_equal(a, b) -> bool:
    """JSON equality where int/float numbers compare numerically (2 == 2.0)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(values_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(values_equal(x, y) for x, y in zip(a, b))
    return a == b


def props_equal(fp, bp) -> bool:
    if len(fp) != len(bp):
        return False
    for f, b in zip(fp, bp):
        if f.get("name") != b.get("name") or f.get("type") != b.get("type"):
            return False
        if not values_equal(f.get("value"), b.get("value")):
            return False
    return True


def code_only(text: str) -> str:
    """Drop // line comments so comments mentioning removed hooks do not count."""
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def unescape_cpp_string_literal(body: str) -> str:
    out = []
    i = 0
    mapping = {"r": "\r", "n": "\n", "t": "\t", '"': '"', "\\": "\\"}
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body) and body[i + 1] in mapping:
            out.append(mapping[body[i + 1]])
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def audit_exe(audit: Audit, exe_path: Path, p15: dict):
    sec = "A.exe"
    if not exe_path.is_file():
        audit.add(sec + ".exists", False, "missing exe: %s" % exe_path)
        return
    pe = PEFile(exe_path)
    digest = sha256_bytes(pe.data)
    audit.add(sec + ".sha256_size",
              digest == EXPECTED_EXE_SHA and len(pe.data) == EXPECTED_EXE_SIZE,
              "sha256=%s size=%d (expected %s / %d)" % (
                  digest, len(pe.data), EXPECTED_EXE_SHA, EXPECTED_EXE_SIZE))
    audit.add(sec + ".pe_image_base",
              pe.image_base == EXPECTED_IMAGE_BASE and any(
                  s["name"] == ".text" for s in pe.sections),
              "image_base=0x%x sections=%s" % (
                  pe.image_base, [s["name"] for s in pe.sections]))
    audit.facts["exe_sha256"] = digest
    audit.facts["exe_size"] = len(pe.data)

    ea = p15["exe_analysis"]
    inputs_exe = p15["inputs"]["shipping_exe"]
    audit.add(sec + ".p15_exe_identity",
              ea["sha256"] == digest and ea["size"] == len(pe.data)
              and int(ea["image_base"], 16) == pe.image_base
              and inputs_exe["sha256"] == digest
              and inputs_exe["size"] == len(pe.data),
              "p15 exe_analysis + inputs.shipping_exe match fresh exe hash/size/base")

    # 49 key instruction byte checks.
    ki = ea["key_instructions"]
    bad = []
    regions = {}
    for entry in ki:
        va = int(entry["addr"], 16)
        want = bytes.fromhex(entry["bytes"])
        try:
            got = pe.read_va(va, len(want))
        except ValueError as exc:
            bad.append((entry["addr"], str(exc)))
            continue
        regions[entry["region"]] = regions.get(entry["region"], 0) + 1
        if got != want:
            bad.append((entry["addr"], got.hex(), entry["bytes"]))
    audit.add(sec + ".p15_key_instructions",
              len(ki) == 49 and not bad,
              "%d/%d instruction byte sequences match at VA; regions=%s bad=%s" % (
                  len(ki) - len(bad), len(ki),
                  json.dumps(regions, sort_keys=True), bad[:3]))

    # 8 anchors: byte-pinned entry + in executable section + matches p15 anchors.
    anchors = ea["anchors"]
    anchor_bad = []
    for name, (va_s, hex_s) in ANCHOR_ENTRY_BYTES.items():
        va = int(va_s, 16)
        got = pe.read_va(va, len(bytes.fromhex(hex_s))).hex()
        if anchors.get(name) != va_s:
            anchor_bad.append((name, "p15 anchor", anchors.get(name), va_s))
        if got != hex_s:
            anchor_bad.append((name, "entry bytes", got, hex_s))
        if not pe.is_executable_va(va):
            anchor_bad.append((name, "not executable"))
    audit.add(sec + ".anchors_entry_bytes",
              not anchor_bad,
              "8 anchors (AchieveEnding wrapper/thunk/impl, ShowEnding, HideEnding, "
              "transition_resolver, transition_to_next_state, resolver_exec_thunk) "
              "executable + entry bytes pinned; bad=%s" % (anchor_bad,))

    # AchieveEnding call rel32 targets.
    call_bad = []
    for site_s, want_s, label in ACHIEVE_CALL_SITES:
        site = int(site_s, 16)
        want = int(want_s, 16)
        b = pe.read_va(site, 5)
        if b[0] != 0xE8:
            call_bad.append((label, "opcode", b.hex()))
            continue
        rel = struct.unpack_from("<i", b, 1)[0]
        target = site + 5 + rel
        if target != want:
            call_bad.append((label, "target", hex(target), want_s))
    callers = ea.get("e8_callers", {}).get("achieve_ending_impl_0x144e051a0", [])
    for site_s, _, _ in ACHIEVE_CALL_SITES:
        if site_s not in callers:
            call_bad.append(("p15 e8_callers missing", site_s))
    audit.add(sec + ".achieve_ending_calls",
              not call_bad,
              "E8 rel32 calls at 0x144d72391/0x144d1abde -> 0x144e051a0; p15 e8_callers=%s; bad=%s" % (
                  callers, call_bad))

    # ShowEnding / HideEnding fade field instructions.
    pat_bad = []
    for va_s, hex_s, label in EXE_PATTERN_CHECKS:
        va = int(va_s, 16)
        got = pe.read_va(va, len(bytes.fromhex(hex_s))).hex()
        if got != hex_s:
            pat_bad.append((label, va_s, got, hex_s))
    audit.add(sec + ".show_hide_fade_instructions",
              not pat_bad,
              "ShowEnding ctor default 0.5f @+0xd8; Execute load @+0xd8; "
              "HideEnding Execute loads distinct fields +0x9c and +0x98; bad=%s" % (pat_bad,))

    # present strings.
    ps = ea["present_strings"]
    ps_bad = []
    ps_count = 0
    for name in ("AchieveEnding", "ShowEnding", "HideEnding", "GetDisplayText",
                 "TransitionToNextState", "NextStateAbilityClass"):
        rec = ps.get(name)
        if not rec:
            ps_bad.append((name, "missing"))
            continue
        # p15 string probes are prefix matches (e.g. GetDisplayText also matches
        # GetDisplayTextColor); assert every listed address starts with the name.
        for addr_s in rec.get("ascii", []):
            got = pe.read_va(int(addr_s, 16), len(name))
            ps_count += 1
            if got != name.encode("ascii"):
                ps_bad.append((name, "ascii", addr_s))
        for addr_s in rec.get("utf16", []):
            got = pe.read_va(int(addr_s, 16), len(name) * 2)
            ps_count += 1
            if got != name.encode("utf-16le"):
                ps_bad.append((name, "utf16", addr_s))
    audit.add(sec + ".present_strings",
              not ps_bad and ps_count > 0,
              "%d present-string addresses start with the probe names "
              "(prefix probe: GetDisplayText also matches GetDisplayTextColor); bad=%s" % (
                  ps_count, ps_bad[:3]))

    # absent strings: raw ASCII/UTF-16LE not present anywhere in the exe.
    absent_bad = []
    for entry in ea["absent_strings"]:
        probe = entry["probe"]
        if probe.encode("ascii") in pe.data:
            absent_bad.append((probe, "ascii"))
        if probe.encode("utf-16le") in pe.data:
            absent_bad.append((probe, "utf16"))
    audit.add(sec + ".absent_strings",
              not absent_bad and len(ea["absent_strings"]) == 9,
              "9 absent probes (GA_MainGameState_Ending/_01/_02, WB_Ending_Kari, "
              "WB_Ending, EndingCall, MainGame/State/ED, GA_MainGameState_Start, "
              "GA_MainGameState_) absent from the raw exe; bad=%s" % (absent_bad,))


def audit_containers(audit: Audit, paks_dir: Path, summary: dict, skip_hash: bool):
    if skip_hash:
        audit.skip("A.containers_hashes", "--skip-container-hash")
        return
    files = summary["inputs"]["source_files"]
    bad = []
    for name, rec in sorted(files.items()):
        p = paks_dir / name
        if not p.is_file():
            bad.append((name, "missing"))
            continue
        size = p.stat().st_size
        digest = sha256_file(p)
        if size != rec["size_bytes"] or digest != rec["sha256"]:
            bad.append((name, size, digest, rec["size_bytes"], rec["sha256"]))
    audit.add("B.containers_hashes", not bad and len(files) == 5,
              "5 original containers (pak/ucas/utoc/global.ucas/global.utoc) "
              "sha256+size == analysis/extraction/summary.json; bad=%s" % (bad,))


def audit_original_data(audit: Audit, p15: dict, bundle: dict, root: Path,
                        fresh_event_dump: Path | None):
    ev = p15["event_script_ending"]
    audit.add_eq("C.p15.ending_command_counts", ev["command_counts"],
                 {"BCS_ChobiCommand_AchieveEnding": 11,
                  "BCS_ChobiCommand_HideEnding": 11,
                  "BCS_ChobiCommand_ShowEnding": 11},
                 "ending command counts (11 ending scripts)")
    audit.add_eq("C.p15.ending_ids", ev["ending_ids"], list(range(1, 12)),
                 "ending ids 1..11")
    audit.add("C.p15.ending_keys",
              ev["ending_id_to_thumbnail"].get("1") == "T_ENDING_000"
              and ev["ending_id_to_keys"].get("1") == {
                  "heading": "END_HEADING_BAD", "name": "END_000", "voice": "END_000_VOICE"}
              and len(ev["scripts"]) == 11
              and ev["localization"]["key_count"] == 26
              and ev["localization"]["all_keys_have_language_count"] is True,
              "ending 1 thumbnail T_ENDING_000; END_HEADING_BAD/END_000/END_000_VOICE; "
              "11 scripts; 26 localized keys all with language counts")
    kari = p15["wb_ending_kari"]
    flow = kari["flow"]
    audit.add("C.p15.wb_ending_kari_flow",
              kari["export_count"] == 17
              and flow["run_script_relative"] == "Battle/CS_Battle_GameOver"
              and flow["creates_wb_game_over"] is True
              and flow["achieve_ending_call"] is True
              and flow["delay_seconds"] == 5.0
              and flow["format_text_key"] == KARI_ID_FORMAT_KEY
              and flow["format_text_source"] == "Ending ID {ID}"
              and flow["set_text_targets_ordered"] == [
                  "TextBlock_EndingID", "TextBlock_EndingMessage"],
              "WB_Ending_Kari: 17 exports; RunScript CS_Battle_GameOver; "
              "Format key A277EB... 'Ending ID {ID}'; Delay 5.0; AchieveEnding; "
              "Create WB_GameOver; SetText EndingID+EndingMessage")
    scan = p15["inputs"]["import_scan"]
    audit.add("C.p15.import_scan",
              scan["packages_scanned"] == 4201 and scan["packages_failed"] == 0
              and scan["import_match_count"] == 54,
              "import scan: 4201 packages, 0 failed, 54 matches")

    # p15 repo inputs pin the committed analysis files.
    bad = []
    for rel, rec in sorted(p15["inputs"]["repo_inputs"].items()):
        p = root / rel
        if not p.is_file():
            bad.append((rel, "missing"))
            continue
        size = p.stat().st_size
        digest = sha256_file(p)
        if size != rec["size"] or digest != rec["sha256"]:
            bad.append((rel, size, digest, rec["size"], rec["sha256"]))
    audit.add("C.p15.repo_inputs_hashes", not bad,
              "p15 repo_inputs hashes match committed analysis files; bad=%s" % (bad,))

    # story_bundle source chain.
    decoded_path = root / "analysis/gameplay/event_scripts_decoded.json"
    decoded_sha = sha256_file(decoded_path)
    audit.add("C.bundle.source_chain",
              bundle["source"]["decoded_sha256"] == decoded_sha
              and bundle["source"]["decoded_sha256"] ==
              "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c",
              "story_bundle.source.decoded_sha256 == sha256(event_scripts_decoded.json) "
              "= %s" % decoded_sha)

    assets = [a for a in bundle["assets"] if a.get("script_id") == "cs_battle_gameover"]
    if not audit.add("C.bundle.cs_battle_gameover_present", len(assets) == 1,
                     "cs_battle_gameover assets=%d" % len(assets)):
        return
    a = assets[0]
    audit.add_eq("C.bundle.cs_battle_gameover_sha", a["sha256"],
                 "71839b3f0a834a9601602a7507d3acca794c2cecdbf41eb751dc84c4e723bbed",
                 "cs_battle_gameover sha256")
    audit.add_eq("C.bundle.cs_battle_gameover_counts", a["counts"],
                 {"nodes": 20, "roots": 1, "commands": 19, "conditions": 0,
                  "entry_nodes": 19, "properties": 15, "references": 19,
                  "localization_refs": 3},
                 "cs_battle_gameover counts")
    by_index = {e["export_index"]: e for e in a["exports"]}
    root_exp = by_index[19]
    cmds_prop = [p for p in root_exp["properties"] if p["name"] == "Commands"][0]
    cmds = cmds_prop["value"]
    order = [c["name"] for c in cmds]
    non_comment = [c["name"] for c in cmds if "Comment" not in c["name"]]
    audit.add("C.bundle.cs_battle_gameover_order",
              len(order) == 19 and non_comment == [
                  "BCS_ChobiCommand_AchieveEnding_0",
                  "BCS_ChobiCommand_ShowEnding_0",
                  "BCS_ChobiCommand_FadeIn_0",
                  "BCS_ChobiCommand_SetBGMVolume_0",
                  "CBS_Command_Wait_0",
                  "BCS_ChobiCommand_WaitNext_0",
                  "BCS_ChobiCommand_HideEnding_0",
              ],
              "root Commands (19, 11 comments + 7 command classes in order): %s" %
              " -> ".join(non_comment))

    def props(idx):
        return {p["name"]: p["value"] for p in by_index[idx]["properties"]}

    achieve = props(0)
    fade_in = props(1)
    hide = props(2)
    bgm = props(3)
    show = props(4)
    wait_next = props(5)
    wait = props(18)
    audit.add("C.bundle.cs_battle_gameover_props",
              by_index[0]["class_name"] == "BCS_ChobiCommand_AchieveEnding"
              and achieve == {"EndingID": 1}
              and by_index[1]["class_name"] == "BCS_ChobiCommand_FadeIn"
              and fade_in == {"Duration": 0.5}
              and by_index[2]["class_name"] == "BCS_ChobiCommand_HideEnding"
              and hide == {"FadeSeconds": 0.30000001192092896,
                           "KeepBackSeconds": 0.20000000298023224}
              and by_index[3]["class_name"] == "BCS_ChobiCommand_SetBGMVolume"
              and bgm == {"Volume": 0.30000001192092896,
                          "Duration": 0.30000001192092896}
              and by_index[4]["class_name"] == "BCS_ChobiCommand_ShowEnding"
              and show.get("FadeSeconds") == 0.30000001192092896
              and show.get("Image", {}).get("instanced_struct", {}).get(
                  "properties", {}).get("Path") ==
              "/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000.T_ENDING_000"
              and show.get("Heading", {}).get("key") == "END_HEADING_BAD"
              and show.get("Name", {}).get("key") == "END_000"
              and show.get("Voice", {}).get("key") == "END_000_VOICE"
              and show.get("Heading", {}).get("table_id") == "DA_LocalizeTextData_EndingCall"
              and by_index[5]["class_name"] == "BCS_ChobiCommand_WaitNext"
              and wait_next == {}
              and by_index[18]["class_name"] == "CBS_Command_Wait"
              and wait == {"Seconds": 2.0},
              "AchieveEnding(EndingID=1); ShowEnding(T_ENDING_000, END_HEADING_BAD/"
              "END_000/END_000_VOICE via DA_LocalizeTextData_EndingCall, FadeSeconds=0.3); "
              "FadeIn(0.5); SetBGMVolume(0.3, 0.3); Wait(2.0); WaitNext{}; "
              "HideEnding(FadeSeconds=0.3, KeepBackSeconds=0.2)")

    # Optional fresh CUE4Parse event dump cross-check (independent C# decoder).
    if fresh_event_dump is None:
        audit.skip("C.fresh_event_dump_matches_bundle", "no --fresh-event-dump")
    elif not fresh_event_dump.is_file():
        audit.add("C.fresh_event_dump_matches_bundle", False,
                  "missing %s" % fresh_event_dump)
    else:
        raw = fresh_event_dump.read_bytes()
        fresh = json.loads(raw.decode("utf-8"))
        audit.facts["fresh_event_dump"] = {
            "path": str(fresh_event_dump), "sha256": sha256_bytes(raw),
            "bytes": len(raw)}
        if not audit.add("C.fresh_event_dump_shape",
                         len(fresh["assets"]) == 1 and fresh["failed_assets"] == 0
                         and fresh["total_exports"] == 20,
                         "fresh dump assets=%d failed=%d exports=%d" % (
                             len(fresh["assets"]), fresh["failed_assets"],
                             fresh["total_exports"])):
            return
        fasset = fresh["assets"][0]
        fex = {e["export_index"]: e for e in fasset["exports"]}
        mismatches = []
        matched_props = 0
        for idx in sorted(by_index):
            be = by_index[idx]
            fe = fex.get(idx)
            if fe is None:
                mismatches.append((idx, "missing export"))
                continue
            if (fe["name"], fe["class_name"]) != (be["name"], be["class_name"]):
                mismatches.append((idx, "name/class", fe["name"], fe["class_name"],
                                   be["name"], be["class_name"]))
            bp = be["properties"]
            fp = fe["properties"]
            if not props_equal(fp, bp):
                mismatches.append((idx, "properties", canonical(fp)[:180],
                                   canonical(bp)[:180]))
            matched_props += len(bp)
        audit.add("C.fresh_event_dump_matches_bundle",
                  not mismatches and matched_props == 15
                  and len(fex) == 20,
                  "fresh CUE4Parse dump (sha256 %s, %d bytes) vs story_bundle: "
                  "20/20 exports, %d decoded properties exact-equal; mismatches=%s" % (
                      sha256_bytes(raw), len(raw), matched_props, mismatches[:3]))


def audit_ui_data(audit: Audit, root: Path, fresh_ui_dirs, fresh_lift: Path | None):
    ui = root / "analysis/ui/layouts/widgets/Bacchus"
    layout_paths = {
        "WB_Ending_Kari": ui / "Gameplay/MainGame/State/ED/WB_Ending_Kari.json",
        "WB_GameOver": ui / "Art/UI/GameOver/WB_GameOver.json",
        "WB_Ending": ui / "Art/UI/Ending/WB_Ending.json",
    }
    layouts = {}
    for name, p in layout_paths.items():
        layouts[name] = json.loads(p.read_text(encoding="utf-8"))
    kari = layouts["WB_Ending_Kari"]
    kari_texts = {t["key"]: t["source_string"] for t in kari["texts"]}
    audit.add("D.layouts_counts",
              (len(kari["widgets"]), len(kari["texts"]), len(kari["animations"])) == (6, 2, 0)
              and (len(layouts["WB_GameOver"]["widgets"]),
                   len(layouts["WB_GameOver"]["texts"]),
                   len(layouts["WB_GameOver"]["animations"])) == (7, 0, 2)
              and (len(layouts["WB_Ending"]["widgets"]),
                   len(layouts["WB_Ending"]["texts"]),
                   len(layouts["WB_Ending"]["animations"])) == (12, 3, 0)
              and not kari["issues"] and not layouts["WB_GameOver"]["issues"]
              and not layouts["WB_Ending"]["issues"]
              and kari_texts.get(KARI_ID_WIDGET_KEY) == "Ending ID 00",
              "WB_Ending_Kari 6 widgets/2 texts/0 anims; WB_GameOver 7/0/2; "
              "WB_Ending 12/3/0; issues=0; EndingID widget text 'Ending ID 00'")

    # C++ Ending_01 message literal must equal the WB_Ending_Kari message table text.
    mgs = (root / "src/gameplay/main_game_session.cpp").read_text(encoding="utf-8")
    m = re.search(r'ctx\.ending_message\s*=\s*((?:"(?:[^"\\]|\\.)*"\s*)+);', mgs)
    cpp_message = None
    if m:
        parts = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))
        cpp_message = "".join(unescape_cpp_string_literal(p) for p in parts)
    layout_message = kari_texts.get(KARI_MESSAGE_WIDGET_KEY)
    audit.add("D.ending_message_matches_original_widget_text",
              cpp_message is not None and cpp_message == layout_message
              and cpp_message.endswith("\r\n" + cpp_message.split("\r\n", 1)[1])
              and "\r\n" in cpp_message,
              "C++ run_ending_family ending_message (len=%s, CRLF=%s) == "
              "WB_Ending_Kari %s source_string; message key %s" % (
                  len(cpp_message) if cpp_message is not None else None,
                  ("\r\n" in cpp_message) if cpp_message else None,
                  KARI_MESSAGE_WIDGET_KEY, ENDING_MESSAGE_KEY))

    # Committed fresh-layout sha256 evidence for optional re-extractions.
    layout_hashes = {name: sha256_file(p) for name, p in layout_paths.items()}
    audit.facts["committed_layout_sha256"] = layout_hashes
    if not fresh_ui_dirs:
        audit.skip("D.fresh_layouts_match_committed", "no --fresh-ui-dir/--fresh-ui-dir2")
    else:
        fresh_hashes = {}
        for d in fresh_ui_dirs:
            base = Path(d) / "widgets/Bacchus"
            for rel in ("Gameplay/MainGame/State/ED/WB_Ending_Kari.json",
                        "Art/UI/GameOver/WB_GameOver.json",
                        "Art/UI/Ending/WB_Ending.json"):
                p = base / rel
                if p.is_file():
                    fresh_hashes[p.stem] = sha256_file(p)
        audit.facts["fresh_layout_sha256"] = fresh_hashes
        want = set(layout_paths)
        audit.add("D.fresh_layouts_match_committed",
                  set(fresh_hashes) == want
                  and all(fresh_hashes[k] == layout_hashes[k] for k in want),
                  "fresh CUE4Parse ui_layout_extract files byte-identical to committed: %s" %
                  json.dumps({k: fresh_hashes.get(k) == layout_hashes[k] for k in sorted(want)}))

    # UMG bytecode lift checks.
    lift_path = root / "analysis/ui/umg_bytecode_lift.json"
    lift = json.loads(lift_path.read_text(encoding="utf-8"))
    pkgs = lift["packages"]
    gk = pkgs["WB_Ending_Kari"]
    ggo = pkgs["WB_GameOver"]
    kari_lines = []
    for f in gk["functions"]:
        kari_lines.extend(f["pseudocode"])
    kari_txt = "\n".join(kari_lines)
    go_lines = []
    for f in ggo["functions"]:
        go_lines.extend(f["pseudocode"])
    go_txt = "\n".join(go_lines)
    tokens_kari = [
        "CBS_ScriptAsset'CS_Battle_GameOver'",
        'KismetTextLibrary.Format(Text(Source="Ending ID {ID}", Key="%s"' % KARI_ID_FORMAT_KEY,
        "TextBlock_EndingID.SetText(",
        "TextBlock_EndingMessage.SetText(Message)",
        "KismetSystemLibrary.Delay(self, 5,",
        "BCS_PlayerProgressSubsystem.AchieveEnding(Ending ID)",
        "WidgetBlueprintLibrary.Create(self, WidgetBlueprintGeneratedClass'WB_GameOver_C', None)",
        "AddToPlayerScreen(0)",
        "RemoveFromParent()",
    ]
    missing = [t for t in tokens_kari if t not in kari_txt]
    # Construct block order (L146..L890): RunScript -> Format -> SetText ID ->
    # SetText Message -> Delay 5 -> AchieveEnding -> goto L45; the L45 block
    # (Create WB_GameOver_C -> AddToPlayerScreen(0)) is emitted first in the
    # listing because L15/L45 are jump targets before the Construct entry.
    order_idx = [kari_txt.find(t) for t in (
        "CBS_ScriptAsset'CS_Battle_GameOver'",
        'KismetTextLibrary.Format(Text(Source="Ending ID {ID}"',
        "TextBlock_EndingID.SetText(",
        "TextBlock_EndingMessage.SetText(Message)",
        "KismetSystemLibrary.Delay(self, 5,",
        "BCS_PlayerProgressSubsystem.AchieveEnding(Ending ID)",
        "goto L45",
    )]
    audit.add("D.lift.wb_ending_kari",
              gk["totals"] == {"functions": 3, "expressions": 39, "statements": 36}
              and not missing and all(x >= 0 for x in order_idx)
              and order_idx == sorted(order_idx)
              and "OpenLevel" not in kari_txt,
              "WB_Ending_Kari 3f/39e/36s: RunScript CS_Battle_GameOver -> Format "
              "A277EB... 'Ending ID {ID}' -> SetText ID/Message -> Delay(5) -> "
              "AchieveEnding(Ending ID) -> goto L45 (Create WB_GameOver_C @L45 -> "
              "AddToPlayerScreen(0) @L98); L15 RemoveFromParent; no OpenLevel; "
              "missing=%s" % (missing,))

    retry_pseudo = " ".join(
        f["pseudocode"][-1] if False else " ".join(f["pseudocode"])
        for f in ggo["functions"] if f["name"] == "On Retry")
    entries = {f["name"]: f.get("ubergraph_entries") for f in ggo["functions"]}
    open_retry = ("OpenLevelBySoftObjectPtr(self, SoftObject(\"/Game/Bacchus/Maps/Sandbox/"
                  "MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame\"), true, "
                  "CallFunc_GetRetryOpenLevelOptions_ReturnValue)")
    open_title = ("OpenLevelBySoftObjectPtr(self, SoftObject(\"/Game/Bacchus/Maps/Boot.Boot\"), "
                  "true, \"From=Menu?\")")
    fade_calls = go_txt.count("(CallFunc_NewPlayAnimationProxyObject_Result_1, self, FadeOut, 0, 1, 0, 0.5)")
    fade_calls += go_txt.count("(CallFunc_NewPlayAnimationProxyObject_Result_2, self, FadeOut, 0, 1, 0, 0.5)")
    go_missing = [t for t in (
        "BCS_PlayerProgressSubsystem.ResetProgressForNewGame()",
        "BCS_PlayerProgressSubsystem.AsyncSaveData()",
        "BCS_GrowthScreenWidget.GetRetryOpenLevelOptions()",
        open_retry, open_title, "KismetSystemLibrary.Delay(self, 0.6,",
    ) if t not in go_txt]
    audit.add("D.lift.wb_gameover",
              ggo["totals"] == {"functions": 15, "expressions": 213, "statements": 198}
              and entries.get("On Retry") == [3956]
              and entries.get("On Title") == [4116]
              and entries.get("Construct") == [2338]
              and fade_calls == 2
              and not go_missing
              and "AchieveEnding" not in go_txt
              and "CS_Battle_GameOver" not in go_txt,
              "WB_GameOver 15f/213e/198s: Construct @2338, On Retry @3956, On Title "
              "@4116; FadeOut anim 0.5 x2; Delay 0.6; ResetProgressForNewGame; "
              "AsyncSaveData; GetRetryOpenLevelOptions; OpenLevel LV_Sandbox_MainGame "
              "and Boot 'From=Menu?'; no AchieveEnding/CS_Battle_GameOver in widget; "
              "missing=%s fade_calls=%d" % (go_missing, fade_calls))
    audit.facts["ending_retry_widget_pseudo_len"] = len(retry_pseudo)

    if fresh_lift is None:
        audit.skip("D.fresh_lift_matches_committed", "no --fresh-lift")
    elif not fresh_lift.is_file():
        audit.add("D.fresh_lift_matches_committed", False, "missing %s" % fresh_lift)
    else:
        raw = fresh_lift.read_bytes()
        fresh = json.loads(raw.decode("utf-8"))
        eq = {}
        for name in ("WB_Ending_Kari", "WB_GameOver"):
            fpkg = fresh["packages"].get(name)
            eq[name] = fpkg is not None and canonical(fpkg) == canonical(pkgs[name])
        audit.facts["fresh_lift"] = {
            "path": str(fresh_lift), "sha256": sha256_bytes(raw), "bytes": len(raw)}
        audit.add("D.fresh_lift_matches_committed",
                  all(eq.values()),
                  "fresh lift_kismet of %s vs committed umg_bytecode_lift.json "
                  "canonical package equality: %s" % (
                      sorted(fresh["packages"]), json.dumps(eq)))


def audit_repo(audit: Audit, root: Path):
    mgs = (root / "src/gameplay/main_game_session.cpp").read_text(encoding="utf-8")
    mgh = (root / "src/gameplay/main_game_session.h").read_text(encoding="utf-8")
    results_cpp = (root / "tests/gameplay/test_main_game_session_results.cpp").read_text(encoding="utf-8")
    runner_cpp = (root / "tests/gameplay/test_story_script_runner.cpp").read_text(encoding="utf-8")
    router_cpp = (root / "src/event_runtime/src/event_router.cpp").read_text(encoding="utf-8")
    router_hpp = (root / "src/event_runtime/include/dg/event_runtime/event_router.hpp").read_text(encoding="utf-8")
    prov_hpp = (root / "src/event_runtime/include/dg/event_runtime/condition_providers.hpp").read_text(encoding="utf-8")
    docs = (root / "docs/gameplay/session_controller.md").read_text(encoding="utf-8")
    screen_mgr = (root / "src/ui/screens/screen_manager.cpp").read_text(encoding="utf-8")
    ui_bind = (root / "src/ui/screens/ui_bindings.cpp").read_text(encoding="utf-8")

    src_hits = []
    for p in sorted((root / "src").rglob("*")):
        if p.suffix not in (".cpp", ".h", ".hpp"):
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r"\benter_ending\s*\(", code_only(txt)):
            src_hits.append(str(p.relative_to(root)))
    audit.add("F.t29.enter_ending_removed_from_src",
              not src_hits
              and "void MainGameSession::enter_ending" not in mgs
              and "void enter_ending(" not in mgh
              and "ending_trigger" not in mgs,
              "no enter_ending( call/definition in src/**; no ending_trigger emit in "
              "main_game_session.cpp; hits=%s" % (src_hits,))

    test_hits = []
    for p in sorted((root / "tests").rglob("*")):
        if p.suffix not in (".cpp", ".h", ".py"):
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r"\.enter_ending\s*\(", code_only(txt)):
            test_hits.append(str(p.relative_to(root)))
    audit.add("F.t29.tests_use_enter_state",
              not test_hits
              and "void enter_ending_state(int id)" in runner_cpp
              and "session.enter_state(machine, index);" in runner_cpp
              and "enter_state(rig.machine, StateIndex::Ending_01)" in results_cpp
              and "enter_state(rig.machine, StateIndex::Ending_02)" in results_cpp
              and "enter_state(rig.machine, StateIndex::Ending)" in results_cpp
              and results_cpp.count('!trace_has(') >= 2,
              "tests have no legacy .enter_ending( call; runner helper routes id 1/2/other "
              "through enter_state; results tests assert no ending_trigger/T29 row")

    audit.add("F.t29.rows_and_docs",
              '"T28", "Ending_01", "WB_GameOver (UI)"' in mgs
              and "WB_Ending_Kari To GameOver" in mgs
              and '"T29", "Ending trigger (unobserved)", "Ending_01 / Ending_02"' in mgs
              and "BlockedReclassified" in mgs
              and "legacy enter_ending hook removed in fix12d" in mgs
              and "The legacy T29 `enter_ending(machine, ending_id)` test hook was removed in" in docs
              and "WB_Ending_Kari widget hook" in docs
              and "direct `WB_GameOver_C` create" in docs,
              "T28/T29 evidence rows retained (T29 BlockedReclassified + hook-removed text; "
              "T28 WB_Ending_Kari To GameOver); session_controller.md documents removal")

    # Ending family slice.
    start = mgs.find("void run_ending_family(")
    end = mgs.find("class Ending01State", start)
    fam = mgs[start:end] if start >= 0 and end > start else ""
    fam_code = code_only(fam)
    audit.add("F.endings.run_ending_family",
              bool(fam)
              and 'ctx.run_script("CS_Battle_GameOver", false);' in fam_code
              and "ctx.suppress_decoded_ending_script_effects = ending_id != 1;" in fam_code
              and "request_replace" not in fam_code
              and "GameOverState" not in fam_code
              and 'ctx.ending_message_key = "%s";' % ENDING_MESSAGE_KEY in fam_code
              and 'ctx.ending_id_text = "Ending ID " + std::to_string(ending_id);' in fam_code
              and 'ctx.presentation->show_widget("WB_GameOver");' in fam_code
              and 'ctx.presentation->hide_widget("WB_Ending_Kari");' in fam_code
              and "ctx.progress->achieve_ending(ending_id);" in fam_code
              and "if (suppress_decoded_ending_script_effects &&" in mgs,
              "run_ending_family: single sync CS_Battle_GameOver (false=not async), "
              "suppress=ending_id!=1 restored after, message key D7C4F3..., AchieveEnding, "
              "direct WB_GameOver show, WB_Ending_Kari hide, no request_replace/GameOverState; "
              "suppression guard present in apply_script_execution_effects")

    nav_start = mgs.find("EventResult handle_wb_gameover_navigation(")
    nav_end = mgs.find("class GameOverState", nav_start)
    nav = mgs[nav_start:nav_end] if nav_start >= 0 and nav_end > nav_start else ""
    nav_code = code_only(nav)
    audit.add("F.endings.shared_nav_handler",
              bool(nav)
              and nav_code.count("ctx.pending_script_effects.clear();") == 2
              and "ctx.progress->reset_progress_for_new_game();" in nav_code
              and "ctx.progress->async_save_data();" in nav_code
              and "ctx.progress->set_b_start_new_game(start_new_game);" in nav_code
              and "layout.retry_map" in nav_code
              and "layout.title_map" in nav_code
              and "layout.title_option" in nav_code
              and "fade_out_choice_seconds" in nav_code
              and nav_code.count("K@3956") == 1 and nav_code.count("K@4116") == 1
              and "G10" in nav_code and "G11" in nav_code
              and mgs.count("return handle_wb_gameover_navigation(") == 3
              and "return handle_wb_gameover_navigation(sm, ctx, name(), event);" in mgs,
              "handle_wb_gameover_navigation: clears pending_script_effects at both Retry "
              "and Title exits; ResetProgressForNewGame/AsyncSaveData/bStartNewGame/retry "
              "options; LV_Sandbox_MainGame G10 + Boot From=Menu? G11; fade_out_delay+"
              "fade_out_choice trace; called by GameOverState + Ending01 + Ending02 (3)")

    audit.add("F.endings.tests_present",
              "fix12d_f7_retry_title_clears_pending_ending_effects" in runner_cpp
              and "suppress_decoded_ending_script_effects" in mgs
              and "ending_hide_fade_seconds" in (root / "tests/event_runtime/test_event_router.cpp").read_text(encoding="utf-8")
              and "ending_keep_back_seconds" in (root / "tests/event_runtime/test_event_router.cpp").read_text(encoding="utf-8")
              and "new_endings_recorded()" in (root / "tests/event_runtime/test_event_router.cpp").read_text(encoding="utf-8"),
              "tests include fix12d_f7_retry_title_clears_pending_ending_effects, "
              "a49 fade/keep-back assertions and new_endings_recorded() dedup assertions")

    # Separate fades + dedup counters.
    idx_show = router_cpp.find("state_.presentation.ending_fade_seconds = fade_seconds;")
    idx_hide = router_cpp.find("state_.presentation.ending_hide_fade_seconds = fade_seconds;")
    idx_keep = router_cpp.find("state_.presentation.ending_keep_back_seconds = keep_back_seconds;")
    audit.add("F.fades.separate_fields",
              0 <= idx_show < idx_hide < idx_keep
              and "double ending_fade_seconds = 0.0;" in prov_hpp
              and "double ending_hide_fade_seconds = 0.0;" in prov_hpp
              and "double ending_keep_back_seconds = 0.0;" in prov_hpp,
              "ShowEnding -> ending_fade_seconds; HideEnding -> ending_hide_fade_seconds + "
              "ending_keep_back_seconds (distinct fields, source order Show<Hide<Keep)")

    audit.add("F.dedup.endings_counters",
              "ending_list_contains(state_.profile.achieved_ending_ids, ending_id)" in router_cpp
              and "add_unique(state_.profile.achieved_ending_ids, token);" in router_cpp
              and "if (!already_recorded) {" in router_cpp
              and "++new_endings_recorded_;" in router_cpp
              and "int new_endings_recorded() const { return new_endings_recorded_; }" in router_hpp
              and "int new_endings_recorded_ = 0;" in router_hpp
              and "runtime_save_ = nullptr;" in router_cpp
              and "runtime_save_ = save_reference;" in router_cpp,
              "RuntimeSaveService increments new_endings_recorded_ only when ending id was "
              "not already in achieved_ending_ids; EventRouter adopt_save_service resets "
              "runtime_save_ and bind_runtime_services re-binds it")

    # T28 UI residual inventory (kept as standalone UI overlay model).
    residual = {
        "src/ui/screens/screen_manager.cpp": screen_mgr,
        "src/ui/screens/ui_bindings.cpp": ui_bind,
        "src/ui/tests/test_ui_flow_runtime.cpp": (root / "src/ui/tests/test_ui_flow_runtime.cpp").read_text(encoding="utf-8"),
        "src/ui/tests/test_ui_screens.cpp": (root / "src/ui/tests/test_ui_screens.cpp").read_text(encoding="utf-8"),
        "tests/ui/test_p18_agent49_audit.py": (root / "tests/ui/test_p18_agent49_audit.py").read_text(encoding="utf-8"),
        "tools/ui/build_p18_flow_bindings.py": (root / "tools/ui/build_p18_flow_bindings.py").read_text(encoding="utf-8"),
        "docs/architecture/ui_screens.md": (root / "docs/architecture/ui_screens.md").read_text(encoding="utf-8"),
        "docs/ui/recovered_ui_flow.md": (root / "docs/ui/recovered_ui_flow.md").read_text(encoding="utf-8"),
        "analysis/ui/inputs/r13_registry.json": (root / "analysis/ui/inputs/r13_registry.json").read_text(encoding="utf-8"),
        "analysis/ui/recovered_ui_flow.json": (root / "analysis/ui/recovered_ui_flow.json").read_text(encoding="utf-8"),
    }
    missing = [f for f, t in residual.items() if "ending_kari_finished" not in t]
    sm_lines = [i + 1 for i, line in enumerate(screen_mgr.splitlines())
                if "ending_kari_finished" in line]
    audit.add("F.ui.t28_residual_inventory",
              not missing
              and 'enter_internal("game_over", false, "ending_kari_finished")' in screen_mgr
              and 'enter_internal("game_over", true, "ending_kari_finished")' in screen_mgr
              and '{"evidence", "T28"}' in screen_mgr,
              "T28 UI overlay residual still present in %d/%d inventoried files "
              "(screen_manager.cpp lines %s: ending_kari_finished -> game_over, evidence=T28); "
              "missing=%s" % (len(residual) - len(missing), len(residual), sm_lines, missing))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--paks-dir", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks")
    ap.add_argument("--skip-container-hash", action="store_true")
    ap.add_argument("--fresh-ui-dir", action="append", default=[])
    ap.add_argument("--fresh-lift", default=None)
    ap.add_argument("--fresh-event-dump", default=None)
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--out-txt", default=None)
    args = ap.parse_args()

    root = Path(args.repo_root).resolve()
    audit = Audit()
    audit.facts["repo_root"] = str(root)
    try:
        p15 = json.loads((root / "analysis/gameplay/p15_agent34_ending_closure.json").read_text(encoding="utf-8"))
        bundle = json.loads((root / "analysis/gameplay/story_bundle.json").read_text(encoding="utf-8"))
        extraction = json.loads((root / "analysis/extraction/summary.json").read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover
        print("FATAL: cannot load committed analysis inputs: %s" % exc, file=sys.stderr)
        return 2

    audit_exe(audit, Path(args.exe), p15)
    audit_containers(audit, Path(args.paks_dir), extraction, args.skip_container_hash)
    audit_original_data(audit, p15, bundle, root,
                        Path(args.fresh_event_dump) if args.fresh_event_dump else None)
    audit_ui_data(audit, root, args.fresh_ui_dir,
                  Path(args.fresh_lift) if args.fresh_lift else None)
    audit_repo(audit, root)

    total = len(audit.checks)
    passed = audit.passed()
    failed = audit.failed()
    summary = {
        "schema": "dgps4.fix12d.agent32_original_evidence_audit/1",
        "total": total,
        "passed": passed,
        "failed": len(failed),
        "skipped": len(audit.skipped),
        "result": "PASS" if not failed else "FAIL",
        "facts": audit.facts,
        "checks": audit.checks,
        "skipped_checks": audit.skipped,
    }
    lines = []
    for c in audit.checks:
        lines.append("[%s] %s: %s" % ("PASS" if c["ok"] else "FAIL", c["id"], c["detail"]))
    for s in audit.skipped:
        lines.append("[SKIP] %s: %s" % (s["id"], s["reason"]))
    lines.append("")
    lines.append("checks: %d/%d passed, %d failed, %d skipped (skipped checks are optional fresh-dump cross-checks)" % (
        passed, total, len(failed), len(audit.skipped)))
    lines.append("RESULT: %s" % summary["result"])
    text = "\n".join(lines) + "\n"

    if args.out_json:
        p = Path(args.out_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.out_txt:
        p = Path(args.out_txt)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(text, end="")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
