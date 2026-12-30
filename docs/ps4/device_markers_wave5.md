# Wave-5 PS4 device markers, telemetry and 12-gate evidence contract

Status: **contract frozen for p82; on-console status PENDING** (no PS4 hardware
run has been executed or claimed).

Authoritative machine-readable spec:
`analysis/ps4/device_markers.json` (schema `dgps4.device_markers.v1`).

Helper and tests:

- `scripts/ps4/device/device_markers.py` - `validate-spec`, `emit`,
  `check-run` (host-only; synthetic output is never hardware evidence).
- `scripts/ps4/device/marker_selftest.py` - offline synthetic-stream tests
  (118/118 passing).

The spec describes exactly what the current evaluator consumes:
`scripts/ps4/device/device_run.py`, `telemetry_check.py`,
`evidence_manifest.py` and `probe_run.py`. Subsystem emitters that are missing
or use a different marker namespace are recorded as `pending` / `mismatch` in
the spec; no marker channel is invented for them here.

## 1. Wave-5 rules that apply to every gate

- Release sign-off evaluates a real PS4 ELF built from the original UE 5.8
  shipping build and recovered game logic/assets, using the real PSBC shaders,
  layouts, textures, fonts, audio, video and GNM rendering.
- The release evaluation command is:

  ```
  python scripts\ps4\device\evidence_manifest.py <run_dir> --run-id <id> --note "<note>"
  python scripts\ps4\device\device_run.py evaluate <run_dir> --full-startup --strict-frames --require-manifest --json
  python scripts\ps4\device\device_run.py signoff <run_dir> --strict --out <run_dir>\signoff.md
  ```

- The skeleton startup profile (3 milestones) is bring-up only. Release
  sign-off requires `--full-startup` (all six built-in milestones), strict
  frame budgets and a verified evidence manifest.
- All milestone and memory budgets are `[ASSUMED]` from
  `docs/ps4/runtime_constraints.md`; they are enforced by the evaluator and
  must be re-validated from real console timings.
- A gate is PASS only with real console evidence in the run directory. Host
  probes, offline `dg_ps4_probe` output, emulator/fpPS4 output and the
  synthetic fixtures emitted by `device_markers.py emit` never count as
  console PASS.

## 2. The 12 gates

Devices gates 1-10 are the ten subsystems in `device_run.SUBSYSTEM_ORDER`;
gate 11 is the evidence manifest and gate 12 is the workflow evaluation.

| # | Gate ID | Kind | Required evidence | Emitter status (wave 5) |
| ---: | --- | --- | --- | --- |
| 1 | `boot` | subsystem | `logs/telemetry.log` (fallback `logs/klog.log` / `logs/klog.txt`) with all profile milestones | PS4 entry emits all six via `RuntimeFacade`; `src/main.cpp` host emits three. Console PENDING. |
| 2 | `gnm_firstlight` | subsystem | `first-light: RESULT PASS`, `first-light: frame <n> presented ... rejected=0`, valid `captures/gnm_firstlight.png|jpg|jpeg` | Implemented in `dg_ps4_firstlight`; needs real PSBC shaders under `/app0/assets/shaders/` and console run. |
| 3 | `ui_2d` | subsystem | `ui_2d: RESULT PASS` (+ failure markers), valid `captures/ui_2d.png|jpg|jpeg` | **MISMATCH**: `dg_ps4_ui2d` prints `ui2d:` (no underscore); evaluator does not match it. |
| 4 | `audio` | subsystem | all five keys at token boundaries: `open=true`, `running=true`, `sampleRate=48000`, `channels=2`, `deviceErrors=0` | Emitted by `dg_ps4_probe --mode device`; main runtime opens audio but emits no canonical key line. |
| 5 | `video` | subsystem | `video: RESULT PASS`, valid `captures/video*.<png|jpg|jpeg|mp4|webm|mkv>` | Canonical `video:` emitted by `dg_ps4_probe --mode device`; `dg_ps4_video_smoke` emits `video-smoke:` and is **not matched**. |
| 6 | `pad` | subsystem | `pad: RESULT PASS` | Emitted by `dg_ps4_probe --mode device`; physical DS4 mapping remains manual on console. |
| 7 | `saves` | subsystem | `saves?: RESULT PASS` (accepts `save:` or `saves:`) | **PENDING**: no source emits this marker. |
| 8 | `telemetry_fatal` | subsystem | same telemetry file parses, zero FATAL, no budget violations, memory caps hold; optional `logs/fatal_injection.log` must match `[FATAL] crash: FATAL message=` | Telemetry core + entry frame stats exist; memory snapshots are not scheduled in the PS4 entry; console fatal path PENDING. |
| 9 | `console_commands` | subsystem | `console_commands: RESULT PASS` | **PENDING**: flags exist; no source emits the result marker. |
| 10 | `cleanup` | subsystem | `cleanup: RESULT PASS` | Emitted by `dg_ps4_probe --mode device`; staging cleanup/restore XMB remains operator/harness. |
| 11 | `evidence_manifest` | manifest | `evidence_manifest.json` (schema `dgps4.evidence.v1`) verifying every non-control file | Implemented in `evidence_manifest.py`. |
| 12 | `workflow_evaluation` | workflow | `evaluate` exits 0 and `signoff --strict` exits 0 with a verified manifest | Implemented offline; all console gates PENDING. |

