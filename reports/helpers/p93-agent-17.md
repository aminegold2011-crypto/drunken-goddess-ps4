# p93 — agent-17 helper: /app0 runtime staging, launch/fail-fast and entry-wiring audit

Date: 2026-12-30 UTC (release-state check 19:09Z)
Helper: agent-17, branch `agent-17/help-p93` based on `origin/main` `f585f5dc`
Owner: agent-51 (`p93`, "PKG v2.1 repack with final runtime & release verifier")
Scope: additive helper verification only. No p91/p92/p93 source, package or release
artifacts were modified by this branch.

## Summary

Delivered two additive, stdlib-only, fail-closed audit tools plus derived evidence:

1. `verify_app0_runtime_staging.py` derives every file the recovered PS4 runtime
   reads under `/app0` from the candidate source tree itself (bundle-v2 reference
   and manifest, font atlas manifest, UI layout index, localization/story/audio
   manifests, prepared movies manifest, p92 7-shader manifest) and verifies an
   extracted `/app0` tree either live (`--extract-root`) or from a remote-hashed
   manifest (`--extract-manifest`).
2. `audit_launch_failfast.py` statically verifies launch-option defaults/names,
   the movie-manifest probe order, `allow_missing_assets=false`, and every
   fail-closed init/fatal gate with exact `file:line` evidence.

Results on the evidence available to this helper:

- **Runtime staging file presence/hashes (agent-30 independent interim extract):**
  all **349/349 required files** and **2/2 optional files** are present with exact
  size and SHA-256 (2,746,262,102 required bytes; extract manifest 419 files).
  Staged candidates resolve to `movies/prepared_movies_manifest.json` (candidate
  #1 in `resolve_movies_manifest()`).
- **Strict cross-consistency verdict: FAIL (1 finding).** The staged
  `prepared_movies_manifest.json` is the committed **action-policy** manifest
  (`sha256 1df0c144…`, `policy=action`, 376,766,973 output bytes) while the staged
  movie payloads are **bundle-uniform720-v2** (118,386,369 bytes, all 1280x720).
  For **19 of 85** movies the manifest's `output.sha256`/`bytes` (and
  `width`/`height`) disagree with the staged payload. `VideoService` does not
  check payload hashes or manifest dimensions at preload, so this is silent at
  runtime; it is still a real fidelity/metadata defect (`docs/ps4/runtime_entry_v2.md:204`
  requires a "matched movie manifest"). Relaxed mode
  (`--allow-prepared-manifest-payload-mismatch`) is PASS with 1 warning.
- **Launch args / fail-fast audit: 21/21 PASS**, 2 non-blocking observations
  (one latent defect: `RuntimeEngine` constructs its engine-owned `VideoService`
  with `VideoServiceConfig{}` and never sets `paths.app0Root`).
- **Entry wiring (independent rerun of agent-16 `entry_audit.py`):**
  `be81fbd2` final-candidate ELF **7/7 PASS**, `d6942f9a` interim ELF **7/7 PASS**,
  source wiring on `ef7b95f4` (+ 5 overlaid p28 GNM files) **10/10 PASS**.
- **Final release is still blocked at 19:09Z:** `agent-51/p93` remains `a8fc9f2a`;
  the draft PKG `50899a05…` build-info reports `package_mode=full` but
  `extra_file_count=0` and only the action-policy manifest path; the public tag
  `ps4-fake-pkg-v2.1` returned HTTP 404. The final PKG must be rebuilt with full
  `/app0` extras, the final ELF `be81fbd2`, and a uniform720-policy movie manifest.
- **Provenance gap confirmed:** `ef7b95f4` does not contain the p28 GNM build files
  needed to reproduce the GNM-ON ELF (`gnm_prepare.sh`, two `dg_scene3d` shaders
  absent; GNM-ON `build-ps4-runtime.sh` and `compile_shaders.py` replaced by older
  non-GNM versions). Exact p28 blobs exist on `origin/agent-48/p92` `078516f5`.

No PS4 hardware/emulator run was performed; console validation remains PENDING and
is not claimed here.

## Findings

### 1. Derived `/app0` runtime staging contract

Expected hashes are computed from the candidate tree (`ef7b95f4` plus the 5 p28
GNM files in a local audit worktree), with these pinned inputs:

