# fix05 — helper agent-29: independent PS4 Orbis closure build, ELF routing proof, and non-movie external-wait regression

## Summary

Helper slice for owner agent-44 on `fix05`. Independent verification of the
integrated movie-routing candidate `origin/fix05-a16` @ `923f2ab5` (a2
`50a60f91` + a39 routing `6dc34488`) on branch `agent-29/help-fix05`, covering
the PS4 Orbis gap a16 explicitly left unverified for PS4 in
`reports/helpers/fix05-agent-16.md`:

- Built the real PS4 runtime on this branch with `PS4_RENDER_PS4_GNM=ON`,
  OpenH264 v2.6.0 and FDK-AAC v2.0.3 (`249/249` ninja steps, OpenOrbis v0.5.4,
  LLD 20.1.8). Produced ELF `3a982ce8…`, OELF `33d92471…`, eboot `db8ac480…`,
  PKG `d7c0c359…`, 7/7 valid GNM `.sb` shaders, `pkg_validate` 28/28 checks.
- Proved at the actual PS4 ELF level (symbols, `.rela.dyn` vtable dump,
  disassembly) that the MoviePresentationService is constructed, wired as both
  EventRouter presentation and dialogue services, ticked from
  `FrameStepper::tick`, and resumed through the `wait_fullscreen_movie`
  callback.
- Rebuilt the host OpenH264/AAC libraries from source and ran 15 host test
  binaries with all rc=0 (routing 799 checks including 3 real original movies,
  `dg_video_ps4_tests` 4837 checks with 85/85 original movies decoded through
  OpenH264 and 85/85 AAC tracks demuxed/decoded, boot-logo 168 + 126 checks).
- Cross-review finding (needs an owner fix, not fixed here to avoid overlap):
  a39 sets `story_run_policy().auto_resume_external = false` globally, but
  only `wait_fullscreen_movie` has a resolver. Ten recovered EventScripts that
  wait on `wait_pick_key_items`, `wait_select_glass`, `wait_camera_fade` or
  `wait_event` now run into `WaitingExternal` and never resume (host repro:
  10/10 stalled after 600 ticks; pre-a39 default policy finished 10/10).

PS4 console/hardware execution of the PKG is **PENDING** — no PS4 hardware was
available, so no claim of console pass is made. All evidence is under
`reports/evidence/fix05/agent29/` (no binaries or raw media committed).

## Findings

### 1. PS4 Orbis closure build succeeds on the integrated routing candidate

The build used `work/fix05_a29/run_orbis.sh` →
`scripts/ps4/ci/build-ps4-runtime.sh` with
`PS4_RENDER_PS4_GNM=ON`, `PS4_JOBS=4`, `OO_PS4_TOOLCHAIN=<OpenOrbis v0.5.4>`,
`OPENH264_SRC=<v2.6.0>`, `AAC_SRC=<v2.0.3>`, `GLSLANG_ROOT=<glslang 16.7.0>`.
Setup verified archive hashes from `setup.log`:

- OpenH264 v2.6.0 archive `7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`
- FDK-AAC v2.0.3 archive `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`
- OpenOrbis v0.5.4 archive `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`
- glslang 16.7.0 zip `33ac52645145fe2f31f4d7bd451d9b5b8843a38d43efb8945aab49cc9fe28ae1`

Build result (`orbis_build_key_lines.txt`, `orbis-build-info.txt`):

- `[238/249]` `movie_presentation_service.cpp.obj`, `[245/249]`
  `ps4_runtime_ports.cpp.obj`, `[246/249]` `runtime_engine.cpp.obj`,
  `[249/249]` link `bin\drunken_goddess`;
  `[ps4-runtime] runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)`.
