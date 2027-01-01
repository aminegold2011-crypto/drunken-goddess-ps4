# tam17 — Taming wave-3 cluster C: clean PNE + OSS overrides, AR/ER IL-loss blockers

Owner: agent-58 (branch `agent-58/tam17`, base main
`613896ee5a30461603faad8fddbde989120844c7`). Date: 2027-01-01.
Helpers: agent-42 (OSS override, `agent-42/help-tam17` @ `f1946e90`),
agent-43 (AR/ER IL-loss audit, `agent-43/help-tam17` @ `12868fa0`), agent-55
(PNE assignment; no candidate branch `agent-55/help-tam17` existed on origin
at integration time — see Findings).

## Summary

Cluster C targets and outcomes on the canonical wave-3 baseline (388 C#
sources, 271 Roslyn refs):

| file | baseline errors | baseline markers | outcome | override errors/markers |
|---|---:|---:|---|---|
| `WRMY/Opening/PlayerNameEntry.cs` (PNE) | 272 | 393 | **clean override delivered** (owner a58) | 0 / 0 |
| `WRMY/Lobby/OpeningStageScript.cs` (OSS) | 302 | 627 | **clean override delivered** (helper a42, independently verified by owner) | 0 / 0 |
| `ArinRequest.cs` (AR) | 387 | 873 | **BLOCKED** — native IL loss, no override shipped | — |
| `Reception/Controllers/ExpressionResolver.cs` (ER) | 288 | 543 | **BLOCKED** — native IL loss, no override shipped | — |

Full-tree Roslyn compile of the baseline with both accepted overrides:

| tree | errors | files with errors | zero-error files | marker-free files | zero-error + 0-marker (strict) | markers |
|---|---:|---:|---:|---:|---:|---:|
| baseline wave-3 | 12,849 | 111 | 277 | 275 | 271 | 23,496 |
| PNE only | 12,577 | 110 | 278 | 276 | 272 | 23,103 |
| OSS only | 12,547 | 110 | 278 | 276 | 272 | 22,869 |
| **both (final)** | **12,275** | **109** | **279** | **277** | **273** | **22,476** |

Deltas: **-574 errors, -1,020 markers**, files with errors 111→109,
zero-error files 277→279, strict 271→273. Per-file delta conservation holds
exactly (-302/-627 for OSS, -272/-393 for PNE; sum equals tree delta for both
metrics); **0 error regressions and 0 marker regressions** in the other 386
files. Both delivered override files compile with 0 diagnostics (no errors,
no warnings) and contain 0 active markers (`//IL_`, `NoteDecompilerIssue`,
`Method not found @`).

## Findings

### Recovered IL is Cpp2IL pseudo-IL with genuine native loss

`Assembly-CSharp.dll` (3,726,848 B, sha256
`7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`) was
dumped with `ilspycmd 11.3.0.10298 -il -t <type>`. Missing operations are
replaced by `ldstr "Unmanaged memory load: [addr]"` /
`"Method not found @addr"` / `"Not implemented instruction: ..."` followed by
`call Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)`, and several
locals/fields (`ldloc 168` Vector2, `ldloca 17/18` colors, lost int sizes)
are never assigned. Marker deletion therefore cannot repair anything; every
reconstruction must come from surviving IL and label every inferred constant
or call target `// HYPOTHESIS:` with the IL evidence.

### PNE (`WRMY/Opening/PlayerNameEntry.cs`) — clean override, 14 hypothesis sites

- Reconstructed from `PlayerNameEntry.il.txt` (6,002 lines, sha256
  `e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da`) and a
  full read of baseline raw388. Delivered override: 21,112 B, 524 lines,
  sha256 `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50`,
  0 compiler diagnostics, 0 markers, 15 comment lines mentioning HYPOTHESIS
  (12 inline `// HYPOTHESIS:` markers + header convention note + 2 prose
  notes).
- Recovered directly from IL: class/closure/iterator shape; `MaxLengthByLanguage
  = {7,12,5,6,6}` (`InitializeArray` blob); `MaxLengthFor`, `Needed`, `Current`,
  `Clean` whitespace collapse, `Problem`, `Run` iterator states and
  `Destroy(root.gameObject)`; UI build order and all `ui.name.*` string keys;
  `TextAnchor.MiddleCenter`, overflow modes, `raycastTarget=false`,
  `lineSpacing=1.3f`; `InputField` field wiring (`characterLimit`, single-line,
  `customCaretColor=true`); closures `b__2` (Return/KeypadEnter → `Submit`),
  `b__3` (hide check, reactivate input), `b__4` (store `pending` into
  `DataManager.instance.nowPlayer.playerName`, `done=true`); `Refresh("")`
  and `Submit` semantics; `Allowed` non-ASCII ranges (Hangul
  `U+AC00..U+D7A3`, Kana `U+3041..U+3096`/`U+30A1..U+30FA`/`U+30FC`, Han
  `U+4E00..U+9FFF`, `U+3005`).
