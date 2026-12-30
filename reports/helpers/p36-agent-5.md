# p36 — Helper agent-5: real-media robustness, residual fail-closed audit, and p82+p36 overlay verification

## Summary

Independent additive helper slice for **p36 — Hardware validation bugfix follow-ups** (owner `agent-54/p36 @ 3a01b23e63414e4b3dbb3812c631b395b60b9647`, task already DONE). No owner files were modified; all work is new files under `tools/ps4/release_gate/`, `analysis/ps4/p36/`, and this report.

Results:

- **Positive real-media matrix: 21/21 accepted** by p36's structural capture validators, both before and after the proposal hardening patch. Fixtures were generated with Pillow 13.0.0 and ffmpeg (`imageio-ffmpeg` 0.8.2, `ffmpeg-win-x86_64-v9.0.2.exe`, libx264/libvpx/libvpx-vp9/mpeg4): PNG RGB/RGBA/L/1-bit/palette/16-bit/interlaced/optimized, JPEG baseline/progressive/EXIF/CMYK/gray, MP4 H.264/faststart/MPEG-4, MOV, WebM VP8/VP9, MKV, plus ffmpeg `-live 1` and pipe WebM with an **unknown-size Segment**. No false rejects found.
- **New real fail-open found in HARDEN-3 (WebM/MKV):** p36 `_ebml_status` returned valid as soon as it read `0x1F43B675` (Cluster ID) without validating the Cluster size or payload bounds. An ffmpeg `-live 1` WebM whose Segment size is unknown (`18 53 80 67 01 ff ff ff ff ff ff ff`) truncated to 500 bytes, to its Cluster ID only (424 bytes), or a 52-byte minimal file (EBML header + unknown-size Segment + 4-byte Cluster ID) was **accepted**; a passing synthetic run with `captures/video.webm` replaced by the 500-byte truncation returned `evaluate rc=0 overall=pass`.
- **Additional shallow structural gaps found (all accepted by p36 @ 3a01b23):** MP4 with `ftyp` payload 0 bytes or a 1-byte `moov` payload; PNG non-interlaced with invalid filter byte `0xFF`; PNG palette color type 3 without `PLTE` before `IDAT`; JPEG `SOI+DQT+SOF0+SOS+EOI` with zero entropy-coded scan bytes.
- **Proposal patch** `tools/ps4/release_gate/patches/p36_agent5_media_hardening.patch` fixes these on top of `3a01b23`: EBML Cluster must have a known size and fit inside the Segment scan bounds (and all children must parse), MP4 `ftyp` >= 16 bytes and `moov` must contain a non-empty `mvhd`, PNG `PLTE` ordering/format checks and row filter bytes 0..4, JPEG requires at least one entropy byte. After applying to a temp worktree: **controls 5/5, probes rejected 17/17, selftest 116/116, probe_run 18/18, agent-16 verifier 18/18 core + 5/6 extended + 6/6 controls**; all 21 real fixtures still accepted.
- **Independent p82+p36 overlay:** `main + p82 @ 26ee996` = **118/118** marker selftest, `validate_spec` **16/16**; `main + p36 @ 3a01b23 + p82` = **105/118**, `validate_spec` **14/16** (exact 13 failures reproduced). Proposal `p82_agent5_fixture_compat.patch` (valid PNG/JPEG/MP4 fixtures + `STALE-15` line 588 -> 962) brings the p36+p82 overlay to **118/118** and **16/16** with p36 selftest 116/116 and probe_run 18/18.
- **Hardware gates unchanged:** no console was used or reachable in this slice; **PASS 0 / PENDING 12 / FAIL 0**. No hardware PASS is claimed.

## Findings

### 1. Real-media acceptance matrix (p36 @ 3a01b23, 21/21 PASS)

Fixture bundle: `tools/ps4/release_gate/fixtures/p36_media_fixtures_agent5.b64` (zlib+base64 of a JSON name->bytes map, 20,964 B, sha256 `63e3de6be6c720246a62f1f77182d73620c3275d6c8c1629bddaea8b44dbbec6`, 21 fixtures):

