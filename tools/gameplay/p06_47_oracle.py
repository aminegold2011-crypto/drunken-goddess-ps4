#!/usr/bin/env python3
"""p06 / agent-47 deterministic recovered-rule oracle and evidence validator.

This module is the host-testable companion to:
  * tools/rev/p06_47_probe.py          (raw shipping-exe byte verifier)
  * analysis/rev/p06_47_bytefacts.json (emitted exe bytefacts)

It does NOT execute the game and does NOT replace console/runtime evidence.
It encodes the recovered rules as small deterministic state machines and
validates the committed asset extracts that pin the rules:

  U14  DemoBuild() is constant false; CS_EVENT_060_00 is unreachable; target
       asset missing; CS_EVENT_060_01 exists; T_SRS_G_NoGradient is present
       in the iostore package index and texture inventory.
  U19  GrantOnFamDefeatedBy native chain semantics (NotifyFamDefeatedBySkillItem
       -> source map scan -> GrantKeyItem) plus full data chain
       DA_KeyItem_GoddessFragment -> DA_SkillItemV2_0009 (item_id 9).
  U21  CS_Search_BarDrinkTalk 12-case switch tree, condition evaluation,
       per-case dialogue pools (356 dialogue refs, 200 unique keys) and
       15-language BarTalk localization coverage.
  U01/U06/U09/U20  deterministic vectors for the confirmed search/collection
       rules recovered in the p41 dossier.

Every rule below carries its source; only U14/U19/U21/U06-data are
independently re-derived here from committed repo evidence.  Native RNG
selection amongst Weight candidates is not specified by this oracle (vectors
take an explicit candidate index).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]

SCHEMA = "ps4.dgps4.p06_47_oracle.v1"
TOOL = "p06_47_oracle"
VERSION = "1.0.0"

EVIDENCE_SHA256 = {
    "analysis/gameplay/extracted/data/key_items.json": "21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e",
    "analysis/gameplay/skill_items.json": "3310defb806711a41c2c00b29e1be4148f40315bbdf38770f02e006c54199dbe",
    "analysis/gameplay/event_scripts_decoded.json": "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c",
    "analysis/gameplay/extracted/text/DA_LocalizeTextData_BarTalk.json": "73c19b6b63e549d44ec86c9e7e4f4c8c97c6899fe0832f0c9d8399afb6c0e721",
    "analysis/textures/texture_inventory.json": "d376d1bb8f38792b5fec6933f4f89c56e4b161cb8de81312df60a3087d746f1f",
    "analysis/gameplay/search_mode.json": "c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6",
    "analysis/iostore/packages.jsonl": "1e40feb537a887c91263763f2f5f4f7043ff527c775c52416dba523513299b18",
    "analysis/extraction/manifest.part-001.jsonl": "9803edada90463a2082f7dd680e6366155a44605335a093be009adf2ed51f2d1",
}

KEY_ITEM_DATA = "analysis/gameplay/extracted/data/key_items.json"
SKILL_ITEMS_DATA = "analysis/gameplay/skill_items.json"
EVENT_SCRIPTS = "analysis/gameplay/event_scripts_decoded.json"
BAR_TALK_LOC = "analysis/gameplay/extracted/text/DA_LocalizeTextData_BarTalk.json"
TEXTURE_INVENTORY = "analysis/textures/texture_inventory.json"
SEARCH_MODE = "analysis/gameplay/search_mode.json"
IOSTORE_PACKAGES = "analysis/iostore/packages.jsonl"
EXTRACTION_MANIFEST = "analysis/extraction/manifest.part-001.jsonl"
BYTEFACTS = "analysis/rev/p06_47_bytefacts.json"

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEMO_BUILD_STUB_BYTES = "32c0c3cc"
DEMO_BUILD_STUB_DISASM = "xor al, al; ret; int3"
NO_GRADIENT_ASSET = "/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient"
NO_GRADIENT_PNG_SHA256 = "11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e"
GODDESS_SKILL_TARGET = "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0009"
GODDESS_SKILL_PAYLOAD_SHA256 = "56d5e14157e920ce385b7f7619b3f4f1bf5414a2369a80f9e16ab1143d6d9705"
SPECIAL_KEY_FNAMES = frozenset({"KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT"})


class OracleError(AssertionError):
    pass


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise OracleError(msg)


def sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


class Evidence:
    """Read-only access to committed repo evidence with pinned hashes."""

    def __init__(self, root: Optional[Path | str] = None):
        self.root = Path(root) if root is not None else REPO_ROOT
        self._json: dict[str, Any] = {}
        self._lines: dict[str, list[str]] = {}

    def path(self, rel: str) -> Path:
        return self.root / rel

    def bytes(self, rel: str) -> bytes:
        return self.path(rel).read_bytes()

    def sha256(self, rel: str) -> str:
        return sha256_bytes(self.bytes(rel))

    def json(self, rel: str) -> Any:
        if rel not in self._json:
            self._json[rel] = json.loads(self.path(rel).read_text(encoding="utf-8"))
        return self._json[rel]

    def lines(self, rel: str) -> list[str]:
        if rel not in self._lines:
            self._lines[rel] = self.path(rel).read_text(encoding="utf-8").splitlines()
        return self._lines[rel]


def verify_evidence_pins(ev: Evidence) -> dict[str, dict[str, Any]]:
    out = {}
    for rel, expected in EVIDENCE_SHA256.items():
        actual = ev.sha256(rel)
        require(actual == expected, "evidence pin mismatch for %s: expected %s actual %s" % (rel, expected, actual))
        out[rel] = {"sha256": actual, "bytes": len(ev.bytes(rel))}
    return out


# ---------------------------------------------------------------------------
# U14: DemoBuild false stub + missing-event / texture asset evidence
# ---------------------------------------------------------------------------


def demo_build() -> bool:
    """Shipping stub 0x144480680 bytes 32 c0 c3 cc => xor al, al; ret -> false."""
    return False


def u14_stool_branch_reachable(has_key_gold: bool) -> bool:
    """Case 0 condition: DemoBuild() AND HasKey(KEY_GOLD)."""
    return demo_build() and has_key_gold


def _asset_by_base(decoded: dict[str, Any], base: str) -> dict[str, Any]:
    for asset in decoded["assets"]:
        if asset["asset_path"].rsplit("/", 1)[-1] == base:
            return asset
    raise OracleError("decoded event script asset not found: %s" % base)


def _exports_by_index(asset: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {int(e["export_index"]): e for e in asset["exports"]}


def _ref_index(ref: dict[str, Any]) -> int:
    # Decoded reference arrays use 1-based package_index; export indices are 0-based.
    return int(ref["package_index"]) - 1


def _props(export: dict[str, Any]) -> dict[str, Any]:
    return {p["name"]: p["value"] for p in export.get("properties", [])}


def _script_base_from_runscript(export: dict[str, Any]) -> Optional[str]:
    props = _props(export)
    script = props.get("Script")
    if not isinstance(script, dict):
        return None
    try:
        path = script["instanced_struct"]["properties"]["Path"]
    except (KeyError, TypeError):
        return None
    if not isinstance(path, str):
        return None
    return path.rsplit(".", 1)[0].rsplit("/", 1)[-1]


def validate_u14_data(ev: Evidence) -> dict[str, Any]:
    decoded = ev.json(EVENT_SCRIPTS)
    by_asset = {a["asset_path"].rsplit("/", 1)[-1]: a for a in decoded["assets"]}

    confirm = by_asset["CS_Serach_ConfirmFinishSearch"]
    ex = _exports_by_index(confirm)
    root = ex[int(confirm["root_export_index"])]
    require(root["class_name"] == "CBS_ScriptAsset", "confirm root is not CBS_ScriptAsset")
    root_cmds = [_ref_index(x) for x in _props(root).get("Commands", [])]
    require(43 in root_cmds, "confirm root missing If export 43")

    ifx = ex[43]
    prove_if_class = ifx["class_name"] == "CBS_Command_If"
    require(prove_if_class, "export 43 is not CBS_Command_If")
    if_props = _props(ifx)
    if_conds = [_ref_index(x) for x in if_props.get("Conditions", [])]
    require(if_conds == [11], "confirm If conditions changed: %r" % if_conds)
    require(ex[11]["class_name"] == "BCS_ChobiCondition_FamInRoom", "If condition is not FamInRoom")
    then_cmds = [_ref_index(x) for x in if_props.get("ThenCommands", [])]
    require(then_cmds == [8], "If then branch changed: %r" % then_cmds)
    stool = ex[8]
    require(stool["class_name"] == "BCS_ChobiCommand_ShowBlackBelt", "then command is not ShowBlackBelt")
    stool_text = _props(stool)["Text"]["key"]
    require(stool_text == "SYS_BAR_FAMROOM_STOOL", "stool text key mismatch: %s" % stool_text)

    else_cmds = [_ref_index(x) for x in if_props.get("ElseCommands", [])]
    require(49 in else_cmds, "If else branch missing Switch export 49")
    switch = ex[49]
    require(switch["class_name"] == "CBS_Command_Switch", "export 49 is not Switch")
    case_refs = _props(switch)["Cases"]
    case_indices = [_ref_index(x) for x in case_refs]
    require(
        case_indices == [20, 21, 22, 23, 24],
        "ConfirmFinishSearch switch cases changed: %r" % case_indices,
    )

    case0 = ex[20]
    case0_props = _props(case0)
    cond_classes = [ex[_ref_index(c)]["class_name"] for c in case0_props.get("Conditions", [])]
    require(
        cond_classes
        == ["BCS_ChobiCondition_DemoBuild", "BCS_ChobiCondition_HasKey"],
        "case 0 conditions changed: %r" % cond_classes,
    )
    has_key_props = _props(ex[_ref_index(case0_props["Conditions"][1])])
    require(has_key_props.get("KeyItemID") == "KEY_GOLD", "case 0 HasKey is not KEY_GOLD")
    case0_runscripts = []
    for ref in case0_props.get("Commands", []):
        cmd = ex[_ref_index(ref)]
        if cmd["class_name"] == "CBS_Command_RunScript":
            case0_runscripts.append(_script_base_from_runscript(cmd))
    require(case0_runscripts == ["CS_EVENT_060_00"], "case 0 RunScript changed: %r" % case0_runscripts)

    runscript_refs: dict[str, int] = {}
    for asset in decoded["assets"]:
        for export in asset["exports"]:
            if export["class_name"] == "CBS_Command_RunScript":
                base = _script_base_from_runscript(export)
                if base:
                    runscript_refs[base] = runscript_refs.get(base, 0) + 1
    missing_runscript_targets = sorted(k for k in runscript_refs if k not in by_asset)

    require("CS_EVENT_060_00" not in by_asset, "CS_EVENT_060_00 unexpectedly present")
    require(
        missing_runscript_targets == ["CS_EVENT_060_00"],
        "missing RunScript targets changed: %r" % missing_runscript_targets,
    )
    require("CS_EVENT_060_01" in by_asset, "CS_EVENT_060_01 missing")
    require("CS_EVENT_070_00" in by_asset, "CS_EVENT_070_00 missing")
    ev070 = _exports_by_index(by_asset["CS_EVENT_070_00"])
    ev070_targets = [
        _script_base_from_runscript(e)
        for e in ev070.values()
        if e["class_name"] == "CBS_Command_RunScript"
    ]
    require(
        "CS_EVENT_060_01" in ev070_targets and "CS_Search_BarDrink" in ev070_targets,
        "CS_EVENT_070_00 run targets changed: %r" % ev070_targets,
    )

    # Texture evidence: present in iostore package index + extracted inventory,
    # even though search_mode.json's reference check listed it as missing.
    pkg_hits = [ln for ln in ev.lines(IOSTORE_PACKAGES) if NO_GRADIENT_ASSET in ln]
    require(len(pkg_hits) == 1, "expected one iostore package entry for T_SRS_G_NoGradient, got %d" % len(pkg_hits))
    pkg = json.loads(pkg_hits[0])
    require(pkg.get("package_path") == NO_GRADIENT_ASSET, "iostore package_path mismatch")
    require(pkg.get("package_type") == "uasset", "iostore package_type mismatch")
    chunk_types = [c.get("type") for c in pkg.get("chunks", [])]
    require("ExportBundleData" in chunk_types and "BulkData" in chunk_types, "iostore chunk types changed")

    # CS_EVENT_060_00 is absent from both the iostore package index and the
    # extraction manifest; CS_EVENT_060_01 is present in both.
    pkg_lines = ev.lines(IOSTORE_PACKAGES)
    require(not any("CS_EVENT_060_00" in ln for ln in pkg_lines), "CS_EVENT_060_00 unexpectedly in iostore index")
    event060_01_pkg = [
        json.loads(ln)
        for ln in pkg_lines
        if "/EVENT_060/CS_EVENT_060_01" in ln
    ]
    require(
        len(event060_01_pkg) == 1
        and event060_01_pkg[0].get("chunks", [{}])[0].get("type") == "ExportBundleData",
        "CS_EVENT_060_01 iostore entry changed",
    )

    manifest_entries = [json.loads(ln) for ln in ev.lines(EXTRACTION_MANIFEST)]
    manifest_by_path = {e.get("path"): e for e in manifest_entries}
    manifest_paths = list(manifest_by_path)
    require(not any("CS_EVENT_060_00" in p for p in manifest_paths), "CS_EVENT_060_00 unexpectedly in extraction manifest")
    ev060_01_manifest = manifest_by_path.get(
        "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01.uasset"
    )
    require(
        ev060_01_manifest is not None and ev060_01_manifest.get("size") == 5900,
        "CS_EVENT_060_01 extraction manifest entry changed",
    )
    ng_uasset = manifest_by_path.get(
        "PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient.uasset"
    )
    ng_ubulk = manifest_by_path.get(
        "PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient.ubulk"
    )
    require(
        ng_uasset is not None
        and ng_uasset.get("size") == 1490
        and ng_uasset.get("sha256") == "6941dab1e6bea17940c1d95e6aa17bd7ce5e6ca612519d583a15a49057728bc0",
        "T_SRS_G_NoGradient.uasset manifest entry changed",
    )
    require(
        ng_ubulk is not None
        and ng_ubulk.get("size") == 3584
        and ng_ubulk.get("sha256") == "92feb2e31d43ffb2ce5935a4a58559c35aa422cf7e6f829ddaa5aef1a69190c9",
        "T_SRS_G_NoGradient.ubulk manifest entry changed",
    )

    inv = ev.json(TEXTURE_INVENTORY)
    tex = [t for t in inv["textures"] if t.get("asset_path") == NO_GRADIENT_ASSET]
    require(len(tex) == 1, "expected one texture_inventory entry for T_SRS_G_NoGradient")
    tex = tex[0]
    require(tex.get("status") == "extracted", "T_SRS_G_NoGradient is not extracted in inventory")
    require(tex.get("width") == 512 and tex.get("height") == 1, "T_SRS_G_NoGradient dimensions changed")
    require(tex.get("container_format") == "PF_B8G8R8A8", "T_SRS_G_NoGradient format changed")
    require(tex.get("sha256") == NO_GRADIENT_PNG_SHA256, "T_SRS_G_NoGradient PNG sha256 changed")
    require(tex.get("converted_bytes") == 99, "T_SRS_G_NoGradient PNG byte size changed")

    search_mode = ev.json(SEARCH_MODE)
    material_refs = {}
    for mat in search_mode.get("materials_and_postprocess", []):
        name = mat.get("primary_export")
        params = mat.get("properties", {}).get("TextureParameterValues", [])
        hits = [p for p in params if NO_GRADIENT_ASSET in str(p.get("ParameterValue", ""))]
        if hits:
            material_refs[name] = {"texture_parameters": len(params), "no_gradient_refs": len(hits)}
    require(
        material_refs == {"MI_PP_SRSOutline_Search": {"texture_parameters": 14, "no_gradient_refs": 14}},
        "unexpected material refs to T_SRS_G_NoGradient: %r" % material_refs,
    )
    missing_packages = search_mode.get("asset_reference_check", {}).get("missing_packages", [])
    search_mode_flags_no_gradient_missing = any(
        m.get("package") == NO_GRADIENT_ASSET for m in missing_packages
    )
    require(search_mode_flags_no_gradient_missing, "expected stale search_mode missing flag for NoGradient")

    # Native stub cross-check from the committed raw-PE bytefacts.
    bf = ev.json(BYTEFACTS)
    stub = bf["u14_demobuild"]["demo_build_stub"]
    require(stub["bytes_hex"] == DEMO_BUILD_STUB_BYTES, "bytefacts DemoBuild stub bytes mismatch")
    require(stub["disasm_correct"] == DEMO_BUILD_STUB_DISASM, "bytefacts DemoBuild disasm mismatch")
    require(bf["exe"]["sha256"] == EXE_SHA256, "bytefacts exe sha256 mismatch")
    require(bf["u14_demobuild"]["cond_DemoBuild_wrapper"]["is_jmp_thunk_to_stub"] is True, "cond_DemoBuild wrapper check failed")
    require(bf["u14_demobuild"]["cmd_ApproveLevelAdvance"]["always_returns_false"] is True, "ApproveLevelAdvance check failed")
    chain = bf["u14_demobuild"]["cond_AdvanceConditionMetOnWin_chain"]
    require(chain["direct_demo_build_call"] is False, "AdvanceCondition direct stub claim changed")
    require(chain["prereq_demo_build_call_sites"] == [0x144E2E8E3], "AdvancePrereq stub call site changed")

    return {
        "confirm_root_export": int(confirm["root_export_index"]),
        "confirm_if_export": 43,
        "confirm_switch_export": 49,
        "confirm_case_exports": case_indices,
        "stool_text_key": stool_text,
        "case0_conditions": cond_classes,
        "case0_target": case0_runscripts[0],
        "case0_effective_condition": "DemoBuild()==False AND HasKey(KEY_GOLD) => unreachable",
        "case0_reachable": u14_stool_branch_reachable(True),
        "missing_runscript_targets": missing_runscript_targets,
        "cs_event_060_00_present": False,
        "cs_event_060_00_iostore_present": False,
        "cs_event_060_01_present": True,
        "cs_event_060_01_manifest_size": ev060_01_manifest["size"],
        "cs_event_070_00_run_targets": ev070_targets,
        "no_gradient": {
            "iostore_package_present": True,
            "extraction_manifest_uasset": {"size": ng_uasset["size"], "sha256": ng_uasset["sha256"]},
            "extraction_manifest_ubulk": {"size": ng_ubulk["size"], "sha256": ng_ubulk["sha256"]},
            "texture_inventory_status": tex["status"],
            "width": tex["width"],
            "height": tex["height"],
            "container_format": tex["container_format"],
            "converted_bytes": tex["converted_bytes"],
            "sha256": tex["sha256"],
            "material_refs": material_refs,
            "search_mode_missing_flag": True,
            "search_mode_missing_flag_is_stale": True,
        },
        "native_bytefacts_crosscheck": {
            "exe_sha256": EXE_SHA256,
            "stub_bytes": DEMO_BUILD_STUB_BYTES,
            "stub_disasm": DEMO_BUILD_STUB_DISASM,
            "u19_checks": bf["u19_native"]["summary"],
            "u14_stub_wrapper_direct": True,
        },
    }


# ---------------------------------------------------------------------------
# U19: GrantOnFamDefeatedBy native state machine + data chain
# ---------------------------------------------------------------------------


@dataclass
class SkillItemAsset:
    name: str
    item_id: int
    is_skill_item_data_asset: bool = True


@dataclass
class CallbackEntry:
    field8_nonzero: bool = True
    resolved_obj: Optional[str] = None


@dataclass
class KeyItemAsset:
    key: str
    grant_on_fam_defeated_by: Optional[SkillItemAsset] = None
    soft_ptr_field80_nonzero: bool = True
    callbacks: list[CallbackEntry] = field(default_factory=list)


@dataclass
class SourceMapEntry:
    key: str
    obj: Optional[KeyItemAsset] = None


@dataclass
class PlayerProgress:
    challenge_mode: bool = False


INVALID_SKILL_ITEM = None


class SoulSubsystemModel:
    """Deterministic model of the U19 native chain (0x144e2f190 / 0x144e2e240).

    The model mirrors the recovered branch structure:
      * 0x144e2f190 NotifyFamDefeatedBySkillItem impl
      * 0x144e2df90 resolver (TSoftObjectPtr + BCS_SkillItemDataAsset class check)
      * 0x144e29da0 RefreshSourceMap
      * 0x144e2cfd0 FindKeyItemDef
      * 0x144e2e240 GrantKeyItem
    """

    def __init__(
        self,
        entries: Iterable[SourceMapEntry] = (),
        demo_build: bool = False,
        progress: Optional[PlayerProgress] = PlayerProgress(),
        special_notify_helper: bool = False,
        map_refreshed: bool = False,
        map_cached_demo_build: bool = False,
    ):
        self.entries: list[SourceMapEntry] = list(entries)
        self.demo_build = bool(demo_build)
        self.progress = progress
        self.special_notify_helper = bool(special_notify_helper)
        self.map_refreshed = bool(map_refreshed)
        self.map_cached_demo_build = bool(map_cached_demo_build)
        self.current_keys: list[str] = []
        self.ever_keys: list[str] = []
        self.refresh_count = 0
        self.grant_calls: list[str] = []
        self.broadcasts: list[str] = []
        self.special_notifications: list[tuple[str, int]] = []
        self.callbacks_invoked: list[tuple[PlayerProgress, str]] = []

    def refresh_source_map(self) -> None:
        self.refresh_count += 1
        self.map_refreshed = True
        self.map_cached_demo_build = self.demo_build

    def _refresh_if_stale(self) -> None:
        if (not self.map_refreshed) or (self.map_cached_demo_build != self.demo_build):
            self.refresh_source_map()

    def find_key_item_def(self, key: str) -> Optional[KeyItemAsset]:
        self._refresh_if_stale()
        for entry in self.entries:
            if entry.key == key:
                return entry.obj
        return None

    def resolver(self, obj: KeyItemAsset) -> Optional[SkillItemAsset]:
        # 0x144df29e0 returns null unless the TSoftObjectPtr resolves to a
        # BCS_SkillItemDataAsset instance.
        target = obj.grant_on_fam_defeated_by
        if target is None or not target.is_skill_item_data_asset:
            return None
        return target

    def grant_key_item(self, key: str) -> bool:
        self.grant_calls.append(key)
        # Progress gate is skipped only when progress is null.
        if self.progress is not None and self.progress.challenge_mode:
            return False
        kdef = self.find_key_item_def(key)
        if kdef is None:
            return False
        if self.special_notify_helper and key in SPECIAL_KEY_FNAMES:
            self.special_notifications.append((key, 1))
        new_current = key not in self.current_keys
        if new_current:
            self.current_keys.append(key)
        new_ever = key not in self.ever_keys
        if new_ever:
            self.ever_keys.append(key)
        # Re-read progress and invoke per-definition callbacks.
        progress = self.progress
        if progress is not None:
            for cb in kdef.callbacks:
                if not cb.field8_nonzero:
                    continue
                if cb.resolved_obj is None:
                    continue
                self.callbacks_invoked.append((progress, cb.resolved_obj))
        # Broadcast unless the key was already in BOTH arrays.
        if new_current or new_ever:
            self.broadcasts.append(key)
        return True

    def notify_fam_defeated_by_skill_item(self, item: Optional[SkillItemAsset]) -> bool:
        if item is None or item.item_id == 0:
            return False
        self._refresh_if_stale()
        collected: list[str] = []
        for entry in self.entries:
            obj = entry.obj
            if obj is None:
                continue
            if not obj.soft_ptr_field80_nonzero:
                continue
            resolved = self.resolver(obj)
            if resolved is None:
                continue
            if resolved.item_id != item.item_id:
                continue
            collected.append(entry.key)
        result = False
        for key in collected:
            # Native OR-accumulates every GrantKeyItem result (no short-circuit).
            grant = self.grant_key_item(key)
            result = grant or result
        return result


def validate_u19_data(ev: Evidence) -> dict[str, Any]:
    key_doc = ev.json(KEY_ITEM_DATA)
    require(key_doc.get("category") == "key_items", "key_items category mismatch")
    require(key_doc.get("assetCount") == 3 and len(key_doc.get("assets", [])) == 3, "key_items count changed")
    by_key: dict[str, dict[str, Any]] = {}
    for asset in key_doc["assets"]:
        props = asset.get("properties", {})
        key = props.get("KeyItemID")
        require(isinstance(key, str), "key item missing KeyItemID: %r" % asset)
        by_key[key] = asset
    require(set(by_key) == SPECIAL_KEY_FNAMES, "key item IDs changed: %r" % sorted(by_key))

    goddess_props = by_key["KEY_GODDESS_FRAGMENT"]["properties"]
    gold_props = by_key["KEY_GOLD"]["properties"]
    silver_props = by_key["KEY_SILVER"]["properties"]
    grant = goddess_props.get("GrantOnFamDefeatedBy", {})
    require(grant.get("asset") == GODDESS_SKILL_TARGET, "GoddessFragment GrantOnFamDefeatedBy changed: %r" % grant)
    require("GrantOnFamDefeatedBy" not in gold_props, "KEY_GOLD unexpectedly has GrantOnFamDefeatedBy")
    require("GrantOnFamDefeatedBy" not in silver_props, "KEY_SILVER unexpectedly has GrantOnFamDefeatedBy")
    goddess_unlock = [x.get("asset") for x in goddess_props.get("UnlockDrinksOnFirstGrant", [])]
    require(goddess_unlock == ["/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0120"], "GoddessFragment unlock drinks changed")
    require(goddess_props.get("DisplaySpotID") == "EBCS_SearchModeInteractPointID::SpecialPoint00", "GoddessFragment spot changed")
    require(gold_props.get("DisplaySpotID") == "EBCS_SearchModeInteractPointID::KeyItemSpot01", "Gold spot changed")
    require(silver_props.get("DisplaySpotID") == "EBCS_SearchModeInteractPointID::KeyItemSpot00", "Silver spot changed")

    skill_doc = ev.json(SKILL_ITEMS_DATA)
    v2 = skill_doc.get("skill_items_v2", [])
    matches = [x for x in v2 if x.get("asset") == "DA_SkillItemV2_0009"]
    require(len(matches) == 1, "expected one skill_items_v2 DA_SkillItemV2_0009")
    sk = matches[0]
    require(sk.get("class") == "BCS_SkillItemDataAsset", "DA_SkillItemV2_0009 class mismatch")
    require(sk.get("item_id") == 9, "DA_SkillItemV2_0009 item_id mismatch")
    require(sk.get("category") == "active_skill", "DA_SkillItemV2_0009 category mismatch")
    require(sk.get("skill_types") == ["ActiveSkill"], "DA_SkillItemV2_0009 skill_types mismatch")
    require(sk.get("name") == {"en": "Pukey Kiss", "ja": "ピューキーキス"}, "DA_SkillItemV2_0009 name mismatch")
    require(sk.get("skill_script_assets") == ["CS_Battle_Trick_PukeyKiss_AfterCheer"], "DA_SkillItemV2_0009 script mismatch")
    require(
        sk.get("effect_blueprint_names")
        == ["BP_SkillEffect_ClearCards_C", "BP_SkillEffect_GiveDeltaAlcohol_C"],
        "DA_SkillItemV2_0009 effects mismatch",
    )
    require(sk.get("payload_size") == 384, "DA_SkillItemV2_0009 payload_size mismatch")
    require(sk.get("payload_sha256") == GODDESS_SKILL_PAYLOAD_SHA256, "DA_SkillItemV2_0009 payload sha256 mismatch")
    payload_bytes = bytes.fromhex(sk.get("payload_hex", ""))
    require(len(payload_bytes) == 384, "DA_SkillItemV2_0009 payload hex length mismatch")
    require(sha256_bytes(payload_bytes) == GODDESS_SKILL_PAYLOAD_SHA256, "payload_hex sha256 recomputation failed")
    require(payload_bytes[7] == 9, "payload item_id byte 7 is not 9")
    require(payload_bytes[:8].hex() == "010a050404030109", "payload prefix changed")

    fam_0009 = [x for x in skill_doc.get("fam_skill_items", []) if x.get("asset") == "DA_FamSkillItem_0009"]
    require(len(fam_0009) == 1 and fam_0009[0].get("name", {}).get("en") == "Brain Fog", "FamSkill 0009 identity changed")

    # Parse PT_00TRK names and ensure this is a normal v2 skill, not a FamSkill.
    return {
        "key_items": {
            "count": 3,
            "ids": sorted(by_key),
            "goddess_grant_on_fam_defeated_by": GODDESS_SKILL_TARGET,
            "goddess_unlock_drinks": goddess_unlock,
            "goddess_display_spot": goddess_props["DisplaySpotID"],
        },
        "skill_target": {
            "asset": sk["asset"],
            "item_id": sk["item_id"],
            "category": sk["category"],
            "name": sk["name"],
            "script": sk["skill_script_assets"][0],
            "effects": sk["effect_blueprint_names"],
            "payload_size": sk["payload_size"],
            "payload_sha256": sk["payload_sha256"],
            "payload_byte7_item_id": payload_bytes[7],
            "not_fam_skill_0009": fam_0009[0]["name"]["en"],
        },
        "chain": "KEY_GODDESS_FRAGMENT --GrantOnFamDefeatedBy--> DA_SkillItemV2_0009 (item_id 9, Pukey Kiss)",
    }


# ---------------------------------------------------------------------------
# U21: BarDrinkTalk switch rules + localization coverage
# ---------------------------------------------------------------------------


def _strip_enum(value: Any) -> str:
    if isinstance(value, str) and "::" in value:
        return value.rsplit("::", 1)[-1]
    return str(value)


def parse_condition(export: dict[str, Any]) -> dict[str, Any]:
    cls = export["class_name"]
    require(cls.startswith("BCS_ChobiCondition_"), "not a chobi condition: %s" % cls)
    props = dict(_props(export))
    negate = bool(props.pop("bNegate", False))
    return {
        "class": cls[len("BCS_ChobiCondition_") :],
        "props": props,
        "negate": negate,
        "export_index": int(export["export_index"]),
    }


def compare_op(op: Any, lhs: float, rhs: float) -> bool:
    op_name = _strip_enum(op or "Equal")
    table = {
        "Equal": lambda a, b: a == b,
        "NotEqual": lambda a, b: a != b,
        "Greater": lambda a, b: a > b,
        "GreaterOrEqual": lambda a, b: a >= b,
        "Less": lambda a, b: a < b,
        "LessOrEqual": lambda a, b: a <= b,
    }
    require(op_name in table, "unsupported compare op: %r" % op)
    return table[op_name](lhs, rhs)


def eval_condition(cond: dict[str, Any], state: dict[str, Any]) -> bool:
    cls = cond["class"]
    p = cond["props"]
    if cls == "ChallengeMode":
        val = bool(state.get("challenge_mode", False))
    elif cls == "DemoBuild":
        val = demo_build()
    elif cls == "FamInRoom":
        val = bool(state.get("fam_in_room", False))
    elif cls == "HasKey":
        val = p["KeyItemID"] in set(state.get("keys", ()))
    elif cls == "EverAcquiredKey":
        val = p["KeyItemID"] in set(state.get("ever_keys", ()))
    elif cls == "TipAcquired":
        val = p["ID"] in set(state.get("tips", ()))
    elif cls == "FamTableLevel":
        val = compare_op(p.get("Op"), int(state.get("fam_table_level", 0)), int(p.get("Value", 0)))
    elif cls == "GameLevel":
        # Omitted Value defaults to 1 (agent-45 decoded condition text; class CDO default).
        expected = int(p.get("Value", 1))
        val = compare_op(p.get("Op"), int(state.get("game_level", 0)), expected)
    else:
        raise OracleError("unsupported condition class: %s" % cls)
    return (not val) if cond["negate"] else val


def eval_case_conditions(conditions: list[dict[str, Any]], state: dict[str, Any]) -> bool:
    return all(eval_condition(c, state) for c in conditions)


U21_EXPECTED_CASE_EXPORTS = [858, 859, 862, 863, 864, 865, 866, 867, 868, 869, 860, 861]
U21_EXPECTED_CANDIDATE_COUNTS = [13, 12, 27, 26, 19, 15, 14, 14, 13, 13, 12, 0]
U21_EXPECTED_DIALOGUE_REFS = [26, 24, 54, 52, 38, 30, 28, 28, 26, 26, 24, 0]
U21_EXPECTED_RANDOM_EXPORTS = [879, 880, 882, 883, 884, 885, 886, 887, 888, 889, 881, None]
U21_BAR_TALK_TOP_LEVEL_CATEGORY = "BCS_ChobiCommand_Dialogue"
U21_DIALOGUE_TEXT_CLASS = "CBS_Command_DialogueText"


class BarDrinkTalkOracle:
    """Parsed CS_Search_BarDrinkTalk switch tree (asset-side only)."""

    def __init__(self, ev: Evidence):
        self.ev = ev
        decoded = ev.json(EVENT_SCRIPTS)
        asset = _asset_by_base(decoded, "CS_Search_BarDrinkTalk")
        self.asset = asset
        self.exports = _exports_by_index(asset)
        self.root_export = int(asset["root_export_index"])
        switches = [e for e in asset["exports"] if e["class_name"] == "CBS_Command_Switch"]
        require(len(switches) == 1, "expected one switch in CS_Search_BarDrinkTalk")
        self.switch_export = int(switches[0]["export_index"])
        self.cases: list[dict[str, Any]] = []
        self._parse()

    def _dialogue_text_keys(self, export: dict[str, Any]) -> list[str]:
        props = _props(export)
        text = props.get("Text")
        keys: list[str] = []
        if isinstance(text, dict) and "key" in text:
            keys.append(text["key"])
        return keys

    def _parse(self) -> None:
        sw = self.exports[self.switch_export]
        case_refs = _props(sw).get("Cases", [])
        for order, ref in enumerate(case_refs):
            case_idx = _ref_index(ref)
            case = self.exports[case_idx]
            require(case["class_name"] == "CBS_Command_Case", "case %d class mismatch" % order)
            cp = _props(case)
            conds = [parse_condition(self.exports[_ref_index(r)]) for r in cp.get("Conditions", [])]
            random_exports: list[int] = []
            candidates: list[dict[str, Any]] = []
            extra_commands: list[dict[str, Any]] = []
            direct_dialogue_keys: list[str] = []
            for cref in cp.get("Commands", []):
                ci = _ref_index(cref)
                cmd = self.exports[ci]
                if cmd["class_name"] == "CBS_Command_Random":
                    random_exports.append(ci)
                    for wref in _props(cmd).get("Candidates", []):
                        wi = _ref_index(wref)
                        weight = self.exports[wi]
                        require(weight["class_name"] == "CBS_Command_Weight", "random candidate is not Weight")
                        w_cmds = []
                        dkeys: list[str] = []
                        for cc in _props(weight).get("Commands", []):
                            cci = _ref_index(cc)
                            child = self.exports[cci]
                            w_cmds.append(child["class_name"])
                            if child["class_name"] == U21_BAR_TALK_TOP_LEVEL_CATEGORY:
                                dkeys.extend(self._dialogue_text_keys(child))
                        candidates.append({"weight_export": wi, "command_classes": w_cmds, "dialogue_keys": dkeys})
                elif cmd["class_name"] == U21_BAR_TALK_TOP_LEVEL_CATEGORY:
                    direct_dialogue_keys.extend(self._dialogue_text_keys(cmd))
                else:
                    extra_commands.append({"export_index": ci, "class": cmd["class_name"]})
            case_dialogue_keys = [k for c in candidates for k in c["dialogue_keys"]] + direct_dialogue_keys
            self.cases.append(
                {
                    "order": order,
                    "case_export": case_idx,
                    "conditions": conds,
                    "is_default": len(conds) == 0,
                    "conditions_text": self._condition_text(conds),
                    "random_exports": random_exports,
                    "candidates": candidates,
                    "extra_commands": extra_commands,
                    "dialogue_keys": case_dialogue_keys,
                    "dialogue_ref_count": len(case_dialogue_keys),
                }
            )

    @staticmethod
    def _condition_text(conds: list[dict[str, Any]]) -> str:
        if not conds:
            return "DEFAULT"
        parts = []
        for c in conds:
            if c["class"] == "GameLevel":
                val = c["props"].get("Value", 1)
                op = _strip_enum(c["props"].get("Op", "Equal"))
                text = "GameLevel %s %s" % (op, val)
                if "Value" not in c["props"]:
                    text += " (Value omitted->1)"
            else:
                text = "%s(%s)" % (
                    c["class"],
                    ", ".join(
                        "%s=%s" % (k, _strip_enum(v) if isinstance(v, str) else v)
                        for k, v in sorted(c["props"].items())
                    ),
                )
            if c["negate"]:
                text = "NOT " + text
            parts.append(text)
        return " AND ".join(parts)

    def select_case(self, state: dict[str, Any]) -> int:
        for case in self.cases:
            if case["is_default"] or eval_case_conditions(case["conditions"], state):
                return case["order"]
        raise OracleError("switch has no matching case and no default")

    def choose_candidate(self, case_order: int, candidate_index: int) -> Optional[dict[str, Any]]:
        """Deterministic candidate pick by explicit index (native RNG unspecified)."""
        case = self.cases[case_order]
        if not case["candidates"]:
            return None
        return case["candidates"][candidate_index % len(case["candidates"])]

    def validate_and_summarize(self) -> dict[str, Any]:
        case_exports = [c["case_export"] for c in self.cases]
        require(case_exports == U21_EXPECTED_CASE_EXPORTS, "U21 case exports changed: %r" % case_exports)
        cand_counts = [len(c["candidates"]) for c in self.cases]
        require(cand_counts == U21_EXPECTED_CANDIDATE_COUNTS, "U21 candidate counts changed: %r" % cand_counts)
        dialogue_counts = [c["dialogue_ref_count"] for c in self.cases]
        require(dialogue_counts == U21_EXPECTED_DIALOGUE_REFS, "U21 dialogue ref counts changed: %r" % dialogue_counts)
        random_exports = [c["random_exports"][0] if c["random_exports"] else None for c in self.cases]
        require(random_exports == U21_EXPECTED_RANDOM_EXPORTS, "U21 random exports changed: %r" % random_exports)
        require(self.cases[-1]["is_default"], "last U21 case is not default")
        for i, c in enumerate(self.cases[:-1]):
            require(not c["is_default"], "non-default case %d has no conditions" % i)
            require(len(c["random_exports"]) == 1, "case %d must have exactly one Random command" % i)
            for cand in c["candidates"]:
                require(
                    cand["command_classes"].count("BCS_ChobiCommand_Dialogue") == 2,
                    "case %d Weight candidate does not have 2 dialogues" % i,
                )
        default_extra = [c["class"] for c in self.cases[-1]["extra_commands"]]
        require(
            default_extra == ["BCS_ChobiCommand_PlaySearchFamAnim", "CBS_Command_Wait", "BCS_ChobiCommand_FadeIn"],
            "U21 default case commands changed: %r" % default_extra,
        )
        all_keys = [k for c in self.cases for k in c["dialogue_keys"]]
        unique_keys = sorted(set(all_keys))
        require(len(all_keys) == 356, "U21 total dialogue refs changed: %d" % len(all_keys))
        require(len(unique_keys) == 200, "U21 unique dialogue keys changed: %d" % len(unique_keys))

        loc = self.ev.json(BAR_TALK_LOC)
        languages = list(loc.get("languages", []))
        require(len(languages) == 15, "BarTalk languages changed: %r" % languages)
        entries = {e["key"]: e["texts"] for e in loc.get("entries", [])}
        require(len(entries) == 200, "BarTalk localization entry count changed: %d" % len(entries))
        require(set(entries) == set(unique_keys), "BarTalk localization keys != U21 dialogue keys")
        empty_cells = 0
        for key, texts in entries.items():
            for lang in languages:
                if not str(texts.get(lang, "")).strip():
                    empty_cells += 1
        require(empty_cells == 0, "BarTalk localization has %d empty language cells" % empty_cells)

        return {
            "asset": self.asset["asset_path"],
            "root_export": self.root_export,
            "switch_export": self.switch_export,
            "case_count": len(self.cases),
            "case_exports": case_exports,
            "candidate_counts": cand_counts,
            "dialogue_ref_counts": dialogue_counts,
            "total_dialogue_refs": len(all_keys),
            "unique_dialogue_keys": len(unique_keys),
            "localization_languages": languages,
            "localization_entries": len(entries),
            "localization_empty_cells": empty_cells,
            "cases": [
                {
                    "order": c["order"],
                    "case_export": c["case_export"],
                    "conditions": c["conditions_text"],
                    "is_default": c["is_default"],
                    "random_export": c["random_exports"][0] if c["random_exports"] else None,
                    "candidate_count": len(c["candidates"]),
                    "dialogue_ref_count": c["dialogue_ref_count"],
                    "unique_dialogue_keys": len(set(c["dialogue_keys"])),
                }
                for c in self.cases
            ],
        }


# ---------------------------------------------------------------------------
# U01 / U04 / U06 / U09 / U20 deterministic rule models
# ---------------------------------------------------------------------------


@dataclass
class SaveGate:
    save_present: bool
    save_level: int
    save_flag_280: bool


def can_resume_from_save(state: SaveGate) -> bool:
    """U01 (p41 confirmed): save ptr != null && save+0x28 >= 7 && save+0x280 != 0."""
    return bool(state.save_present and state.save_level >= 7 and state.save_flag_280)


def search_resumed(sm_1f0: bool) -> bool:
    """U01 (p41 confirmed): SearchResumed condition returns sm+0x1f0 != 0."""
    return bool(sm_1f0)


DEFAULT_SPECIAL_DRINK_MULTIPLIER = 1.0


def required_souls_satisfied(required_ids: Iterable[str], acquired_counts: dict[str, int]) -> bool:
    """U04 (p41 confirmed): every RequiredSoulIDs entry must have acquired count > 0."""
    return all(acquired_counts.get(sid, 0) > 0 for sid in required_ids)


def can_acquire_soul_gate(soul: Optional[dict[str, Any]], progress_coins: int, multiplier: float = DEFAULT_SPECIAL_DRINK_MULTIPLIER) -> bool:
    """U04 partial gate model (p41 confirmed structure; no ambiguous float details).

    soul keys: enabled(bool), acquired_count(int), allow_duplicate(bool, +0x3c==1),
    base_required_coin(int, +0xf0).  Uses ceiling rounding for the effective coin
    requirement (documented as p41's stated rounding of max(0, base)*multiplier).
    """
    if soul is None or not soul.get("enabled", False):
        return False
    if not soul.get("allow_duplicate", False) and soul.get("acquired_count", 0) > 0:
        return False
    base = max(0, int(soul.get("base_required_coin", 0)))
    effective = int(math.ceil(base * float(multiplier)))
    return int(progress_coins) >= effective


@dataclass
class RoomState:
    fam_in_room: bool = False
    player_in_fam_room: bool = False


def set_fam_in_room(state: RoomState, flag: bool) -> None:
    """U06: cmd_SetFamInRoom reads serialized byte param+0x98, writes progress+0x25c."""
    state.fam_in_room = bool(flag)


def set_player_in_fam_room(state: RoomState, flag: bool) -> None:
    """U06: cmd_SetPlayerInFamRoom reads param+0x98, writes sm+0x210."""
    state.player_in_fam_room = bool(flag)


def cond_fam_in_room(state: RoomState) -> bool:
    """U06: cond_FamInRoom reads progress+0x25c."""
    return state.fam_in_room


def effective_room_command_flag(serialized_properties: dict[str, Any]) -> bool:
    """Decoded script property bInRoom; omitted propertyless command defaults false."""
    return bool(serialized_properties.get("bInRoom", False))


def validate_u06_data(ev: Evidence) -> dict[str, Any]:
    decoded = ev.json(EVENT_SCRIPTS)
    records: dict[str, list[dict[str, Any]]] = {
        "BCS_ChobiCommand_SetFamInRoom": [],
        "BCS_ChobiCommand_SetPlayerInFamRoom": [],
    }
    for asset in decoded["assets"]:
        base = asset["asset_path"].rsplit("/", 1)[-1]
        for export in asset["exports"]:
            cls = export["class_name"]
            if cls in records:
                props = _props(export)
                records[cls].append(
                    {
                        "asset": base,
                        "export": int(export["export_index"]),
                        "properties": props,
                        "flag": effective_room_command_flag(props),
                    }
                )
    fam = records["BCS_ChobiCommand_SetFamInRoom"]
    player = records["BCS_ChobiCommand_SetPlayerInFamRoom"]
    require(len(fam) == 5, "SetFamInRoom instance count changed: %d" % len(fam))
    require(len(player) == 3, "SetPlayerInFamRoom instance count changed: %d" % len(player))
    require(sum(1 for r in fam if not r["properties"]) == 3, "SetFamInRoom propertyless count changed")
    require(sum(1 for r in fam if r["flag"]) == 2, "SetFamInRoom true count changed")
    require(sum(1 for r in player if not r["properties"]) == 2, "SetPlayerInFamRoom propertyless count changed")
    require(sum(1 for r in player if r["flag"]) == 1, "SetPlayerInFamRoom true count changed")
    return {
        "SetFamInRoom": {
            "instances": len(fam),
            "propertyless_default_false": sum(1 for r in fam if not r["properties"]),
            "bInRoom_true": sum(1 for r in fam if r["flag"]),
            "records": fam,
        },
        "SetPlayerInFamRoom": {
            "instances": len(player),
            "propertyless_default_false": sum(1 for r in player if not r["properties"]),
            "bInRoom_true": sum(1 for r in player if r["flag"]),
            "records": player,
        },
    }


def clamp_int(value: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, value))


@dataclass
class SearchCountState:
    widget_124: int = 0
    stat_204: int = 0
    stat_208: int = 1
    count_74: int = 0
    count_78: int = 0
    skip_next_159: bool = False
    sm_278: int = 0
    sm_27c: int = 0
    broadcasts: list[str] = field(default_factory=list)


def update_search_display(state: SearchCountState) -> bool:
    """U09 (p41 confirmed) OnUpdateAlcohol display count path."""
    if state.stat_208 == 0:
        raise OracleError("stat+0x208 denominator is zero in vector")
    raw = (state.widget_124 // state.stat_208) + 1
    count = clamp_int(raw, 1, max(1, state.stat_204))
    changed = count != state.count_78
    state.count_74 = count
    state.count_78 = count
    if changed:
        state.broadcasts.append("search_count_changed")
    return changed


def reduce_search_count(state: SearchCountState) -> bool:
    """U09 (p41 confirmed) ReduceSearchCount: skip-next clears flag, else decrements."""
    if state.skip_next_159:
        state.skip_next_159 = False
        return False
    state.count_78 -= 1
    state.broadcasts.append("sm+0x80")
    # save+0x1cc clamp formula recorded by p41; preserved on state for validation.
    state.sm_278 = state.sm_278
    return True


def save_1cc_clamp(sm_27c: int, sm_278: int) -> int:
    return clamp_int(int(sm_27c) + int(sm_278), 0, 5)


def is_can_search(state: SearchCountState) -> bool:
    return state.count_78 > 0


def force_end_search(state: SearchCountState) -> bool:
    """U09 ForceEndSearch: if count>0 set 0 and broadcast +0x80/+0xa0."""
    if state.count_78 > 0:
        state.count_78 = 0
        state.broadcasts.extend(["sm+0x80", "sm+0xa0"])
        return True
    return False


@dataclass
class KeyReturnState:
    return_list_ids: set[str] = field(default_factory=set)
    current_keys: list[str] = field(default_factory=list)
    ever_keys: list[str] = field(default_factory=list)
    queued_returns: list[str] = field(default_factory=list)
    grant_calls: list[str] = field(default_factory=list)


def return_key_item_on_current_win(state: KeyReturnState, key_id: str) -> bool:
    """U20 (p41 confirmed): list membership, current check, grant, queue, true."""
    if key_id not in state.return_list_ids:
        return False
    if key_id in state.current_keys:
        return True
    state.grant_calls.append(key_id)
    if key_id not in state.ever_keys:
        state.ever_keys.append(key_id)
    if key_id not in state.current_keys:
        state.current_keys.append(key_id)
    if key_id not in state.queued_returns:
        state.queued_returns.append(key_id)
    return True


def key_items_return_on_win(state: KeyReturnState) -> bool:
    """U20 (p41 confirmed): any return-list ID in current keys or queued returns."""
    for key_id in state.return_list_ids:
        if key_id in state.current_keys or key_id in state.queued_returns:
            return True
    return False


# ---------------------------------------------------------------------------
# Aggregate runner + CLI
# ---------------------------------------------------------------------------


def run_all(root: Optional[Path | str] = None) -> dict[str, Any]:
    ev = Evidence(root)
    pins = verify_evidence_pins(ev)
    u14 = validate_u14_data(ev)
    u19_data = validate_u19_data(ev)
    bar = BarDrinkTalkOracle(ev)
    u21 = bar.validate_and_summarize()
    u06 = validate_u06_data(ev)

    # Compact built-in vectors (unittest expands these and edge cases).
    save_gate_vectors = []
    for vec in (
        SaveGate(False, 0, False, ),
        SaveGate(True, 6, True),
        SaveGate(True, 7, False),
        SaveGate(True, 7, True),
    ):
        save_gate_vectors.append(
            {"save_present": vec.save_present, "save_level": vec.save_level, "flag_280": vec.save_flag_280, "result": can_resume_from_save(vec)}
        )
    require([v["result"] for v in save_gate_vectors] == [False, False, False, True], "U01 vector mismatch")

    u21_vectors = []
    state_vectors = [
        ({"challenge_mode": True, "fam_table_level": 4, "tips": {"LustSoul"}, "game_level": 1, "ever_keys": set()}, 0),
        ({"challenge_mode": True, "fam_table_level": 4, "tips": set(), "game_level": 1, "ever_keys": set()}, 1),
        ({"challenge_mode": True, "fam_table_level": 3, "tips": set(), "game_level": 3, "ever_keys": set()}, 2),
        ({"challenge_mode": False, "game_level": 1}, 3),
        ({"challenge_mode": False, "game_level": 2}, 4),
        ({"challenge_mode": False, "game_level": 3, "tips": {"Memo010"}, "ever_keys": {"KEY_SILVER"}}, 5),
        ({"challenge_mode": False, "game_level": 3, "tips": set(), "ever_keys": {"KEY_SILVER"}}, 6),
        ({"challenge_mode": False, "game_level": 3, "tips": {"Memo010"}, "ever_keys": set()}, 7),
        ({"challenge_mode": False, "game_level": 3, "tips": set(), "ever_keys": set()}, 8),
        ({"challenge_mode": False, "game_level": 4, "tips": {"LustSoul"}, "ever_keys": set()}, 9),
        ({"challenge_mode": False, "game_level": 4, "tips": set(), "ever_keys": set()}, 10),
        ({"challenge_mode": False, "game_level": 5, "tips": set(), "ever_keys": set()}, 11),
    ]
    for state, expected in state_vectors:
        got = bar.select_case(state)
        require(got == expected, "U21 switch vector mismatch: expected %d got %d for %r" % (expected, got, state))
        u21_vectors.append({"state": sorted((k, sorted(v) if isinstance(v, set) else v) for k, v in state.items()), "case": got})

    u19_vectors = _run_u19_vectors(ev)
    u06_vectors = _run_u06_vectors()
    u09_vectors = _run_u09_vectors()
    u20_vectors = _run_u20_vectors()
    u04_vectors = _run_u04_vectors()

    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "version": VERSION,
        "task": "p06",
        "agent": 47,
        "evidence_pins": pins,
        "u14": u14,
        "u19_data": u19_data,
        "u19_vectors": u19_vectors,
        "u21": u21,
        "u21_vectors": u21_vectors,
        "u06_data": u06,
        "u06_vectors": u06_vectors,
        "u01_vectors": save_gate_vectors,
        "u04_vectors": u04_vectors,
        "u09_vectors": u09_vectors,
        "u20_vectors": u20_vectors,
        "result": {
            "pass": True,
            "vectors_total": len(u19_vectors) + len(u21_vectors) + len(save_gate_vectors) + len(u04_vectors) + len(u06_vectors) + len(u09_vectors) + len(u20_vectors),
        },
    }


def _u19_default_entries():
    """Map approximating the shipped key-item data plus controlled edge cases."""
    skill9 = SkillItemAsset("DA_SkillItemV2_0009", 9)
    skill5 = SkillItemAsset("DA_SkillItemV2_0005", 5)
    return skill9, skill5, [
        SourceMapEntry("KEY_GODDESS_FRAGMENT", KeyItemAsset("KEY_GODDESS_FRAGMENT", grant_on_fam_defeated_by=skill9)),
        SourceMapEntry("KEY_GOLD", KeyItemAsset("KEY_GOLD", grant_on_fam_defeated_by=None)),
        SourceMapEntry("KEY_SILVER", KeyItemAsset("KEY_SILVER", grant_on_fam_defeated_by=None)),
    ]


def _run_u19_vectors(ev: Evidence) -> list[dict[str, Any]]:
    vectors: list[dict[str, Any]] = []
    skill9, skill5, entries = _u19_default_entries()
    data = validate_u19_data(ev)
    vectors.append({"name": "u19_data_chain", "ok": data["key_items"]["goddess_grant_on_fam_defeated_by"] == GODDESS_SKILL_TARGET, "chain": data["chain"]})

    def record(name: str, got: Any, expected: Any, **detail):
        require(got == expected, "U19 vector %s failed: expected %r got %r (%r)" % (name, expected, got, detail))
        vectors.append({"name": name, "ok": True, "result": got, **detail})

    # Empty/null item and item_id 0 early false, without map refresh/grant.
    m = SoulSubsystemModel(entries, demo_build=False, progress=PlayerProgress())
    record("null_item_false", m.notify_fam_defeated_by_skill_item(None), False, refresh_count=m.refresh_count, grants=m.grant_calls)
    require(m.refresh_count == 0 and m.grant_calls == [], "early false must not refresh/grant")
    m2 = SoulSubsystemModel(entries, demo_build=False, progress=PlayerProgress())
    record("zero_id_false", m2.notify_fam_defeated_by_skill_item(SkillItemAsset("zero", 0)), False)
    require(m2.refresh_count == 0 and m2.grant_calls == [], "id==0 early false must not refresh/grant")

    # Stale map (map_refreshed=False) refreshes once with DemoBuild=false, then matches.
    m3 = SoulSubsystemModel(entries, demo_build=False, progress=PlayerProgress(), map_refreshed=False)
    got = m3.notify_fam_defeated_by_skill_item(skill9)
    record(
        "goddess_skill9_grants_key",
        got,
        True,
        refresh_count=m3.refresh_count,
        current_keys=list(m3.current_keys),
        ever_keys=list(m3.ever_keys),
        broadcasts=len(m3.broadcasts),
    )
    require(m3.refresh_count == 1, "first scan must refresh stale map once")
    require(m3.current_keys == ["KEY_GODDESS_FRAGMENT"] and m3.ever_keys == ["KEY_GODDESS_FRAGMENT"], "wrong granted key state")
    require(m3.broadcasts == ["KEY_GODDESS_FRAGMENT"], "first grant must broadcast once")

    # DemoBuild change invalidates cached map and triggers refresh.
    m4 = SoulSubsystemModel(entries, demo_build=False, progress=PlayerProgress(), map_refreshed=True, map_cached_demo_build=False)
    m4.demo_build = True
    got = m4.notify_fam_defeated_by_skill_item(skill9)
    record("demobuild_change_refreshes", got, True, refresh_count=m4.refresh_count)
    require(m4.refresh_count == 1, "DemoBuild mismatch must refresh")

    # Non-matching skill ID still refreshes stale map but grants nothing.
    m5 = SoulSubsystemModel(entries, demo_build=False, progress=PlayerProgress(), map_refreshed=False)
    record("unmatched_skill_id_false", m5.notify_fam_defeated_by_skill_item(skill5), False, refresh_count=m5.refresh_count)
    require(m5.refresh_count == 1 and m5.grant_calls == [] and m5.current_keys == [], "unmatched skill must not grant")

    # Edge filters: null entry object, soft_ptr field zero, resolver class mismatch, resolver null.
    bad_entries = [
        SourceMapEntry("NULL_OBJ", None),
        SourceMapEntry("SOFT_FIELD_ZERO", KeyItemAsset("SOFT_FIELD_ZERO", grant_on_fam_defeated_by=skill9, soft_ptr_field80_nonzero=False)),
        SourceMapEntry("NOT_SKILL_CLASS", KeyItemAsset("NOT_SKILL_CLASS", grant_on_fam_defeated_by=SkillItemAsset("other", 9, is_skill_item_data_asset=False))),
        SourceMapEntry("NO_TARGET", KeyItemAsset("NO_TARGET", grant_on_fam_defeated_by=None)),
        SourceMapEntry("MATCH_9", KeyItemAsset("MATCH_9", grant_on_fam_defeated_by=skill9)),
    ]
    m6 = SoulSubsystemModel(bad_entries, demo_build=False, progress=PlayerProgress(), map_refreshed=True, map_cached_demo_build=False)
    record("edge_filters_collect_only_match", m6.notify_fam_defeated_by_skill_item(skill9), True, collected=m6.grant_calls)
    require(m6.grant_calls == ["MATCH_9"], "edge filters failed: %r" % m6.grant_calls)

    # Multiple matching keys: GrantKeyItem called for ALL matches and results ORed.
    multi_entries = [
        SourceMapEntry("KEY_SILVER", KeyItemAsset("KEY_SILVER", grant_on_fam_defeated_by=skill9)),
        SourceMapEntry("NULL_OBJ", None),
        SourceMapEntry("KEY_GODDESS_FRAGMENT", KeyItemAsset("KEY_GODDESS_FRAGMENT", grant_on_fam_defeated_by=skill9, callbacks=[CallbackEntry(True, "Drink0120")])),
    ]
    m7 = SoulSubsystemModel(multi_entries, demo_build=False, progress=PlayerProgress(), map_refreshed=True, map_cached_demo_build=False, special_notify_helper=True)
    record("multi_match_or_aggregates", m7.notify_fam_defeated_by_skill_item(skill9), True, grants=m7.grant_calls)
    require(m7.grant_calls == ["KEY_SILVER", "KEY_GODDESS_FRAGMENT"], "multi-match grants order/contents wrong: %r" % m7.grant_calls)
    require(m7.current_keys == ["KEY_SILVER", "KEY_GODDESS_FRAGMENT"], "missing def must not be appended")
    require(len(m7.callbacks_invoked) == 1 and m7.callbacks_invoked[0][1] == "Drink0120", "callback iteration wrong")
    require(m7.special_notifications == [("KEY_SILVER", 1), ("KEY_GODDESS_FRAGMENT", 1)], "special key notify wrong")

    # Challenge mode blocks each GrantKeyItem -> overall false even though matches exist.
    m8 = SoulSubsystemModel(entries[:1], demo_build=False, progress=PlayerProgress(challenge_mode=True), map_refreshed=True)
    record("challenge_mode_blocks_grant", m8.notify_fam_defeated_by_skill_item(skill9), False, grants=m8.grant_calls)
    require(m8.grant_calls == ["KEY_GODDESS_FRAGMENT"], "challenge mode should still try GrantKeyItem once")
    require(m8.current_keys == [] and m8.ever_keys == [], "challenge mode must not mutate keys")

    # Progress null skips challenge gate; GrantKeyItem succeeds and skips callbacks.
    m9 = SoulSubsystemModel([entries[0]], demo_build=False, progress=None, map_refreshed=True)
    record("null_progress_skips_challenge_gate", m9.grant_key_item("KEY_GODDESS_FRAGMENT"), True, current_keys=m9.current_keys)
    require(m9.callbacks_invoked == [], "null progress must skip callbacks")

    # Duplicate grant: already in both arrays -> returns true, no broadcast.
    m10 = SoulSubsystemModel(
        [SourceMapEntry("KEY_GOLD", KeyItemAsset("KEY_GOLD", callbacks=[CallbackEntry(True, "x"), CallbackEntry(False, "y"), CallbackEntry(True, None)]))],
        demo_build=False,
        progress=PlayerProgress(),
        map_refreshed=True,
    )
    first = m10.grant_key_item("KEY_GOLD")
    second = m10.grant_key_item("KEY_GOLD")
    record("duplicate_grant_returns_true_no_broadcast", [first, second], [True, True], broadcasts=list(m10.broadcasts), callbacks=len(m10.callbacks_invoked))
    require(m10.current_keys == ["KEY_GOLD"] and m10.ever_keys == ["KEY_GOLD"], "duplicate append failed")
    require(m10.broadcasts == ["KEY_GOLD"], "duplicate grant must not broadcast again")
    require(m10.callbacks_invoked == [(m10.progress, "x"), (m10.progress, "x")], "callback filtering/order wrong")

    # New-to-current but already in ever: broadcasts (r10b=1 path); new-ever only (r10b=0) also broadcasts.
    m11 = SoulSubsystemModel([SourceMapEntry("KEY_SILVER", KeyItemAsset("KEY_SILVER"))], map_refreshed=True)
    m11.ever_keys.append("KEY_SILVER")
    record("new_current_old_ever_broadcasts", m11.grant_key_item("KEY_SILVER"), True, broadcasts=list(m11.broadcasts))
    require(m11.broadcasts == ["KEY_SILVER"], "new current/old ever must broadcast")
    m12 = SoulSubsystemModel([SourceMapEntry("KEY_SILVER", KeyItemAsset("KEY_SILVER"))], map_refreshed=True)
    m12.current_keys.append("KEY_SILVER")
    record("old_current_new_ever_broadcasts", m12.grant_key_item("KEY_SILVER"), True, broadcasts=list(m12.broadcasts))
    require(m12.broadcasts == ["KEY_SILVER"], "old current/new ever must broadcast")

    # Unknown key -> FindKeyItemDef null -> false, no append/broadcast.
    m13 = SoulSubsystemModel(entries, map_refreshed=True)
    record("unknown_key_false", m13.grant_key_item("KEY_UNKNOWN"), False, current_keys=m13.current_keys)
    require(m13.current_keys == [] and m13.broadcasts == [], "unknown key must not mutate")

    # FindKeyItemDef refreshes stale map itself.
    m14 = SoulSubsystemModel(entries, map_refreshed=False)
    kd = m14.find_key_item_def("KEY_GOLD")
    record("find_key_def_refreshes", kd is not None and kd.key == "KEY_GOLD", True, refresh_count=m14.refresh_count)
    require(m14.refresh_count == 1, "FindKeyItemDef refresh count wrong")

    return vectors


def _run_u06_vectors() -> list[dict[str, Any]]:
    state = RoomState()
    out = []
    require(effective_room_command_flag({}) is False, "propertyless room command must be false")
    require(effective_room_command_flag({"bInRoom": True}) is True, "bInRoom true parse failed")
    set_fam_in_room(state, effective_room_command_flag({"bInRoom": True}))
    require(cond_fam_in_room(state) is True and state.player_in_fam_room is False, "SetFamInRoom vector failed")
    out.append({"name": "set_fam_true_cond_true", "fam_in_room": state.fam_in_room, "player_in_fam_room": state.player_in_fam_room})
    set_fam_in_room(state, effective_room_command_flag({}))
    require(cond_fam_in_room(state) is False, "propertyless SetFamInRoom must clear flag")
    out.append({"name": "propertyless_clears_fam", "fam_in_room": state.fam_in_room})
    set_player_in_fam_room(state, effective_room_command_flag({"bInRoom": True}))
    require(state.player_in_fam_room is True and cond_fam_in_room(state) is False, "SetPlayerInFamRoom must not touch progress room flag")
    out.append({"name": "set_player_room_independent", "fam_in_room": state.fam_in_room, "player_in_fam_room": state.player_in_fam_room})
    return out


def _run_u04_vectors() -> list[dict[str, Any]]:
    out = []
    require(required_souls_satisfied([], {}) is True, "empty RequiredSoulIDs must pass")
    require(required_souls_satisfied(["A", "B"], {"A": 1, "B": 0}) is False, "missing RequiredSoulID must fail")
    require(required_souls_satisfied(["A", "B"], {"A": 1, "B": 2}) is True, "satisfied RequiredSoulIDs failed")
    out.append({"name": "required_souls_id_logic", "ok": True})
    soul = {"enabled": True, "acquired_count": 0, "allow_duplicate": False, "base_required_coin": 100}
    require(can_acquire_soul_gate(soul, 99) is False, "coin shortfall must fail")
    require(can_acquire_soul_gate(soul, 100) is True, "enough coins must pass")
    require(can_acquire_soul_gate({"enabled": False}, 9999) is False, "disabled soul must fail")
    require(can_acquire_soul_gate({**soul, "acquired_count": 1}, 9999) is False, "owned soul must fail unless +0x3c")
    require(can_acquire_soul_gate({**soul, "acquired_count": 1, "allow_duplicate": True}, 9999) is True, "duplicate-eligible soul must pass")
    require(can_acquire_soul_gate({**soul, "base_required_coin": 100}, 75, 0.75) is True, "multiplier vector failed")
    out.append({"name": "can_acquire_coin_and_duplicate_gate", "default_multiplier": DEFAULT_SPECIAL_DRINK_MULTIPLIER})
    return out


def _run_u09_vectors() -> list[dict[str, Any]]:
    out = []
    s = SearchCountState(widget_124=6, stat_204=5, stat_208=3)
    changed = update_search_display(s)
    require(changed and s.count_78 == 3 and s.count_74 == 3, "display count clamp failed: %r" % s)
    out.append({"name": "display_count_floor_div", "count": s.count_78, "max": s.count_74, "changed": changed})
    s2 = SearchCountState(widget_124=0, stat_204=0, stat_208=5)
    update_search_display(s2)
    require(s2.count_78 == 1 and s2.count_74 == 1, "display count lower clamp failed")
    s3 = SearchCountState(count_78=2, skip_next_159=True)
    skipped = reduce_search_count(s3)
    require(skipped is False and s3.count_78 == 2 and s3.skip_next_159 is False, "skip-next vector failed")
    out.append({"name": "skip_next_consumes_without_decrement", "count": s3.count_78})
    reduced = reduce_search_count(s3)
    require(reduced is True and s3.count_78 == 1, "reduce vector failed")
    require(is_can_search(s3) is True, "can_search vector failed")
    ended = force_end_search(s3)
    require(ended is True and s3.count_78 == 0 and is_can_search(s3) is False, "force end vector failed")
    require(force_end_search(s3) is False, "force end at zero must be no-op")
    require(save_1cc_clamp(7, -3) == 4 and save_1cc_clamp(-5, 2) == 0 and save_1cc_clamp(3, 4) == 5, "save clamp failed")
    out.append({"name": "reduce_force_save_clamp", "ok": True})
    return out


def _run_u20_vectors() -> list[dict[str, Any]]:
    out = []
    st = KeyReturnState(return_list_ids={"KEY_SILVER", "KEY_GOLD"})
    require(return_key_item_on_current_win(st, "KEY_GODDESS_FRAGMENT") is False, "non-list key must return 0")
    require(st.grant_calls == [] and st.queued_returns == [], "non-list key must not queue")
    require(return_key_item_on_current_win(st, "KEY_SILVER") is True, "list key must return 1")
    require(st.grant_calls == ["KEY_SILVER"] and st.queued_returns == ["KEY_SILVER"], "list key queue failed")
    require(return_key_item_on_current_win(st, "KEY_SILVER") is True, "already-current key must return 1")
    require(len(st.grant_calls) == 1, "already-current key must not re-grant")
    require(key_items_return_on_win(st) is True, "return-on-win condition failed")
    empty = KeyReturnState(return_list_ids={"KEY_GOLD"})
    require(key_items_return_on_win(empty) is False, "empty current/queued must be false")
    queued_only = KeyReturnState(return_list_ids={"KEY_GOLD"}, queued_returns=["KEY_GOLD"])
    require(key_items_return_on_win(queued_only) is True, "queued key must satisfy return-on-win")
    out.append({"name": "return_key_timeline", "grants": st.grant_calls, "queued": st.queued_returns})
    return out


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(REPO_ROOT), help="repo root containing evidence files")
    ap.add_argument("--json", action="store_true", help="print full JSON result")
    args = ap.parse_args(argv)

    res = run_all(args.root)
    if args.json:
        print(json.dumps(res, indent=1, ensure_ascii=False))
    else:
        print("%s v%s" % (TOOL, VERSION))
        print("evidence files pinned: %d" % len(res["evidence_pins"]))
        print(
            "U14: missing targets=%s; case0=%s reachable=%s; NoGradient=%dx%d sha256=%s"
            % (
                res["u14"]["missing_runscript_targets"],
                res["u14"]["case0_effective_condition"],
                res["u14"]["case0_reachable"],
                res["u14"]["no_gradient"]["width"],
                res["u14"]["no_gradient"]["height"],
                res["u14"]["no_gradient"]["sha256"],
            )
        )
        print("U19 data: %s" % res["u19_data"]["chain"])
        print(
            "U19 native vectors: %d"
            % len(res["u19_vectors"])
        )
        print(
            "U21: cases=%d refs=%d unique_keys=%d localized=%d langs=%d"
            % (
                res["u21"]["case_count"],
                res["u21"]["total_dialogue_refs"],
                res["u21"]["unique_dialogue_keys"],
                res["u21"]["localization_entries"],
                len(res["u21"]["localization_languages"]),
            )
        )
        print("U21 switch vectors: %d" % len(res["u21_vectors"]))
        print(
            "U06 data: SetFamInRoom=%d (propertyless=%d, true=%d); SetPlayerInFamRoom=%d (propertyless=%d, true=%d)"
            % (
                res["u06_data"]["SetFamInRoom"]["instances"],
                res["u06_data"]["SetFamInRoom"]["propertyless_default_false"],
                res["u06_data"]["SetFamInRoom"]["bInRoom_true"],
                res["u06_data"]["SetPlayerInFamRoom"]["instances"],
                res["u06_data"]["SetPlayerInFamRoom"]["propertyless_default_false"],
                res["u06_data"]["SetPlayerInFamRoom"]["bInRoom_true"],
            )
        )
        print("vectors total: %d" % res["result"]["vectors_total"])
        print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OracleError as exc:
        sys.stderr.write("ORACLE FAIL: %s\n" % exc)
        raise SystemExit(1)
