# par05 / P05-B helper evidence (agent-6)

Small derived evidence for `reports/helpers/par05-agent-6.md`. No original game
images, binaries, or port frames are committed here; the large media stays in
`C:\dgps4-a6\work\par05\`.

Candidate pin: `origin/agent-2/p95 @ 2c594d42` (tip `a520f1f1` has no diff under
`src/ui`, `tools/ui`, `analysis/ui`, or `tests/ui`). The UI runtime/tools files
cited in the report (`tools/ui/p88_capture_harness.py`, `tools/ui/p88_parity.py`,
`analysis/ui/runtime/p18_flow_bindings.json`, `analysis/ui/runtime/p88_parity.json`)
exist on that candidate pin/worktree, not on `origin/main @ b2ebf335`.

| File | Bytes | SHA-256 | Purpose |
| --- | ---: | --- | --- |
| `fresh_capture_manifest.json` | 4290 | `d2820b4c7c6e3c051e4477387ff7ef5762a9292bc0d6cdaa4ac8cc4f6c78868f` | 13 fresh original shots: exe/sha, args, timestamps, PNG sha256/size, trace sha256. |
| `port_frames_manifest.json` | 8160 | `a039a0bb091a22a1585e30739443aa1e484d79c6416a3493da1a3187339ecd52` | Clean candidate demo sha256, UI-tree blob check, 28-scenario render report, frame/sidecar counts and FNV-1a 64 hashes. |
| `fresh_ref_compare.json` | 69885 | `8114f86f446fd9fa1654d48cc55873f06a11cb03373aa5ddc4c9be76d0a1fdaf` | Raw output of `fresh_ref_compare.py`: 13 fresh-vs-committed entries plus 11 fresh-original-vs-port comparisons. |
| `fresh_ref_compare.py` | 8217 | `4c08d14797b4e79152aefaf31afc9f46bfd6e0cfcdee273ec26e471b8f044539` | Comparison driver (reuses `tools/ui/p88_parity.py` three-clear matte, UI verdict, and `imgdiff`). |
| `pair_summary.json` | 42583 | `151c8b14cb930741ef47bac821b09cfa3dde029371c26fcde0d7f22115a6c464` | Compact per-pair UI/full-frame metrics, committed-reference comparison, and 13 fresh-vs-committed deltas. |
| `sidecar_summary.json` | 41983 | `24e09de2d1804f53d42d519928b48159a7fe2ee702d0341edea3c299e1077683` | Per-scenario/per-screen sidecar counters (28 scenarios): quads, errors, missing/replacement glyphs, unresolved counts, FNV. |
| `visual_checks.json` | 8783 | `59aeff6ecf2c19062dc6e9365a3dca5de7167b9178ca87eae8119402dca22d08` | RGB region measurements for the mismatch ledger (M02, M04, M05, M06, M07, M09) and crop directory notes. |
| `visual_checks.py` | 6295 | `5cc53c40a12bb68277540562bc4e0930bc23d89b36ba0bb4e7ad2163790a78d2` | Region-measurement script that produced `visual_checks.json` (near-white predicates isolate M05 version text from the candle flame and M06 body text from the pink mascot; M07 measures the mascot-only region below the language buttons). |

**P05-B hash note (added in round 3):** the P05-B table above records sizes/sha256 of the CRLF working copies in `C:\dgps4-a6\work\par05\evidence_out\` (e.g. `fresh_capture_manifest.json` work copy 4,290 B sha256 `d2820b4c...`). The repository `.gitattributes` (`* text=auto eol=lf`) normalizes text blobs to LF on commit, so committed P05-B JSON blobs have different byte counts and sha256 (e.g. committed `fresh_capture_manifest.json` 4,135 B sha256 `9b62d024dee46e489a8562028b5fc31c78a3f4d8f038159218b88903d69c88f5`; committed `fresh_ref_compare.json` 67,455 B sha256 `afa6684d...`; `pair_summary.json` 41,117 B sha256 `8dd6da03...`; `sidecar_summary.json` 40,466 B sha256 `d6bfd1d4...`; `port_frames_manifest.json` 7,902 B sha256 `2c0544b6...`; `visual_checks.json` 8,376 B sha256 `7bd5bf9c...`). The P05-C table below records the exact committed LF blob bytes/sha256.

Key out-of-repo work paths (this RDP only):

- fresh capture: `C:\dgps4-a6\work\par05\orig_fresh\run01\` (`shots\` 13 PNGs, `trace.jsonl`, `env.json`, `run_config.json`, `agent_done.json`)
- clean port frames: `C:\dgps4-a6\work\par05\port_frames_clean\` (84 PNG + 28 sidecar JSON; 112/112 files SHA-256-identical to `port_frames\`)
- clean build: `C:\dgps4-a6\work\par05\build\bin\dg_ui_real_flow_demo.exe` (1,859,550 B, sha256 `46956e4b913d63a746c5b5a7ecad87e3b08cc5e1b5f04260a94c092a83edc7b0`)
- crops used for visual checks: `C:\dgps4-a6\work\par05\crops\`
- comparison log: `C:\dgps4-a6\work\par05\fresh_ref_compare.log` (4,595 B, sha256 `c63f214b253564c525e12b821477c7911efb3315dfee3528bd518457a1d7285b`; kept out of git because `.gitignore:179` ignores `*.log`)

`fresh_ref_compare.py` uses `C:\dgps4-a6\work\par05\port_frames` as its frame
directory; `port_frames_clean` was re-rendered from the clean build and verified
112/112 files byte-identical to that directory, so the metrics apply to both.

## Reproduction on this RDP

```powershell
# fresh original capture (argv recorded in C:\dgps4-a6\work\par05\orig_fresh\run01\env.json)
python C:\dgps4-a6\work\wt_par05\tools\rev\capture\p49_capture.py --mode plan --out C:\dgps4-a6\work\par05\orig_fresh\run01 --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --args "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash" --capture-method screen --input-mode auto --plan C:\dgps4-a6\work\wt_par05\tools\rev\capture\scenarios\boot_title.json --sigs C:\dgps4-a6\work\wt_par05\tools\rev\capture\sigs\boot_title.json --fresh-userdata

