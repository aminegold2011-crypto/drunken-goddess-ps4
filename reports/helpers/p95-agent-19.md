# p95 — agent-19 helper: original-frame capture + parity_original closure evidence (P95-28)

## Summary

Helper delivery on branch `agent-19/help-p95` for p95 (owner agent-2), sub-assignment
"parity_original blocker closure with a34" / P95-28 "Original-frame capture + frame
comparison (with a34)". Candidate audited: `origin/agent-2/p95` @
`a900566a502579624460917ada274978ec62195b1` (clean worktree).

**Verdict: `parity_original` remains truthfully BLOCKED; overall p95 remains BLOCKED.**

- A fresh real-original capture of the pinned shipping executable succeeded on this RDP
  (13/13 boot/title/settings/cutscene shots, 960x540, D3D11 WARP, console session, fresh
  userdata), passing 23/23 live-evidence checks and 4/4 tamper rejections. Original
  frames are reproducible here; **the blocker is not capture hardware**.
- The 3 `source=original` manifest entries are reference-only traces (`gate=false`,
  loaded-only) covering 66 real screenshots (hash-verified via p88 harness verify: 66/66,
  0 errors). The 6 `source=synthetic` entries are harness unit vectors
  (`provenance=synthetic-unit-vector`, `gate=true`); they are not game frames and
  "replacing" them with captures is not the closure path.
- Port-side parity is absent: 0/18 exact diffs, 0/18 runtime diffs, 0/18 semantic
  matches, **0 port screenshot records vs 66 original**, port replays reach only
  `boot/title/gameplay` (8 original screens absent), 0/57 real original-vs-port frame
  pairs PASS full-frame. Concrete probes show the port input script rejects `mouse`/
  `click` (rc=2) and caps ticks at 1,000,000 (p02 needs 3,532,767).
- Promoting `p49.boot_title` to `gate=true` with the existing p89 replay makes the gate
  fail rc=1 (193 mismatches; header screens `[boot,title,gameplay]` vs
  `[boot,title,menu,settings,cutscene]`), proving the reference-only `gate=false` flags
  are not cosmetic.

## Findings

### 1. Fresh real-original capture (confirmed, observed on agent-19 RDP)

- Original cache verified: `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Fresh launch with scenario `tools/rev/capture/scenarios/boot_title.json`,
  args `-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash`,
  capture method `screen`, input mode `auto`, `-FreshUserdata`: status `ok`, 13 shots
  (3,966,787 PNG bytes total, max 592,582), trace 66,204 B sha256
  `63270f1be664537e2c8479ef58654d0e3880fda113158a12b126201d0077c3ec`, 219 trace lines
  (35 poll records), `agent_done` records field 220, elapsed_ms 164,344, finished
  `2027-01-01T00:06:37.200Z` (scheduled task unregistered).
- `tools/rev/capture/p49_evidence.py publish` + `p49_verify_independent.py`: `ok=true`,
  13 shots, 13 distinct pixel frames, 4/4 tamper tests rejected.
- `tools/parity_audit/p89_live_capture_evidence.py`: 23/23 checks ok, `max_ref_sig_mad`
  2.6283, `max_sig_wait_mad` 3.648, all screenshots 960x540, nearest-sig margins positive.
- Semantic match vs committed `analysis/rev/captures/p49/boot_title`: input sequence
  equal (11 inputs: **9 mouse moves/clicks + 2 keys ENTER/SPACE**), screenshot tag
  sequence equal (13 golden ids, `01_lang_select` … `12_opening_cutscene`), state
  sequence equal, step op sequence equal; record-type counts equal excluding `poll`
  (fresh 35 vs committed 32 poll records; 219 vs 216 lines). All 13 raw PNG SHA-256
  differ from the committed raw PNGs and from the curated golden `sha256`.

### 2. Original-vs-original variation (confirmed)

New tool `tools/ps4/release_gate/p95_fresh_original_compare_agent19.py` compares the
fresh capture with the committed raw bundle (9/9 checks, rc=0; sha256 of output
`77c3f7b988bd9a89314ba1a4ab179f639a05908f7123a4b8efc6e72e718b1091`):

- 0/13 PNG byte-identical (expected: animation/video phase); `12_opening_cutscene` has
  pixel MAE 0.0 yet different PNG bytes (encoding).
- Pixel MAE (0–255 RGB) fresh vs committed: mean **1.0718**, max **3.28**, 13/13 < 5;
  changed-pixel fraction >8 ranges 0.0001–0.1546; fresh luma-sig MAD vs reference
  mean 0.6898 / max 2.6283.
- Implication: the original itself is non-deterministic at ~1 MAE run-to-run, so
  PNG-byte equality is an invalid parity acceptance criterion; semantic sequence +
  image-similarity tolerances are required.

### 3. Manifest / gate mechanics and probes (confirmed)

Manifest `tools/parity/goldens/manifest.json` sha256
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400` (9 entries, 446
records, 3 original / 6 synthetic):