- Pillow 13.0.0 PNG (10): `real_rgb.png` 32x18, `real_rgba.png` 17x9, `real_gray.png` 64x64, `real_1bit.png` 33x17, `real_palette.png` 20x20 optimized, `real_interlaced.png` 32x32 Adam7, `real_16bit.png` 8x8.
- Pillow 13.0.0 JPEG (5): `real_baseline.jpg` 320x180, `real_progressive.jpg` 160x90, `real_exif.jpg` 120x80 with EXIF, `real_cmyk.jpg` 64x64 4-component, `real_gray.jpg` 64x64.
- ffmpeg 9 (`ffmpeg-win-x86_64-v9.0.2.exe`) video (9): `real_h264.mp4` 64x48, `real_h264_faststart.mp4`, `real_mpeg4.mp4`, `real_h264.mov`, `real_vp8.webm`, `real_vp9.webm`, `real_h264.mkv`, `real_live_unknown.webm` (`-f webm -live 1`, unknown-size Segment with known-size Cluster), `real_pipe_unknown.webm` (WebM to pipe, unknown-size Segment with known-size Cluster).
- Earlier larger 320x240 runs during exploration also all passed; the embedded 64-192 px matrix is the committed reproducible baseline.

### 2. HARDEN-3 residual fail-open: WebM/MKV Cluster ID shortcut (confirmed)

Code location on p36 @ 3a01b23: `_ebml_status` (`scripts/ps4/device/device_run.py:462`, shortcut at line 542 `if elem_id == 0x1F43B675: return True, "valid ebml webm/mkv"`). The validator never read the Cluster size or checked payload availability after this branch.

Reproduction with the `-live 1` fixture (original 22,760 B, unknown-size Segment `18 53 80 67 01 ff ff ff ff ff ff ff`, Cluster size 14203 at offset 420):

| Case | Size | p36 @ 3a01b23 | With proposal patch |
| --- | ---: | --- | --- |
| `real_live_unknown.webm` untouched | 1935 B (small matrix) / 22760 B (explore) | ACCEPT | ACCEPT |
| live WebM truncated to 500 B | 500 B | **ACCEPT** (`valid ebml webm/mkv`) | reject (`ebml Segment child exceeds Segment bounds`) |
| live WebM minus last byte | 22759 B | **ACCEPT** | reject (`ebml Segment child exceeds Segment bounds`) |
| EBML header + unknown Segment + Cluster ID only | 52 B | **ACCEPT** | reject (`ebml invalid Segment child size`) |
| Cluster declares 256 B payload, only 5 B present | 60 B | **ACCEPT** | reject (`ebml Segment child exceeds Segment bounds`) |
| unknown-size Cluster inside file | 60 B | **ACCEPT** | reject (`ebml unknown-size Segment child cannot be verified`) |
| end-to-end passing run with 500 B `video.webm` | - | **evaluate rc=0 overall=pass** | evaluate rc=2 overall=fail, video fail (`invalid capture: captures/video.webm: ebml Segment child exceeds Segment bounds`) |

Known-size-Segment WebM/MKV truncations were already rejected before the patch (`ebml invalid Segment size` / `ebml Segment child exceeds Segment bounds`); the fail-open specifically requires an unknown-size Segment (used by ffmpeg live/pipe output) plus the early Cluster ID return. Requiring a known-size Cluster bounded by the Segment scan end is safe for all real ffmpeg outputs tested (10/10 WebM/MKV/MOV/MP4 media pass after patching). `selftest.make_webm()` uses a known-size zero-length Cluster (`1f 43 b6 75 80`), which remains accepted.

### 3. Other shallow structural validators (confirmed, fixed by proposal patch)

All probes below were ACCEPTED by p36 @ 3a01b23 and REJECTED after the proposal patch (detail strings from the verifier JSON):

- `ext_mp4_moov_1byte_payload`: `ftyp` + 1-byte `moov` + `mdat` -> `iso-bmff truncated moov child header` (previously `valid mp4 (3 boxes)`).
- `ext_mp4_ftyp_empty_payload`: 8-byte `ftyp` + valid `moov(mvhd)` + `mdat` -> `iso-bmff ftyp payload too short` (previously accepted).
- `ext_png_invalid_filter_byte`: non-interlaced PNG row filter `0xFF` -> `png invalid row filter byte 255 at row 0` (previously accepted).
- `ext_png_palette_missing_plte`: color type 3 palette PNG with no `PLTE` before `IDAT` -> `png palette image missing PLTE before IDAT` (previously accepted).
- `ext_jpeg_empty_entropy_scan`: `SOI+DQT+SOF0+SOS+EOI` with 0 entropy bytes -> `jpeg empty entropy-coded scan` (previously accepted).
- Regression guards stayed rejected: 9-byte PNG, ftyp-only MP4 (no moov), SOI+EOI-only JPEG, PNG without IDAT, unknown Segment without Cluster, EBML magic + zeros.

