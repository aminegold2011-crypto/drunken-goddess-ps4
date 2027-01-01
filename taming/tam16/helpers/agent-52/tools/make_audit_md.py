#!/usr/bin/env python3
"""Generate IL_LOSS_AUDIT.md from the audit JSON and baseline verification evidence."""
import json, sys, collections
from pathlib import Path

W = Path(sys.argv[1])
audit = json.loads((W / "out" / "il_loss_audit.json").read_text(encoding="utf-8"))
selftest = json.loads((W / "out" / "verify_selftest" / "verification.json").read_text(encoding="utf-8"))
cs = {}
for short in ("CommandExecutor", "MassageTutorial", "MeasureDetailPage"):
    cs[short] = json.loads((W / "out" / f"csaudit_baseline_{short}.json").read_text(encoding="utf-8"))

out = []
A = out.append

A("# tam16 IL-loss blocker audit (cluster B) - agent-52 independent audit")
A("")
A("Helper slice 3 deliverable: independent audit of the recovered `Assembly-CSharp.dll` IL")
A("loss for the three wave-3 cluster-B targets, using fresh `ilspycmd -il` dumps of the")
A("recovered DLL and the calibrated wave-3 Roslyn harness. No owner/helper claims were")
A("reused as inputs; every number below was regenerated on this RDP.")
A("")
dll = audit["inputs"]["assembly_csharp_dll"]
A("## Inputs")
A("")
A(f"- Recovered assembly: `{dll['path']}` ({dll['bytes']} B, sha256 `{dll['sha256']}`)")
A("- IL dumper: ILSpy `ilspycmd` 11.3.0.10298 (`-il -t <type> Assembly-CSharp.dll`); dumps kept local under `work/tam16/il/` (large, not committed):")
for short, e in audit["files"].items():
    A(f"  - {short}: `{Path(e['il_dump']['file']).name}` {e['il_dump']['bytes']} B sha256 `{e['il_dump']['sha256']}`")
A("- Wave-3 baseline tree: raw388 + 4 parse fixtures + tam02(228) + tam09(2) + tam10(12) + tam11(10) + tam12_cand(253) + tam13(26) = 388 sources;")
A(f"  tree sha256 `{selftest['inputs']['before_tree_sha256']}`; 271 refs; real Unsafe.dll sha256 `{selftest['inputs']['real_unsafe_sha256']}`.")
A(f"- Fresh baseline Roslyn compile reproduced on this RDP: {selftest['before_summary']['errors']} errors / {selftest['before_summary']['files_with_errors']} files / "
  f"{selftest['before_summary']['markers_total']} active markers / {selftest['before_summary']['files_zero_error_zero_markers']} zero-error+0-marker / "
  f"{selftest['before_summary']['hard_markers_total']} hard markers (388 sources, 271 refs).")
A("- `Cpp2ILInjected.Cpp2ILHelpers.NoteDecompilerIssue(string)` in the recovered DLL is a literal no-op")
A("  (`IL_0000: ret`, code size 1, RVA 0x26be, checked with `ilspycmd -il -t Cpp2ILInjected.Cpp2ILHelpers`), so")
A("  the `NoteDecompilerIssue` calls are inert markers of Cpp2IL IL loss, not runtime behavior.")
A("")
A("## Summary")
A("")
A("| File | Baseline supplier | Baseline sha256 (16) | Compile err/mk/hard | raw388 markers | baseline markers | ilspy_all markers | IL methods | IL methods w/ note | IL note calls | Unresolved addrs (MNF/unmanaged) |")
A("|---|---|---|---|---|---|---|---|---|---|---|")
for short, e in audit["files"].items():
    s = e["il_dump"]["summary"]
    addrs = s["unresolved_addresses"]
    mnf = sum(1 for v in addrs.values() if "Method not found @" in v["categories"])
    unl = sum(1 for v in addrs.values() if "Unmanaged memory load" in v["categories"])
    A(f"| {short} | {e['baseline']['supplier']} | `{e['baseline']['sha256'][:16]}` | {e['baseline']['compile_errors']} / {e['baseline']['compile_markers']} / {e['baseline']['compile_hard_markers']} | "
      f"{e['raw388']['markers']['total']} | {e['baseline']['markers']['total']} | {e['ilspy_all']['markers']['total']} | {s['methods_total']} | {s['methods_with_note']} | {s['note_calls']} | {len(addrs)} ({mnf}/{unl}) |")