### 2.1 Per-subsystem marker regexes (exact)

All `.log` and `.txt` files under the run directory are concatenated in sorted
path order and searched with `re.MULTILINE`; file names are not significant
except for telemetry selection and `fatal_injection.log`.

| Gate | Pass patterns | Fail patterns | Trigger patterns | Capture patterns |
| --- | --- | --- | --- | --- |
| `gnm_firstlight` | `first-light:\s*RESULT PASS` AND `first-light:\s*frame \d+ presented .*rejected=0` | `first-light:\s*RESULT FAIL`, `first-light:.*failed`, `first-light:\s*stats check failed` | `first-light:` | `captures/gnm_firstlight.png`, `.jpg`, `.jpeg` |
| `ui_2d` | `ui_2d:\s*RESULT PASS` | `ui_2d:\s*RESULT FAIL`, `ui_2d:.*failed` | `ui_2d:` | `captures/ui_2d.png`, `.jpg`, `.jpeg` |
| `audio` | five token regexes `(?<![A-Za-z0-9_])<token>(?![A-Za-z0-9_])` | `audio:\s*RESULT FAIL`, `deviceErrors=(?!0(?![0-9]))\d+` | `open=`, `running=`, `sampleRate=`, `deviceErrors=`, `audio:\s*RESULT` | none |
| `video` | `video:\s*RESULT PASS` | `video:\s*RESULT FAIL`, `video:.*failed` | `video:` | `captures/video*.png`, `.jpg`, `.jpeg`, `.mp4`, `.webm`, `.mkv` |
| `pad` | `pad:\s*RESULT PASS` | `pad:\s*RESULT FAIL`, `pad:.*failed` | `pad:\s*RESULT`, `pad:.*failed` | none |
| `saves` | `saves?:\s*RESULT PASS` | `saves?:\s*RESULT FAIL`, `saves?:.*failed` | `saves?:\s*RESULT`, `saves?:.*failed` | none |
| `console_commands` | `console_commands:\s*RESULT PASS` | `console_commands:\s*RESULT FAIL`, `console_commands:.*failed` | `console_commands:\s*RESULT`, `console_commands:.*failed` | none |
| `cleanup` | `cleanup:\s*RESULT PASS` | `cleanup:\s*RESULT FAIL`, `cleanup:.*failed` | `cleanup:\s*RESULT`, `cleanup:.*failed` | none |

State rules for marker gates:

- Pending when there is no trigger text, no matching capture and no invalid
  capture.
- Fail when any fail pattern matches, or a trigger/capture exists without all
  pass patterns and a valid required capture.
- Pass otherwise. Pass and fail patterns may both appear; fail wins.

Capture validation uses file magic, not just the extension:

