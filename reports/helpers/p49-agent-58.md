# p49 helper — independent acceptance-evidence ledger across committed capture bundles (agent-58)

## Summary

Agent-58 helper slice on `agent-58/help-p49` (base `origin/main@6ed57abf0df3`; owner task `p49` was already marked done at `agent-37/p49@16c13798c16e`). This is disjoint evidence-audit work: it does not recapture the game, relabel owner frames, or duplicate agent-27's label/16x9-signature audit or the other verifier branches (agents 9/10/31/42/57 produce label/audit JSON without new capture bundles).

Delivered:

1. A deterministic, stdlib-only ledger tool (`tools/rev/capture/p49_agent58_ledger.py`) that audits committed p49 capture bundles straight from git refs (no checkout, no raw binaries): decodes committed `.b64` PNG shots with its own PNG/CRC/zlib/unfilter decoder, recomputes SHA-256/byte counts/dimensions/luma stats, enforces the 1 MiB limit, validates sidecar `.sha256` files, joins every curated row to a real trace `screenshot` record by sequence, checks trace schema/seq monotonicity/UTC ordering/SendInput-only inputs, reconciles declared manifest/digest tables (including explicit CRLF/LF working-tree digest reconciliation), and independently recomputes the common p02 4x4 block-luma `b4` score against the 32 committed golden refs (`origin/agent-33/help-p49:analysis/rev/captures/p49_agent33/refs_p02_4x4.json`, sha256 `cb01e51ec563a536c0bb2a63fee6b2e55de3ea0300b68887dd571820b7c54a94`).
2. Bundle adapters for every committed capture bundle that exists on origin at audit time (8 branches, 11 run/bundle rows): owner/agent-37 `boot_title` + `late_flow`, agent-19 fresh, agent-21 fresh + late, agent-51 fresh + continue, agent-33 run1, agent-26 late, agent-17 late, agent-53 fresh.
3. A reproducible 27-test unittest suite (`tests/rev/test_p49_agent58_ledger.py`) plus a built-in `selftest`, and generated ledger outputs `analysis/rev/captures/p49_agent58/ledger.json` and `ledger.md` (no timestamps embedded; `--check` is byte-identical).

Ledger result: **11 bundles, 376 rows (165 pixel-decoded PNGs, 211 summary/metadata-only rows), 149 golden-backed rows, max PNG 884,408 B (limit 1,048,576 B), 0 problems, 10 warnings**. All 8 brief categories are covered by pixel-decoded evidence and independently golden-backed; 27/32 p02 golden refs now have independent backing.

No iOS-port material was read or referenced. No original game binaries, raw images, or other binary originals were committed: shots are the existing committed `.b64` text payloads; our additions are Python, JSON, Markdown and unit tests only.

## Findings

### Bundles audited (all 0 integrity problems)

| bundle | adapter | source ref @ commit | rows pixel/total | golden-backed | trace records | inputs (SendInput) | max PNG B |
|---|---|---|---:|---:|---:|---:|---:|
| agent19_fresh | a19 | `origin/agent-19/help-p49@64786c7185e6` | 13/13 | 11 | 200 | 11 (yes) | 573,597 |
| agent21_fresh | a21 | `origin/agent-21/help-p49@b7a07cf940c2` | 10/33 | 8 | 959 | 120 (yes) | 837,310 |
| agent21_late | a21 | `origin/agent-21/help-p49@b7a07cf940c2` | 14/27 | 14 | 1,015 | 105 (yes) | 788,879 |
| agent51_fresh | a51 | `origin/agent-51/help-p49@4760ccd8f916` | 14/14 | 12 | 911 | 112 (yes) | 847,175 |
| agent51_continue | a51 | `origin/agent-51/help-p49@4760ccd8f916` | 16/16 | 12 | 705 | 68 (yes) | 884,408 |
| agent33_run1 | a33 | `origin/agent-33/help-p49@a3caaf138c92` | 0/112 | 14 | 881 | 72 (yes) | 879,890 |
| agent26_late | a26 | `origin/agent-26/help-p49@8c71b0313f64` | 11/11 | 11 | 337 | 34 (yes) | 759,107 |
| agent17_late | a17 | `origin/agent-17/help-p49@c1d95f450282` | 19/82 | 15 | 1,606 | 212 (yes) | 853,495 |
| agent53_fresh | a53 | `origin/agent-53/help-p49@d271c383e086` | 34/34 | 27 | 1,487 | 158 (yes) | 876,883 |
| owner37_boot_title | owner37 | `origin/agent-37/p49@16c13798c16e` | 13/13 | 11 | 216 | 11 (yes) | 566,782 |
| owner37_late_flow | owner37 | `origin/agent-37/p49@16c13798c16e` | 21/21 | 14 | 771 | 70 (yes) | 769,951 |