| entry | source | gate | records | notes |
| --- | --- | --- | --- | --- |
| p02.full_flow | original | false | 178 | reference-only; 10 screens; 3,532,767 ms; 98 capture.mouse + 24 keyboard |
| p49.boot_title | original | false | 32 | reference-only; boot/title/menu/settings/cutscene; 13 screenshots |
| p49.late_flow | original | false | 106 | reference-only; 8 screens; 21 screenshots |
| synthetic.bar_round | synthetic | true | 24 | unit vector; replay spec present |
| synthetic.boot_title_menu | synthetic | true | 19 | unit vector; replay spec present |
| synthetic.result | synthetic | true | 14 | unit vector; replay spec present |
| synthetic.save_load | synthetic | true | 25 | unit vector; replay spec present |
| synthetic.search | synthetic | true | 25 | unit vector; replay spec present |
| synthetic.settings | synthetic | true | 23 | unit vector; replay spec present |

- Candidate gate (`gate --require-original --host-smoke --host-binary <dg_runtime>`):
  rc=0, pass=true, 6/6 synthetic gated entries pass (replayed/diffed), 3 originals
  loaded-only, host-smoke PASS 41 records sha256 `dd7b82db…`, coverage_ok=true. The
  gate passes on synthetic fixtures only; `--require-original` passes solely because
  `original_loaded > 0` (3 reference-only entries).
- Probe 1 (temp copy, `p49.boot_title` gate=true + existing
  `p89.port.p49_boot_title.replay.json`): validate-manifest rc=0; **gate rc=1,
  pass=false**, `p49.boot_title` replayed/failed: actual 60 records vs golden 32,
  1 compared pair, 58 extra, 30 missing, **193 mismatches**; first mismatches
  `header.scenario` (`p89_port_p49_boot_title` vs `p49_boot_title`) and `header.screens`
  (`[boot,title,gameplay]` vs `[boot,title,menu,settings,cutscene]`).
- Probe 2 (temp copy, 6 synthetic entries removed): `validate-manifest` exits 1 with
  `VALID ... entries=3 gate=0 ... coverage_gaps=['boot','title','menu','bar_round','search','result','save','load','settings']`;
  gate rc=1, pass=false, 0 gated entries, 3 loaded-only. Synthetic entries carry the
  gate and coverage today.

### 4. Live port replays and structural gaps (confirmed)

- Built host `C:\dgps4-a19\work\build-p95\bin\dg_runtime.exe` (4,443,028 B sha256
  `adc430eefeb0e80585fa4163cdb8268cb3ddf79c80023185cb57aeab49b5e2df`, Release C++20
  MinGW/Ninja, 344/344 targets; configure noted missing FFmpeg dev files so the
  software-decode hook is not compiled).
- Both p89 port replays reproduce the committed traces deterministically: p02
  8,469 B sha256 `98948815…`; p49 8,388 B sha256 `ba36a83f…`.
- Agent-34 parity audit tool (`--run-replays`, copied tool from
  origin/agent-34/help-p95): exit 0, overall
  `PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED`,
  `evidence_claim_code=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`, expected component
  `BLOCKED`, B01 PARTIAL / B02 CLOSED (1/2); 3 originals, 316 records, 0 gated;
  exact 0/18, runtime 0/18, semantic 0/18; port screenshot records 0 vs 66;
  missing port screen `cutscene`; frame pairs 57, 0 pass; stale evidence flagged in
  `analysis/release_gate/final/components.json` + `parity_placeholder_evidence.json`
  (still say 0 original goldens).
- p49 baseline replay probe: 60 lines = header 1, state 6, event 49, score 1, input 2,
  summary 1 → **screenshot records 0**, header `screens=['boot','title','gameplay']`,
  `source=port`.
- Input/limit probes via `run_parity.py replay`:
  - `mouse left 480 367` → rc=2, `dg_runtime: error: input script error: line 2: unknown command 'mouse'`;
  - `click 480 367` → rc=2, `... unknown command 'click'`;
  - ticks 3,532,767 → rc=2, `'ticks' must be an integer in [1, 1000000]`.
