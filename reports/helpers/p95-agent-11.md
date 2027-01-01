# p95 helper (agent-11) — independent final-gate rerun, fixed-ELF artifact verification, and PS4 audio wiring gap

## Summary

Independent p95 helper work (branch `agent-11/help-p95`) on the current owner
candidate `origin/agent-2/p95` @ `a900566a` and on the latest fixed-ELF p95+p87
package built on agent-30 (`p93_a44_final_p95p87`, PKG sha256 `c1d9a22a...`).
**Truthful verdict: BLOCKED / NOT RELEASE_READY** — `release_gate.py` exits 2
with 15 blockers, `release_truth_gate.py` exits 3 (`PENDING`, 12/12 console
gates PENDING, 0 verified PASS), and no canonical fixed-ELF v2.1 package is
published or console-tested.

Confirmed in this run:

- Candidate gate rerun (`work/cand`, clean worktree at `a900566a`):
  release_gate **BLOCKED rc 2 (15 blockers)**, truth gate **PENDING rc 3
  (12/12 PENDING, 0 truth errors)**, `verify_p30_release.py` reference **PASS
  37/37 rc 0**, strict placeholder scan **PASS 0 findings / 290 files rc 0**,
  clean clang 20.1.8 + Ninja build rc 0, **ctest 197/197 PASS** (48.73 s).