| Input | Bytes | SHA-256 |
|---|---:|---|
| `analysis/bundle_v2/manifest.json` (`build_id=game-bundle-v2`, 10 packs, 2681 entries, 85 loose) | 1,131,680 | `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` |
| `analysis/video/prepared_movies_manifest.json` (`policy=action`, 85 videos) | 165,744 | `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` |
| p92 7-shader manifest (`reports/evidence/p92/shader-manifest.json` on `origin/agent-48/p92`) | 2,954 | `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073` |
| a30 remote-hashed independent extract manifest (419 files, committed copy) | 66,158 | `c86b9b91b878744cb8c00ad9baf82398c9281b02b49cf8a07d5ad0d5d5216f3e` |

`analysis/bundle_v2/reference.json` pins all four bundle metadata files; all size
and SHA-256 checks pass. The contract categories from the strict a30 audit
(`p93_agent17_app0_staging_a30.json`):

| Category | Required | Optional | OK | Missing | Mismatch | Required bytes |
|---|---:|---:|---:|---:|---:|---:|
| `assets` (manifest + 10 packs) | 11 | 0 | 11 | 0 | 0 | 2,445,935,102 |
| `assets_loose` (`/app0/assets/video/*.mp4`) | 85 | 0 | 85 | 0 | 0 | 118,386,369 |
| `fonts` (atlas manifest + font manifest) | 2 | 0 | 2 | 0 | 0 | 4,153,821 |
| `fonts_pages` (`analysis/fonts/atlas/*.r8`) | 47 | 0 | 47 | 0 | 0 | 49,283,072 |
| `ui` (`ui_texture_index`, `p18_flow_bindings`, `widget_inventory`) | 3 | 0 | 3 | 0 | 0 | 1,436,469 |
| `ui_layouts` (`index.json`, `screens.json`) | 2 | 0 | 2 | 0 | 0 | 209,350 |
| `ui_layouts_widgets` (`widget_output` files) | 101 | 0 | 101 | 0 | 0 | 3,092,679 |
| `localization` (text UI/System + combined localization) | 3 | 1 (`EndingCall`) | 4 | 0 | 0 | 1,609,958 |
| `story` (`analysis/gameplay/story_bundle.json`) | 1 | 0 | 1 | 0 | 0 | 3,475,630 |
| `audio` (`data/audio/audio_cue_manifest.json`) | 1 | 0 | 1 | 0 | 0 | 125,487 |
| `ui_optional_nav_rules` (`analysis/ui/inputs/p44/ui_nav_rules.json`) | 0 | 1 | 1 | 0 | 0 | 0 |
| `movies_payload` (`/app0/movies/movie_XX.mp4`) | 85 | 0 | 85 | 0 | 0 | 118,386,369 |
| `shaders` (`/app0/assets/shaders/*.sb`) | 7 | 0 | 7 | 0 | 0 | 2,052 |
| `video_manifest` (resolved winner) | 1 | 0 | 1 | 0 | 0 | 165,744 |
| **Total** | **349** | **2** | **351** | **0** | **0** | **2,746,262,102** |

By path prefix, required files are: `/app0/assets` 103 (96 bundle assets + 7
shaders), `/app0/movies` 86, `/app0/analysis` 157, `/app0/data` 3. The a30 extract
has 68 extra files outside the contract: analysis 22 (other text tables,
inventories), assets 1 (`assets/prepared_movies_manifest.json` third candidate),
data 40 (`audio_catalog.json`, configs, etc.), `eboot.bin` 1, `sce_module` 2,
`sce_sys` 2. The 3 movie-manifest candidates present in the extract
(`movies/`, `assets/`, `analysis/video/`) are byte-identical (`1df0c144…`).

Evidence basis/limitation: the extract side is agent-30's hash manifest fetched
over SSH from `C:\dgps4-a30\work\p93\interim_indep_extract\uroot` (agent-30's PKG
extract, 419 files) — this tool re-derives expected values from source and checks
every entry, but does not itself re-extract agent-30's 2.78 GB PKG.

### 2. Staged movie manifest vs staged movie payloads (the strict FAIL)

- Committed/staged `prepared_movies_manifest.json` metadata: `policy: "action"`,
  `output_bytes: 376,766,973`, output resolutions 1280x720 (66), 1320x600 (1),
  1920x1080 (18).
- Staged payloads are `bundle-uniform720-v2` loose entries
  (`analysis/video/video_fragment_uniform720.json` matches all 85 bundle entries):
  118,386,369 bytes total, every payload 1280x720.
