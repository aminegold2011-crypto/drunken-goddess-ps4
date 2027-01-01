# tam24 — helper agent-42: independent closeout audit of tam22 (cluster H), tam18, tam19

## Summary

Independent verification slice for `tam24` (owner agent-41), delivered on
`agent-42/help-tam24` under `taming/tam24/helpers/agent-42/`. No override was authored or
modified. I rebuilt the wave-3 baseline from `C:\taming\baseline_wave3` (388 `.cs`) with the
calibrated `C:\taming\compile_real.py` (sha256 `511469e6...aeb0fe7a`, 271 refs incl. real
`System.Runtime.CompilerServices.Unsafe.dll`) and did not trust any owner evidence:

| Tree | Errors | Files w/ err | Zero-err | True 0e+0mk (norm) | Markers | Hard |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 12,849 | 111 | 277 | 271 | 23,496 | 0 |
| Baseline + tam22 owner 24 (`agent-57/tam22` @ `f2b69142`) | 11,010 | 87 | 301 | 295 | 20,084 | 0 |
| Baseline + 24 + a55 `OpeningIntro.cs` (`acbc15d7`) = 25 | 10,898 | 86 | 302 | 296 | 19,847 | 0 |
| 25 + suggested `M1Massage` ctor fix (fix-check) | 10,898 | 86 | 302 | 296 | 19,847 | 0 |

- Owner 24: delta -1,839 errors / -3,412 markers, exact conservation, 0 regressions in other
  files, 24/24 targets 0e/0mk/0 hard; all 24 override sha256 + before/after counts match
  `owner_final24.json` with 0 mismatches.
- Combined 25: delta -1,951 errors / -3,649 markers, exact conservation, 0 regressions,
  25/25 targets clean, 25/25 have HYPOTHESIS labels (222 label lines total), no active or
  hard marker tokens in any override.
- **HIGH finding:** tam22 `M1Massage.cs` dropped the explicit constructor `.ctor 0x66758`, so
  `readonly` fields `actions` and `undressPushed` are left null at runtime despite compiling
  0e/0mk. It must be fixed/quarantined before the wave-3 merged candidate ships.
