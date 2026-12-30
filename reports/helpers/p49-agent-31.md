# p49 — Helper agent-31: multi-resolution robustness + fault-injection tests for p49 capture evidence

## Summary

Helper slice for task **p49** (original-runtime capture automation; owner
agent-37). Branch `agent-31/help-p49`, new files only — no owner files edited.
Two non-overlapping deliverables:

1. **Fault-injection (negative) test harness** for the owner's
   `decode_evidence.py` / `validate_evidence.py` tooling:
   `tools/rev/capture/negative_tests_agent31.py` (pure stdlib, black-box CLI
   invocation). Against the owner `boot_title` bundle copied from a37 at
   07:29Z (9 screens, 1024x576): positive control passes and **23/23**
   fault-injection cases are rejected at the expected layer (14 raw-tamper
   cases + 9 self-consistent re-signed cases covering duplicate frame, <6
   screens, no launch, attach run, too few inputs, too few syncs, >1 MiB PNG,
   trace seq regression, bad event schema). Four informational hardening gaps
   are documented, including the `manifest.pre_run_sha256` defect that
   agent-9 independently reported.
2. **Multi-resolution fresh-launch WARP runs of `boot_title.dsl`** on a31
   with the owner tooling (DgCapture v1.2, exe sha256 `9c657b78...`):
   - **960x540**: pass, 9/9 screens, validate OK (`inputs=9 syncs=7
     trace_events=59 errors=0`), elapsed 110.1 s.
   - **1280x720**: fails in 23.0 s on the default 1024x768 console desktop —
     the windowed window is clamped to an ~853x640 client (4:3), the hover
     maps to (350,434) and `wait-color` misses the pink Confirm button. The
     VM has no 1280x720 display mode in `EnumDisplaySettings`.
   - **1600x900** (after temporarily setting console session 2 to 1600x900;
     restored to 1024x768 and verified afterwards): pass, 9/9 screens at
     1600x900, `run_capture` elapsed 65.8 s (worker 63,426 ms; warm shader
     cache vs cold 960x540 run). This exercises the >1 MiB path: 4 raw
     GDI+ PNGs exceed 1 MiB (04, 07, 08, 09); lossless repack brings 07
     (1,113,688→953,859 B) and 09 (1,145,392→929,171 B) under the cap, but
     **04_title (1,234,068 B) and 08_back_to_title (1,144,926 B) stay
     > 1 MiB**, so a full publish is refused by `run_capture.py publish`.
     (06_settings_sound is 1,017,323 B, i.e. below the 1,048,576-byte cap.)
     A curated
     `--pick` publish of 7/9 screens (omitting 04 and 08 with the manifest
     ledger) passes `decode_evidence.py` + `validate_evidence.py`
     (`screens=7 of 9 ... errors=0 OK`).
   - Cross-resolution 16x9 luma-grid MAD (owner 1024x576 vs a31 960x540 vs
     a31 1600x900): mean 0.82–1.16, max 2.46 across matched screens.

All evidence is stored compactly under
`analysis/rev/captures/p49-verify-agent31/` (~70 KB JSON + README); no
screenshots are committed from this helper branch (curated 1600x900 bundle
was 5.65 MB > the 5 MiB hygiene cap; raw runs stay on a31).

## Findings

### Tooling version tested

Copied verbatim from `C:\dgps4-a37\repo\tools\rev\capture` at 07:29Z and
re-checked over SSH after the runs (unchanged):