# clean candidate render (28 scenarios x default/black/white clears)
cd C:\dgps4-a6\work\wt_par05
python tools\ui\p88_capture_harness.py render --demo C:\dgps4-a6\work\par05\build\bin\dg_ui_real_flow_demo.exe --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas --frames-dir C:\dgps4-a6\work\par05\port_frames_clean --jobs 8 --json-out C:\dgps4-a6\work\par05\render_report_clean.json

# fresh reference vs candidate port comparison and visual region checks
cd C:\dgps4-a6\work\par05
python fresh_ref_compare.py
python visual_checks.py
```

Rerunning `fresh_ref_compare.py` produced byte-identical JSON (sha256
`8114f86f446fd9fa1654d48cc55873f06a11cb03373aa5ddc4c9be76d0a1fdaf` before and
after; log `C:\dgps4-a6\work\par05\fresh_ref_compare_rerun.log`).

`python tools\ui\p88_parity.py validate --originals-dir <fresh originals>` fails
against the committed p88 manifest by design (13 reference sha256 mismatches,
`C:\dgps4-a6\work\par05\parity_freshref.log`) because the committed manifest pins
the committed `.png.b64` captures, not live re-captures. The fresh reference was
therefore validated against its own capture trace/manifest and compared with the
same p88 analysis functions in `fresh_ref_compare.py`.

## P05-C helper evidence (agent-6, round 3)

Menu/flow state & transition comparison vs the committed original captures and
pinned candidate flow bindings. Files under `p05c/` are the exact LF files
committed (sizes and sha256 below are of the committed blobs):

| File | Bytes | SHA-256 | Purpose |
| --- | ---: | --- | --- |
| `p05c/flow_state_compare.py` | 77803 | `091a7172539916e0454e7a7b0a4273ddbb3a57a66be068fecc696a90c8ca3ccc` | Deterministic comparison driver: 214 demo invocations (28 baseline scenarios x2, 107 transition cases, 23 patch cases x2, 5 p18 sequence replays), rule reachability, stale-pin audit, original capture/manifest mapping and asset coverage. |
| `p05c/flow_state_compare.json` | 309275 | `8fa8a55b37c051143e4a29102bb2fc8f945aaa9c8202fde8123b26cafc540f09` | Full machine-readable result (`dgps4.par05.p05c.flow_state_compare/1`): findings F1-F11, 107 transition rows, 23 patch rows, sequences, stale-pin rows, 66 original chains, asset audit, commands/tool hashes. |
| `p05c/flow_state_compare_summary.txt` | 21988 | `e86957d9280265a428a1b6300b69268b3faee647984e0f24b600d6b55b5376b7` | Human-readable summary reproduced by the driver. |
| `p05c/p05c_flow_fix.patch` | 6013 | `3543a16614accf3826777a0a77fa5a7c2eb4738aa8ee23ff32bcb44bfc5cfaeb` | Proposed unified diff for `tools/ui/build_p18_flow_bindings.py` (confirm_context seeding in 5 confirm scenarios, difficulty seed on New Game entry, `has_save` guard on Continue, `flow_18.back` trick-list back rule). **Not applied** to the candidate or `main`; validated in a temporary generator install only. |
| `p05c/make_generator_patch.py` | 7676 | `ac4456b505797cd76945d65faeac4055ce31cfba2b3a957caa3bbc6ed7301073` | Builds the patched generator/patch and validates generator output against `patched_bindings.json`; temporarily installs the patched generator then restores the original bytes. |

Inputs/pins for this run (out-of-repo on this RDP):

- Candidate worktree `C:\dgps4-a6\work\wt_par05` (pin `origin/agent-2/p95 @ 2c594d42`;
  P05-B `check_tree.py` verified 304/304 UI-tree blobs against the commit; the
  gitfile worktree link is stale after RDP restore but the source/analysis files
  are present and hashed). Baseline `analysis/ui/runtime/p18_flow_bindings.json`
  sha256 `33400a83c4982088ff95917b4bec00e843b061e33ecf8e16cd6e59bedaa8adb4`
  (294,157 B); generator `tools/ui/build_p18_flow_bindings.py` sha256
  `3e9509f623a549c493317d829027a00bb7c277023d7fe7a6b1d0432545d2dc1a`
  (68,949 B); runtime `src/ui/flow/ui_flow_runtime.cpp` sha256
  `5b3a3cd376bce6612661b2ab20a4ae978880fefc7c9b2d99a5d324213272f5d4`
  (63,823 B).
- Demo binary `C:\dgps4-a6\work\par05\build\bin\dg_ui_real_flow_demo.exe`
  1,859,550 B sha256 `46956e4b913d63a746c5b5a7ecad87e3b08cc5e1b5f04260a94c092a83edc7b0`
  (the P05-B clean MinGW/Ninja build).
- Pack fixture `C:\dgps4-a6\work\par05\p05c\bundle`: `ui.dgpack` sha256
  `b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662`
  (92,409,984 B), `fonts.dgpack` sha256
  `fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e`
  (41,789,450 B), `textures.dgpack` sha256
  `535eecf66e0ab4ebc9ad3a107f55d5128d86b72f276a649d787c983bb8b835f3`
  (512 B fixture; canonical packs have real textures, owner a42 lists canonical
  `textures.dgpack` 1,064,824,576 B sha256 `7806707c...`). The 512 B fixture lacks
  `textures/ui/art/prop/glass/texture/t_glass_a_typea_loop/t_glass_a_typea_loop_0001`,
  which explains the 5 baseline FNV differences vs canonical sidecars and the
  2 fixture-affected sequence hashes.
- Atlas pages: `C:\dgps4-a6\work\delivery_a6_final\extract\uroot\analysis\fonts\atlas`
  (47 `.r8` pages). Canonical port frames/sidecars:
  `C:\dgps4-a6\work\par05\port_frames_clean` (84 PNG + 28 sidecar JSON).
- Patched bindings: sha256
  `a3363b6ae5476e6dbc4d61fdafd81d51e47bff15ea793bd3f73b6d309d8141b5`
  (297,092 B), byte-identical to `patched_from_generator.json` generated by the
  patched generator (`patched_generated_equals_patched_bytes=true`); patch file
  sha256 `3543a166...c5cfaeb`; baseline generator restored after generation (sha
  `3e9509f6...` recorded in `tool_versions.generator_src`).
- Original capture inputs are the committed references/manifests/mapping on the
  candidate tree (`analysis/rev/captures/p49/{boot_title,late_flow}/manifest.json`,
  `golden_manifest.json`, `analysis/ui/runtime/p88_shot_mapping.json`) and the
  committed runtime evidence JSONs scanned by the stale-pin audit. No original
  game media is stored in this evidence directory.

Reproduction (on this RDP):

```powershell
$env:PYTHONUTF8 = '1'
python C:\dgps4-a6\work\par05\p05c\flow_state_compare.py --workers 6
# -> running 214 demo invocations with 6 workers...
# -> wrote final\flow_state_compare.json 309275 bytes sha256 8fa8a55b...c540f09
# -> wrote final\flow_state_compare_summary.txt 21988 bytes sha256 e86957d9...5376b7
```

To regenerate `patched_bindings.json` from the proposal: apply
`p05c/p05c_flow_fix.patch` to `tools/ui/build_p18_flow_bindings.py` in the
candidate worktree (or run the patched generator) with `--out
work/par05/p05c/patched_bindings.json`; the output must sha256
`a3363b6a...d8141b5`. Then copy `flow_state_compare.py` to that `p05c`
directory (its constants point to `work\wt_par05`, the demo exe, the bundle and
the atlas on this RDP) and run the command above. No media/binary files are
committed; the 309 KB JSON is derived text evidence.

Coverage limit: no fresh original capture was possible in this round
(`C:\dgps4-cache\original` is absent on this RDP). The 66 originals are the
committed references + manifests + p88 mapping (66/66 joined, 0 missing in
either direction); original expectations quoted in the report come from those
committed manifests/notes and `docs/architecture/ui_screens.md` on the candidate
pin, not from a new runtime trace.
