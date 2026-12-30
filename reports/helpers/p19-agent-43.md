# p19 helper (agent-43) — independent acceptance/parity harness for the wired host runtime

## Summary

Helper slice for task p19 (owner: agent-12, `origin/agent-12/p19` @ `0c0719e0f1e9b30a403265d6ffa33ecd7b80dac4`):
deliver an external, stdlib-only acceptance/parity harness with independent Python oracles so the
owner's wired host runtime (`dg_runtime.exe`) is validated against spec-derived expectations rather
than against its own C++ test helpers. All files in this slice are new; no owner source, tests,
fixtures, or reports were modified.

Result against the runtime built from `0c0719e` (MSVC/Ninja Release, 469 targets,
`dg_runtime.exe` 1,798,144 bytes, SHA-256
`d296c67da5f265a4cbe8e39461f8448480d01b525056c9ee5fc74933508cb10c`):

- **60/60 acceptance checks passed**, exit 0:
  `self_test` 6, `save` 16, `input` 5, `replay` 21, `audio` 10, `gates` 2.
- Unit tests for the oracles: **19 tests, 18 passed + 1 optional skipped** without a runtime
  (and the optional runtime smoke passes when `P19_RUNTIME`/`P19_REPO` are set: 1 test OK).
- Results JSON: `analysis/p19/p19_acceptance.json`, 88,822 bytes, SHA-256
  `35761b481c3d82111069e3a77b1c9466b2c8df61f4f78a09f0b3985f48893ce7`; two full runs produced
  byte-identical JSON (absolute host paths normalized to `$WORK`/`$REPO`/`dg_runtime.exe`).

## Findings (confirmed against the built runtime and independent models)

- **Self-test / CLI contract**: `--self-test` exits 0 with `passed=14 failed=0`; `--help` lists all
  p19 options; the three option conflicts (`--skip-boot-flow` with `--save-dir`/`--local-app-data`,
  `--replay` with `--script`, `--record-replay` with `--replay`) return exit 2 with exact usage
  messages; a missing `--audio-manifest` returns exit 1 with
  `audio cue manifest error: cannot open manifest file: ...`.
- **Save / INI**: clean `--save-dir` boot writes `SystemData.sav` 1866 bytes SHA-256
  `4f779c2556ab23f669b610600fbe303cbce2785cd7659bbf0017f3d672686be1` (GVAS 1756-byte header matches
  the recovered BCS fixture, properties `SaveDataVersion=3`, `CultureName=en`) and default
  `GameUserSettings.ini` 464 bytes CRLF SHA-256
  `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`. Rerun is idempotent
  (`saves=0`, `settings_written=0`, score 210). Fixture INI (1386 bytes CRLF, 27 BCS keys, 18 known
  + 11 unknown) is preserved byte-for-byte with `settings_unknown=11` and buses
  `0.8000/0.7000/0.6000/0.9000`; minimal, clamped (150 / -20 -> `1.0000/0.0000`), missing,
  corrupt-recovered, `--local-app-data` default/override roots, newer-version refusal
  (`refused_newer=1`, seed unchanged, boot notice `SaveWriteFailed: boot flow flag: refusing to
  overwrite newer SystemData.sav (SaveDataVersion > 3)`), corrupt-save recovery, and unknown
  property + `en-US` culture rewrite (1911 bytes SHA-256
  `fa465983accbe8863c0bae77b0acd998e2320f7965c18d6536e01c668260a9ca`, `FutureField=4242` kept) all
  match the independent GVAS/INI oracles.
- **Input repeat**: external `Float32RepeatOracle` reproduces the runtime's held-window pushes at
  60/50/100 Hz and float32 `0.15` s (push ticks 60 Hz `[7,36,45,54,63]`, 50 Hz
  `[7,31,39,46,54,62]`, 0.15 `[7,10..16]`; unlimited 120-tick first fires 60 Hz
  `[29,38,47,56,65,74,83,92,101,110,119]`, 0.01 `[50,65,80,95,110]`, 0.15 `[3..]`), and release
  resets the repeat timer so a second hold starts fresh.
