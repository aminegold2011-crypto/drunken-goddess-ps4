# tam16 helper agent-52 - slice 3 independent IL-loss audit + override verification

Helper slice 3 (agent-52, branch `agent-52/help-tam16`):

1. independent IL-loss blocker audit of the 3 cluster-B wave-3 targets using
   fresh `ilspycmd -il` dumps of the recovered `Assembly-CSharp.dll`;
2. independent baseline reproduction of the wave-3 Taming compile;
3. independent override verification harness (fresh full-tree Roslyn compile,
   0-error/0-active-marker/0-hard-marker targets, conservation, 0 regressions,
   anti-fake-pass structural checks) for candidate overrides as they are pushed.

No candidate override from the owner/other helpers had been pushed to origin at
the time this bundle was committed (helper refs carried only FLEET metadata
commits). Override verification results will be added as
`verify_<label>/` evidence when candidates arrive.

## Contents

| Path | What it is |
|---|---|
| `IL_LOSS_AUDIT.md` (31,549 B) | human-readable blocker audit: per-file baseline/IL/marker summary, category taxonomy, decompiler-note drift, compiler-generated vs game-code breakdown, per-method note tables, cross-file address map, inventory cross-check, verification implications |
| `il_loss_audit.json` (343,778 B) | machine-readable audit: per-target hashes/markers, full per-method note records (key, IL instruction count, categories, addresses, full message multiset), generated-vs-game-code split, note-diff vs baseline C#, cross-file address union with per-address method lists |
| `unresolved_address_index.json` | compact 85-address index (34 Method-not-found + 51 unmanaged-load) with uses/files/categories/methods |
| `BASELINE_REPRO.md` + `reproduction_check.json` + `selftest_*.json` | proof of exact wave-3 baseline reproduction (fresh compile vs published tam13 evidence, 0 per-file diffs) |
| `negtest_mdp_verification.json` | negative-control verification of untouched MDP baseline: verifier correctly reports FAIL (403 errors/717 markers, ILSpy tokens, OnClick/OnEvent empty-like) |
| `csaudit_baseline_*.json` | Roslyn syntax inventory of the 3 baseline target files (types/methods/ctors/props/fields/empty-like/markers/suspicious tokens) |
| `tools/parse_il.py`, `tools/audit_il_loss.py`, `tools/make_audit_md.py` | IL dump parser + audit generator (reproducible from `C:\taming\GameAssemblies\Assembly-CSharp.dll`) |
| `tools/verify_override.py`, `tools/csaudit/` | independent override verifier + Roslyn syntax auditor (C# .NET 10, Roslyn refs from local SDK 10.0.405) |

## Headline audit numbers

| Target | Baseline err/mk/hard | IL methods (with notes) | IL note calls | Unresolved addrs (MNF/unmanaged) | IL notes missing from baseline C# |
|---|---|---|---|---|---|
| CommandExecutor | 422 / 1,476 / 0 | 569 (193) | 583 | 59 (15/44) | 173 (16 distinct) |
| MassageTutorial | 420 / 639 / 0 | 158 (55) | 233 | 19 (15/4) | 42 (6 distinct) |
| MeasureDetailPage | 403 / 717 / 0 | 47 (23) | 255 | 16 (13/3) | 11 (5 distinct) |

Key findings for the owner/reviewers:

- `Cpp2ILInjected.Cpp2ILHelpers.NoteDecompilerIssue` in the recovered DLL is a
  literal no-op (`IL_0000: ret`); call sites mark Cpp2IL IL-loss statically but
  do not execute.
- **Active-marker counts understate IL loss**: 173 (CE), 42 (MT), 11 (MDP) DLL
  `NoteDecompilerIssue` calls have no corresponding call in the baseline C#.
  A clean-compiling override can therefore still be missing logic; method-level
  recovery must be checked against the IL dump (`il_loss_audit.json`).
- **MeasureDetailPage has two invisible blockers**: `OnClick(Image,Action)`
  (line 3281) and `OnEvent(GameObject,EventTriggerType,Action)` (line 3302)
  are empty bodies containing only `// ILSpy could not decompile ... Error
  decompiling @06000F4D/@06000F4E ... IndexOutOfRangeException` comments. They
  contain none of the three active markers yet fail to decompile. The verifier
  rejects them explicitly.
- **CommandExecutor baseline is tam12_cand**, not raw388: tam12 already
  recovered `<StartOutfitChangeFlow>b__2`/`b__3` (removing raw388's 2 hard
  `/*Error: End of method reached without returning.*/;` markers and 4
  NoteDecompilerIssue calls). Any new CE override must preserve that recovery
  and the surrounding logic.
- Cross-file shared unresolved addresses dominate: `18032C750` (122 uses:
  CE 102 / MT 20), `18032B9C0` (42), `18032C370` (41), `18032B9E0` (11);
  85 distinct addresses total (34 Method-not-found, 51 unmanaged-load,
  disjoint). Mapping them to managed callees requires native-side evidence or
  IL call-site patterns; otherwise reconstructed behavior is HYPOTHESIS.
- **Compiler-generated boilerplate inflates raw note counts.** CE: 101
  generated methods carry 304/583 note calls, including 51
  `IEnumerator.Reset` stubs with 207 calls (all 102 uses of `18032C750`; each
  body is `NoteDecompilerIssue` + `newobj NotSupportedException` + `throw`);
  92 game-code methods carry the other 279. MT: 22 generated methods carry
  77/233 (10 Reset stubs 40 calls, all 20 uses of `18032C750`); 33 game-code
  methods carry 156. MDP: 2 generated lambda methods carry 2 indirect-jump
  notes (`<OnClick>b__0`, `<OnEvent>b__0`); 21 game-code methods carry 253.
  `18032B9C0`/`18032C370` call sites sit next to `IndexOutOfRangeException` /
  throw blocks as well as ordinary code, consistent with IL2CPP exception
  helpers (HYPOTHESIS on exact identity; call-site pattern observed in IL).

## How to run verification on a candidate override

Prerequisites (local RDP only, never committed): `C:\taming` harness (raw388,
4 parse fixtures, refs2 271 DLLs, real Unsafe.dll, GameAssemblies
Assembly-CSharp.dll, inputs layers), `C:\dgps4-a52\work\tam16\baseline_work\after_src`
restored baseline tree (or let `verify_override.py` rebuild it from layers), and
the built `csaudit.exe`.

```powershell
# build csaudit once (Roslyn refs from local SDK 10.0.405)
cd C:\dgps4-a52\work\tam16\tools\csaudit; dotnet build -c Release

# verify candidate override root(s) that contain Assets/Scripts/Assembly-CSharp/<rel>
python C:\dgps4-a52\work\tam16\tools\verify_override.py `
  --label cand_ce `
  --override-root C:\path\to\override_root `
  --expect Reception/Controllers/CommandExecutor.cs `
  --out-dir C:\dgps4-a52\work\tam16\out\verify_cand_ce
```

`verify_override.py` rebuilds the before tree deterministically from
raw388 + 4 fixtures + tam02(228) + tam09(2) + tam10(12) + tam11(10) +
tam12_cand(253) + tam13(26) (tree digest
`c9f8f268c9b4eaad41d802d81f8f25637c7095f6bfe00ecff22cf3c1e5d40203`), copies the
candidate override on top, compiles BOTH trees with the canonical
`C:\taming\tools\compile_real.py`, and writes `verification.json` plus
`compile_before.json` / `compile_after.json` / gz logs. It fails when:
- any target is not 0 errors / 0 active markers / 0 hard markers after;
- any file has an error/marker/hard-marker regression or conservation fails;
- the override contains files absent from the baseline tree;
- non-generated types/members are missing;
- non-generated candidate methods are empty-like without a legitimate empty baseline, or baseline ILSpy-error/marker/comment-only methods are left empty;
- `ILSpy could not decompile`, `Error decompiling` or `NotImplementedException` tokens appear;
- `#if`/`#elif`/`#define`/`#error` preprocessor directives appear;
- override file shrinks below 20% of baseline size.

It records (review items, not auto-fail): `TODO`/`FIXME`/`placeholder`/`stub`
tokens, `#pragma warning`, non-generated added members, HYPOTHESIS labels, and
byte-identical candidates.