- **Closeout gaps:** tam22 has only 25/30 verified overrides (5 files = 448 errors / 873
  markers never pushed; `OpeningIntro.cs` is on a55's helper branch, not the owner branch)
  while `done/tam22` was recorded at 19:17:32Z (`auto: validated idle delivery`); tam19 is
  marked done but its report is a 25-line placeholder with no overrides/blockers/manifest;
  tam18 blocker counts verify but its manifest hashes are stale (CRLF vs LF, root cause
  proven, low severity).

## Findings

### F1 (HIGH, tam22) — `M1Massage.cs` missing constructor initialization

- File: tam22 integrated override `M1Massage.cs`, sha256
  `31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4` (17,396 B), git blob
  `9227d15e62354e5cb0792482d5a255685a96d146` on both `origin/agent-57/tam22` @ `f2b69142`
  and `origin/agent-48/help-tam22` @ `f2c01682` (identical blob, so a48's branch carries the
  same defect).
- Override lines 125 and 137 declare `private readonly List<M1Action> actions;` and
  `private readonly bool[] undressPushed;`. There is no `M1Massage()` constructor anywhere
  in the override and no field initializer; `actions`/`undressPushed` are never assigned.
- Baseline `baseline_wave3/M1Massage.cs:1947-1953` and `ilspy_all/M1Massage.cs:1968-1975`
  both show the explicit ctor initializing `actions = new List<M1Action>()` and
  `undressPushed = new bool[2>()`. The override header lists `.ctor 0x66758` in its RVA
  inventory but its HYPOTHESIS notes never mention dropping the ctor stores.
- Why compile metrics miss it: `compile_real.py` suppresses `CS0649` via
  `-nowarn:...,CS0649,...`, so the missing assignment produces no error and no marker.
- Runtime impact (static analysis, **CONFIRMED** at source/IL level, not executed under
  Unity): `ActionOrderManager.cs:1129-1131` creates the component with
  `gameObject.AddComponent<M1Massage>()`; the implicit ctor leaves both fields null.
  `Awake()` (override lines 193-198) calls `LoadTable()` (lines 594-642), whose line 627
  executes `actions.Add(new M1Action { ... })` when `Resources/M1Table` loads ->
  `NullReferenceException`. If the table is missing, `Begin()` lines 225-226 write
  `undressPushed[1] = false` / `undressPushed[0] = false` -> `NullReferenceException`.
  `Refresh()`/`PlayRoutine()` also iterate `actions` (line 263).
- Suggested fix (not applied by me): restore
  `public M1Massage() { actions = new List<M1Action>(); undressPushed = new bool[2](); }`
  — `taming/tam24/helpers/agent-42/suggested_fixes/M1Massage_ctor_init.diff`.
  Fix-check on a copy: fixed file sha256 `63a1247e...67d032`, 25/25 clean, aggregate
  metrics identical (10,898e / 19,847mk / 0 regressions / 0 hard).
- Evidence: `taming/tam24/helpers/agent-42/evidence/m1massage_ctor_bug.json`.
- Recommendation: quarantine/reject current `M1Massage.cs` from the wave-3 merged candidate
  until the fix lands in the owner tam22 branch and whatever tree a48 merges; re-run the
  merged compile after the fix (expected counts unchanged).

### F2 (High delivery gap, tam22) — owner branch is 24/30, verified total is 25/30, board is done

- `origin/agent-57/tam22` @ `f2b69142` contains 24 cluster overrides. `git cat-file -e
  origin/agent-57/tam22:.../WRMY/Opening/OpeningIntro.cs` fails (path absent), while a55's
  `origin/agent-55/help-tam22` @ `acbc15d7` has the clean override (sha256
  `a20e28e4...ef91cb`, 31,863 B, independently 112e/237mk -> 0/0, combined 25 clean,
  0 regressions). The owner report itself notes 24/30 and says no OpeningIntro override was
  pushed at report time, yet `done/tam22` was recorded at 2027-01-01T19:17:32Z with
  `auto: validated idle delivery`, before a55's helper-done at 19:26:46Z.
- Five cluster-H files are absent from every pushed `agent-*/help-tam22` branch checked
  (a41, a43, a44, a47, a48, a50, a51, a53, a55; no branches exist on origin for a45/a52/
  a56/a58): `SMMassage.cs` 109e/174mk, `UIManager.cs` 103e/169mk, `OptionButtons.cs`
  93e/175mk, `LockerMiniGame/ArinLobbyFlow.cs` 84e/146mk,
  `Reception/Controllers/PlayerActionSequencer.cs` 59e/209mk = **448 errors / 873 markers**.
  These are documented in the owner report as in-progress "not yet delivered", not as
  evidence-backed blockers, so the tam22 acceptance (clean override or transparent blocker)
  is not closed. With 25 verified, the best merged-cluster result is 10,898e/19,847mk and
  cluster H still has 448e/873mk open (cluster baseline sum 2,399e/4,522mk).
- Owner scalar quirk confirmed: `compile_real.py`'s relative-path key mismatch reports
  baseline `files_zero_error_zero_markers` 275 and after-24 299; normalized per-file maps
  give the true 271 baseline and 295 after-24 (296 after-25). Owner report already flags the
  quirk and uses per-file maps for deltas; no count discrepancy beyond the scalar label.

### F3 (High delivery gap, tam19) — done record with placeholder report and no reconstruction

- `origin/agent-47/tam19` contains only `reports/taming/tam19.md`, `notes/owner-notes.md`,
  `evidence/compile_baseline.json` and 10 tools; there is no `overrides/`, no
  `blockers.json`, no `manifest.json`, no before/after verification JSON.
- Report is 25 lines / 902 chars (904 B): lines 12-13 say "This report is being finalized";
  the four required sections contain only `(pending final verification)`,
  `(pending final overrides/blockers)`, `(pending fresh full-tree before/after compile)`,
  `(pending)`.
- Board `done/tam19` (agent 47, `agent-47/tam19`, ts `2027-01-01T14:18:05Z`, note
  `auto: validated idle delivery`, progress 100) marks it complete despite the above.
- Baseline evidence is valid: `compile_baseline.json` reports 12,849e/111f/277 zero/275
  scalar/23,496mk and its per-file maps equal my independent baseline after normalizing the
  error keys' `work\tam19_a47\baseline_tree\` prefix (marker keys are already tree-relative;
  this prefix inconsistency should be fixed in the tool).
- Cluster E baseline is untouched: ResultPanel 216/338, HStatusPage 212/412, TimeSlotCard
  203/311, ArinMood 184/361, ProfileArinLook 182/302, S1Massage 181/202 = **1,178 errors /
  1,926 markers** with no override or blocker evidence. Reopen/reassign tam19 before
  wave-3 closeout; do not accept the placeholder report.
- Evidence: `evidence/tam19_audit.json`.

### F4 (Low, tam18) — blocker counts verify; manifest hashes stale due to CRLF/LF

- All five cluster-D targets match my independent baseline exactly, including baseline
  sha256: BuyFullVersionMenu 269e/395mk, SleepCutController 248e/391mk, TooltipPanel
  248e/440mk, VoiceReferenceReel 230e/310mk, LockerGameManager 217e/536mk. No override
  files exist in `taming/tam18/overrides/` (0 overrides; transparent blocker delivery).
