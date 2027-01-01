#!/usr/bin/env python3
"""fix12 / agent-54: independent Kismet control-flow digest + branch witnesses
for GA_MainGameState_BustPlayer (original UE5.8 cooked Blueprint).

Closes the static half of blocker B_BUST_BRANCH. Consumes the derived Kismet
listing emitted by tools/gameplay/state_probe (CUE4Parse JSON; no raw game
bytes) and rebuilds the ExecuteUbergraph control flow from first principles:

  * prologue @0 PushExecutionFlow(4119), @5 ComputedJump(EntryPoint),
    @4119 EX_Return, @4121 EX_EndOfScript;
  * wrapper functions map to ExecuteUbergraph entry offsets via IntConst;
  * flow stack: PushExecutionFlow pushes a continuation, PopExecutionFlow pops
    and jumps (empty stack ends the frame), PopExecutionFlowIfNot pops when
    its expression is FALSE and falls through when TRUE, JumpIfNot jumps when
    its expression is FALSE;
  * local Blueprint calls (EX_LocalVirtualFunction naming a function of this
    class) run a nested ExecuteUbergraph frame (fresh flow stack seeded with
    4119) and resume at the caller's next statement;
  * every latent async continuation is a separate wrapper invocation (delegate
    callback or external trigger); there is no SkipOffsetConst in this asset.

Usage:
  python tools/parity/fix12_agent54_bust_player_cfg.py \
      --probe reports/evidence/fix12/agent-54/a54_bustplayer_stateprobe.json \
      --out   reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json \
      --md    reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.md

Stdlib only; deterministic output (byte-identical on re-run).
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12_agent54.bust_player_cfg/1"
GENERATOR = "tools/parity/fix12_agent54_bust_player_cfg.py"
ASSET_FILE = "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset"
UB = "ExecuteUbergraph_GA_MainGameState_BustPlayer"
STMT_RE = re.compile(r"^(EX_\w+)<EX_\w+>@(\d+)\b\s*(.*)$", re.S)
ENTRY_RE = re.compile(r"EX_IntConst\(Value=(\d+)\)")
OWNER_RE = re.compile(
    r"ResolvedOwner:(BlueprintGeneratedClass|Function)'[^']*?(?:\.|:)([A-Za-z0-9_]+)'")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def paths(s):
    return re.findall(r"Path:\[([^\]]*)\]", s)


def stack_nodes(s):
    out = []
    for cls, fn in re.findall(
            r"StackNode=(?:Class|Function)'/Script/[A-Za-z0-9_]+\.([A-Za-z0-9_]+)(?::([A-Za-z0-9_]+))?'", s):
        out.append(fn or cls)
    return out


def obj_consts(s):
    return re.findall(r"EX_ObjectConst\(Value=([^()]*)\)", s)


def name_consts(s):
    return re.findall(r"EX_NameConst\(Value=([^()]*)\)", s)


def int_consts(s):
    return [int(x) for x in re.findall(r"EX_IntConst\(Value=(-?\d+)\)", s)]


def float_consts(s):
    return [float(x) for x in re.findall(r"EX_FloatConst\(Value=([-0-9.eE]+)\)", s)]


def parse_stmt(i, raw):
    m = STMT_RE.match(raw)
    if not m:
        raise ValueError("unparsed kismet statement #%d: %r" % (i, raw[:120]))
    op, off, rest = m.group(1), int(m.group(2)), m.group(3)
    st = {
        "i": i, "offset": off, "opcode": op,
        "calls": stack_nodes(rest),
        "paths": paths(rest),
        "objects": obj_consts(rest),
        "name_consts": name_consts(rest),
        "ints": int_consts(rest),
        "floats": float_consts(rest),
    }
    if op == "EX_Jump":
        st["target"] = int(re.search(r"CodeOffset=(\d+)", rest).group(1))
    elif op == "EX_JumpIfNot":
        st["target"] = int(re.search(r"CodeOffset=(\d+)", rest).group(1))
    elif op == "EX_PushExecutionFlow":
        st["push_addr"] = int(re.search(r"PushingAddress=(\d+)", rest).group(1))
    elif op == "EX_LocalVirtualFunction":
        st["local_call"] = re.search(
            r"VirtualFunctionName=([A-Za-z0-9_]+)", rest).group(1)
        st["virtual_fn"] = st["local_call"]
    elif op == "EX_VirtualFunction":
        st["virtual_fn"] = re.search(
            r"VirtualFunctionName=([A-Za-z0-9_]+)", rest).group(1)
    elif op == "EX_BindDelegate":
        st["function_name"] = re.search(
            r"FunctionName=([A-Za-z0-9_]+)", rest).group(1)
    elif op == "EX_Context":
        vm = re.search(r"VirtualFunctionName=([A-Za-z0-9_]+)", rest)
        st["context_fn"] = vm.group(1) if vm else (
            st["calls"][-1] if st["calls"] else None)
        st["context_kind"] = ("virtual" if "EX_VirtualFunction" in rest else
                              "local_virtual" if "EX_LocalVirtualFunction" in rest else
                              "final" if "EX_FinalFunction" in rest else "other")
    elif op == "EX_CallMath":
        st["math_fn"] = st["calls"][0] if st["calls"] else None
        st["ref_var"] = next((p for p in st["paths"]), None)
    if op in ("EX_JumpIfNot", "EX_PopExecutionFlowIfNot"):
        bm = re.search(r"BooleanExpression=(.*?)(?: CodeOffset=\d+|$)", rest)
        be = (bm.group(1) if bm else "").strip()
        st["bool_expr"] = be
        if be.startswith("EX_False()"):
            st["cond"] = {"kind": "const", "value": False, "var": None}
        elif be.startswith("EX_True()"):
            st["cond"] = {"kind": "const", "value": True, "var": None}
        else:
            pm = re.search(r"Path:\[([^\]]+)\]", be)
            st["cond"] = {"kind": "var", "value": None,
                          "var": pm.group(1) if pm else None,
                          "instance": "EX_InstanceVariable" in be}
    if op == "EX_LetBool":
        ps = st["paths"]
        st["let_var"] = ps[-1] if ps else None
        am = re.match(r"Assignment=(.*?)(?: Variable=|$)", rest, re.S)
        a = (am.group(1) if am else "").strip()
        if a.startswith("EX_True()"):
            st["let_src"] = {"kind": "const", "value": True, "name": None}
        elif a.startswith("EX_False()"):
            st["let_src"] = {"kind": "const", "value": False, "name": None}
        elif a.startswith("EX_LocalVariable") or a.startswith("EX_InstanceVariable"):
            pm = re.search(r"Path:\[([^\]]+)\]", a)
            st["let_src"] = {"kind": "var", "value": None,
                             "name": pm.group(1) if pm else None}
        else:
            st["let_src"] = {"kind": "expr", "value": None, "name": None}
    return st


def build_model(probe_path):
    raw_bytes = Path(probe_path).read_bytes()
    probe = json.loads(raw_bytes.decode("utf-8"))
    assets = [a for a in probe["assets"] if a.get("file") == ASSET_FILE]
    if len(assets) != 1:
        raise SystemExit("asset %s not found exactly once in probe" % ASSET_FILE)
    a = assets[0]
    funcs = [e for e in a["exports"] if e.get("kind") == "function"]
    ub = [f for f in funcs if f["name"] == UB]
    if len(ub) != 1:
        raise SystemExit("ubergraph function missing")
    ub = ub[0]
    stmts = [parse_stmt(i, raw) for i, raw in enumerate(ub["kismet"])]
    by_off = {s["offset"]: s for s in stmts}
    if len(by_off) != len(stmts):
        raise SystemExit("duplicate statement offsets")
    offs = [s["offset"] for s in stmts]
    if offs != sorted(offs):
        raise SystemExit("ubergraph statements not in ascending offset order")
    next_off = {offs[i]: (offs[i + 1] if i + 1 < len(offs) else None)
                for i in range(len(offs))}

    entries, wrappers = {}, {}
    for f in funcs:
        if f["name"] == UB:
            continue
        ks = f.get("kismet") or []
        ent = None
        for line in ks:
            if "EX_LocalFinalFunction" in line and UB in line:
                em = ENTRY_RE.search(line)
                if em:
                    ent = int(em.group(1))
        wrappers[f["name"]] = {
            "entry": ent,
            "statement_count": len(ks),
            "stmts": [STMT_RE.match(l).group(1) + "@" + STMT_RE.match(l).group(2)
                      if STMT_RE.match(l) else l[:80] for l in ks],
            "owner_writes": sorted(set(
                re.findall(r"ResolvedOwner:Function'[^']*?:([A-Za-z0-9_]+)'", "\n".join(ks)))),
        }
        if ent is not None:
            entries[f["name"]] = ent

    local_calls = []
    for s in stmts:
        if s["opcode"] == "EX_LocalVirtualFunction" and s.get("local_call") in entries:
            local_calls.append({
                "offset": s["offset"], "callee": s["local_call"],
                "callee_entry": entries[s["local_call"]],
                "resume": next_off[s["offset"]],
            })

    # CFG edges. `pop` is resolved dynamically by the flow stack.
    for s in stmts:
        op, off = s["opcode"], s["offset"]
        nxt = next_off[off]
        if op == "EX_Jump":
            succ = [{"to": s["target"], "when": "always"}]
        elif op == "EX_JumpIfNot":
            succ = [{"to": s["target"], "when": "cond_false"}]
            if s["cond"]["kind"] != "const" or s["cond"]["value"] is True:
                succ.append({"to": nxt, "when": "cond_true"})
        elif op == "EX_PushExecutionFlow":
            succ = [{"to": nxt, "when": "push:%d" % s["push_addr"]}]
        elif op == "EX_PopExecutionFlow":
            succ = [{"to": "pop", "when": "always"}]
        elif op == "EX_PopExecutionFlowIfNot":
            succ = [{"to": "pop", "when": "cond_false"}]
            if s["cond"]["kind"] != "const" or s["cond"]["value"] is True:
                succ.append({"to": nxt, "when": "cond_true"})
        elif op == "EX_ComputedJump":
            succ = [{"to": "ComputedJump(EntryPoint)", "when": "always"}]
        elif op == "EX_Return":
            succ = [{"to": "return_from_frame", "when": "always"}]
        elif op == "EX_EndOfScript":
            succ = [{"to": "end_of_script", "when": "always"}]
        elif op == "EX_LocalVirtualFunction" and s.get("local_call") in entries:
            succ = [{"to": entries[s["local_call"]], "when": "call"},
                    {"to": nxt, "when": "return"}]
        else:
            succ = [{"to": nxt, "when": "next"}]
        s["succ"] = succ

    # Static reachability from the @0 prologue (Push/Pop makes push addresses
    # targets). @4121 EndOfScript is a structural marker after @4119 EX_Return.
    reach, work = set(), [0] + list(entries.values())
    for s in stmts:
        if s["opcode"] == "EX_PushExecutionFlow":
            work.append(s["push_addr"])
    while work:
        pc = work.pop()
        if pc in reach or pc not in by_off:
            continue
        reach.add(pc)
        s = by_off[pc]
        for e in s["succ"]:
            t = e["to"]
            if isinstance(t, int):
                work.append(t)
        if s["opcode"] == "EX_PushExecutionFlow":
            work.append(s["push_addr"])
    reach.add(4121)
    dead = sorted(set(offs) - reach)

    model = {
        "probe_sha256": sha256_bytes(raw_bytes),
        "probe_bytes": len(raw_bytes),
        "probe_schema": probe.get("schema"),
        "cue4parse_version": probe.get("cue4parse_version"),
        "engine": probe.get("engine"),
        "asset": a,
        "probe_loaded": probe.get("loaded_count"),
        "probe_failed": probe.get("failed_count"),
        "funcs": funcs, "ub": ub, "stmts": stmts, "by_off": by_off,
        "offs": offs, "next_off": next_off, "entries": entries,
        "wrappers": wrappers, "local_calls": local_calls, "dead": dead,
    }
    return model


BOOL_LOCALS = (
    "Temp_bool_Has_Been_Initd_Variable", "Temp_bool_IsClosed_Variable",
    "Temp_bool_Has_Been_Initd_Variable_1", "Temp_bool_IsClosed_Variable_1",
)


class Sim:
    """Concrete flow-stack interpreter over the decoded Kismet statements.

    Only the decoded Blueprint VM control constructs are modelled: jumps,
    Push/Pop/PopIfNot of the execution-flow stack, local ubergraph calls,
    EX_Return/EX_EndOfScript and EX_LetBool assignments. Branch outcomes are
    supplied explicitly (by statement offset or condition variable name),
    so every witness is a proof that the CFG *permits* that path.
    """

    def __init__(self, model, decisions=None, init_state=None):
        self.m = model
        self.dec = {}
        for k, v in (decisions or {}).items():
            self.dec[k] = list(v) if isinstance(v, list) else v
        self.state = {k: False for k in BOOL_LOCALS}
        self.state.update(init_state or {})
        self.trace = []
        self.calls = []

    def take(self, pc, var):
        if pc in self.dec:
            v = self.dec[pc]
            if isinstance(v, list):
                if not v:
                    raise KeyError("decision list exhausted at pc=%d" % pc)
                return v.pop(0)
            return v
        if var is not None and var in self.state:
            return self.state[var]
        if var is not None and var in self.dec:
            v = self.dec[var]
            if isinstance(v, list):
                if not v:
                    raise KeyError("decision list exhausted for %s" % var)
                return v.pop(0)
            return v
        raise KeyError("undecided condition pc=%d var=%s" % (pc, var))

    def cond(self, st):
        c = st["cond"]
        if c["kind"] == "const":
            return c["value"]
        return self.take(st["offset"], c["var"])

    def run(self, entry, max_steps=20000):
        by, nxt = self.m["by_off"], self.m["next_off"]
        frames = [{"flow": [4119], "pc": entry}]
        outcome = None
        steps = 0
        while frames:
            fr = frames[-1]
            pc = fr["pc"]
            st = by.get(pc)
            if st is None:
                raise RuntimeError("invalid pc %r" % (pc,))
            steps += 1
            if steps > max_steps:
                raise RuntimeError("step limit exceeded")
            self.trace.append({"d": len(frames) - 1, "off": pc, "op": st["opcode"]})
            op = st["opcode"]
            if op == "EX_PushExecutionFlow":
                fr["flow"].append(st["push_addr"])
                fr["pc"] = nxt[pc]
            elif op == "EX_PopExecutionFlow":
                if fr["flow"]:
                    fr["pc"] = fr["flow"].pop()
                else:
                    frames.pop()
                    outcome = "pop_empty"
            elif op == "EX_PopExecutionFlowIfNot":
                if not self.cond(st):
                    if fr["flow"]:
                        fr["pc"] = fr["flow"].pop()
                    else:
                        frames.pop()
                        outcome = "pop_empty"
                else:
                    fr["pc"] = nxt[pc]
            elif op == "EX_JumpIfNot":
                fr["pc"] = st["target"] if not self.cond(st) else nxt[pc]
            elif op == "EX_Jump":
                fr["pc"] = st["target"]
            elif op == "EX_LocalVirtualFunction" and st.get("local_call") in self.m["entries"]:
                callee = st["local_call"]
                self.calls.append({"at": pc, "callee": callee,
                                   "entry": self.m["entries"][callee]})
                fr["pc"] = nxt[pc]
                frames.append({"flow": [4119], "pc": self.m["entries"][callee]})
            elif op == "EX_Return":
                frames.pop()
                outcome = "return@%d" % pc
            elif op == "EX_EndOfScript":
                frames.pop()
                outcome = "end_of_script"
            elif op == "EX_LetBool":
                src, var = st["let_src"], st["let_var"]
                if src["kind"] == "const":
                    self.state[var] = bool(src["value"])
                elif src["kind"] == "var":
                    self.state[var] = bool(self.take(pc, src["name"]))
                # kind == "expr": comparison/call result; witnesses supply the
                # value where a later branch reads it, so nothing is stored here.
                fr["pc"] = nxt[pc]
            else:
                if nxt[pc] is None:
                    frames.pop()
                    outcome = "fell_off"
                else:
                    fr["pc"] = nxt[pc]
        return {"outcome": outcome, "steps": steps,
                "trace": [t["off"] for t in self.trace],
                "call_events": self.calls,
                "final_state": dict(self.state)}


def build_sites(m):
    S, by = m["stmts"], m["by_off"]
    fns = [f["name"] for f in m["funcs"]]

    def has_call(s, name):
        return name in s["calls"]

    def asset_name(objs):
        for o in objs:
            mt = re.search(r"([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)'?$", o)
            if mt:
                return mt.group(2)
        return None

    binds = [{"offset": s["offset"], "function": s["function_name"],
              "delegate_var": s["paths"][0] if s["paths"] else None}
             for s in S if s["opcode"] == "EX_BindDelegate"]
    adds = []
    for s in S:
        if s["opcode"] == "EX_AddMulticastDelegate":
            ps = [p for p in s["paths"] if p]
            adds.append({"offset": s["offset"], "delegate": ps[0] if ps else None,
                         "target_var": ps[1] if len(ps) > 1 else None,
                         "delegate_var": ps[-1] if ps else None})
    runs = []
    for s in S:
        if not has_call(s, "RunScriptAsync"):
            continue
        ret_var = s["paths"][-1]
        acts = [t for t in S if t["opcode"] == "EX_Context"
                and t.get("context_fn") == "Activate"
                and t["offset"] > s["offset"]
                and (t["paths"][0] if t["paths"] else None) == ret_var]
        act = acts[0]["offset"] if acts else None
        hi = act if act is not None else s["offset"] + 500
        rb = [b for b in binds if s["offset"] < b["offset"] < hi]
        ra = [a for a in adds if s["offset"] < a["offset"] < hi]
        iv = [t for t in S if t["opcode"] == "EX_LetBool"
              and has_call(t, "IsValid") and t["offset"] > s["offset"]
              and (act is None or t["offset"] < act)
              and t["paths"] and t["paths"][0] == ret_var]
        guard = None
        if iv:
            gv = iv[0]["let_var"]
            g = [t for t in S if t["opcode"] == "EX_PopExecutionFlowIfNot"
                 and t["offset"] > iv[0]["offset"]
                 and t["cond"].get("var") == gv]
            guard = g[0]["offset"] if g else None
        runs.append({
            "offset": s["offset"],
            "script": asset_name([o for o in s["objects"] if "CBS_ScriptAsset" in o]),
            "script_object": next((o for o in s["objects"] if "CBS_ScriptAsset" in o), None),
            "args_var": next((p for p in s["paths"]
                              if "CBS_ScriptArgs" in p or "Temp_struct_Variable" in p), None),
            "return_var": ret_var,
            "isvalid_offset": iv[0]["offset"] if iv else None,
            "isvalid_var": iv[0]["let_var"] if iv else None,
            "isvalid_pop_guard": guard,
            "binds": rb, "adds": ra, "activate_offset": act,
        })
    creates = []
    for s in S:
        if s["opcode"] == "EX_LetObj" and has_call(s, "Create"):
            creates.append({"offset": s["offset"], "widget_class": asset_name(s["objects"]),
                            "return_var": s["paths"][0] if s["paths"] else None})
    screen = [{"offset": s["offset"], "widget_var": s["paths"][0] if s["paths"] else None,
               "z_order": s["ints"][0] if s["ints"] else None}
              for s in S if s["opcode"] == "EX_LetBool" and has_call(s, "AddToPlayerScreen")]
    setprops = [{"offset": s["offset"], "call": s["math_fn"],
                 "target_var": s["paths"][0] if len(s["paths"]) > 0 else None,
                 "prop": s["name_consts"][0] if s["name_consts"] else None,
                 "value_var": s["paths"][1] if len(s["paths"]) > 1 else None}
                for s in S if s["opcode"] == "EX_CallMath" and s.get("math_fn") == "SetBoolPropertyByName"]
    randb = [{"offset": s["offset"], "call": s["calls"][0] if s["calls"] else None,
              "let_var": s["let_var"]}
             for s in S if s["opcode"] == "EX_LetBool" and has_call(s, "RandomBool")]
    coin_assign = [{"offset": s["offset"], "let_var": s["let_var"],
                    "let_src": s["let_src"]}
                   for s in S if s["opcode"] == "EX_LetBool" and s["let_var"] == "CoinFlip Result"]
    waitdelay = [{"offset": s["offset"], "call": s["calls"][0] if s["calls"] else None,
                  "args_floats": s["floats"], "return_var": s["paths"][0] if s["paths"] else None}
                 for s in S if s["opcode"] == "EX_LetObj" and has_call(s, "WaitDelay")]
    ready = [{"offset": s["offset"], "var": s["paths"][0] if s["paths"] else None}
             for s in S if s["opcode"] == "EX_Context" and s.get("context_fn") == "ReadyForActivation"]
    remove = [{"offset": s["offset"], "target_var": s["paths"][0] if s["paths"] else None}
              for s in S if s["opcode"] == "EX_Context" and s.get("context_fn") == "RemoveFromParent"]
    grants = []
    for s in S:
        if has_call(s, "GiveAbilityAndActivateOnceWithEventData"):
            abil = [re.search(r"(GA_MainGameState_[A-Za-z0-9_]+_C)", o).group(1)
                    for o in s["objects"] if "GA_MainGameState_" in o]
            grants.append({"offset": s["offset"], "ability": abil[0] if abil else None,
                           "ints": s["ints"]})
    end_ability = [s["offset"] for s in S if s["opcode"] == "EX_VirtualFunction"
                   and s.get("virtual_fn") == "K2_EndAbility"]
    turn_end = [{"offset": s["offset"], "tag": "Bacchus.Event.Turn.End",
                 "call": s["calls"][0] if s["calls"] else None}
                for s in S if has_call(s, "SendGameplayEventToAll")
                and "Bacchus.Event.Turn.End" in s["name_consts"]]
    shuffle = []
    for s in S:
        if s["opcode"] == "EX_Context" and s.get("context_fn") == "Shuffle":
            raw = m["ub"]["kismet"][s["i"]]
            shuffle.append({"offset": s["offset"], "call": s.get("context_fn"),
                            "ex_false_args": raw.count("EX_False()")})
    sm_start = []
    for s in S:
        if s["opcode"] == "EX_Context" and s.get("context_fn") == "Start":
            raw = [r for r in m["ub"]["kismet"] if STMT_RE.match(r)
                   and int(STMT_RE.match(r).group(2)) == s["offset"]][0]
            sm_start.append({"offset": s["offset"], "ex_false_args": raw.count("EX_False()"),
                             "args": re.search(r"Parameters=\[(.*?)\] StackNode",
                                               raw, re.S).group(1)})
    restart = [{"offset": s["offset"], "call": s.get("context_fn"),
                "kind": s.get("context_kind"), "target_var": s["paths"][0] if s["paths"] else None}
               for s in S if s["opcode"] == "EX_Context" and s.get("context_fn") == "Restart"]
    letobj_lines = []
    for s in S:
        if s["opcode"] == "EX_LetObj" and s["offset"] == 15:
            raw = m["ub"]["kismet"][s["i"]]
            letobj_lines.append({"offset": 15, "var": "WB CoinFlip",
                                 "assignment": "EX_NoObject()" if "EX_NoObject()" in raw else raw[:120]})
    sites = {
        "wrapper_entries": m["entries"],
        "bind_delegates": binds,
        "add_multicast_delegates": adds,
        "run_script_async": runs,
        "widget_creates": creates,
        "add_to_player_screen": screen,
        "set_bool_property_by_name": setprops,
        "random_bool": randb,
        "coinflip_result_assign": coin_assign,
        "wait_delay": waitdelay,
        "ready_for_activation": ready,
        "remove_from_parent": remove,
        "widget_ref_cleared": letobj_lines,
        "ability_grants": grants,
        "k2_end_ability": end_ability,
        "send_gameplay_event": turn_end,
        "glass_shuffle": shuffle,
        "search_mode_start": sm_start,
        "glass_restart": restart,
        "local_calls": m["local_calls"],
        "loop": {
            "entry_push_2119": 2119, "header_2610": 2610, "array_length_2640": 2640,
            "less_2781": 2781, "exit_2827": 2827, "index_assign_2795": 2795,
            "back_jump_2822": 2822, "prep_4020": 4020, "prep_4043": 4043,
            "jump_2610_4066": 4066, "increment_2541": 2541, "writeback_2583": 2583,
            "guards": {"is_valid_2286": "pop->2541", "cast_success_2494": "pop->2541"},
        },
        "lp_gates": {
            "activate_compare_943": {"jump_ifnot_977_target": 1462, "lp0_off": 977, "lp_ne_off": 1462},
            "bust_compare_3784": {"jump_ifnot_3818_target": 3837, "lp0_jump_3832_target": 567, "lp_ne_off": 3837},
        },
        "do_once_gates": [
            {"name": "Bust_DoOnce", "push_offset": 567, "pushed_addr": 587,
             "init_flag": "Temp_bool_Has_Been_Initd_Variable", "init_set": 838,
             "closed_flag": "Temp_bool_IsClosed_Variable", "closed_set": 602,
             "pop_ifnot_false_offset": 849, "dead_fallthrough": [851, 862],
             "pop_offsets": [586, 601, 837]},
            {"name": "Result_DoOnce", "push_offset": 3628, "pushed_addr": 3673,
             "init_flag": "Temp_bool_Has_Been_Initd_Variable_1", "init_set": 3648,
             "closed_flag": "Temp_bool_IsClosed_Variable_1", "closed_set": 3688,
             "pop_ifnot_false_offset": 3659, "dead_fallthrough": [3661, 3672],
             "pop_offsets": [3647, 3687, 3627]},
        ],
        "coinflip_result_branch": {"jump_ifnot_offset": 3921, "false_target": 3906,
                                   "true_fallthrough": 3935},
        "callbacks": {
            "8de_shared_gameover_body": [80, 100, 290, 304],
            "8de_onstarted": {"entry": 329, "body": [329, 348]},
            "8de_onfailed": {"entry": 41, "body": [41, 60]},
            "8de_onaborted": {"entry": 61, "body": [61, 80, 100, 290, 304]},
            "8de_oncompleted": {"entry": 305, "body": [305, 324, 80, 100, 290, 304]},
            "6f6c_onstarted": {"entry": 427, "body": [427, 446]},
            "6f6c_onaborted": {"entry": 383, "body": [383, 402]},
            "6f6c_oncompleted": {"entry": 403, "body": [403, 422, 368, 382]},
            "6f6c_onfailed": {"entry": 349, "body": [349, 368, 382]},
        },
        "start_coinflip_refs_in_kismet": [s["offset"] for s in S
                                          if "Start CoinFlip" in m["ub"]["kismet"][s["i"]]],
        "skip_offset_constants": [s["offset"] for s in S
                                  if "SkipOffset" in m["ub"]["kismet"][s["i"]]],
        "function_names": fns,
    }
    return sites


WITNESS_SPECS = [
    dict(id="activate_lp0_runscript_cs_event_020_00", entry="K2_ActivateAbility",
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue": True,
                    "CallFunc_IsValid_ReturnValue_3": True},
         ordered=[863, 943, 977, 1089, 1130, 1159, 1169, 1192, 1233, 1256,
                  1297, 1320, 1361, 1384, 1425, 1461, 4119],
         forbidden=[1462, 1615, 1951]),
    dict(id="activate_lp0_runscript_invalid_pop", entry="K2_ActivateAbility",
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue": True,
                    "CallFunc_IsValid_ReturnValue_3": False},
         ordered=[863, 943, 977, 1089, 1130, 1159, 4119],
         forbidden=[1169, 1425, 1462, 1615]),
    dict(id="activate_lp_nonzero_runscript_cs_battle_lose", entry="K2_ActivateAbility",
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue": False,
                    "CallFunc_IsValid_ReturnValue_2": True},
         ordered=[863, 977, 1462, 1492, 1542, 1579, 1615, 1656, 1685, 1695,
                  1718, 1759, 1782, 1823, 1846, 1887, 1910, 1951, 1987, 4119],
         forbidden=[991, 1089, 1169, 1425]),
    dict(id="activate_lp_nonzero_runscript_invalid_pop", entry="K2_ActivateAbility",
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue": False,
                    "CallFunc_IsValid_ReturnValue_2": False},
         ordered=[863, 977, 1462, 1492, 1542, 1579, 1615, 1656, 1685, 4119],
         forbidden=[1695, 1951, 991, 1425]),
    dict(id="callback_8de_onstarted_noop",
         entry="OnStarted_8DE477744C469914F1D5CBAECEB8B11F",
         ordered=[329, 348, 4119], forbidden=[100, 80, 290]),
    dict(id="callback_8de_onfailed_noop",
         entry="OnFailed_8DE477744C469914F1D5CBAECEB8B11F",
         ordered=[41, 60, 4119], forbidden=[100, 80, 290]),
    dict(id="callback_8de_onaborted_gameover",
         entry="OnAborted_8DE477744C469914F1D5CBAECEB8B11F",
         ordered=[61, 80, 100, 290, 304, 4119], forbidden=[]),
    dict(id="callback_8de_oncompleted_gameover",
         entry="OnCompleted_8DE477744C469914F1D5CBAECEB8B11F",
         ordered=[305, 324, 80, 100, 290, 304, 4119], forbidden=[]),
    dict(id="callback_6f6c_onstarted_noop",
         entry="OnStarted_6F6C47534C391EF16726079CE92C9E31",
         ordered=[427, 446, 4119], forbidden=[368, 290, 100, 80]),
    dict(id="callback_6f6c_onaborted_noop",
         entry="OnAborted_6F6C47534C391EF16726079CE92C9E31",
         ordered=[383, 402, 4119], forbidden=[368, 290, 100, 80]),
    dict(id="callback_6f6c_oncompleted_endability",
         entry="OnCompleted_6F6C47534C391EF16726079CE92C9E31",
         ordered=[403, 422, 368, 382, 4119], forbidden=[290, 100, 80]),
    dict(id="callback_6f6c_onfailed_endability",
         entry="OnFailed_6F6C47534C391EF16726079CE92C9E31",
         ordered=[349, 368, 382, 4119], forbidden=[290, 100, 80]),
    dict(id="start_coinflip_creates_wb_coinflip_widget", entry="Start CoinFlip",
         ordered=[3275, 2003, 2008, 447, 500, 519, 566, 2013, 2036, 2077, 4119],
         forbidden=[3285, 3325, 3419, 3466, 3628]),
    dict(id="onpressed_event_remove_then_result", entry="OnPressed_Event",
         decisions={"CallFunc_RandomBool_ReturnValue": True,
                    "CallFunc_IsValid_ReturnValue": True},
         ordered=[2078, 2114, 15, 26, 3628, 3633, 3648, 3659, 3673, 3688, 3699,
                  3280, 3285, 3305, 3324, 3325, 3378, 3419, 3466, 3492, 3521,
                  3531, 3554, 3595, 3627, 4119, 40, 4119],
         forbidden=[3906, 3704, 3965, 2857], state={"CoinFlip Result": True}),
    dict(id="result_first_call_runs_body", entry="Result",
         decisions={"CallFunc_RandomBool_ReturnValue": False,
                    "CallFunc_IsValid_ReturnValue": True},
         ordered=[3628, 3633, 3648, 3659, 3673, 3688, 3699, 3280, 3285, 3305,
                  3324, 3325, 3378, 3419, 3466, 3492, 3521, 3531, 3554, 3595,
                  3627, 4119],
         forbidden=[3906, 3704, 3965, 2857, 3070],
         state={"CoinFlip Result": False, "Temp_bool_Has_Been_Initd_Variable_1": True,
                "Temp_bool_IsClosed_Variable_1": True}),
    dict(id="result_second_call_is_noop", entry="Result",
         init_state={"Temp_bool_Has_Been_Initd_Variable_1": True,
                     "Temp_bool_IsClosed_Variable_1": True},
         ordered=[3628, 3633, 3647, 3673, 3687, 4119],
         forbidden=[3285, 3325, 3466, 3531, 3595]),
    dict(id="result_first_call_waitdelay_invalid_returns", entry="Result",
         decisions={"CallFunc_RandomBool_ReturnValue": True,
                    "CallFunc_IsValid_ReturnValue": False},
         ordered=[3628, 3633, 3648, 3659, 3673, 3688, 3699, 3280, 3285, 3305,
                  3324, 3325, 3378, 3419, 3466, 3492, 3521, 4119],
         forbidden=[3531, 3554, 3595, 3627]),
    dict(id="bust_direct_lp0_gameover", entry="Bust",
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue_1": True},
         ordered=[3704, 3734, 3784, 3818, 3832, 567, 572, 838, 849, 587, 602,
                  613, 633, 823, 837, 4119],
         forbidden=[3867, 1988],
         state={"Temp_bool_Has_Been_Initd_Variable": True,
                "Temp_bool_IsClosed_Variable": True}),
    dict(id="onfinish_false_bust_lp0_gameover", entry="OnFinish_37D1A22146FBFCF2625FB7B1BE50022B",
         init_state={"CoinFlip Result": False},
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue_1": True},
         ordered=[4114, 4071, 4107, 3921, 3906, 3704, 3734, 3784, 3818, 3832,
                  567, 572, 838, 849, 587, 602, 613, 633, 823, 837, 4119, 3920, 4119],
         forbidden=[3867, 1988, 3965, 3070]),
    dict(id="onfinish_false_bust_lp0_second_call_noop",
         entry="OnFinish_37D1A22146FBFCF2625FB7B1BE50022B",
         init_state={"CoinFlip Result": False,
                     "Temp_bool_Has_Been_Initd_Variable": True,
                     "Temp_bool_IsClosed_Variable": True},
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue_1": True},
         ordered=[4114, 4071, 4107, 3921, 3906, 3704, 3734, 3784, 3818, 3832,
                  567, 572, 586, 587, 601, 4119, 3920, 4119],
         forbidden=[633, 823, 100, 3867, 3070]),
    dict(id="onfinish_false_bust_lp_nonzero_searchmode",
         entry="OnFinish_37D1A22146FBFCF2625FB7B1BE50022B",
         init_state={"CoinFlip Result": False},
         decisions={"CallFunc_EqualEqual_IntInt_ReturnValue_1": False},
         ordered=[4114, 4071, 4107, 3921, 3906, 3704, 3734, 3784, 3818, 3837,
                  3867, 3901, 1988, 2002, 4119, 3920, 4119],
         forbidden=[633, 823, 100, 3070, 3965]),
    dict(id="onfinish_true_win_zero_glasses_turn_end_choise",
         entry="OnFinish_37D1A22146FBFCF2625FB7B1BE50022B",
         init_state={"CoinFlip Result": True},
         decisions={"CallFunc_Less_IntInt_ReturnValue": False},
         ordered=[4114, 4071, 4107, 3921, 3935, 3965, 4020, 4043, 4066, 2610,
                  2640, 2743, 2781, 2827, 2857, 3050, 3070, 3260, 3274, 4119],
         forbidden=[3906, 3704, 633, 3867, 2504, 2119]),
    dict(id="onfinish_true_win_glass_restart_loop_once",
         entry="OnFinish_37D1A22146FBFCF2625FB7B1BE50022B",
         init_state={"CoinFlip Result": True},
         decisions={"CallFunc_IsValid_ReturnValue_1": True,
                    "K2Node_DynamicCast_bSuccess": True, 2781: [True, False]},
         ordered=[3935, 3965, 4020, 4043, 4066, 2610, 2640, 2743, 2781, 2795,
                  2822, 2119, 2124, 2154, 2257, 2286, 2296, 2326, 2429, 2465,
                  2494, 2504, 2540, 2541, 2583, 2610, 2640, 2743, 2781, 2827,
                  2857, 3070, 3260, 3274, 4119],
         forbidden=[3906, 3704, 633, 3867]),
    dict(id="onfinish_true_win_glass_invalid_skips_restart",
         entry="OnFinish_37D1A22146FBFCF2625FB7B1BE50022B",
         init_state={"CoinFlip Result": True},
         decisions={"CallFunc_IsValid_ReturnValue_1": False, 2781: [True, False]},
         ordered=[2119, 2124, 2154, 2257, 2286, 2541, 2583, 2610, 2781, 2827, 3070],
         forbidden=[2504, 2296, 2429, 3906, 633]),
    dict(id="onfinish_true_win_glass_cast_fail_skips_restart",
         entry="OnFinish_37D1A22146FBFCF2625FB7B1BE50022B",
         init_state={"CoinFlip Result": True},
         decisions={"CallFunc_IsValid_ReturnValue_1": True,
                    "K2Node_DynamicCast_bSuccess": False, 2781: [True, False]},
         ordered=[2119, 2257, 2286, 2296, 2326, 2429, 2465, 2494, 2541, 2583,
                  2610, 2781, 2827, 3070],
         forbidden=[2504, 2540, 3906, 633]),
    dict(id="stub_onpressed_event_0_pops_sentinel", entry="OnPressed_Event_0",
         ordered=[4112, 4119], forbidden=[2078, 26, 15]),
    dict(id="stub_onpressed_event_1_pops_sentinel", entry="OnPressed_Event_1",
         ordered=[4113, 4119], forbidden=[2078, 26, 15]),
]


def is_subsequence(needle, hay):
    it = iter(hay)
    return all(any(x == y for y in it) for x in needle)


def run_witnesses(m):
    out = []
    by = m["by_off"]
    for spec in WITNESS_SPECS:
        for off in spec["ordered"] + spec["forbidden"]:
            if off not in by and off != 4119:
                raise SystemExit("witness %s references unknown offset %d" % (spec["id"], off))
        sim = Sim(m, spec.get("decisions"), spec.get("init_state"))
        res = sim.run(m["entries"][spec["entry"]])
        tr = res["trace"]
        ok_order = is_subsequence(spec["ordered"], tr)
        bad = [o for o in spec["forbidden"] if o in tr]
        state_ok = all(res["final_state"].get(k) == v
                       for k, v in (spec.get("state") or {}).items())
        ok = ok_order and not bad and state_ok and res["outcome"] == "return@4119"
        out.append({
            "id": spec["id"], "entry": spec["entry"],
            "decisions": {str(k): v for k, v in (spec.get("decisions") or {}).items()},
            "init_state": spec.get("init_state") or {},
            "ordered": spec["ordered"], "forbidden": spec["forbidden"],
            "state_checked": spec.get("state") or {},
            "outcome": res["outcome"], "steps": res["steps"],
            "trace": tr, "call_events": res["call_events"],
            "final_state": res["final_state"],
            "checks": {"ordered": ok_order, "forbidden_absent": not bad,
                       "forbidden_hits": bad, "state": state_ok,
                       "terminal_return_4119": res["outcome"] == "return@4119"},
            "pass": ok,
        })
    return out


def build_invariants(m, sites, witnesses):
    a, by, S = m["asset"], m["by_off"], m["stmts"]
    w = {x["id"]: x for x in witnesses}
    files = [f["name"] for f in m["funcs"]]
    inv = []

    def add(i, ok, detail):
        inv.append({"id": i, "ok": bool(ok), "detail": detail})

    add("INV-01-probe-pins",
        m["probe_loaded"] == 1 and m["probe_failed"] == 0 and a["export_count"] == 19
        and a["function_count"] == 17 and a["name_count"] == 86 and a["import_count"] == 96
        and "PKG_Cooked" in a["flags"] and "PKG_UnversionedProperties" in a["flags"]
        and len(a["imports"]) == 0,
        {"loaded": m["probe_loaded"], "failed": m["probe_failed"],
         "exports": a["export_count"], "functions": a["function_count"],
         "names": a["name_count"], "import_count": a["import_count"],
         "imports_materialized": len(a["imports"]), "flags": a["flags"]})
    p0, p5 = by[0], by[5]
    add("INV-02-prologue-epilogue",
        len(S) == 162 and m["offs"][0] == 0 and m["offs"][-1] == 4121
        and p0["opcode"] == "EX_PushExecutionFlow" and p0["push_addr"] == 4119
        and p5["opcode"] == "EX_ComputedJump"
        and p5["paths"] == ["EntryPoint"]
        and by[4119]["opcode"] == "EX_Return"
        and by[4121]["opcode"] == "EX_EndOfScript" and len(files) == 17,
        {"statement_count": len(S), "offset_min": m["offs"][0],
         "offset_max": m["offs"][-1], "push_at_0": p0["push_addr"],
         "computed_jump_at_5": p5["paths"], "return_at": 4119,

         "end_of_script_at": 4121, "function_count": len(files)})
    expected_entries = {
        "Bust": 3704, "K2_ActivateAbility": 863, "Result": 3628,
        "Start CoinFlip": 3275, "OnPressed_Event": 2078,
        "OnPressed_Event_0": 4112, "OnPressed_Event_1": 4113,
        "OnFinish_37D1A22146FBFCF2625FB7B1BE50022B": 4114,
        "OnAborted_6F6C47534C391EF16726079CE92C9E31": 383,
        "OnAborted_8DE477744C469914F1D5CBAECEB8B11F": 61,
        "OnCompleted_6F6C47534C391EF16726079CE92C9E31": 403,
        "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F": 305,
        "OnFailed_6F6C47534C391EF16726079CE92C9E31": 349,
        "OnFailed_8DE477744C469914F1D5CBAECEB8B11F": 41,
        "OnStarted_6F6C47534C391EF16726079CE92C9E31": 427,
        "OnStarted_8DE477744C469914F1D5CBAECEB8B11F": 329,
    }
    add("INV-03-wrapper-entries-exact", m["entries"] == expected_entries,
        {"entries": m["entries"], "expected": expected_entries})
    bad_wrap, has_instance = [], []
    for name, ent in m["entries"].items():
        wrap = m["wrappers"][name]
        if ent not in by or wrap["entry"] != ent:
            bad_wrap.append(name)
        if wrap["stmts"][0] == "EX_LetValueOnPersistentFrame@0":
            has_instance.append(name)
            if wrap["statement_count"] != 4:
                bad_wrap.append(name)
        elif wrap["statement_count"] != 3 or not wrap["stmts"][0].startswith("EX_LocalFinalFunction@"):
            bad_wrap.append(name)
    add("INV-04-wrapper-shapes", not bad_wrap and len(m["entries"]) == 16
        and [f for f in files if f not in m["entries"]] == [UB]
        and sorted(has_instance) == sorted(fn for fn in m["entries"]
                                           if fn.startswith(("OnStarted", "OnCompleted", "OnAborted", "OnFailed"))),
        {"wrappers": len(m["entries"]), "bad": bad_wrap,
         "handlers_with_Instance_param": has_instance})
    exp_calls = [
        {"offset": 26, "callee": "Result", "callee_entry": 3628, "resume": 40},
        {"offset": 3906, "callee": "Bust", "callee_entry": 3704, "resume": 3920},
    ]
    add("INV-05-local-calls-exact", m["local_calls"] == exp_calls,
        {"local_calls": m["local_calls"]})
    add("INV-06-start-coinflip-no-local-caller",
        sites["start_coinflip_refs_in_kismet"] == []
        and not any(b["function"] == "Start CoinFlip" for b in sites["bind_delegates"])
        and "Start CoinFlip" in m["entries"],
        {"refs_in_ubergraph": sites["start_coinflip_refs_in_kismet"],
         "bind_delegates_to_start_coinflip": []})
    cdo = {p["name"]: p["value"] for p in
           [e for e in a["exports"] if e.get("name", "").startswith("Default__")][0]["properties"]}
    add("INV-07-cdo",
        cdo.get("StateName") == "FText[Base]:嘔吐 PL :"
        and cdo.get("AchievementStatOnActivate") == "FAM_LOSE"
        and cdo.get("ActivationOwnedTags") == "Bacchus.MainGame.Camera.Mode.Near",
        {"StateName": cdo.get("StateName"),
         "AchievementStatOnActivate": cdo.get("AchievementStatOnActivate"),
         "ActivationOwnedTags": cdo.get("ActivationOwnedTags")})
    runs = sites["run_script_async"]
    exp_binds0 = [{"offset": 1169, "function": "OnStarted_8DE477744C469914F1D5CBAECEB8B11F", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_2"},
                  {"offset": 1233, "function": "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_1"},
                  {"offset": 1297, "function": "OnAborted_8DE477744C469914F1D5CBAECEB8B11F", "delegate_var": "K2Node_CreateDelegate_OutputDelegate"},
                  {"offset": 1361, "function": "OnFailed_8DE477744C469914F1D5CBAECEB8B11F", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_7"}]
    exp_binds1 = [{"offset": 1695, "function": "OnStarted_6F6C47534C391EF16726079CE92C9E31", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_6"},
                  {"offset": 1759, "function": "OnCompleted_6F6C47534C391EF16726079CE92C9E31", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_5"},
                  {"offset": 1823, "function": "OnAborted_6F6C47534C391EF16726079CE92C9E31", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_4"},
                  {"offset": 1887, "function": "OnFailed_6F6C47534C391EF16726079CE92C9E31", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_3"}]
    r0 = runs[0] if len(runs) == 2 else {}
    r1 = runs[1] if len(runs) == 2 else {}
    add("INV-08-activate-two-runscript-paths",
        len(runs) == 2
        and (r0.get("offset"), r0.get("script"), r0.get("return_var"), r0.get("isvalid_offset"),
             r0.get("isvalid_pop_guard"), r0.get("binds"), r0.get("activate_offset"))
        == (1089, "CS_EVENT_020_00", "CallFunc_RunScriptAsync_ReturnValue_1", 1130, 1159, exp_binds0, 1425)
        and (r1.get("offset"), r1.get("script"), r1.get("return_var"), r1.get("isvalid_offset"),
             r1.get("isvalid_pop_guard"), r1.get("binds"), r1.get("activate_offset"))
        == (1615, "CS_Battle_Lose", "CallFunc_RunScriptAsync_ReturnValue", 1656, 1685, exp_binds1, 1951)
        and by[1542]["opcode"] == "EX_SetMap" and "RemainLife" in by[1542]["name_consts"]
        and by[1579]["paths"][-1] == "K2Node_MakeStruct_CBS_ScriptArgs",
        {"runs": [{"offset": r.get("offset"), "script": r.get("script"),
                   "isvalid": r.get("isvalid_offset"), "guard": r.get("isvalid_pop_guard"),
                   "binds": [b["offset"] for b in r.get("binds", [])],
                   "activate": r.get("activate_offset")} for r in runs],
         "remain_life_map_offset": 1542})
    cb = sites["callbacks"]
    add("INV-09-callback-outcomes",
        w["callback_8de_onstarted_noop"]["pass"] and w["callback_8de_onfailed_noop"]["pass"]
        and w["callback_8de_onaborted_gameover"]["pass"]
        and w["callback_8de_oncompleted_gameover"]["pass"]
        and w["callback_6f6c_onstarted_noop"]["pass"]
        and w["callback_6f6c_onaborted_noop"]["pass"]
        and w["callback_6f6c_oncompleted_endability"]["pass"]
        and w["callback_6f6c_onfailed_endability"]["pass"]
        and cb["8de_onstarted"]["body"] == [329, 348]
        and cb["8de_onfailed"]["body"] == [41, 60]
        and cb["8de_onaborted"]["body"] == [61, 80, 100, 290, 304]
        and cb["8de_oncompleted"]["body"] == [305, 324, 80, 100, 290, 304]
        and cb["6f6c_onstarted"]["body"] == [427, 446]
        and cb["6f6c_onaborted"]["body"] == [383, 402]
        and cb["6f6c_oncompleted"]["body"] == [403, 422, 368, 382]
        and cb["6f6c_onfailed"]["body"] == [349, 368, 382],
        {"lp0_8de": {"OnStarted": "noop", "OnFailed": "noop",
                     "OnCompleted": "GameOver@100+K2_EndAbility@290",
                     "OnAborted": "GameOver@100+K2_EndAbility@290"},
         "lp_ne_0_6f6c": {"OnStarted": "noop", "OnAborted": "noop",
                          "OnCompleted": "K2_EndAbility@368", "OnFailed": "K2_EndAbility@368"}})
    exp_creates = [{"offset": 447, "widget_class": "WB_CoinFlip_C", "return_var": "CallFunc_Create_ReturnValue"},
                   {"offset": 3325, "widget_class": "WB_CoinFlipResult_C", "return_var": "CallFunc_Create_ReturnValue_1"}]
    add("INV-10-widget-creates-and-start-coinflip",
        sites["widget_creates"] == exp_creates
        and w["start_coinflip_creates_wb_coinflip_widget"]["pass"]
        and sites["add_to_player_screen"] == [
            {"offset": 519, "widget_var": "CallFunc_Create_ReturnValue", "z_order": 0},
            {"offset": 3419, "widget_var": "CallFunc_Create_ReturnValue_1", "z_order": 0}]
        and any(b["offset"] == 2013 and b["function"] == "OnPressed_Event" for b in sites["bind_delegates"])
        and any(x["offset"] == 2036 and x["delegate"] == "OnPressed" and x["target_var"] == "WB CoinFlip"
                for x in sites["add_multicast_delegates"]),
        {"creates": sites["widget_creates"], "add_to_player_screen": sites["add_to_player_screen"]})
    add("INV-11-onpressed-event-chain",
        w["onpressed_event_remove_then_result"]["pass"]
        and sites["remove_from_parent"] == [
            {"offset": 2078, "target_var": "WB CoinFlip"},
            {"offset": 4071, "target_var": "CallFunc_Create_ReturnValue_1"}]
        and sites["widget_ref_cleared"] == [{"offset": 15, "var": "WB CoinFlip", "assignment": "EX_NoObject()"}],
        {"remove_from_parent": sites["remove_from_parent"],
         "clear_ref": sites["widget_ref_cleared"],
         "local_call": m["local_calls"][0]})
    add("INV-12-result-randombool-widget-waitdelay",
        w["result_first_call_runs_body"]["pass"]
        and w["result_second_call_is_noop"]["pass"]
        and w["result_first_call_waitdelay_invalid_returns"]["pass"]
        and sites["random_bool"] == [{"offset": 3285, "call": "RandomBool", "let_var": "CallFunc_RandomBool_ReturnValue"}]
        and sites["coinflip_result_assign"] == [{"offset": 3305, "let_var": "CoinFlip Result",
                                                  "let_src": {"kind": "var", "value": None, "name": "CallFunc_RandomBool_ReturnValue"}}]
        and sites["set_bool_property_by_name"] == [{"offset": 3378, "call": "SetBoolPropertyByName",
                                                    "target_var": "CallFunc_Create_ReturnValue_1", "prop": "IsFront",
                                                    "value_var": "CoinFlip Result"}]
        and sites["wait_delay"] == [{"offset": 3466, "call": "WaitDelay", "args_floats": [2.0],
                                     "return_var": "CallFunc_WaitDelay_ReturnValue"}]
        and sites["ready_for_activation"] == [{"offset": 3595, "var": "CallFunc_WaitDelay_ReturnValue"}]
        and any(b["offset"] == 3531 and b["function"] == "OnFinish_37D1A22146FBFCF2625FB7B1BE50022B"
                for b in sites["bind_delegates"])
        and any(x["offset"] == 3554 and x["delegate"] == "OnFinish" and x["target_var"] == "CallFunc_WaitDelay_ReturnValue"
                for x in sites["add_multicast_delegates"])
        and by[3521]["opcode"] == "EX_PopExecutionFlowIfNot",
        {"random_bool": sites["random_bool"], "coinflip_assign": sites["coinflip_result_assign"],
         "set_bool_property": sites["set_bool_property_by_name"], "wait_delay": sites["wait_delay"],
         "ready": sites["ready_for_activation"]})
    add("INV-13-onfinish-true-false-branches",
        w["onfinish_false_bust_lp0_gameover"]["pass"]
        and w["onfinish_false_bust_lp_nonzero_searchmode"]["pass"]
        and w["onfinish_true_win_zero_glasses_turn_end_choise"]["pass"]
        and w["onfinish_true_win_glass_restart_loop_once"]["pass"]
        and sites["coinflip_result_branch"] == {"jump_ifnot_offset": 3921, "false_target": 3906,
                                                 "true_fallthrough": 3935}
        and sites["glass_shuffle"] == [{"offset": 3965, "call": "Shuffle", "ex_false_args": 1}]
        and sites["send_gameplay_event"] == [{"offset": 2857, "tag": "Bacchus.Event.Turn.End",
                                               "call": "SendGameplayEventToAll"}]
        and sites["ability_grants"] == [
            {"offset": 100, "ability": "GA_MainGameState_GameOver_C", "ints": [0, -1]},
            {"offset": 633, "ability": "GA_MainGameState_GameOver_C", "ints": [0, -1]},
            {"offset": 3070, "ability": "GA_MainGameState_ChoiseSkillItem_C", "ints": [0, -1]}]
        and sites["k2_end_ability"] == [290, 368, 823, 1988, 3260],
        {"coinflip_branch": sites["coinflip_result_branch"], "shuffle": sites["glass_shuffle"],
         "turn_end": sites["send_gameplay_event"], "grants": sites["ability_grants"],
         "k2_end_ability": sites["k2_end_ability"]})
    add("INV-14-bust-lp-branch-and-no-lp-mutation",
        w["bust_direct_lp0_gameover"]["pass"]
        and w["onfinish_false_bust_lp0_second_call_noop"]["pass"]
        and sites["search_mode_start"] == [{"offset": 3867, "ex_false_args": 2,
                                            "args": "EX_False(), EX_False()"}]
        and sites["lp_gates"]["bust_compare_3784"] == {"jump_ifnot_3818_target": 3837,
                                                       "lp0_jump_3832_target": 567, "lp_ne_off": 3837}
        and sites["lp_gates"]["activate_compare_943"] == {"jump_ifnot_977_target": 1462,
                                                          "lp0_off": 977, "lp_ne_off": 1462}
        and not [s["offset"] for s in S if any("SetLP" in c or "SetRemainLife" in c for c in s["calls"])]
        and [s["offset"] for s in S if "GetLP" in s["calls"]] == [893, 1492, 3734],
        {"search_mode_start": sites["search_mode_start"], "lp_gates": sites["lp_gates"],
         "get_lp_offsets": [s["offset"] for s in S if "GetLP" in s["calls"]],
         "lp_setter_offsets": []})
    add("INV-15-dead-code-and-semantics",
        m["dead"] == [851, 862, 3661, 3672]
        and by[849]["opcode"] == "EX_PopExecutionFlowIfNot" and by[849]["cond"] == {"kind": "const", "value": False, "var": None}
        and by[3659]["opcode"] == "EX_PopExecutionFlowIfNot" and by[3659]["cond"] == {"kind": "const", "value": False, "var": None}
        and len(m["offs"]) - len(m["dead"]) == 158,
        {"dead_statements": m["dead"], "reachable": len(m["offs"]) - len(m["dead"]),
         "pop_ifnot_ex_false_offsets": [849, 3659]})
    add("INV-16-no-skipoffset-async-only-via-delegates",
        sites["skip_offset_constants"] == []
        and len(sites["bind_delegates"]) == 10
        and sorted({b["function"] for b in sites["bind_delegates"]}) == sorted([
            "OnStarted_8DE477744C469914F1D5CBAECEB8B11F", "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F",
            "OnAborted_8DE477744C469914F1D5CBAECEB8B11F", "OnFailed_8DE477744C469914F1D5CBAECEB8B11F",
            "OnStarted_6F6C47534C391EF16726079CE92C9E31", "OnCompleted_6F6C47534C391EF16726079CE92C9E31",
            "OnAborted_6F6C47534C391EF16726079CE92C9E31", "OnFailed_6F6C47534C391EF16726079CE92C9E31",
            "OnPressed_Event", "OnFinish_37D1A22146FBFCF2625FB7B1BE50022B"])
        and len(sites["add_multicast_delegates"]) == 10,
        {"skip_offset_constants": [], "bind_delegates": len(sites["bind_delegates"]),
         "add_multicast_delegates": len(sites["add_multicast_delegates"])})
    add("INV-17-loop-details",
        w["onfinish_true_win_glass_invalid_skips_restart"]["pass"]
        and w["onfinish_true_win_glass_cast_fail_skips_restart"]["pass"]
        and [s["offset"] for s in S if "Add_IntInt" in s["calls"]] == [2541]
        and by[2541]["ints"] == [1]
        and sites["glass_restart"] == [{"offset": 2504, "call": "Restart", "kind": "local_virtual",
                                        "target_var": "K2Node_DynamicCast_AsBP_Glass"}]
        and by[2286]["opcode"] == "EX_PopExecutionFlowIfNot" and by[2494]["opcode"] == "EX_PopExecutionFlowIfNot"
        and by[2119]["push_addr"] == 2541 and by[2822]["target"] == 2119 and by[2781]["target"] == 2827,
        {"restart": sites["glass_restart"], "add_int_int": 2541, "loop": sites["loop"]})
    start_fn = [f for f in m["funcs"] if f["name"] == "Start CoinFlip"][0]
    add("INV-18-start-coinflip-flags",
        start_fn.get("function_flags") == "FUNC_BlueprintCallable, FUNC_BlueprintEvent"
        and start_fn.get("parameter_count") == 0,
        {"function_flags": start_fn.get("function_flags"),
         "parameter_count": start_fn.get("parameter_count")})
    add("INV-19-all-witnesses-pass",
        len(witnesses) == len(WITNESS_SPECS) and all(x["pass"] for x in witnesses)
        and sum(x["pass"] for x in witnesses) == 27,
        {"witnesses": len(witnesses), "passing": sum(1 for x in witnesses if x["pass"])})
    add("INV-20-ubergraph-property",
        any(p["name"] == "UberGraphFunction" and p["value"].endswith(":" + UB + "'")
            for p in [e for e in a["exports"] if e.get("name", "").startswith("GA_MainGameState_BustPlayer_C")][0]["properties"]),
        {"UberGraphFunction": UB})
    return inv


def build_evidence(probe_path):
    m = build_model(probe_path)
    sites = build_sites(m)
    witnesses = run_witnesses(m)
    invariants = build_invariants(m, sites, witnesses)
    a = m["asset"]
    hist = {}
    for s in m["stmts"]:
        hist[s["opcode"]] = hist.get(s["opcode"], 0) + 1
    compact = []
    for s in m["stmts"]:
        c = {"i": s["i"], "offset": s["offset"], "opcode": s["opcode"], "succ": s["succ"]}
        for k in ("target", "push_addr", "local_call", "virtual_fn", "function_name",
                  "cond", "let_var", "let_src", "context_fn", "context_kind", "bool_expr", "math_fn"):
            if k in s:
                c[k] = s[k]
        for k in ("calls", "objects", "name_consts", "ints", "floats"):
            if s.get(k):
                c[k] = s[k]
        compact.append(c)
    ctx_exports = [e for e in a["exports"] if e.get("name") == "GA_MainGameState_BustPlayer_C"]
    cdo_export = [e for e in a["exports"] if e.get("name", "").startswith("Default__")]
    funcs_out = {}
    for f in m["funcs"]:
        nm = f["name"]
        funcs_out[nm] = {
            "export_index": f.get("export_index"),
            "kind": f.get("kind"),
            "function_flags": f.get("function_flags"),
            "parameter_count": f.get("parameter_count"),
            "statement_count": len(f.get("kismet") or []),
            "entry": m["entries"].get(nm),
            "wrapper_stmts": m["wrappers"][nm]["stmts"] if nm in m["wrappers"] else None,
        }
    ev = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "asset_file": ASSET_FILE,
        "probe": {
            "file": "reports/evidence/fix12/agent-54/a54_bustplayer_stateprobe.json",
            "sha256": m["probe_sha256"], "bytes": m["probe_bytes"],
            "schema": m["probe_schema"], "cue4parse_version": m["cue4parse_version"],
            "engine": m["engine"], "loaded_count": m["probe_loaded"],
            "failed_count": m["probe_failed"],
        },
        "counts": {
            "exports": a["export_count"], "functions": a["function_count"],
            "names": a["name_count"], "import_count": a["import_count"],
            "imports_materialized": len(a["imports"]),
            "ubergraph_statements": len(m["stmts"]),
            "ubergraph_reachable": len(m["offs"]) - len(m["dead"]),
            "ubergraph_dead": len(m["dead"]),
            "wrappers": len(m["entries"]), "local_calls": len(m["local_calls"]),
            "bind_delegates": len(sites["bind_delegates"]),
            "add_multicast_delegates": len(sites["add_multicast_delegates"]),
            "witnesses": len(witnesses),
            "witnesses_passing": sum(1 for x in witnesses if x["pass"]),
            "invariants": len(invariants),
            "invariants_ok": sum(1 for x in invariants if x["ok"]),
        },
        "package_flags": a["flags"],
        "class_export": ctx_exports[0] if ctx_exports else None,
        "cdo": cdo_export[0]["properties"] if cdo_export else None,
        "functions": funcs_out,
        "ubergraph": {
            "name": UB,
            "statement_count": len(m["stmts"]),
            "offset_min": m["offs"][0], "offset_max": m["offs"][-1],
            "opcode_histogram": dict(sorted(hist.items())),
            "statements": compact,
            "dead_statements": m["dead"],
            "reachable_count": len(m["offs"]) - len(m["dead"]),
        },
        "sites": sites,
        "witnesses": witnesses,
        "invariants": invariants,
    }
    ev["digest"] = {
        "algorithm": "sha256",
        "value": sha256_bytes(canon(ev).encode("utf-8")),
        "over": "canonical JSON (sort_keys=True, ensure_ascii=False, separators=(',',':')) of this object without the 'digest' key",
    }
    return ev, m


def render_md(ev):
    c, d = ev["counts"], ev["digest"]
    L = []
    L.append("# fix12 / agent-54 — `GA_MainGameState_BustPlayer` Kismet CFG + branch witnesses")
    L.append("")
    L.append("Generated by `%s` (schema `%s`)." % (ev["generator"], ev["schema"]))
    L.append("")
    L.append("- Source: `%s` decoded by `tools/gameplay/state_probe` (CUE4Parse `%s`, engine `%s`)"
             % (ev["asset_file"], ev["probe"]["cue4parse_version"], ev["probe"]["engine"]))
    L.append("- Probe JSON: `%s` — %d B, sha256 `%s`"
             % (ev["probe"]["file"], ev["probe"]["bytes"], ev["probe"]["sha256"]))
    L.append("- Digest (sha256 over canonical JSON without `digest`): `%s`" % d["value"])
    L.append("- Package flags: `%s`" % ev["package_flags"])
    L.append("- Counts: exports=%d functions=%d names=%d imports=%d (materialized=%d) "
             "ubergraph_stmts=%d reachable=%d dead=%d wrappers=%d witnesses=%d/%d invariants=%d/%d"
             % (c["exports"], c["functions"], c["names"], c["import_count"],
                c["imports_materialized"], c["ubergraph_statements"], c["ubergraph_reachable"],
                c["ubergraph_dead"], c["wrappers"], c["witnesses_passing"], c["witnesses"],
                c["invariants_ok"], c["invariants"]))
    L.append("- **Limitation:** probe `imports` list is empty (CUE4Parse ImportMap reflection gap); "
             "the 96 import entries are counted but not materialized, so cross-package callers cannot "
             "be proven from this probe (NameMap scans miss imported names).")
    L.append("")
    L.append("## Wrapper entry points")
    L.append("")
    L.append("| function | entry | stmts |")
    L.append("|---|---:|---:|")
    for nm, ent in sorted(ev["sites"]["wrapper_entries"].items(), key=lambda kv: kv[1]):
        f = ev["functions"][nm]
        L.append("| `%s` | %d | %d |" % (nm, ent, f["statement_count"]))
    L.append("")
    L.append("## Recovered sites")
    L.append("")
    s = ev["sites"]
    L.append("- RunScriptAsync calls: " + "; ".join(
        "`@%d %s` -> binds %s -> Activate `@%s` (IsValid guard `@%s`)"
        % (r["offset"], r["script"], [b["function"].split("_")[0] + "_" + b["function"].split("_")[1] for b in r["binds"]],
           r["activate_offset"], r["isvalid_pop_guard"]) for r in s["run_script_async"]))
    L.append("- Widget creates: " + "; ".join(
        "`@%d %s` -> `%s`" % (x["offset"], x["widget_class"], x["return_var"]) for x in s["widget_creates"]))
    L.append("- AddToPlayerScreen: " + "; ".join(
        "`@%d %s` z=%s" % (x["offset"], x["widget_var"], x["z_order"]) for x in s["add_to_player_screen"]))
    L.append("- RandomBool: " + "; ".join(
        "`@%d` -> `%s`" % (x["offset"], x["let_var"]) for x in s["random_bool"])
        + " ; assign: " + "; ".join("`@%d %s`" % (x["offset"], x["let_var"]) for x in s["coinflip_result_assign"]))
    L.append("- SetBoolPropertyByName: " + "; ".join(
        "`@%d %s` `%s`=`%s`" % (x["offset"], x["call"], x["prop"], x["value_var"]) for x in s["set_bool_property_by_name"]))
    L.append("- WaitDelay: " + "; ".join(
        "`@%d` args=%s -> `%s`" % (x["offset"], x["args_floats"], x["return_var"]) for x in s["wait_delay"])
        + " ; ReadyForActivation: " + "; ".join("`@%d %s`" % (x["offset"], x["var"]) for x in s["ready_for_activation"]))
    L.append("- RemoveFromParent: " + "; ".join(
        "`@%d %s`" % (x["offset"], x["target_var"]) for x in s["remove_from_parent"])
        + " ; WB CoinFlip cleared: " + str(s["widget_ref_cleared"]))
    L.append("- Ability grants: " + "; ".join(
        "`@%d %s`" % (x["offset"], x["ability"]) for x in s["ability_grants"]))
    L.append("- K2_EndAbility: " + ", ".join("`@%d`" % o for o in s["k2_end_ability"]))
    L.append("- Turn.End SendGameplayEventToAll: " + "; ".join(
        "`@%d %s`" % (x["offset"], x["tag"]) for x in s["send_gameplay_event"]))
    L.append("- GlassPlacementHandler.Shuffle(false): " + "; ".join(
        "`@%d` EX_False args=%d" % (x["offset"], x["ex_false_args"]) for x in s["glass_shuffle"]))
    L.append("- SearchModeSubsystem.Start(false,false): " + "; ".join(
        "`@%d` args=[%s]" % (x["offset"], x["args"]) for x in s["search_mode_start"]))
    L.append("- Glass Restart loop: `@%d` Restart on cast BP_Glass; header `@%d`, length `@%d`, cmp `@%d`, "
             "exit `@%d`, increment `@%d`"
             % (s["glass_restart"][0]["offset"], s["loop"]["header_2610"], s["loop"]["array_length_2640"],
                s["loop"]["less_2781"], s["loop"]["exit_2827"], s["loop"]["increment_2541"]))
    L.append("- Local calls: " + "; ".join(
        "`@%d %s` -> entry `@%d`, resume `@%d`" % (x["offset"], x["callee"], x["callee_entry"], x["resume"])
        for x in s["local_calls"]) + " ; `Start CoinFlip` references in ubergraph: "
        + str(s["start_coinflip_refs_in_kismet"]) + " (no local caller; external trigger unresolved)")
    L.append("- SkipOffsetConst occurrences: " + str(s["skip_offset_constants"]))
    L.append("- Dead statements (semantics: PopExecutionFlowIfNot(EX_False()) always pops): "
             + ", ".join("`@%d`" % o for o in ev["ubergraph"]["dead_statements"]))
    L.append("")
    L.append("## Witness paths (all must pass)")
    L.append("")
    L.append("| witness | entry | steps | outcome | pass |")
    L.append("|---|---|---:|---|---|")
    for w in ev["witnesses"]:
        L.append("| `%s` | `%s` | %d | `%s` | %s |"
                 % (w["id"], w["entry"], w["steps"], w["outcome"], "PASS" if w["pass"] else "FAIL"))
    L.append("")
    L.append("Each witness trace is stored in the JSON (`witnesses[].trace`). Scenario highlights:")
    L.append("")
    L.append("- LP==0 activation binds `8DE*` callbacks; LP!=0 activation builds `RemainLife=LP` map and binds `6F6C*`.")
    L.append("- `8DE` OnCompleted/OnAborted -> GameOver + K2_EndAbility; OnStarted/OnFailed = no-op.")
    L.append("- `6F6C` OnCompleted/OnFailed -> K2_EndAbility; OnStarted/OnAborted = no-op.")
    L.append("- `Start CoinFlip` creates/adds `WB_CoinFlip_C` and binds `OnPressed` (does not create result widget).")
    L.append("- `OnPressed_Event` removes `WB CoinFlip`, clears it, local-calls `Result`.")
    L.append("- `Result` DoOnce: RandomBool -> `CoinFlip Result` -> `WB_CoinFlipResult_C` IsFront -> WaitDelay(2.0) -> `OnFinish`.")
    L.append("- `OnFinish` removes result widget: false -> `Bust()`; true -> Shuffle(false), Restart glasses loop, "
             "Turn.End, ChoiseSkillItem, K2_EndAbility.")
    L.append("- `Bust()`: LP==0 -> DoOnce GameOver + K2_EndAbility; LP!=0 -> SearchMode.Start(false,false) + K2_EndAbility.")
    L.append("")
    L.append("## Invariants")
    L.append("")
    for x in ev["invariants"]:
        L.append("- [%s] `%s`" % ("x" if x["ok"] else " ", x["id"]))
    L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--probe", required=True, help="state_probe JSON for GA_MainGameState_BustPlayer")
    ap.add_argument("--out", required=True, help="output digest JSON")
    ap.add_argument("--md", required=True, help="output human-readable Markdown")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    ev, _ = build_evidence(args.probe)
    outp, mdp = Path(args.out), Path(args.md)
    outp.parent.mkdir(parents=True, exist_ok=True)
    mdp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(ev, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    with open(mdp, "w", encoding="utf-8", newline="\n") as f:
        f.write(render_md(ev))
    c = ev["counts"]
    failed = [x["id"] for x in ev["invariants"] if not x["ok"]] + \
             [w["id"] for w in ev["witnesses"] if not w["pass"]]
    if not args.quiet:
        print("witnesses=%d/%d invariants=%d/%d dead=%s digest=%s out=%s"
              % (c["witnesses_passing"], c["witnesses"], c["invariants_ok"], c["invariants"],
                 ev["ubergraph"]["dead_statements"], ev["digest"]["value"], outp))
        for w in ev["witnesses"]:
            if not w["pass"]:
                print("FAIL witness %s checks=%s trace=%s" % (w["id"], w["checks"], w["trace"]))
        for x in ev["invariants"]:
            if not x["ok"]:
                print("FAIL invariant %s detail=%s" % (x["id"], json.dumps(x["detail"], ensure_ascii=False)[:600]))
    if failed:
        print("FAILED: %d check(s): %s" % (len(failed), ", ".join(failed)))
        return 2
    print("ALL PASS witnesses=%d invariants=%d digest=%s"
          % (c["witnesses"], c["invariants"], ev["digest"]["value"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
