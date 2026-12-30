# p49 helper evidence — agent-57 (independent fresh-launch replicates + coverage matrix)

All files here are compact derived evidence (no raw game binaries, no PNGs).
Raw runs stayed on agent-57 under `C:\dgps4-cache\capture_runs\a57_*`.

## Tooling hashes (copied read-only from agent-37's tree for the runs)

| file | sha256 |
|---|---|
| `run_capture.py` | `edb9f174471613fda705dae6e18804411c8c8969222689443a5be5bb54b1f0d1` |
| `DgCapture.cs` | `cd7a465e69efcd6d84b095ad5b513777fb7cfe854d0606c75fa9b2f8f55803cf` |
| `scenarios/full_flow.dsl` v2 | `588b6a5a63c670fd19cef2c470cca890828e11752010c7eb44d76f23cc6ce650` (399 lines) |
| `scenarios/full_flow.dsl` v3 | `8055d3bbfeaed3c658121ea88a239d44ead2aa0b9745f724cd1f5e8aa2b7c9bd` (403 lines) |
| `scenarios/boot_title.dsl` | `b6fbe8b3c562f2f4dcf065fcad6a510deb0445d2b8c0fc84e1693f9e2b017b3a` |
| original exe (expected) | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |

## Runs (all on a57, D3D11 WARP, 1024x576, fresh process launch)

1. **`full_flow.dsl` v2 verbatim, pristine userdata** — status `error`, 243 steps,
   646,035 ms (result.json; 647.7 s wall in run_capture log), 36 screens
   (`01..33` including `20a/20b/22b`), last_error
   `wait-screen timeout: sig=level_result mad=57.2847 > 8`.
   Evidence: `full_flow_v2_a57_matrix.json`, `full_flow_v2_a57_result.json`,
   `full_flow_v2_a57_trace.jsonl`.
2. **`full_flow.dsl` v3 verbatim** (fresh launch, run_capture reset userdata) —
   status `error`, 243 steps, 597,683 ms (599.9 s wall), 36 screens, last_error
   `wait-screen timeout: sig=level_result mad=59.3194 > 8`.
   Evidence: `full_flow_v3_a57_matrix.json`, `full_flow_v3_a57_result.json`,
   `full_flow_v3_a57_trace.jsonl`.
3. **`boot_title.dsl` verbatim** — status `ok`, 48 steps, 61,458 ms (63.3 s wall),
   9 screens, 8/8 sync gates OK.
   Evidence: `boot_title_a57_matrix.json`, `boot_title_a57_result.json`,
   `boot_title_a57_trace.jsonl`.
4. **Owner a37 v3 raw run** (copied read-only from `C:\dgps4-a37\...\capture_runs\full_flow`
   into agent-57 temp for analysis; scenario sha == v3) — status `error`, 243 steps,
   670,761 ms, 36 screens, last_error `wait-screen timeout: sig=level_result mad=55.9792 > 8`.
   Evidence: `full_flow_v3_a37_matrix.json` (raw trace/screens not committed; only the
   matrix derived from them).

## Comparisons (`p49_agent57_coverage.py compare`)

- `compare_boot_title_a57_vs_owner37.json` — a57 fresh boot_title vs owner-37 published
  boot_title bundle (`p49caps/boot_title`): 9/9 common shots, grid MAD mean 0.8395,
  max 2.2083, mean abs RGB max 2.9281.
- `compare_full_flow_v3_a37_vs_a57.json` — owner a37 v3 raw run vs a57 v3 raw run:
  36/36 common shots, grid MAD mean 6.8856, max 46.2361 (both end desynced in the same
  round section; early shots agree closely).
- `compare_full_flow_a57_v2_vs_v3.json` — a57 v2 vs a57 v3: 36/36 common, grid MAD mean
  6.9983, max 49.6042 (v3's turn-1 reorder changes timing but not the round-section
  endpoint).

## Regenerating

```powershell
python tools\rev\capture\p49_agent57_coverage.py selftest
python tools\rev\capture\p49_agent57_coverage.py matrix <run-or-bundle> --sigs <sigs-dir> --json-out out.json
python tools\rev\capture\p49_agent57_coverage.py compare <A> <B> --json-out compare.json
```

`matrix` exits non-zero when the acceptance gate fails (use `--allow-fail` to
still emit JSON); raw runs with an individual PNG > 1 MiB report a size integrity
error until the publish step losslessly repacks it.