| Format | Required magic |
| --- | --- |
| PNG | `89 50 4E 47 0D 0A 1A 0A` |
| JPEG | `FF D8 FF` |
| MP4 | bytes 4..8 equal `ftyp` |
| WebM / MKV | starts with EBML `1A 45 DF A3` |
| MOV | bytes 4..8 in `ftyp`, `moov`, `mdat`, `wide` |

`.mov` is accepted as a capture extension but is not matched by the video gate
patterns. A capture in a subdirectory matches when its basename matches the
pattern basename. Zero-byte capture files are invalid.

## 3. Telemetry contract

### 3.1 Record grammar

```
<YYYY-MM-DDTHH:MM:SSZ> [<LEVEL padded right to 5 chars>] <category>: <message>
```

- Parsed with `telemetry_check.RECORD_RE =
  (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) \[([A-Z]+)\s*\] ([^:\s]+): (.*)$`.
- Key/value fields use `([A-Za-z_][A-Za-z0-9_]*)=([^\s]+)`.
- A non-matching line containing ` telemetry: `, `crash: FATAL` or `[FATAL]`
  is an unparseable telemetry line and fails `boot` and `telemetry_fatal`.
  Other Klog noise lines are ignored.
- Records with category `telemetry` or `crash` count as telemetry records.
- Sessions start at every `MILESTONE name=process_start`. Only the last session
  is evaluated for milestones, fatal records, frame stats and memory. A
  malformed line anywhere in the file still fails.

### 3.2 Milestones

Format:

```
<UTC> [INFO ] telemetry: MILESTONE name=<name> seq=<n> t_ms=<n> delta_ms=<n> frames=<n> mem_total_bytes=<n> over_budget=<0|1>
```

- Skeleton profile: `process_start`, `platform_ready`, `startup_complete`.
- Full startup profile: `process_start`, `platform_ready`, `package_ready`,
  `title_ready`, `interactive_ready`, `startup_complete`.
- Built-in order must be non-decreasing; `seq` must equal the 1-based position
  in the evaluated session; `t_ms` must be non-decreasing; `delta_ms` must
  equal `t_ms - previous t_ms`.
- `over_budget` must be `0` (or absent) and level must not be `WARN`; otherwise
  the milestone is a budget violation.

| Milestone | Checked field | Hard cap (ms, `[ASSUMED]`) |
| --- | --- | ---: |
| `platform_ready` | `delta_ms` | 400 |
| `package_ready` | `delta_ms` | 250 |
| `title_ready` | `delta_ms` | 1500 |
| `interactive_ready` | `delta_ms` | 700 |
| `startup_complete` | `t_ms` | 3000 |

Custom milestones are allowed in order/seq/delta checks and are never budget
checked.

### 3.3 Frame stats and memory

```
<UTC> [INFO ] telemetry: FRAME_STATS frames=<n> window=<n> mean_ms=<f> min_ms=<f> p50_ms=<f> p95_ms=<f> p99_ms=<f> max_ms=<f> fps=<f> over_budget=<n> budget_ms=<f>
<UTC> [INFO ] telemetry: MEMORY_TOTAL current_bytes=<n> peak_bytes=<n>
<UTC> [INFO ] telemetry: MEMORY category=<name> current_bytes=<n> peak_bytes=<n>
```

- `FRAME_STATS` requires integer `frames` and `over_budget`; `over_budget > 0`
  fails only when `--strict-frames` is passed. `WARN` on a frame line is
  allowed.
- `MEMORY_TOTAL` peak must be `<= 2496 MiB` by default (`--memory-cap-mib N`
  overrides); `MEMORY` category peaks must stay within their caps. Unknown
  categories are reported with no cap and do not fail.

| Category | Cap (MiB) |
| --- | ---: |
| executable | 160 |
| runtime | 96 |
| gpu_driver | 256 |
| render_targets | 64 |
| textures | 1024 |
| geometry | 256 |
| audio | 64 |
| video | 128 |
| gameplay | 256 |
| streaming | 128 |
| file_cache | 64 |

### 3.4 Fatal records and injection

