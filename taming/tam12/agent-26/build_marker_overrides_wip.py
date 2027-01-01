#!/usr/bin/env python3
"""Build the 4 tam12 marker-file overrides from the canonical tam02 wip_partial copies.

Why wip_partial and not raw388:
  The tam02 pass5 compile fixture (used by tam09/tam10/tam11 and the tam12 owner
  harness) is raw388 + tam02 clean overrides + tam02 wip_partial. The four
  hard-marker files are NOT in tam02 overrides; their canonical compile-fixture
  copies live in tam02/wip_partial and already contain cross-file/property-name
  fixes (e.g. Rect.m_Height -> Rect.height, Button.onClick, dropped base._002Ector).
  Regenerating them from raw388 regresses Roslyn errors (observed +3/+10/+14 on
  ActionEntryButton/CommandExecutor/HStatusPage). This script patches the
  wip_partial copies in place (method-level edits only), preserving the tam02
  fixture fixes and every other line byte-for-byte.

IL evidence (recovered Assembly-CSharp.dll, 3,724,800 B, sha256
2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D, ilspycmd
11.3.0.10298 -il). The run-52770793666 DLL (3,726,848 B, sha256
7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9) shows the
same instruction patterns for all four methods; only the CommandExecutor lambda
RVAs shift (b__2 0x1f0d54 / b__3 0x1f0dbc, same code size 0x59).
  1. ActionEntryButton.HandleClick RVA 0x2acec size 0x9b:
     IL_0018 brtrue IL_005a (ret) => customPress != null returns.
     IL_003a brtrue IL_005b => customClick != null loads the delegate and ends
     without rejoining IL_0049; original invoke was lost (IL_0096 Note stub).
     IL_0049 SelectAction(actionKey) only runs when both are null.
  2. ArinNextPanel.AddLayoutHeight RVA 0x3dab8 size 0x6e:
     only resolved calls are AddComponent<LayoutElement>() (IL_0009) and
     set_minHeight(height) (IL_0037). IL_003c..0069 are two unresolved metadata
     loads (Il2CppClass<LayoutElement> +398/+3A0) plus a lost indirect jump and
     missing final ret. Minimal IL-faithful body keeps the two real operations;
     recovering the lost calls is not possible from this stub IL.
  3. CommandExecutor.<>c__DisplayClass18_0 b__2 RVA 0x1f0b84 size 0x59 and
     b__3 RVA 0x1f0bec size 0x59 (both passed to PlayerActionSequencer):
     each loads onOutfitChange then onFinish; both delegate invokes + ret were
     lost (Indirect call v4 / Indirect jump v52). Body: onOutfitChange();
     onFinish(); return. The inline !flag&&!flag3&&!flag5 branch (IL_02f2..032a)
     has the same lost pattern for v117/v118 and branches to IL_049d ret, so it
     is restored to onOutfitChange(); onFinish(); as well.
  4. WRMY.Lobby.HStatusPage.Refresh RVA 0x177244 size 0x705:
     IL_06f6 brtrue IL_052d; true path sets content/scroll then br IL_0593 (ret).
     false path IL_06fb emits the Cpp2IL stack-warning stub and falls off the end
     of the void method (no ret in IL). It must return, NOT fall into the C# body
     that follows the IL_05ef label (only earlier IL branches target IL_05ef).
     Replacing the Note+/*Error*/ pair with `return;` is the faithful equivalent.

These remain PARTIAL marker-cleared files: the four files still carry many
other recovered-IL markers/errors, documented in the evidence JSON and report.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ASSEMBLY = "Assets/Scripts/Assembly-CSharp"

EXPECTED = {
    "ActionEntryButton.cs": "300F339B61B6A1C591324A753FFB71758A11B44912DD761E87B22F24995B4F81",
    "ArinNextPanel.cs": "0272B34A075747A228E755F00FF75D2E151BC1F944A59444E2C805468C771D68",
    "Reception/Controllers/CommandExecutor.cs": "CADEAA8BC35BE027E5FFE4D0E7BAF27757046300F9DB9A1D36F8E125F3860C0A",
    "WRMY/Lobby/HStatusPage.cs": "A6EAC8998552FCC61DA1FD7F22E61A48DD0A31247D10C118672E1EA2498A03BF",
}

AE_NEW = """\tprivate void HandleClick()
\t{
\t\t// tam12 IL evidence: RVA 0x2acec (code size 0x9b). customPress != null
\t\t// returns (IL_0018 brtrue IL_005a -> ret); customClick != null loads the
\t\t// delegate (IL_003a brtrue IL_005b) and ends without rejoining IL_0049
\t\t// (the invoke itself was lost in recovered IL, IL_0096). Only when both
\t\t// are null does IL_0049 call ActionOrderManager.Instance.SelectAction.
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
"""

AN_NEW = """\tprivate static void AddLayoutHeight(GameObject go, float height)
\t{
\t\t// tam12 IL evidence: RVA 0x3dab8 (code size 0x6e). Only two real
\t\t// operations are resolved: AddComponent<LayoutElement>() at IL_0009 and
\t\t// set_minHeight(height) at IL_0037. IL_003c..0069 are lost metadata loads
\t\t// (Il2CppClass<LayoutElement> +398/+3A0), a lost indirect jump v78 and a
\t\t// missing final ret; the lost calls cannot be reconstructed from this IL.
\t\tLayoutElement layoutElement = go.AddComponent<LayoutElement>();
\t\tlayoutElement.minHeight = height;
\t}
"""

CE_B2_NEW = """\t\t\t\t// tam12 IL evidence: <StartOutfitChangeFlow>b__2, RVA 0x1f0b84 (code
\t\t\t\t// size 0x59). Loads onOutfitChange then onFinish; both delegate
\t\t\t\t// invokes and the trailing ret were lost (Indirect call v4 /
\t\t\t\t// Indirect jump v52), so invoke both actions in order.
\t\t\t\tAction onComplete = () =>
\t\t\t\t{
\t\t\t\t\tonOutfitChange();
\t\t\t\t\tonFinish();
\t\t\t\t};
"""

CE_B3_NEW = """\t\t\t\t// tam12 IL evidence: <StartOutfitChangeFlow>b__3, RVA 0x1f0bec (code
\t\t\t\t// size 0x59). Same recovered pattern as b__2: invoke onOutfitChange
\t\t\t\t// then onFinish.
\t\t\t\tAction onComplete2 = () =>
\t\t\t\t{
\t\t\t\t\tonOutfitChange();
\t\t\t\t\tonFinish();
\t\t\t\t};
"""

CE_INLINE_OLD = (
    "\t\t\t\t\t\tAction action3 = onOutfitChange;\n"
    "\t\t\t\t\t\tCpp2ILHelpers.NoteDecompilerIssue(\"Indirect call: v117.invoke_impl (System.IntPtr) (should have been resolved before IL gen)\");\n"
    "\t\t\t\t\t\tAction action4 = onFinish;\n"
    "\t\t\t\t\t\tCpp2ILHelpers.NoteDecompilerIssue(\"Indirect call: v118.invoke_impl (System.IntPtr) (should have been resolved before IL gen)\");\n"
)
CE_INLINE_NEW = (
    "\t\t\t\t\t\t// tam12 IL evidence: inline !flag&&!flag3&&!flag5 branch\n"
    "\t\t\t\t\t\t// (IL_02f2..032a) has the same lost delegate pattern v117/v118\n"
    "\t\t\t\t\t\t// and branches to IL_049d ret; invoke both actions in order.\n"
    "\t\t\t\t\t\tonOutfitChange();\n"
    "\t\t\t\t\t\tonFinish();\n"
)

HS_OLD = (
    "\t\t\tCpp2ILHelpers.NoteDecompilerIssue(\"Warning: Method ends with non empty stack (-58), the output could be wrong!\");\n"
    "\t\t\t/*Error: End of method reached without returning.*/;\n"
    "\t\t\tIL_05ef:\n"
)
HS_NEW = (
    "\t\t\t// tam12 IL evidence: RVA 0x177244. IL_06f6 brtrue IL_052d; the true\n"
    "\t\t\t// path sets _content/scroll, then br IL_0593 (ret). The false branch\n"
    "\t\t\t// (IL_06fb) is a Cpp2IL stack-warning stub and falls off the end of\n"
    "\t\t\t// this void method, so it must return instead of falling into the\n"
    "\t\t\t// C# IL_05ef block (only earlier branches target IL_05ef).\n"
    "\t\t\treturn;\n"
    "\t\t\tIL_05ef:\n"
)

HARD = re.compile(r"/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=", re.MULTILINE)
ACTIVE_MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_ERROR_STMT = "/*Error: End of method reached without returning.*/;"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def marker_counts(text: str):
    return {
        "hard": len(HARD.findall(text)),
        "hard_error_stmt": text.count(HARD_ERROR_STMT),
        "active": {m: text.count(m) for m in ACTIVE_MARKERS},
        "active_total": sum(text.count(m) for m in ACTIVE_MARKERS),
    }


def sub_once(text: str, old: str, new: str, label: str) -> str:
    n = text.count(old)
    if n != 1:
        raise SystemExit("%s: expected exactly 1 match, got %d" % (label, n))
    return text.replace(old, new, 1)


def patch_file(rel: str, text: str):
    if rel == "ActionEntryButton.cs":
        pat = re.compile(r"\tprivate void HandleClick\(\)\n\t\{\n.*?\n\t\}\n", re.DOTALL)
        if len(pat.findall(text)) != 1:
            raise SystemExit("ActionEntryButton.HandleClick match count != 1")
        if HARD_ERROR_STMT not in pat.search(text).group(0):
            raise SystemExit("ActionEntryButton.HandleClick target lost its hard marker")
        return pat.sub(lambda m: AE_NEW, text, count=1)
    if rel == "ArinNextPanel.cs":
        pat = re.compile(r"\tprivate static void AddLayoutHeight\(GameObject go, float height\)\n\t\{\n.*?\n\t\}\n", re.DOTALL)
        if len(pat.findall(text)) != 1:
            raise SystemExit("ArinNextPanel.AddLayoutHeight match count != 1")
        if HARD_ERROR_STMT not in pat.search(text).group(0):
            raise SystemExit("ArinNextPanel.AddLayoutHeight target lost its hard marker")
        return pat.sub(lambda m: AN_NEW, text, count=1)
    if rel == "Reception/Controllers/CommandExecutor.cs":
        pat2 = re.compile(
            r"\t\t\t\tAction onComplete = \(\) =>\n\t\t\t\t\{\n.*?\n\t\t\t\t\};\n",
            re.DOTALL,
        )
        pat3 = re.compile(
            r"\t\t\t\tAction onComplete2 = \(\) =>\n\t\t\t\t\{\n.*?\n\t\t\t\t\};\n",
            re.DOTALL,
        )
        if len(pat2.findall(text)) != 1 or len(pat3.findall(text)) != 1:
            raise SystemExit("CommandExecutor lambda match counts: %d/%d" % (len(pat2.findall(text)), len(pat3.findall(text))))
        if HARD_ERROR_STMT not in pat2.search(text).group(0) or HARD_ERROR_STMT not in pat3.search(text).group(0):
            raise SystemExit("CommandExecutor lambda hard markers missing")
        text = pat2.sub(lambda m: CE_B2_NEW, text, count=1)
        text = pat3.sub(lambda m: CE_B3_NEW, text, count=1)
        text = sub_once(text, CE_INLINE_OLD, CE_INLINE_NEW, "CommandExecutor inline branch")
        return text
    if rel == "WRMY/Lobby/HStatusPage.cs":
        return sub_once(text, HS_OLD, HS_NEW, "HStatusPage.Refresh tail")
    raise SystemExit("unexpected file " + rel)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wip-partial", required=True,
                    help="tam02 wip_partial/Assets/Scripts/Assembly-CSharp tree")
    ap.add_argument("--out", required=True,
                    help="output override root containing Assets/Scripts/Assembly-CSharp")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    src = Path(args.wip_partial).resolve()
    out = Path(args.out).resolve()
    rows = []
    for rel in EXPECTED:
        p = src / rel
        if not p.is_file():
            raise SystemExit("missing wip_partial file: " + rel)
        raw_bytes = p.read_bytes()
        sha_before = hashlib.sha256(raw_bytes).hexdigest()
        if sha_before.upper() != EXPECTED[rel]:
            raise SystemExit("unexpected wip_partial source hash for %s: %s" % (rel, sha_before))
        text = raw_bytes.decode("utf-8")
        before = marker_counts(text)
        if before["hard"] != {"ActionEntryButton.cs": 1, "ArinNextPanel.cs": 1,
                              "Reception/Controllers/CommandExecutor.cs": 2,
                              "WRMY/Lobby/HStatusPage.cs": 1}[rel]:
            raise SystemExit("unexpected hard marker count for %s: %d" % (rel, before["hard"]))
        patched = patch_file(rel, text)
        after = marker_counts(patched)
        if after["hard"] != 0 or after["hard_error_stmt"] != 0:
            raise SystemExit("hard markers remain in %s: %r" % (rel, after))
        dst = out / ASSEMBLY / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(patched.encode("utf-8"))
        rows.append({
            "path": ASSEMBLY + "/" + rel,
            "source": "tam02/wip_partial canonical compile fixture",
            "source_sha256": sha_before.lower(),
            "out_sha256": sha256_text(patched),
            "source_bytes": len(raw_bytes),
            "out_bytes": len(patched.encode("utf-8")),
            "before": before,
            "after": after,
            "delta_hard": after["hard"] - before["hard"],
            "delta_active_markers": after["active_total"] - before["active_total"],
            "label": "PARTIAL_MARKER_CLEARED_WIP_FIXTURE",
        })
    doc = {
        "schema": "tam12-agent26-marker-overrides-wip/1",
        "wip_partial": str(src),
        "out": str(out),
        "il_source": {
            "assembly": "taming/ExportedProject export AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll",
            "bytes": 3724800,
            "sha256": "2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D",
            "tool": "ilspycmd 11.3.0.10298 -il",
        },
        "hard_markers_before": sum(r["before"]["hard"] for r in rows),
        "hard_markers_after": sum(r["after"]["hard"] for r in rows),
        "active_markers_before": sum(r["before"]["active_total"] for r in rows),
        "active_markers_after": sum(r["after"]["active_total"] for r in rows),
        "files": rows,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: doc[k] for k in (
        "schema", "hard_markers_before", "hard_markers_after",
        "active_markers_before", "active_markers_after")}, indent=1))
    for r in rows:
        print("%s: %d -> %d active markers (hard %d -> %d)" % (
            r["path"], r["before"]["active_total"], r["after"]["active_total"],
            r["before"]["hard"], r["after"]["hard"]))


if __name__ == "__main__":
    main()