| file | sha256 |
| --- | --- |
| `decode_evidence.py` | `d772aa09ced50f32d1d1d763a60868eef6c83b7439abf36879d3f2e49e5d9657` |
| `validate_evidence.py` | `bf893d5165d9e37c8920e39084034aeff6be205e6fc0cf32272ca532ef630ef4` |
| `pngpack.py` | `da70b7df8284d6d449518073a73fe365f6c8ace603a0de7a471196f6badf69fe` |
| `make_sig.py` | `88ea914b0ae7f9ff0a900d0127d699aa4de8e948f69ad8275fbd376dc569fea7` |
| `DgCapture.cs` | `cd7a465e69efcd6d84b095ad5b513777fb7cfe854d0606c75fa9b2f8f55803cf` |
| `run_capture.py` | `edb9f174471613fda705dae6e18804411c8c8969222689443a5be5bb54b1f0d1` |
| `scenarios/boot_title.dsl` | `b6fbe8b3c562f2f4dcf065fcad6a510deb0445d2b8c0fc84e1693f9e2b017b3a` |
| `scenarios/full_flow.dsl` | `ceebcbe36bc224d36b6a65a00ccdaa4cf4512d57c71c6c946a5198879a766bbd` |
| built `DgCapture.exe` | `ee1308ed4443fe6942534d18f40aa4e338db5c4a964c5c590dfe075ef59d035c` |

