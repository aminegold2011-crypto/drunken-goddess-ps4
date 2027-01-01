# p95 agent-33 — p88 UI parity evidence audit

- generated_utc: `2027-01-01T00:32:01Z`
- candidate head: `a900566a502579624460917ada274978ec62195b` dirty=True
- p88 head `b9c4a242` ancestor: **True**; merge `a87c2015` ancestor: **True**
- key p88 files identical to p88 head: **19/20**; changed by later slices: ['src/ui/real/real_screen_renderer.cpp']

## Evidence (pinned hashes)
- `p88_parity.json`: 571117 B sha256 `9ad5c993273db9b525a8222a8e83d445d64f4a7cd7af13e99a9309f65b7c543e` pinned_match=True
- `p88_capture_harness.json`: 35666 B sha256 `68d8044a3babb07064c61fb7420700d648216d7567656c1340b1f45d69e8b38f` pinned_match=True ok=True
- `p88_shot_mapping.json`: sha256 `b3ff1b05278313bef94f14f29c7513e60c85d322106e8f2370640508eb20ed16` pinned_match=True

## Measured parity verdict
- entries total `66`, compared `57`, no_port_scenario `9`
- full-frame: **0 PASS / 57 FAIL**
- UI layer: **4 UI_NEAR_MATCH / 53 UI_RESIDUAL**
- matte: `{'clear_diff_region_fallback': 0, 'three_clear_matte': 57}`
- port exe sha256 `f949d6c95d5f22fed85b1df6da763616ca15ee40f5651ce80964362361fa45d4`
- candidate-built port exe: `{'path': 'C:\\dgps4-build-a33\\p95\\bin\\dg_ui_real_flow_demo.exe', 'present': True, 'bytes': 946688, 'sha256': '870621657552c49e13bc20c5687d4fb54dff16735445ed491d4e73d50a079267', 'pinned_sha256': 'f949d6c95d5f22fed85b1df6da763616ca15ee40f5651ce80964362361fa45d4', 'matches_pinned': False}`
- harness frames_expected `84`, failures `[]`; scenarios with missing glyphs: `[{'scenario': 'settings_basic', 'text_missing_glyphs': 1, 'draw_calls': 452}, {'scenario': 'settings_confirm', 'text_missing_glyphs': 1, 'draw_calls': 475}]`

## Explicit p88 blockers
- **p88_b1_ud7_glyph_atlas** — U+00D7 glyph missing from main-stack font atlas (real asset blocker)  
  p88_capture_harness.json render.scenarios settings_basic/settings_confirm text_missing_glyphs=1 (native GetOptionTexts formats %dx%d -> '960x720'); committed atlas has codepoint 215 only in promptfont (112/120).
- **p88_b2_wb_setting_overlay** — WB_Setting center-panel overlay/layout (PanelOverlay/BackgroundImage hides settings tabs/rows 1-2)  
  p88.md handoff: helper a3 isolated WB_Common_Frame + PanelOverlay/BackgroundImage (DialogueBox_sub) overlay; settings UI MAE 21-27.
- **p88_b3_disabled_continue_style** — Disabled Continue label styling unresolved (host C0C0C0 opaque vs original FF005A ~0.45 alpha)  
  p88.md handoff: native UINavButton disabled-content opacity/colour rule not recovered; no native constant evidence.
- **p88_b4_title_version_string** — Title version string host DEMO vs original Ver.1.0.2; Button_DeleteSaveGame enabled state unresolved  
  p88.md handoff: SYS_VERSION_DEMO_000 vs Ver.1.0.2; no recovered state-dependent rule / SetIsEnabled call.
- **p88_b5_no_live_backgrounds** — No live title 3D candle scene / movie / in-game 3D compositing in standalone host frames  
  p88_parity.json: 0/57 full-frame PASS, 57 full-frame FAIL; 4 UI_NEAR_MATCH / 53 UI_RESIDUAL.
- **p88_b6_unmapped_originals** — 9 original shots have no host port scenario  
  p88_shot_mapping.json: 9 no_port_scenario entries (splash/boot video card, probe, after-level-rule, continue-load, after-fade).

## Gate evidence wiring
- bundle: `analysis/release_gate/final` present=True
- parity_original evidence: `['parity_audit_agent4.json', 'parity_gate_agent4.json', 'parity_gate_agent4.txt', 'p88_audit_fresh_pre.json']`
- files mentioning p88 parity: `['p29_verify.json', 'p29_verify.txt', 'p31_verify.json', 'p88_audit_fresh_pre.json', 'p88_audit_fresh_pre.md']`
- files mentioning p88 blockers: `['p88_audit_fresh_pre.json', 'p88_audit_fresh_pre.md']`
- notes: `[]`

## Checks
- `p88_head_merged`: PASS
- `p88_merge_commit_present`: PASS
- `p88_parity_sha_pinned`: PASS
- `p88_parity_bytes_pinned`: PASS
- `p88_harness_sha_pinned`: PASS
- `p88_harness_bytes_pinned`: PASS
- `p88_mapping_sha_pinned`: PASS
- `p88_harness_ok`: PASS
- `p88_parity_provenance_manifest_66`: PASS
- `p88_parity_three_clear_matte_57`: PASS
- `p88_port_exe_pinned`: PASS
- `p88_gate_bundle_documents_blockers`: PASS
- `p88_gate_parity_component_references_p88`: PASS
- `p88_port_exe_matches_candidate_build`: FAIL

- failed checks: `['p88_port_exe_matches_candidate_build']`
- parity verdict: **BLOCKED** (full-frame 0/57 PASS)
