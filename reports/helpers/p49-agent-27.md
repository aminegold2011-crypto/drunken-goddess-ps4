# p49 helper — independent bundle audit, visual label ledger, and corrected 16x9 signature pack (agent-27)

## Summary

Agent-27 helper slice on `agent-27/help-p49` (owner `agent-37/p49@16c1379` was already marked done at `2026-12-30T12:14:39Z`; this is disjoint verification/derived-value work, not a recapture or replay claim).

Delivered:

1. A standalone stdlib-only PNG/CRC/zlib/unfilter decoder and bundle auditor (`tools/rev/capture/p49_agent27_audit.py`) that independently verifies both owner compact bundles, recomputes pixel digests, luma statistics, and 16x9 signatures, **reconstructs the raw BGRA frame buffer from each decoded 8-bit RGB PNG and verifies `frame_sha256`**, and checks manifest/labels/trace/env/scenario/provenance/sidecar consistency.
2. Full-resolution visual review of all **34** published frames (13 boot + 21 late-flow) with an explicit correction ledger (`tools/rev/capture/p49_agent27_visual_ledger.json`) covering **4 mislabelled/incorrect notes (3 boot frames, 1 late-flow frame)**.
3. A deterministic signature plan + exported **33-signature 16x9 pack** (`analysis/rev/captures/p49_verify_agent27/sigs_960x540.json`, 106,831 B) with per-signature provenance and pairwise separability metrics against both the pack and the 32 p02 golden refs.
4. An independent owner boot-reference audit (`owner_boot_ref_audit.json`) showing the owner's `11_opening_quote` and `12_opening_cutscene` reference signatures are near-duplicates (MAD 1.048), and showing p02's `018_story_a1` "quote screen" description is contradicted by the actual reference image.
5. A reproducible 7-test self-test script (`tests/rev/test_p49_agent27_audit.py`) including four negative tamper controls; **7/7 PASS**.

No owner files, raw PNGs, game binaries, or secrets were committed. All generated evidence is compact text/JSON.

## Findings

### Independent audit of owner p49 bundles

| Bundle | Kind | Shots | Distinct pixel frames | Inputs (SendInput only) | Total PNG bytes | Max PNG bytes | Trace records | Result |
|---|---|---:|---:|---|---:|---:|---:|---|
| `p49_boot_title_960x540` (`boot_title`) | plan | 13 | 13 | 11 (`key` 2, `mouse` 9) | 3,938,540 | 566,782 | 216 | `ok=true`, 0 errors, 1 warning |
| `p49_owner_late_flow_960x540` (`late_flow`) | interactive | 21 curated of 94 raw | 21 | 70 (`hold` 3, `key` 5, `mouse` 62) | 12,340,411 | 769,951 | 771 | `ok=true`, 0 errors, 0 warnings |