- HYPOTHESIS-labelled losses (full ledger in
  `taming/tam17/evidence/HYPOTHESIS_ledger_PNE.md`): static palette and text
  colors (lost `Unmanaged memory load` slots `181F45340/020/380/370/360/3B0/350`),
  font sizes and layout `Vector2`s (uninitialized `ldloc 168`; surviving float
  literals 0/190/92/24/40/-64/-118/-220 and `-2` used to anchor the layout),
  `Outline.effectDistance=(2,-2)`, `ColorBlock.defaultColorBlock` and button
  face/label visuals, `Refresh` color target `ok.image.color` (getter call lost:
  `Method not found @18032B9E0`; `Il2CppClass<Image>` and Image null check
  survive), `Submit` error-format argument boxing (`unknown call target
  il2cpp_value_box`, family `18032B9C0`; only `maxLength` in scope),
  `Clean` return `sb.ToString()`, `Allowed` ASCII letter bit test (`bt rcx,rax`
  not implemented; explicit `A-Z`/`a-z` chosen), null-guard spelling in
  `NewRect`, iterator wait-loop spelling, and the third `InputField` listener.
- Third listener: recovered IL builds a plain `UnityAction` from parameterless
  `g__Submit|1()` and adds it after `onValueChanged`/`onEndEdit` to a field
  Cpp2IL mis-resolved as `InputField::m_Keyboard` (typed `TouchScreenKeyboard`).
  `refs2` `UnityEngine.UI.dll` InputField exposes only `onSubmit`
  (`SubmitEvent : UnityEvent<string>`), `onEndEdit`, `onValueChanged`; the
  override registers `onSubmit.AddListener(delegate { Submit(); })` and marks
  the event identity HYPOTHESIS.
- Failure encountered and fixed: the first draft failed `compile_real.py` on
  `InputField::m_Keyboard` / listener conversion; switching to `onSubmit` and
  local functions gave a 0-diagnostic file (only a pre-existing CS2023 rsp
  warning from the harness response file).

### OSS (`WRMY/Lobby/OpeningStageScript.cs`) — helper a42, independently verified

- Helper a42 delivered a clean reconstruction on `agent-42/help-tam17` @
  `f1946e90e974ec73818bf21f95a3392d04bdd31e`; owner copied the file
  unchanged into `taming/tam17/overrides/...`: 76,762 B, 3,096 lines, sha256
  `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71`,
  0 markers, 35 `// HYPOTHESIS:` lines. Helper report copied to
  `taming/tam17/evidence/oss_agent-42-report.md`.
- Owner verification: swapped alone into a fresh baseline copy → 12,547 errors
  (-302), 22,869 markers (-627), files with errors 111→110, zero-error
  277→278, normalized strict 271→272, only `OpeningStageScript.cs` changed,
  0 regressions, 0 diagnostics mentioning the file.

### AR and ER — BLOCKED (documented IL-loss blockers)

- Helper a43 delivered an independent per-method audit on
  `agent-43/help-tam17` @ `12868fa0acf26b4e077cca1c6e68e365765eb3fa`, copied
  intact to `taming/tam17/evidence/blockers/agent-43/` (JSON, CSVs, tools,
  `blockers.md`, helper report).
