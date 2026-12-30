# p49 independent verification evidence — agent-42 (helper)

Compact evidence from an independent verification of the p49 original-runtime
capture tooling recovered by owner agent-37 (`tools/rev/capture/` on branch
`agent-37/p49`, read read-only from `C:\dgps4-a37\repo\tools\rev\capture` and
run from a copy in `C:\dgps4-a42\work\p49\owner37\capture`). No owner files are
duplicated or modified here.

- Tool: `tools/rev/capture/independent_audit.py` (stdlib only, shares no code
  with the owner's `pngpack.py` / `decode_evidence.py` / `validate_evidence.py`
  / `make_sig.py`). Self-tests: `tests/rev/test_independent_audit.py` (10 tests).
- Raw runs (PNGs, ~40 MB + ~37 MB) stay on VM a42 outside git:
  - `C:\dgps4-a42\work\p49\runs\boot_title_a` (1024x576, fresh launch)
  - `C:\dgps4-a42\work\p49\runs\boot_title_960x540` (960x540, fresh launch)
  - `C:\dgps4-a42\work\p49\runs\full_flow_a` (1024x576, fresh launch; raw)
  - `C:\dgps4-a42\work\p49\pub_full_flow_a` (published copy of `full_flow_a`;
    one PNG losslessly repacked below 1 MiB)
  - `C:\dgps4-a42\work\p49\owner37_boot_title` (copy of owner agent-37's
    working-tree `analysis/rev/captures/p49/boot_title` bundle at 07:3xZ)

## Files

| File | Purpose |
| --- | --- |
| `run_metadata.json` | Raw/committed SHA-256, sizes and line endings for every run (`trace.jsonl`, `result.json`, `pre_run.json`, `scenario.dsl`, manifest), plus the owner bundle's hash fields. `pre_run.json` is inline because it was written CRLF while `.gitattributes` normalizes `analysis/**/*.json` to LF. |
| `boot_title_owner_audit.json` | `independent_audit.py audit` of owner's working-tree `boot_title` bundle. **Fails with exactly 1 error:** `manifest pre_run_sha256 != pre_run.json`. |
| `boot_title_owner_labels.json` | Semantic label check of the same bundle against owner's `.sig` files (9/9 mapped screens match). |
| `boot_title_a42_audit.json` | Audit of my independent 1024x576 `boot_title.dsl` fresh-launch run: 9 screens, all checks OK. |
| `boot_title_a42_labels.json` | Label check of my run: 9/9 OK. |
| `boot_title_a42_960x540_audit.json`, `boot_title_a42_960x540_labels.json` | Same scenario via owner's `run_capture.py run --res 960x540`: 9 screens, audit OK, labels 9/9 OK. |
| `boot_title_cross_vm_compare.json` | Screen-by-screen owner(a37) vs a42 comparison (canonical RGB pixel diffs + 16x9 luma-grid MAD). |
| `full_flow_a42_published_audit.json` | Structural audit of my published `full_flow_a` run: 48 screens, 48 distinct canonical pixel digests, all hashes/metrics/manifest checks OK, max stored PNG 1,032,441 B. |
| `full_flow_a42_labels.json` / `.txt` | Semantic label check of `full_flow_a` against owner `.sig` files (`maps/full_flow_map.json`, `--ref-shot 36_level_result`): **14 failed labels / 26 checked**; shots 23..48 are the same stuck screen. |
| `full_flow_a42_trace.jsonl`, `full_flow_a42_result.json` | Verbatim trace/result of the fresh-launch full_flow run (status `ok`, 308 steps, 452 trace events, 122 inputs, 11 optional sync timeouts). |
| `boot_title_a42_trace.jsonl`, `boot_title_a42_result.json`, `boot_title_a42_960x540_trace.jsonl`, `boot_title_a42_960x540_result.json` | Verbatim trace/result of the two boot_title runs. |
| `maps/*.json` | Explicit shot -> `.sig` maps used with `--map-file` (only shots whose expected screen has a stable signature). |

## Reproduce the checks

Paths below assume the raw runs exist on a42 (or replace `RUN` with any
published bundle or raw run directory and `SIGS` with the owner's
`scenarios/sigs` directory):

