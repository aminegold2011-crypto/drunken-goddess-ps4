#!/usr/bin/env python3
"""Generate the 4 tam12 marker-file overrides from a base script tree.

The tam07 candidate preflight failed on exactly four raw Cpp2IL/ILSpy scripts
containing five hard `/*Error: End of method reached without returning.*/;`
markers.  The recovered Assembly-CSharp.dll IL (audited independently by a30
and a38) gives the real body of each damaged method:

1. ActionEntryButton.HandleClick (RVA 0x2acec, size 0x9b):
   customPress != null -> return; customClick != null -> customClick(); return;
   else -> ActionOrderManager.Instance.SelectAction(actionKey).
2. ArinNextPanel.AddLayoutHeight (RVA 0x3dab8, size 0x6e):
   AddComponent<LayoutElement>(); minHeight = height; (the remaining Cpp2IL
   notes are unresolved metadata loads plus a lost trailing ret; no factual
   preferredHeight call, that is only a hypothesis).
3. Reception.Controllers.CommandExecutor.StartOutfitChangeFlow closures
   <StartOutfitChangeFlow>b__2 (RVA 0x1f0d54, size 0x59) and
   <StartOutfitChangeFlow>b__3 (RVA 0x1f0dbc, size 0x59):
   onOutfitChange(); onFinish();
4. WRMY.Lobby.HStatusPage.Refresh (RVA 0x177244, size 0x705):
   the false fall-through at IL_06fb is a Cpp2IL stack-warning stub with no
   ret, so the false path must return (not fall into IL_05ef).  The stray
   NoteDecompilerIssue + /*Error*/ pair is replaced with `return;`.

The base tree should be the tam02 wip_partial copies of these four files
(which already carry the tam02 partial improvements); a30 measured zero
per-file regressions / lowest error counts on that base vs raw388.  These are
targeted hard-marker fixes only, NOT full-file reconstructions: the four files
remain PARTIAL/UNRECOVERED with many Cpp2IL decompiler errors and markers.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ASSEMBLY = "Assets/Scripts/Assembly-CSharp"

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

HS_OLD = '''\t\t\tCpp2ILHelpers.NoteDecompilerIssue("Warning: Method ends with non empty stack (-58), the output could be wrong!");
\t\t\t/*Error: End of method reached without returning.*/;
\t\t\tIL_05ef:
'''
HS_NEW = '''\t\t\t// tam12 IL evidence (a30 audit): IL_06fb is a Cpp2IL stack-warning
\t\t\t// stub with no ret; the false path out of IL_06a9 must return here
\t\t\t// (equivalent to the IL_0593 ret) instead of falling into IL_05ef.
\t\t\treturn;
\t\t\tIL_05ef:
'''

PATCHES = [
    ("ActionEntryButton.cs", [(AE_OLD, AE_NEW)],
     "HandleClick RVA 0x2acec"),
    ("ArinNextPanel.cs", [(AN_OLD, AN_NEW)],
     "AddLayoutHeight RVA 0x3dab8"),
    ("Reception/Controllers/CommandExecutor.cs", [(CE_OLD_A, CE_NEW_A), (CE_OLD_B, CE_NEW_B)],
     "StartOutfitChangeFlow b__2 RVA 0x1f0d54 + b__3 RVA 0x1f0dbc"),
    ("WRMY/Lobby/HStatusPage.cs", [(HS_OLD, HS_NEW)],
     "Refresh RVA 0x177244 false fall-through"),
]
HARD = re.compile(r"/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=", re.MULTILINE)
MARKER_TOKENS = ("//IL_", "NoteDecompilerIssue", "Method not found @")


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", required=True,
                    help="base script tree containing Assets/Scripts/Assembly-CSharp")
    ap.add_argument("--out", required=True, help="output override root (contains Assets/...)")
    ap.add_argument("--labels-out", default=None, help="write manifest labels JSON for these 4 files")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    base = Path(args.base).resolve()
    src_root = base / ASSEMBLY
    if not src_root.is_dir():
        raise SystemExit("base has no %s: %s" % (ASSEMBLY, base))
    out = Path(args.out).resolve()
    rows = []
    labels = {}
    for rel, subs, il_note in PATCHES:
        src_path = src_root / rel
        if not src_path.is_file():
            raise SystemExit("missing base file: " + str(src_path))
        src_bytes = src_path.read_bytes()
        src = src_bytes.decode("utf-8")
        before_hard = len(HARD.findall(src))
        if before_hard == 0:
            raise SystemExit("base file has no hard marker: " + rel)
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
        out_bytes = dst.read_bytes()
        before_markers = sum(src.count(t) for t in MARKER_TOKENS)
        after_markers = sum(text.count(t) for t in MARKER_TOKENS)
        rows.append({
            "path": ASSEMBLY + "/" + rel,
            "il_evidence": il_note,
            "base_hard_markers": before_hard,
            "out_hard_markers": after_hard,
            "base_bytes": len(src_bytes),
            "out_bytes": len(out_bytes),
            "base_sha256": hashlib.sha256(src_bytes).hexdigest(),
            "out_sha256": hashlib.sha256(out_bytes).hexdigest(),
            "base_decompiler_markers": before_markers,
            "out_decompiler_markers": after_markers,
            "hard_marker_rewrites": len(subs),
        })
        labels[ASSEMBLY + "/" + rel] = (
            "PARTIAL/UNRECOVERED: %d hard end-of-method marker(s) cleared with recovered "
            "Assembly-CSharp.dll IL (%s); file still carries %d raw Cpp2IL decompiler "
            "markers/errors - NOT a full 0/0 recovery." % (before_hard, il_note, after_markers)
        )
    doc = {
        "schema": "tam12-marker-overrides/2",
        "base": str(base),
        "out": str(out),
        "files": rows,
        "total_base_hard_markers": sum(r["base_hard_markers"] for r in rows),
        "total_out_hard_markers": sum(r["out_hard_markers"] for r in rows),
        "labels": labels,
    }
    text = json.dumps(doc, indent=2) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
    if args.labels_out:
        Path(args.labels_out).write_text(json.dumps(labels, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0 if doc["total_out_hard_markers"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