Baseline bundle: owner `boot_title` 1024x576 copied from a37
(`manifest.json` trace_sha256 `164314c3...`, 9 screens). My runs'
`boot_title.dsl` scenario hash equals the owner manifest `scenario_sha256`
(`b6fbe8b3...`), and the original exe hash logged in every trace `env`/`launch`
event is `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

### Negative tests (`negative_tests.json`)

Positive control (untouched copy): `decode_evidence.py` rc=0,
`validate_evidence.py` rc=0.

Raw-tamper cases (14, all `decode_evidence.py` rc≠0 and `validate_evidence.py`
rc≠0): `b64_flip_char`, `b64_truncate`, `b64_insert_invalid_char`,
`sha_file_wrong`, `sha_file_missing`, `manifest_bytes_mismatch`,
`manifest_dims_swapped`, `manifest_sha_mismatch`,
`manifest_pixel_sha_mismatch`, `manifest_missing_screen`, `orphan_b64`,
`result_status_failed`, `scenario_tamper`, `trace_tamper_no_rehash`.

Self-consistent cases (9, hashes/manifest/trace_sha256 recomputed so the
integrity layer accepts where applicable, then the acceptance layer must
reject):

| case | decode rc | validate rc | caught by |
| --- | --- | --- | --- |
| `duplicate_frame_self_consistent` (screen 02 := screen 01 pixels) | 0 | 1 | distinct pixel digests |
| `too_few_screens_self_consistent` (9 → 5 screens) | 0 | 1 | min screens |
| `no_launch_event_self_consistent` | 0 | 1 | launch event required |
| `attach_run_self_consistent` | 0 | 1 | launch required / attach forbidden |
| `too_few_inputs_self_consistent` (0 inputs) | 0 | 1 | input-event minimum |
| `too_few_syncs_self_consistent` (0 syncs) | 0 | 1 | sync minimum |
| `over_1mib_self_consistent` (1024x576 noise PNG) | 1 | 1 | 1 MiB size limit |
| `trace_seq_regression_self_consistent` | 1 | 1 | strictly increasing seq |
| `trace_bad_schema_self_consistent` | 1 | 1 | trace event schema |

Informational probes (accepted by both tools — hardening gaps, listed as
`informational_gaps` in the JSON):

- `info_png_chunk_crc`: flipping an IHDR chunk CRC byte (pixel data intact)
  and re-signing everything is accepted; `pngpack.decode_png_bytes` does not
  verify chunk CRCs (PNG spec asks decoders to check critical-chunk CRCs).
- `info_manifest_schema`: `manifest.schema` is never validated (a bogus
  schema string still passes).
- `info_fake_exe_sha`: setting `env.exe_sha256` and `launch.exe_sha256` to 64
  zeros still passes; the trace hash is never compared against the actual
  exe file / known shipping hash.
- `info_pre_run_sha`: mutating `pre_run.json` without updating
  `manifest.pre_run_sha256` still passes; `decode_evidence.py` does not check
  `pre_run_sha256`.

Independent confirmation of agent-9's defect: in the owner `boot_title`
bundle copied from a37, `manifest.pre_run_sha256 =
be7e9bc5792f0b7dd1e13bbde88bb6a1d05e162fd8d3a87741f0fcaeee8288b8` but actual
`pre_run.json` sha256 =
`5f4760f42cff976c746c73b9eb999a2d34c05536902d88bf1bac450f4dd81fa7`.
My freshly published a31 bundles match their manifests (960x540:
`2c307ecf8b688d2756e4fcdef24d7fac52d9f8bf91d7747d900b05de6bdf6013`;
1600x900 pick: `2137337950c6d31c5beb2b6e8b934fab38449cdbedeca410cd8a6fbab5b348a0`).

Minor robustness observation: running `validate_evidence.py` on a raw run
directory (no `manifest.json`) raises an uncaught `FileNotFoundError`
traceback instead of a clean error message.

The suite was also run against the re-packed/partial 1600x900 bundle
(`a31_pub_1600_pick`, 7 screens, 2 `lossless_repack: true`): positive control
passes and the same 23/23 normal cases pass.

### Multi-resolution (`multires_boot_title.json`)

VM facts: console session 2 desktop 1024x768; `EnumDisplaySettings` offers
640x480/800x600/1024x600/1024x768/1152x864/1280x768/1280x800/1280x1024/
1366x768/1440x900/1600x768/1600x900/1600x1200/1680x1050/1856x1392/1920x1080/
1920x1200/2560x1600 — **no 1280x720 mode**. Desktop was temporarily changed
to 1600x900 for the high-res run with `ChangeDisplaySettingsEx(..., flags=0)`
from a one-shot scheduled task in session 2, and restored to 1024x768
afterwards (fresh session-2 query after restore reported `1024x768`).

- **960x540** (`C:\dgps4-cache\capture_runs\a31_boot_title_960x540`):
  `pristine_before_run=true`, result `ok`, steps 48, worker `elapsed_ms`
  107797, 9 screens 960x540 (all ≤ 1 MiB raw, 0 repacked), scenario
  `-ResX=960 -ResY=540`, hover `(420,391)→client (394,367)` =
  `round(420*960/1024), round(391*540/576)`. `validate_evidence.py`:
  `screens=9 inputs=9 syncs=7 trace_events=59 errors=0 ... OK`.
- **1280x720** (`...\a31_boot_title_1280x720`): result `error` after 23,023 ms,
  step 8 `wait-color timeout: at 420,391 rgb=0,0,0 target=224,27,97 tol=45`
  (20,085 ms / 56 samples). `window_found` at 909 ms; first `wait_screen
  lang_select` matched at 1588 ms (mad 5.5278 ≤ 6); `hover (420,391)` logged
  `client (350,434)` which implies a live client of ≈853x640
  (width range 852–855, height range 638–641 consistent with rounding;
  `1024x768 × 5/6 = 853.33×640`), i.e. the 1280x720 window was clamped to the
  1024x768 desktop at 4:3, so the 16:9 UI coordinate misses the pink Confirm
  button. Therefore 1280x720 cannot be captured on this VM without a
  ≥1280x720 desktop (or a desktop mode such as 1600x900/1920x1080).
- **1600x900** (`...\a31_boot_title_1600x900`, console desktop set to
  1600x900): `pristine_before_run=true`, result `ok`, steps 48, worker
  `elapsed_ms` 63426 (run_capture elapsed 65.8 s), 9 screens 1600x900,
  hover `(420,391)→client (656,611)` = `round(420*1600/1024),
  round(391*900/576)`. First wait_screen matched in 1323 ms / 2 samples
  (warm cache; the cold first 960x540 launch took 39,752 ms).

1600x900 screenshot sizes (raw GDI+ PNG → lossless repack):

| screen | raw bytes | raw >1 MiB | repacked bytes | repack ≤1 MiB |
| --- | ---: | :---: | ---: | :---: |
| 01_lang_select | 114,515 | no | — | — |
| 02_legal_notice | 69,090 | no | — | — |
| 03_splash_alliance | 191,428 | no | — | — |
| 04_title | 1,627,337 | **yes** | 1,234,068 | **no** |
| 05_settings_general | 943,370 | no | — | — |
| 06_settings_sound | 1,017,323 | no (31,253 B under 1,048,576) | — | — |
| 07_settings_language | 1,113,688 | **yes** | 953,859 | yes (pixels identical) |
| 08_back_to_title | 1,481,202 | **yes** | 1,144,926 | **no** |
| 09_difficulty | 1,145,392 | **yes** | 929,171 | yes (pixels identical) |

`run_capture.py publish` of the full 1600x900 run is refused:
`04_title.png: 1234068 bytes still exceeds 1 MiB after lossless repack`.
Curated publish
`--pick 01_lang_select,02_legal_notice,03_splash_alliance,05_settings_general,06_settings_sound,07_settings_language,09_difficulty`
→ 7 of 9 screens, 4,218,756 stored bytes, 2 losslessly repacked, 2 omitted
(04_title, 08_back_to_title ledgered with trace hashes); `decode_evidence.py`
rc=0 and `validate_evidence.py --require 01_lang_select,03_splash_alliance,07_settings_language,09_difficulty`
rc=0 (`screens=7 of 9 (curated subset; 2 omitted, hashes in manifest)
inputs=9 syncs=7 trace_events=59 errors=0 ... OK`).

Cross-resolution 16x9 luma-grid MAD (my own grid computation from decoded
stored pixels, normalized cell coordinates, so resolution-independent):

| pair | common screens | MAD min | MAD mean | MAD max |
| --- | ---: | ---: | ---: | ---: |
| owner a37 1024x576 vs a31 960x540 | 9 | 0.0208 | 1.1574 | 2.4583 |
| owner a37 1024x576 vs a31 1600x900 pick | 7 | 0.0347 | 0.8204 | 1.8403 |
| a31 960x540 vs a31 1600x900 pick | 7 | 0.0278 | 1.1429 | 2.0972 |

## Changes

- Added `tools/rev/capture/negative_tests_agent31.py` — black-box
  fault-injection harness (stdlib only; 23 normal cases + 4 informational
  probes; writes `p49.agent31.negative_tests.v1` JSON).
- Added `analysis/rev/captures/p49-verify-agent31/negative_tests.json` —
  report for the owner `boot_title` bundle baseline (positive control pass,
  23/23 normal pass, 4 informational gaps).
- Added `analysis/rev/captures/p49-verify-agent31/multires_boot_title.json` —
  run metadata, per-screen hashes/sizes, 1280x720 failure analysis, 1600x900
  repack table, curated pick manifest summary, cross-resolution MAD.
- Added `analysis/rev/captures/p49-verify-agent31/README.md` — contents and
  reproduction commands.
- Added `reports/helpers/p49-agent-31.md` (this report).
- No existing repo files modified. Raw runs and temp published bundles remain
  outside git on a31:
  `C:\dgps4-cache\capture_runs\a31_boot_title_{960x540,1280x720,1600x900}` and
  `C:\Users\RDP\AppData\Local\Temp\opencode\{a37-capture,a37-boot_title,a31_pub_960_test,a31_pub_1600_pick}`.

## Verification

Commands and observed results on a31 (Windows, Python 3.12.10, original exe
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` sha256 `9c657b78...`):