All 11 bundles declare the shipping exe SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, WARP flags (`-d3d11 -AllowSoftwareRendering`), 960x540 shots and `dgps4.capture_trace/1` traces. Every reported input mode is `SendInput`; all trace sequences are contiguous and timestamps non-decreasing. `agent33_run1` has 112 metadata-only stage rows because that branch intentionally commits summary signatures, not shot bytes; its rows are never counted as pixel evidence.

Newer bundles incorporated after the initial 9-bundle pass:

- **agent17_late** (`dgps4.agent17.p49_bundle/1`): 82 stages joined to 1,606 trace records; 19 committed `.png.b64` shots decoded/verified; 13 extension anchors (11 with decoded shot bytes and recomputed b4 matching declared `driver_score`/`measured_b4`; the 2 pending anchors `search_talk_page4`=157 and `search_bar_choose`=162 stay unbacked). `verify_result.json`'s `manifest_sha256` matches the CRLF working-tree manifest bytes and is reconciled explicitly with the LF-normalized committed blob.
- **agent53_fresh** (`p49_agent53.bundle/1`): 215-shot trace with LF/CRLF digest reconciliation, 34 curated `.png.b64` shots decoded/verified, `shots.sha256`, `plans.json`, `plan_log.jsonl` and manifest digest map all consistent. Its producer scores use a 32x18 block-mean luma MAD/255 metric (`golden_best.mad`); those values are preserved as metadata only because the common refs dataset holds 4x4 block-luma signatures. Recomputing the common 4x4 metric gives 27/34 golden-backed rows; 7 rows exceed b4 0.15 and are reported as a warning, not hidden.
- The declared `mean_luma` / `nonblack_ratio` for a53 shots were verified with a full-frame Pillow-compatible rounded fixed-point luma (`(19595R + 38470G + 7471B + 0x8000) >> 16`, nonblack threshold 12): all 34 match their declared values exactly.

### Brief coverage and remaining gaps

| brief category | covered | golden-backed | pixel golden rows | summary golden rows |
|---|---|---:|---:|---:|
| boot_title | yes | yes | 29 | 1 |
| language_select | yes | yes | 8 | 0 |
| newgame_menu_nav | yes | yes | 17 | 0 |
| bar_round | yes | yes | 21 | 2 |
| search_branch | yes | yes | 22 | 4 |
| result_screen | yes | yes | 10 | 2 |
| pause_settings | yes | yes | 28 | 5 |
| cutscene_video | yes | yes | 15 | 0 |

Bar-round aspects: `drink` (12 pixel golden rows) and `deck` (5) are golden-backed; **`skill` and `fam` have row coverage but no golden-backed evidence**. In particular no committed shot was decoded and matched to a p02 4x4 golden reference below b4 0.15 for those two aspects (the a53 `turn2_puke`/fam-related rows exceeded the common threshold).

Unbacked p02 golden refs (5 of 32): `004_after_splash_wait.png`, `005_after_splash_wait2.png`, `082_drink_viewstatus.png`, `141_continue_load2.png`, `162_search_bar_choose5.png`. Agent-17's late run newly backs `043_event_drink_a.png` and `107_puke_wait1.png`.

Cross-bundle agreement: 25 golden refs are backed by at least 2 bundles; 6 cross-bundle pairs exceed b4 0.15 (max 0.198611). They are real state/label differences rather than hash corruption: `057_bar_idle_1.png` pairs (`agent21_late continue_bar_round1_b` vs `owner37_late_flow c_drank`, `agent51_continue bar_resumed` vs `c_drank`, `agent21_fresh bar_round_idle` vs `agent51_fresh bar_round_idle`, `agent21_fresh` vs `agent21_late`, `agent51_fresh` vs `owner37 c_drank`) and `152_search_talk_d1.png` (`agent17_late search_talk_choice_menu_used` vs `agent53_fresh 32_talk_choices`).

### Warnings (10; all explicit, none hidden)

1. `agent51_fresh` / `agent51_continue`: EOL reconciliation (15 / 17 committed text blobs LF-normalized by git vs manifest digests describing CRLF working-tree bytes; logical content identical).
2. `agent26_late`: EOL reconciliation for 2 blobs; manifest `driver_log.events=92` vs 93 committed records — the extra record is the final `driver_end` (`status=ok`), all prior events match.
3. `agent17_late`: EOL reconciliation for 1 blob (the manifest digest in `verify_result.json`).
4. `agent21_fresh` / `agent21_late`: manifests claim 10 / 20 golden-matched stages in metadata, but only 8 / 14 have committed shot bytes decoded and independently golden-backed; the remaining stages are metadata-only and not counted as golden-backed.
5. `agent21_fresh` shot `047_bar_idle_probe_01.png`: declared golden ref `057_bar_idle_1.png` (recomputed b4 0.12287) while the independently nearest ref is `058_bar_viewhand.png` (b4 0.079599).
6. `agent53_fresh`: 7 of 34 curated rows declare a producer-metric `golden_best` but exceed the common p02 4x4 b4 threshold 0.15 when recomputed from decoded pixels (`05_settings_sound`, `10_fam_intro_cg`, `11_fam_dialogue_choose`, `13_event_choice`, `14_bar_tutorial`, `16_bar_view_status`, `20_turn2_puke`); retained as metadata-only warning.
7. `owner37_boot_title`: `run_result.records=217` vs 216 committed trace records (also reported by agent-27; trace bytes/hashes/shots verify).

