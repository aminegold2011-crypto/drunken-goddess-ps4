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