- **Owner independent verification** (`evidence/blockers/agent-43/owner_verification.json`,
  all checks pass; summary in `evidence/blockers/owner_verification.md`):
  - Recovered DLL sha256 matches. Baseline AR `ArinRequest.cs` =
    224,111 B sha256 `1f58c3e76ca3ac2f130774bb41a388539e4ee635d0050dc105ef7dce852b4bb4`,
    387 errors / 873 markers (`//IL_` 486 + NDI 271 + MNF 116); baseline ER
    `Reception/Controllers/ExpressionResolver.cs` = 118,755 B sha256
    `3f6e91ed24bf85b9f41f016461a78ce8ecefe35b2ee3e2ebb786337bf0e75d3c`,
    288 errors / 543 markers (382 + 159 + 2). Both byte-identical to raw388.
  - Owner's own IL dumps are byte-identical to a43's audited dumps:
    `ArinRequest.il.txt` 744,547 B, 25,400 lines, sha256
    `ca0eed7e23c216d9ffa4eccea7bfeb985793facc57bb73a44dbf78bbb293e8d9`;
    `ExpressionResolver.il.txt` 227,425 B, 9,469 lines, sha256
    `4021b1e1763b34511b44fad78e36172767c46548b05e82228727ad5f1b71f4e8`.
  - Independent IL note scan reproduces a43 exactly. AR: 229 methods, 64 with
    notes, 327 note calls — 133 unmanaged memory loads, 116 MNF, 9 indirect
    calls, 8 unknown call targets (`il2cpp_value_box`), 2 not-implemented
    instructions (`psrldq xmm6,8`), 1 indirect jump, 39 non-empty-stack
    warnings, 19 "`this` local not found" warnings, 16 distinct MNF
    addresses. ER: 43 methods, 31 with notes, 166 note calls — 149 unmanaged
    memory loads, 5 not-implemented (`imul edi` ×2, `imul ecx`, `sbb eax,eax`
    ×2), 3 indirect jumps, 2 MNF (`180552BE0`), 7 non-empty-stack warnings.
  - Per-method verdict breakdown matches a43 JSON and CSVs (229 / 43 rows,
    note-call sums 327 / 166). AR `verdict_detail`: 38
    `il_loss_blocked`, 19 `trivial_reset_boilerplate_recoverable_with_HYPOTHESIS`
    (66-byte `IEnumerator.Reset` wrappers with MNF `18032C750`), 5
    `mnf_only_recoverable_with_HYPOTHESIS`, 2
    `warnings_only_untrusted_stack`, 165 `no_notes`. ER: 29
    `il_loss_blocked`, 2 `mnf_only_recoverable_with_HYPOTHESIS`, 12
    `no_notes`.
  - No AR/ER override exists under `taming/tam17/overrides/` (checked
    programmatically). Reconstructing the 38 + 29 IL-loss-blocked methods
    from context alone would be invented gameplay logic and is not shipped.
- a43's diagnostic variants confirm markers cannot simply be stripped:
  `strip_raw` removes markers but leaves AR 387 / ER 288 errors; normalized
  ILSpy11 makes AR worse (494 errors / 387 markers); raw ILSpy11 only
  "passes" 11 CS1525 syntax errors that suppress semantic analysis tree-wide
  (13,194 tree errors when exercised).
- **Harness metric quirk (non-material):** a43's `baseline_compile.json` was
  generated with a cwd-relative prefix (`baseline_src\...`) on
  `per_file_errors` keys, so `compile_real.py`'s strict count misses
  per-file matches and prints 275 instead of canonical 271 (275 marker-free
  files minus 4 marker-free files that still have unrelated errors:
  `ActionOrderManager.cs` 15, `CharacterInteractionMenu.cs` 11,
  `PoseChangeTalk.cs` 15, `WRMY/Lobby/LobbyEasterEggs.cs` 1). Totals (12,849
  errors / 111 files / 23,496 markers) and all AR/ER counts and verdicts are
  unaffected; `owner_verification.json` records the normalized check. The
  same harness quirk is why the compile JSONs for the one-file swapped trees
  (`pne_only_compile.json`, `oss_only_compile.json`) store a raw strict value
  of 276; their normalized comparison (`pne_only_vs_baseline.json`,
  `oss_only_vs_baseline.json`) gives 272. `baseline_compile.json` and
  `final_compile.json` have canonical keys (271 and 273).
- Helper a55: assigned independent PNE reconstruction at 14:47Z; only claim
  refs (`origin/helpers/tam17/agent-55`) existed, no `agent-55/help-tam17`
  candidate branch was ever pushed by delivery time. Owner proceeded with the
  PNE override and left the task unblocked; if a55 later pushes a candidate it
  can be compared against the delivered PNE hash.

## Changes