- Fatal record: `<UTC> [FATAL] crash: FATAL message=<text>` (or a record whose
  message starts with `FATAL message=`). Any fatal in the last session fails
  `boot` and `telemetry_fatal`.
- `logs/fatal_injection.log` (matched by basename, case-insensitive, anywhere
  under the run directory) is optional. If present it must match
  `\[FATAL\]\s+crash:\s+FATAL message=`.
- `dg_telemetry_demo --fatal` is a host-only tool and cannot run on the PS4;
  the console fatal path must come from the real PS4 ELF.

## 4. Evidence layout, manifest and exit codes

- Telemetry selection prefers `logs/telemetry.log`, then `logs/klog.log`, then
  `logs/klog.txt` (shallowest relative path first within a name).
- Captures live under `captures/` with the canonical basenames above.
- `evidence_manifest.json` lists every non-control file with relative forward
  slash path, byte size and SHA-256. Root control files excluded from hashing
  are `evidence_manifest.json`, `run_record.json`, `checklist.md`, `signoff.md`;
  same-named files in subdirectories are hashed.
- Manifest verification fails on any missing file, byte/hash mismatch, extra
  non-control file, malformed entry or schema error.
- `evaluate`: exit 0 pass, 3 pending, 2 fail, 1 usage/IO error. A missing
  manifest is pending unless `--require-manifest`, which makes it fail.
- `signoff --strict`: exit 0 for pass, 3 for pending, 2 for fail.
- `evidence_manifest.py --verify`: exit 0 ok, 2 mismatch/missing/extra.

## 5. Current emitter inventory and concrete gaps

| Source | Target | Status | Gap for wave 5 |
| --- | --- | --- | --- |
| `src/ps4_app/ps4_entry.cpp` + `runtime_facade.cpp` | `drunken_goddess` PS4 entry | Shell emits six milestones + `FRAME_STATS` every 300 frames | No `ui_2d`, audio key line, `video`, `pad`, `saves`, `console_commands` or `cleanup` markers; no scheduled memory snapshot; software 1280x720 black-frame loop never exits. p28 replaces shell; p29 wires real flow/markers. |
| `src/render/ps4/ps4_firstlight_main.cpp` | `dg_ps4_firstlight` | Canonical markers implemented | Requires real PSBC shaders (`clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb`); console run/capture pending. |
| `src/ui/ps4/ps4_ui2d_main.cpp` | `dg_ps4_ui2d` | **Namespace mismatch** | Prints `ui2d: RESULT PASS` and `ui2d: ... failed`; evaluator requires `ui_2d:`. No `ui_2d: RESULT FAIL` emitter. |
| `src/probe/ps4_probe_core.cpp` | `dg_ps4_probe --mode device` | Canonical `audio`, `pad`, `video`, `cleanup` markers | Does not cover `ui_2d`, saves, console_commands or first-light. Host offline/refusal output is rejected by `probe_run.py` as non-evidence. |
| `src/render/ps4/ps4_video_smoke_main.cpp` | `dg_ps4_video_smoke` | **Namespace mismatch** | Prints `video-smoke: RESULT PASS/FAIL`; evaluator requires `video:`. |
| `src/core/telemetry.cpp` + `log.cpp` | core logging | Canonical wire grammar | Memory snapshot helpers exist but are not scheduled by the PS4 entry. |

Notes:

- `deviceErrors=0` is the required key; the probe's `device_errors=0` metric
  (underscore) does not satisfy it.
- `video:.*failed` matches any `video:` line containing `failed`; passing
  probe metrics use `upload_failures=0`, which avoids that substring.
- `ui2d: RESULT PASS` alone leaves `ui_2d` pending (no trigger); adding a valid
  `captures/ui_2d.png` makes it fail with a missing-marker reason. Likewise
  `video-smoke: RESULT PASS` alone leaves `video` pending, and with a capture
  it fails. Both behaviors are pinned by `marker_selftest.py`.

## 6. Stale wave 1-4 expectations flagged in the spec