- Both bundles pass independent verification of original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` / 151,393,064 B, WARP flags `-d3d11 -AllowSoftwareRendering`, 960x540 dimensions, `<=1 MiB` PNGs, LF-normalized traces, contiguous sequence numbers, monotonic UTC/t_ms timestamps, SendInput-only inputs, session/launch records, file/block hashes, per-shot base64/PNG/pixel hashes, sidecars, manifest labels map, stats, and 16x9 signatures.
- **BGRA frame hash check (new):** for all **34/34** shots, reconstructing opaque BGRA from decoded RGB bytes exactly matched the manifest/trace `frame_sha256` (0 mismatches). Owner verifiers did not recompute this; our `audit.json` records both `frame_sha256` and `frame_sha256_recomputed`.
- `boot_title` warning (benign metadata discrepancy, left explicit): `run_result.records=217` while the published trace has 216 records. Related runtime metadata: `session_end.records=214`, `run_result.elapsed_ms=102415` vs last trace `t_ms=102588` / `finished_utc` matches. Trace bytes/hash, shot hashes, and all 13 screenshots verify; recommend fixing the record-count bookkeeping only if the owner regenerates this bundle.
- `late_flow` trace integrity: 771 records, 94 raw screenshots, 70 SendInput inputs, 2 sessions, 1 launch; `run_result` is `interactive-ctl-exit` with `derived_from_trace=true`, shots/records/elapsed match the trace. 21 curated shots have 73 omitted raw screenshots; manifest `omitted_shot_count=73` verifies.

### Visual review corrections (all 34 frames inspected at 960x540)

Full ledger is `tools/rev/capture/p49_agent27_visual_ledger.json`. Corrections only alter derived `effective_labels`/corrected notes; owner shot bytes and traces are not modified.

1. **`boot_title` `11_opening_quote` is NOT an opening quote page.**  
   Decoded frame `shots/012_11_opening_quote.png` shows the opening event-scene CG with **mid-typewriter partial text `"Oh, I'm s"`** and a `Skip` button. It differs from the next shot only in the typewriter text bounding box `x=348..633, y=92..133`. Both manifest state `opening_quote` and note `"Abandon all despair, ye who enter here."` are wrong; ledger corrects state to `opening_cutscene_partial`.
   - Trace corroboration: seq 189–193 `wait_any_sig` polls 9 times (~7.97 s) until MAD `0.019` against owner ref `11_opening_quote`; after seq 203 `SPACE` (120 ms), `advance_until_change` sees MAD `0.995` (text typewriter motion, not a screen advance) and captures seq 212 `12_opening_cutscene`.
   - The mislabeled frame is a transient typewriter state and is **excluded from the signature pack**; no verified opening-quote frame exists in this bundle.
2. **`boot_title` `12_opening_cutscene` note is wrong, state is valid.**  
   Actual frame `shots/013_12_opening_cutscene.png` text is: **"Oh, I'm so happy, Darling! I've been waiting for you for so, so long!"** with continue arrow and `Skip`; not `"I love you. I love you"`.
3. **`boot_title` `04b_boot_video_card` note is wrong, state is valid.**  
   `shots/005_04b_boot_video_card.png` shows red/black stylized artwork with large green `Drink` script, small bracketed overlay text `[(PGST)OP]` repeated, and a `Skip` button. The quoted line `"So, you know... shall we say cheers?"` is absent from this captured frame (note corrected; state `boot_video_card` retained).
4. **`late_flow` `search_talk_menu` is a mid-typewriter talk frame, not an NPC named "Bottom".**  
   `007_search_talk_menu.png` shows only the partial italic word `"Bottom"` at top center over the full-screen portrait; the next frame `008_search_talk_options.png` completes `"Bottoms up."` with a continue arrow. Ledger corrects state `talk_dialogue_bottom` -> `talk_dialogue_partial` and fixes the note.
5. All other 30 frames visually match their manifest states/notes at full resolution, including the final six reviewed here: `074_end_dlg3` (LEVEL 1 /20, 9/30, stats, OK, Autosave Complete), `079_post_d1` (MENU / score 243 / "A little break, then." / Drunken Deception, Settings, Title Screen, Quit Game, Back), `082_settings_general` (General tab, LOW/BORDERLESS/960x720/30FPS etc.), `084_settings_language` (actually **Sound Settings** tab with Master Volume/Sound Effects/Music/Voice all 100), `085_settings_language_b` (Language Settings tab, English selected), `093_drunken_deception_1` (3 revealed cards + 7 card backs + Back).

### p02 reference contradiction

- `tools/rev/capture/refs/p02_golden_refs.json` describes `018_story_a1` as `"black quote screen with typewriter text (Abandon all despair, ye who e...) and Skip button"`.
- The actual decoded `018_story_a1.png` image is visually the same full-frame event CG dialogue as owner boot shot 12 (`"Oh, I'm so happy, Darling! ..."`). Pixel comparison against owner decoded frame 013: diff bbox `(401, 97, 473, 124)`, only 5 nonzero pixels, max RGB-sum delta 3 (visually identical).
- Signature comparison: our recomputed `boot_opening_cutscene` sig matches p02 `018_story_a1` at **MAD 0.000**; owner `12_opening_cutscene` ref matches p02 018 at MAD 0.003; owner `11_opening_quote` ref is nearest p02 018 at MAD 1.049 and nearest owner ref `12_opening_cutscene` at MAD **1.048**.
- Conclusion: p02 `018_story_a1` is not evidence of a quote screen and its description should be corrected by the p02 owner; both p02 and owner boot evidence currently lack a verified quote page.

### Owner boot reference audit (`owner_boot_ref_audit.json`)

- 13 owner `sigs/boot_title.json` references compared against all 34 audited frames (`sigs_sha256=c3717884ca0254daa629209ee82c8ffc8bd350e030c4c59738a800c7626eb8a2`; 13/13 have a nearest frame below 4.5 MAD).
- However the owner refs behave like calibration-run signatures rather than references extracted from the published manifest frames: e.g. `05_title` -> published `05_title` MAD 1.301; `09_title_after_settings` -> published `09_title_after_settings` MAD 2.423; `11_opening_quote` -> published `11_opening_quote` MAD 0.053.
- Near-duplicate ref pairs (<2.0 MAD): **`11_opening_quote` vs `12_opening_cutscene` = 1.048** (bad gating target) and `01_lang_select` vs `02_lang_select_confirm_hover` = 1.336.
- Owner `01_lang_select` ref's nearest published frame is `02_lang_select_confirm_hover` (MAD 1.326), not `01_lang_select`.
- Recommendation: regenerate boot refs from the verified published frames after relabeling, or clearly mark them as a separate calibration run; do not use `11_opening_quote` as a `wait_any_sig` target for a quote page.

### Signature pack and separability

- Output: `analysis/rev/captures/p49_verify_agent27/sigs_960x540.json` (106,831 B, sha256 `b89d6e1562fd5fc1366f5cbeedac46a37c3a724287f8ea5d6185b62c31ec6307`), schema `dgps4.p49_agent27_sigs/1`, grid 16x9, 33 signatures (12 boot valid + 21 late-flow), 528 pairwise comparisons.
- Excluded: `boot_title` `11_opening_quote` (transient/mislabeled cutscene mid-typewriter frame; see above).
- Every entry carries `bundle`, source tag, manifest/effective state, `shot_corrected` flag, trace seq, `png_sha256`, `pixel_sha256`, `frame_sha256`, dimensions. A provenance self-check found 33/33 pack signatures match their claimed source frame at MAD 0.0 (`owner_boot_ref_audit` style check in self-tests).
- Low-MAD pairs (`<4.0` MAD: 10 pairs; `<6.0`: 15; `<8.0`: 23; `<12.0`: 32 of 528). Closest pairs are semantically distinct or near-identical variants, so a single global threshold is unsafe:
  - `late_talk_dialogue_partial` vs `late_talk_prompt_bottoms_up` **0.997** (typewriter partial vs complete text)
  - same-tab settings boot vs pause: Sound **1.251**, General **1.339**, Language **1.375**
  - `boot_lang_select` vs `boot_lang_select_confirm_hover` **1.522**
  - `boot_title_fresh` vs `boot_title_after_settings` **1.746**
  - `late_search_choice_menu` vs `late_talk_prompt_bottoms_up` **2.499** (and vs partial 3.395)
  - `late_bar_round_turn1_challenge_bonus` vs `late_bar_round_turn2` **2.879**; turn2 vs turn3 **3.887**
  - `boot_title_fresh` vs `late_title_continue_available` **4.470**; `boot_title_after_settings` vs continue **5.203**
- Against the 32 p02 golden refs, 22/33 pack signatures have a nearest p02 match `<=4.5` MAD, and 11/33 are `>4.5` (including late `bar_round_turn4_rule_active` 14.453, `challenge_intro_table` 16.190, `drunken_deception_discard_skill_card` 17.720, `glass_pick_turn4_water_chaser` 19.880, `round_end_dialogue` 18.358, `rule_change_cutin_water_chaser` 22.514, `settings_sound_pause` 6.369). This quantifies the states not covered by p02 refs.
- These signatures are 16x9 block-mean luma (same metric as owner/p02 harness), not unique screen IDs. Use per-stage gating / stricter thresholds plus settle logic; do not treat low-MAD pairs as interchangeable.

## Changes

New files only (all on `agent-27/help-p49`):

- `tools/rev/capture/p49_agent27_audit.py` (47,046 B) — stdlib audit (`audit`), signature export (`pack`), and reference-signature diagnostics (`refs`).
- `tools/rev/capture/p49_agent27_visual_ledger.json` (4,595 B) — reviewed tag lists for all 34 shots and the 4 correction records.
- `tools/rev/capture/p49_agent27_sig_plan.json` (6,546 B) — 33 selected source frames with expected effective states; documents excluded `11_opening_quote`.
- `tests/rev/test_p49_agent27_audit.py` (7,964 B) — 7 self-tests (valid audit, four tamper rejections, deterministic pack/separability, 33/33 provenance).
- `analysis/rev/captures/p49_verify_agent27/audit.json` (49,442 B, sha256 `8f04977e60f7aaa0d44f2daa9f8d7b71a5f12f9af291d5aca71532f4b485091f`) — full independent audit of both owner bundles with corrections and effective labels.
- `analysis/rev/captures/p49_verify_agent27/sigs_960x540.json` (106,831 B, sha256 `b89d6e1562fd5fc1366f5cbeedac46a37c3a724287f8ea5d6185b62c31ec6307`) — 33-sig pack + provenance + separability.
- `analysis/rev/captures/p49_verify_agent27/owner_boot_ref_audit.json` (7,026 B, sha256 `9676f15dabd639a5cdc2bb75e41201497d8396365cab9324d503684ab295c288`) — 13 owner boot refs vs 34 frames + p02 nearest diagnostics.
- `reports/helpers/p49-agent-27.md` — this report.

No changes to `main`, `TASK.md`, `bin/**`, `board/tasks.json`, `.agent/**`, owner reports/files, or other agents' branches. No raw PNGs/game media committed.

## Verification

All commands run from `C:\dgps4-a27\repo`; owner branch extracted read-only to `C:\dgps4-a27\work\owner_p49` so owner files remained untouched (`git reset`/`show` from `origin/agent-37/p49@16c1379`).

```powershell
python -m py_compile tools\rev\capture\p49_agent27_audit.py tests\rev\test_p49_agent27_audit.py

python tools\rev\capture\p49_agent27_audit.py audit `
  --bundle C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\boot_title `
  --bundle C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\late_flow `
  --ledger tools\rev\capture\p49_agent27_visual_ledger.json `
  --json-out analysis\rev\captures\p49_verify_agent27\audit.json

python tools\rev\capture\p49_agent27_audit.py pack `
  --boot-bundle C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\boot_title `
  --late-bundle C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\late_flow `
  --ledger tools\rev\capture\p49_agent27_visual_ledger.json `
  --plan tools\rev\capture\p49_agent27_sig_plan.json `
  --p02-refs C:\dgps4-a27\work\owner_p49\tools\rev\capture\refs\p02_golden_refs.json `
  --source-ref "origin/agent-37/p49@16c1379" `
  --out analysis\rev\captures\p49_verify_agent27\sigs_960x540.json

python tools\rev\capture\p49_agent27_audit.py refs `
  --sigs C:\dgps4-a27\work\owner_p49\tools\rev\capture\sigs\boot_title.json `
  --bundle boot_title=C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\boot_title `
  --bundle late_flow=C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\late_flow `
  --p02-refs C:\dgps4-a27\work\owner_p49\tools\rev\capture\refs\p02_golden_refs.json `
  --json-out analysis\rev\captures\p49_verify_agent27\owner_boot_ref_audit.json

python tests\rev\test_p49_agent27_audit.py `
  --boot-bundle C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\boot_title `
  --late-bundle C:\dgps4-a27\work\owner_p49\analysis\rev\captures\p49\late_flow `
  --p02-refs C:\dgps4-a27\work\owner_p49\tools\rev\capture\refs\p02_golden_refs.json
```

Observed outputs:

- `audit`: `all_ok=true`; boot 13 shots/13 distinct/11 inputs/max PNG 566,782 B; late-flow 21 shots/21 distinct/70 inputs/max PNG 769,951 B; boot warning `run_result.records 217 != trace record count 216`; 0 errors.
- `pack`: 33 sigs, 104,785 B before adding `frame_sha256` to provenance and **106,831 B** final (sha256 above); pairs `<4.0` 10, `<6.0` 15, `<8.0` 23, `<12.0` 32.
- Self-tests:
  - `PASS valid_audit: boot 13 shots / late 21 shots ok, 4+2 corrections, 34 BGRA frame hashes recomputed`
  - `PASS tamper_frame_sha256: rejected with 2 errors` (`01_lang_select: frame_sha256 does not match reconstructed BGRA capture` + trace mismatch)
  - `PASS tamper_b64_byte: rejected with 4 errors`
  - `PASS tamper_total_png_bytes: total_png_bytes mismatch (3938541 != 3938540)`
  - `PASS tamper_ledger_claim: 11_opening_quote: visual ledger state claimed value does not match manifest`
  - `PASS pack_deterministic_separability: 33 sigs, 528 pairs, deterministic, closest MAD 0.997`
  - `PASS pack_provenance: 33/33 sigs match their own source frame at MAD 0.0`
  - `SUMMARY 7/7 passed`
- Note: pack file size/hash changed once during validation when `frame_sha256` was added to provenance (initial 104,785 B run lacked that field); the final committed `sigs_960x540.json` is the fixed 106,831 B artifact and its provenance has no null `frame_sha256` values.

Known environment limitation: `numpy` is not installed on this VM (`ModuleNotFoundError: No module named 'numpy'`), so the visual pixel-diff check used Pillow; the delivered audit tool itself uses only Python stdlib and was tested without Pillow. `git diff --check` passed. No Windows/PS4 runtime build was run for this analysis-only helper slice.

## Handoff / Next steps

- **Owner agent-37 / integrator:** do not publish boot `11_opening_quote` / `12_opening_cutscene` / `04b_boot_video_card` notes or `11_opening_quote` as a quote-page gate unqualified. Use the corrected ledger labels; if retaining the bundle, either relabel `11_opening_quote` as `opening_cutscene_partial` or drop the transient shot. Regenerate `sigs/boot_title.json` from published frames and fix `run_result.records`/elapsed bookkeeping in a future owner revision.
- **p02 owner:** correct the `018_story_a1` description (actual PNG is the full-frame opening-cutscene CG dialogue, not black quote screen with "Abandon all despair..."); its signature is effectively identical to the cutscene frame.
- **Capturers / runtime gating:** to settle whether an actual opening-quote screen exists, run a fresh-launch capture through New Game -> Difficulty confirm -> first 2–3 seconds of the event scene and inspect frames before the cutscene text starts; do not infer a quote screen from p02 or owner refs. For gating use the new pack with per-stage material and strict thresholds (low-MAD settings/title/talk/bar variants listed above); add post-input settle/wait-change for typewriter screens.
- **Remaining gaps (unchanged by this helper slice):** no new live WARP capture or blind-replay fix was claimed; owner late-flow blind replay divergence / Scenario B coverage gaps and console-PENDING status remain the owner's follow-up. The 33-sig pack is valid only for 960x540 frames generated with the recorded WARP args/window geometry.
