#!/usr/bin/env python3
"""Lift CUE4Parse Kismet ASTs from the p10 raw UI flow dump (task p10).

Input: raw dump produced by ``tools/ue5/ui_flow_extract`` (external cache dir,
never committed; schema ``dgps4.ui_flow_raw/1``): one JSON per ``WB_*.uasset``
package with every UFunction's ``ScriptBytecode`` serialized as reflection-based
Kismet tokens.

Output: compact, deterministic ``analysis/ui/umg_bytecode_lift.json``
(schema ``dgps4.umg_bytecode_lift/1``) with, for every one of the 451 widget
Blueprint functions:

- ``pseudocode``: human-readable lines (UE Blueprint bytecode semantics:
  ``EX_Let*`` assignments, ``EX_Context`` member/call dispatch, ``EX_*Function``
  calls, jumps, delegates, switches, casts, text constants, literals);
- ``basic_blocks`` for uber-graph functions (``ExecuteUbergraph_*``) keyed by
  bytecode offset, so wrapper functions that call
  ``ExecuteUbergraph_<Widget>(<EntryOffset>)`` map to a concrete block;
- per-package ``summary``: calls, virtual calls, literal strings/text keys,
  soft-object paths, name constants, delegates, animations, obvious timers.

This script is stdlib-only and deterministic. It contains no original game
bytes; the raw dump lives outside the repository and is only used as input.

Usage:
  python tools/ui/lift_kismet.py --raw C:/dgps4-a12/work/p10/ui_flow_raw \
      --out analysis/ui/umg_bytecode_lift.json
  python tools/ui/lift_kismet.py --check   # regenerate in memory and compare
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.umg_bytecode_lift/1"
GENERATOR = "tools/ui/lift_kismet.py"
GENERATOR_VERSION = "1.0.0"

DEFAULT_RAW = r"C:\dgps4-a12\work\p10\ui_flow_raw"
DEFAULT_OUT = "analysis/ui/umg_bytecode_lift.json"

# Blueprint token kinds that are pure expressions and not top-level statements.
EXPR_TOKENS = {
    "EX_LocalVariable", "EX_InstanceVariable", "EX_LocalOutVariable",
    "EX_Self", "EX_IntConst", "EX_Int64Const", "EX_FloatConst",
    "EX_DoubleConst", "EX_ByteConst", "EX_True", "EX_False",
    "EX_StringConst", "EX_UnicodeStringConst", "EX_NameConst",
    "EX_TextConst", "EX_ObjectConst", "EX_NoObject", "EX_Nothing",
    "EX_SoftObjectConst", "EX_VectorConst", "EX_RotationConst",
    "EX_StructConst", "EX_MapConst", "EX_ArrayGetByRef",
    "EX_StructMemberContext", "EX_InterfaceContext", "EX_SkipOffsetConst",
    "EX_Cast", "EX_DynamicCast", "EX_ObjToInterfaceCast",
    "EX_CallMath", "EX_FinalFunction", "EX_LocalFinalFunction",
    "EX_VirtualFunction", "EX_LocalVirtualFunction", "EX_Context",
    "EX_BindDelegate", "EX_AddMulticastDelegate",
    "EX_RemoveMulticastDelegate", "EX_CallMulticastDelegate",
    "EX_SetArray", "EX_SwitchValue", "EX_ComputedJump",
}

TF = {
    "EX_LocalVariable": "local",
    "EX_InstanceVariable": "self",
    "EX_LocalOutVariable": "out",
}


def _var_name(v: Any) -> str:
    """Return the property name of a variable reference node."""
    if not isinstance(v, dict):
        return "?"
    var = v.get("Variable")
    if isinstance(var, dict):
        prop = var.get("Property")
        if isinstance(prop, dict):
            return str(prop.get("Name", "?"))
        if isinstance(prop, list):  # array element property list
            return "?"
    if isinstance(var, dict) and "Property" in var:
        return str(var["Property"])
    return "?"


def _var_type(v: Any) -> str:
    if not isinstance(v, dict):
        return ""
    var = v.get("Variable")
    if isinstance(var, dict):
        prop = var.get("Property")
        if isinstance(prop, dict):
            return str(prop.get("Type", ""))
    return ""


def _obj_name(node: Any) -> str:
    if isinstance(node, dict):
        on = node.get("ObjectName")
        if isinstance(on, str):
            return on
        op = node.get("ObjectPath")
        if isinstance(op, str):
            return op
    return ""


def _short_class_func(raw: str) -> str:
    """'Class'BCS_PlayerProgressSubsystem:DeleteSaveData'' -> 'BCS_PlayerProgressSubsystem.DeleteSaveData'."""
    m = re.match(r"^Class'([^':]+):([^']*)'$", raw)
    if m:
        return f"{m.group(1)}.{m.group(2)}"
    m = re.match(r"^Function'([^':]+):([^']*)'$", raw)
    if m:
        return f"{m.group(1)}.{m.group(2)}"
    return raw


def _fmt_num(v: Any) -> str:
    if isinstance(v, float):
        s = f"{v:.6g}"
        return s
    return str(v)


class Lifter:
    def __init__(self) -> None:
        self.strings: list[str] = []
        self.text_consts: list[dict] = []
        self.soft_objects: list[str] = []
        self.names: list[str] = []
        self.calls: list[str] = []
        self.virtual_calls: list[str] = []
        self.delegates: list[dict] = []

    # -- expressions -----------------------------------------------------
    def expr(self, e: Any, depth: int = 0) -> str:
        if e is None:
            return "null"
        if not isinstance(e, dict):
            return json.dumps(e, ensure_ascii=False)
        if depth > 40:
            return "<depth>"
        tok = e.get("Token")
        if tok is None:
            return json.dumps(e, ensure_ascii=False)[:120]
        d = depth + 1
        if tok == "EX_Self":
            return "self"
        if tok in TF:
            return _var_name(e)
        if tok == "EX_IntConst":
            return str(e.get("Value"))
        if tok == "EX_Int64Const":
            return str(e.get("Value"))
        if tok == "EX_FloatConst":
            return _fmt_num(e.get("Value"))
        if tok == "EX_DoubleConst":
            return _fmt_num(e.get("Value"))
        if tok == "EX_ByteConst":
            return str(e.get("Value"))
        if tok == "EX_True":
            return "true"
        if tok == "EX_False":
            return "false"
        if tok == "EX_StringConst":
            s = e.get("Value", "")
            self.strings.append(s)
            return json.dumps(s, ensure_ascii=False)
        if tok == "EX_UnicodeStringConst":
            s = e.get("Value", "")
            self.strings.append(s)
            return json.dumps(s, ensure_ascii=False)
        if tok == "EX_NameConst":
            v = str(e.get("Value", ""))
            self.names.append(v)
            return f'Name("{v}")'
        if tok == "EX_TextConst":
            v = e.get("Value")
            if isinstance(v, dict):
                src = self.expr(v.get("SourceString"), d)
                key = self.expr(v.get("KeyString"), d)
                ns = self.expr(v.get("Namespace"), d)
                raw = {
                    "source": (v.get("SourceString") or {}).get("Value"),
                    "key": (v.get("KeyString") or {}).get("Value"),
                    "namespace": (v.get("Namespace") or {}).get("Value"),
                }
                self.text_consts.append(raw)
                return f"Text(Source={src}, Key={key}, Namespace={ns})"
            return f"Text({v})"
        if tok == "EX_ObjectConst":
            return _obj_name(e.get("Value")) or "None"
        if tok == "EX_NoObject":
            return "None"
        if tok == "EX_Nothing":
            return "()"
        if tok == "EX_SoftObjectConst":
            inner = self.expr(e.get("Value"), d)
            raw = (e.get("Value") or {}).get("Value")
            if isinstance(raw, str):
                self.soft_objects.append(raw)
            return f"SoftObject({inner})"
        if tok in ("EX_VectorConst", "EX_RotationConst"):
            return f"{tok}({json.dumps(e.get('Value'), ensure_ascii=False)})"
        if tok == "EX_StructConst":
            props = e.get("Properties") or []
            vals = ", ".join(self.expr(p, d) for p in props)
            return f"MakeStruct({_short_class_func(_obj_name(e.get('Struct')))}, [{vals}])"
        if tok == "EX_MapConst":
            return "MakeMap({})"
        if tok == "EX_ArrayGetByRef":
            return f"{self.expr(e.get('ArrayVariable'), d)}[{self.expr(e.get('ArrayIndex'), d)}]"
        if tok == "EX_StructMemberContext":
            prop = e.get("Property") or {}
            path = prop.get("Path") if isinstance(prop, dict) else None
            pn = ".".join(path) if isinstance(path, list) else str(path)
            return f"{self.expr(e.get('StructExpression'), d)}.{pn}"
        if tok == "EX_InterfaceContext":
            return self.expr(e.get("InterfaceValue"), d)
        if tok == "EX_SkipOffsetConst":
            return f"skip({e.get('Value')})"
        if tok == "EX_Cast":
            conv = {0: "bool", 1: "int", 2: "byte", 3: "float?", 4: "string?", 5: "name?"}
            ct = e.get("ConversionType")
            return f"{conv.get(ct, 'cast' + str(ct))}({self.expr(e.get('Target'), d)})"
        if tok == "EX_DynamicCast":
            return f"Cast({self.expr(e.get('Target'), d)}, {_short_class_func(_obj_name(e.get('ClassPtr')))})"
        if tok == "EX_ObjToInterfaceCast":
            return f"CastInterface({self.expr(e.get('Target'), d)}, {_short_class_func(_obj_name(e.get('ClassPtr')))})"
        if tok == "EX_CallMath":
            fn = _short_class_func(_obj_name(e.get("StackNode")))
            self.calls.append(fn)
            args = ", ".join(self.expr(p, d) for p in (e.get("Parameters") or []))
            return f"{fn}({args})"
        if tok == "EX_FinalFunction":
            fn = _short_class_func(_obj_name(e.get("StackNode")))
            self.calls.append(fn)
            args = ", ".join(self.expr(p, d) for p in (e.get("Parameters") or []))
            return f"{fn}({args})"
        if tok == "EX_LocalFinalFunction":
            fn = _short_class_func(_obj_name(e.get("StackNode")))
            self.calls.append(fn)
            args = ", ".join(self.expr(p, d) for p in (e.get("Parameters") or []))
            return f"{fn}({args})"
        if tok in ("EX_VirtualFunction", "EX_LocalVirtualFunction"):
            name = str(e.get("VirtualFunctionName", "?"))
            self.virtual_calls.append(name)
            args = ", ".join(self.expr(p, d) for p in (e.get("Parameters") or []))
            return f"{name}({args})"
        if tok == "EX_Context":
            obj = self.expr(e.get("ObjectExpression"), d)
            ce = e.get("ContextExpression")
            ctok = ce.get("Token") if isinstance(ce, dict) else None
            if ctok in ("EX_VirtualFunction", "EX_LocalVirtualFunction"):
                name = str(ce.get("VirtualFunctionName", "?"))
                self.virtual_calls.append(name)
                args = ", ".join(self.expr(p, d) for p in (ce.get("Parameters") or []))
                return f"{obj}.{name}({args})"
            if ctok in ("EX_FinalFunction", "EX_LocalFinalFunction", "EX_CallMath"):
                fn = _short_class_func(_obj_name(ce.get("StackNode")))
                self.calls.append(fn)
                args = ", ".join(self.expr(p, d) for p in (ce.get("Parameters") or []))
                return f"{obj}->{fn}({args})"
            inner = self.expr(ce, d)
            rv = e.get("RValuePointer")
            if isinstance(rv, dict):
                prop = rv.get("Property")
                if isinstance(prop, dict) and prop.get("Name"):
                    return f"{obj}.{prop['Name']}[{e.get('Offset')}]"
            return f"{obj}@{e.get('Offset')}.{inner}"
        if tok == "EX_BindDelegate":
            fn = str(e.get("FunctionName", "?"))
            obj = self.expr(e.get("ObjectTerm"), d)
            dele = self.expr(e.get("Delegate"), d)
            self.delegates.append({"function": fn, "object": obj, "delegate": dele})
            return f"BindDelegate({dele} -> {obj}.{fn})"
        if tok == "EX_AddMulticastDelegate":
            return f"AddDelegate({self.expr(e.get('Delegate'), d)}, {self.expr(e.get('DelegateToAdd'), d)})"
        if tok == "EX_RemoveMulticastDelegate":
            return f"RemoveDelegate({self.expr(e.get('Delegate'), d)}, {self.expr(e.get('DelegateToAdd'), d)})"
        if tok == "EX_CallMulticastDelegate":
            fn = _short_class_func(_obj_name(e.get("StackNode")))
            args = ", ".join(self.expr(p, d) for p in (e.get("Parameters") or []))
            return f"CallDelegate({fn}, {self.expr(e.get('Delegate'), d)})({args})"
        if tok == "EX_SetArray":
            elems = ", ".join(self.expr(x, d) for x in (e.get("Elements") or []))
            return f"{self.expr(e.get('AssigningProperty'), d)} = [{elems}]"
        if tok == "EX_SwitchValue":
            idx = self.expr(e.get("IndexTerm"), d)
            cases = []
            for c in (e.get("Cases") or []):
                cases.append(f"{self.expr(c.get('CaseIndexValueTerm'), d)} => {self.expr(c.get('CaseTerm'), d)}")
            default = self.expr(e.get("DefaultTerm"), d)
            return f"Switch({idx}) {{ " + "; ".join(cases) + f"; default => {default} }}"
        if tok in ("EX_Jump", "EX_JumpIfNot", "EX_PushExecutionFlow", "EX_PopExecutionFlow",
                   "EX_PopExecutionFlowIfNot", "EX_ComputedJump", "EX_Return"):
            return self.stmt(e)
        return f"{tok}(...)"

    # -- statements ------------------------------------------------------
    def stmt(self, s: Any, indent: str = "") -> str:
        if not isinstance(s, dict):
            return indent + json.dumps(s, ensure_ascii=False)[:100]
        tok = s.get("Token")
        d = 1
        if tok in ("EX_Let", "EX_LetBool", "EX_LetObj"):
            lhs = self.expr(s.get("Variable"), d)
            rhs = self.expr(s.get("Assignment"), d)
            # EX_Let carries Property (default value target info) + Variable + Assignment
            return f"{indent}{lhs} = {rhs}"
        if tok == "EX_LetValueOnPersistentFrame":
            prop = s.get("DestinationProperty") or {}
            p = prop.get("Property") if isinstance(prop, dict) else {}
            name = p.get("Name") if isinstance(p, dict) else "?"
            return f"{indent}persistent.{name} = {self.expr(s.get('AssignmentExpression'), d)}"
        if tok == "EX_Jump":
            return f"{indent}goto L{s.get('CodeOffset')}"
        if tok == "EX_JumpIfNot":
            return f"{indent}if (!{self.expr(s.get('BooleanExpression'), d)}) goto L{s.get('CodeOffset')}"
        if tok == "EX_JumpIf":
            return f"{indent}if ({self.expr(s.get('BooleanExpression'), d)}) goto L{s.get('CodeOffset')}"
        if tok == "EX_PushExecutionFlow":
            return f"{indent}push L{s.get('PushingAddress')}"
        if tok == "EX_PopExecutionFlow":
            return f"{indent}return_from_flow"
        if tok == "EX_PopExecutionFlowIfNot":
            return f"{indent}if ({self.expr(s.get('BooleanExpression'), d)}) return_from_flow"
        if tok == "EX_ComputedJump":
            return f"{indent}computed_goto({self.expr(s.get('CodeOffsetExpression'), d)})"
        if tok == "EX_Return":
            return f"{indent}return {self.expr(s.get('ReturnExpression'), d)}"
        if tok == "EX_EndOfScript":
            return f"{indent}end_of_script"
        if tok == "EX_SetArray":
            return f"{indent}{self.expr(s, d)}"
        if tok == "EX_SwitchValue":
            return f"{indent}{self.expr(s, d)}"
        # default: expression statement
        return f"{indent}{self.expr(s, d)}"

    @staticmethod
    def is_statement(s: Any) -> bool:
        if not isinstance(s, dict):
            return False
        tok = s.get("Token")
        if tok in ("EX_LocalVariable", "EX_InstanceVariable", "EX_LocalOutVariable",
                   "EX_Self", "EX_IntConst", "EX_FloatConst", "EX_ByteConst",
                   "EX_True", "EX_False", "EX_StringConst", "EX_NameConst",
                   "EX_TextConst", "EX_ObjectConst", "EX_NoObject", "EX_Nothing",
                   "EX_EndOfScript"):
            return False
        return True


def lift_package(doc: dict) -> dict:
    exports = doc.get("exports") or []
    functions = []
    totals = {"functions": 0, "expressions": 0, "statements": 0}
    pkg_summary = {
        "calls": Counter(), "virtual_calls": Counter(), "strings": [],
        "text_consts": [], "soft_objects": [], "names": [],
        "delegates": [], "animations": [], "sound_names": [],
    }
    for e in exports:
        if e.get("kind") != "function":
            continue
        bc = e.get("bytecode") or []
        totals["functions"] += 1
        totals["expressions"] += len(bc)
        lf = Lifter()
        lines: list[str] = []
        statements = 0
        entries: list[int] = []
        is_uber = e["name"].startswith("ExecuteUbergraph_")
        labels: set[int] = set()
        if bc:
            labels.add(0)
        for s in bc:
            if not isinstance(s, dict):
                continue
            tok = s.get("Token")
            if is_uber and isinstance(s.get("Off"), int):
                labels.add(s["Off"])
            for k in ("CodeOffset", "PushingAddress", "EndGotoOffset"):
                if isinstance(s.get(k), int):
                    labels.add(s[k])
            if tok == "EX_SwitchValue":
                for c in (s.get("Cases") or []):
                    if isinstance(c.get("NextOffset"), int):
                        labels.add(c["NextOffset"])
        # Wrapper functions: LocalFinalFunction ExecuteUbergraph_*(IntConst)
        entry_offsets: list[int] = []
        if not is_uber:
            for s in bc:
                if isinstance(s, dict) and s.get("Token") in ("EX_LocalFinalFunction", "EX_FinalFunction"):
                    fn = _obj_name(s.get("StackNode"))
                    if "ExecuteUbergraph_" in fn:
                        for p in (s.get("Parameters") or []):
                            if p.get("Token") == "EX_IntConst":
                                entry_offsets.append(int(p.get("Value")))
        for s in bc:
            if not isinstance(s, dict):
                continue
            tok = s.get("Token")
            if tok in ("EX_EndOfScript", "EX_Nothing"):
                continue
            if not Lifter.is_statement(s):
                # top-level non-statement expression (rare); emit as expression
                line = lf.expr(s)
                statements += 1
            else:
                if tok == "EX_SwitchValue":
                    line = lf.expr(s)
                else:
                    line = lf.stmt(s).strip()
                statements += 1
            off = s.get("Off")
            if is_uber and isinstance(off, int) and off in labels:
                lines.append(f"L{off}:")
            lines.append(line)
        totals["statements"] += statements
        for k in ("calls",):
            for c in lf.calls:
                pkg_summary[k][c] += 1
        for c in lf.virtual_calls:
            pkg_summary["virtual_calls"][c] += 1
        for s in lf.strings:
            if s not in pkg_summary["strings"]:
                pkg_summary["strings"].append(s)
        for t in lf.text_consts:
            if t not in pkg_summary["text_consts"]:
                pkg_summary["text_consts"].append(t)
        for so in lf.soft_objects:
            if so not in pkg_summary["soft_objects"]:
                pkg_summary["soft_objects"].append(so)
        for n in lf.names:
            if n not in pkg_summary["names"]:
                pkg_summary["names"].append(n)
        pkg_summary["delegates"].extend(lf.delegates)
        fn_obj: dict[str, Any] = {
            "name": e["name"],
            "flags": e.get("function_flags", ""),
            "expressions": len(bc),
            "statements": statements,
        }
        if entry_offsets:
            fn_obj["ubergraph_entries"] = entry_offsets
        if lines:
            fn_obj["pseudocode"] = lines
        functions.append(fn_obj)
    # aggregate summaries
    anim_re = re.compile(r"(?:PlayAnimation|PlayAnimationForward|PlayAnimationReverse|StopAnimation|PlayAnimationTimeRange|QueueAnimation)")
    timer_re = re.compile(r"(?:SetTimer|ClearTimer|SetTimerByEvent|SetTimerByFunctionName|K2_SetTimer|Delay|RetriggerableDelay)")
    lf_all = Lifter()
    anims: list[str] = []
    timers: list[str] = []
    for f in functions:
        for line in f.get("pseudocode", []):
            if anim_re.search(line):
                for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\(", line):
                    pass
                anims.append(line.strip())
            if timer_re.search(line):
                timers.append(line.strip())
    summary = {
        "calls": dict(sorted(pkg_summary["calls"].items())),
        "virtual_calls": dict(sorted(pkg_summary["virtual_calls"].items())),
        "strings": sorted(set(pkg_summary["strings"])),
        "text_consts": pkg_summary["text_consts"],
        "soft_objects": sorted(set(pkg_summary["soft_objects"])),
        "names": sorted(set(pkg_summary["names"])),
        "delegates": pkg_summary["delegates"],
        "animation_lines": sorted(set(anims)),
        "timer_lines": sorted(set(timers)),
    }
    return {
        "file": doc.get("file"),
        "package": doc.get("package"),
        "totals": totals,
        "functions": functions,
        "summary": summary,
    }


def build(raw_dir: Path) -> dict:
    files = sorted(raw_dir.rglob("*.json"), key=lambda p: p.relative_to(raw_dir).as_posix())
    packages: "OrderedDict[str, Any]" = OrderedDict()
    grand = {"packages": 0, "functions": 0, "expressions": 0, "statements": 0}
    raw_hash = hashlib.sha256()
    for f in files:
        data = f.read_bytes()
        raw_hash.update(f.name.encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
        doc = json.loads(data.decode("utf-8"))
        rel = f.relative_to(raw_dir).as_posix()
        if not rel.endswith(".uasset.json"):
            continue
        pkg = rel[: -len(".uasset.json")]
        asset = pkg.rsplit("/", 1)[-1]
        lifted = lift_package(doc)
        lifted["asset"] = asset
        packages[asset] = lifted
        grand["packages"] += 1
        grand["functions"] += lifted["totals"]["functions"]
        grand["expressions"] += lifted["totals"]["expressions"]
        grand["statements"] += lifted["totals"]["statements"]
    out = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "provenance": {
            "raw_schema": "dgps4.ui_flow_raw/1",
            "raw_source": "tools/ue5/ui_flow_extract (CUE4Parse 1.2.2.202612, GAME_UE5_8)",
            "raw_file_set_sha256": raw_hash.hexdigest(),
            "raw_committed": False,
            "note": "Raw Kismet dump lives outside the repo; this lifted file is derived metadata only.",
        },
        "totals": grand,
        "packages": packages,
    }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lift p10 UI Kismet bytecode")
    ap.add_argument("--raw", default=DEFAULT_RAW)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--repo", default=".")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    raw_dir = Path(args.raw)
    if not raw_dir.exists():
        print(f"raw dump dir not found: {raw_dir}", file=sys.stderr)
        return 2
    doc = build(raw_dir)
    text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo / out_path
    if args.check:
        if not out_path.exists():
            print(f"CHECK FAIL: missing {out_path}", file=sys.stderr)
            return 1
        if out_path.read_text(encoding="utf-8") != text:
            print(f"CHECK FAIL: {out_path} differs from regenerated output", file=sys.stderr)
            return 1
        print(f"CHECK OK {out_path.name} {len(text.encode('utf-8'))} bytes sha256={hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]}")
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    t = doc["totals"]
    print(f"lifted packages={t['packages']} functions={t['functions']} expressions={t['expressions']} statements={t['statements']} -> {out_path} ({len(text.encode('utf-8'))} bytes, sha256={hashlib.sha256(text.encode('utf-8')).hexdigest()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