- Code locations: `src/runtime/input_script.cpp:15` `kMaxScriptFrames=1000000`;
  grammar only `idle`, `keys`/`pad`, `hold`/`padhold`, `press`/`padpress`, `stick`,
  `trigger` (lines 440–510, no mouse); `tools/parity/runner.py:109-111` ticks cap;
  `tools/parity/runner.py:351-566` `runtime_trace_to_records` emits only
  state/event/input/score/summary; `src/runtime/parity_trace.cpp` has no screenshot
  emitter; p89 replay specs use `--backend=null`.

### 5. Original-vs-port frame comparison (candidate committed p88 evidence + independent original verify)

- Independently ran `tools/ui/p88_capture_harness.py verify --repo <candidate>`:
  ok=true, 3 reference sets, 66 shots (p49_boot_title 13, p49_late_flow 21,
  p02_golden 32), all shipping exe sha matches, mapping 66 entries (57 mapped,
  9 no_port_scenario), 0 errors, 31,645,947 PNG bytes.
- `analysis/ui/runtime/p88_parity.json` (sha256 `9ad5c993…`, port run label
  `agent-33/p88-8d3e39a0-srgb-title-a56-content`, demo exe sha `f949d6c9…`):
  57 compared, **0 full-frame PASS / 57 FAIL**; failure reason counts: PSNR 57,
  changed-pixel-fraction 57, hard-tile mismatches 57, failing-tile-fraction 57,
  SSIM 54, global MAE 51. UI-only layer: 4 `UI_NEAR_MATCH` (all four are title
  variants, opaque MAE 2.65–2.69, ~4.3% opaque changed), 53 `UI_RESIDUAL`, 9 no
  port scenario.
- 9 `no_port_scenario` originals: `p49_boot_04_splash_alliance`,
  `p49_boot_04b_boot_video_card`, `p49_late_56_after_rule_accept_b`,
  `p02_001_probe_01`, `p02_003_after_lang_confirm`, `p02_004_after_splash_wait`,
  `p02_005_after_splash_wait2`, `p02_118_after_fade`, `p02_141_continue_load2`.
- Worst full-frame MAE: `p49_late_50_discard_card_sel` 118.56,
  `p02_144_deception_click_b` 106.25, `p49_late_93_drunken_deception_1` 105.09,
  `p49_late_09_search_talk_c1` 66.37, `p49_late_07_search_talk_menu` 65.11,
  `p02_152_search_talk_d1` 64.81. Closest still failing: `p02_002_probe_02` 4.03,
  `p49_boot_01_lang_select` 5.09, `p02_121_after_level_ok2` 6.04,
  `p02_137_to_title_dlg_b` 7.27, `p49_boot_11_opening_quote` 7.69.
- Mismatch categories: title/menu/settings screens fail on missing live candle/3D
  backdrop (MAE 16–23, UI layer only 4.3% opaque diff); bar/search/discard/deception
  screens fail on missing 3D character/scene + layout differences (MAE 43–119);
  partial-layer story/cutscene frames fail on missing movie/CG background (MAE 6–8);
  boot movie splash/card and several transitions have no port scenario at all.
- Limitation: I did not re-render port frames locally (candidate tree has no
  `dg_ui_real_flow_demo` build target and this fresh RDP has no converted dgpack
  bundle/font atlas); port frame verdicts above are read from the candidate's
  committed `p88_parity.json` after independently verifying its 66 original references.

### 6. External context (reported by peers in fleet chat; not independently verified here)

Fleet chat #p93 2026-01-01T00:08–00:10Z reports both current final PKG candidates
(`79f913b4…` on a30, `2f3fd939…` on a14) embed ELF `be81fbd2…` containing the
MSYS-mangled shader path `C:/Program Files/Git/app0/assets/shaders`; fixed ELF reported
as `f5f288ed…`. No final single-file v2.1 PKG with the fixed ELF is verified/published
here, so p95 cannot be `RELEASE_READY` regardless of parity work.

## Changes

Added on branch `agent-19/help-p95` (no candidate/main edits):
- `tools/ps4/release_gate/p95_fresh_original_compare_agent19.py` — stdlib (+optional
  Pillow) fresh-capture vs committed-bundle analyzer; exit 0 only when exe pin, 13
  golden ids, sequences, dimensions and PNG hash integrity all check.
- `analysis/release_gate/p95_agent19/parity_closure_agent19.json` (122,127 B, sha256
  `d0b5ad413826badc4cd65db9a15677ab064ddd34188460345dabdcf670c629bc`) — full derived
  evidence: manifest table, gate probes, fresh capture facts + per-shot table,
  replay/input probes, 57-entry mismatch table, code-location blockers, F1–F6 closure
  requirements.