```powershell
python repo\tools\rev\capture\independent_audit.py audit C:\dgps4-a42\work\p49\owner37_boot_title --json out\boot_title_owner_audit.json
python repo\tools\rev\capture\independent_audit.py audit C:\dgps4-a42\work\p49\runs\boot_title_a --json out\boot_title_a42_audit.json
python repo\tools\rev\capture\independent_audit.py audit C:\dgps4-a42\work\p49\pub_full_flow_a --json out\full_flow_a42_published_audit.json
python repo\tools\rev\capture\independent_audit.py labels C:\dgps4-a42\work\p49\pub_full_flow_a --sigs SIGS --map-file repo\analysis\rev\captures\p49_verify_agent42\maps\full_flow_map.json --max-mad 8 --ref-shot 36_level_result --json out\full_flow_a42_labels.json
python repo\tools\rev\capture\independent_audit.py compare C:\dgps4-a42\work\p49\owner37_boot_title C:\dgps4-a42\work\p49\runs\boot_title_a --max-mad 10 --json out\boot_title_cross_vm_compare.json
python repo\tests\rev\test_independent_audit.py
```

`audit` exits 0/1; `labels` exits 1 when any mapped shot does not match its
expected signature (expected for `full_flow_a42`); `compare` exits 1 if a
screen is missing or exceeds `--max-mad`.

## Key results

- **Owner boot_title bundle (working tree):** 9/9 screens decode, hashes,
  canonical pixel digests, trace metrics (`mean_luma`, `nonblack_pct`,
  `color_classes` recomputed from decoded pixels with the worker's stride-4
  formula), manifest, sidecars, trace/scenario hashes all match; labels 9/9.
  Only failure: `manifest.pre_run_sha256` (`be7e9bc5...`) !=
  `sha256(pre_run.json)` (`5f4760f4...`, 247 B LF). Root cause in owner
  `run_capture.py`: `pre_run.json` is written with `Path.write_text()` (CRLF on
  Windows) and hashed at publish, then repo `.gitattributes`
  (`* text=auto eol=lf`, `analysis/**/*.json text eol=lf`) normalizes it to LF.
- **boot_title fresh-launch replication on a42:** 9 screens, status ok, 48
  steps, elapsed 91.4 s (1024x576) and 62.0 s (960x540); audits and labels OK.
  Owner vs a42 1024x576: 9/9 names/dims, mean luma-grid MAD 1.183, max 5.508
  (`08_back_to_title`); within-run `04_title` -> `08_back_to_title` MAD is
  4.447 (owner) / 4.081 (a42) because the title screen is animated, so 5.5 is
  animation phase, not a structural mismatch.
- **full_flow fresh-launch on a42:** 48 screens, status `ok`, 308 steps,
  623.7 s; published bundle passes structural audit (48 distinct pixel
  digests; raw `11_fam_intro_cg` 1,080,368 B losslessly repacked to 686,539 B,
  RGB pixel digest unchanged `46c67bc7...`). But the run **desynchronised
  after `22_round_bottle_select`**: `21_round_view_hand` still shows the round
  board (best `turn1_board` MAD 2.26 vs `view_hand` 30.25), and shots 23..48
  are all the same "Nice!" 3-glass selection screen (`mad_vs_ref` to
  `36_level_result` 0.00–4.62; expected-sig MAD 25.9–53.9 for
  `level_result`, `p49_pause_menu`, settings tabs, `p49_book_piles`,
  `p49_notes`). `10_bar_bartender` is a pure black 3,591 B frame (luma 0,
  nonblack 0%). 11 optional sync gates timed out in the trace yet
  `result.status` stayed `ok`, because round/tutorial shots are blind
  fixed-sleep/click sequences and `validate_evidence.py` only checks that
  labels exist. Details: `full_flow_a42_labels.json` and
  `full_flow_a42_trace.jsonl`.
- **960x540 scaling (owner `--res 960x540`):** 9/9 screens, coordinates
  rescaled correctly, audit + labels OK (MAD 0.16–5.10).