A("")
A("Baseline file hashes (sha256) and raw388 hashes:")
for short, e in audit["files"].items():
    A(f"- **{short}** baseline `{e['baseline']['sha256']}` ({e['baseline']['bytes']} B, {e['baseline']['lines']} lines); raw388 `{e['raw388']['sha256']}` ({e['raw388']['bytes']} B, {e['raw388']['lines']} lines).")
A("")
A("Marker composition (`//IL_`, `NoteDecompilerIssue`, `Method not found @` string occurrences):")
A("")
A("| File | Variant | //IL_ | NoteDecompilerIssue | Method not found @ | total | hard markers |")
A("|---|---|---|---|---|---|---|")
for short, e in audit["files"].items():
    for label, key in (("raw388", "raw388"), ("baseline", "baseline"), ("ilspy_all", "ilspy_all")):
        m = e[key]["markers"]
        A(f"| {short} | {label} | {m['//IL_']} | {m['NoteDecompilerIssue']} | {m['Method not found @']} | {m['total']} | {m['hard']} |")
A("")
A("Hard-marker notes (`/*Error`, `Error near IL_`, `Stack underflow`, `void x =`):")
A("- raw388 CommandExecutor has 2 hard markers (`/*Error: End of method reached without returning.*/;` at raw388 lines 10660 and 10675, in `<StartOutfitChangeFlow>b__2` / `b__3`).")
A("  The tam12_cand baseline already replaced those two lambdas with `onOutfitChange(); onFinish();` + IL-evidence comments (raw388->baseline delta: -2 hard, -4 NoteDecompilerIssue), so baseline hard=0.")
A("- raw388 MassageTutorial and MeasureDetailPage have 0 hard markers; baseline 0.")
A("- ilspy_all (fresh ILSpy-11 decompile) reproduces the same 2 hard markers in CommandExecutor.")
A("")
A("## Blocker taxonomy (IL-loss categories present in the 3 DLL IL dumps)")
A("")
A("| NoteDecompilerIssue category | CommandExecutor | MassageTutorial | MeasureDetailPage | Meaning / recovery path |")
A("|---|---|---|---|---|")
cats = ["Unmanaged memory load", "Method not found @", "Warning", "Unknown call target", "Indirect jump", "Not implemented instruction", "Indirect call", "Invalid instruction", 'other: Invalid numeric operand: "pussy.soaked"']
for c in cats:
    vals = []
    for short in ("CommandExecutor", "MassageTutorial", "MeasureDetailPage"):
        vals.append(audit["files"][short]["il_dump"]["summary"]["note_categories"].get(c, 0))
    meaning = {
        "Unmanaged memory load": "Cpp2IL could not resolve a data/stack-relative memory load; emitted placeholder load + note. Needs original data/register mapping; otherwise HYPOTHESIS.",
        "Method not found @": "Cpp2IL could not resolve the callee at native VA @ADDR; emitted call-site loss + note. Needs disassembly of the native function / matching managed signature; otherwise HYPOTHESIS.",
        "Warning": "Cpp2IL stack/local warning (non-empty stack, 'this' local missing, ...); body may be mis-typed/truncated. Must be reviewed against IL.",
        "Unknown call target": "Call target operand could not be classified (e.g. il2cpp_value_box). Needs IL pattern / helper identification.",
        "Indirect jump": "Delegate/virtual indirect jump not devirtualized. Needs call-site reconstruction (see tam12 lambda recovery).",
        "Not implemented instruction": "x86 instruction not implemented by Cpp2IL (e.g. sbb eax,eax, imul r8d, jp short, ucomisd...). Logic lost; needs manual translation/HYPOTHESIS.",
        "Indirect call": "Indirect delegate invoke not resolved (should have been resolved before IL gen).",
        "Invalid instruction": "Cpp2IL invalid instruction / jump target not found in method (e.g. jump target missing).",
        'other: Invalid numeric operand: "pussy.soaked"': "Cpp2IL mis-parsed an operand; one occurrence in CommandExecutor.",
    }[c]
    A(f"| `{c}` | {vals[0]} | {vals[1]} | {vals[2]} | {meaning} |")
