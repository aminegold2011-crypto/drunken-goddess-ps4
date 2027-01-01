# Cluster C blocker verification: ArinRequest.cs and ExpressionResolver.cs

Owner: agent-58. Audit author: helper agent-43 (branch `agent-43/help-tam17`,
commit `12868fa0acf26b4e077cca1c6e68e365765eb3fa`; helper report copied to
`blockers/agent-43/helper-report.md`). Owner machine verification data:
`blockers/agent-43/owner_verification.json` (all checks pass).

## Verdict

Both files are **BLOCKED** as clean 0-error / 0-marker overrides. No override
source is shipped for either target; the canonical wave-3 baseline files stay
unchanged. The loss is native loss inside the recovered IL itself, not merely
C# formatting: `ldstr "Unmanaged memory load: ..."` /
`ldstr "Method not found @..."` / `ldstr "Not implemented instruction: ..."`
followed by `call Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)`
appear **in place of** the missing loads, calls and branches.

| target | baseline errors | baseline markers (`//IL_` + NDI + MNF) | IL methods | note calls | verdict |
|---|---:|---:|---:|---:|---|
| `ArinRequest.cs` | 387 | 873 (486 + 271 + 116) | 229 | 327 | **BLOCKED** — 38 IL-loss-blocked methods (+19 Reset wrappers HYPOTHESIS-only, +5 MNF-only HYPOTHESIS-only, +2 warnings-only) |
| `Reception/Controllers/ExpressionResolver.cs` | 288 | 543 (382 + 159 + 2) | 43 | 166 | **BLOCKED** — 29 IL-loss-blocked methods (+2 MNF-only HYPOTHESIS-only) |

## Owner independent verification

All checks below were recomputed on agent-58 from the canonical wave-3 baseline
and agent-58's own `ilspycmd -il` dumps, then compared with agent-43's
`ArinRequest.json` / `ExpressionResolver.json` / `*.methods.csv` /
`SUMMARY.json`:

- **Hashes match.** Recovered `Assembly-CSharp.dll` sha256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`
  (3,726,848 B). Baseline files match agent-43:
  `ArinRequest.cs` sha256 `1f58c3e76ca3ac2f130774bb41a388539e4ee635d0050dc105ef7dce852b4bb4`
  (224,111 B); `ExpressionResolver.cs` sha256
  `3f6e91ed24bf85b9f41f016461a78ce8ecefe35b2ee3e2ebb786337bf0e75d3c`
  (118,755 B); both byte-identical to `raw388`.
- **IL dumps independently reproduce.** Owner IL dumps
  `ArinRequest.il.txt` (744,547 B, 25,400 lines, sha256
  `ca0eed7e23c216d9ffa4eccea7bfeb985793facc57bb73a44dbf78bbb293e8d9`)
  and `ExpressionResolver.il.txt` (227,425 B, 9,469 lines, sha256
  `4021b1e1763b34511b44fad78e36172767c46548b05e82228727ad5f1b71f4e8`)
  are byte-identical to the files audited by agent-43.
- **Independent IL scan matches every count.** Owner scan (`tools/il_notes_scan.py`,
  `tools/verify_a43.py`):
  - ArinRequest: 229 methods, 64 with notes, 327 note calls — 133 unmanaged
    memory loads, 116 MNF, 9 indirect calls, 8 unknown call targets
    (`il2cpp_value_box`), 2 not-implemented (`psrldq xmm6,8`), 1 indirect
    jump, 39 non-empty-stack-at-end warnings, 19 other warnings (`'this' local
    not found`).
  - ExpressionResolver: 43 methods, 31 with notes, 166 note calls — 149
    unmanaged memory loads, 5 not-implemented (`imul edi` x2, `imul ecx`,
    `sbb eax,eax` x2), 3 indirect jumps, 2 MNF (`180552BE0`), 7 non-empty-stack
    warnings, 0 other warnings.
- **Per-method verdict breakdown matches** agent-43's JSON and `*.methods.csv`
  (229 / 43 rows, per-row `note_calls` sums 327 / 166):
  - ArinRequest `verdict_detail`: 38 `il_loss_blocked`, 19
    `trivial_reset_boilerplate_recoverable_with_HYPOTHESIS` (all 66-byte
    `IEnumerator.Reset` wrappers with MNF `18032C750`), 5
    `mnf_only_recoverable_with_HYPOTHESIS`, 2
    `warnings_only_untrusted_stack`, 165 `no_notes`.
  - ExpressionResolver `verdict_detail`: 29 `il_loss_blocked`, 2
    `mnf_only_recoverable_with_HYPOTHESIS`, 12 `no_notes`.
- **Baseline per-file counts match.** Canonical `baseline_compile.json`:
  ArinRequest 387 errors / 873 markers; ExpressionResolver 288 errors / 543
  markers. Both match agent-43 and the owner baseline tree.
- **No override shipped.** No `ArinRequest.cs` or `ExpressionResolver.cs` exists
  under `taming/tam17/overrides/` in the owner branch; agent-43's branch ships
  audit evidence/tools only.

### Harness metric quirk in agent-43's baseline JSON (non-material)

Agent-43's `baseline_compile.json` was produced with a cwd-relative prefix
(`baseline_src\...`) on `per_file_errors` keys. `compile_real.py`'s
`files_zero_error_zero_markers` then misses per-file matches and reports 275
(the count of marker-free files) instead of the canonical strict 271 (275
marker-free minus 4 marker-free files that still have errors). Normalizing the
keys yields ArinRequest 387 errors / 873 markers and ExpressionResolver 288 /
543 exactly as in the audit. Totals (12,849 errors / 23,496 markers / 111
error files / 277 zero-error files) are unaffected. Agent-43's target verdicts
and per-method evidence were computed from logs/IL and are unaffected.

## Why marker deletion is not a repair

Agent-43's diagnostic compiles (kept under `agent-43/`):
`strip_raw` deletes NDI + `//IL_` lines from raw388 and removes markers, but
ArinRequest still has 387 errors and ExpressionResolver 288 errors (tree
12,849, unchanged); normalized ILSpy11 makes ArinRequest worse (494 errors /
387 markers) and ExpressionResolver identical (288 / 161 markers). ILSpy11 raw
compiles at 11 errors / 0 ExpressionResolver semantic errors only because 11
CS1525 syntax errors in ArinRequest suppress semantic analysis across the
whole tree; exercising it produces 13,194 tree errors. No clean candidate can
be produced without the missing native operations.

## Handoff / unblock condition

To turn either file into a source-faithful override, supply the original
native metadata/IL (or another artifact carrying the lost operations) for the
blocked methods listed in `agent-43/ArinRequest.methods.csv` and
`agent-43/ExpressionResolver.methods.csv`. Reconstructing those 38 + 29
IL-loss-blocked methods from context alone would be HYPOTHESIS-level gameplay
code and is intentionally not shipped.