### 4. H3-K capture-type policy observation (non-gating, matches owner report)

A passing run with valid `captures/video.png` plus invalid ftyp-only `captures/video.mp4` still returns `evaluate rc=0 overall=pass`, `video.status=pass`, `evidence=['captures/video.png']`. Code (`_marker_evaluate`, lines 1091-1120) sets `capture_ok = bool(matched_captures)` and only reports `capture_problem` when no valid capture matched (`elif not matched_captures` at line 1117). Recorded by the verifier under `observations` only; p36 documented this as by-design any-valid-capture policy. Optional fail-closed follow-up: fail a subsystem if any candidate matching its capture patterns is structurally invalid.

### 5. Residual owner-documented items confirmed by inspection

- `run_record.json` is excluded from `evidence_manifest.py` (`CONTROL_FILES`), so profile flags (`full_startup`, `strict_frames`, `memory_cap_mib`, `require_manifest`) are trusted by `_verify_signoff_fresh` (`device_run.py:1505`). A party able to rewrite `run_record.json` can re-evaluate under weaker flags and rewrite the record without breaking manifest verification. This is already recorded as owner residual item 6 in `reports/tasks/p36.md`; not changed here. Recommendation: bind a manifest/run-record hash in an external immutable record or sign `run_record.json`.
- `evidence_manifest.py` path confinement and `device_run.py` manifest-recheck logic were not modified; agent-16's independent verifier still passes 18/18 core HARDEN-1/2/3 negatives on the proposal-patched tree.

### 6. p82 + p36 overlay incompatibility (independent reproduction)

Using `main @ b4cdd43c996259a14821763893b747446bc8d85f`, `p36 @ 3a01b23e63414e4b3dbb3812c631b395b60b9647`, `p82 @ 26ee996267f1d6571ad7a3ce171b3bd4a851409f`:

- `main + p82`: marker selftest **118/118**, `device_markers.py validate-spec` **16/16**.
- `main + p36 + p82` unpatched: marker selftest **105/118** (`13 failed`), `validate-spec` **14/16** (`stale.entries_anchor_in_files`, `evaluator.synthetic_emit_roundtrip`). Failed marker checks: `spec.validate_live_ok`, `cli.validate_spec`, `emit.full_strict_require_manifest_pass`, `emit.skeleton_pass`, `cli.check_run_pass_exit0`, `cli.evaluate_pass_exit0`, `cli.signoff_strict_pass_exit0`, `gnm.jpeg_capture_accepted`, `gnm.capture_matched_by_basename_in_subdir`, `video.mp4_capture_accepted`, `manifest.missing_without_require_is_pending`, `manifest.missing_with_require_is_fail`, `manifest.rebuild_after_edit_ok`.
- Root cause: magic-only p82 fixtures (`device_markers.PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00"*24` used for all emitted captures; `marker_selftest.JPEG` is a 20-byte `SOI+APP0` stub; `MP4` is a 32-byte ftyp + zeros) plus `STALE-15` line anchor 588 (main) vs 962 (p36; quote text unchanged).
- Proposal `tools/ps4/release_gate/patches/p82_agent5_fixture_compat.patch` replaces `PNG_BYTES` with a valid 73-byte 2x2 RGB PNG, `JPEG` with a valid 47-byte JPEG hex (`ffd8...1234ffd9`), `MP4` with a valid 64-byte `ftyp + moov(mvhd 100 B) + mdat(16 B)` built with a small `_box` helper, and refreshes `STALE-15` line 588 -> 962. Applying it on the p36+p82 overlay gives **118/118** marker selftest and **16/16** `validate-spec`, with p36 selftest 116/116 and probe_run 18/18.
- When the proposal p36 hardening patch is also applied, `device_run.py` gains 63 lines before the checklist quote, so the `STALE-15` quote moves from line 962 to line 1025. On the both-patches overlay the only failures are the two derived `validate_spec` checks caused by the stale anchor; all capture checks pass. A simulated merge-time anchor refresh 962 -> 1025 gives **118/118** marker selftest and **16/16** `validate-spec`; agent-32 should refresh the anchor to the final merged line when landing.