Every entry below is anchored to file and line in
`analysis/ps4/device_markers.json` (`stale_wave1_4`) and checked by
`device_markers.py validate-spec`.

| ID | Severity | File:line | Stale expectation | Wave-5 expectation | Owner |
| --- | --- | --- | --- | --- | --- |
| STALE-01 | high | `docs/ps4/device_testing.md:152` | `drunken_goddess` emits 3 milestones | PS4 entry emits all six; host `src/main.cpp` stays skeleton | p29 |
| STALE-02 | high | `docs/architecture/telemetry.md:142` | `drunken_goddess` emits 3 milestones because it loads no content | PS4 entry uses `RuntimeFacade` (six); distinguish host skeleton | p29 |
| STALE-03 | high | `docs/ps4/device_testing.md:154` | UI 2D only missing harness wiring | `dg_ps4_ui2d` exists but prints `ui2d:` instead of `ui_2d:`; fix namespace | p29 |
| STALE-04 | high | `docs/ps4/device_testing.md:156` | Video only pending section 7 checklist | Three video emitters exist (`probe video:`, `video-smoke:`, runtime); gate needs canonical `video:` + capture | p29 |
| STALE-05 | medium | `docs/ps4/device_testing.md:377` | Run `dg_telemetry_demo --fatal` on console | Host-only demo; use real PS4 ELF fatal path and `logs/fatal_injection.log` | p29 |
| STALE-06 | medium | `docs/ps4/device_testing.md:52` | Save roots `/data/DGR-PS4`, `/data/drunken-goddess-reflux` | Runtime resolves `/data/DrunkenGoddessReflux/save` with inherited `save/save`; settle one root | p27/p28/p29 |
| STALE-07 | medium | `docs/ps4/device_run_checklist.md:30` | Same legacy save roots, omits `/data/DrunkenGoddessReflux` | Update checklist to verified root | p29 |
| STALE-08 | medium | `docs/ps4/device_testing.md:82` | "clean-room runtime" build | Wave-5 real faithful port (original UE 5.8 logic/assets + GNM) | p29 |
| STALE-09 | medium | `docs/ps4/release_signoff.md:4` | "(fresh clean-room PS4 port)" | Retitle to wave-5 real faithful port; align gate table with spec | p29 |
| STALE-10 | medium | `docs/ps4/release_signoff.md:42` | Current runtime skeleton in `src/main.cpp` | PS4 entry is `src/ps4_app/ps4_entry.cpp`; release uses `--full-startup` | p29 |
| STALE-11 | medium | `docs/ps4/release_signoff.md:21` | Skeleton or full-startup profile "as planned" | Only `--full-startup` is a release pass; skeleton is bring-up only | p29 |
| STALE-12 | medium | `docs/ps4/runtime_entry.md:62` | Software renderer 1280x720 default shell | p28 replaces shell; docs describe real GNM runtime flow | p28/p29 |
| STALE-13 | medium | `docs/ps4/runtime_constraints.md:3` | Clean-room UE 5.5.x target | Original UE 5.8 shipping build, faithful reconstruction | p29 |
| STALE-14 | low | `docs/ps4/device_testing.md:448` | Full-profile run expected to fail missing milestones | PS4 entry emits full six; caps remain `[ASSUMED]` pending console timing | p29 |
| STALE-15 | low | `scripts/ps4/device/device_run.py:588` | UI/audio/video/pad/saves markers "pending harness wiring" | List exact canonical markers per subsystem after emitters land (p82 froze evaluator) | p29 |
| STALE-16 | low | `scripts/ps4/device/device_run.py:57` | Fixed title/content IDs and `/data/pkg/<pkg>` staging | Confirm IDs/staging with p30 full-mode fake PKG v2 | p29/p30/p31 |

Also stale but not individually line-anchored in the spec:
`docs/ps4/runtime_entry.md:170` (`DG_RENDER_PS4_GNM=OFF` software default),
`docs/ps4/runtime_entry.md:87-89` (double `save/save` and legacy log path),
`analysis/release_gaps.json` `hardware_acceptance_checklist` (PRE-01..04,
old gap IDs), and `docs/RELEASE_GAPS.md` old 12-gate/90-selftest claims.

