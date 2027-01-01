#!/usr/bin/env python3
"""Generate the 4 tam12 marker-file overrides from the pristine raw script tree.

The tam07 preflight hard-marker gate failed on exactly four raw Cpp2IL/ILSpy
scripts containing five `/*Error: End of method reached without returning.*/;`
lines.  Each rewrite below is backed by the recovered Assembly-CSharp.dll IL
(`ilspycmd -il` on C:\\taming\\export\\taming\\AuxiliaryFiles\\GameAssemblies\\Assembly-CSharp.dll):

1. ActionEntryButton.HandleClick (RVA 0x2acec, code size 0x9b):
   IL shows: customPress != null -> ret; customClick != null -> load delegate
   fields + unresolved indirect call (Cpp2IL "Indirect jump: v59") then end of
   method (missing call+ret); customClick == null -> SelectAction(actionKey).
   Rewrite: invoke customClick() and return, otherwise SelectAction.
2. ArinNextPanel.AddLayoutHeight (RVA 0x3dab8, code size 0x6e):
   IL shows: go.AddComponent<LayoutElement>(); layoutElement.minHeight = height;
   then note-only pseudo instructions and no trailing ret.  Rewrite keeps only
   the two real operations (void method; Cpp2IL lost the final ret).
3. Reception.Controllers.CommandExecutor.StartOutfitChangeFlow lambdas
   `<StartOutfitChangeFlow>b__2` (RVA 0x1f0d54, code size 0x59) and
   `<StartOutfitChangeFlow>b__3` (RVA 0x1f0dbc, code size 0x59):
   IL shows: load DisplayClass18_0.onOutfitChange, unresolved delegate invoke
   (Cpp2IL "Indirect call: v4"), load DisplayClass18_0.onFinish, unresolved
   delegate invoke ("Indirect jump: v52"), then end of method (missing ret).
   Rewrite: onOutfitChange(); onFinish();
4. WRMY.Lobby.HStatusPage.Refresh (RVA 0x177244, void method, code size 0x705):
   IL_06a9..06f6 computes num2 = num3 + 20f and branches; the `num2 > 0f` true
   path updates _content and _scroll.verticalNormalizedPosition then branches to
   IL_0593 ret.  The false path falls into the Cpp2IL stack-warning stub
   (`/*Error: End of method reached without returning.*/;`) with no ret, so the
   false path returns instead of continuing at IL_05ef (IL_05ef is targeted by
   the earlier `goto IL_0105` / `goto IL_05ef` branches).  Rewrite: replace the
   stack-warning Note + hard marker with `return;`.

Note: these are targeted hard-marker fixes, NOT full-file reconstructions.
The four files still carry their remaining raw Cpp2IL decompiler issues and
Roslyn errors; they are labelled as such in the candidate manifest/README.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ASSEMBLY = "Assets/Scripts/Assembly-CSharp"

# 1. ActionEntryButton.HandleClick
AE_OLD = '''\tprivate void HandleClick()
\t{
\t\tif (customPress == null)
\t\t{
\t\t\tif (customClick != null)
\t\t\t{
\t\t\t\tAction action = customClick;
\t\t\t\tIntPtr invoke_impl = ((Delegate)action).invoke_impl;
\t\t\t\tIntPtr method = ((Delegate)action).method;
\t\t\t\tIntPtr method_code = ((Delegate)action).method_code;
\t\t\t\tCpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v59 @ rax_v3 (System.IntPtr) (should have been resolved before IL gen)");
\t\t\t\t/*Error: End of method reached without returning.*/;
\t\t\t}
\t\t\tActionOrderManager.Instance.SelectAction(actionKey);
\t\t}
\t}
'''
AE_NEW = '''\tprivate void HandleClick()
\t{
\t\t// tam12 IL evidence: RVA 0x2acec (code size 0x9b). customPress != null
\t\t// returns immediately (IL_0018 brtrue IL_005a -> ret); otherwise
\t\t// customClick != null invokes the delegate (IL_005b; Cpp2IL lost the
\t\t// indirect call and trailing ret) and returns; customClick == null
\t\t// falls through to SelectAction(actionKey) (IL_0049).
\t\tif (customPress != null)
\t\t{
\t\t\treturn;
\t\t}
\t\tif (customClick != null)
\t\t{
\t\t\tcustomClick();
\t\t\treturn;
\t\t}
\t\tActionOrderManager.Instance.SelectAction(actionKey);
\t}
'''

# 2. ArinNextPanel.AddLayoutHeight
AN_OLD = '''\tprivate static void AddLayoutHeight(GameObject go, float height)
\t{
\t\t//IL_001f: Expected I, but got Obj
\t\t//IL_002f: Expected Obj, but got I
\t\t//IL_0044: Expected I, but got Obj
\t\t//IL_0054: Expected Obj, but got I
\t\t//IL_0064: Expected Obj, but got I
\t\tLayoutElement layoutElement = go.AddComponent<LayoutElement>();
\t\tnint num = (nint)layoutElement;
\t\tCpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ r8_v1 (Il2CppClass<UnityEngine.UI.LayoutElement>)+358]");
\t\tobject obj = 0;
\t\tlayoutElement.minHeight = height;
\t\tnint num2 = (nint)layoutElement;
\t\tCpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ r8_v3 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398]");
\t\tobject obj2 = 0;
\t\tCpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ r8_v3 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
\t\tobject obj3 = 0;
\t\tCpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v78 @ rax_v6 (should have been resolved before IL gen)");
\t\t/*Error: End of method reached without returning.*/;
\t}
'''
AN_NEW = '''\tprivate static void AddLayoutHeight(GameObject go, float height)
\t{
\t\t// tam12 IL evidence: RVA 0x3dab8 (code size 0x6e). Only two real
\t\t// operations are present: AddComponent<LayoutElement>() (IL_0009) and
\t\t// set_minHeight(height) (IL_0037); the remaining Cpp2IL notes are
\t\t// unresolved metadata loads plus a lost trailing ret.
\t\tLayoutElement layoutElement = go.AddComponent<LayoutElement>();
\t\tlayoutElement.minHeight = height;
\t}
'''

# 3. CommandExecutor StartOutfitChangeFlow lambdas (b__2 and b__3)
CE_OLD_A = '''\t\t\t\tAction onComplete = () =>
\t\t\t\t{
\t\t\t\t\tAction action5 = onOutfitChange;
\t\t\t\t\tCpp2ILHelpers.NoteDecompilerIssue("Indirect call: v4.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
\t\t\t\t\tAction action6 = onFinish;
\t\t\t\t\tIntPtr invoke_impl = ((Delegate)action6).invoke_impl;
\t\t\t\t\tIntPtr method = ((Delegate)action6).method;
\t\t\t\t\tIntPtr method_code = ((Delegate)action6).method_code;
\t\t\t\t\tCpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v52 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)");
\t\t\t\t\t/*Error: End of method reached without returning.*/;
\t\t\t\t};
'''
CE_NEW_A = '''\t\t\t\t// tam12 IL evidence: <StartOutfitChangeFlow>b__2, RVA 0x1f0d54 (code
\t\t\t\t// size 0x59): invokes DisplayClass18_0.onOutfitChange then onFinish
\t\t\t\t// (both Action fields; Cpp2IL lost both delegate calls and the ret).
\t\t\t\tAction onComplete = () =>
\t\t\t\t{
\t\t\t\t\tonOutfitChange();
\t\t\t\t\tonFinish();
\t\t\t\t};
'''
CE_OLD_B = '''\t\t\t\tAction onComplete2 = () =>
\t\t\t\t{
\t\t\t\t\tAction action5 = onOutfitChange;
\t\t\t\t\tCpp2ILHelpers.NoteDecompilerIssue("Indirect call: v4.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
\t\t\t\t\tAction action6 = onFinish;
\t\t\t\t\tIntPtr invoke_impl = ((Delegate)action6).invoke_impl;
\t\t\t\t\tIntPtr method = ((Delegate)action6).method;
\t\t\t\t\tIntPtr method_code = ((Delegate)action6).method_code;
\t\t\t\t\tCpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v52 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)");
\t\t\t\t\t/*Error: End of method reached without returning.*/;
\t\t\t\t};
'''
CE_NEW_B = '''\t\t\t\t// tam12 IL evidence: <StartOutfitChangeFlow>b__3, RVA 0x1f0dbc (code
\t\t\t\t// size 0x59): identical to b__2 - invokes onOutfitChange then onFinish.
\t\t\t\tAction onComplete2 = () =>
\t\t\t\t{
\t\t\t\t\tonOutfitChange();
\t\t\t\t\tonFinish();
\t\t\t\t};
'''

# 4. HStatusPage.Refresh false-path fallthrough must return (not reach IL_05ef)
HS_OLD = '''\t\t\tCpp2ILHelpers.NoteDecompilerIssue("Warning: Method ends with non empty stack (-58), the output could be wrong!");
\t\t\t/*Error: End of method reached without returning.*/;
\t\t\tIL_05ef:
'''
HS_NEW = '''\t\t\t// tam12 IL evidence: RVA 0x177244 Refresh, false path of `num2 > 0f`
\t\t\t// (IL_06a9..06f6) ends at the Cpp2IL 'non empty stack (-58)' stub with
\t\t\t// no ret; the true path branches to IL_0593 ret. The false path returns
\t\t\t// here instead of falling into IL_05ef (reached by the earlier
\t\t\t// goto IL_0105 / goto IL_05ef branches).
\t\t\treturn;
\t\t\tIL_05ef:
'''

PATCHES = [
    ("ActionEntryButton.cs", [(AE_OLD, AE_NEW)]),
    ("ArinNextPanel.cs", [(AN_OLD, AN_NEW)]),
    ("Reception/Controllers/CommandExecutor.cs", [(CE_OLD_A, CE_NEW_A), (CE_OLD_B, CE_NEW_B)]),
    ("WRMY/Lobby/HStatusPage.cs", [(HS_OLD, HS_NEW)]),
]
HARD = re.compile(r"/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=", re.MULTILINE)
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw388", required=True, help="pristine raw script tree (388 .cs)")
    ap.add_argument("--out", required=True, help="output override root (contains Assets/...)")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    raw = Path(args.raw388).resolve()
    out = Path(args.out).resolve()
    rows = []
    for rel, subs in PATCHES:
        src = (raw / rel).read_text(encoding="utf-8")
        before_hard = len(HARD.findall(src))
        text = src
        for old, new in subs:
            n = text.count(old)
            if n != 1:
                raise SystemExit("expected exactly 1 match in %s, got %d" % (rel, n))
            text = text.replace(old, new, 1)
        after_hard = len(HARD.findall(text))
        if after_hard != 0:
            raise SystemExit("hard markers remain in %s: %d" % (rel, after_hard))
        dst = out / ASSEMBLY / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text, encoding="utf-8", newline="")
        rows.append({
            "path": ASSEMBLY + "/" + rel,
            "raw_hard_markers": before_hard,
            "out_hard_markers": after_hard,
            "raw_bytes": len(src.encode("utf-8")),
            "out_bytes": len(text.encode("utf-8")),
            "raw_sha256": hashlib.sha256(src.encode("utf-8")).hexdigest(),
            "out_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "hard_marker_rewrites": len(subs),
            "raw_decompiler_markers": sum(src.count(m) for m in MARKERS),
            "out_decompiler_markers": sum(text.count(m) for m in MARKERS),
        })
    doc = {
        "schema": "tam12-marker-overrides/1",
        "raw388": str(raw),
        "out": str(out),
        "files": rows,
        "total_raw_hard_markers": sum(r["raw_hard_markers"] for r in rows),
        "total_out_hard_markers": sum(r["out_hard_markers"] for r in rows),
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