All changes are on `agent-58/tam17` (no main push, no edits to board/bin/other
agents' files; helper deliverables copied intact with credit):

- `taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/PlayerNameEntry.cs`
  — clean full-file PNE override (new, sha256 `b500a63d...`).
- `taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
  — clean full-file OSS override by agent-42 (new, sha256 `930a4bfd...`).
- `taming/tam17/evidence/`:
  - `baseline_compile.json`, `pne_only_compile.json`, `oss_only_compile.json`,
    `final_compile.json` and `*_vs_baseline.json` comparison JSONs;
  - `verification_method.md` (tool versions, commands, tables, strict-count
    clarification, marker definition), `HYPOTHESIS_ledger_PNE.md` (per-site
    recovered-vs-hypothesis ledger), `oss_agent-42-report.md`;
  - `blockers/owner_verification.md` + `blockers/agent-43/` (a43 audit JSON,
    CSVs, tools, `blockers.md`, helper report, and owner
    `owner_verification.json`);
  - `tools/` (`compare_compile.py`, `il_notes_scan.py`, `verify_a43.py`,
    `make_manifest.py`) and `manifest.json` (sha256/size manifest of all
    delivered override and evidence files, schema `tam17-owner-manifest/1`).
- `reports/taming/tam17.md` — this report.
- Progress note updated at `.agent/progress/tam17.md` (outside repo).

No original game binaries/media, no `.gz/.zip/.tar/.exe/.dll/.pdb`, no
tokens/keys were committed; total delivered evidence/overrides ≈0.95 MB.

## Verification

- Toolchain: Python 3.12.10; `dotnet` host 11.0.101; Roslyn `csc.dll` from
  SDK 10.0.405; `C:\taming\tools\compile_real.py` (388 sources, 271 refs,
  `-langversion:latest -unsafe+ -deterministic+ -debug- -optimize-`);
  `ilspycmd 11.3.0.10298`; baseline tree `C:\taming\baseline_wave3` (target
  files byte-identical to `C:\taming\raw388`).
- Commands (full text in `evidence/verification_method.md`):
  - `python -X utf8 C:\taming\tools\compile_real.py --src <tree> --json <json> --log <log>`
    for baseline (`baseline_compile.json`), PNE-only (`verify_pne`),
    OSS-only (`verify_oss`), and the combined tree (`verify_final`,
    launched with cwd `C:\taming` so diagnostic keys are canonical).
  - `python -X utf8 scripts\compare_compile.py --baseline out\baseline_wave3.json --variant out\final_compile.json --label final_combined --json-out out\compare_final.json`.
- Final compile: `rc=1` only because 109 untouched files still have unrelated
  wave-3 errors; 12,275 errors, 109 files with errors, 279 zero-error, 273
  strict, 22,476 markers. `final_compile.log` (2.28 MB) contains zero lines
  mentioning `PlayerNameEntry` or `OpeningStageScript`.
- Comparison (`final_vs_baseline.json`): `changed_files` = exactly the two
  overrides; `conservation.matches_total_delta_errors=true`,
  `matches_total_delta_markers=true`; `regressions_errors=[]`,
  `regressions_markers=[]`; `unmapped_error_keys` empty for both baseline and
  variant; marker-free-with-errors set unchanged (the same 4 files listed
  above). PNE-only and OSS-only comparisons: same properties with one changed
  file each.
- HYPOTHESIS/markers checks on delivered overrides: PNE 0 `//IL_`, 0
  `NoteDecompilerIssue`, 0 `Method not found @`, 0 compiler diagnostics,
  12 inline `// HYPOTHESIS:` markers; OSS 0 markers, 35 `// HYPOTHESIS:`
  lines, 0 compiler diagnostics.
- a43 verification: `python -X utf8 scripts\verify_a43.py` →
  `all_checks_pass: True` (all 13 per-target checks for both AR and ER, DLL
  sha256 match, canonical totals match, normalized AR 387 / ER 288, no AR/ER
  override files under `taming/tam17`).
- Manifest regenerated after all edits; `evidence/manifest.json` lists 39
  files totaling 951,149 B of evidence (plus the two overrides; all text files
  stored LF-normalized and manifest hashes verified against the staged git
  blobs). Checked no
  file under `taming/tam17` has a forbidden extension and no unchecked
  markdown checkbox exists in evidence markdown.

## Handoff / Next steps

- Merge `agent-58/tam17` from the integrator side: copy
  `taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/PlayerNameEntry.cs`
  and `.../WRMY/Lobby/OpeningStageScript.cs` into the Taming Unity tree /
  wave-3 merge branch; both replace their baseline raw388 files exactly.
- AR (`ArinRequest.cs`, 387e/873mk) and ER (`ExpressionResolver.cs`,
  288e/543mk) remain BLOCKED and must keep their baseline status until the
  original native metadata/IL (or another artifact carrying the lost
  operations) is available for the methods marked `il_loss_blocked` in
  `evidence/blockers/agent-43/{ArinRequest,ExpressionResolver}.methods.csv`
  (38 AR + 29 ER methods). Do not marker-strip or ship context-invented
  gameplay code for them.
- If agent-55 later pushes an independent PNE candidate on
  `agent-55/help-tam17`, compare it against delivered PNE sha256 `b500a63d...`
  and the IL ledger; any cleaner/more faithful method-level evidence can
  replace the corresponding HYPOTHESIS sites in a follow-up.
- Reuse `evidence/tools/compare_compile.py` for any future wave compile
  comparisons: run `compile_real.py` from a cwd that is not an ancestor of
  `--src` (or normalize keys) to avoid the `baseline_src\` prefix strict-count
  quirk.