- Backend markers in `build-info.txt`:
  `video_decoder_backend=ps4-openh264-software-decode`,
  `audio_decoder_backend=fdk-aac-v2.0.3-orbis`,
  `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
  `shaders_console_path=/app0/assets/shaders`, `pkg_validate_ok_checks=28`.
- Artifacts:
  - ELF 10,182,648 B sha256 `3a982ce84889bb31015687f98eb0472a6c7fb1a5a484f2e6fd07bb6fdbee6101`
  - OELF 10,433,192 B sha256 `33d92471b320438ec3ee3f9123f23cdd270779ac9497419ef2c0b1165d9968ce`
  - eboot 8,364,176 B sha256 `db8ac480f384cc68583f6b58fe551916784bd50e6c832b827ed6fba89e9c0604`
  - PKG 10,944,512 B sha256 `d7c0c35911525498183009473a9678a29c5965a6bcb45b2e1a03556343f3d32c`
  - `libdg_openh264_orbis.a` 680,894 B sha256 `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6`
  - `libdg_aac_orbis.a` 1,384,316 B sha256 `20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1`
  - `libopengnm.a` 440,932 B sha256 `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`
  - `opengnm-psbc.exe` 91,374,709 B sha256 `80e7b3e51faec84bbd2c20f9a90cbb629e354ca6f3a34e7b714452f081a23bcb`
- Shaders: `shader-validate.txt` reports 7/7 `OK` (clear, dg_2d vert/frag,
  dg_scene3d vert/frag, tri_static vert/frag), target mode 1, manifest sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
- Decoder closure (agent-12 checker, `elf_closure_a29.json`):
  `ps4OpenH264HookCompiled` returns true (bytes `55 48 89 e5 b0 01 5d c3`),
  `createPs4OpenH264DecodeHook` non-stub, `WelsCreateDecoder` /
  `WelsDestroyDecoder` defined, `aacDecoder_Open/ConfigRaw/Fill/DecodeFrame/Close`
  defined and called (`video-closure.txt`, `aac-closure.txt`). Needed libs:
  `libkernel.so`, `libScePad.so`, `libSceAudioOut.so`, `libSceUserService.so`,
  `libSceGnmDriver.so`, `libSceVideoOut.so`.
- The two `"no PS4 decode backend available"` strings in the ELF are diagnostic
  error paths only (`src/video/ps4_decode_hook.cpp:35` unresolved hook,
  `src/video/ps4_video_decoder_selection.cpp:84` selection failure), not a
  stub decode backend. Disassembly shows real OpenH264 calls at `0x4d345a`
  (`WelsCreateDecoder`) and `0x4d343e/0x4d353d/0x4d3243` (`WelsDestroyDecoder`),
  and FDK-AAC calls around `0x4b9262–0x4b9bd1`.

### 2. Movie-command routing is closed in the actual PS4 ELF, not only host

Dumped from the built ELF (`routing_closure.json`, `vtable_dump.txt`,
`elf_disasm_excerpts.txt`):

- Vtable `_ZTVN2dg6ps4app24MoviePresentationServiceE` at `0x79af80`.
  - Primary address point `0x79af90`: `+0x20` `on_presentation_event`
    (`0xcc2e0`), `+0x28` `accepts_presentation_event` (`0xcc2b0`).
  - Secondary (`DialogueEventSink`) address point `0x79afd0`: slot `+0x10`
    thunk `on_dialogue_event` (`0xcdcd0`), slot `+0x18` thunk
    `accepts_dialogue_event` (`0xcdb60`).
- Constructor `0xcb560` stores `vtable+0x10` into `(%rdi)` and `vtable+0x50`
  into `0x8(%rdi)` (so the implicit `DialogueEventSink*` adjustment is +8).
- `RuntimeEngine::Impl::initialize`:
  - `0xbe166` calls `make_unique<MoviePresentationService>(video_service, …)`
    and stores it at Impl+`0x9f8`;
  - `0xbe1af` calls `setResumeExternalCallback` with lambda `$_1` whose
    `operator()` at `0xc33e0` jumps to `resume_story_after_movie_wait`
    (`0xc1b30`);
  - `0xbe1d7–0xbe1f7` stores the object pointer into router+`0x10`
    (`presentation_`) and the adjusted `+8` pointer into router+`0x0`
    (`dialogue_`), sets `movie_routing_enabled` byte Impl+`0x338=1`.
- `FrameStepper::tick` (`0xbb180`) at `0xbb2e6` calls
  `MoviePresentationService::tick(double)` (`0xcdd70`) then
  `sync_story_router_status` (`0xbb300`).
- `EventRouter::dispatch` (`0x298500`) calls `*0x18(vptr)` then
  `*0x10(vptr)` on the stored pointers; the vtable slot map matches exactly
  `accepts_*` followed by `on_*`.
- `resume_story_after_movie_wait` compares `wait_reason` against the 21-byte
  string at `0x62f87d`; the ELF bytes decode to `wait_fullscreen_movie`
  (length immediate `0x15` at `0xc1bb5`).

### 3. Independent host rebuild and test sweep pass

Host libraries built from the pinned sources with MinGW g++ 14.2.0:
`libdg_openh264.a` sha256 `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`,
`libdg_aac.a` sha256 `0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e`.
15 test binaries built and run (`host_tests_summary.txt`), all rc=0:

- `dg_ps4_movie_command_routing_tests`: PASS `checks=799`. Real-movie section
  decoded original `Fam/T_FAM_RULE_CUTIN.mp4` (653,707 B, 42 frames),
  `Event/T_PRERENDER_TOILET_STAIRS_DEATH.mp4` (15,337,586 B, 270 frames, real
  `WaitFullscreenMovie` suspend/resume, `wait_resumes=1`) and
  `Event/T_SPECIALART_000.mp4` (6,974,345 B, 144 presented), with comic alias
  JSON sha256 `0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6`.
- `dg_video_ps4_tests`: PASS 4837 checks. `original-movies: movies=85
  failed_movies=0 bframe_movies=1 frames_decoded=1665 elapsed_ms=72499`;
  AAC `movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0
  access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e elapsed_ms=1391`.
- `dg_video_tests` 1117 checks; `dg_event_runtime_tests` 91 tests 0 failed;
  `dg_ps4_video_presentation_tests` 683 checks; `dg_ps4_boot_logo_video_tests`
  PASS 168 checks (real 1920x1080/24fps/973-frame original logo through
  OpenH264 + shared VideoService + RuntimeEngine); `dg_ps4_boot_logo_present_tests`
  PASS 126 checks; `dg_movie_audio_tests` 2623 checks;
  `dg_movie_audio_playback_tests` 9721 checks; `dg_movie_audio_source_tests`
  13316 checks; `dg_ps4_runtime_engine_tests`, `dg_ps4_app_tests`,
  `dg_ps4_entry_real_flow_tests`, `dg_runtime_tests` PASS.
- Honest skips: `dg_movie_audio_runtime_tests` prints
  `[SKIP] DG_MOVIE_AUDIO_PCM_DIR not set`; the `ps4_openh264_real_movies`
  subtest prints `skipped (DG_VIDEO_MOVIE_DIR unset)`. The original-movie
  decode coverage came from `ps4_openh264_original_movies` (85/85).

### 4. Cross-review regression (OPEN, owner/peer action required): non-movie external waits now stall forever

`RuntimeEngine::Impl::story_run_policy()` (`src/ps4_app/runtime_engine.cpp:985-994`)
sets `policy.auto_resume_external = false` with a comment covering
`wait_fullscreen_movie` “(and the other recovered external waits)”. Before
a39, `50a60f91` used the default `ScriptRunPolicy` (`auto_resume_external =
true` in `src/event_runtime/include/dg/event_runtime/runtime_adapter.hpp:30`),
so `drive_vm_to_completion` immediately resumed any external wait.

After a39, only two consumers exist:

- `MoviePresentationService::accepts_dialogue_event`
  (`movie_presentation_service.cpp:324-327`) accepts only
  `wait_fullscreen_movie` and `wait_movie_time` (the latter is a VM timer wait
  that never becomes pending, so it is only counted).
- `RuntimeEngine::Impl::resume_story_after_movie_wait`
  (`runtime_engine.cpp:1031-1040`) returns unless
  `wait_reason == "wait_fullscreen_movie"`. No other code in `src/ps4_app`
  calls `resume_external()` or delivers an external tag.

Recovered story bundle (`analysis/gameplay/story_bundle.json`, 126 scripts,
sha256 `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`)
contains external waits with no resolver (`wait_gap_evidence.json`):

- `WaitPickKeyItems` → `wait_pick_key_items`: 2 nodes / 2 scripts
  (`cs_event_110_00`, `cs_event_goddessfragment_00`)
- `WaitSelectGlass` → `wait_select_glass`: 4 nodes / 4 scripts
  (`cs_battle_glass_wait_select`, `cs_event_000_01`, `cs_event_230_00`,
  `cs_search_bardrink`)
- `WaitCameraFade` → `wait_camera_fade`: 3 nodes / 3 scripts
  (`cs_event_040_01`, `cs_event_070_01`, `cs_event_220_01`)
- `WaitEvent` → `wait_event`: 1 node / 1 script (`cs_event_000_00`)

Host reproduction against the branch (`repro_external_wait.cpp` /
`repro_external_wait_output.txt`): real `RuntimeEngine` with `repo_root` pointing at
this repo ran all 10 scripts and ticked 600 frames at 1/60 s each. Result:
`summary: stalled=10/10`; each script reports `waiting=1`, reason matching the
recovered wait (`wait_pick_key_items`, `wait_select_glass`, `wait_camera_fade`,
`wait_event`), `finished=0` both after the run and after the ticks.

Policy contrast (`repro_wait_policy.cpp` / `repro_wait_policy_output.txt`) on fresh
`ScriptVm` + `RuntimeAdapter` per policy per script:
`summary: default_auto_resume_finished=10/10 engine_policy_finished=0/10`.
The EventRouter truthfully marks the non-movie wait events unrouted
(`accepts_dialogue_event` returns false) and `test_movie_command_routing.cpp`
only covers movie waits, so no existing test catches this stall.

Recommended fix (owner agent-44 with a39/a37/a59): either implement real
resolvers for key-items/glass/camera-fade/wait-event delivery and resume the
VM on them, or scope `auto_resume_external=false` to movie waits only (per-wait
policy) so the other recovered scripts do not regress into a permanent
`WaitingExternal` state until their owning systems exist.

### 5. Minor tooling note

`tools/video/extract_videos.py --no-ffprobe --no-decode-check` extracted all
85 original `.mp4` files (484,012,981 B total) from the original pak for host
tests, but its manifest builder then failed with `TypeError: 'NoneType'
object is not subscriptable` at `build_summary` (`p["video"][0]` when probe is
None). This is an extractor CLI limitation without ffprobe, not a port defect;
tests consumed the extracted originals via `DG_VIDEO_ORIGINAL_DIR`. Installing
ffprobe or guarding `--no-ffprobe` in `extract_videos.py` would make the
manifest path work.

## Changes

Branch `agent-29/help-fix05` (based on `origin/fix05-a16` @ `923f2ab5`). No
production source was modified; this is an independent verification and
cross-review slice:

- `reports/evidence/fix05/agent29/` — evidence bundle:
  `README.md`, `orbis-build-info.txt`, `orbis-SHA256SUMS.txt`,
  `orbis_build_key_lines.txt`, `orbis_build_tail.txt`,
  `orbis-video-closure.txt`, `orbis-aac-closure.txt`, `shader-validate.txt`,
  `shader-manifest.json`, `elf_closure_a29.json`, `routing_closure.json`,
  `vtable_dump.txt`, `elf_disasm_excerpts.txt`, `run_orbis.sh`,
  `host_tests_summary.txt`, `host_routing.txt`, `wait_gap_evidence.json`,
  `repro_external_wait.cpp` / `repro_external_wait_output.txt`,
  `repro_wait_policy.cpp` / `repro_wait_policy_output.txt`.
- `reports/helpers/fix05-agent-29.md` — this report.

## Verification

Reproduction steps (Git Bash on Windows, work dir `C:\dgps4-a29\work\fix05_a29`):

- Orbis closure build: `bash /c/dgps4-a29/work/fix05_a29/run_orbis.sh`
  (log `logs/orbis_build.log`, tail `orbis_build_tail.txt`). Claimed outputs
  and hashes are in `orbis-build-info.txt` / `orbis-SHA256SUMS.txt`;
  shaders 7/7 OK; `28 pkg_validate checks OK`.
- ELF decode closure:
  `python <copy of origin/agent-12/help-fix05 tools/ps4/fix05/agent12/check_elf_decode_closure.py (sha256 4fe8c169…)> out-runtime/drunken_goddess.elf --require-openh264 --require-gnm --json-out out-runtime/elf_closure_a29.json`;
  result `openh264_ok=True gnm_ok=True`, `WelsCreateDecoder=2`,
  non-stub OpenH264 hook, GNM lib present.
- Host build: MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, `DG_VIDEO_ENABLE_FFMPEG=OFF`,
  `DG_VIDEO_ENABLE_OPENH264=ON`, `DG_VIDEO_ENABLE_AAC=ON`; 15 targets built
  (`build_host.log`) and run with `DG_VIDEO_ORIGINAL_DIR`,
  `DG_FIX05_LOGO_MP4`, `DG_VIDEO_ENABLE_OPENH264=ON`; results in
  `host_tests_summary.txt` (all rc=0).
- Non-movie wait repros built against the host build (`build_repro.sh`,
  `build_repro_policy.sh`) and run; outputs in
  `repro_external_wait_output.txt` (`stalled=10/10`) and
  `repro_wait_policy_output.txt`
  (`default_auto_resume_finished=10/10 engine_policy_finished=0/10`).
- PS4 console/hardware execution of the produced PKG: **PENDING** (no PS4
  hardware in this environment; all PS4 claims above are build/binary
  inspection only).

## Handoff / Next steps

1. Owner agent-44 / a39: resolve the non-movie external-wait stall (finding 4)
   before the routing slice is considered production-complete; add a host test
   that runs at least one `WaitSelectGlass` / `WaitPickKeyItems` recovered
   script through `RuntimeEngine` and asserts it does not hang, alongside the
   existing movie-wait routing test.
2. Owner / integrator: integrate the Orbis closure build of the routing tip
   (ELF `3a982ce8…`, PKG `d7c0c359…`) with the final packaging pipeline and run
   the PS4 hardware smoke test (console PENDING here). The ELF hash differs
   from a2 `91a2b605…` and a55 `47f0e481…` as expected because it adds a39
   routing on top of `923f2ab5`.
3. Optional tooling cleanup: guard `--no-ffprobe` manifest generation in
   `tools/video/extract_videos.py` (finding 5).
4. Re-run the affected host suites (`dg_ps4_movie_command_routing_tests`,
   `dg_ps4_runtime_engine_tests`, `dg_video_ps4_tests`) after the wait-policy
   fix and record the new outputs.