- **Replay (DGRP v1)**: the hand-derived 30-tick/48-event flow model (20 keyboard + 28 logical
  events) encodes to a 1839-byte binary SHA-256
  `b3d3e95bf0d4bc6ff43d25cd6a70f9f2bd5b4b61e5a9ba8cb6c5e5cad7f3e67c` and a 9028-byte canonical
  JSON SHA-256 `0985b6478334f1b1c25dd3a607fe6f1a2889ad4a277af18491f36ba26e987afb`, byte-identical
  to both `--record-replay` outputs; JSON and binary recordings produce identical 50-line traces
  (file SHA-256 `83756adb5822543d5a7260101be379a580c59c919a1e61ca8ee379aea0e103f4`). Runtime-stored
  and independent non-config trace digest is
  `daa94b0008201bdba57163e13c748acd939cec3a20421f6f8f5a18124bccf536` (49 non-config lines,
  trailing LF included, matching the runtime's own golden check); the owner report's
  `e1d345cb...` value is the same lines joined without the trailing newline, not a conflict.
  `--replay` of either format with `--ticks 7` still runs 30 ticks, reports
  `replay=verified`/`replay_frames=30 replay_events=48`, and relates only the config line; re-record
  is byte-identical. Tampered expected digest exits 6 with exact `replay trace mismatch` stderr;
  a valid-CRC binary event mutation (frame 4 Enter -> Enter+A) exits 6 with
  `replay frame 4 logical input mismatch: replay records 1 logical event(s), derived state changed 2`
  (binary path aborts inside the player before stdout adds `replay=` fields, only the ticks line
  prints; harness observes that exact behavior). 13 malformed-replay cases (missing file, bad magic,
  truncated body, bad CRC, version 2, reserved 1, corrupt end marker, trailing JUNK, JSON extra root
  key, duplicate `"version"`, JSON version 2, empty hash, bad hash format) exit 1 with the expected
  stderr. `--verify-replay-golden` passes 2/2 (`placeholder_demo` `9effc228...`, `avsync_manual_scheduler`
  `92342fca...`, `total=2 checked=2 passed=2 failed=0 ok=1`).
- **Audio**: the harness generates its own 48 kHz stereo PCM16 sine fixtures (19244 bytes each,
  4800 frames, peak sample 16384 = amplitude 0.5) under the scratch work dir; these are synthetic
  routing fixtures, **not** game assets. With the fixture INI the runtime reports
  `blocks=20 nonzero_blocks=12 frames=16000 one_shots=2 voices_started=2 voices_finished=2
  peak=0.2400 manifest=loaded cue_requests=2 missing_assets=0 last_cue=se/CancelSelected
  last_status=Ok bus_master=0.8000 bus_bgm=0.7000 bus_sfx=0.6000 bus_voice=0.9000`, nonzero ticks
  `[3..8,13..18]`, 800 frames/tick; `peak=0.2400` matches the oracle `0.5 * 0.8 * 0.6` and the
  owner's C++ expected-peak tolerance. Note: the owner report's CLI audio probe line cites
  `peak=0.1758`, which differs from the observable runtime output here (`0.2400`); `0.1758` is not
  reproduced by the current binary and looks like a stale/typo value in the report text. Attenuated
  50/50 buses give `peak=0.1250`; clamped master=150 / SE=-20 gives silence (`peak=0.0000`,
  `nonzero_blocks=0`, ticks `[]`) while still counting 2 one-shots; missing INI creates the 464-byte
  default and mixes at 0.5000, then reloads clean; empty asset dir gives
  `last_status=AssetUnavailable`, `missing_assets=2`, zero one-shots; corrupt ClickButton WAV yields
  one playing Cancel and one missing asset (ticks `[13..18]`, peak `0.2400`); valid silent WAVs still
  count 2 one-shots and `Ok` (distinguishing silent content from missing/corrupt). Manifest schema:
  `dgps4.audio_cue_manifest/v1`, 890 assets, 100 cues, summary
  `{b12_assets:906, waves:890, playable_assets:890, total_cues:100}`, mix 48000 Hz/2 ch, SHA-256
  `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3`.
- **Gates**: repo `tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json`
  passes (`PARITY GATE PASS`, 6/6 synthetic entries, coverage_ok=True, manifest SHA-256
  `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`); `host-smoke --ticks 30`
  prints `HOST SMOKE PASS ticks=30 records=41
  sha256=275419f34d64688bfe1a2c052a031bd10d0125152ffbde6f5d0b74a6628ee67d
  screens=boot,title,gameplay final=gameplay`.

## Changes

New files only on branch `agent-43/help-p19`:

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `tools/p19/p19_oracles.py` | 55304 | `163a1aac09a13486d5b47d11e9cc1774393c87832809e6d771b0e0416e6ee4b3` |
| `tools/p19/p19_acceptance.py` | 98060 | `9721cefecbd75ffe451fd9e04d1820636d89f364fcef9972ac1b1fc1381706ef` |
| `tests/p19/test_p19_acceptance.py` | 28546 | `aea59edcfda7f33fdabe6455e2b0f775a052cf9c525c26aac0e6c4fcd56161ac` |
| `analysis/p19/p19_acceptance.json` | 88822 | `35761b481c3d82111069e3a77b1c9466b2c8df61f4f78a09f0b3985f48893ce7` |
| `reports/helpers/p19-agent-43.md` | this report | — |

- `tools/p19/p19_oracles.py`: independent implementations of GVAS (header parse, scalar/string/bool
  properties, BCS serialization, unknown-key preservation), INI parser + BCS known-key set +
  default/fixture byte fixtures + bus gain clamping, float32 repeat state machine, trace parser and
  non-config digest, PCM16 WAV builder/parser and expected-peak math, and a strict DGRP v1 binary +
  JSON codec (all five event kinds, duplicate-key detection, fixed canonical JSON `%.17g`/`%.9g`).
- `tools/p19/p19_acceptance.py`: CLI harness with `--runtime`, `--repo`, `--work-dir`, `--json-out`,
  `--scope` (`self_test,save,input,replay,audio,gates`), `--keep-work`; prints `[PASS]/[FAIL]` per
  check and a final `p19 acceptance: total=... passed=... failed=... ok=1/0`; exits 0 pass, 1 fail,
  2 usage/setup error. Command/output normalization keeps the results JSON deterministic and
  portable (no timestamps or temp paths).
- `tests/p19/test_p19_acceptance.py`: 19 unit tests covering every oracle + malformed inputs and
  hashes of the independent flow model; optional runtime smoke gated on `P19_RUNTIME`.
- `analysis/p19/p19_acceptance.json`: deterministic full-run evidence with per-check expected vs
  observed values (60 pass, 0 fail; runtime SHA-256, repo HEAD `0c0719e...`, group totals).

## Verification

Run from the helper worktree `C:\dgps4-a43\repo` (branch `agent-43/help-p19`):

```powershell
# 1. Unit tests for oracles (no runtime needed)
python -m unittest discover -s tests/p19 -p "test_*.py"
# -> Ran 19 tests ... OK (skipped=1)  [18 passed, optional runtime smoke skipped]

# 2. Optional end-to-end smoke with a runtime
$env:P19_RUNTIME='C:\dgps4-a43\build\p19-owner\bin\dg_runtime.exe'
$env:P19_REPO='C:\dgps4-a43\work\p19-owner'
python -m unittest discover -s tests/p19 -p "test_*.py" -k Optional -v
# -> test_acceptance_smoke_against_runtime ... ok; Ran 1 test ... OK; exit=0

# 3. Full acceptance harness against owner runtime built from 0c0719e
python tools/p19/p19_acceptance.py --runtime C:\dgps4-a43\build\p19-owner\bin\dg_runtime.exe `
  --repo C:\dgps4-a43\work\p19-owner --json-out analysis\p19\p19_acceptance.json
# -> p19 acceptance: total=60 passed=60 failed=0 ok=1  (exit 0)

# 4. Determinism check (second run to a temp path)
python tools/p19/p19_acceptance.py --runtime C:\dgps4-a43\build\p19-owner\bin\dg_runtime.exe `
  --repo C:\dgps4-a43\work\p19-owner --json-out C:\Users\RDP\AppData\Local\Temp\opencode\p19_accept_repeat.json
# exit 0; byte-identical to analysis/p19/p19_acceptance.json (sha 35761b48...)
```

Owner runtime build used for these runs (unchanged, in `C:\dgps4-a43\build\p19-owner`):
`cmake --build ... --config Release` via the owner's configured MSVC/Ninja host build, producing
`bin\dg_runtime.exe` (1,798,144 B, SHA-256 `d296c67d...`) and `dg_runtime_app_tests.exe`. Owner
worktree `C:\dgps4-a43\work\p19-owner` was detached at `0c0719e` with clean status during the runs.

Harness development notes (fixed before final run): the GVAS oracle's scalar property header
includes the u32 `child_count=0` field before `i32 size` and `u8 tag` (matching `src/save/src/gvas.cpp`),
the unknown-property rewrite `last_detail` includes `version=3 culture=en`, and the binary
logical-mismatch path exits before printing `replay=` stdout fields.

## Handoff / Next steps

- Rerun command for any future runtime revision:
  `python tools/p19/p19_acceptance.py --runtime <dg_runtime.exe> --repo <worktree> --json-out <file>`
  (add `--scope self_test,input` etc. for quick subsets); the harness needs Python 3.10+ stdlib only.
- Blockers carried from the owner task (not regressions, honestly unresolved here):
  converted game WAVs are absent from the cache, so the runtime reports `AssetUnavailable` for real
  cue assets; the harness deliberately generates synthetic PCM16 tone fixtures only to exercise
  mixing/bus/one-shot accounting and does not represent them as game audio. Full 42-command AV cue
  sequence acceptance still waits on the p17 EventScript VM. PS4 console execution remains PENDING
  (no console evidence claimed). Pre-existing unrelated CI failure:
  `tools/ci/test_audit_repo.py:141` expects `board_tasks == 140` while `board/tasks.json` has 225.
- Owner follow-up: reconcile the report's audio CLI probe `peak=0.1758` line with the observed
  `0.2400` (and optionally clarify that its `e1d345cb...` DGRP digest omits the trailing LF while the
  runtime's stored digest is `daa94b00...`).
- Next probe once p17 lands or converted game WAVs are wired: add a real-asset audio scope to
  `p19_acceptance.py` and record expected manifest-driven cue ticks/peaks from the actual WAV
  metadata rather than the synthetic fixtures.