A("")
A("Category counts are calls in the DLL IL; raw baseline C# contains fewer `NoteDecompilerIssue` calls")
A("(see next section), so the committed marker count understates the true number of IL-loss sites.")
A("")
A("## Decompiler-note drift: DLL IL notes vs baseline C# active markers")
A("")
A("The DLL IL contains `NoteDecompilerIssue` call sites that are **absent** from the C# baseline sources.")
A("Therefore a candidate override that only deletes visible markers / compiles clean can still sit on top of")
A("unresolved IL loss that was never annotated in the source it was edited from. Verification must treat")
A("clean compile as necessary but not sufficient, and reviewers must check recovered semantics against the")
A("IL dump (this audit's per-method JSON) for the affected methods.")
A("")
A("| File | IL note calls in DLL | Baseline C# NoteDecompilerIssue calls | Calls missing from baseline C# | Distinct missing | Calls extra in baseline C# |")
A("|---|---|---|---|---|---|")
for short, e in audit["files"].items():
    d = e["note_message_diff_il_vs_raw_cs"]
    A(f"| {short} | {d['il_note_calls']} | {d['raw_cs_note_calls']} | {d['missing_from_raw_cs']} | {d['missing_from_raw_cs_distinct']} | {d['extra_in_raw_cs']} |")
A("")
A("Breakdown of missing/extra note messages (baseline vs DLL IL):")
import re
sys.path.insert(0, str(W / "tools"))
import parse_il
for short, e in audit["files"].items():
    ms = parse_il.parse_il(W / "il" / ((short) + ".il.txt"))
    il = collections.Counter(n["msg"] for m in ms for n in m["notes"] if n["msg"])
    base_p = W / "baseline_work" / "after_src" / e["rel"]
    txt = base_p.read_text(encoding="utf-8", errors="replace")
    cs_c = collections.Counter(parse_il.unescape_il_string(x) for x in re.findall(r'NoteDecompilerIssue\("((?:[^"\\]|\\.)*)"\)', txt))
    miss, extra = il - cs_c, cs_c - il
    A(f"### {short}")
    A("")
    A("Missing from baseline C# (present in DLL IL):")
    for k, v in sorted(miss.items(), key=lambda kv: (-kv[1], kv[0]))[:14]:
        A(f"- {v} x `{k[:150]}`")
    if len(miss) > 14:
        A(f"- ... {len(miss)-14} more distinct messages, see `il_loss_audit.json`.")
    if extra:
        A("Extra in baseline C# (not in DLL IL note multiset):")
        for k, v in sorted(extra.items(), key=lambda kv: (-kv[1], kv[0])):
            A(f"- {v} x `{k[:150]}`")
    A("")

A("## Compiler-generated vs game-code blockers")
A("")
A("The IL dumps contain compiler-generated state machines / lambdas (nested type or method name contains `<`, `>`, or `d__`). Splitting note calls into compiler-generated vs game-code shows that a large share of the raw note counts is iterator/closure boilerplate rather than lost gameplay logic:")
A("")
A("| File | Generated methods w/ notes | Generated note calls | Game-code methods w/ notes | Game-code note calls | Generated IEnumerator.Reset methods | Reset note calls | Addresses used only in Reset |")
A("|---|---|---|---|---|---|---|---|")
for short, e in audit["files"].items():
    g = e["generated_vs_game_code"]
    r = g["generated_Reset_methods"]
    A(f"| {short} | {g['compiler_generated_methods_with_notes']['methods']} | {g['compiler_generated_methods_with_notes']['note_calls']} | "
      f"{g['game_code_methods_with_notes']['methods']} | {g['game_code_methods_with_notes']['note_calls']} | "
      f"{r['methods']} | {r['note_calls']} | {', '.join(r['addresses_used_only_in_Reset']) or '-'} |")
