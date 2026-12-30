#!/usr/bin/env python3
"""Deterministic pure-stdlib verifier for the p43 Fam runtime recovery.

Re-verifies every claim in analysis/rev/fam_functions.json against the original
Shipping executable (PE32+ parsed with the standard library), re-checks cooked
data cross-references, manifest gaps, b17 mapping, and optionally runs the
existing fam_b17_probe.py as a subprocess to confirm 133/133 checks live.

The original executable is read locally from C:/dgps4-cache/original and is
never copied into the repository.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_EXE_BYTES = 151393064
SCHEMA_FUNCTIONS = "dgps4.fam-functions.v1"
SCHEMA_PROBE = "dgps4.fam-runtime-probe.v1"

u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
u64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
s32 = lambda b, o: struct.unpack_from("<i", b, o)[0]


class PE:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.size = len(self.data)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        d = self.data
        if d[:2] != b"MZ":
            raise ValueError("not MZ")
        pe = u32(d, 0x3C)
        if d[pe : pe + 4] != b"PE\0\0":
            raise ValueError("not PE")
        coff = pe + 4
        self.machine = u16(d, coff)
        nsec = u16(d, coff + 2)
        opt_size = u16(d, coff + 16)
        opt = coff + 20
        self.magic = u16(d, opt)
        if self.magic != 0x20B:
            raise ValueError(f"unexpected optional magic {self.magic:#x}")
        self.image_base = u64(d, opt + 24)
        self.size_of_headers = u32(d, opt + 60)
        self.num_dirs = u32(d, opt + 108)
        dirs = []
        for i in range(self.num_dirs):
            dirs.append((u32(d, opt + 112 + 8 * i), u32(d, opt + 116 + 8 * i)))
        self.dirs = dirs
        self.sections = []
        sh = opt + opt_size
        for i in range(nsec):
            o = sh + 40 * i
            name = d[o : o + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rsize, raw = struct.unpack_from("<IIII", d, o + 8)
            chars = u32(d, o + 36)
            self.sections.append(
                {
                    "name": name,
                    "vsize": vsize,
                    "vaddr": vaddr,
                    "rsize": rsize,
                    "raw": raw,
                    "chars": chars,
                }
            )
        self._parse_pdata()

    def section_for_va(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rsize"]):
                return s
        return None

    def read_va(self, va: int, n: int) -> bytes:
        s = self.section_for_va(va)
        if s is None:
            return b""
        off = s["raw"] + (va - self.image_base - s["vaddr"])
        if off < 0 or off + n > len(self.data):
            return b""
        return self.data[off : off + n]

    def is_executable(self, va: int) -> bool:
        s = self.section_for_va(va)
        return bool(s and (s["chars"] & 0x20000000))

    def _parse_pdata(self):
        if len(self.dirs) <= 3:
            raise ValueError("no exception directory")
        rva, size = self.dirs[3]
        s = None
        for sec in self.sections:
            if sec["vaddr"] <= rva < sec["vaddr"] + max(sec["vsize"], sec["rsize"]):
                s = sec
                break
        if s is None:
            raise ValueError("pdata section not found")
        off = s["raw"] + (rva - s["vaddr"])
        n = size // 12
        entries = []
        for i in range(n):
            b, e, u = struct.unpack_from("<III", self.data, off + i * 12)
            if not b or e <= b:
                continue
            ub = self.read_va(self.image_base + u, 1)
            flags = (ub[0] >> 3) if ub else 4
            entries.append((self.image_base + b, self.image_base + e, flags, u))
        entries.sort()
        primaries = []
        for b, e, flags, u in entries:
            if (flags & 4) and primaries:
                pb, pe_, pu, pf = primaries[-1]
                primaries[-1] = (pb, max(pe_, e), pu, pf)
            else:
                primaries.append((b, e, u, flags))
        self.functions = []
        self.func_by_begin = {}
        for b, e, u, flags in primaries:
            self.functions.append((b, e))
            self.func_by_begin[b] = e
        self.func_starts = [f[0] for f in self.functions]

    def containing_function(self, va: int):
        i = bisect.bisect_right(self.func_starts, va) - 1
        if i < 0:
            return None
        b, e = self.functions[i]
        if b <= va < e:
            return b, e
        return None


class Checks:
    def __init__(self):
        self.items = []

    def add(self, cid: str, ok: bool, detail=None):
        item = {"id": cid, "ok": bool(ok)}
        if detail not in (None, ""):
            item["detail"] = str(detail)[:400]
        self.items.append(item)

    def section(self, cid: str, fn):
        try:
            r = fn()
            if isinstance(r, tuple):
                ok, detail = r
            else:
                ok, detail = bool(r), None
            self.add(cid, ok, detail)
        except Exception as exc:  # keep going to report all failures
            self.add(cid, False, f"{type(exc).__name__}: {exc}")

    @property
    def failed(self):
        return [x for x in self.items if not x["ok"]]


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def verify_exe(pe: PE, exe_arg: Path, rec: dict, c: Checks):
    c.section("exe.sha256", lambda: (pe.sha256 == DEFAULT_EXE_SHA256 and rec["original_exe"]["sha256"] == pe.sha256, pe.sha256))
    c.section("exe.bytes", lambda: (pe.size == DEFAULT_EXE_BYTES == rec["original_exe"]["bytes"], pe.size))
    c.section("exe.machine_pe32plus", lambda: (pe.machine == 0x8664 and pe.magic == 0x20B, f"machine={pe.machine:#x} magic={pe.magic:#x}"))
    c.section("exe.sections", lambda: ([s["name"] for s in pe.sections] == rec["original_exe"]["sections"], [s["name"] for s in pe.sections]))
    c.section("exe.image_base", lambda: (pe.image_base == 0x140000000, f"{pe.image_base:#x}"))
    c.section("exe.pdata_functions", lambda: (len(pe.functions) > 10000, len(pe.functions)))


def verify_functions(pe: PE, rec: dict, c: Checks):
    funcs = rec["functions"]
    by_va = {}
    ids = []
    c.section("functions.schema_count", lambda: (rec["schema"] == SCHEMA_FUNCTIONS and len(funcs) >= 140, f"count={len(funcs)}"))
    for f in funcs:
        fid = f["id"]
        ids.append(fid)
        va = int(f["va"], 16)
        by_va[va] = f
        # structural fields
        if not all(isinstance(f.get(k), str) and f.get(k) for k in ("id", "name", "role", "pseudocode", "group", "confidence")):
            c.add(f"fn.meta.{fid}", False, "missing required string field")
        if f["confidence"] not in rec["confidence_legend"]:
            c.add(f"fn.confidence.{fid}", False, f["confidence"])
        try:
            blob = pe.read_va(va, f["size"])
            ok = len(blob) == f["size"] and hashlib.sha256(blob).hexdigest() == f["anchor_sha256"] and blob[:16].hex() == f["entry_bytes_hex"]
            hit = pe.containing_function(va)
            is_primary = bool(hit and hit[0] == va)
            if f["anchor_kind"] == "pdata_full_function":
                ok = ok and is_primary and (hit[1] - hit[0]) == f["size"]
            elif f["anchor_kind"] == "linear_entry_prefix":
                ok = ok and not is_primary and pe.is_executable(va)
            else:
                ok = False
            c.add(f"fn.anchor.{fid}", ok, f"{f['va']} size={f['size']} kind={f['anchor_kind']}")
            # direct/indirect call site encoding checks
            bad = []
            for site in f["call_sites"]:
                off = site["offset"]
                pos = va + off
                if "target" in site:
                    b = pe.read_va(pos, 5)
                    if len(b) != 5 or b[0] != 0xE8:
                        bad.append(f"{off:#x}:not_E8")
                        continue
                    tgt = pos + 5 + s32(b, 1)
                    if f"{tgt:#x}" != site["target"]:
                        bad.append(f"{off:#x}:{tgt:#x}!={site['target']}")
                    elif "callee" in site:
                        cf = by_va.get(tgt)
                        if not cf or cf["id"] != site["callee"]:
                            bad.append(f"{off:#x}:callee_mismatch")
                elif "indirect_rip" in site:
                    b = pe.read_va(pos, 6)
                    if len(b) != 6 or b[0] != 0xFF or b[1] != 0x15:
                        bad.append(f"{off:#x}:not_FF15")
                        continue
                    tgt = pos + 6 + s32(b, 2)
                    if f"{tgt:#x}" != site["indirect_rip"]:
                        bad.append(f"{off:#x}:{tgt:#x}!={site['indirect_rip']}")
                else:
                    bad.append(f"{off:#x}:no_target")
                if off < 0 or off >= f["size"]:
                    bad.append(f"{off:#x}:out_of_range")
            c.add(f"fn.calls.{fid}", not bad, ",".join(bad[:4]))
        except Exception as exc:
            c.add(f"fn.anchor.{fid}", False, f"{type(exc).__name__}: {exc}")
    c.section("functions.ids_unique", lambda: (len(ids) == len(set(ids)), f"{len(ids)}/{len(set(ids))}"))
    c.section("functions.vas_unique", lambda: (len(by_va) == len(funcs), f"{len(by_va)}/{len(funcs)}"))
    # Every referenced VA in flows/b17/maps/blockers/gaps must resolve to a record or be listed only as non-code note.
    refs = set()

    def collect(vals):
        for v in vals or []:
            if isinstance(v, str) and v.startswith("0x"):
                refs.add(v)

    for fl in rec["runtime_flows"]:
        collect(fl.get("entry_functions"))
        collect(fl.get("related_functions"))
    for cat in rec["b17_check_mapping"]:
        for fn in cat.get("exe_functions", []):
            collect([fn.get("va")])
    for xr in rec["manifest_gap_crossref"]:
        collect(xr.get("resolved_by"))
    for b in rec["blockers"]:
        collect(b.get("related_functions"))
    missing = sorted(v for v in refs if int(v, 16) not in by_va)
    c.section("functions.refs_resolve", lambda: (not missing, ",".join(missing)))
    # Command slots that are actual handlers/exes must resolve to function records (base engine slots allowed if executable).
    return by_va


def verify_classes(pe: PE, rec: dict, c: Checks, by_va):
    classes = rec["commands"]
    c.section("classes.count", lambda: (len(classes) == 9, len(classes)))
    names = set()
    for cl in classes:
        name = cl["name"]
        names.add(name)
        vt = int(cl["vtable_va"], 16)
        reg = cl["registration"]
        rva = int(reg["va"], 16)
        rb = pe.read_va(rva, reg["size"])
        reg_ok = len(rb) == reg["size"] and hashlib.sha256(rb).hexdigest() == reg["anchor_sha256"] and rb[:16].hex() == reg["entry_bytes_hex"]
        c.add(f"class.registration.{name}", reg_ok, f"{reg['va']} size={reg['size']}")
        th = cl["thunk"]
        tb = bytes.fromhex(th["bytes_hex"])
        tva = int(th["va"], 16)
        live = pe.read_va(tva, len(tb))
        disp = struct.unpack_from("<i", tb, 8)[0] if len(tb) >= 12 else 0
        # jne rel32 sits at offset 6..11; next instruction (ret at offset 12) is the relocation base.
        target = tva + 12 + disp if len(tb) == 13 else -1
        ok = (
            live == tb
            and len(tb) == 13
            and tb[:8] == bytes.fromhex("488b094885c90f85")
            and tb[12] == 0xC3
            and f"{target:#x}" == th["jump_target"] == cl["constructor_va"]
            and int(cl["constructor_va"], 16) in by_va
        )
        c.add(f"class.thunk.{name}", ok, f"{th['va']} -> {target:#x}")
        # vtable readable and all verified slots match
        bad = []
        for slot_str, expected in cl["verified_slots"].items():
            slot = int(slot_str)
            q = pe.read_va(vt + slot * 8, 8)
            if len(q) != 8:
                bad.append(f"{slot}:unreadable")
                continue
            val = u64(q, 0)
            if f"{val:#x}" != expected:
                bad.append(f"{slot}:{val:#x}!={expected}")
            if not pe.is_executable(val):
                bad.append(f"{slot}:{val:#x}_not_exec")
        c.add(f"class.vtable.{name}", not bad, ",".join(bad))
        # required Execute slot 84 present
        c.add(f"class.execute_slot.{name}", "84" in cl["verified_slots"], cl["verified_slots"].get("84"))
    c.section("classes.required_names", lambda: ({"BCS_ChobiCommand", "BCS_ChobiCommand_PlayFamTrickCutIn", "BCS_ChobiCommand_PreloadFamTrickCutIn", "BCS_ChobiCommand_PlayFamAnim", "BCS_ChobiCommand_PlayFamAnimNoVoice", "BCS_ChobiCommand_PlayFamAnimKeepCamera", "BCS_ChobiCommand_PreloadFamAnim", "BCS_ChobiCommand_PlayFamFlipbook", "BCS_ChobiCommand_PlayFullscreenMovie"} <= names, sorted(names)))


def verify_constants(pe: PE, rec: dict, c: Checks):
    for k in rec["constants"]:
        va = int(k["va"], 16)
        b = pe.read_va(va, k["size"])
        ok = len(b) == k["size"] and b.hex() == k["bytes_hex"] and hashlib.sha256(b).hexdigest() == k["anchor_sha256"]
        c.add(f"const.{k['name']}", ok, f"{k['va']} size={k['size']} bytes={b.hex()[:32]}")


def verify_mappings(pe: PE, rec: dict, c: Checks, by_va):
    # runtime flows
    def flow_check():
        flow_ids = []
        bad = []
        for fl in rec["runtime_flows"]:
            flow_ids.append(fl["id"])
            if not fl.get("steps") or not fl.get("entry_functions"):
                bad.append(fl["id"])
            if fl["confidence"] not in rec["confidence_legend"]:
                bad.append(fl["id"] + ":confidence")
            for v in fl["entry_functions"] + fl.get("related_functions", []):
                if int(v, 16) not in by_va:
                    bad.append(fl["id"] + ":va:" + v)
        return not bad and len(flow_ids) == len(set(flow_ids)) and len(flow_ids) >= 7, f"flows={len(flow_ids)} bad={bad}"

    c.section("mapping.flows", flow_check)

    def b17_check():
        cats = rec["b17_check_mapping"]
        ids = []
        bad = []
        for cat in cats:
            ids.extend(cat["check_ids"])
            if len(cat["check_ids"]) != cat["check_count"]:
                bad.append(cat["category"] + ":count")
        return (len(ids) == 133 and len(set(ids)) == 133 and not bad), f"checks={len(ids)} unique={len(set(ids))} cats={len(cats)} bad={bad}"

    c.section("mapping.b17_133", b17_check)

    def trigger_map():
        tm = rec["manifest_trigger_mapping"]
        bad = []
        ids = []
        for e in tm:
            ids.append(e["manifest_path"])
            for v in e.get("exe_functions", []):
                if int(v, 16) not in by_va:
                    bad.append(e["manifest_path"] + ":" + v)
        first = tm[0]
        ok = (
            first["manifest_path"] == "(top-level) triggers"
            and first.get("present") is False
            and "no top-level 'triggers' key" in first["note"]
            and not bad
            and len(ids) == len(set(ids))
            and len(tm) >= 18
        )
        return ok, f"entries={len(tm)} bad={bad}"

    c.section("mapping.manifest_trigger_fields", trigger_map)

    def blockers_check():
        bs = rec["blockers"]
        ids = []
        bad = []
        for b in bs:
            ids.append(b["id"])
            for v in b.get("related_functions", []):
                if int(v, 16) not in by_va:
                    bad.append(b["id"] + ":" + v)
            if not b.get("detail") or not b.get("next_probe"):
                bad.append(b["id"] + ":missing_text")
        return (len(bs) >= 10 and len(ids) == len(set(ids)) and not bad), f"blockers={len(bs)} bad={bad}"

    c.section("mapping.blockers", blockers_check)

    def p08_check():
        corr = rec["p08_corrections"]
        main = None
        for x in corr:
            if x.get("claimed_va") == "0x144cdbba0":
                main = x
        ok = (
            main is not None
            and "PreloadMovie" in main["actual_role"]
            and 0x144CDBBA0 not in by_va
            and "HandleFinished" in by_va[0x144CDBB40]["name"]
            and "HandlePlayed" in by_va[0x144CDBD60]["name"]
            and "KeepCameraProxyFinished" in by_va[0x144CDBB80]["name"]
            and "HandleOpened" in by_va[0x144CDBCB0]["name"]
        )
        return ok, f"corrections={len(corr)}"

    c.section("mapping.p08_corrections", p08_check)


def verify_cooked_data(repo: Path, rec: dict, c: Checks):
    manifest = load_json(repo / "analysis/gameplay/fam_runtime_manifest.json")
    anims = load_json(repo / "analysis/gameplay/fam_animations.json")
    fam_skills = load_json(repo / "analysis/gameplay/extracted/data/fam_skills.json")
    game_levels = load_json(repo / "analysis/gameplay/extracted/data/game_levels.json")
    main_rule = load_json(repo / "analysis/gameplay/extracted/data/main_game_rule.json")
    key_items = load_json(repo / "analysis/gameplay/extracted/data/key_items.json")
    skill_items = load_json(repo / "analysis/gameplay/extracted/data/skill_items.json")

    def gap_check():
        mg = manifest["gaps"]
        xr = rec["manifest_gap_crossref"]
        bad = []
        if len(mg) != 20 or len(xr) != 20:
            return False, f"manifest={len(mg)} crossref={len(xr)}"
        for i, (g, x) in enumerate(zip(mg, xr)):
            h = hashlib.sha256(g.encode("utf-8")).hexdigest()
            if x["index"] != i or x["manifest_gap"] != g or x["gap_sha256"] != h:
                bad.append(i)
            if not x.get("p43_finding") or not x.get("remaining") or "p43_status" not in x:
                bad.append(f"{i}:text")
        return not bad, f"gaps=20 bad={bad}"

    c.section("cooked.manifest_gaps_20", gap_check)
    c.section("cooked.manifest_no_triggers_key", lambda: ("triggers" not in manifest, sorted(manifest.keys())))

    def trick_check():
        t = manifest["trick"]
        ok = (
            t["entry_wait_seconds"] == 0.33
            and t["fullscreen_movie"] == "T_FAM_RULE_CUTIN"
            and t["fullscreen_chroma_key"] is True
            and t["fullscreen_wait"] is False
            and t["single_sounds"] == {"Bottle": "FemmeTrick_Bottle", "Rule": "FemmeTrick_Rule", "Card": "FemmeTrick_Card"}
            and t["combo_threshold"] == 4
            and t["combo_threshold_op"] == "ECBS_CompareOp::GreaterOrEqual"
            and t["combo_then_sound"] == "FemmeTrick_Combo2"
            and t["combo_else_sound"] == "FemmeTrick_Combo1"
            and t["trailing_level_value"] == 4
            and t["trailing_op_present"] is False
            and t["trailing_animation"] == "DA_FamAnim_Idle_C_06_Loop"
            and len(t["cutins"]) == 9
            and len(t["skill_items"]) == 19
            and t["deck"]["slot_count"] == 20
            and t["deck"]["populated_slot_count"] == 0
        )
        return ok, f"cutins={len(t['cutins'])} skill_items={len(t['skill_items'])}"

    c.section("cooked.trick_fields", trick_check)

    def anims_check():
        v = anims["validation"]
        ok = (
            v["total"] == 604
            and v["passed"] == 604
            and v["failed"] == 0
            and v["all_ok"] is True
            and len(v["checks"]) == 604
            and sum(1 for x in v["checks"] if x.get("ok") is True) == 604
            and anims["schema"] == "dgps4.fam-animations.v1"
        )
        return ok, f"total={v['total']} passed={v['passed']} all_ok={v['all_ok']}"

    c.section("cooked.animations_validation_604", anims_check)

    def rule0010():
        fs = {a["name"]: a for a in fam_skills["assets"]}
        a10 = fs["DA_FamSkillItem_0010"]["properties"]
        a05 = fs["DA_FamSkillItem_0005"]["properties"]
        a16 = fs["DA_FamSkillItem_0016"]["properties"]
        effects_empty = True
        for entry in a10.get("SkillDataMap", []):
            val = entry.get("Value", {})
            for rd in val.get("RankDataMap", []):
                if rd.get("Value", {}).get("SkillEffects"):
                    effects_empty = False
        mr = main_rule["assets"][0]["properties"]
        rule_list = mr["FamSkillItemDataAssets"]
        refs = [json.dumps(x, ensure_ascii=False) for x in rule_list]
        ok = (
            a10.get("bIsEnabled") is False
            and a10.get("SkillItemID") == 10
            and "CutInCategory" not in a10
            and len(a10.get("SkillDataMap", [])) == 1
            and effects_empty
            and len(rule_list) == 18
            and not any("DA_FamSkillItem_0010" in x for x in refs)
            and a05.get("bIsEnabled") is False
            and a16.get("bIsEnabled") is False
            and a16.get("CutInCategory") == "EBCS_FamTrickCategory::Card"
        )
        return ok, f"rule_list={len(rule_list)} effects_empty={effects_empty}"

    c.section("cooked.rule_0010", rule0010)

    def disabled_levels():
        rows = {a["name"]: a["properties"] for a in game_levels["assets"]}
        names = [f"DA_GameLevel_{i:02d}" for i in range(1, 6)]
        ok = True
        for n in names:
            items = rows[n].get("FamSkillItems", [])
            has05 = any("DA_FamSkillItem_0005" in json.dumps(it, ensure_ascii=False) for it in items)
            has10 = any("DA_FamSkillItem_0010" in json.dumps(it, ensure_ascii=False) for it in items)
            has16 = any("DA_FamSkillItem_0016" in json.dumps(it, ensure_ascii=False) for it in items)
            if not has05 or has10:
                ok = False
            if n in ("DA_GameLevel_04", "DA_GameLevel_05") and not has16:
                ok = False
            if n in ("DA_GameLevel_01", "DA_GameLevel_02", "DA_GameLevel_03") and has16:
                ok = False
        return ok, "levels=5 0005=all 0016=04,05 0010=none"

    c.section("cooked.disabled_pool_levels", disabled_levels)

    def legacy():
        sk = {a["name"] for a in skill_items["assets"]}
        ki = {a["name"] for a in key_items["assets"]}
        need_sk = {"DA_SkillItem_0006", "DA_SkillItem_0007", "DA_SkillItem_0008"}
        need_ki = {"DA_KeyItem_GoddessFragment", "DA_KeyItem_Gold", "DA_KeyItem_Silver"}
        return need_sk <= sk and need_ki <= ki, f"legacy={sorted(need_sk & sk)} keyitems={sorted(need_ki & ki)}"

    c.section("cooked.legacy_and_keyitems", legacy)


def verify_b17_live(repo: Path, exe: Path, rec: dict, c: Checks):
    tool = repo / "tools/gameplay/fam_b17_probe.py"

    def run():
        if not tool.exists():
            return False, "tool missing"
        with tempfile.TemporaryDirectory(prefix="fam_runtime_probe_") as td:
            out = Path(td) / "b17_out.json"
            cp = subprocess.run(
                [sys.executable, str(tool), "--repo", str(repo), "--exe", str(exe), "--json-out", str(out)],
                cwd=str(repo),
                capture_output=True,
                text=True,
                timeout=180,
            )
            if cp.returncode != 0 or not out.exists():
                return False, f"rc={cp.returncode} stderr={cp.stderr[-200:]}"
            data = load_json(out)
            checks = data.get("checks", [])
            ok_all = len(checks) == 133 and sum(1 for x in checks if x.get("ok") is True) == 133
            live_ids = {x["id"] for x in checks}
            mapped_ids = set()
            for cat in rec["b17_check_mapping"]:
                mapped_ids.update(cat["check_ids"])
            cover = live_ids == mapped_ids
            return ok_all and cover, f"live={len(checks)} ok={sum(1 for x in checks if x.get('ok') is True)} cover={cover} sha256={hashlib.sha256(out.read_bytes()).hexdigest()[:16]}"

    c.section("b17.live_133", run)


def verify_internal_rule_data(rec: dict, c: Checks):
    def structures():
        r = rec["rule_0010_and_legacy"]
        ok = (
            r["rule_0010"]["fields"]["bIsEnabled"] is False
            and len(r["disabled_pool_items"]) == 2
            and len(r["legacy_placeholders"]["assets"]) == 3
            and r["dead_event_reference"]["demo_build_guard_va"] == "0x144d90f80"
            and r["trick_assets"]["DA_FamTrickCutIn"]["entries"] == 9
            and r["trick_assets"]["DA_FamSkillItem_Deck"]["populated_slot_count"] == 0
        )
        return ok, "rule0010/legacy/dead-ref/trick asset block populated"

    c.section("internal.rule0010_block", structures)

    def layouts():
        return len(rec["data_layouts"]) >= 6 and len(rec["evidence_scope"]) >= 4, f"layouts={len(rec['data_layouts'])}"

    c.section("internal.data_layouts", layouts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Verify p43 Fam runtime recovery JSON against original exe and cooked data.")
    ap.add_argument("--check", action="store_true", help="run all verification checks (default when no other action)")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--exe", type=Path, default=Path(os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE))))
    ap.add_argument("--json", type=Path, default=None, help="fam_functions.json path (default <repo>/analysis/rev/fam_functions.json)")
    ap.add_argument("--json-out", type=Path, default=None, help="write probe result JSON")
    ap.add_argument("--skip-b17", action="store_true", help="skip running tools/gameplay/fam_b17_probe.py")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    json_path = args.json or (repo / "analysis/rev/fam_functions.json")
    exe = args.exe
    c = Checks()
    try:
        rec = load_json(json_path)
        pe = PE(exe)
    except Exception as exc:
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    verify_exe(pe, exe, rec, c)
    by_va = verify_functions(pe, rec, c)
    verify_classes(pe, rec, c, by_va)
    verify_constants(pe, rec, c)
    verify_mappings(pe, rec, c, by_va)
    verify_cooked_data(repo, rec, c)
    verify_internal_rule_data(rec, c)
    if not args.skip_b17:
        verify_b17_live(repo, exe, rec, c)
    else:
        c.add("b17.live_133", False, "skipped via --skip-b17")
    failed = c.failed
    result = {
        "schema": SCHEMA_PROBE,
        "json": str(json_path),
        "exe_sha256": pe.sha256,
        "summary": {
            "total": len(c.items),
            "passed": len(c.items) - len(failed),
            "failed": len(failed),
            "all_ok": not failed,
            "functions": len(rec["functions"]),
            "classes": len(rec["commands"]),
            "constants": len(rec["constants"]),
            "runtime_flows": len(rec["runtime_flows"]),
            "b17_mapped_checks": sum(len(x["check_ids"]) for x in rec["b17_check_mapping"]),
            "manifest_gaps": len(rec["manifest_gap_crossref"]),
            "blockers": len(rec["blockers"]),
            "p08_corrections": len(rec["p08_corrections"]),
        },
        "checks": c.items,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False))
    for f in failed[:40]:
        print(f"FAIL {f['id']}: {f.get('detail','')}", file=sys.stderr)
    if len(failed) > 40:
        print(f"... {len(failed)-40} more failures", file=sys.stderr)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