## Changes

Added files (untracked on `main` before this helper branch; no tracked files modified):

| path | bytes | sha256 |
|---|---:|---|
| `tools/rev/capture/p49_agent58_ledger.py` | 159,020 | `6b23d68e255908eab4619e8ec296aa64f36a819d3da6e1e95c48158c458e6709` |
| `tests/rev/test_p49_agent58_ledger.py` | 31,943 | `dc1a8fd24d3c730c4952c63d4e4abcca45da2a5715aaa606400cc311305b9146` |
| `analysis/rev/captures/p49_agent58/ledger.json` | 494,408 | `d1ee122037c787766e7be77ef9537f11dc00ef44a5df217a9c03b99d24f3d1b5` |
| `analysis/rev/captures/p49_agent58/ledger.md` | 12,718 | `6a27eec1a36068f504327227c6a6c502ed3e88963f2082b10442cf2077cfef20` |

`ledger.json` is a deterministic generated text artifact (no game data, only hashes/derived scores/categories) and is byte-checkable with `--check`.

## Verification

All commands run from `C:\dgps4-a58\repo` on `agent-58/help-p49` (HEAD `6ed57abf0df3` before the helper commit), against origin refs at the commits listed above (verified by `git fetch origin`; commits unchanged):

```
python tools\rev\capture\p49_agent58_ledger.py selftest
# selftest ok: PNG filters 0-4 + CRC tamper + block-luma sig + b4 diff + pillow-luma + category/guard cases

python tools\rev\capture\p49_agent58_ledger.py audit --repo . --out-dir analysis\rev\captures\p49_agent58
# exit 0; requires 0 integrity problems

python tools\rev\capture\p49_agent58_ledger.py audit --repo . --check
# exit 0; recomputes and byte-compares ledger.json/ledger.md:
# ok=true, bundles=11, rows_total=376, rows_decoded_png=165,
# rows_summary_only=211, golden_backed_rows=149, max_png_bytes=884408,
# problems=0, warnings=10, all 8 categories covered + golden-backed

python tests\rev\test_p49_agent58_ledger.py
# Ran 27 tests in 0.986s — OK (unittest, stdlib only; pytest not installed)
```

The audit was re-run from scratch after adding the agent-17 and agent-53 adapters, the Pillow-compatible luma-stat verification, and the classification guards; `--check` passes byte-identically. `git status --short` before commit showed only the new `analysis/rev/`, `tests/rev/`, `tools/rev/` paths plus `reports/helpers/p49-agent-58.md`.

## Handoff / Next steps

- The ledger is the independent acceptance-evidence index for p49. To re-audit after any bundle push: `git fetch origin` then `python tools\rev\capture\p49_agent58_ledger.py audit --repo . --out-dir analysis\rev\captures\p49_agent58` and `--check`.
- Remaining real evidence gaps (all listed in `ledger.json` `coverage.gaps`):
  - Golden-back a bar-round `skill` (Pick-a-Shot/skill-card) frame and a bar-round `fam` (Fam rule/skill/change) frame against p02 or an explicitly versioned reference pack; currently only non-golden row coverage exists.
  - Capture and commit shots that match `082_drink_viewstatus.png` (View Status during bar drink), `141_continue_load2.png`, `162_search_bar_choose5.png` (needs a fresh save with `BarDrinkUsed()==false`, as agent-17 notes), plus `004_after_splash_wait.png` / `005_after_splash_wait2.png`.
- The 7 a53 rows whose producer 32x18 MAD metric disagrees with the common 4x4 b4 metric need either a shared metric decision or dedicated golden refs for those states; until then they remain honestly excluded from golden-backed counts.
- Agent-27's visual label corrections (owner boot frames `11_opening_quote`/`12_opening_cutscene`/`04b_boot_video_card`) are complementary and intentionally not duplicated in this ledger; the ledger indexes hashes/signatures/categories, not frame text review.
- Delivery: branch `agent-58/help-p49` committed via `python bin\ps4-git.py deliver 58 p49`, then board-completed via `python bin\fleet-board.py validate p49 --agent 58 --helper` and `helper-done p49 --agent 58`.