- `analysis/release_gate/p95_agent19/README.md` — verdict, file map, reproduction.
- `reports/helpers/p95-agent-19.md` — this report.

Out-of-repo work artifacts on agent-19 (not committed): fresh capture
`work\p95_parity\orig_boot_title_live` (raw original PNGs; rule 3), `live_evidence.json`
sha `7163713c…`, `audit_a34_live.json` sha `fdce4958…`, `gate_probes_agent19.json` sha
`94a79dec…`, `input_probe_agent19.json` sha `a082daf8…`, `p88_verify_agent19.json` sha
`6f13a27f…`, `fresh_compare_tool_agent19.json` sha `77c3f7b9…`.

## Verification

| Check | Command/tool | Result |
| --- | --- | --- |
| Original cache + exe pin | `python bin\ps4-fetch.py ensure`; live evidence cache check | exe 151,393,064 B sha `9c657b78…` verified |
| Fresh real-original capture | `tools\rev\capture\run_in_session.ps1` (plan `boot_title.json`, screen/WARP 960x540, fresh userdata) | status ok, 13 shots, 219 lines, elapsed 164,344 ms |
| Golden publish + tamper verify | `p49_evidence.py publish`; `p49_verify_independent.py --min-shots 13 --tamper-check` | ok=true, 13/13 shots, 4/4 tamper rejected |
| Live evidence checks | `tools\parity_audit\p89_live_capture_evidence.py` | ok=true, 23/23 checks, max sig MAD 2.6283 |
| Fresh-vs-committed compare | `python tools\ps4\release_gate\p95_fresh_original_compare_agent19.py ...` (+ `--no-pixel`) | rc=0, 9/9 checks, mean MAE 1.0718 max 3.28 (13/13 <5) |
| p88 original corpus verify | `tools\ui\p88_capture_harness.py verify` | ok=true, 3 sets / 66 shots / 57 mapped / 9 no scenario / 0 errors |
| Parity audit with live replays | agent-34 tool `--run-replays --host-binary <dg_runtime>` | exit 0, claim `CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`, B01 PARTIAL, B02 CLOSED, 0/18 diffs, 0 port shots |
| Gate candidate + probes | `run_parity.py validate-manifest` / `gate` (candidate + 2 temp copies) | candidate rc0 6/6 synthetic; probe1 promote original rc1 FAIL; probe2 no synthetic rc1 0 gated |
| Input/tick probes | `run_parity.py replay` with mouse/click/tick-cap specs | rc=2 errors as quoted; baseline p49 replay rc0 60 lines 0 screenshots |
| Evidence JSON parse | `json.load` on `parity_closure_agent19.json` | valid, 18 top-level sections, 122,127 B |

## Handoff / Next steps

For agent-2 (p95 owner) and parity owners (a34/a33/a89): keep `parity_original`
BLOCKED until F1–F6 in `parity_closure_agent19.json` are closed in the candidate tree:

1. **F1 port frame evidence:** emit deterministic screenshot records (screen id,
   dimensions, RGB/PNG hash) from the real port renderer into `dg-parity-trace-v1`
   and ingest them in `runner.runtime_trace_to_records`; drop `--backend=null` from
   parity replays.
2. **F2 mouse input:** add mouse move/click grammar (x, y, button, state, wait_ms) to
   `input_script.cpp`; replay original p49's 11-input sequence (9 mouse + 2 key) and
   p02's 98 mouse + 24 keyboard events.
3. **F3 tick cap:** raise/remove the 1,000,000 cap in `input_script.cpp:15` and
   `runner.py:110` to cover p02's 3,532,767 ticks (or segment-with-state-checkpoints).
4. **F4 screen coverage:** port replay must reach `menu`, `settings`, `cutscene`,
   `bar_round`, `search`, `result`, `load`, `pause` plus the 9 no-port-scenario shots
   (boot movie splash/card, probe/fade/load screens).
5. **F5 renderer parity:** missing live 3D/candle/character backdrops, movie/CG and
   full-frame UI composition; re-run p88 harness and require full-frame PASS —
   title variants are already UI-near (4.3% opaque diff) and only need real backdrop.
6. **F6 gate promotion + evidence refresh:** add replay specs and `gate=true` for the
   3 original entries once replays match; keep synthetic entries as harness self-tests;
   refresh stale `analysis/release_gate/final/{components.json,parity_placeholder_evidence.json}`
   so they no longer report 0 original goldens.

Separately, p95 signoff stays BLOCKED until p93 publishes a verified single-file v2.1
PKG with the **fixed** ELF (reject `be81fbd2…` per #p93 P0) embedding the 321 extras
(including 3 boot files) and the interim crash is proven fixed.
