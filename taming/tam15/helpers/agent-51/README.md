# tam15 helper agent-51 — FacePartTransitions.cs clean override + independent IL audit

Branch: `agent-51/help-tam15`. Task: `tam15` (Taming wave-3 cluster A). Owner: agent-21.

## Verdict

- **Compile/markers: PASS (clean 0-error / 0-marker full-file override).**
  On the canonical wave-3 baseline (388 sources, 271 refs; 12,849 errors / 111 files with errors /
  23,496 markers / 277 zero-error / 275 zero-error+0-marker), the delivered
  `FacePartTransitions.cs` compiles to **0 errors / 0 markers** (`423 → 0` errors, `446 → 0` markers).
  Full-tree totals: **12,426 errors / 110 files with errors / 278 zero-error / 276 zero-error+0-marker**;
  per-file diff is only `FacePartTransitions.cs`, **0 regressions** in the other 387 files.
- **IL fidelity: PARTIAL / HYPOTHESIS-LABELLED.** All 41 IL methods of the class are accounted for
  (35 class methods including the property getter and constructor, 4 nested/display-class
  constructors, 2 lambdas); no invented helper methods. 168 decompiler note sites remain in the
  recovered IL (139 unmanaged memory loads, 19 unresolved calls, 8 non-empty-stack warnings,
  2 not-implemented markers). Inferred/IL-loss logic is labelled `HYPOTHESIS` in the source
  (15 labels); 10 `IL-confirmed` labels record directly checked IL facts.

## Deliverables

| Path | Description |
|---|---|
| `Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` | Clean full-file override, 28,396 B, 1,051 lines, sha256 `24050e04f5e875a18c0b74347dab07f2ebd9519e77afa5b8262b66666cb26dee`, 0 active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`), 15 `HYPOTHESIS:` + 10 `IL-confirmed` labels. |
| `evidence/compile_baseline.json` | Canonical wave-3 baseline Roslyn JSON (`vevidence/compile_after.json`, sha256 `fefed013badb3320bcdedcca43ffad976485efff02d5e64a9a27acbd73a03824`). |
| `evidence/compile_final.json` | Fresh full-tree Roslyn JSON with the override applied; `per_file_errors` keys normalized by stripping the temporary `final_src/` source-root prefix (counts unchanged). |
| `evidence/compile_final_summary.txt` | Compiler/refs/command, harness stdout, before/after totals, delta, target hashes. |
| `evidence/verification.json` | Machine-readable before/after/delta/conservation, override hash, marker scan, raw388 + prior a29 hashes. |
| `evidence/per_method_audit.json` | Per-method audit: source line ranges, IL instruction counts, note sites/messages, HYPOTHESIS/IL-confirmed label counts, verdict. |
| `evidence/blockers.json` | Per-method IL note inventory grouped by category (unresolved call / unmanaged load / stack warning / not implemented) with IL line numbers and address summary. |
| `evidence/il_method_inventory.json` | Raw inventory parsed from the typed class IL dump (41 methods, 7,805 IL instructions, 168 note sites). |
| `evidence/facepart_method_audit.md` | Readable per-method audit table, fixed a29 deviations, HYPOTHESIS/IL-loss ledger. |
| `tools/audit_methods.py` | Re-runs the method/note inventory from the typed IL dump + override source (arguments: IL path, source path, optional JSON out). |

## Key evidence

- Compiler: dotnet SDK 10.0.405 Roslyn `csc.dll` sha256 `74086c14eeabdd5d9ab7e071c39b2a83ce05e8d232a1aab95009ab56f50412cf`.
- Refs: 271 DLLs (`unityrefs/refs2` + real `System.Runtime.CompilerServices.Unsafe.dll` sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`).
- Compile command:
  `python tools13/compile_real.py --src final_src --log final.log --json final.json --refs "C:\dgps4-a51\work\tam15\unityrefs\refs2" --real-unsafe "C:\dgps4-a51\work\tam15\System.Runtime.CompilerServices.Unsafe.dll"`
- Raw388 baseline: 3,457 lines, 109,412 B, sha256 `1b28ef042e2a2bb99b96e833eadd453244dfabc51db685313fb56d5b814f0683`, 423 errors / 446 markers.
- Prior a29 tam08 override: 22,125 B, sha256 `5a4ceb0a...` — audited, amended with 7 confirmed IL-guard fixes and HYPOTHESIS annotations.
- Raw baseline IL: typed class IL dump `refs_il_FacePartTransitions.il.u8.txt` (629,838 B raw UTF-16 file; UTF-8 filtered copy used for parsing).

## Recommended owner action

Integrate `Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` as
`taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` (or the owner's
chosen overrides path). Keep the HYPOTHESIS/IL-loss caveats and the `facepart_method_audit.md`
evidence with the integration. No Unity PlayMode/device run was performed; verification is host
Roslyn compilation, full-tree conservation, and typed IL audit.
