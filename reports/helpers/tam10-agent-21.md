# tam10 — agent-21 helper: independent cold compile, evidence-pack reproducibility audit, and raw-vs-override literal/API/IL spot checks

## Summary

Independent verification of owner agent-9's final tam10 tip
`origin/agent-9/tam10` @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e` on
agent-21's own RDP. The owner's 12 overrides were extracted directly from that
commit, overlaid on a fresh copy of the raw 388-file Cpp2IL tree, and compiled
with the same Roslyn harness (`compile_real.py` sha256
`101a38303a8f81ca349fdee1a0266b06362cbecda771893ddf6b567691f378f7`, csc
9.0.321, 167 refs including real `System.Runtime.CompilerServices.Unsafe.dll`
sha256 `b8a7092b...`).

Result: **independent reproduction succeeds with exact agreement** —
13,968 -> 13,127 errors, 139 -> 128 files-with-errors, 249 -> 260 zero-error,
226 -> 238 zero-error+0-marker, 27,540 -> 26,122 markers, only the 12 target
files change (12/12 at 0 errors / 0 markers), -841 errors / -1,418 markers
exact conservation, 0 regressions in 376 other files. Top-12 `per_code`
counts and normalized `per_file_errors` / `per_file_markers` maps equal the
owner's committed `compile_before.json` / `compile_after.json`. Re-running the
owner's `taming/tam10/tools/verify_tam10.py` against my fresh logs reproduces
`evidence/verify.json` and all 24 per-file logs **byte-identically**. No new
compile-blocking or clear runtime-showstopper defect was found in the non-AOM
overrides beyond the documented HYPOTHESIS/PARTIAL items; one optional
non-blocking IL-fidelity follow-up (agent-11's two AOM null-array NRE fixes)
is confirmed against IL.

## Findings

1. **Fresh compile matches owner exactly.** Raw tree:
   `{"rc": 1, "sources": 388, "refs": 167, "errors": 13968, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}`
   (markers 27,540). Raw + 12 owner overrides:
   `{"rc": 1, "sources": 388, "refs": 167, "errors": 13127, "files_with_errors": 128, "files_zero_error": 260, "files_zero_error_zero_markers": 238}`
   (markers 26,122). Normalized per-file diff: exactly 12 changed files
   (ActionOrderManager 264/400->0/0, ArinIdleTalk 5/34->0/0,
   CharacterInteractionMenu 71/103->0/0, ConfirmWindowManager 8/6->0/0,
   WomenRoomGate 42/77->0/0, MTimingBar 278/357->0/0, CommandRegistry
   46/186->0/0, DanaController 45/57->0/0, OrderMenuBuilder 3/29->0/0,
   CommandDefinition 0/2->0/0, CommandBox 70/144->0/0, DanaVoiceManager
   9/23->0/0), zero regressions. Independent sha256 directory diff of the 388
   source files also shows only those 12 files differ.
2. **Evidence pack hashes all valid.** Delivered rerunnable checker
   `taming/tam10/helpers/agent-21/tools/verify_evidence_pack.py` (git-ref and
   extracted-tree modes, both `pass=true`, `checks_failed=0`): 12 override
   blobs match MANIFEST sha256/bytes/lines and `verify.json` rows; 28
   `evidence_files` and 4 `supporting_docs` hashes/sizes match committed
   bytes; per-file logs contain 841 before error lines and 0 after error lines;
   active markers and placeholder tokens are 0 across all 12 overrides. The 13
   `NotSupportedException` occurrences are standard C# iterator `Reset()`
   boilerplate; 19 HYPOTHESIS comments are present (AOM 14, WomenRoomGate 3,
   ConfirmWindowManager 1, CommandRegistry 1).
3. **Owner evidence generator is reproducible.** Running owner
   `verify_tam10.py` on my fresh normalized logs exited 0 with
   `{"before_errors": 13968, "after_errors": 13127, "error_delta": 841, "marker_delta": 1418, "targets_clean": 12, "target_count": 12, "other_file_diffs": 0, "conservation_ok": true}`.
   It regenerated `evidence/verify.json` and all 24 `per_file_logs/*.txt`
   byte-identically. `compile_before.json` (19,447 B) and `compile_after.json`
   (18,983 B) differ from committed only in the ordering of tied count entries
   (semantically equal on all maps/counts). `compile_excerpt.txt` is the 28th
   evidence file and is manually authored (not emitted by the generator); its
   hash matches MANIFEST. All other MANIFEST top-level fields, all override
   hashes, doc hashes, toolchain block and totals are identical.
4. **Raw-vs-override literal/API audit clean.** 8/12 overrides have identical
   runtime string-literal sets to raw (excluding Cpp2IL diagnostic strings).
   Four files differ only by equivalent interpolation rewrites whose formats
   match recovered IL/`ldstr` (AOM 4 strings at `aom.il.txt` lines 7578/7678/
   10242; DanaController log; CommandBox 2 strings). Only OrderMenuBuilder
   adds 13 `order.*_to_*` IDs, which are the explicitly documented HYPOTHESIS
   reconstruction of the lost `AddPoseTransitions` switch arms. No raw runtime
   literal was silently dropped. Declared field/method counts match raw for
   WomenRoomGate 14/10, DanaController 14/41, OrderMenuBuilder 0/9,
   CommandDefinition 14/1, CommandBox 7/24, DanaVoiceManager 4/8, and
   ConfirmWindowManager methods 8/8.
5. **IL/semantic spot checks.** OrderMenuBuilder `Build` control flow,
   `AddUncoverCommands` exact conditions (`pose <= B || pose == C`,
   `pose <= A1 || pose == B`, `pose == C`) and `AddAssShakeEntry` (`pose-2 <= 1`
   == B/B1) match raw. `il_a29/OrderMenuBuilder.il.txt` lines 1867/1873/1938/
   2047 confirm the three lost jump tables (`0x47FBE4`, `0x47F69C`,
   `0x4803A8`) and only the surviving `order.A_to_C` literal, so PARTIAL status
   is accurate. Agent-11's AOM variant `1d8bf4f8...` is a 39-line diff from
   owner `cb1c89c8...` consisting solely of restoring the IL_0077
   NullReferenceException paths in `GetOrderText`/`GetOrderBackground`
   (`aom.il.txt` 4846-4849, 4910-4913) plus a HYPOTHESIS comment on
   `GetSelectedParts`; optional IL-fidelity follow-up, not a gate blocker.
6. **Limits:** no Unity PlayMode/PS4 runtime was run here, and the IL dumps
   come from the Cpp2IL-recovered `Assembly-CSharp.dll` (not the original
   native `GameAssembly.dll`, absent on this RDP), so runtime hypotheses and
   OrderMenuBuilder jump tables remain unresolved.

## Changes

- `taming/tam10/helpers/agent-21/tools/verify_evidence_pack.py` — rerunnable
  evidence-pack integrity checker (hash/bytes/lines for overrides, 28 evidence
  files and 4 docs; recomputed conservation/regression/changed-file checks;
  per-file log counts; marker/placeholder scan). Git-ref and tree modes.
- `taming/tam10/helpers/agent-21/evidence/audit.json` — machine-readable
  independent audit results (fresh compile summaries/top codes, 12-file delta,
  evidence pack validation, owner-tool reproduction, literal/API audit, IL
  spot checks with line references).
- `taming/tam10/helpers/agent-21/NOTES.md` — full commands, outputs, hashes,
  normalization note, and limitation details.
- `reports/helpers/tam10-agent-21.md` — this report.

## Verification

Commands run (all on agent-21 RDP, 2027-01-01):
```
# fresh raw and overlay compiles
python tools\compile_real.py --src C:\dgps4-a21\work\taming\a21_raw --log ...\a21_raw_abs.log --json ...\a21_raw_abs.json --refs ...\unityrefs\refs2 --real-unsafe ...\System.Runtime.CompilerServices.Unsafe.dll
python tools\compile_real.py --src C:\dgps4-a21\work\taming\a21_final --log ...\a21_final_abs.log --json ...\a21_final_abs.json --refs ...\unityrefs\refs2 --real-unsafe ...\System.Runtime.CompilerServices.Unsafe.dll
# evidence pack validation (both modes)
python taming\tam10\helpers\agent-21\tools\verify_evidence_pack.py --ref origin/agent-9/tam10
python taming\tam10\helpers\agent-21\tools\verify_evidence_pack.py --tree C:\dgps4-a21\work\taming\a21_owner_tree
# owner tool reproduction (scratch out-dir) -> verify.json + 24 logs byte-identical
python verify_tam10.py --before-json a21_raw_norm.json --after-json a21_final_norm.json --before-log a21_raw_norm.log --after-log a21_final_norm.log ... --out-dir <scratch>
```
Observed: compile totals/top codes as in Findings 1; validator
`pass=true checks_failed=0` on both modes; owner tool `rc=0`,
`other_file_diffs=0`, `conservation_ok=true`, 25 generated files byte-identical
(verify.json + 24 logs). No files in the owner's `taming/overrides` or
`taming/tam10` were modified by this helper.

## Handoff / Next steps

- **Integrator:** merge owner `agent-9/tam10` as planned; this helper branch
  adds only verification tooling/evidence/report and does not alter any
  override. `verify_evidence_pack.py --tree <repo>` can re-check the evidence
  pack after merge.
- **Optional non-blocking IL-fidelity follow-up:** adopt agent-11's
  `ActionOrderManager.cs` (`1d8bf4f8a465b684eb966c04a46d76144e6bed50653cafe7b687a9fac6e0a13a`,
  branch `agent-11/help-tam10` @ `6266fce3`) if stricter IL null-dereference
  fidelity in `GetOrderText`/`GetOrderBackground` is wanted; agent-29 verified
  it compiles to identical 13,127/128/260/238 totals and I confirmed the
  39-line diff and IL_0077 evidence. Owner AOM `cb1c89c8...` already meets the
  0/0 gate.
- **Still open (owner-documented):** OrderMenuBuilder PARTIAL jump tables
  (`0x47FBE4`, `0x47F69C`, `0x4803A8`) and omitted state-dependent IDs require
  the original native binary or runtime evidence; all HYPOTHESIS items remain
  runtime-pending until Unity/PS4 verification.