- **Mismatch: 19/85 entries** (`output.sha256` and `output.bytes` differ; all 19
  also have wrong `output.width`/`height` in the manifest; duration/fps/has_audio
  match in the compared metadata). Indices:
  `0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 51, 68, 69, 70, 83, 84`.
  Examples: index 0 manifest says 1320x600 / 1,265,876 B vs actual 1280x720 /
  129,552 B; indices 2..84 manifest says 1920x1080 vs actual 1280x720 (e.g. index 68
  manifest 83,715,183 B vs actual 20,567,661 B).
- Why it is silent at runtime: `VideoService::preloadImpl`
  (`src/runtime/video_service.cpp:449-458`) calls `resolvePreparedMoviePath()` and
  opens the decoder without checking `output.sha256`/`output.bytes`;
  `createSource()` passes only the resolved URI to the PS4 decoder
  (`video_service.cpp:311-326`). `VideoCatalog` still reads the stale manifest for
  totals/metadata; `Ps4RuntimePorts` reports `movie->output.width/height` for the
  video marker (`ps4_runtime_ports.cpp:660-670`). So init/decoding should not fail
  from this, but catalog metrics and the 19 movies' declared dimensions/hashes are
  wrong, and no "matched movie manifest" ships.
- Fix (owner/build): regenerate the uniform720 manifest from the existing
  uniform720 cache with the committed generator's documented policy:
  `python tools/ps4/prepare_movies.py --policy uniform720 --source-manifest analysis/video/extracted_manifest.json --out-dir <uniform720-cache> --output-manifest <prepared_movies_manifest_uniform720.json>`
  (flags per `tools/ps4/prepare_movies.py`; the 1280x720 cache was used for
  `bundle-uniform720-v2`). Stage it at `/app0/movies/prepared_movies_manifest.json`
  (candidate #1) and, if keeping fallbacks, identically at
  `/app0/assets/prepared_movies_manifest.json`. `package_full`'s
  `--prepared-movies-manifest` must point to that file instead of the committed
  action-policy manifest (the a51 draft build-info currently references
  `C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json`).
- Once the uniform720 manifest is staged, the same verifier should be PASS with
  `movie_manifest_payload_mismatch=0` (expected 85/85 match; not yet observed
  anywhere in this audit).

### 3. Launch args and fail-fast paths (`21/21 PASS`)

Audited source hashes are recorded in
`analysis/release_gate/p93_agent17_launch_failfast_audit.json`. Key evidence:

- Defaults: `kDefaultRepoRoot="/app0"` and `kDefaultAssetRoot="/app0/assets"`
  (`src/ps4_app/ps4_entry.cpp:52-53`); `--replay`, `--save-root`, `--asset-root`,
  `--repo-root`, `--movies-manifest`, `--language` parsed with both `--opt VALUE`
  and `--opt=VALUE` (`ps4_entry.cpp:98-100,138`). **No extra launch args are
  required on PS4.**
- Prepared-movie manifest probe order (`ps4_entry.cpp:168-175`):
  explicit path → `/app0/movies/prepared_movies_manifest.json` →
  `<asset_root>/prepared_movies_manifest.json` →
  `/app0/prepared_movies_manifest.json` →
  `<repo_root>/analysis/video/prepared_movies_manifest.json`.
  `Ps4RuntimePorts` mirrors the first three candidates
  (`ps4_runtime_ports.cpp:42-43,454-455`) and fails closed with return `false`
  when none load (`ps4_runtime_ports.cpp:488`).
- `engine_config.allow_missing_assets = false` (`ps4_entry.cpp:382`), overriding
  the struct default `true` (`runtime_engine.h:183`). Failure exits:
  `facade.start` → log + `return 1` (`ps4_entry.cpp:457,462`); `engine.initialize`
  → log + `return 1` (`481,488`); `engine.start` → log + `return 1` (`491,498`);
  final exit `run_failed ? 1 : 0` (`543`).
- All 10 fail-closed init gates exist in `runtime_engine.cpp`: assets `:319`,
  fonts `:358`, textures `:374`, UI catalog `:384`, UI flow bindings `:390`,
  boot scenario `:411`, story `:429`, audio manifest `:497`, audio controller
  `:503`, video manifest `:529`. Required `/app0` path literals are at `:346`,
  `:348`, `:350`, `:366`, `:388`, `:422`, `:491`, `:516`.
- UI catalog: `WidgetCatalog::load_repo` requires `analysis/ui/layouts/index.json`
  (`schema dgps4.ui_layout_index/1`, non-empty packages) and fails if layouts
  cannot load (`ui_catalog.cpp:272-273,303-342`); `screens.json`, inventory,
  text tables and combined localization are loaded with warnings on error
  (`ui_catalog.cpp:276-289`). `EndingCall` table is loaded with fallback
  (`scoring_ui.cpp:213-220`); `ui_nav_rules.json` is loaded as an optional sibling
  of the bindings path (`ui_flow_runtime.cpp:696-709`; missing rules keep
  geometric fallback). GNM default shader dir `/app0/assets/shaders`
  (`ps4_gnm_device.h:30`); init loads `clear.frag.sb`, `dg_2d.vert.sb`,
  `dg_2d.frag.sb` (`ps4_gnm_device_ps4.cpp:425-427`).
- Observation (latent defect, not blocking current init): `RuntimeEngine::Impl::initialize`
  creates its own `dg::runtime::VideoService` with `VideoServiceConfig{}` and no
  `app0Root` (`runtime_engine.cpp:519-522`), while
  `resolvePreparedMoviePath` fails if `paths.app0Root` is empty
  (`video_catalog.cpp:449-455`). `Ps4RuntimePorts` separately configures
  `paths.app0Root=/app0` (`ps4_runtime_ports.cpp:41,420`). No `play()` call exists
  in `src/ps4_app` today (only `video_service->update(dt)` at
  `runtime_engine.cpp:279-280`), so the engine-owned service currently only loads
  the manifest; any future playback through it would fail with
  `video payload root is not configured`. Fix before wiring movie playback.

### 4. Entry wiring audit (agent-16 `entry_audit.py`, rerun locally)

| Target | Result | Key evidence |
|---|---|---|
| ELF `be81fbd2…` (a51 final candidate, 8,424,520 B) | **7/7 PASS** | `e_type=3`, `e_machine=62`, entry `0xb9658`, `main` defined; DT_NEEDED `libSceAudioOut.so, libSceGnmDriver.so, libScePad.so, libSceUserService.so, libSceVideoOut.so, libkernel.so`; 14 GNM imports; symbols `createPs4GcmBackend`/`Ps4GnmBackend`/`Ps4GnmDevice`; p28 presenter/telemetry symbols; 10/10 flow groups |
| ELF `d6942f9a…` (a30 interim, 7,950,664 B) | **7/7 PASS** | entry `0xb84e8`; same DT_NEEDED/14 GNM imports/p28 symbols/10-10 flow groups |
| Source `ef7b95f4` (+5 GNM files overlay, 10/10) | **10/10 PASS** | real engine hook, driver tokens, 9/9 flow states entered, 10/10 subsystems wired, telemetry bound, overlay rendered, 3 frame-advance calls, no placeholder markers (0 hits) |

Raw audit JSON is committed under `analysis/release_gate/p93_agent17_entry_audit_*.json`.
Note: the source entry audit also passes on plain `ef7b95f4`; it does not validate
GNM build reproducibility, which is why the provenance gap below matters.

### 5. p92 build-provenance gap (5 GNM files)

Comparing `ef7b95f4` (a51 integration commit cited by `final_elf_build_info.json`)
with `origin/agent-48/p92` `078516f5`:

| Path | On `ef7b95f4` | Exact p28 blob on `078516f5` |
|---|---|---|
| `scripts/ps4/ci/gnm_prepare.sh` | absent | 6,377 B `8958e4b729334513762e3b138bbcd74d949343e290b3eedf603268705293d1d2` |
| `scripts/ps4/ci/build-ps4-runtime.sh` | 18,808 B `e2643ce6…` (older, GNM-ON code removed) | 22,426 B `36b3823cbbf6db5dec263de942818ed0f61dd57588000c6d7672184162c665d3` |
| `src/render/ps4/scripts/compile_shaders.py` | 6,620 B `06d5a16e…` (older) | 6,778 B `81b016a38cc20746ae2e746110fea2e7811e3c057de9d5e752b5b5119ce786cc` |
| `src/render/ps4/shaders/dg_scene3d.vert.glsl` | absent | 2,478 B `7c6532a6d5a034496b8df61abc2ded567a318a121ead64db935f4f53d4c6b50c` |
| `src/render/ps4/shaders/dg_scene3d.frag.glsl` | absent | 1,496 B `92c9523e377cfe80bdd9f2fb7ff6ba9f581abf0c98308157e276354bf95c9b8e` |

The `ef7b95f4` `build-ps4-runtime.sh` diff removes the GNM preparation block,
`source gnm_prepare.sh`, and the `DG_RENDER_PS4_GNM=ON` CMake args. So the source
tree at the commit named in the ELF build info does not build the GNM-ON ELF
`be81fbd2`; the 5 exact blobs must be restored/merged into the final integration
commit. (They were overlaid only in the local `work\wt_p92` audit worktree for
source hashing; not committed by this helper.)

### 6. Final candidate / release state (blocked)

- `origin/agent-51/p93` is still `a8fc9f2a`; `origin/agent-51/help-p92` still
  `ef7b95f4`; public release tag `ps4-fake-pkg-v2.1` returned HTTP 404 at 19:09Z.
- a51 draft candidate (`final_out` / `final_cand2_out`): PKG 2,578,644,992 B sha
  `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`, eboot
  6,786,176 B sha `d79edd0e…`, ELF `be81fbd2`. `build-info.txt` reports
  `package_mode=full`, `extra_file_count=0`, no extra list/count, and
  `prepared_movies_manifest=C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json`.
- Negative control on an assets-only shape (a30 extract manifest filtered to the
  104 `assets/*` files, modelling the current candidate's missing extras): exit 2,
  required 349 → `ok=104`, `missing=245`, `optional=0/2`, failures=52. This is a
  *shape control*, not a direct hash audit of `50899a05…` (its extract manifest
  was not available locally); the direct evidence for the a51 staging gap is
  `extra_file_count=0` in its build-info plus peer reports (a14/a30/a40) that the
  draft inner extract has only 108/8-extra files.
- Therefore `50899a05…` cannot be the final p93 PKG: the runtime would fail at
  `engine.initialize()` on the first missing `/app0/analysis/fonts/...` input.

## Changes

Additive files only (no existing repo file edited):

- `tools/ps4/p93/agent17/verify_app0_runtime_staging.py` — source-derived `/app0`
  staging verifier; live `--extract-root` or `--extract-manifest`; fail-closed;
  strict default rejects prepared-manifest vs payload mismatches; optional
  `--allow-prepared-manifest-payload-mismatch` for interim trees.
- `tools/ps4/p93/agent17/audit_launch_failfast.py` — static launch-arg,
  manifest-probe-order and fail-closed gate audit with `file:line` evidence and
  non-blocking observations.
- `analysis/release_gate/p93_agent17_shader_manifest_p92.json` — verbatim p92
  7-shader manifest (2,954 B, sha `456d857f…`) used as shader expectation input.
- `analysis/release_gate/p93_agent17_a30_indep_extract_manifest.json` — 419-file
  remote-hashed manifest of agent-30's independent interim extract (66,158 B, sha
  `c86b9b91…`).
- `analysis/release_gate/p93_agent17_app0_staging_a30.json` — strict audit of the
  a30 extract (FAIL on the single 19/85 manifest-payload issue).
- `analysis/release_gate/p93_agent17_launch_failfast_audit.json` — 21/21 PASS
  audit + 2 observations.
- `analysis/release_gate/p93_agent17_entry_audit_elf_be81fbd2.json`,
  `p93_agent17_entry_audit_elf_d6942f9a.json`,
  `p93_agent17_entry_audit_source_ef7b95f4_gnm.json` — entry-wiring evidence
  (7/7, 7/7, 10/10).
- `reports/helpers/p93-agent-17.md` — this report.

## Verification

Commands run from `C:\dgps4-a17` (Python 3.12; stdlib only):

```text
python -X utf8 repo\tools\ps4\p93\agent17\verify_app0_runtime_staging.py ^
  --source-root work\wt_p92 ^
  --shader-manifest repo\analysis\release_gate\p93_agent17_shader_manifest_p92.json ^
  --extract-manifest repo\analysis\release_gate\p93_agent17_a30_indep_extract_manifest.json ^
  --out repo\analysis\release_gate\p93_agent17_app0_staging_a30.json

exit=2
[FAIL] /app0 runtime staging: required=349 ok=349 missing=0 mismatch=0 optional=2/2
       extract_files=419 movie_manifest_payload=66/85 warnings=0 failures=1
failure: staged movie payloads (bundle-uniform720-v2) differ from
prepared_movies_manifest output sha256/bytes for 19/85 entries (indices: [0, 2, 3,
4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 51, 68, 69, 70, 83, 84]); VideoService preload
does not verify output.sha256 (path+decoder only), metadata is stale for these
```

Relaxed mode (same inputs plus `--allow-prepared-manifest-payload-mismatch`,
output kept in work dir, not committed):

```text
exit=0
[PASS] /app0 runtime staging: required=349 ok=349 missing=0 mismatch=0 optional=2/2
       extract_files=419 movie_manifest_payload=66/85 warnings=1 failures=0
```

Negative control (a30 manifest filtered to the 104 `assets/*` files):

```text
exit=2
[FAIL] /app0 runtime staging: required=349 ok=104 missing=245 mismatch=0
       optional=0/2 extract_files=104 failures=52
```

Launch args / fail-fast:

```text
python -X utf8 repo\tools\ps4\p93\agent17\audit_launch_failfast.py ^
  --source-root work\wt_p92 ^
  --out repo\analysis\release_gate\p93_agent17_launch_failfast_audit.json

exit=0
[PASS] launch args / fail-fast audit: 21/21 checks passed
[OBS] engine.video_service_empty_config (latent_defect_observed) runtime_engine.cpp:519
[OBS] runtime.engine_config_default_true_overridden_in_entry (observed)
```

Entry audits (`work\p93tools\entry_audit.py` fetched from
`origin/agent-16/help-p93` `b6e54595`):

```text
python -X utf8 work\p93tools\entry_audit.py elf --elf work\p93\elfs\a16_build_a51int.elf --out work\p93\entry_audit_elf_be81fbd2.json     -> 7/7 PASS
python -X utf8 work\p93tools\entry_audit.py elf --elf work\p93\elfs\a30_interim_d6942f9a.elf --out work\p93\entry_audit_elf_d6942f9a.json -> 7/7 PASS
python -X utf8 work\p93tools\entry_audit.py source --repo-root work\wt_p92 --out work\p93\entry_audit_source_final_gnm.json            -> 10/10 PASS
```

Release/tag state check:

```text
curl.exe -s -o NUL -w "%{http_code}" https://api.github.com/repos/aminegold2011-crypto/drunken-goddess-ps4/releases/tags/ps4-fake-pkg-v2.1
404
git ls-remote origin refs/heads/agent-51/p93 refs/heads/agent-51/help-p92 refs/heads/agent-48/p92
a8fc9f2a99a2a44a6eb0f12235395ec40e551abf  agent-51/p93
ef7b95f43dca79f0469ef2de3903aa1245cfa03c  agent-51/help-p92
078516f5b2bb18b582b5b602115b110b82889f88  agent-48/p92
```

Not run / not verified: PS4 console boot, GNM rendering, PKG install; final
`ps4-fake-pkg-v2.1` artifact/live re-download verification (release not published).

## Handoff / Next steps

1. **Owner a51 (with a48):** generate the uniform720 prepared movie manifest from
   the uniform720 cache (`tools/ps4/prepare_movies.py --policy uniform720 ...`),
   confirm 85/85 `output.sha256`/`output.bytes`/dimensions equal the bundle loose
   entries / `video_fragment_uniform720.json`, and stage it at
   `/app0/movies/prepared_movies_manifest.json` (plus identical
   `/app0/assets/prepared_movies_manifest.json` if keeping fallback). Point
   `package_full --prepared-movies-manifest` at that file.
2. **Repack final v2.1** with the full runtime staging (analysis 157 required +
   2 optional, data 3, movies 86, assets 103 including 7 shaders; 349 required
   files, 2,746,262,102 bytes) and the final ELF `be81fbd2`; apply the a30 staging
   patch (`analysis/` + `data/` extra prefixes / `--extra-file-list`) or
   equivalent. Do not reuse `50899a05…` or the old v2.0 PKG.
3. **Restore the 5 p28 GNM blobs** from `078516f5` into the final integration
   commit (or cite the actual GNM-ON source commit for `be81fbd2`) so the recorded
   source tree reproduces the ELF; update `final_elf_build_info.json` accordingly.
4. **Run the gates before publishing:** `verify_app0_runtime_staging.py` on the
   final extracted `/app0` (expect strict PASS with
   `movie_manifest_payload_mismatch=0`), `verify_p30_release.py` artifact mode,
   and the live re-download verifier on the published tag. Publish
   `ps4-fake-pkg-v2.1` only after all pass.
5. **Fix the latent VideoService path defect** on p28/a15/a51 before movie
   playback is wired: set `paths.app0Root` (e.g. `/app0` or `config.repo_root`)
   on the engine-owned `VideoService`, or route playback through the configured
   `Ps4RuntimePorts` service.
6. Keep agent-30's interim PKG clearly TEST-ONLY (wrong ELF `d6942f9a`, stale
   action-policy movie manifest); it must not be uploaded as the v2.1 release.