- Fixed-ELF artifact `a44` (`p93_a44_final_p95p87`, PKG 2,784,952,320 B sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, ELF
  8,561,560 B sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`)
  passes all independent static crash-fix checks: 3/3 boot pins exact
  (`f65d1295`, `f393fbe3`, `a706f8b9`), 3 identical uniform720 movie manifest
  copies (`370f53cf`), 7/7 shaders match the p92 shader manifest, ELF has 0
  `C:/` / `Program Files` tokens and exactly 1 `/app0/assets/shaders`.
- Audio and movie payload chains are genuinely real and byte-exact:
  **72/72** audio checks on 890 entries (988,820,236 raw PCM bytes in 4 packs,
  every payload decoded and sha256-matched to `analysis/audio/audio_fragment.json`)
  and **2252/2252** movie checks on 85 payloads (118,386,369 B; manifest
  `370f53cf`). Both also pass on the earlier fixed-ELF `a59` extract
  (`p93_a59_final`, PKG sha256 `85696293...`, ELF `f5f288ed...`).
- **New blocking gap:** the PS4 runtime never wires those verified audio packs
  to the audio device. `src/ps4_app` supplies no clips to the cue provider,
  never renders `CueController`, discards cue events (`(void)cue_events;`), and
  adds no voices to the `Ps4AudioRuntime` mixer. The final ELF `a1b86d9f`
  (and `f5f288ed`) links `dg::audio::AudioService`=0,
  `AssetRegistryCueAssetProvider`=0, `WavCueAssetProvider`=0, `AppAudio`=0 and
  contains 0 `assets/packs/audio` / `audio/bgm` strings. On PS4 this outputs
  silence (no BGM/SE/voice) despite intact packs.
- **User crash status:** the interim `6c411665` package crash root causes
  (missing 3 boot-required `/app0` inputs + mangled host shader path in ELF
  `d6942f9a`/`be81fbd2`) are eliminated in the static `a44` artifact, but
  `a44` is unpublished, has no verified build-commit provenance, and has zero
  PS4 console runs (`0/12` console gates PASS). The crash fix is therefore
  **not yet verified on PS4 in a final published package**.

## Findings

### 1. Exact final gate rerun on owner candidate `a900566a`

Candidate: `origin/agent-2/p95` = `a900566a502579624460917ada274978ec62195b`
(committed 2026-12-30 19:30 UTC; re-fetched 2027-01-01T00:46:34Z, unchanged).
Worktree: `C:/dgps4-a11/work/cand` (branch `a11/cand-p95`, dirty=false).

| Command (in `work/cand`) | Exit | Observed result |
|---|---|---|
| `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out <art> --tree-label a900566a-in-work-cand` | **2** | `verdict.status=BLOCKED`, `release_ready=false`, **15 blockers**, console gates `0 PASS / 12 PENDING / 0 FAIL`; components: 8 PASS, 5 BLOCKED (`release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`), 1 FAIL (`no_placeholder`) |
| `python tools/ci/release_truth_gate.py --root . --json --out <art>` | **3** | `verdict.status=pending`, 12 gate rows PENDING, 0 verified PASS, 0 doc FAIL, `truth_errors=[]`, static marker coverage `all_full=true`/`all_covered=true`, 0 warnings |
| `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out <art>` | **0** | `mode=reference`, `verdict=PASS`, checks 37/37, failed=0, errors=0, warnings=0 |
| `python tools/ci/check_wave5_no_placeholders.py --strict` | **0** | `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=290 strict=True` |
| `cmake -S ... -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/Program Files/LLVM/bin/clang++.exe` + `cmake --build ... -j 8` | **0** | configure/build clean; clang 20.1.8, CMake 3.31.6, Ninja 1.13.2 |
| `ctest --test-dir C:/dgps4-a11/work/build-cand-p95 --output-on-failure -j 4` | **0** | **100% tests passed, 0 failed out of 197** (48.73 s real) |

Staleness caveat (verified from the release-gate JSON): `release_gate.py`
aggregates the committed `analysis/release_gate/final` bundle (36 anchored
files, signoff sha256 `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`),
which is the stale p85 snapshot. Two of its 15 blocker lines are contradicted
by the live tree: the bundle's `no_placeholder` says 85 findings across 213
files while the live strict scan is PASS 0/290; `p28_runtime` says
`ps4_entry.cpp` does not reference `RuntimeEngine` while the live
`src/ps4_app/ps4_entry.cpp` constructs it (lines 476+). The **BLOCKED**
verdict still stands on live criteria: 0/12 console gates PASS, no published
canonical fixed-ELF v2.1 package, original parity not demonstrated, and the
audio wiring gap in Finding 5.

Candidate integration state (verified locally):
`git merge-base --is-ancestor 5ad3c14a a900566a` rc 1 and
`... 110606d3 a900566a` rc 1 — the p87 merge helper commit `5ad3c14a`
(`agent-1/help-p95`, reported 198/198 ctest) and the P95-30 cross-review
`110606d3` are **not** in the owner candidate. Agent-1's P95-30 verifier result
(reported on `110606d3`, not rerun by me) is 12 PASS / 2 WARN / 2 FAIL: stale
gameplay data source pins (`compile_gameplay_data.py --check` fails),
level-advance/rule-cost APIs unwired, and `MultiplyCostCoin` applied after
native `GetRerollCost`. `reports/tasks/p95.md` is still absent on
`origin/agent-2/p95`.

### 2. Fixed-ELF package artifacts on agent-30 (independent hashes)

| Artifact | PKG bytes / sha256 | ELF bytes / sha256 | eboot sha256 | Notes |
|---|---|---|---|---|
| `p93_a44_final_p95p87` (latest, p95+p87) | 2,784,952,320 / `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (independently re-hashed on a30) | 8,561,560 / `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` | oelf `8314eaeb...`; extras 321 (191,388,946 B); build-info 28/0 PkgTool validate, 421/421 extract match; extracted uroot has 422 files; **unpublished**, **no console run** |
| `p93_a59_final` (earlier) | 2,784,821,248 / `85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0` | 8,424,520 / `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | `75457076f277c82b21415879c6d7fe49c24879d586d97316d5db11254c000436` | extras 321; same audio/movie checks pass; older ef7b95f4 tree |

`a44` **provenance gap:** `out/build-info.txt` (sha256 `2f973fc0...`) records
no git commit or tree. `p93_a44_final_p95p87/tree/.git` is a gitfile pointing
to `C:/dgps4-a30/repo/.git/worktrees/pkgtree`, and `git rev-parse HEAD` fails
("gitfile does not point to a valid repository"). Agent-44's
`evidence_agent44_final.json` claims 139/139 checks and source tip
`origin/agent-1/help-p95@5ad3c14a`; that claim cannot be proven from package
metadata.

Static crash-fix contents verified inside the extracted `a44` uroot (PkgTool
extract dir `build/package-work/extract/uroot`; `uroot/eboot.bin` sha256 =
`38ff5b9e...` matches the out eboot):

| Boot-required input | Expected sha256 | Actual in `a44` uroot |
|---|---|---|
| `analysis/gameplay/blueprint_probe.json` (119,926 B) | `f65d1295...4a92f9` | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` MATCH |
| `analysis/gameplay/extracted/event_scripts/title.json` (8,457 B) | `f393fbe3...3756d` | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` MATCH |
| `analysis/video/video_inventory.json` (491,557 B) | `a706f8b9...80817` | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` MATCH |

Other `a44` contents: `assets/manifest.json` `e74af7a2...` (10 packs, 2,681
entries); `prepared_movies_manifest.json` `370f53cf...` byte-identical in
`movies/`, `assets/`, `analysis/video/`; `data/audio/audio_cue_manifest.json`
`2d0a4858...` and `audio_catalog.json` `847cc479...` byte-identical to repo
copies; 7 shaders (`clear.frag.sb` 240 B `be391a2b...`, `dg_2d.frag.sb` 340 B
`411de9fa...`, `dg_2d.vert.sb` 228 B `7a93aa8f...`, `dg_scene3d.frag.sb` 384 B
`3bde9545...`, `dg_scene3d.vert.sb` 308 B `78423400...`, `tri_static.frag.sb`
248 B `a85b5ac8...`, `tri_static.vert.sb` 304 B `dbc2c7f4...`) all match
`reports/evidence/p92/shader-manifest.json`.

### 3. Audio and movie payload parity (real assets verified)

`tools/ps4/p95/agent11/verify_audio_media_parity.py` (fail-closed, 72 checks)
run against the `a44` extracted uroot (and separately `a59`): **PASS 72/72,
0 failed**:

- `analysis/audio/audio_fragment.json` (sha256 `aa328659...`): 890 in-game
  audio entries, 988,820,236 raw PCM bytes (bgm 31, me 6, se 144, voice 709;
  73 stream + 817 on-demand; all `pcm_s16le`/`codec=none`).
- `analysis/audio/extracted_manifest.json`: 898 records = 890 in-game + 8
  editor assets (1,521,924 B); every in-game record maps 1:1 to the fragment;
  WAV `bytes - 44` equals fragment `raw_size`, sample rate/channels/duration
  match, 890/890 frames*channels*2 consistency.
- Shipped packs decoded with the repo's `tools/assets/dgpack.py` parser and
  payload decoder; every entry's raw bytes sha256/size matched both the
  fragment and `assets/manifest.json` (offset/align/raw_size):
  - `audio.dgpack` 5,059,540 B — 6 entries (me), 5,059,028 raw B
  - `audio_bgm.dgpack` 566,989,288 B — 31 entries (bgm), 566,938,200 raw B
  - `audio_se.dgpack` 59,436,256 B — 144 entries (se), 59,413,116 raw B
  - `audio_voice.dgpack` 358,782,048 B — 709 entries (voice), 357,409,892 raw B
- Cue manifest (890 playable assets/100 cues), loop flags, catalog sizes/shas
  all consistent; `data/audio/*.json` inside uroot byte-identical to repo.

`tools/ps4/p95/agent11/verify_uniform720_manifest.py` (carried from p93 helper)
run against `a44` uroot and `a59` uroot: **PASS 2252/2252 checks, 0 failed**:
manifest `370f53cf...` (292,017 B, 85 outputs, all 1280x720 High@L4.0 transcode,
85/85 audio tracks, faststart, no ctts), 3 copies identical, payloads 85/85
(118,386,369 B total; input 484,012,981 B), pack digest
`a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`, 19 clips
changed vs the action-policy manifest (input shas unchanged). No ffprobe on
this host (ISO-BMFF structure checks passed; ffprobe_checked=0).

### 4. User crash report (`6c411665`) — root cause and current status

Fleet-confirmed root causes (a21/a34/a39/a4; I did not re-download the interim
file): (1) interim `6c411665` staging was missing the 3 boot-required inputs
listed above and carried the stale action-policy movie manifest; (2) interim
ELF `d6942f9a` and candidate ELF `be81fbd2` embedded the host path
`C:/Program Files/Git/app0/assets/shaders`, breaking GNM shader loading before
title. I independently confirmed that the fixed `a44` artifact contains the 3
exact boot pins, the uniform720 manifest, 7/7 shader payloads, and ELF
`a1b86d9f` with `C:/`=0, `Program Files`=0, `/app0/assets/shaders`=1 (static
checks only). Because `a44` is unpublished, has no verifiable source commit,
and no PS4 console run exists (0/12 console gates PASS, 12 PENDING), the
crash fix is **not** verified on PS4 hardware in a final package and must not
be signed off.

### 5. New blocking gap: PS4 audio playback is not wired (silent output)

Verified from candidate source (`a900566a`) and both fixed ELFs:

- `src/ps4_app/runtime_engine.cpp`: line 139 `dg::audio::MemoryCueAssetProvider
  cue_provider;`, line 140 `dg::audio::CueController cue_controller;`; lines
  491/499 load `data/audio/audio_cue_manifest.json` and call
  `cue_controller.init(cue_manifest, &cue_provider, &audio_error)`; lines
  283-285 call `takeEvents()` and discard the result with `(void)cue_events;`.
- Nothing in `src/ps4_app` calls `putClip`, `putStreamClip`,
  `putStreamFactory`, constructs `AssetRegistryCueAssetProvider` or
  `WavCueAssetProvider`, or calls `cue_controller.renderFloat/renderInt16`
  (the provider stays empty, so even a surfacing of events would have no PCM).
- `src/ps4_app/ps4_runtime_ports.cpp`: line 300 creates
  `dg::audio::Mixer(48000, 64)` and line 305 opens `Ps4AudioRuntime` with it;
  there are zero `addOneShot`/`addStreaming` calls in `src/ps4_app` (callers
  exist only in `src/audio/src/cue_controller.cpp` internal mixer, host
  `src/host_av/host_av_player.cpp`, perf harness and `src/slice`).
- `llvm-nm --demangle` on `a44` ELF `a1b86d9f` (18,185 symbol lines):
  `Ps4AudioRuntime` 27, `CueController` 88, `MemoryCueAssetProvider::putClip`
  1 (body only), but `dg::audio::AudioService` **0**,
  `AssetRegistryCueAssetProvider` **0**, `WavCueAssetProvider` **0**,
  `dg::app::AppAudio` **0**. String counts: `assets/packs/audio` **0**,
  `audio/bgm` **0**, `data/audio/audio_cue_manifest.json` **1** (identical
  counts on `f5f288ed`). `EventRouter`'s `RuntimeAudioService` only records
  events in `RuntimeState` (`src/event_runtime/src/event_router.cpp:223-232`),
  it does not play PCM.
- The audio marker gate only checks device open/running/48 kHz/stereo/zero
  device errors from `Ps4AudioRuntime` telemetry; it does not observe rendered
  sample content, so a silent mixer still satisfies the open/running marker.

`tools/ps4/p95/agent11/audit_audio_wiring.py` encodes these checks: 16 total,
6 sanity checks pass, **10 wiring checks fail → `AUDIO_WIRING_GAP`, rc 1**.
The packs are real and byte-exact, so the owner fix is runtime wiring (supply
pack-backed clips/streams through `AssetRegistryCueAssetProvider` or an
equivalent loader, drive `CueController` playback, and pump its PCM into
`Ps4AudioRuntime`/the device mixer), not asset regeneration.

## Changes

Added on branch `agent-11/help-p95` (no owner source/data modified):

- `tools/ps4/p95/agent11/verify_audio_media_parity.py` — fail-closed audio
  chain verifier (fragment ↔ extracted manifest ↔ cue/catalog ↔ shipped
  manifest and dgpack payloads), 41 checks without packs / 72 with `--root`.
- `tools/ps4/p95/agent11/audit_audio_wiring.py` — 16-check static audit of
  `src/ps4_app` + ELF (strings/symbols) for audible playback wiring; exits 0
  only when wired.
- `tools/ps4/p95/agent11/verify_uniform720_manifest.py` — carried from the
  p93 helper work; verified the 85-movie payload chain and 3 manifest copies.
- `reports/evidence/p95/agent11/` (all results below):
  - `gates_a900566a.json` (sha256 `e5fac181...`): exact gate commands,
    verdicts, all 15 blockers, component statuses.
  - `artifact_crashfix_a44.json` (sha256 `6afaab66...`): artifact hashes,
    boot pins, manifests, shaders, ELF scan, provenance gap.
  - `audio_parity_a44.json` (sha256 `e44359cc...`): full 72-check audio run.
  - `movies_parity_a44_summary.json` (sha256 `c6f8f30e...`): 2252-check movie
    summary.
  - `audio_wiring_audit_a44.json` (sha256 `6d6de2d4...`): 10 failed / 6 passed
    wiring audit.
- Tool sha256: `verify_audio_media_parity.py` `8299e38c...`,
  `audit_audio_wiring.py` `63adc025...`, `verify_uniform720_manifest.py`
  `eaa3bcbd...`.

## Verification

All commands run on this RDP (Windows, Python 3.12.10, clang 20.1.8, CMake
3.31.6, Ninja 1.13.2) unless marked agent-30 (over SSH):

1. Gate rerun on clean worktree `work/cand` at `a900566a`: commands/results
   in the table in Finding 1; logs in `work/artifacts/a11_release_gate.log`,
   `a11_truth_gate.log`, `a11_verify_p30.log`, `a11_placeholders.txt`,
   `a11_build/{configure,build,ctest}.log`. `ctest` tail:
   `100% tests passed, 0 tests failed out of 197`.
2. Audio parity (agent-30, Python 3.12.10, a44 uroot):
   `python verify_audio_media_parity.py --repo <mini-repo> --root C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract\uroot --json-out ...`
   → `RC=0`, `RESULT: PASS checks=72 failed=0 fragment_entries=890
   raw_bytes=988820236 pack_audio_verified=890 audio=6/5059540B
   audio_bgm=31/566989288B audio_se=144/59436256B audio_voice=709/358782048B`.
   Same result on `p93_a59_final\...\uroot` (`RC=0`, 72/72).
3. Movies parity (agent-30):
   `python verify_uniform720_manifest.py --root <a44 uroot> --json-out ...`
   → `RC=0`, `RESULT: PASS checks=2252 failed=0 manifest_sha256=370f53cf...
   bytes=292017 payloads=85 ffprobe=0`, `PACK_DIGEST:
   a670e088...`, `DIFF: 19 clips changed`. Same on a59 uroot (`RC=0`).
4. ELF static scan: locally copied `out/drunken_goddess.elf` sha256
   `a1b86d9f...` (8,561,560 B); Python byte-string counts + `llvm-nm
   --defined-only --demangle` → 18,185 symbol lines; token/symbol counts as in
   Finding 2 and 5.
5. Audio wiring audit: `python tools\ps4\p95\agent11\audit_audio_wiring.py
   --repo C:\dgps4-a11\work\cand --elf ...\a44\out__drunken_goddess.elf
   --json-out ...` → `RESULT: GAP verdict=AUDIO_WIRING_GAP checks=16 passed=6
   failed=10 elf=a1b86d9f9535`, exit 1.
6. `a44` PKG sha256 independently computed on agent-30 with
   `Get-FileHash`: `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
   equals `build-info.txt` / `SHA256SUMS.txt`; uroot `eboot.bin` sha256
   `38ff5b9e...` equals out eboot. `p93_a59_final` PKG independently hashed
   `85696293...`.
7. `git merge-base --is-ancestor` checks on `origin/agent-2/p95` (`a900566a`)
   return 1 for both `5ad3c14a` and `110606d3`.

Not verified / limitations: no PS4 console hardware run; no ffprobe binary on
this host; I did not rebuild `a44` (relied on its build artifacts/extract and
metadata) and did not re-download the gofile interim package; `/tmp`-free
paths were kept to `work/artifacts` and `reports/evidence/p95/agent11`.

## Handoff / Next steps

1. **Owner agent-2:** do not sign off. Keep p95 verdict BLOCKED until
   `release_gate.py` exits 0; integrate the p87 helper merge (`5ad3c14a` /
   agent-1's P95-30 evidence `110606d3`) and fix the P95-30 `FAIL`s (stale
   gameplay data pins: `compile_gameplay_data.py --check`) and WARNs
   (level-advance / rule-cost wiring, `price_scale` ordering).
2. **Refresh the release-gate evidence bundle** using agent-4's deterministic
   tool (committed in `a900566a`); the committed `analysis/release_gate/final`
   is stale (15 blockers include stale p28/no-placeholder claims). After a
   live refresh, re-check the remaining live blockers (0/12 console gates,
   parity vs original, audio wiring, final package provenance).
3. **Fix PS4 audio wiring:** in `src/ps4_app`, load pack-backed clips/streams
   via `AssetRegistryCueAssetProvider` (or equivalent) over the mounted asset
   registry/packs, drive `CueController` from runtime/gameplay/story events,
   consume its events, render its PCM into `Ps4AudioRuntime` (or bind its
   mixer to the device output), and add a test asserting non-silent output
   from a real shipped audio pack. Re-run `audit_audio_wiring.py` until exit 0
   and confirm `assets/packs/audio`/asset-id strings and `AudioService`/
   `AssetRegistryCueAssetProvider` symbols appear in the final ELF.
4. **Final fixed-ELF package:** adopt the `a44`-style corrected inputs (3
   exact boot pins, uniform720 manifest `370f53cf`, clean ELF `a1b86d9f` or
   newer rebuild of the chosen commit, 7/7 shaders, 321 extras), record the
   exact source commit/tree in `build-info.txt`, verify with
   `verify_p30_release.py`/PkgTool/extract, publish as v2.1, and only then
   update docs/register.
5. **Console verification of the crash fix:** install the published v2.1 PKG
   on PS4 and capture the 12 gate rows (boot, gnm_firstlight, ui_2d, audio,
   video, pad, saves, telemetry_fatal, console_commands, cleanup,
   evidence_manifest, workflow_evaluation) with `device_run.py`; only then
   can the user's `6c411665` crash be marked fixed-and-verified in the final
   package. Until then, truthful status remains **BLOCKED / crash fix
   statically present in a44 but not console-verified**.
6. **Parity:** original-vs-port golden trace and screenshot parity still has
   0 real port pairs; keep that blocker visible in the signoff table.
