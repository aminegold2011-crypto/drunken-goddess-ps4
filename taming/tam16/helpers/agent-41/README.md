# tam16 helper agent-41 — CommandExecutor.cs IL-loss audit & independent verification inputs

Slice: **CE IL-evidence / IL-loss audit + verification harness inputs** for
`Reception/Controllers/CommandExecutor.cs` (cluster B, wave 3).

No clean 0-error/0-marker full-file override is claimed here. The baseline compile
of `CommandExecutor.cs` still has **422 Roslyn errors / 1476 harness markers** and
**198 of 450 parsed methods touched**, including **234 hard Cpp2IL IL-loss notes**
(lost native loads/indirect targets) that cannot be resolved from the recovered
IL alone. See `evidence/commandexecutor_audit.md` (full verdict) and
`reports/helpers/tam16-agent-41.md`.

## Contents

- `tools/ce_audit.py` — deterministic audit generator (Python 3.10+, stdlib only).
- `evidence/commandexecutor_audit.json` — machine-readable audit
  (baseline compile inputs, error codes, NDI categories, method buckets, top
  error methods, address fan-out, IL dump comparison).
- `evidence/commandexecutor_audit.md` — human-readable audit + verdict.
- `evidence/commandexecutor_method_map.tsv` — 450 parsed methods with span,
  error count, hard NDI, MNF NDI, `//IL_` count, bucket, signature.
- `evidence/commandexecutor_ndi_sites.tsv` — all 410 active
  `NoteDecompilerIssue(...)` call sites with line, method start, category, note.
- `evidence/address_resolution.json` — 15 `Method not found @` addresses in CE:
  CE call counts/sites with context, cross-file fan-out raw388 vs baseline_wave3,
  resolved-file delta hunks (how peer files removed the address), clean-baseline
  comment precedents (HYPOTHESIS/inference, labelled in file), and the 44 unique
  unmanaged-load hex addresses with counts.

## Reproduce from scratch (canonical harness, Windows)

```powershell
# 1. baseline compile (must print 388 sources / 271 refs / 12849 errors / 111 files w/ errors)
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 `
  --log C:\dgps4-a41\work\tam16\baseline.log --json C:\dgps4-a41\work\tam16\baseline.json
# expect CommandExecutor.cs: 422 errors, 1476 markers

# 2. recovered IL dump (ILSpy 11.3.0.10298, ilspycmd.cmd in C:\taming\ilspycmd)
& C:\taming\ilspycmd\ilspycmd.cmd -il -t Reception.Controllers.CommandExecutor `
  C:\taming\GameAssemblies\Assembly-CSharp.dll > C:\dgps4-a41\work\tam16\ce.il
# expect 2064316 B, sha256 5f782c9bc6242f04748d7850b905902130bbe29509918eb1c6cc9e9a4437b3ac,
# 63335 lines, 569 .method, 583 NoteDecompilerIssue(string) calls

# 3. audit + evidence
python C:\dgps4-a41\repo\taming\tam16\helpers\agent-41\tools\ce_audit.py `
  --baseline C:\taming\baseline_wave3 --raw C:\taming\raw388 `
  --log C:\dgps4-a41\work\tam16\baseline.log `
  --compile-json C:\dgps4-a41\work\tam16\baseline.json `
  --il C:\dgps4-a41\work\tam16\ce.il `
  --out-dir C:\dgps4-a41\repo\taming\tam16\helpers\agent-41\evidence
```

The baseline tree `C:\taming\baseline_wave3` is the canonical wave-3 tree:
raw388 + parse_fixtures (4 files) + tam02 (2 files) + tam12 (251 files) +
tam13 (26 files) = 388 sources. A fresh reconstruction in
`work\tam16\make_canon.py` matched `baseline_wave3` byte-for-byte (0 differing
files).

## Key findings (cross-checked against helper agent-52's independent audit)

| item | value |
|---|---|
| baseline CE sha256 | `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d` (527872 B, 18671 lines) |
| raw388 CE sha256 | `138680243cb1a96b60ce116cdc4eeb8d2abaf5c90cff8f5e97b32914af451a7e` (528530 B, 18678 lines) |
| raw388 → baseline delta | 4 hunks = tam12's fix for `<StartOutfitChangeFlow>b__2/b__3` lambdas (`onOutfitChange(); onFinish();`); markers 1480 → 1476, hard markers 2 → 0 |
| baseline errors | 422: CS0030 227, CS0019 131, CS0266 21, CS0104 14, CS1061 13, CS0023 8, CS0122 5, CS1510 3 |
| baseline markers | 1476 = `//IL_` 890 + `NoteDecompilerIssue` 410 + `Method not found @` 176; hard markers 0 |
| active NDI calls | 410 = MNF 176 + hard 234 (unmanaged load 181, unknown call target 30, not-implemented instr 9, indirect jump 7, invalid instr 4, indirect call 2, invalid numeric 1) |
| parsed C# methods | 450; clean 252; touched 198 (70 IL-loss+errors, 47 errors-only-without-hard-NDI, 23 hard-NDI-only, 58 MNF/IL-comment-only = 51 Reset + 7) |
| IL dump | 569 methods, 583 note calls: unmanaged 179, MNF 177, warning non-empty-stack 113, warning this-local 57, unknown call 30, indirect jump 9, not-implemented 9, indirect call 4, invalid instr 4, invalid numeric 1 |
| IL vs C# notes | 410 C# vs 583 IL: IL includes 2 unreachable-tail warning notes after `ret` in every Reset body (51×2=102) plus direct-IL-only notes |
| `IEnumerator.Reset` | 51 C# explicit Reset methods carry 2× `Method not found @18032C750` (102 calls); IL confirms every body = 2 live notes + `newobj NotSupportedException` + `throw`; exact clean form `throw new NotSupportedException();` (precedent in 47 raw388 files resolved in baseline) |
| MNF addresses | 15 unique; 13 have ≥1 resolved precedent file in baseline_wave3 (62 calls besides Reset); only `180433BF0` ×3 and `1804333E0` ×2 (CE-only) have no resolved precedent |
| unmanaged-load hex addresses | 44 unique `[1829A...]` addresses in CE (181 calls) — no native `GameAssembly.dll` on the fleet to resolve target fields/types |

Bucket summary in `evidence/commandexecutor_audit.md`; per-method rows in
`evidence/commandexecutor_method_map.tsv`.

## Notes / limitations

- "Hard" = active NDI note whose category is not `Method not found @`; these are
  Cpp2IL losses (register/unmanaged loads, indirect jumps/calls, invalid
  instructions), not Roslyn errors. Zero-error methods can still carry hard
  IL-loss notes.
- `resolved_delta_samples` and `comment_precedents` are **precedents from peers**
  (tam02/09/10/11/12/13), not original source; resolving an address by precedent
  is HYPOTHESIS and must be labelled as such in any override.
- No original game binaries, iOS-port artifacts, tokens, or keys are included.
- No override file is delivered under `Assets/Scripts/Assembly-CSharp/` by
  agent-41; owner/other helpers' candidate overrides must be verified
  independently against the canonical 388-source tree (see
  `taming/tam16/helpers/agent-52/tools/verify_override.py` and
  `taming/tam16/helpers/agent-52/README.md`).
