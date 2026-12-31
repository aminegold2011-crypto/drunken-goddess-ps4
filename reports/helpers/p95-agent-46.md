# p95-agent-46 — p88 UI/screenshot-parity evidence audit (helper)

## Summary

Independent helper audit of the p88 UI/screenshot-parity slice inside p95 candidate
`origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b` (p95 owner
agent-2/agent-4; p88 owner agent-33), requested for the p95 final release-gate
rerun and truthful signoff refresh.

Verdict of this slice audit: **p88 evidence is genuine, fresh as a merged slice,
and truthfully reported; p95 must remain BLOCKED.** The committed p88 evidence
reproduces the reported counts and the p88 report (`reports/tasks/p88.md`)
documents all four UI blockers without claiming parity. Four concrete gaps must
be handled by the p95 owner before any signoff text is refreshed:

1. **Committed p88 evidence is stale relative to the candidate tree** after the
   p90 merge: `src/ui/demo/real_flow_demo.cpp` no longer emits the
   `placeholders` stat (stdout or sidecar JSON), so the 19 `port_frames`
   summaries in `analysis/ui/runtime/p88_parity.json` (each carrying
   `json_sha256` of the raw sidecar file and `stats.placeholders: 0`) cannot be
   reproduced byte-identically from a candidate-built demo. The real-flow
   rendering path itself only gained a comment edit in
   `src/ui/real/real_screen_renderer.cpp` in that merge; rendered pixels may be
   unchanged, but no re-render was possible here (no `dgpack`/font-page cache
   on this VM). Evidence is still pinned to the p88-tree demo
   `dg_ui_real_flow_demo.exe` sha256
   `f949d6c95d5f22fed85b1df6da763616ca15ee40f5651ce80964362361fa45d4`.
2. **Committed release-gate parity evidence is the old p85 snapshot.** On the
   candidate, `analysis/release_gate/final/components.json` still records
   `parity_original` as BLOCKED with the text "0 original golden traces / 0
   real original-vs-port screenshot pairs; only synthetic fixtures pass"
   (generated 2026-12-30T13:55Z on base `b4cdd43`), which predates p88/p89/p90.
   That statement is now factually wrong (66 real original screenshots, 57
   compared pairs, 3 original golden traces in the parity manifest), even
   though parity itself is still NOT MET (0/57 full-frame PASS;
   `p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`).