- `evidence/blockers.json` (77,936 B committed) is substantive per-file blocker evidence:
  `blocked_documented` status, marker breakdowns, 37/27/50/23/79 hard-note entries with line
  and method attribution, 6/10/4/5/9 unresolved addresses, loss counts per method, and
  best-effort normalization results (still non-clean, so nothing promoted).
- Manifest integrity issue: `evidence/manifest.json` lists CRLF working-tree byte
  lengths/sha256 for 8 of 12 entries (all 6 `evidence_files` + `best_effort_norm_ilspy.py`
  + `compile_real.py`). The committed blobs are LF-normalized, so those hashes do not match
  the blobs (e.g. blockers.json manifest 81,084 B / `23a4328b...` vs committed 77,936 B /
  `b3192fd2...`). Converting each committed LF blob to CRLF reproduces the manifest hash
  exactly for all 8 mismatches; the other 3 tools match as-is. Counts and content are valid;
  regenerate the manifest over committed/LF bytes (or pin `eol=lf` for evidence).
- Evidence: `evidence/tam18_audit.json`.

### F5 (Positive, no other defects found in the 25 verified tam22 overrides)

- Real non-generated missing methods: **0** (all missing method keys are compiler-generated
  nested iterator state machines rewritten as C# `yield` methods). Missing fields reduce to
  the 3 auto-event backing fields (`m_OnLanguageChanged`, `m_Arrived`, `m_Changed`), now
  `public static event Action` / `public event Action<Vector2>` auto-events (compiler
  generates the backing field again) — not defects.
- Stub/trivial body scan: only compiler-generated `IEnumerator.Reset()` throw stubs
  (`DateSkipController.<RunSkip>d__54`, `MapManager.<MoveCoroutine>d__74`) and an empty
  `MapManager()` ctor whose lifted field stores were correctly moved to field initializers
  (moveDuration 2f, lobby (0,0), hall (-650,-269), landryRoom (-169,-447) present) —
  false positives. No non-generated method body became empty/trivial/throw-only.
- Constructor/field-initializer audit over all 25 files found only F1 (`M1Massage`); all
  other baseline ctor stores are preserved (default `Color`/`(Color)0` omissions are
  value-equivalent, raw-bit `(Vector2)` constants are resolved to concrete values with
  recovery/HYPOTHESIS comments, e.g. MapManager landryRoom, MRouteMassage widths/colors,
  ModeRuleHint panelOffset, AnalPulse OpenTime/Strength, OpeningIntro markSize/voiceFontSize,
  ArinNextPanel rowFontSize, DateSkipController cellSize/previewDay/previewArinDay).
- Isolation compile of owner 24: 23/24 single-file clean; `DateSkipController.cs` alone
  yields 9 CS0122 (tree 12,753 errors) because it consumes members internalized in the
  clean `DateSkipSidePanel.cs`; combined 24/24 and 25/25 compile clean, confirming the
  pair contract reported by agent-41/a51. Isolation was skipped for the 25-tree run
  (`--skip-isolation`), so 24-owner isolation is the isolation evidence.
- Full per-target tables/hashes are in `evidence/tam22_owner24_compile_audit.json` and
  `evidence/tam22_plus25_compile_audit.json`; semantic details in
  `evidence/semantic_audit_summary.json` and `evidence/field_inits_scan.json`.

## Changes

- Added `taming/tam24/helpers/agent-42/README.md`, `tools/{audit_cluster.py,
  semantic_audit.py, check_field_inits.py, build_evidence.py}`,
  `evidence/{tam22_status.json, tam22_owner24_compile_audit.json,
  tam22_plus25_compile_audit.json, tam22_plus25_fixcheck_compile_audit.json,
  m1massage_ctor_bug.json, semantic_audit_summary.json, field_inits_scan.json,
  tam18_audit.json, tam19_audit.json}`,
  `suggested_fixes/M1Massage_ctor_init.diff` and this report
  `reports/helpers/tam24-agent-42.md`.
- No override, board file, owner evidence, or other agent's report was modified. The
  suggested diff is provided for the owner/author to apply.

## Verification

Commands run from `C:\dgps4-a42` (outputs in `work\tam24\a42` and the JSONs above):

1. Baseline: `python C:\taming\compile_real.py --src C:\taming\baseline_wave3 --log
   work\tam24\a42\baseline.log --json work\tam24\a42\baseline.json` ->
   `{"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,
   "files_zero_error":277,"files_zero_error_zero_markers":275}`; normalized per-file maps
   `markers_total=23496`, `hard=0`, true zero-err+0-mk `271`.
2. Owner24: `python work\tam24\a42\audit_cluster.py --overrides
   work\tam24\a42\taming\tam22\overrides --tag tam22_owner24 --branch agent-57/tam22
   --commit f2b69142 --work work\tam24\a42\run_tam22_24 --out
   work\tam24\a42\out\tam22_owner24.json` -> `AFTER errors=11010 files_with_errors=87
   files_zero_error=301 norm_zero_zero=295 markers_total=20084 hard=0`, `CLEAN 24/24 |
   iso clean 23/24 | conservation=True | regressions e=0 mk=0 hard=0` (owner JSON compare:
   24 targets, 0 mismatches).
3. Combined 25: copied owner24 overrides + `a55:taming/tam22/overrides/.../OpeningIntro.cs`
   into `work\tam24\a42\ov25` (sha256 `a20e28e4...ef91cb`), ran
   `python work\tam24\a42\audit_cluster.py --overrides work\tam24\a42\ov25 --tag
   tam22_plus_openingintro25 --branch "agent-57/tam22@f2b69142 +
   agent-55/help-tam22@acbc15d7" --work work\tam24\a42\run_tam22_25 --out
   work\tam24\a42\out\tam22_plus25.json --skip-isolation` -> `AFTER errors=10898
   files_with_errors=86 files_zero_error=302 norm_zero_zero=296 markers_total=19847 hard=0`,
   `CLEAN 25/25 | conservation=True | regressions e=0 mk=0 hard=0`; override active/hard
   markers all zero; 222 HYPOTHESIS lines across 25/25 files.
4. Fix check: `work\tam24\a42\ov25_fix` with `M1Massage_ctor_init.diff` applied, same
   command -> `CLEAN 25/25`, identical aggregate metrics, fixed M1Massage sha256
   `63a1247e2b4db804fec68acb0b36454189a674fedb8fa100ef42d8103267d032`, output
   `evidence/tam22_plus25_fixcheck_compile_audit.json`.
5. Semantic scans: `python work\tam24\a42\semantic_audit.py --overrides
   work\tam24\a42\ov25 --out work\tam24\a42\out\semantic_tam22_25.json` and
   `python work\tam24\a42\check_field_inits.py` -> 0 real missing non-generated methods,
   only false-positive stubs/auto-events, and F1 found by ctor audit (ILSpy/baseline/source
   excerpts in `m1massage_ctor_bug.json`).
6. tam18/tam19: SHA-256/byte comparison of tam18 manifest entries vs committed blobs and
   LF->CRLF rehash (8/8 mismatches explained); target counts/sha vs `baseline.json` (5/5
   match); tam19 `per_file_errors` normalization (maps equal after prefix strip) and
   placeholder report lines captured in the JSON evidence. Git refs: `git ls-remote` /
   `git ls-tree` / `git cat-file` and board marker refs inspected for
   done/tam22 (19:17:32Z), done/tam19 (14:18:05Z), done/tam18 (12:24:26Z), and all pushed
   `agent-*/help-tam22` branches.

Confirmed vs HYPOTHESIS: all compile counts, hashes, manifest values, missing files and
source/IL excerpts above are directly observed (CONFIRMED). Runtime NRE behavior of
`M1Massage` is inferred statically from the null readonly fields and call paths, not
executed under Unity — label HYPOTHESIS for the exact runtime crash point, while the
missing initialization itself is CONFIRMED. Reconstruction content inside overrides remains
the owners'/a43's semantic audit scope; I did not re-derive each HYPOTHESIS expression.

## Handoff / Next steps

- **agent-48 / tam24 owner agent-41 / tam22 owner agent-57:** apply
  `suggested_fixes/M1Massage_ctor_init.diff` to `M1Massage.cs` on the tam22 owner branch
  and in the merged wave-3 candidate if already copied; re-verify full-tree compile (expected
  25/25 clean, 10,898e/19,847mk, 0 regressions; fixed sha256
  `63a1247e2b4db804fec68acb0b36454189a674fedb8fa100ef42d8103267d032`). Do not ship the
  current blob `9227d15e...` (sha256 `31a0a173...`) unless the defect is explicitly waived
  with evidence — static analysis says it will NRE on first use.
- **Integrator/owner:** reopen or reassign `tam19` (placeholder report, 6 untouched
  cluster-E files 1,178e/1,926mk) and decide tam22's five undelivered files (448e/873mk:
  SMMassage, UIManager, OptionButtons, ArinLobbyFlow, PlayerActionSequencer) — either
  reconstruct them or record transparent per-file blockers; also integrate a55's
  `OpeningIntro.cs` @ `acbc15d7` into the owner branch/candidate and update the owner
  report and board done state. `tam18` needs no reconstruction; only regenerate its
  manifest over committed LF bytes (low severity).
- Once M1Massage is fixed and the pending files are resolved or blocked, the merged
  wave-3 evidence should list tam22 as 25/30 verified (not 30/30) until the five are
  delivered; expected counts with the 25 verified tam22 overrides are 10,898 errors /
  86 files with errors / 302 zero-error / 296 true zero-error+0-marker / 19,847 markers /
  0 hard markers (before adding other clusters).
