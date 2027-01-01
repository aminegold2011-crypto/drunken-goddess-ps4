#!/usr/bin/env python3
"""fix12 helper (agent-17): F2 static single-award + MarkFamWon polarity proof.

F2 of the par03 audit is the BustBartender / BustBoth result coin-award question:
how many times does the original game execute
``BP_ChobiCommand_AddCoinBattleWin_C`` for one battle result, and which script
does ``BCS_PlayerProgressSubsystem::MarkFamWon`` select?

This tool is evidence-only (stdlib only, deterministic, no timestamps) and
combines four committed inputs:

  1. ``analysis/gameplay/story_bundle.json`` - 126 decoded EventScripts (runtime
     execution order, conditions, references).  It simulates the decoded
     EventScript VM semantics (recovered CBS If/Switch/Jump/RunScript/Random/
     Weight control flow; bNegate; ctor defaults Op=Equal, Value=1 for omitted
     properties per agent-49's exe proof; native DemoBuild=false at
     0x144d90f80) over the COMPLETE condition space of the four result scripts
     ``CS_Battle_Draw``, ``CS_EVENT_010_00``, ``CS_EVENT_110_00``,
     ``CS_Battle_Win`` and their transitive RunScript closure.  Representative
     value domains are derived automatically from the predicates actually used
     in each closure (truth-vector-equivalence reduction, so the enumeration is
     exhaustive for those predicates, not a sample).

  2. ``reports/evidence/fix12/agent-17/state_probe_f2.json`` - CUE4Parse probe
     of ``GA_MainGameState_BustBartender`` (31 exports / 29 functions) and
     ``BP_ChobiCommand_AddCoinBattleWin_C`` (4 exports / 2 functions): exact
     Kismet statement anchors for the MarkFamWon -> SwitchValue -> RunScriptAsync
     selection, the PopCoin subgraph entry/localcall/binding, and the
     AddCoinBattleWin ExecuteUbergraph call order.

  3. ``reports/evidence/fix12/agent-17/scanrefs_f2_names.json`` - scan-refs of
     9 BustBartender event/handler names across 3672 packages (0 failed).

  4. ``reports/evidence/fix12/agent-17/exe_markfamwon_proof.json`` - derived
     x64 disassembly of the original shipping exe's MarkFamWon implementation
     (0x144e0d530 via thunk 0x144d248f0) proving the return-value polarity.

Scope/limits (reported truthfully in the evidence):
  * Static proof only.  Live original PC / PS4 runtime capture is BLOCKED, so
    this is NOT a runtime PASS and not console evidence.
  * The BustBartender -> CS_EVENT_010_00 / CS_Battle_Win selection comes from
    the probe anchors verified here (corroborated by agent-46's CFG digest).
  * The dynamic caller of ``Start Select Reward Item`` / ``PopCoin`` remains
    unresolved statically (no other package imports those names; see scanrefs).

Usage (from repo root):
  python tools/parity/fix12_agent17_f2_award_reach.py            # write evidence
  python tools/parity/fix12_agent17_f2_award_reach.py --check    # compare bytes
  python tests/parity/test_fix12_agent17_f2_award_reach.py -v
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12.agent17.f2_award_reach/1"

REPO_ROOT = Path(__file__).resolve().parents[2]

PINNED = {
    "story_bundle": {
        "rel": "analysis/gameplay/story_bundle.json",
        "sha256": "07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70",
        "bytes": 3475630,
    },
    "state_probe": {
        "rel": "reports/evidence/fix12/agent-17/state_probe_f2.json",
        "sha256": "6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334",
        "bytes": 250855,
    },
    "scanrefs": {
        "rel": "reports/evidence/fix12/agent-17/scanrefs_f2_names.json",
        "sha256": "127c474d0f8789f0447db2939e45523009a6f4baef7fe959ca73f20eba71a165",
        "bytes": 1494,
    },
    "exe_proof": {
        "rel": "reports/evidence/fix12/agent-17/exe_markfamwon_proof.json",
        "sha256": "59b7ecbbf029dc4067c6fcd797b93fad6e7159814be2b50ef0285e406af5c519",
        "bytes": 20263,
    },
}

DEFAULT_JSON = "reports/evidence/fix12/agent-17/f2_award_reach.json"
DEFAULT_MD = "reports/evidence/fix12/agent-17/f2_award_reach.md"

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064

ADDCOIN_CLASS = "BP_ChobiCommand_AddCoinBattleWin_C"
ENTRY_SCRIPTS = ["CS_Battle_Draw", "CS_EVENT_010_00", "CS_EVENT_110_00", "CS_Battle_Win"]

BOOL_CONDITIONS = {
    "BCS_ChobiCondition_AdvanceConditionMetOnWin": "advance_condition_met_on_win",
    "BCS_ChobiCondition_FamInRoom": "fam_in_room",
    "BCS_ChobiCondition_FamOverkill": "fam_overkill",
    "BCS_ChobiCondition_FamRetreatOnWin": "fam_retreat_on_win",
    "BCS_ChobiCondition_KeyItemSpitOnWin": "key_item_spit_on_win",
    "BCS_ChobiCondition_KeyItemsReturnOnWin": "key_items_return_on_win",
}
INT_CONDITIONS = {
    "BCS_ChobiCondition_CurrentPhase": "current_phase",
    "BCS_ChobiCondition_FamTableLevel": "fam_table_level",
    "BCS_ChobiCondition_GameLevel": "game_level",
    "CBS_Condition_ResultIndex": "result_index",
}
DEMO_CLASS = "BCS_ChobiCondition_DemoBuild"
DEMO_VAR = "demo_build"

COMPARE_OPS = {
    0: "Equal",
    1: "NotEqual",
    2: "Less",
    3: "LessOrEqual",
    4: "Greater",
    5: "GreaterOrEqual",
}


def sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def load_pinned(repo: Path, key: str, overrides: dict | None = None) -> tuple[dict, bytes]:
    spec = PINNED[key]
    path = (overrides or {}).get(key) or (repo / spec["rel"])
    path = Path(path)
    if not path.is_file():
        raise SystemExit(f"missing pinned input {key}: {path}")
    blob = path.read_bytes()
    got = sha256_bytes(blob)
    if len(blob) != spec["bytes"] or got != spec["sha256"]:
        raise SystemExit(
            f"pinned input mismatch for {key} ({path}): "
            f"bytes={len(blob)} (want {spec['bytes']}) sha256={got} (want {spec['sha256']})"
        )
    return spec, blob


# ---------------------------------------------------------------------------
# EventScript simulation
# ---------------------------------------------------------------------------


def _ref_ids(export: dict, key: str) -> list[int]:
    refs = export.get("references") or {}
    out = []
    for item in refs.get(key) or []:
        if isinstance(item, str) and "#" in item:
            out.append(int(item.rsplit("#", 1)[1]))
    return out


def _props(export: dict) -> dict:
    return {p["name"]: p["value"] for p in (export.get("properties") or [])}


def _compare_int(actual: int, op: str, expected: int) -> bool:
    if op == "Equal":
        return actual == expected
    if op == "NotEqual":
        return actual != expected
    if op == "Less":
        return actual < expected
    if op == "LessOrEqual":
        return actual <= expected
    if op == "Greater":
        return actual > expected
    if op == "GreaterOrEqual":
        return actual >= expected
    raise ValueError(f"unknown compare op {op}")


def _parse_op(raw) -> str:
    if raw is None:
        return "Equal"
    if isinstance(raw, int):
        if raw not in COMPARE_OPS:
            raise ValueError(f"unknown ECBS_CompareOp {raw}")
        return COMPARE_OPS[raw]
    if isinstance(raw, str):
        return raw.rsplit("::", 1)[-1]
    raise ValueError(f"bad Op property {raw!r}")


def _cond_op_expected(props: dict) -> tuple[str, int]:
    op = _parse_op(props.get("Op"))
    value = props.get("Value", 1)  # ctor default dword[obj+0x3c] = 1 (agent-49)
    if isinstance(value, bool):
        value = int(value)
    return op, int(value)


class AwardSim:
    """Deterministic summary evaluator over the decoded EventScript bundle.

    A summary is (min_awards, max_awards, sites, anomalies).  For a concrete
    condition environment only Random choices remain nondeterministic; they are
    over-approximated by taking the union of all candidates (min/max range and
    union of executed AddCoinBattleWin sites), so min == max == 1 for every
    environment proves exactly one award for every RNG outcome as well.
    """

    def __init__(self, bundle: dict):
        self.assets = {a["basename"]: a for a in bundle["assets"]}
        self._ex = {
            name: {e["export_index"]: e for e in asset["exports"]}
            for name, asset in self.assets.items()
        }
        self.env: dict = {}
        self.memo: dict = {}
        self.max_call_depth = 8
        self.loops: dict = {}

    # -- loop-region award provenance --------------------------------------

    def _nested_exports(self, asset_name: str, eid: int, seen: set) -> list[int]:
        """All exports recursively reachable through references from eid."""
        if eid in seen:
            return []
        seen.add(eid)
        out = [eid]
        ex = self._ex[asset_name]
        e = ex.get(eid)
        if e is None:
            return out
        for key in ("Conditions", "ThenCommands", "ElseCommands", "Commands", "Cases", "Candidates"):
            for cid in _ref_ids(e, key):
                out.extend(self._nested_exports(asset_name, cid, seen))
        return out

    def _script_closure_addcoin_sites(self, name: str) -> list[str]:
        by = getattr(self, "_closure_addcoin_cache", None)
        if by is None:
            by = self._closure_addcoin_cache = {}
        if name not in by:
            try:
                cl = self.closure(name)
            except ValueError:
                cl = []
            by[name] = self.addcoin_sites(cl)
        return by[name]

    def region_has_addcoin(self, asset_name: str, start_pc: int, end_pc: int) -> tuple[bool, dict]:
        """Check whether root region [start_pc..end_pc] (incl. nested commands
        and RunScript closures) contains any AddCoinBattleWin execution."""
        ex = self._ex[asset_name]
        exec_ids = self.assets[asset_name]["execution_order_export_indices"]
        direct = []
        runscripts = []
        for pc in range(max(0, start_pc), min(len(exec_ids), end_pc + 1)):
            for eid in self._nested_exports(asset_name, exec_ids[pc], set()):
                e = ex.get(eid)
                if e is None:
                    continue
                if e["class_name"] == ADDCOIN_CLASS:
                    direct.append(f"{asset_name}#{eid}@pc{pc}")
                if e["class_name"] == "CBS_Command_RunScript":
                    tgt = self.run_script_target(e)
                    if tgt:
                        sites = self._script_closure_addcoin_sites(tgt)
                        if sites:
                            runscripts.append({"script": tgt, "sites": sites, "from": f"{asset_name}#{eid}@pc{pc}"})
        return bool(direct or runscripts), {"direct": sorted(set(direct)), "via_runscript": runscripts}

    # -- conditions ---------------------------------------------------------

    def eval_condition(self, cond: dict, env: dict) -> bool:
        cls = cond["class_name"]
        props = _props(cond)
        negate = bool(props.get("bNegate", False))
        if cls == DEMO_CLASS:
            # Native 0x144d90f80 always returns false (the env value is fixed
            # False in the primary sweep; the sensitivity sweep varies it).
            raw = bool(env.get(DEMO_VAR, False))
        elif cls in BOOL_CONDITIONS:
            raw = bool(env[BOOL_CONDITIONS[cls]])
        elif cls in INT_CONDITIONS:
            var = INT_CONDITIONS[cls]
            op, expected = _cond_op_expected(props)
            raw = _compare_int(int(env.get(var, 0)), op, expected)
        else:
            raise ValueError(f"unhandled condition class {cls} in {cond.get('name')}")
        return (not raw) if negate else raw

    def eval_conditions(self, asset_name: str, ids: list[int], env: dict) -> bool:
        ex = self._ex[asset_name]
        result = True
        for cid in ids:
            ce = ex.get(cid)
            if ce is None:
                raise ValueError(f"missing condition export {asset_name}#{cid}")
            if not self.eval_condition(ce, env):
                result = False
        return result

    # -- RunScript resolution ----------------------------------------------

    def run_script_target(self, export: dict) -> str | None:
        props = _props(export)
        script = props.get("Script")
        if isinstance(script, dict):
            path = (
                script.get("instanced_struct", {})
                .get("properties", {})
                .get("Path")
            )
            if isinstance(path, str) and path:
                return path.rsplit(".", 1)[-1].rsplit("/", 1)[-1]
        target = (export.get("script_target") or {}).get("target_script_id")
        if isinstance(target, str):
            for name in self.assets:
                if name.lower() == target.lower():
                    return name
        return None

    # -- summary algebra ----------------------------------------------------

    @staticmethod
    def zero():
        return (0, 0, frozenset(), frozenset())

    @staticmethod
    def add(a, b):
        return (
            a[0] + b[0],
            a[1] + b[1],
            a[2] | b[2],
            a[3] | b[3],
        )

    @staticmethod
    def alt(dst: dict, target, summary):
        cur = dst.get(target)
        if cur is None:
            dst[target] = summary
            return
        dst[target] = (
            min(cur[0], summary[0]),
            max(cur[1], summary[1]),
            cur[2] | summary[2],
            cur[3] | summary[3],
        )

    # -- evaluators ---------------------------------------------------------

    def run_seq(self, asset_name: str, ids: list[int], stack: tuple) -> dict:
        res = {None: self.zero()}
        for cid in ids:
            nxt = {}
            for t, s in res.items():
                if t is not None:
                    self.alt(nxt, t, s)
                    continue
                for t2, s2 in self.cmd_outcomes(asset_name, cid, stack).items():
                    self.alt(nxt, t2, self.add(s, s2))
            res = nxt
        return res

    def cmd_outcomes(self, asset_name: str, cid: int, stack: tuple) -> dict:
        ex = self._ex[asset_name]
        e = ex.get(cid)
        if e is None:
            return {None: (0, 0, frozenset(), frozenset([f"missing_export:{asset_name}#{cid}"]))}
        cls = e["class_name"]
        props = _props(e)
        if cls == "CBS_Command_Jump":
            targets = props.get("TargetPath") or []
            if not targets or "Index" not in targets[0]:
                return {None: (0, 0, frozenset(), frozenset([f"jump_no_target:{asset_name}#{cid}"]))}
            return {int(targets[0]["Index"]): self.zero()}
        if cls == "CBS_Command_If":
            conds = _ref_ids(e, "Conditions")
            taken = self.eval_conditions(asset_name, conds, self.env)
            key = "ThenCommands" if taken else "ElseCommands"
            return self.run_seq(asset_name, _ref_ids(e, key), stack)
        if cls == "CBS_Command_Switch":
            for case_id in _ref_ids(e, "Cases"):
                ce = ex.get(case_id)
                if ce is None:
                    return {None: (0, 0, frozenset(), frozenset([f"missing_case:{asset_name}#{cid}"]))}
                if self.eval_conditions(asset_name, _ref_ids(ce, "Conditions"), self.env):
                    return self.run_seq(asset_name, _ref_ids(ce, "Commands"), stack)
            return {None: self.zero()}
        if cls == "CBS_Command_Random":
            candidates = _ref_ids(e, "Candidates")
            if not candidates:
                return {None: (0, 0, frozenset(), frozenset([f"random_no_candidates:{asset_name}#{cid}"]))}
            out = {}
            for cand_id in candidates:
                ce = ex.get(cand_id)
                if ce is None:
                    self.alt(out, None, (0, 0, frozenset(), frozenset([f"missing_candidate:{asset_name}#{cid}#{cand_id}"])))
                    continue
                cmds = _ref_ids(ce, "Commands")
                for t, s in self.run_seq(asset_name, cmds, stack).items():
                    self.alt(out, t, s)
            return out
        if cls == "CBS_Command_Weight":
            return self.run_seq(asset_name, _ref_ids(e, "Commands"), stack)
        if cls == "CBS_Command_RunScript":
            target = self.run_script_target(e)
            if not target or target not in self.assets:
                return {None: (0, 0, frozenset(), frozenset([f"runscript_unresolved:{asset_name}#{cid}"]))}
            if target in stack:
                return {None: (0, 0, frozenset(), frozenset([f"runscript_recursion:{target}"]))}
            if len(stack) > self.max_call_depth:
                return {None: (0, 0, frozenset(), frozenset([f"runscript_depth:{target}"]))}
            sub = self.run_from(target, 0, stack + (target,))
            out = {}
            for t, s in sub.items():
                if t is not None:
                    self.alt(out, None, (0, 0, s[2], s[3] | frozenset([f"runscript_jump_leak:{target}->{t}"])))
                else:
                    self.alt(out, None, s)
            return out
        if cls == ADDCOIN_CLASS:
            site = f"{asset_name}#{cid}"
            return {None: (1, 1, frozenset([site]), frozenset())}
        # Comment/Label and every other command have zero award effect here.
        return {None: self.zero()}

    def run_from(self, asset_name: str, pc: int, stack: tuple) -> dict:
        key = (asset_name, pc, stack)
        if key in self.memo:
            return self.memo[key]
        asset = self.assets[asset_name]
        exec_ids = asset["execution_order_export_indices"]
        n = len(exec_ids)
        if pc >= n:
            self.memo[key] = {None: self.zero()}
            return self.memo[key]
        out = {}
        for t, s in self.cmd_outcomes(asset_name, exec_ids[pc], stack).items():
            nxt = pc + 1 if t is None else t
            if nxt <= pc:
                # Backward jump = event wait loop driven by external player
                # input (e.g. CS_EVENT_230_00 wait-select-glass loop at pc97
                # -> label pc75 while ResultIndex==2).  With the condition
                # environment fixed, the loop cannot be exited by the script
                # itself; it either repeats until the external value changes
                # or yields.  For award reachability it is safe to stop here
                # iff the loop region and every RunScript closure inside it
                # contain no AddCoinBattleWin export.
                productive, provenance = self.region_has_addcoin(asset_name, nxt, pc)
                te = self._ex[asset_name].get(exec_ids[nxt]) if 0 <= nxt < n else None
                target_label = _props(te).get("Name") if te and te["class_name"] == "CBS_Command_Label" else None
                key = f"{asset_name}@{pc}->{nxt}"
                self.loops[key] = {
                    "asset": asset_name,
                    "from_pc": pc,
                    "to_pc": nxt,
                    "target_class": te["class_name"] if te else None,
                    "target_label": target_label,
                    "region_has_addcoin": productive,
                    "region_provenance": provenance,
                }
                if productive:
                    self.alt(
                        out,
                        None,
                        (0, 0, s[2], s[3] | frozenset([f"productive_backward_jump:{key}"])),
                    )
                else:
                    # Non-productive loop: script execution can end here (or
                    # spin) without any further award; zero additional award.
                    self.alt(out, None, s)
                continue
            if nxt >= n:
                self.alt(out, None, s)
                continue
            cont = self.run_from(asset_name, nxt, stack)
            for t2, s2 in cont.items():
                if t2 is not None:
                    self.alt(out, None, (0, 0, s[2] | s2[2], s[3] | s2[3] | frozenset([f"sub_jump_leak:{asset_name}"]) ))
                else:
                    self.alt(out, None, self.add(s, s2))
        # all root-frame outcomes collapse onto None
        collapsed = None
        for _t, s in out.items():
            if collapsed is None:
                collapsed = s
            else:
                collapsed = (min(collapsed[0], s[0]), max(collapsed[1], s[1]), collapsed[2] | s[2], collapsed[3] | s[3])
        if collapsed is None:
            collapsed = self.zero()
        self.memo[key] = {None: collapsed}
        return self.memo[key]

    def validate_asset(self, asset_name: str) -> dict:
        asset = self.assets[asset_name]
        ex = self._ex[asset_name]
        exec_ids = asset["execution_order_export_indices"]
        n = len(exec_ids)
        jumps = 0
        bad = []
        for e in asset["exports"]:
            if e["class_name"] != "CBS_Command_Jump":
                continue
            jumps += 1
            props = _props(e)
            label = props.get("Label")
            targets = props.get("TargetPath") or []
            t = int(targets[0]["Index"]) if targets and "Index" in targets[0] else None
            ok = False
            got_label = None
            if t is not None and 0 <= t < n:
                te = ex.get(exec_ids[t])
                if te is not None and te["class_name"] == "CBS_Command_Label":
                    got_label = _props(te).get("Name")
                    ok = (got_label == label)
            if not ok:
                bad.append(
                    {"export_index": e["export_index"], "target_index": t, "label": label, "target_label": got_label}
                )
        runscripts = 0
        unresolved = []
        for e in asset["exports"]:
            if e["class_name"] == "CBS_Command_RunScript":
                runscripts += 1
                target = self.run_script_target(e)
                if not target or target not in self.assets:
                    unresolved.append({"export_index": e["export_index"], "target": target})
        return {
            "asset": asset_name,
            "exports": len(asset["exports"]),
            "execution_order_len": n,
            "jumps": jumps,
            "jump_label_mismatches": bad,
            "runscripts": runscripts,
            "unresolved_runscripts": unresolved,
        }

    def closure(self, root: str) -> list[str]:
        seen = []
        todo = [root]
        while todo:
            name = todo.pop()
            if name in seen:
                continue
            if name not in self.assets:
                raise ValueError(f"missing script {name}")
            seen.append(name)
            ex = self._ex[name]
            for e in self.assets[name]["exports"]:
                if e["class_name"] == "CBS_Command_RunScript":
                    target = self.run_script_target(e)
                    if not target:
                        continue
                    todo.append(target)
        return sorted(seen)

    def addcoin_sites(self, names: list[str]) -> list[str]:
        sites = []
        for name in names:
            exec_ids = self.assets[name]["execution_order_export_indices"]
            ex = self._ex[name]
            for pc, eid in enumerate(exec_ids):
                e = ex[eid]
                if e["class_name"] == ADDCOIN_CLASS:
                    sites.append(f"{name}#{eid}|pc={pc}")
            # nested AddCoin exports (not in root order) are reported too
            for e in self.assets[name]["exports"]:
                if e["class_name"] == ADDCOIN_CLASS and e["export_index"] not in exec_ids:
                    sites.append(f"{name}#{e['export_index']}|nested")
        return sorted(set(sites))


def collect_predicates(sim: AwardSim, names: list[str]) -> dict:
    """Discover condition variables and predicates used across a closure."""
    preds: dict = {}
    for name in names:
        ex = sim._ex[name]
        for e in sim.assets[name]["exports"]:
            cls = e["class_name"]
            if "Condition" not in cls:
                continue
            props = _props(e)
            if cls == DEMO_CLASS:
                var, pred = DEMO_VAR, "bool"
            elif cls in BOOL_CONDITIONS:
                var, pred = BOOL_CONDITIONS[cls], "bool"
            elif cls in INT_CONDITIONS:
                var = INT_CONDITIONS[cls]
                op, expected = _cond_op_expected(props)
                pred = f"{op}:{expected}"
            else:
                raise ValueError(f"unhandled condition class {cls} in {name}#{e['export_index']}")
            bucket = preds.setdefault(var, {"kind": "bool" if pred == "bool" else "int", "predicates": set(), "occurrences": 0})
            bucket["predicates"].add(pred)
            bucket["occurrences"] += 1
    out = {}
    for var in sorted(preds):
        b = preds[var]
        out[var] = {
            "kind": b["kind"],
            "predicates": sorted(b["predicates"]),
            "occurrences": b["occurrences"],
        }
    return out


def representative_domain(var: str, preds: dict) -> list:
    if preds["kind"] == "bool":
        return [False, True]
    constants = []
    for p in preds["predicates"]:
        op, expected = p.split(":")
        constants.append(int(expected))
    candidates = set([0, 1])
    for c in constants:
        for v in (c - 1, c, c + 1):
            if v >= 0:
                candidates.add(v)
    parsed = []
    for p in preds["predicates"]:
        op, expected = p.split(":")
        parsed.append((op, int(expected)))
    seen = {}
    for value in sorted(candidates):
        truth = tuple(_compare_int(value, op, exp) for op, exp in parsed)
        if truth not in seen:
            seen[truth] = value
    return [seen[t] for t in sorted(seen, key=lambda k: seen[k])]


def enumerate_envs(domains: dict) -> list[dict]:
    keys = sorted(domains)
    envs = []
    for combo in itertools.product(*(domains[k] for k in keys)):
        envs.append(dict(zip(keys, combo)))
    return envs


SITE_CLASSIFIERS = {
    "CS_Battle_Win": (
        "game_level == 3 and key_items_return_on_win and fam_overkill",
        lambda e: e["game_level"] == 3 and e["key_items_return_on_win"] and e["fam_overkill"],
    ),
    "CS_EVENT_110_00": ("fam_overkill", lambda e: e["fam_overkill"]),
    "CS_Battle_Draw": ("True (always)", lambda e: True),
    "CS_EVENT_010_00": ("True (always)", lambda e: True),
}


def sweep_script(sim: AwardSim, entry: str, demo_values: list[bool] | None = None) -> dict:
    closure = sim.closure(entry)
    preds = collect_predicates(sim, closure)
    domains = {}
    for var, meta in preds.items():
        if var == DEMO_VAR:
            domains[var] = [False] if demo_values is None else list(demo_values)
        else:
            domains[var] = representative_domain(var, meta)
    envs = enumerate_envs(domains)
    sim.loops = {}
    counts: dict = {}
    site_sets: dict = {}
    anomalies: dict = {}
    witnesses: dict = {}
    cls_name, cls_fn = SITE_CLASSIFIERS.get(entry, (None, None))
    site_by_pred: dict = {}
    overall_min = None
    overall_max = None
    for env in envs:
        sim.env = env
        sim.memo = {}
        res = sim.run_from(entry, 0, (entry,))[None]
        mn, mx, sites, anoms = res
        overall_min = mn if overall_min is None else min(overall_min, mn)
        overall_max = mx if overall_max is None else max(overall_max, mx)
        ck = f"{mn}..{mx}"
        counts[ck] = counts.get(ck, 0) + 1
        sk = "+".join(sorted(sites)) if sites else "none"
        site_sets[sk] = site_sets.get(sk, 0) + 1
        if cls_fn is not None:
            cell = site_by_pred.setdefault(sk, {"True": 0, "False": 0})
            cell["True" if cls_fn(env) else "False"] += 1
        for a in sorted(anoms):
            anomalies[a] = anomalies.get(a, 0) + 1
        wk = ck + "|" + sk
        if wk not in witnesses:
            witnesses[wk] = dict(env)
    # closure validation (jump label integrity + RunScript resolution)
    validation = [sim.validate_asset(n) for n in closure]
    jump_total = sum(v["jumps"] for v in validation)
    jump_bad = sum(len(v["jump_label_mismatches"]) for v in validation)
    rs_total = sum(v["runscripts"] for v in validation)
    rs_bad = sum(len(v["unresolved_runscripts"]) for v in validation)
    return {
        "entry": entry,
        "closure": closure,
        "closure_size": len(closure),
        "addcoin_sites_in_closure": sim.addcoin_sites(closure),
        "condition_variables": preds,
        "domains": domains,
        "domain_sizes": {k: len(v) for k, v in domains.items()},
        "environments_evaluated": len(envs),
        "award_count_range_distribution": dict(sorted(counts.items())),
        "award_site_set_distribution": dict(sorted(site_sets.items())),
        "site_set_vs_predicate": (
            {
                "predicate": cls_name,
                "table": {k: site_by_pred[k] for k in sorted(site_by_pred)},
                "exact": all(
                    not (cell["True"] > 0 and cell["False"] > 0)
                    for cell in site_by_pred.values()
                ),
            }
            if cls_fn is not None
            else None
        ),
        "anomalies": dict(sorted(anomalies.items())),
        "event_loops": {k: sim.loops[k] for k in sorted(sim.loops)},
        "overall_min_awards": overall_min,
        "overall_max_awards": overall_max,
        "witness_environments": {k: witnesses[k] for k in sorted(witnesses)},
        "closure_validation": {
            "jumps_checked": jump_total,
            "jump_label_mismatches": jump_bad,
            "runscripts_checked": rs_total,
            "unresolved_runscripts": rs_bad,
            "assets": validation,
        },
        "demo_build_mode": "fixed_false_native" if demo_values is None else "sensitivity:" + ",".join(str(v) for v in demo_values),
    }


def analyze_story_bundle(bundle: dict) -> dict:
    sim = AwardSim(bundle)
    primary = {}
    for entry in ENTRY_SCRIPTS:
        primary[entry] = sweep_script(sim, entry)
    sensitivity_win = sweep_script(sim, "CS_Battle_Win", demo_values=[False, True])
    # Global jump/RunScript structure counts (context; not limited to closure)
    all_assets = sim.assets
    global_jumps = 0
    global_bad = []
    for name in sorted(all_assets):
        v = sim.validate_asset(name)
        global_jumps += v["jumps"]
        for bad in v["jump_label_mismatches"]:
            global_bad.append({"asset": name, **bad})
    global_runscripts = sum(
        1
        for a in bundle["assets"]
        for e in a["exports"]
        if e["class_name"] == "CBS_Command_RunScript"
    )
    global_unresolved = []
    for name in sorted(all_assets):
        v = sim.validate_asset(name)
        for u in v["unresolved_runscripts"]:
            global_unresolved.append({"asset": name, **u})
    return {
        "schema_source": {
            "bundle_schema": bundle.get("schema"),
            "decoded_sha256": (bundle.get("source") or {}).get("decoded_sha256"),
            "scripts": (bundle.get("counts") or {}).get("scripts"),
            "condition_classes": (bundle.get("counts") or {}).get("condition_classes"),
        },
        "semantics": {
            "source": "src/story/src/vm.cpp + src/story/src/recovered_cbs_control.cpp + src/gameplay/story_script_runner.cpp",
            "if": "AND over Conditions; empty Conditions == true; empty/missing branch list is a no-op",
            "switch": "cases in order; first Case whose Conditions AND true (empty Conditions match) executes its Commands; no match continues at pc+1",
            "jump": "TargetPath[0].Index is the root execution_order index of a CBS_Command_Label with matching Name; unwinds nested frames",
            "run_script": "resolves Script.Path basename; executes target script to completion inside the same call; recursion/depth guarded",
            "random_weight": "Random explores the union of all Weight candidate Commands (over-approximates RNG); Weight executes its Commands",
            "conditions": "Op absent => Equal; Value absent => 1 (exe ctor default, agent-49 evidence / docs U17); bNegate applied after raw predicate; DemoBuild native raw=false at 0x144d90f80 (fixed False in primary sweep, varied in sensitivity sweep)",
            "addcoin": f"{ADDCOIN_CLASS} yields exactly one award per execution; nested frames and all Random candidates included",
            "backward_jump_loops": "A backward Jump (target index <= current pc) is an external-input wait loop; it terminates the simulated script with zero further awards iff the loop region and all RunScript closures inside it contain no AddCoinBattleWin export (non-productive), otherwise it is flagged as a productive_backward_jump anomaly. No loop in the four F2 closures is productive.",
        },
        "entries": primary,
        "sensitivity_demo_build_true_false_CS_Battle_Win": sensitivity_win,
        "global_structure": {
            "scripts": len(bundle["assets"]),
            "jump_targets": global_jumps,
            "jump_label_mismatches": global_bad,
            "runscripts": global_runscripts,
            "resolved_runscripts": global_runscripts - len(global_unresolved),
            "unresolved_runscripts": global_unresolved,
        },
    }


# ---------------------------------------------------------------------------
# BustBartender + AddCoinBattleWin Kismet anchor verification
# ---------------------------------------------------------------------------


def _stmt_offsets(stmts: list[str]) -> dict:
    by_off = {}
    for s in stmts:
        m = re.match(r"[^@]*@(\d+)", s)
        if m:
            by_off[int(m.group(1))] = s
    return by_off


def _function_entries(asset: dict, ue_name: str) -> tuple[dict, dict]:
    name_to_entry = {}
    entry_to_names: dict = {}
    for e in asset["exports"]:
        if e.get("export_type") != "Function" or e["name"] == ue_name:
            continue
        txt = "\n".join(e.get("kismet") or [])
        m = re.search(r"EX_IntConst\(Value=(\d+)\)", txt)
        if m:
            off = int(m.group(1))
            name_to_entry[e["name"]] = off
            entry_to_names.setdefault(off, []).append(e["name"])
    return name_to_entry, entry_to_names


def analyze_probe(probe: dict) -> dict:
    assets = probe["assets"]
    bust = next(a for a in assets if "GA_MainGameState_BustBartender" in a.get("package", ""))
    add = next(a for a in assets if "BP_ChobiCommand_AddCoinBattleWin" in a.get("package", ""))
    ue_exp = next(
        e for e in bust["exports"]
        if e.get("export_type") == "Function" and e["name"].startswith("ExecuteUbergraph")
    )
    stmts = ue_exp["kismet"]
    by_off = _stmt_offsets(stmts)
    name_to_entry, entry_to_names = _function_entries(bust, ue_exp["name"])
    checks = []

    def check(name, ok, detail):
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    def stmt(off):
        return by_off.get(off, "")

    # --- selection anchors ---
    s4349 = stmt(4349)
    check(
        "markfamwon_call_4349",
        "BCS_PlayerProgressSubsystem:MarkFamWon" in s4349
        and s4349.startswith("EX_LetBool")
        and "CallFunc_MarkFamWon_ReturnValue" in s4349,
        {"offset": 4349, "callee": "BCS_PlayerProgressSubsystem:MarkFamWon", "return_var": "CallFunc_MarkFamWon_ReturnValue"},
    )
    s4391 = stmt(4391)
    check(
        "markfamwon_to_switch_index_4391",
        "Assignment=EX_LocalVariable(Variable={New:{Path:[CallFunc_MarkFamWon_ReturnValue]" in s4391
        and "Variable=EX_LocalVariable(Variable={New:{Path:[Temp_bool_Variable]" in s4391,
        {"offset": 4391, "copy": "CallFunc_MarkFamWon_ReturnValue -> Temp_bool_Variable"},
    )

    def parse_script_assign(off):
        s = stmt(off)
        m = re.search(
            r"Assignment=EX_ObjectConst\(Value=CBS_ScriptAsset'([^']+)'\) "
            r"Variable=EX_LocalVariable\(Variable=\{New:\{Path:\[([^\]]+)\]",
            s,
        )
        if not m:
            return {"offset": off, "path": None, "var": None, "basename": None}
        path, var = m.group(1), m.group(2)
        return {"offset": off, "path": path, "var": var, "basename": path.rsplit("/", 1)[-1].split(".")[0]}

    a4410 = parse_script_assign(4410)
    a4429 = parse_script_assign(4429)
    check(
        "script_literal_4410",
        a4410["basename"] == "CS_EVENT_010_00" and a4410["var"] == "Temp_object_Variable_1",
        a4410,
    )
    check(
        "script_literal_4429",
        a4429["basename"] == "CS_Battle_Win" and a4429["var"] == "Temp_object_Variable_2",
        a4429,
    )

    s4546 = stmt(4546)
    m_false = re.search(
        r"CaseIndexValueTerm:EX_False\(\) CaseTerm:EX_LocalVariable\(Variable=\{New:\{Path:\[([^\]]+)\]",
        s4546,
    )
    m_true = re.search(
        r"CaseIndexValueTerm:EX_True\(\) CaseTerm:EX_LocalVariable\(Variable=\{New:\{Path:\[([^\]]+)\]",
        s4546,
    )
    m_index = re.search(
        r"IndexTerm=EX_LocalVariable\(Variable=\{New:\{Path:\[([^\]]+)\]", s4546
    )
    var_to_script = {a4410["var"]: a4410["basename"], a4429["var"]: a4429["basename"]}
    false_var = m_false.group(1) if m_false else None
    true_var = m_true.group(1) if m_true else None
    index_var = m_index.group(1) if m_index else None
    mapping = {
        "markfamwon_true_selects": var_to_script.get(true_var),
        "markfamwon_false_selects": var_to_script.get(false_var),
    }
    check(
        "runscriptasync_switch_4546",
        "CBS_AsyncAction_RunScript:RunScriptAsync" in s4546
        and "EX_SwitchValue" in s4546
        and index_var == "Temp_bool_Variable"
        and mapping["markfamwon_true_selects"] == "CS_EVENT_010_00"
        and mapping["markfamwon_false_selects"] == "CS_Battle_Win",
        {
            "offset": 4546,
            "call": "CBS_AsyncAction_RunScript:RunScriptAsync",
            "index_term": index_var,
            "case_false_var": false_var,
            "case_true_var": true_var,
            **mapping,
        },
    )
    s4631 = stmt(4631)
    check(
        "runscriptasync_result_isvalid_4631",
        "KismetSystemLibrary:IsValid" in s4631 and "CallFunc_RunScriptAsync_ReturnValue" in s4631,
        {"offset": 4631, "note": "follow-on IsValid(RunScriptAsync return); the RunScriptAsync call itself is at @4546"},
    )

    # --- PopCoin subgraph ---
    pop_entry = name_to_entry.get("PopCoin")
    start_reward_entry = name_to_entry.get("Start Select Reward Item")
    pop_export = next(e for e in bust["exports"] if e.get("name") == "PopCoin" and e.get("export_type") == "Function")
    check(
        "popcoin_export_entry",
        pop_entry == 8364 and pop_export["export_index"] == 23 and start_reward_entry == 7302,
        {"popcoin_export_index": pop_export["export_index"], "popcoin_entry": pop_entry, "start_select_reward_item_entry": start_reward_entry},
    )
    tok_8364 = [off for off, s in by_off.items() if re.search(r"\b8364\b", s)]
    funcs_to_8364 = []
    for e in bust["exports"]:
        if e.get("export_type") == "Function" and e["name"] != ue_exp["name"]:
            txt = "\n".join(e.get("kismet") or [])
            if "EX_IntConst(Value=8364)" in txt:
                funcs_to_8364.append(e["name"])
    check(
        "popcoin_entry_not_jumped_to",
        tok_8364 == [8364] and funcs_to_8364 == ["PopCoin"],
        {"statements_mentioning_8364": tok_8364, "function_exports_entering_8364": funcs_to_8364},
    )
    popcoin_calls = [
        (off, s) for off, s in by_off.items() if "VirtualFunctionName=PopCoin" in s
    ]
    owner_entry = None
    owner_names = []
    if popcoin_calls:
        call_off = popcoin_calls[0][0]
        le = [o for o in entry_to_names if o <= call_off]
        owner_entry = max(le) if le else None
        owner_names = entry_to_names.get(owner_entry, []) if owner_entry is not None else []
    ev344_names = [n for n in name_to_entry if n.startswith("EventReceived_344672")]
    check(
        "popcoin_localcall_only_5828",
        len(popcoin_calls) == 1
        and popcoin_calls[0][0] == 5828
        and owner_entry == 5625
        and any(n.startswith("EventReceived_344672") for n in owner_names),
        {
            "localcall_offsets": [off for off, _ in popcoin_calls],
            "owner_function_entry": owner_entry,
            "owner_function_names": owner_names,
            "next_function_entry": min(o for o in entry_to_names if o > 5828) if any(o > 5828 for o in entry_to_names) else None,
        },
    )
    bind_calls = [
        off for off, s in by_off.items()
        if s.startswith("EX_BindDelegate") and "FunctionName=EventReceived_344672" in s
    ]
    s7332 = stmt(7332)
    s7312 = stmt(7312)
    tok_7302 = [off for off, s in by_off.items() if re.search(r"\b7302\b", s)]
    reward_item_calls = [
        off for off, s in by_off.items() if "VirtualFunctionName=Start Select Reward Item" in s
    ]
    check(
        "eventreceived_344672_binding_7422",
        bind_calls == [7422]
        and "AbilityTask_WaitGameplayEvent:WaitGameplayEvent" in s7332
        and "bacchus.event.skillitem.selected" in s7332.lower()
        and "PushingAddress=7332" in s7312
        and tok_7302 == [7302]
        and reward_item_calls == [],
        {
            "bind_delegate_offsets": bind_calls,
            "wait_event_offset": 7332,
            "event_tag": "Bacchus.Event.SkillItem.Selected",
            "pushed_continuation_7312": "PushingAddress=7332",
            "statements_mentioning_7302": tok_7302,
            "localcalls_to_start_select_reward_item": reward_item_calls,
            "event_export_names": ev344_names,
        },
    )
    # PopCoin body first statements (proves reward UI + latent delay resume path)
    s8518 = stmt(8518)
    check(
        "popcoin_delay_resume_8518",
        "EX_SkipOffsetConst(Value=1536)" in s8518 and "EX_FloatConst(Value=0.5)" in s8518,
        {"offset": 8518, "delay_seconds": 0.5, "resume_offset": 1536},
    )
    s8364 = stmt(8364)
    s8375 = stmt(8375)
    s8482 = stmt(8482)
    body_ok = (
        "EX_SetArray" in s8364
        and "CallFunc_GetAllWidgetsOfClass_FoundWidgets" in s8364
        and "Elements=[]" in s8364
        and "WidgetBlueprintLibrary:GetAllWidgetsOfClass" in s8375
        and "WB_MainGame.WB_MainGame_C" in s8375
        and "EX_ObjectConst(Value=WidgetBlueprintGeneratedClass" in s8375
        and "VirtualFunctionName=Pop Coin UI" in s8482
    )
    check(
        "popcoin_body_8364_widget_lookup",
        body_ok,
        {
            "offset": 8364,
            "statements": [8364, 8375, 8482],
            "widget_class": "WB_MainGame_C",
            "note": "@8364 clears FoundWidgets; @8375 GetAllWidgetsOfClass(WB_MainGame_C); @8482 local virtual Pop Coin UI",
        },
    )

    # --- AddCoinBattleWin command ---
    add_ue = next(
        e for e in add["exports"]
        if e.get("export_type") == "Function" and e["name"].startswith("ExecuteUbergraph")
    )
    add_stmts = add_ue["kismet"]
    add_by_off = _stmt_offsets(add_stmts)
    s56 = add_by_off.get(56, "")
    s136 = add_by_off.get(136, "")
    s26 = add_by_off.get(26, "")
    s346 = add_by_off.get(346, "")
    addcoin_stmts = [off for off, s in add_by_off.items() if "BCS_PlayerProgressSubsystem:AddCoin" in s]
    check(
        "addcoinbattlewin_execute_order",
        len(add_stmts) == 18
        and "BCS_MainGameSubsystem:CalcVictoryCoinReward" in s56
        and "BCS_PlayerProgressSubsystem:AddCoin" in s136
        and "CallFunc_CalcVictoryCoinReward_ReturnValue" in s136
        and addcoin_stmts == [136]
        and "GetWorldSubsystem" in s26
        and "EX_FloatConst(Value=0.5)" in s346
        and "EX_SkipOffsetConst(Value=26)" in s346,
        {
            "exports": add["export_count"],
            "ubergraph_export_index": add_ue["export_index"],
            "statement_count": len(add_stmts),
            "reached_by_entry_182": any("EX_IntConst(Value=182)" in "\n".join(e.get("kismet") or []) for e in add["exports"] if e.get("export_type") == "Function" and e["name"] == "Execute"),
            "delay_0.5_resume_offset": 26,
            "calc_victory_coin_reward_offset": 56,
            "add_coin_offset": 136,
            "add_coin_call_sites": addcoin_stmts,
        },
    )
    all_pass = all(c["pass"] for c in checks)
    return {
        "probe": {
            "schema": probe.get("schema"),
            "tool": probe.get("tool"),
            "cue4parse_version": probe.get("cue4parse_version"),
            "loaded_count": probe.get("loaded_count"),
            "failed_count": probe.get("failed_count"),
            "mappings_source": (probe.get("mappings") or {}).get("source"),
        },
        "bustbartender": {
            "package": bust.get("package"),
            "export_count": bust.get("export_count"),
            "function_count": bust.get("function_count"),
            "execute_ubergraph_export_index": ue_exp["export_index"],
            "execute_ubergraph_statements": len(stmts),
            "function_entries": {
                k: name_to_entry[k]
                for k in [
                    "Bust",
                    "K2_ActivateAbility",
                    "PopCoin",
                    "Start Select Reward Item",
                    "Wait Item Select",
                    "Wait Check Unhover",
                    "Restart Check Unhover",
                    "After Reject",
                    "Choise Get Special Item",
                    "OnSelectDrinkCoutinue",
                    "OnSelectGoOutBar",
                ]
                if k in name_to_entry
            },
            "eventreceived_344672_entry": name_to_entry.get(ev344_names[0]) if ev344_names else None,
            "markfamwon_selection": mapping,
            "checks": checks,
            "all_checks_pass": all_pass,
        },
        "addcoinbattlewin": {
            "package": add.get("package"),
            "export_count": add.get("export_count"),
            "function_count": add.get("function_count"),
            "ubergraph_export_index": add_ue["export_index"],
            "statement_count": len(add_stmts),
            "add_coin_offsets": addcoin_stmts,
        },
    }


# ---------------------------------------------------------------------------
# scanrefs corroboration
# ---------------------------------------------------------------------------


def analyze_scanrefs(scan: dict) -> dict:
    matches = scan.get("matches") or []
    by_file = {m["file"]: m for m in matches}
    bust_file = "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"
    bust = by_file.get(bust_file, {})
    expected_names = sorted([
        "After Reject", "Choise Get Special Item", "OnSelectDrinkCoutinue",
        "OnSelectGoOutBar", "PopCoin", "Restart Check Unhover",
        "Start Select Reward Item", "Wait Check Unhover", "Wait Item Select",
    ])
    checks = []
    checks.append({
        "name": "scan_coverage",
        "pass": scan.get("packages_scanned") == 3672
        and scan.get("packages_failed") == 0
        and scan.get("matching_packages") == 3
        and len(matches) == 3,
        "detail": {
            "packages_scanned": scan.get("packages_scanned"),
            "packages_failed": scan.get("packages_failed"),
            "matching_packages": scan.get("matching_packages"),
            "pattern_names": len((scan.get("pattern") or "").split("|")),
        },
    })
    checks.append({
        "name": "bustbartender_all_nine_names",
        "pass": sorted(bust.get("matched_names") or []) == expected_names
        and (bust.get("matched_imports") or []) == [],
        "detail": {"matched_names": sorted(bust.get("matched_names") or []), "matched_imports": bust.get("matched_imports") or []},
    })
    other = [m for m in matches if m["file"] != bust_file]
    checks.append({
        "name": "no_external_imports_of_handler_names",
        "pass": all((m.get("matched_imports") or []) == [] for m in matches)
        and all(sorted(m.get("matched_names") or []) == ["PopCoinUI"] for m in other)
        and len(other) == 2,
        "detail": [
            {"file": m["file"], "matched_names": sorted(m.get("matched_names") or []), "matched_exports": m.get("matched_exports") or [], "matched_imports": m.get("matched_imports") or []}
            for m in sorted(matches, key=lambda x: x["file"])
        ],
    })
    return {
        "schema": scan.get("schema"),
        "pattern": scan.get("pattern"),
        "packages_scanned": scan.get("packages_scanned"),
        "packages_failed": scan.get("packages_failed"),
        "matching_packages": scan.get("matching_packages"),
        "matches": [
            {"file": m["file"], "matched_names": sorted(m.get("matched_names") or []), "matched_exports": m.get("matched_exports") or [], "matched_imports": m.get("matched_imports") or []}
            for m in sorted(matches, key=lambda x: x["file"])
        ],
        "checks": checks,
        "all_checks_pass": all(c["pass"] for c in checks),
    }


# ---------------------------------------------------------------------------
# Original-exe MarkFamWon polarity proof
# ---------------------------------------------------------------------------


def analyze_exe_proof(proof: dict) -> dict:
    checks = []

    def check(name, ok, detail):
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    exe = proof.get("exe") or {}
    check(
        "exe_identity",
        exe.get("sha256") == EXE_SHA256 and exe.get("size_bytes") == EXE_BYTES and exe.get("image_base") == "0x140000000",
        {"sha256": exe.get("sha256"), "size_bytes": exe.get("size_bytes"), "image_base": exe.get("image_base")},
    )
    hits = proof.get("name_string_hits") or []
    check(
        "single_markfamwon_ascii_hit",
        len(hits) == 1 and hits[0].get("va_hex") == "0x1478e2c00" and hits[0].get("full_string") == "MarkFamWon",
        [{"file_offset": h.get("file_offset"), "va_hex": h.get("va_hex"), "full_string": h.get("full_string")} for h in hits],
    )
    pairs = proof.get("table_pairs") or {}
    p1 = pairs.get("pair1_getter") or {}
    p2 = pairs.get("pair2_thunk") or {}
    check(
        "fname_table_pairs",
        p1.get("name_ptr_va_hex") == "0x1478e2c00"
        and p1.get("function_ptr_va_hex") == "0x144d041f0"
        and p2.get("name_ptr_va_hex") == "0x1478e2c00"
        and p2.get("function_ptr_va_hex") == "0x144d248f0",
        {"pair1": p1, "pair2": p2},
    )
    thunk_calls = proof.get("thunk_call_targets") or []
    check(
        "thunk_calls_impl_0x144e0d530",
        len(thunk_calls) == 1
        and thunk_calls[0].get("target_hex") == "0x144e0d530"
        and thunk_calls[0].get("is_impl_0x144e0d530") is True
        and (proof.get("direct_call_sites_to_impl") or []) == [],
        {"thunk_call_targets": thunk_calls, "direct_call_sites_to_impl": proof.get("direct_call_sites_to_impl")},
    )
    anchors = proof.get("anchors") or {}
    impl = (anchors.get("impl_MarkFamWon_0x144e0d530") or {}).get("disassembly") or []
    by_va = {i["va"]: i for i in impl}
    key_insns = {
        "save_ptr_load_0x144e0d53a": ("mov", "rbx, qword ptr [rcx + 0x3d8]"),
        "save_null_branch_0x144e0d547": ("jne", "0x144e0d5d2"),
        "first_win_flag_check_0x144e0d5d2": ("cmp", "byte ptr [rbx + 0x1b8], 0"),
        "not_first_win_branch_0x144e0d5d9": ("je", "0x144e0d5e8"),
        "return_false_0x144e0d5db": ("xor", "al, al"),
        "set_first_win_flag_0x144e0d5e8": ("mov", "byte ptr [rbx + 0x1b8], 1"),
        "once_guard_check_0x144e0d5ef": ("cmp", "byte ptr [rdi + 0x41a], 0"),
        "set_once_guard_0x144e0d5ff": ("mov", "byte ptr [rdi + 0x41a], 1"),
        "call_once_0x144e0d610": ("call", "0x142302eb0"),
        "return_true_0x144e0d61a": ("mov", "al, 1"),
        "ret_0x144e0d621": ("ret", ""),
    }
    got_keys = {}
    for label, (mn, op) in key_insns.items():
        va = label.rsplit("_", 1)[-1]
        ins = by_va.get(va)
        got_keys[label] = bool(ins and ins["mnemonic"] == mn and ins["op_str"] == op)
    writes_1b8 = [i["va"] for i in impl if i["mnemonic"] == "mov" and i["op_str"] == "byte ptr [rbx + 0x1b8], 1"]
    reads_1b8 = [i["va"] for i in impl if i["mnemonic"] == "cmp" and i["op_str"] == "byte ptr [rbx + 0x1b8], 0"]
    branch_cov = proof.get("impl_branch_targets_in_body") or {}
    check(
        "impl_body_and_key_instructions",
        len(impl) == 64
        and all(got_keys.values())
        and writes_1b8 == ["0x144e0d5e8"]
        and reads_1b8 == ["0x144e0d5d2"]
        and len(branch_cov) == 8
        and all(branch_cov.values()),
        {
            "instruction_count": len(impl),
            "first_va": impl[0]["va"] if impl else None,
            "last_va": impl[-1]["va"] if impl else None,
            "key_instructions": got_keys,
            "writes_flag_0x1b8": writes_1b8,
            "reads_flag_0x1b8": reads_1b8,
            "conditional_branch_targets_in_body": branch_cov,
        },
    )
    getter = (anchors.get("getter_0x144d041f0") or {}).get("disassembly") or []
    thunk = (anchors.get("thunk_0x144d248f0") or {}).get("disassembly") or []
    check(
        "getter_and_thunk_bodies",
        len(getter) == 11 and len(thunk) == 19
        and any(i["mnemonic"] == "mov" and i["op_str"] == "byte ptr [rbx], al" for i in thunk),
        {"getter_insns": len(getter), "thunk_insns": len(thunk)},
    )
    all_pass = all(c["pass"] for c in checks)
    return {
        "exe": {"sha256": exe.get("sha256"), "size_bytes": exe.get("size_bytes"), "image_base": exe.get("image_base")},
        "markfamwon_impl": {
            "va": "0x144e0d530",
            "thunk_va": "0x144d248f0",
            "name_va": "0x1478e2c00",
            "save_pointer_offset": "0x3d8",
            "first_win_flag_offset": "0x1b8",
            "once_guard_offset": "0x41a",
            "false_ret_branch_va": "0x144e0d5db",
            "true_ret_branch_va": "0x144e0d5e8",
            "true_return_va": "0x144e0d61a",
            "ret_va": "0x144e0d621",
            "polarity": {
                "true_means": "save pointer resolved and byte [save+0x1b8] was 0 at entry; sets [save+0x1b8]=1 and returns true (first win)",
                "false_means": "save pointer null/unresolved, or byte [save+0x1b8] != 0 at entry (already won); no flag write",
            },
        },
        "checks": checks,
        "all_checks_pass": all_pass,
    }


# ---------------------------------------------------------------------------
# Assembly + rendering
# ---------------------------------------------------------------------------


def build_document(inputs: dict, specs: dict) -> dict:
    story = analyze_story_bundle(inputs["story_bundle"])
    probe = analyze_probe(inputs["state_probe"])
    scan = analyze_scanrefs(inputs["scanrefs"])
    exe = analyze_exe_proof(inputs["exe_proof"])

    entries = story["entries"]
    mapping = probe["bustbartender"]["markfamwon_selection"]
    win = entries["CS_Battle_Win"]
    draw = entries["CS_Battle_Draw"]
    ev010 = entries["CS_EVENT_010_00"]
    ev110 = entries["CS_EVENT_110_00"]
    selected_scripts = [mapping["markfamwon_true_selects"], mapping["markfamwon_false_selects"]]
    selected_counts = {
        name: {
            "overall_min_awards": entries[name]["overall_min_awards"],
            "overall_max_awards": entries[name]["overall_max_awards"],
            "environments_evaluated": entries[name]["environments_evaluated"],
        }
        for name in selected_scripts
        if name in entries
    }
    site_pred_ok = all(
        (v["site_set_vs_predicate"] or {}).get("exact") is True for v in entries.values()
    ) and "site_set_vs_predicate" in draw and draw["site_set_vs_predicate"] is not None
    single_award = (
        all(v["overall_min_awards"] == 1 and v["overall_max_awards"] == 1 for v in selected_counts.values())
        and len(selected_counts) == 2
        and draw["overall_min_awards"] == 1
        and draw["overall_max_awards"] == 1
        and all(not v["anomalies"] for v in entries.values())
        and all(v["closure_validation"]["jump_label_mismatches"] == 0 and v["closure_validation"]["unresolved_runscripts"] == 0 for v in entries.values())
        and site_pred_ok
        and all(not any(lp["region_has_addcoin"] for lp in v["event_loops"].values()) for v in entries.values())
    )
    win_sites = win["award_site_set_distribution"]
    win_envs = win["environments_evaluated"]
    polarity_ok = (
        probe["bustbartender"]["all_checks_pass"]
        and exe["all_checks_pass"]
        and mapping["markfamwon_true_selects"] == "CS_EVENT_010_00"
        and mapping["markfamwon_false_selects"] == "CS_Battle_Win"
    )
    doc = {
        "schema": SCHEMA,
        "scope": "fix12 F2 static proof (original decoded EventScript bundle + original exe disassembly + CUE4Parse probe); NOT runtime capture, NOT console evidence",
        "inputs": {
            k: {"path": specs[k]["rel"], "sha256": specs[k]["sha256"], "bytes": specs[k]["bytes"]}
            for k in ("story_bundle", "state_probe", "scanrefs", "exe_proof")
        },
        "event_script_sweep": story,
        "bustbartender_kismet": probe,
        "scanrefs_corroboration": scan,
        "exe_markfamwon": exe,
        "verdicts": {
            "f2_static_single_award": "CONFIRMED_STATIC" if single_award else "FAILED",
            "f2_static_single_award_detail": {
                "bustbartender_selected_script": "MarkFamWon true -> CS_EVENT_010_00; false -> CS_Battle_Win (exactly one RunScriptAsync via EX_SwitchValue @4546)",
                "selected_script_award_ranges": selected_counts,
                "bustboth_draw_script_award_range": {
                    "CS_Battle_Draw": {
                        "overall_min_awards": draw["overall_min_awards"],
                        "overall_max_awards": draw["overall_max_awards"],
                        "environments_evaluated": draw["environments_evaluated"],
                    }
                },
                "CS_EVENT_110_00_standalone_award_range": {
                    "overall_min_awards": ev110["overall_min_awards"],
                    "overall_max_awards": ev110["overall_max_awards"],
                    "environments_evaluated": ev110["environments_evaluated"],
                },
                "CS_Battle_Win_substitution": {
                    "claim": "CS_Battle_Win#125 is skipped exactly when GameLevel==3 && KeyItemsReturnOnWin && FamOverkill; in that case If@pc20 runs CS_EVENT_110_00 whose #28 awards once because FamOverkill==true (and Switch case 140 Jump@exp243 to pc27 skips pc26). Otherwise CS_EVENT_110_00 awards 0 and CS_Battle_Win#125 awards once. Every environment has total exactly 1.",
                    "environments_evaluated": win_envs,
                    "site_set_distribution": win_sites,
                    "site_set_vs_predicate": win["site_set_vs_predicate"],
                    "exact": bool(
                        win["site_set_vs_predicate"]["exact"]
                        and win_sites == {"CS_Battle_Win#125": win_envs - win_sites.get("CS_EVENT_110_00#28", 0), "CS_EVENT_110_00#28": win_sites.get("CS_EVENT_110_00#28", 0)}
                        and win["award_count_range_distribution"] == {f"1..1": win_envs}
                    ),
                },
                "demo_build_sensitivity": {
                    "environments_evaluated": story["sensitivity_demo_build_true_false_CS_Battle_Win"]["environments_evaluated"],
                    "overall_min_awards": story["sensitivity_demo_build_true_false_CS_Battle_Win"]["overall_min_awards"],
                    "overall_max_awards": story["sensitivity_demo_build_true_false_CS_Battle_Win"]["overall_max_awards"],
                    "note": "native DemoBuild raw is always false (0x144d90f80); varying it changes only dialogue/cut-in routing, not award count",
                },
            },
            "markfamwon_polarity": "CONFIRMED" if polarity_ok else "FAILED",
            "markfamwon_polarity_detail": {
                "markfamwon_true_means": exe["markfamwon_impl"]["polarity"]["true_means"],
                "markfamwon_false_means": exe["markfamwon_impl"]["polarity"]["false_means"],
                "kismet_switch_mapping": mapping,
                "conclusion": "first win (MarkFamWon == true) -> CS_EVENT_010_00; repeat win or missing save (MarkFamWon == false) -> CS_Battle_Win. Any port branch that maps true -> CS_Battle_Win is inverted.",
            },
            "popcoin_dynamic_caller": "UNRESOLVED_STATIC_BLOCKED_RUNTIME",
            "popcoin_detail": {
                "localcall_site": "ExecuteUbergraph @5828 inside EventReceived_344672 (entry 5625)",
                "binding": "EventReceived_344672 bound only at @7422 to WaitGameplayEvent(Bacchus.Event.SkillItem.Selected) @7332, pushed as continuation by Start Select Reward Item (entry 7302)",
                "start_select_reward_item_callers": "no localcall/jump to entry 7302 inside GA_MainGameState_BustBartender; scanrefs finds no other package importing this name (matched_imports empty across all 3 matching packages)",
                "popcoin_entry_8364": "no jump/localcall target 8364 in ExecuteUbergraph except the function export itself; only localcall is @5828",
                "residual": "whether any runtime path invokes Start Select Reward Item during a BustBartender resolution is not decidable from static decoded data; requires original runtime capture (B_RUNTIME_CAPTURE)",
            },
            "runtime_capture": "BLOCKED",
            "runtime_capture_detail": "no live original PC / PS4 capture was available; this tool proves the static decoded-script and original-exe halves only and must not be reported as runtime/console PASS",
            "checklists": {
                "probe_all_checks_pass": probe["bustbartender"]["all_checks_pass"],
                "scanrefs_all_checks_pass": scan["all_checks_pass"],
                "exe_all_checks_pass": exe["all_checks_pass"],
                "story_entries_with_anomalies": [k for k, v in entries.items() if v["anomalies"]],
            },
        },
    }
    return doc


def render_markdown(doc: dict) -> str:
    sweep = doc["event_script_sweep"]
    entries = sweep["entries"]
    kb = doc["bustbartender_kismet"]
    exe = doc["exe_markfamwon"]
    scan = doc["scanrefs_corroboration"]
    v = doc["verdicts"]
    lines = []
    a = lines.append
    a("# fix12 agent-17 — F2 static award reachability + MarkFamWon polarity evidence")
    a("")
    a(f"Schema: `{doc['schema']}`")
    a("")
    a("Derived deterministically by `tools/parity/fix12_agent17_f2_award_reach.py` from pinned inputs (no timestamps; original exe/bundle never copied, only derived data).")
    a("")
    a("## Verdicts")
    a("")
    a(f"- F2 static single award: **{v['f2_static_single_award']}** (static proof only; live original runtime capture: **{v['runtime_capture']}**)")
    a(f"- MarkFamWon polarity: **{v['markfamwon_polarity']}** — first win (true) -> `{kb['bustbartender']['markfamwon_selection']['markfamwon_true_selects']}`; repeat win/no save (false) -> `{kb['bustbartender']['markfamwon_selection']['markfamwon_false_selects']}`")
    a(f"- PopCoin dynamic caller: **{v['popcoin_dynamic_caller']}**")
    a("")
    a("## EventScript exhaustive sweep")
    a("")
    a("Semantics: recovered CBS If/Switch/Jump/RunScript/Random/Weight; Op absent=Equal, Value absent=1; bNegate; DemoBuild native raw=false; Random explores all candidates. Domains are truth-vector-equivalence representatives derived from the predicates actually present in each closure (exhaustive for those predicates).")
    a("")
    a("| entry script | closure | envs | award range (min..max) | per-env distribution | anomalies | jump mismatches | unresolved RunScript |")
    a("|---|---|---|---|---|---|---|---|")
    for name in ENTRY_SCRIPTS:
        e = entries[name]
        dist = ", ".join(f"{k}:{n}" for k, n in e["award_count_range_distribution"].items())
        a(
            f"| `{name}` | {e['closure_size']} | {e['environments_evaluated']} | {e['overall_min_awards']}..{e['overall_max_awards']} | {dist} | {len(e['anomalies'])} | {e['closure_validation']['jump_label_mismatches']} | {e['closure_validation']['unresolved_runscripts']} |"
        )
    sens = sweep["sensitivity_demo_build_true_false_CS_Battle_Win"]
    a("")
    a(f"DemoBuild sensitivity (`CS_Battle_Win`, demo_build in {{False, True}}): {sens['environments_evaluated']} envs, award range {sens['overall_min_awards']}..{sens['overall_max_awards']}, anomalies {len(sens['anomalies'])}.")
    a("")
    for name in ENTRY_SCRIPTS:
        e = entries[name]
        a(f"### `{name}`")
        a("")
        a(f"- Closure: {', '.join('`' + c + '`' for c in e['closure'])}")
        a(f"- AddCoinBattleWin sites in closure: {', '.join('`' + s + '`' for s in e['addcoin_sites_in_closure'])}")
        a(f"- Condition variables: " + "; ".join(f"`{k}` ({m['kind']}, {m['occurrences']} occurrences, preds {m['predicates']})" for k, m in e["condition_variables"].items()))
        a(f"- Representative domains: " + "; ".join(f"`{k}`={e['domains'][k]}" for k in sorted(e["domains"])))
        a(f"- Award site-set distribution: " + "; ".join(f"`{k}`: {n} envs" for k, n in e["award_site_set_distribution"].items()))
        if e.get("site_set_vs_predicate"):
            sp = e["site_set_vs_predicate"]
            a(f"- Site selection predicate `{sp['predicate']}` exact: **{sp['exact']}** (table `{json.dumps(sp['table'], sort_keys=True)}`)")
        if e.get("event_loops"):
            for lk, lp in e["event_loops"].items():
                a(f"- External-input wait loop `{lk}` -> `{lp['target_class']}` label `{lp['target_label']}` (region {lp['to_pc']}..{lp['from_pc']}), region has AddCoinBattleWin: **{lp['region_has_addcoin']}** (non-productive; zero further awards)")
        a("")
        for wk in sorted(e["witness_environments"]):
            env = e["witness_environments"][wk]
            a(f"- Witness `{wk}`: `{json.dumps(env, sort_keys=True)}`")
        a("")
    g = sweep["global_structure"]
    a(f"Global decoded bundle structure: {g['scripts']} scripts, {g['jump_targets']} Jump commands / {g['jump_label_mismatches'] and len(g['jump_label_mismatches']) or 0} mismatches, {g['resolved_runscripts']}/{g['runscripts']} RunScript targets resolved (unresolved: {', '.join(u['asset'] + '#' + str(u['export_index']) for u in g['unresolved_runscripts']) or 'none'}).")
    a("")
    a("## GA_MainGameState_BustBartender Kismet anchors (CUE4Parse probe)")
    a("")
    a(f"- Probe: {kb['probe']['tool']} {kb['probe']['cue4parse_version']}, loaded {kb['probe']['loaded_count']}, failed {kb['probe']['failed_count']}, mappings {kb['probe']['mappings_source']}")
    a(f"- Asset: {kb['bustbartender']['export_count']} exports / {kb['bustbartender']['function_count']} functions; ExecuteUbergraph export {kb['bustbartender']['execute_ubergraph_export_index']} ({kb['bustbartender']['execute_ubergraph_statements']} statements)")
    a(f"- Function entries: " + ", ".join(f"`{k}`@{v2}" for k, v2 in kb["bustbartender"]["function_entries"].items()))
    a("")
    a("| check | result | detail |")
    a("|---|---|---|")
    for c in kb["bustbartender"]["checks"]:
        det = json.dumps(c["detail"], ensure_ascii=False, sort_keys=True).replace("|", "\\|")
        if len(det) > 420:
            det = det[:417] + "..."
        a(f"| `{c['name']}` | {'PASS' if c['pass'] else 'FAIL'} | `{det}` |")
    a("")
    a(f"AddCoinBattleWin command: {kb['addcoinbattlewin']['export_count']} exports / {kb['addcoinbattlewin']['function_count']} functions; ExecuteUbergraph export {kb['addcoinbattlewin']['ubergraph_export_index']} ({kb['addcoinbattlewin']['statement_count']} statements); AddCoin call offsets {kb['addcoinbattlewin']['add_coin_offsets']}.")
    a("")
    a("## Scan-refs corroboration (9 handler/event names, 3672 packages)")
    a("")
    a(f"Pattern: `{scan['pattern']}`")
    a(f"- packages_scanned={scan['packages_scanned']}, packages_failed={scan['packages_failed']}, matching_packages={scan['matching_packages']}")
    for m in scan["matches"]:
        a(f"- `{m['file']}`: matched_names={m['matched_names']}, matched_exports={m['matched_exports']}, matched_imports={m['matched_imports']}")
    a(f"- All scan checks pass: {scan['all_checks_pass']}")
    a("")
    a("## Original exe MarkFamWon proof")
    a("")
    a(f"- Exe sha256 `{exe['exe']['sha256']}` ({exe['exe']['size_bytes']} B), image base `{exe['exe']['image_base']}`")
    a(f"- Name string `MarkFamWon` at VA `{exe['markfamwon_impl']['name_va']}`; FName table pairs -> getter `0x144d041f0` and thunk `0x144d248f0`; thunk calls implementation `{exe['markfamwon_impl']['va']}` (no direct call sites found in .text)")
    a(f"- Implementation: reads save pointer `[rcx+{exe['markfamwon_impl']['save_pointer_offset']}]`; tests byte `[save+{exe['markfamwon_impl']['first_win_flag_offset']}]`; false return at `{exe['markfamwon_impl']['false_ret_branch_va']}`; true branch `{exe['markfamwon_impl']['true_ret_branch_va']}` writes byte `[save+0x1b8]=1`, once-guard `[rdi+{exe['markfamwon_impl']['once_guard_offset']}]`, returns AL=1 at `{exe['markfamwon_impl']['true_return_va']}`, ret at `{exe['markfamwon_impl']['ret_va']}`")
    a(f"- Polarity: TRUE = {exe['markfamwon_impl']['polarity']['true_means']}; FALSE = {exe['markfamwon_impl']['polarity']['false_means']}")
    a("")
    a("| check | result |")
    a("|---|---|")
    for c in exe["checks"]:
        a(f"| `{c['name']}` | {'PASS' if c['pass'] else 'FAIL'} |")
    a("")
    a("## Residual blockers / honesty")
    a("")
    a(f"- Live original runtime capture: {v['runtime_capture']} — {v['runtime_capture_detail']}")
    a(f"- PopCoin dynamic caller: {v['popcoin_dynamic_caller']} — {v['popcoin_detail']['residual']}")
    a("- Full Kismet CFG reachability digest (26 roots / 334 statements) is agent-46's evidence on `agent-46/help-fix12`; this tool only asserts independent statement anchors and cross-reference counts for the MarkFamWon/SwitchValue/PopCoin/AddCoinBattleWin subset.")
    a("- Decoded bundle has one pre-existing unresolved RunScript (`CS_Serach_ConfirmFinishSearch#44` -> `CS_EVENT_060_00`, not present; bundle carries `CS_EVENT_060_01`); it is outside all four F2 closures and does not affect this proof.")
    a("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=str(REPO_ROOT))
    parser.add_argument("--check", action="store_true", help="compare regenerated evidence against committed files")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--md-out", default=None)
    parser.add_argument("--story-bundle", default=None, help="override story bundle path (still hash-pinned)")
    args = parser.parse_args(argv)

    repo = Path(args.repo)
    overrides = {}
    if args.story_bundle:
        overrides["story_bundle"] = args.story_bundle
    specs = {}
    blobs = {}
    for key in ("story_bundle", "state_probe", "scanrefs", "exe_proof"):
        spec, blob = load_pinned(repo, key, overrides)
        specs[key] = spec
        blobs[key] = blob
    inputs = {
        "story_bundle": json.loads(blobs["story_bundle"].decode("utf-8")),
        "state_probe": json.loads(blobs["state_probe"].decode("utf-8")),
        "scanrefs": json.loads(blobs["scanrefs"].decode("utf-8")),
        "exe_proof": json.loads(blobs["exe_proof"].decode("utf-8")),
    }
    doc = build_document(inputs, specs)
    json_text = json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
    md_text = render_markdown(doc)

    if args.check:
        paths = [
            (repo / DEFAULT_JSON, json_text.encode("utf-8")),
            (repo / DEFAULT_MD, md_text.encode("utf-8")),
        ]
        ok = True
        for path, expected in paths:
            if not path.is_file():
                print(f"MISSING {path}", file=sys.stderr)
                ok = False
                continue
            actual = path.read_bytes()
            if actual != expected:
                ok = False
                print(
                    f"MISMATCH {path}: committed {len(actual)} B sha256 {sha256_bytes(actual)}, "
                    f"regenerated {len(expected)} B sha256 {sha256_bytes(expected)}",
                    file=sys.stderr,
                )
            else:
                print(f"OK {path} {len(actual)} B sha256 {sha256_bytes(actual)}")
        return 0 if ok else 1

    json_path = Path(args.json_out) if args.json_out else repo / DEFAULT_JSON
    md_path = Path(args.md_out) if args.md_out else repo / DEFAULT_MD
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_bytes(json_text.encode("utf-8"))
    md_path.write_bytes(md_text.encode("utf-8"))
    print(f"wrote {json_path} {json_path.stat().st_size} B sha256 {sha256_bytes(json_text.encode('utf-8'))}")
    print(f"wrote {md_path} {md_path.stat().st_size} B sha256 {sha256_bytes(md_text.encode('utf-8'))}")
    print(f"verdicts: single_award={doc['verdicts']['f2_static_single_award']} polarity={doc['verdicts']['markfamwon_polarity']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