A("")
A("Observed IL pattern (confirmed from dump bodies, not inferred): every compiler-generated `System.Collections.IEnumerator.Reset` body contains `NoteDecompilerIssue(\"Method not found @18032C750\")`, `newobj System.NotSupportedException::.ctor()`, stores, and a `throw`; the address `18032C750` appears **only** inside those Reset methods (CE 51 methods / 102 uses; MT 10 methods / 20 uses). This is standard C# iterator Reset boilerplate (`throw new NotSupportedException()`), not gameplay logic; HYPOTHESIS: 18032C750 is the IL2CPP runtime helper behind the NotSupportedException ctor/throw, but the boilerplate classification follows directly from the method bodies.")
A("")
A("Similarly, `18032B9C0` / `18032C370` call sites in generated `MoveNext` and in game-code methods sit directly next to `newobj System.IndexOutOfRangeException::.ctor()` / `throw` blocks and exception-helper dispatch (`ldloc; throw`), consistent with IL2CPP exception/throw helpers rather than lost game methods (HYPOTHESIS on the exact helper identity; call-site pattern is observed IL).")
A("")
A("Game-code method counts are therefore the better workload estimate for recovery:")
for short, e in audit["files"].items():
    g = e["generated_vs_game_code"]
    top = ", ".join(f"{m['key'].split('::')[-1]} {m['notes']}" for m in g["game_code_top_methods"][:8])
    A(f"- **{short}** game-code top methods: {top}.")
A("")
A("## Per-file blocker detail")
A("")
for short in ("CommandExecutor", "MassageTutorial", "MeasureDetailPage"):
    e = audit["files"][short]
    s = e["il_dump"]["summary"]
    A(f"### {short} (`{e['rel']}`)")
    A("")
    A(f"- Baseline: {e['baseline']['compile_errors']} Roslyn errors / {e['baseline']['compile_markers']} active markers / {e['baseline']['compile_hard_markers']} hard markers (supplier {e['baseline']['supplier']}, sha256 `{e['baseline']['sha256']}`).")
    A(f"- DLL IL: {s['methods_total']} methods, {s['methods_with_note']} with >=1 note, {s['note_calls']} note calls; categories: " + ", ".join(f"{k}={v}" for k, v in s['note_categories'].items()) + ".")
    addrs = s["unresolved_addresses"]
    mnf = [(a, v["uses"]) for a, v in addrs.items() if "Method not found @" in v["categories"]]
    unl = [(a, v["uses"]) for a, v in addrs.items() if "Unmanaged memory load" in v["categories"]]
    A(f"- Unresolved native addresses: {len(addrs)} distinct ({len(mnf)} Method-not-found, {len(unl)} unmanaged-load).")
    top = sorted(addrs.items(), key=lambda kv: (-kv[1]["uses"], kv[0]))[:15]
    A("  Top addresses: " + ", ".join(f"`{a}` x{v['uses']}" for a, v in top) + ".")
    A("")
    methods = [m for m in e["il_dump"]["methods"] if m["notes"]]
    methods_sorted = sorted(methods, key=lambda m: (-m["notes"], m["key"]))
    limit = 20 if short == "CommandExecutor" else len(methods_sorted)
    A(f"Methods with IL-loss notes ({len(methods)} total" + (f", top {limit} shown; full list in `il_loss_audit.json`" if len(methods) > limit else "") + "):")
    A("")
    A("| Method key | notes | categories | addresses |")
    A("|---|---|---|---|")
    for m in methods_sorted[:limit]:
        key = m["key"]
        if len(key) > 110:
            key = key[:107] + "..."
        cats_s = ", ".join(f"{k}={v}" for k, v in m["categories"].items())
        A(f"| `{key}` | {m['notes']} | {cats_s} | {', '.join(m['addresses'][:6])}{' ...' if len(m['addresses']) > 6 else ''} |")
    A("")

A("## Cross-file unresolved address map")
A("")
u = audit["union_unresolved_addresses"]
A(f"Union: {audit['union_unresolved_address_count']} distinct unresolved addresses across the 3 files "
  f"({audit['method_not_found_address_union']['count']} Method-not-found, {audit['unmanaged_load_address_union']['count']} unmanaged-load; disjoint).")
A("Top shared addresses (by total uses):")
A("")
A("| Address | uses | files | categories | methods (first file) |")
A("|---|---|---|---|---|")
for a, v in sorted(u.items(), key=lambda kv: (-kv[1]["uses"], kv[0]))[:20]:
    ms = []
    for f, lst in v["methods"].items():
        for m in lst[:2]:
            ms.append(f"{f}:{m.split('::')[-1]}")
    A(f"| `{a}` | {v['uses']} | {', '.join(v['files'])} | {', '.join(v['categories'])} | {', '.join(ms[:4])} |")