## 7. Handoff

### p29 (markers/telemetry into the real PS4 ELF)

1. Consume `analysis/ps4/device_markers.json`; do not rename evaluator regexes
   without updating the spec and `marker_selftest.py` together.
2. Highest-priority fixes:
   - emit `ui_2d: RESULT PASS` / `ui_2d: RESULT FAIL` / `ui_2d: ... failed`
     from the real UI path (current `dg_ps4_ui2d` prints `ui2d:`);
   - emit canonical `video:` from the real runtime video path or align
     `video-smoke:` with the evaluator and docs;
   - emit canonical audio keys, `pad: RESULT`, `cleanup: RESULT` from the real
     ELF (or ingest genuine `dg_ps4_probe --mode device` output into
     `logs/probe.log`; never ingest host offline output);
   - implement `saves:` and `console_commands:` result markers;
   - schedule `MEMORY_TOTAL` / `MEMORY` snapshots in the PS4 entry;
   - replace the host-only fatal-injection runbook step with a PS4 ELF fatal
     path that produces `[FATAL] crash: FATAL message=`.
3. Sweep STALE-01 through STALE-16 in docs/runbooks.

### p31 (console validation)

1. Run real console evidence collection, then create and verify the manifest
   only after all logs/captures are final.
2. Evaluate with `--full-startup --strict-frames --require-manifest`; render
   sign-off with `--strict`.
3. Pull telemetry/Klog and captures per `evidence_layout`; keep raw logs and
   captures outside git (`C:\dgps4-cache\device-evidence\<run-id>`).
4. Do not mark any gate PASS without observed console evidence; keep
   `hardware_status = PENDING` in the spec until a verified run exists.

### p68 (`hw_run.py` harness)

- `finalize` (manifest -> evaluate `--require-manifest` -> signoff) aligns with
  gates 11-12 and the evidence layout in the spec.
- Add `--full-startup` and `--strict-frames` to release-signoff evaluations.
- Emulator/fpPS4 output remains non-evidence: it produces no canonical markers,
  so gates stay pending.

### p27/p28 (saves)

- Settle the canonical PS4 save root and the inherited `save/save` composition
  (STALE-06/07); make `saves: RESULT PASS` reflect a real console round-trip and
  corrupt-save recovery test.

## 8. Verification

Run from `repo/`:

```
python scripts\ps4\device\device_markers.py validate-spec
python scripts\ps4\device\marker_selftest.py
python scripts\ps4\device\device_run.py evaluate <run_dir> --full-startup --strict-frames --require-manifest --json
python scripts\ps4\device\device_run.py signoff <run_dir> --strict --out <run_dir>\signoff.md
python scripts\ps4\device\evidence_manifest.py <run_dir> --verify --json
```

Observed on this host (synthetic fixtures only):

- `device_markers.py validate-spec`: `VALIDATE-SPEC OK passed=16 failed=0`.
- `marker_selftest.py`: `MARKER-SELFTEST 118/118 checks passed` (exit 0).
- `selftest.py`: `SELFTEST 90/90 checks passed` (exit 0).
- `probe_run.py selftest`: `probe_run selftest: 18/18 checks passed` (exit 0).

Synthetic fixture reproduction (never use for sign-off):

```
python scripts\ps4\device\device_markers.py emit --out C:\Users\RDP\AppData\Local\Temp\dgps4-p82-synth
python scripts\ps4\device\device_markers.py check-run C:\Users\RDP\AppData\Local\Temp\dgps4-p82-synth --full-startup --strict-frames --require-manifest
```

## 9. Hardware status

- All 10 subsystem gates + manifest + workflow are **PENDING** on console.
- Blocking known issues: `ui2d:` / `video-smoke:` namespace mismatches,
  missing saves and console_commands emitters, no scheduled memory snapshots,
  no PS4-ELF fatal-injection path, missing PSBC shader assets in the packaged
  run, and no real console run with verified manifest.