3. **The p95 baseline rerun was executed on the wrong tree.**
   `analysis/release_gate/p95_agent4/baseline/p95_rerun_summary.json` records
   `tree_before.head = f32138b4f01e1ce838db38ff289ba395c95d1103` ("p85: final
   release verdict"), 229 commits behind candidate `a900566a`; the summary
   contains zero mentions of `p88`, and blocker rows B03/B04/B15 claim
   `tools/parity/goldens.py=False`, `tests/parity/test_parity.py=False` and
   "p14 tool not merged" — all present/merged on the candidate. It must be
   rerun against the candidate/final tree.
4. **The p95 refresh tool ignores p88 evidence.**
   `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` `step_parity`
   only reads `tools/parity/run_parity.py`, `tools/parity/goldens/manifest.json`
   and `analysis/parity/*.json`; it never ingests
   `analysis/ui/runtime/p88_parity.json` or `p88_capture_harness.json`.
   Release docs (`README.md`, `docs/RELEASE_NOTES.md`,
   `docs/project_status.md`, `docs/ps4/real_port_plan.md`) still assert
   "0 original golden traces / 0 real original-vs-port screenshot pairs" and
   list p88 at 0%, and none of the four p88 blockers is propagated to
   release-level gap docs.

## Findings

### 1. p88 slice freshness and hashes

- `origin/agent-33/p88` head is
  `b9c4a2427139fa1deb8a254f97e8cb8e217a3a86`; `git merge-base --is-ancestor
  origin/agent-33/p88 HEAD` returns 0; `git rev-list --count
  origin/agent-33/p88 --not HEAD` = 0; `git diff --name-only b9c4a242..HEAD`
  over all p88 evidence/tool/test/report/doc files returns 0 files, and
  `git log b9c4a242..HEAD` over those files is empty. The p88 slice landed
  unchanged in the candidate (p88 merged into p95 at `a87c2015`; evidence
  refresh `cca61ae7`; parity harness `a759a2be`).
- Committed p88 artifacts on the candidate (sizes and SHA-256 re-verified):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/ui/runtime/p88_parity.json` | 571117 | `9ad5c993273db9b525a8222a8e83d445d64f4a7cd7af13e99a9309f65b7c543e` |
| `analysis/ui/runtime/p88_capture_harness.json` | 35666 | `68d8044a3babb07064c61fb7420700d648216d7567656c1340b1f45d69e8b38f` |
| `analysis/ui/runtime/p88_shot_mapping.json` | 37448 | `b3ff1b05278313bef94f14f29c7513e60c85d322106e8f2370640508eb20ed16` |
| `analysis/ui/runtime/p88_agent56_runtime_content.json` | 24329 | `d00b4161d020bb95d03d250d77c298b060c1cabb3c467c55c23f0a33ca4b2c99` |
| `reports/tasks/p88.md` | 17376 | `0915112e9e984ee634ac2fab59c33d3086e8a20209e076bdd9749aa465528afe` |
| `docs/parity/screenshot_diff.md` | 43845 | `1ae38d664b06cc4f5aed805847ba9d01e542440c1bb0fc0675129b4e39a374c0` |

- `p88_capture_harness.json`: `ok=true`, `errors=[]`, `failures=[]`, 28
  scenarios x 3 clears (default `0x101018FF`, black `0x000000FF`, white
  `0xFFFFFFFF`) = 84 frames, backend `quad`, viewport 960x540. Originals:
  3 reference sets, 66 shots, 31,645,947 PNG bytes, 66/66 manifest-sha
  matches, mapping 66 entries / 57 mapped / 9 `no_port_scenario`. Decoded
  p49 originals materialize 34 files / 16,278,951 bytes. Demo pinned:
  `dg_ui_real_flow_demo.exe` 923648 B sha256
  `f949d6c95d5f22fed85b1df6da763616ca15ee40f5651ce80964362361fa45d4`;
  shipping exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  bindings sha256 `33400a83...`.
- `p88_parity.json` independently re-parsed: 66 entries = 57 compared +
  9 `no_port_scenario`; mapping classes 24 `aligned` + 4
  `aligned_state_variant` + 29 `partial_layer` + 9 `no_port_scenario`;
  full-frame verdicts 0 PASS / 57 FAIL / 9 None; UI-only verdicts 4
  `UI_NEAR_MATCH` (`p49_boot_05_title`, `p49_late_03_probe_title2`,
  `p02_006_video_05`, `p02_139_title_after_save_b`) / 53 `UI_RESIDUAL` /
  9 None; matte `three_clear_matte` = 57; manifest-sha checks 66/66 matched
  (p02 32, p49_boot_title 13, p49_late_flow 21); sidecar checks 19/19
  referenced/with-sidecar/FNV matched; mean opaque MAE 53.986478 (range
  2.652582-133.977235); alpha-spread > 2 px on 5 entries
  (`p49_boot_08_settings_language`=5, `p49_late_85_settings_language_b`=5,
  `p02_012_settings_language`=5, `p49_late_79_post_d1`=1,
  `p02_127_ingame_pause4`=1). Title `p49_boot_05_title` full-frame: SSIM
  0.825638, MAE 16.232815, PSNR 17.125538, changed fraction 0.378038,
  5634 failing tiles. All summary lists recomputed and consistent.

### 2. Tests and CLI verification re-run on candidate

Executed in detached worktree `C:\dgps4-a46\work\a46_cand` at `a900566a`:

- `python tests/ui/test_p88_capture_harness.py` -> `Ran 37 tests in 0.824s /
  OK`, rc 0.
- `python tests/ui/test_p88_parity.py` -> `Ran 38 tests in 0.175s / OK
  (skipped=1)`, rc 0. The single skip is
  `ValidationTests.test_real_mapping_validates_when_cache_present` ("decoded
  p49 originals cache not present on this machine"); the p88 report's "38 OK"
  is consistent with a cache-present run (agent-42 reported 38+37 OK on its
  VM), but the skip-free claim is only reproducible when the cache exists.
- `python tools/ui/p88_capture_harness.py verify` -> `verify: 3 reference
  sets, 66 shots, 31645947 bytes, mapping 66 entries (57 mapped, 9
  no_port_scenario), 0 errors`, rc 0.
- `python tools/ui/p88_parity.py validate --originals-dir <temp>` after
  `python tools/ui/p88_capture_harness.py prepare --originals-dir <temp>
  --force` -> `prepare: 66 shots verified (31645947 PNG bytes); ...;
  validate_mapping entries=66 errors=0 warnings=0`, then `validate: 66
  entries, 57 with port scenario, 9 no_port_scenario, 0 errors 0 warnings`,
  both rc 0. Without the materialized p49 originals directory (no
  `C:\dgps4-cache` on this VM) `validate` correctly fails with 2 errors for
  the missing out-of-repo original dirs `p49_boot_title`/`p49_late_flow`; not
  a repo defect.
- Rendering all 84 frames / regenerating evidence was not possible on this
  VM (no converted `dgpack` bundle or font-atlas pages cache; both are
  out-of-repo). This audit therefore verifies committed evidence integrity and
  code-state staleness, not fresh frame pixels.

### 3. Four blockers — truthfully documented and independently corroborated

`reports/tasks/p88.md` Handoff documents all four blockers explicitly and
states "0/57 full-frame PASS" / "no synthetic frame or placeholder is claimed
as original parity":

1. **U+00D7 glyph atlas gap.** `analysis/fonts/font_atlas_manifest.json` has
   15 faces; codepoint 215 (U+00D7 multiplication sign) exists with glyph
   records only in `promptfont` sizes 112 and 120 (`glyphs[149]`), absent from
   all main/heading faces (`oswald_medium` only has kerning pairs referencing
   215; `mi_sans_demibold` none). `p88_capture_harness.json` render scenarios
   report `text_missing_glyphs=1` for `settings_basic` and
   `settings_confirm` (the replacement glyph path, not a silent fallback).
2. **`WB_Setting` centre-panel overlay not rendered.** Candidate
   `analysis/ui/layouts/widgets/Bacchus/Art/UI/Setting/WB_Setting.json` root
   widget tree contains `Root/PanelOverlay` (Overlay) with `BackgroundImage`
   and `WB_Common_Frame` children (plus `DialogueBox_sub` texture ref); the
   port output lacks that overlay. Settings entries are all `UI_RESIDUAL`
   (`settings_basic` opaque MAE 26.73/26.65/26.62/26.70; `settings_sound`
   21.25/21.58; `settings_language` 21.64/21.97/21.66 across mapped shots).
3. **Disabled Continue label styling.** `WB_Title.json` carries UMG
   `DisabledForeground` `#C0C0C0` (0.5271 linear, 33 occurrences) and
   `docs/ui/p18_agent12_title_state.md` documents the explicit disabled
   foreground/brush tints; the original screenshot
   `analysis/rev/captures/shots/006_video_05.png` (960x540 RGB) sampled over
   the reported label box x457-501/y350-359 contains pink text pixels
   (~RGB (139,22,65)/(139,23,66)) over background (~(47,43,48)) and no neutral
   gray, matching the report's "original dimmed pink vs port C0C0C0" residual.
4. **Title version `DEMO` vs `Ver.1.0.2`.** `src/ui/screens/ui_bindings.cpp`
   line 234 binds title `version` to `SYS_VERSION_DEMO_000`
   (`widget:Root/Version.Text`, comment "demo build localized version
   string"). `analysis/gameplay/extracted/text/DA_LocalizeTextData_System.json`
   maps `SYS_VERSION_DEMO_000` -> `DEMO` (en/ja) and `SYS_VERSION_000` ->
   `Ver.1.0.2` (en/ja). The report correctly flags the mismatch with the
   original title showing `Ver.1.0.2`.
5. **Stale downstream goldens (also reported).**
   `analysis/ui/runtime/p18_agent36_flow_golden.json` contains the pre-fix
   title hash `0xCBEC7AA0624A2798` 5 times and `text_missing_glyphs` 47 times;
   `analysis/ui/runtime/p18_agent29_parity.json` contains
   `0xCBEC7AA0624A2798` 2 times and `text_missing_glyphs` 13 times; neither
   contains the post-fix hash `0x27E00E9446DA95E8` pinned by
   `src/ui/tests/test_ui_p18_agent12_title_state.cpp:618` (line 595 notes
   `0xCBEC7AA0624A2798` as the old baseline). p88 correctly lists these as
   stale downstream artifacts.

### 4. Staleness of candidate evidence vs candidate tree

- **p88 evidence vs p90 sidecar schema.** `git diff b9c4a242..HEAD --
  src/ui/demo/real_flow_demo.cpp` removes `placeholder_quads` from
  `add_stats`, removes `"placeholders": %u` from `print_stats_fields` JSON
  and from the stdout `resources ...` line. `tools/ui/p88_parity.py`
  `summarize_port_capture` copies only `P18.CAPTURE_STATS_KEYS` (which
  includes `placeholders`, per `tools/ui/p18_agent29_parity.py:291`) and
  records `json_sha256` of the raw sidecar JSON. In the committed
  `p88_parity.json`: 19 `port_frames` summaries contain `stats.placeholders:
  0`, each with a `json_sha256`, and 57 entries carry
  `port.sidecar_json_sha256`. On the candidate tree, a rebuilt demo emits no
  `placeholders` key and therefore different sidecar JSON bytes/hashes;
  `p88_parity.py check` against committed evidence would mismatch unless
  evidence is regenerated (or the demo field/capture schema reconciled).
  `real_screen_renderer.cpp` changed only one comment line; other p90 edits
  (`font_stack.cpp`, `glyph_atlas.cpp`, `ui_screen_renderer.cpp`) are outside
  the `RealScreenRenderer`/`FontAtlasRuntime` path used by `real_flow_demo`,
  so frame pixels are plausibly unchanged — but that is unverified here.
- **Release-gate parity component stale.** `analysis/release_gate/final/components.json`
  (`parity_original`, BLOCKED) cites `parity_placeholder_evidence.json`
  (sha256 `026cd13a...`, generated 2026-12-30T13:55Z on base main `b4cdd43`)
  with "Original goldens processed = 0 (original:0 synthetic:6); p14 not
  merged into candidate tree; ... p52 screenshot comparator has synthetic
  fixtures only (no real original-vs-port frame pairs)". Candidate now has
  `tools/parity/run_parity.py`, `tools/parity/goldens/manifest.json` (9
  entries: 3 `original`, 6 `synthetic`; originals
  `tools/parity/goldens/originals/p02/p02.full_flow.jsonl`,
  `p49/p49.boot_title.jsonl`, `p49/p49.late_flow.jsonl`),
  `tests/parity/test_parity.py` present, `analysis/parity/p89_*.json`
  (`p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`), and the p88
  corpus above. Parity remains NOT MET, but the "0 pairs" wording is stale.
- **p95 baseline tree stale.** `analysis/release_gate/p95_agent4/baseline/p95_rerun_summary.json`
  (generated 2026-12-30T16:20:39Z, `repo_root`
  `C:\dgps4-a4\wt-p95-p85`) ran at `tree_before.head =
  f32138b4f01e1ce838db38ff289ba395c95d1103` ("p85: final release verdict"),
  an ancestor 229 commits behind candidate; overall status BLOCKED, gate rc 2,
  15 blockers, `p88` absent from the summary. Its closure rows B03, B04, B15
  are all REMAINING with checks `original_goldens_positive=fail`,
  `tools_parity_present=fail` (`tools/parity/goldens.py=False`,
  `tests/parity/test_parity.py=False`) — both files exist on candidate. The
  tool's evidence corpus is only `analysis/release_gate/final/` files
  (`audit_evidence_bundle`), so it will not see p88 evidence unless the
  refreshed bundle or the refresh tool cites it.
- **p95 refresh tool parity step.** `p95_refresh_final_evidence_agent4.py`
  `step_parity` (line 640) reads only `tools/parity/run_parity.py`,
  `tools/parity/goldens/manifest.json`, runs `tools/parity/run_parity.py gate
  --require-original`, and scans `analysis/parity/*.json` for reports with
  `diffs_exact`/`diffs_runtime` + originals/port fields (it would find
  `analysis/parity/p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`,
  `ok=false`). It has no p88 ingestion.
- **Release docs.** `README.md:42`, `docs/RELEASE_NOTES.md:46-47,210,320`,
  `docs/project_status.md:227,256,367-368`,
  `docs/ps4/real_port_plan.md:331-341`, `reports/tasks/p94.md:16,91` still say
  "0 original goldens / 0 real pairs"; `docs/ps4/real_port_plan.md:332` still
  cites the older 15-shot p02 parity (0/15 full-frame, 2/15 UI_NEAR_MATCH) and
  p88 at 0%. They keep the correct NOT MET verdict, so no false PASS claim,
  but the numbers and blocker detail are stale relative to p88/p89 and the
  four p88 blockers are absent from `docs/RELEASE_GAPS.md` and
  `docs/ps4/release_gaps_wave5_reconciliation.md`.
- `docs/release_signoff.md` does not mention p88; its status block is the
  earlier snapshot (p85 tree / main before wave-5 integration). No p88 false
  parity claim was found in any audited doc or report.

## Changes

- Added only this helper report:
  `reports/helpers/p95-agent-46.md` (branch `agent-46/help-p95`).
- No product code, evidence JSON, tests, board files, or docs were modified.
  Audit helper scripts `work/a46_audit/probe_atlas.py` and
  `work/a46_audit/probe_png.py` stay outside the repo.
- Temporary decoded originals from `p88_capture_harness.py prepare` were
  written only to `C:\Users\RDP\AppData\Local\Temp\opencode\p88_a46\originals`.

## Verification

Run from candidate worktree `C:\dgps4-a46\work\a46_cand` at HEAD
`a900566a502579624460917ada274978ec62195b`:

```text
python tests/ui/test_p88_capture_harness.py
  -> Ran 37 tests in 0.824s / OK  (rc 0)
python tests/ui/test_p88_parity.py -v
  -> Ran 38 tests in 0.175s / OK (skipped=1)
     skipped: test_real_mapping_validates_when_cache_present
     ('decoded p49 originals cache not present on this machine')
python tools/ui/p88_capture_harness.py verify
  -> verify: 3 reference sets, 66 shots, 31645947 bytes, mapping 66 entries
     (57 mapped, 9 no_port_scenario), 0 errors  (rc 0)
python tools/ui/p88_capture_harness.py prepare --originals-dir <temp> --force
  -> prepare: 66 shots verified (31645947 PNG bytes); decoded into <temp>;
     validate_mapping entries=66 errors=0 warnings=0  (rc 0)
python tools/ui/p88_parity.py validate --originals-dir <temp>
  -> validate: 66 entries, 57 with port scenario, 9 no_port_scenario,
     0 errors, 0 warnings  (rc 0)
git merge-base --is-ancestor origin/agent-33/p88 HEAD -> rc 0
git rev-list --count origin/agent-33/p88 --not HEAD -> 0
git diff --name-only b9c4a242..HEAD -- <p88 files> -> 0 files
```

Additional checks: SHA-256/size table above recomputed with
`Get-FileHash`/`Get-Item`; `p88_parity.json` and `p88_capture_harness.json`
parsed and summary counters recomputed; `font_atlas_manifest.json` scanned
for codepoint 215; `WB_Setting.json` widget walk; `WB_Title.json` grep for
`DisabledForeground`/`C0C0C0`; pure-Python PNG decoder sampled original
`006_video_05.png`; `ui_bindings.cpp:234` and
`DA_LocalizeTextData_System.json` version keys checked; baseline
`p95_rerun_summary.json` `tree_before.head` and blocker rows inspected.
Blockers confirmed: `C:\dgps4-cache` absent (`Test-Path` false), so no host
re-render or p88 `check` replay was possible.

## Handoff / Next steps

1. **p95 owner (agent-2/agent-4):** rerun
   `tools/ps4/release_gate/p95_final_gate_rerun_agent4.py` (and
   `p95_refresh_final_evidence_agent4.py`) against the actual candidate/final
   tree, not `f32138b4`; discard the stale baseline closure rows B03/B04/B15
   text as baseline-only.
2. **Regenerate or reconcile p88 evidence on the candidate build:** rebuild
   `dg_ui_real_flow_demo`, render the 28 scenarios x 3 clears with the real
   `dgpack`/font pages, and rerun `p88_parity.py analyze/check` (and the
   capture harness + Python tests) on the post-p90 tree; account for the
   removed `placeholders` sidecar field / `json_sha256` changes. Until then,
   cite the committed p88 evidence as p88-tree build
   `f949d6c9...`, not as candidate-tree-reproduced.
3. **Ingest p88 + p89 into the refreshed signoff evidence:** either extend
   `step_parity`/evidence bundle to record p88's 66 originals / 57 compared
   pairs (4 `UI_NEAR_MATCH`, 53 `UI_RESIDUAL`, 0/57 full-frame PASS) and p89's
   3 original golden traces (`ORIGINAL_PARITY_GAP`), or add an explicitly
   anchored p88 evidence file to `analysis/release_gate/final/`, so
   `scan_original_goldens` and the release docs no longer say "0 original
   goldens / 0 real pairs".
4. **Propagate the four p88 blockers** (U+00D7 atlas gap, `WB_Setting`
   `Root/PanelOverlay` rendering, disabled Continue dimmed-pink styling,
   title `SYS_VERSION_DEMO_000` vs `SYS_VERSION_000` `Ver.1.0.2`) plus the
   stale downstream goldens/p88 0% status into `docs/RELEASE_GAPS.md`,
   `docs/RELEASE_NOTES.md`, `docs/project_status.md`,
   `docs/ps4/real_port_plan.md` and the signoff record when p94/p95 docs are
   refreshed. Keep the truthful verdict **BLOCKED**; parity is 0/57
   full-frame PASS, and the final v2.1 single-file PKG with the PS4 crash fix
   must still be built and verified before any RELEASE_READY claim.