A("")
A("Full per-address/per-method map: `unresolved_address_index.json` and `il_loss_audit.json`.")
A("")
A("Notable address facts:")
A("- `18032C750` is the single dominant Method-not-found address in CommandExecutor (102 uses) and also appears in MassageTutorial (20 uses), but **all** of its uses are inside compiler-generated `System.Collections.IEnumerator.Reset` boilerplate (see compiler-generated vs game-code section), not gameplay logic. `18032B9C0`, `18032C370`, `18032B9E0` are shared across all three files and sit in exception-helper patterns (`IndexOutOfRangeException` / `throw`) as well as ordinary code, suggesting shared IL2CPP/runtime helpers rather than per-method unique game logic.")
A("- The 0x18xxxxxxx addresses are reported by Cpp2IL as native VAs; mapping each to a specific managed callee requires the original native binary/data (not present in this recovered DLL) or IL call-site pattern matching. Anything reconstructed without that native proof must be marked HYPOTHESIS by the owner.")
A("")
A("## Method inventory cross-check (Roslyn syntax, csaudit)")
A("")
A("| File | Types | Methods | Ctors | Properties | Fields | Empty-like methods | Methods w/ markers | Non-generated empty-like | Suspicious tokens |")
A("|---|---|---|---|---|---|---|---|---|---|")
for short in ("CommandExecutor", "MassageTutorial", "MeasureDetailPage"):
    j = cs[short]
    summ = j["summary"]
    el = j["empty_like_methods"]
    import sys as _s
    _s.path.insert(0, str(W / "tools"))
    import verify_override as vo
    nongen = [x for x in el if not vo.is_generated(x["key"])]
    susp = {k: v["count"] for k, v in j["suspicious_tokens"].items() if v["count"]}
    A(f"| {short} | {summ['types']} | {summ['methods']} | {summ['constructors']} | {summ['properties']} | {summ['fields']} | {summ['empty_like_methods']} | {summ['methods_with_markers']} | {len(nongen)} | {susp} |")
A("")
A("Non-generated empty-like methods found in the wave-3 baseline:")
for short in ("CommandExecutor", "MassageTutorial", "MeasureDetailPage"):
    j = cs[short]
    for x in j["empty_like_methods"]:
        if not __import__("sys").modules["verify_override"].is_generated(x["key"]):
            A(f"- {short}: `{x['key']}` ({x['kind']}, statements={x['statements']}, has_comment={x['has_comments']}, has_markers={x['has_markers']}, line {x['line']})")
A("")
A("The two MeasureDetailPage entries are ILSpy hard failures: raw388 lines 3281 (`OnClick`) and 3302 (`OnEvent`) contain")
A("`// ILSpy could not decompile this member: Error decompiling @06000F4D ... IndexOutOfRangeException` inside empty")
A("bodies with no line containing `//IL_`/`NoteDecompilerIssue`/`Method not found @` - i.e. they are invisible to marker-count")
A("gates but are genuine IL-loss blockers (`<OnClick>b__0`/`<OnEvent>b__0` IL methods show an `Indirect jump` note each).")
A("Any candidate must implement these two helpers and remove the ILSpy error comments; `verify_override.py` rejects both")
A("the error comments and empty-like non-generated methods.")
A("")
A("## Verification implications (what agent-52 will enforce on candidate overrides)")
A("- 0 Roslyn errors, 0 active markers, 0 hard markers for each target on a fresh full-tree compile; 0 error/marker/hard regressions in all other 385 files.")
A("- Exact per-file conservation of deltas and identical baseline tree digest.")
A("- No deleted non-generated types/members, no hollowed or ILSpy-error methods left empty, no `ILSpy could not decompile`/`Error decompiling`/`NotImplementedException`/`TODO`/`FIXME`/`placeholder`/`stub` tokens, no `#if`/`#define`/`#error` preprocessor hiding.")
A("- HYPOTHESIS labels are recorded and reviewed (not auto-fail, but must correspond to documented IL-loss sites, not invented logic).")
A("- Method-level IL-loss cross-check against this audit: methods with `Method not found @` / unmanaged-load / unknown-call / not-implemented notes need explicit evidence or HYPOTHESIS notes in the override comments/report.")
A("")

(W / "out" / "IL_LOSS_AUDIT.md").write_text("\n".join(out), encoding="utf-8")
print("wrote", W / "out" / "IL_LOSS_AUDIT.md", (W / "out" / "IL_LOSS_AUDIT.md").stat().st_size, "bytes")