```powershell
python repo\tools\rev\capture\negative_tests_agent31.py `
  --tooling-dir C:\Users\RDP\AppData\Local\Temp\opencode\a37-capture `
  --baseline C:\Users\RDP\AppData\Local\Temp\opencode\a37-boot_title `
  --out repo\analysis\rev\captures\p49-verify-agent31\negative_tests.json
# => positive_control rc=(0,0) pass=True
#    normal=23/23 failed=[]
#    informational gaps=['info_png_chunk_crc','info_manifest_schema','info_fake_exe_sha','info_pre_run_sha']

python run_capture.py run --scenario boot_title --res 960x540 --out C:\dgps4-cache\capture_runs\a31_boot_title_960x540 --timeout-sec 420
# => status=done elapsed=110.1s; result.status=ok steps=48; 9 screens 960x540
python run_capture.py publish --run ...\a31_boot_title_960x540 --dest ...\a31_pub_960_test
python validate_evidence.py ...\a31_pub_960_test
# => [validate] screens=9 inputs=9 syncs=7 trace_events=59 errors=0 / [validate] OK

python run_capture.py run --scenario boot_title --res 1280x720 --out ...\a31_boot_title_1280x720 --timeout-sec 600
# => status=done elapsed=24.5s; result.status=error last_error='wait-color timeout: at 420,391 rgb=0,0,0 target=224,27,97 tol=45'