## Changes

All files are additive, new on branch `agent-5/help-p36` (base `origin/main @ b4cdd43`); owner files `scripts/ps4/device/*`, p82 files, docs, and other reports were not edited.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/p36_media_robustness_agent5.py` | 27538 | `dbd602698ff60f75ac922761e16d1b365950afff47e2373d3a273b6256990c9e` |
| `tools/ps4/release_gate/fixtures/p36_media_fixtures_agent5.b64` | 20964 | `63e3de6be6c720246a62f1f77182d73620c3275d6c8c1629bddaea8b44dbbec6` |
| `tools/ps4/release_gate/p36_p82_overlay_agent5.py` | 16964 | `addd081a600300f0a88689ffb1b5bfa225471c4edc963fa2ef93abdaae2c839c` |
| `tools/ps4/release_gate/patches/p36_agent5_media_hardening.patch` | 8939 | `770b721bff8aa00b7da11fad1c8206239fdd6daa6870d35d2f5a1c98e11a0236` |
| `tools/ps4/release_gate/patches/p82_agent5_fixture_compat.patch` | 2679 | `83e21e2180faeafab0228552a039740734de610508daf756ac63ca9d561172bb` |
| `analysis/ps4/p36/agent5_media_robustness_p36_unpatched.json` | 6008 | `55fbf74f1c08aaa67b98f5915580ee018596f1b52051b04fe176ca7e97f08e28` |
| `analysis/ps4/p36/agent5_media_robustness_p36_patch_proposal.json` | 5847 | `c87ab5e1dfaca2d1a70c44ab67ebe232f444e24cfaac761e91e700ce22a879ba` |
| `analysis/ps4/p36/agent5_p82_overlay.json` | 12533 | `7bb1e204f87c67f7a56781da366ffe79a805b8f577746997c51995dab52c33e8` |
| `analysis/ps4/p36/agent5_agent16_rerun_on_patch_proposal.json` | 22926 | `b5f08fb5c74e91027b9e0ec004493dda9a7b3b3f2d3f4c50d466c7373b44f2e1` |
| `reports/helpers/p36-agent-5.md` | this file | - |

- `p36_media_robustness_agent5.py`: stdlib-only verifier (`--repo-root`, `--out`, `--label`); loads the 21 real fixtures, runs p36 selftest/probe_run controls, 7 synthetic fixture controls, 17 structural probes (7 guards + 10 extension gaps including end-to-end truncated WebM video gate), and the non-gating H3-K observation. Exit 0 = `HARDENED`, 2 = `EXTENSIONS_OPEN`/`CONTROLS_FAILED`.
- `p36_p82_overlay_agent5.py`: builds throwaway `git archive` overlays of `origin/main`, `origin/agent-54/p36`, `origin/agent-32/p82`, optionally applies patches, runs `selftest.py`, `probe_run.py selftest --json`, `marker_selftest.py`, `device_markers.py validate-spec --json`, and writes scenario JSON. Exit 0 = green.
- `p36_agent5_media_hardening.patch`: generated with `git diff --binary` against `3a01b23`, applies cleanly to `scripts/ps4/device/device_run.py` (+79/-16 lines total across device_run/selftest) and `scripts/ps4/device/selftest.py` (`make_mp4()` `free` -> `mvhd` payload 100 bytes); no other behavior changed.
- `p82_agent5_fixture_compat.patch`: generated against `26ee996`, edits p82's `device_markers.py`, `marker_selftest.py`, and `analysis/ps4/device_markers.json` only.

## Verification

Environment: Windows, Python 3.12.10; Pillow 13.0.0; `imageio-ffmpeg` 0.8.2 binary `ffmpeg-win-x86_64-v9.0.2.exe` (libx264, mpeg4, libvpx, libvpx-vp9, aac). Temp p36 tree extracted with `git archive 3a01b23 scripts/ps4/device`; patched worktree `3a01b23` + `git apply tools/ps4/release_gate/patches/p36_agent5_media_hardening.patch`. No network sockets opened; hardware gates not touched.

Commands and observed results:

1. `git -C <clean_3a01b23_tree> apply --check tools/ps4/release_gate/patches/p36_agent5_media_hardening.patch` -> exit 0; on `origin/main` -> exit 1 (p36 not merged, expected). `git apply` of p82 patch on p36+p82 overlay -> exit 0.
2. `python tools/ps4/release_gate/p36_media_robustness_agent5.py --repo-root <p36_3a01b23> --label p36_agent54_3a01b23_unpatched --out analysis/ps4/p36/agent5_media_robustness_p36_unpatched.json`:
   - `PASS [control] selftest_py: rc=0 passed=116 total=116`
   - `PASS [control] probe_run_selftest: rc=0 summary={'checks': 18, 'passed': 18, 'failed': 0}`
   - `PASS [control] real_media_positives_accepted: 21/21 accepted`
   - `PASS [control] synthetic_fixture_builders_accepted: 7/7 accepted`
   - `PASS [control] e2e_valid_run_evaluate_pass: manifest_rc=0 evaluate_rc=0 overall=pass summary={'pass': 10, 'fail': 0, 'pending': 0, 'total': 10}`
   - `controls=5/5 pass`, `probes_rejected=6/17 open=11`, `VERDICT EXTENSIONS_OPEN controls=5/5 rejected=6/17 exit=2`; open probes: `ext_webm_live_truncated_500`, `ext_webm_live_truncated_last_byte`, `ext_webm_live_cluster_id_only`, `ext_webm_live_cluster_size_overflow`, `ext_webm_unknown_size_cluster`, `ext_mp4_moov_1byte_payload`, `ext_mp4_ftyp_empty_payload`, `ext_png_invalid_filter_byte`, `ext_png_palette_missing_plte`, `ext_jpeg_empty_entropy_scan`, `ext_e2e_webm_truncated_video_gate`.
   - `device_run_sha256=35c783eadc98ea5e2770d2a72774a9aa06e3d899c0d23a1189dfc103eed8904f`, `selftest_sha256=a873cde640341eb6ae79afe217548cdcb863edb2a06e740ee15f5ff3bafaa822`.
3. Same verifier `--repo-root <p36_3a01b23 + proposal patch>`: `controls=5/5 pass`, `real_media_positives=21`, `probes_rejected=17/17 open=0`, `VERDICT HARDENED controls=5/5 rejected=17/17 exit=0`; `device_run_sha256=6c3673c06369cfb88771a6b9866f880fd917b9edc930b4eda58139e01e863e20`, `selftest_sha256=706abb73000a39a055659125ab07320ff0a70a414be01a769bf6567b6bfc3388`. Observation recorded: `evaluate_rc=0 overall=pass video=pass evidence=['captures/video.png']` for H3-K.
4. Patched worktree direct checks: `python -m py_compile scripts/ps4/device/device_run.py scripts/ps4/device/selftest.py` exit 0; `python scripts/ps4/device/selftest.py` -> `SELFTEST 116/116 checks passed` exit 0; `python scripts/ps4/device/probe_run.py selftest --json` -> `ok=true`, `checks=18 passed=18 failed=0`, `network_attempted=false` exit 0.
5. Agent-16 independent verifier (`origin/agent-16/help-p36:tools/ps4/release_gate/p36_hardening_verify_agent16.py`, extracted to temp) `--repo-root <p36_3a01b23 + proposal patch>` -> `VERDICT FIXED core_rejected=18/18 extended_rejected=5/6 controls=6/6`, exit 0; HARDEN-1 6/6, HARDEN-2 6/6 (5 core + 1 extended), HARDEN-3 7/7 core + 4/5 extended, open extended only `H3-K_invalid_mp4_next_to_valid_png_ext`; output JSON `analysis/ps4/p36/agent5_agent16_rerun_on_patch_proposal.json` sha256 `b5f08fb5...`.
6. `python tools/ps4/release_gate/p36_p82_overlay_agent5.py --repo <repo> --label p36_agent5_overlay --out analysis/ps4/p36/agent5_p82_overlay.json`:
   - `[p82_alone] marker_selftest=118/118 rc=0 validate_spec=16pass/0fail ok=True`
   - `[p36_alone] selftest=116/116 rc=0 probe_run_ok=True`
   - `[p36_p82_unpatched] marker_selftest=105/118 rc=1 validate_spec=14pass/2fail ok=False selftest=116/116 rc=0 probe_run_ok=True`
   - `[p36_p82_with_p82_patch] marker_selftest=118/118 rc=0 validate_spec=16pass/0fail ok=True selftest=116/116 rc=0 probe_run_ok=True`
   - `[p36_p82_with_both_patches] marker_selftest=116/118 rc=1 validate_spec=15pass/1fail` (only stale anchor `STALE-15` line 962; fixture checks pass), selftest 116/116, probe_run ok
   - `checks={"p36_alone_green": true, "p36_p82_both_patches_only_stale_anchor": true, "p36_p82_with_p82_patch_green": true, "p82_alone_green": true}`, `VERDICT GREEN exit=0`.
   - Supplementary anchor-refresh check (both patches applied, `analysis/ps4/device_markers.json` `STALE-15` line 962 -> 1025): marker selftest 118/118 rc=0, validate-spec 16 pass / 0 fail.
7. `python -m py_compile tools/ps4/release_gate/p36_media_robustness_agent5.py tools/ps4/release_gate/p36_p82_overlay_agent5.py` -> exit 0; both tools are pure ASCII (0 non-ASCII bytes).

### Hardware gate status (unchanged; no console evidence)

PASS **0** / PENDING **12** / FAIL **0** — no PS4/GoldHEN console or usable fpPS4 is available from this helper session; no hardware evidence was produced or modified:

| # | Gate | Status |
| ---: | --- | --- |
| 1 | Boot / startup milestones (`boot`) | PENDING |
| 2 | GNM first-light (`gnm_firstlight`) | PENDING |
| 3 | 2D UI first render (`ui_2d`) | PENDING |
| 4 | Audio output (`audio`) | PENDING |
| 5 | Video playback (`video`) | PENDING |
| 6 | DualShock 4 input (`pad`) | PENDING |
| 7 | Saves (`saves`) | PENDING |
| 8 | Telemetry and fatal path (`telemetry_fatal`) | PENDING |
| 9 | On-console CLI (`console_commands`) | PENDING |
| 10 | Console and workstation cleanup (`cleanup`) | PENDING |
| 11 | Evidence manifest | PENDING (tooling verified) |
| 12 | Workflow evaluation | PENDING (offline PASS) |

## Handoff / Next steps

1. **Owner `agent-54` / integrator:** decide whether to land `tools/ps4/release_gate/patches/p36_agent5_media_hardening.patch` on `agent-54/p36` (applies cleanly to `3a01b23`; selftest 116/116, probe_run 18/18, agent-16 18/18 core + 6/6 controls, real media 21/21, structural probes 17/17). If landed, update the owner `reports/tasks/p36.md` line anchor note and tell agent-32 the new `STALE-15` line (1025 for the exact patch).
2. **`agent-32` / p82 + integrator:** apply `tools/ps4/release_gate/patches/p82_agent5_fixture_compat.patch` (fixtures + `STALE-15` 588 -> 962) before/with merging p82 on top of p36; re-run `marker_selftest.py` (expect 118/118) and `device_markers.py validate-spec` (expect 16/16). If the p36 hardening patch is also accepted first, refresh `STALE-15` 962 -> final line (1025) and re-run.
3. **Optional hardening follow-ups (not required for p36 DONE):** (a) H3-K — make `_marker_evaluate` fail when any candidate matching a subsystem's capture patterns is structurally invalid, instead of passing on any one valid capture; confirm against p82 fixtures before changing; (b) bind `run_record.json`/manifest SHA-256 externally so profile flag tampering cannot re-sign weaker evidence; (c) exercise symlink escape handling on a non-Windows host (owner residual).
4. **Real hardware run (BLK-HW-01/BLK-EMU-01 remain open):** when a GoldHEN PS4 is reachable, pull real `captures/` outputs and run the structural validators against actual PS4 screenshots/video; if a legitimate capture is rejected, capture its header/chunk layout and relax only with evidence. Do not mark any gate PASS without console evidence.

Branch: `agent-5/help-p36`; helper report path: `reports/helpers/p36-agent-5.md`; delivery via `python bin/ps4-git.py deliver 5 p36 ...`; board `helper-done` follows validation.
