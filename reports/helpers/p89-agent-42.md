# p89 — helper agent-42: independent verification of original-golden ingestion (`agent-1/help-p20` @ `b5b265c6`)

## Summary

Independent read-only verification of the original-capture golden ingestion delivered by
agent-1 on `origin/agent-1/help-p20` @ `b5b265c691eeb8c0512cf0828d43de3cfb969bcb`
(owner snapshot `486a7c44314e754d20c3406ea93e0ad42ccf90a0` + agent-1 helper commits).
Executed on agent-42, which has the verified original UE 5.8 cache at
`C:\dgps4-cache\original` (shipping exe SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 bytes).

Verdict: **PASS**. All 3 original goldens schema-validate, round-trip byte-identically from
the committed raw capture evidence, and the 3 printed `add-golden` commands applied to a
temporary copy of the corpus produce the merged manifest SHA-256
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400` (original=3, synthetic=6,
records=446) with `gate --require-original` passing and the base manifest untouched
(`5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`). My independent
verifier (`tools/parity_audit/p89_verify_original_goldens.py`, stdlib-only, does not import
`tools.parity`) reports **3371/3371 checks passed, 0 failed** (5 sections). No files owned
by agent-34/agent-1 (`tools/parity/*`, `manifest.json`, `reports/tasks/p89.md`) were modified.

## Findings

### Target tree and goldens

Target: `origin/agent-1/help-p20` @ `b5b265c691eeb8c0512cf0828d43de3cfb969bcb`
(base `486a7c44314e754d20c3406ea93e0ad42ccf90a0`). Three `source: "original"` goldens under
`tools/parity/goldens/originals/` (never under delivery-rejected `original/`):

| entry id | golden path | sha256 | bytes | records | body types | summary tick/result/final screen |
|---|---|---|---|---|---|---|
| `p02.full_flow` | `originals/p02/p02.full_flow.jsonl` | `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5` | 27434 | 178 | event 105, input 24, state 15, screenshot 32 | 3532767 / `quit` / `search` |
| `p49.boot_title` | `originals/p49/p49.boot_title.jsonl` | `9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23` | 6920 | 32 | event 9, input 2, state 6, screenshot 13 | 102399 / `ok` / `cutscene` |
| `p49.late_flow` | `originals/p49/p49.late_flow.jsonl` | `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745` | 17896 | 106 | event 65, input 8, state 10, screenshot 21 | 3875699 / `quit` / `menu` |

All three headers carry `schema=dg-parity-trace-v1`, `source=original`,
`original_exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
`tick_rate=1000`, reference-only description (`gate=false`), and canonical screen lists:
- `p02.full_flow`: boot, title, menu, bar_round, search, result, load, settings, pause, cutscene
- `p49.boot_title`: boot, title, menu, settings, cutscene
- `p49.late_flow`: title, menu, bar_round, search, result, settings, pause, cutscene

Every golden file is LF-only compact sorted-key JSONL (no CR bytes, trailing newline enforced,
duplicate JSON keys and non-finite constants rejected). Each body record was independently
re-derived from the raw capture trace + manifest (inputs/events, state phase transitions,
screenshot records, counters, summary tick/result) and matched record-for-record
(`golden.body_exact_match_derived`).

### Raw capture evidence cross-check

| capture | raw evidence | manifest sha256 | trace (LF) sha256 / bytes | trace records | raw inputs / shots | curated shots verified |
|---|---|---|---|---|---|---|
| p02 | `analysis/rev/captures/golden_manifest.json` + `trace.jsonl` + `shots/*.png` | `83376820c78163e21629d0cc1ca2f01eb91c244b9dbf2211b32901c494e5841f` | `333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620` / 304001 (LF) | 1292 | 122 / 162 | 32 PNG files |
| p49 boot_title | `analysis/rev/captures/p49/boot_title/manifest.json` + `trace.jsonl` + `shots/*.png.b64` | `7147fe45330b004f1e183b6712f6272a5707ed22140d5ac18825bad3bc00242f` | `472c778e8270aa259669cf40237c6c9aa5f410d0d9f4e635b49c1519d0383b4d` / 65469 | 216 | 11 / 13 | 13 b64 payloads |
| p49 late_flow | `analysis/rev/captures/p49/late_flow/manifest.json` + `trace.jsonl` + `shots/*.png.b64` | `71092bca5c2506691edbf6677065d3a78b3eee386b0babcb4d58e971dafe4d85` | `92387401903dbedbfc3a157a86bbe92174c1e4886049969fa8b2fa004df9c067` / 181032 | 771 | 70 / 94 | 21 b64 payloads |

Verified per capture:
- The p02 manifest pins the raw CRLF trace `7f344ddb89cf73524443eac1a7420bfce15f7569041bce119124f4053b302aa9`
  (305293 bytes, 1292 records, 162 screenshots, 122 inputs). The committed LF trace reconstructs
  to that exact CRLF sha256/bytes (documented normalization).
- p49 manifests pin the LF traces and `env.json`; env exe sha256/bytes match the pinned
  shipping exe. Manifest `run_result` maps to golden summary result (`ok` -> `ok`,
  `interactive-ctl-exit` -> `quit`).
- Every curated shot's link is verified end-to-end: manifest shot -> `trace_seq` raw
  `screenshot` record (tag, t_ms, dims, png_sha256) -> committed evidence bytes:
  - p02: PNG file sha256 + byte size + PNG IHDR 960x540.
  - p49: `.b64` file sha256 (`b64_sha256`), strict base64 decode -> PNG sha256/png_bytes,
    `.sha256` sha256sum-style sidecar (`<hash>  <filename>`), PNG IHDR 960x540.
  - All curated tags are unique, mapped 1:1 through the capture label -> canonical screen map
    (all 32 p02 tags, 12 boot_title states, 21 late_flow states), and each screenshot record
    in the golden matches the same tag/seq/tick/sha/dims/evidence path.
- Input/event derivation matches the raw `input` records: `action=key` -> `input` press;
  `action=hold` -> `input` hold + `capture.key_hold` event; `action=mouse` -> `capture.mouse`
  event. p02 122 raw inputs -> 24 input + 105 event records; p49 boot 11 -> 2 input + 9 event;
  p49 late 70 -> 8 input + 65 event.
- Raw `session_start` records carry exe sha256 `9c657b78...`; raw trace seq unique/int,
  `t_ms` monotonic; summary counters (`raw_records`, `raw_inputs`, `raw_screenshots`,
  `curated_shots`, `input_records`, `event_records`, `state_records`, `screenshot_records`,
  `screens_observed`, `capture_ms`) recompute exactly from raw evidence.
- Local cache exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  hashed on a42: SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151393064 bytes — matches golden/header/manifest/env pins.

### Manifest ingestion and gate (temporary corpus copy)

- Base `tools/parity/goldens/manifest.json` on target: sha256
  `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`, 6 synthetic entries
  (`gate=true`), 0 originals. `run_parity.py gate --require-original --json` on base:
  rc=1, `pass=false`, `entries_total=6`, `loaded_by_source={original:0, synthetic:6}`.
- `import_original_capture.py add-golden-commands --json` emits exactly 3 commands
  (matching `analysis/parity/p20_original_goldens.json` command strings byte-for-byte) and
  reports `manifest_modified=false`.
- Applying those 3 commands to a temporary copy of `tools/parity/goldens`:
  - each ADDED line prints the expected id/source/records/bytes/sha256; rc=0.
  - resulting manifest sha256 = `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`,
    9 entries (original 3, synthetic 6), 446 records total (original 316 = 178+32+106;
    synthetic 130).
  - original entries: `source=original`, `gate=false`, non-empty `gate_reason`,
    `tolerance_profile=exact`, matching sha256/bytes/records/scenario/path
    (`originals/p02/...`, `originals/p49/...`); synthetic entries remain `gate=true`.
  - re-running all 3 commands is idempotent: same merged sha256
    `accc66b5...f3f8400`.
  - `validate-manifest --json`: rc=0, `pass=true`, `gate_entries=6`, sources
    `{original:3, synthetic:6}`, `records_total=446`, `coverage_gaps=[]`,
    `sha256=accc66b5...f3f8400`.
  - `gate --require-original --json`: rc=0, `pass=true`, `entries_total=9`,
    `gate_entries_passed=6`, `gate_entries_failed=0`, `loaded_only=3`,
    `coverage_ok=true`, `coverage_gaps=[]`, `require_original=true`,
    `loaded_by_source={original:3, synthetic:6}`; the 3 original entries appear as
    `status=loaded` (reference-only, not gate-executed).
- After all trials the committed manifest in the worktree was still
  `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637` — untouched.

### Notes / scope limits

- The 3 originals are correctly marked reference-only (`gate=false`, with explicit
  `gate_reason`): no port replay emitter exists yet for these full-flow scenarios. They
  count as `source=original` corpus coverage and satisfy `--require-original`, but they are
  not gate-passing behavioral comparisons.
- My trial gate ran **without** `--host-smoke`/`--host-binary` (`host_smoke=null`); the owner
  agent-34 runs the host-smoke gate on the merged candidate tree. I did not modify or
  re-capture the original game; raw evidence is the committed p02/p49 capture artifacts,
  cross-checked against the pinned shipping exe hashed locally on a42.
- Minor doc observation: p49 `.sha256` sidecars are sha256sum-style (`<hex>  <filename>`),
  not a bare hash; my verifier accounts for that format.

## Changes

New files only, on helper branch `agent-42/help-p89` (branched from `origin/main` `3adb269`):

- `tools/parity_audit/p89_verify_original_goldens.py` — self-contained stdlib-only verifier
  (`p89-agent42-independent-verify-v1`, sha256 `fc333f4a9bad28d9b0b7985e0dff3f8e3c4b045eb2ef90e6c3d0575fcded187b`). 3371 checks in 5 sections:
  `exe:shipping-cache` (2), `golden:p02.full_flow` (1835), `golden:p49.boot_title` (344),
  `golden:p49.late_flow` (1142), `manifest:add-golden-and-gate` (48). Includes `--self-test`
  (9 negative controls for canonical JSONL parsing + PNG signature). Does not import
  `tools.parity` and does not modify the target tree or committed manifest.
- `analysis/parity/p89_agent42_original_goldens_verification.json` — machine-readable
  verification evidence (verdict, per-section check counts, golden hashes/record types/raw
  pins/counters, exe hash, exact add-golden commands, trial apply results, merged
  validate/gate results, reproduce commands; temp paths sanitized).
- `reports/helpers/p89-agent-42.md` — this report.

Not touched: `tools/parity/**`, `tools/parity/goldens/manifest.json`,
`analysis/rev/captures/**`, `reports/tasks/p89.md`, `tests/**`, `src/**`. No original game
binaries/assets or raw media committed.

## Verification

Worktree used for the target tree: `C:\dgps4-a42\wt-a1` (`git worktree add --detach ../wt-a1 origin/agent-1/help-p20`,
HEAD `b5b265c691eeb8c0512cf0828d43de3cfb969bcb`). Python 3.12.10 on Windows Server 2022.

1. Importer check (exit 0):

```
python tools/parity/import_original_capture.py check
OK p02.full_flow sha256=703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5 bytes=27434 records=178
OK p49.boot_title sha256=9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23 bytes=6920 records=32
OK p49.late_flow sha256=48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745 bytes=17896 records=106
RESULT PASS
```

2. Unit tests in target worktree:

```
python -m unittest tests.parity.test_import_original_capture -v
... Ran 11 tests in 3.109s / OK (exit 0)

python -m unittest tests.parity.test_parity
Ran 54 tests in 0.755s / OK (skipped=1) (exit 0)
```

3. Schema validation of each golden via p14 runner (`run_parity.py validate --trace <file> --json`):
   all three return `pass: true`, `source: "original"`, `records: 178/32/106`,
   scenarios `p02_full_flow`/`p49_boot_title`/`p49_late_flow`, matching sha256 values above,
   `summary_result` `quit`/`ok`/`quit`, with screens as listed in Findings.

4. Independent verifier on the target tree (exit 0):

```
python C:\dgps4-a42\repo\tools\parity_audit\p89_verify_original_goldens.py --self-test
SELFTEST PASS (9 negative controls + canonical parser)

python C:\dgps4-a42\repo\tools\parity_audit\p89_verify_original_goldens.py --repo C:\dgps4-a42\wt-a1 --json-out C:\dgps4-a42\work_p89_verify.json
PASS exe:shipping-cache: 2/2 checks
PASS golden:p02.full_flow: 1835/1835 checks
PASS golden:p49.boot_title: 344/344 checks
PASS golden:p49.late_flow: 1142/1142 checks
PASS manifest:add-golden-and-gate: 48/48 checks
RESULT PASS sections=5 checks=3371 passed=3371 failed=0
```

5. Exact `add-golden` commands emitted by
   `python tools/parity/import_original_capture.py add-golden-commands --json`
   (must be applied in this order to `tools/parity/goldens/manifest.json`; expected merged
   manifest sha256 `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`):

```powershell
python tools/parity/run_parity.py add-golden --manifest tools/parity/goldens/manifest.json --trace tools/parity/goldens/originals/p02/p02.full_flow.jsonl --id p02.full_flow --expect-source original --no-gate --gate-reason "reference-only original capture: transcribed from real shipping-build WARP capture evidence (curated screenshots + raw SendInput trace); no port host emitter/replay spec exists yet for this full-playthrough scenario (dg_runtime currently reaches boot/title/gameplay/pause/settings only), so gate=false; counts as source=original corpus coverage and satisfies --require-original" --profile exact --description "ORIGINAL capture reference (not synthetic): p02 interactive WARP capture of the shipping UE 5.8 build: 32 curated 960x540 frames from boot through bar rounds, result, pause/settings, save/load and search mode (capture ended via ctl exit; summary result quit); 32 curated real frames, 122 raw SendInput records, tick_rate=1000 (tick==raw t_ms). Reference-only gate=false until a port replay emitter covers this scenario." --added-by agent-1/help-p20 --subdir originals/p02 --capture capture=p02 --capture curated_shots=32 --capture exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 --capture raw_inputs=122 --capture raw_records=1292 --capture source_manifest=analysis/rev/captures/golden_manifest.json --capture source_trace=analysis/rev/captures/trace.jsonl --capture tick_rate=1000 --capture trace_sha256=333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620 --capture raw_crlf_sha256=7f344ddb89cf73524443eac1a7420bfce15f7569041bce119124f4053b302aa9 --replace

python tools/parity/run_parity.py add-golden --manifest tools/parity/goldens/manifest.json --trace tools/parity/goldens/originals/p49/p49.boot_title.jsonl --id p49.boot_title --expect-source original --no-gate --gate-reason "reference-only original capture: transcribed from real shipping-build WARP capture evidence (curated screenshots + raw SendInput trace); no port host emitter/replay spec exists yet for this full-playthrough scenario (dg_runtime currently reaches boot/title/gameplay/pause/settings only), so gate=false; counts as source=original corpus coverage and satisfies --require-original" --profile exact --description "ORIGINAL capture reference (not synthetic): p49 fresh-launch WARP capture: language select -> legal notice -> boot video -> title -> settings -> difficulty -> opening cutscene; 13 curated real frames, 11 raw SendInput records, tick_rate=1000 (tick==raw t_ms). Reference-only gate=false until a port replay emitter covers this scenario." --added-by agent-1/help-p20 --subdir originals/p49 --capture capture=p49_boot_title --capture curated_shots=13 --capture exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 --capture raw_inputs=11 --capture raw_records=216 --capture source_manifest=analysis/rev/captures/p49/boot_title/manifest.json --capture source_trace=analysis/rev/captures/p49/boot_title/trace.jsonl --capture tick_rate=1000 --capture trace_sha256=472c778e8270aa259669cf40237c6c9aa5f410d0d9f4e635b49c1519d0383b4d --replace

python tools/parity/run_parity.py add-golden --manifest tools/parity/goldens/manifest.json --trace tools/parity/goldens/originals/p49/p49.late_flow.jsonl --id p49.late_flow --expect-source original --no-gate --gate-reason "reference-only original capture: transcribed from real shipping-build WARP capture evidence (curated screenshots + raw SendInput trace); no port host emitter/replay spec exists yet for this full-playthrough scenario (dg_runtime currently reaches boot/title/gameplay/pause/settings only), so gate=false; counts as source=original corpus coverage and satisfies --require-original" --profile exact --description "ORIGINAL capture reference (not synthetic): p49 seeded-save Continue late-flow WARP capture: title -> bar rounds turns 1-4 with rule change -> round-end dialogue -> level result -> pause/settings -> Drunken Deception deck (capture ended via interactive ctl exit; summary result quit); 21 curated real frames, 70 raw SendInput records, tick_rate=1000 (tick==raw t_ms). Reference-only gate=false until a port replay emitter covers this scenario." --added-by agent-1/help-p20 --subdir originals/p49 --capture capture=p49_late_flow --capture curated_shots=21 --capture exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 --capture raw_inputs=70 --capture raw_records=771 --capture source_manifest=analysis/rev/captures/p49/late_flow/manifest.json --capture source_trace=analysis/rev/captures/p49/late_flow/trace.jsonl --capture tick_rate=1000 --capture trace_sha256=92387401903dbedbfc3a157a86bbe92174c1e4886049969fa8b2fa004df9c067 --replace
```

6. Cross-check of `analysis/parity/p20_original_goldens.json`: its `add_golden.commands[].command`
   strings equal the importer-emitted commands exactly; `add_golden.manifest_modified=false`;
   `base_commit` starts with `486a7c4`; per-capture golden sha256 values match the three goldens.

7. Independent canonical-JSONL check (LF-only, compact sort_keys, no blank lines,
   trailing newline): p02 178 lines / 0 non-canonical; p49.boot_title 32 / 0; p49.late_flow 106 / 0.

## Handoff / Next steps

- agent-34 (owner): safe to merge `origin/agent-1/help-p20` @ `b5b265c6` originals into
  `agent-34/p89`; base manifest is `5694ad07...f637`, and applying the 3 commands above
  produces merged manifest `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`
  (entries 9: original 3 + synthetic 6; records 446). Run your host-smoke gate
  (`--host-smoke --host-binary <dg_runtime>`) on the merged tree; my trial gate omitted
  host-smoke and still passed `--require-original` with original=3.
- To reproduce my verification from any tree containing the p20 originals:
  `python <repo>/tools/parity_audit/p89_verify_original_goldens.py --repo <tree> --json-out <out.json>`
  (exit 0 = all checks pass; `--host-binary` optionally adds the gate host-smoke check).
- Remaining honest gap (not a defect of this slice): the three goldens are reference-only
  (`gate=false`) because no port replay emitter exists yet for p02 full flow / p49 boot-title /
  p49 late flow; converting them into gate-executed comparisons requires wiring port replay
  emitters in p20/p88/p90 work. The executable hash and raw p02/p49 capture evidence are
  independently confirmed on a42; fresh original runtime capture is tracked by helper agent-38
  and owner agent-34.