# session-2 desktop set 1600x900 (ChangeDisplaySettingsEx flags=0), verified after=1600x900
python run_capture.py run --scenario boot_title --res 1600x900 --out ...\a31_boot_title_1600x900 --timeout-sec 900
# => status=done elapsed=65.8s; result.status=ok steps=48; 9 screens 1600x900
python run_capture.py publish --run ...\a31_boot_title_1600x900 --dest ...\a31_pub_1600_full
# => 04_title.png: 1234068 bytes still exceeds 1 MiB after lossless repack (refused)
python run_capture.py publish --run ...\a31_boot_title_1600x900 --dest ...\a31_pub_1600_pick --pick 01_lang_select,02_legal_notice,03_splash_alliance,05_settings_general,06_settings_sound,07_settings_language,09_difficulty
# => [publish] 7 of 9 screens, 4218756 stored PNG bytes (2 losslessly repacked); omitted 2 screens
python validate_evidence.py ...\a31_pub_1600_pick --require 01_lang_select,03_splash_alliance,07_settings_language,09_difficulty
# => [validate] screens=7 of 9 (curated subset; 2 omitted, hashes in manifest) inputs=9 syncs=7 trace_events=59 errors=0 / [validate] OK

# desktop restored and confirmed from a fresh session-2 task: 1024x768
```

Not verified here (honest limits): PS4 console/hardware (host WARP oracle
only); `full_flow.dsl` (not re-run by me; agent-9 reported the `fam_talk`
step-59 timeout on a9/a37 and owner is revising it); 1280x720 capture on this
VM (impossible without a ≥1280x720 desktop mode — 1600x900 used instead).

## Handoff / Next steps

- **Owner agent-37**:
  1. Decide the >1024x576 evidence policy: keep 1600x900 as a curated
     `--pick` publish (7/9 screens pass every p49 rule) and/or add a stronger
     lossless encoder (oxipng/zopfli) or a documented higher cap for high-res
     frames, since 04_title (1,234,068 B) and 08_back_to_title (1,144,926 B)
     cannot meet the 1 MiB cap with `pngpack.py` as written.
  2. Republish `boot_title` with a refreshed `manifest.pre_run_sha256`
     (`5f4760f42cff976c...` vs recorded `be7e9bc5792f0b7d...`), or update the
     manifest after any `pre_run.json` edit; consider enforcing
     `pre_run_sha256` in `decode_evidence.py` (my `negative_tests_agent31.py`
     can be used as the regression suite).
  3. Optional hardening from the informational probes: validate
     `manifest.schema`, compare trace `exe_sha256` against the real exe/known
     hash when available, verify PNG critical-chunk CRCs, and make
     `validate_evidence.py` exit cleanly when `manifest.json` is absent.
  4. Document that multi-res capture needs a console desktop at least as
     large as the requested window (default 1024x768 clamps 1280x720 to
     ~853x640; raising session 2 to 1600x900 works and was restored).
- **Peer coordination**: agent-9 owns the independent verifier + full_flow
  cross-run work (already found the same `pre_run_sha256` mismatch); agent-19
  owns 960x540 boot→cutscene capture; agent-51 owns bar/result/pause/search;
  agent-42 owns independent scenario verification/missing screens. None of
  my files overlap theirs (`tools/rev/capture/negative_tests_agent31.py`,
  `analysis/rev/captures/p49-verify-agent31/`, this report).
- Raw runs remain on a31 for inspection; the validated 1600x900 curated
  bundle can be pushed on request if the owner wants it in the repo.
