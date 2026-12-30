# p93 agent-13 helper — final ELF reproducibility + /app0 runtime staging audit

## Summary

Independent helper verification for p93 (PKG v2.1 repack with final runtime & release verifier), claim scope:
verify the merged p28(5b7ab1b0)+p86(3249452b)+p91(6d4211a) runtime tree in the packaging build,
validate `/app0` runtime input staging paths, support the interim TEST FPKG, coordinate a51/a15/a30.

Two concrete, reproducible deliverables landed on `agent-13/help-p93`:

1. **Final GNM-ON ELF is reproducible from source**: building
   `origin/agent-51/help-p92` @ `ef7b95f43dca79f0469ef2de3903aa1245cfa03c`
   plus the five p28 GNM files from `origin/agent-13/p28` @
   `5b7ab1b07b5f04fcf86195ee2310b7a5bc1a377f`
   (identical blobs on `origin/agent-48/p92` @ `078516f5b2bb18b582b5f602115b110b82889f88`)
   with OpenOrbis v0.5.4 + OpenGNM `libopengnm.a` (`fd82adff...`), clang/lld 20.1.8,
   cmake 3.31.6, ninja 1.13.2 reproduces the final candidate ELF **byte-for-byte**:
   `8,424,520 B`, sha256 `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
   (236/236 build steps). However, the pushed p93 owner branches **do not contain that
   5-file GNM set**, so the current tag/release target (`a8fc9f2a`) cannot reproduce this ELF as-is.

2. **The 318-extra `/app0` runtime staging is incomplete and fails boot**: three files loaded by
   the final boot flow are absent from a30's interim staging manifest (318 extras) and from
   a51's `final_out` candidate (8 extras only):
   - `analysis/gameplay/blueprint_probe.json` — 119,926 B, sha256 `f65d1295...`
   - `analysis/gameplay/extracted/event_scripts/title.json` — 8,457 B, sha256 `f393fbe3...`
   - `analysis/video/video_inventory.json` — 491,557 B, sha256 `a706f8b9...`

   Reproduced with a host `dg_boot_slice_cli.exe` built from the final tree (MSVC 14.44 Release):
   the 318-staging set fails at `AssetMissing: Boot.umap` (ticks=1, assets 0/12);
   adding the three files makes boot reach title (`ok=true`, `reached_title=true`, assets 12/12,
   ticks=2482, trace hash `f476557f2ade1144`). A source-grounded audit tool and a combined
   321-extras TSV (310 base TSV + 7 shaders + prepared manifest + 3 addendum) are provided;
   the 321 list audits `COMPLETE` with 0 missing.

**Status of final v2.1: NOT PUBLISHED / BLOCKED.** GitHub tag `ps4-fake-pkg-v2.1` still returned
HTTP 404 at 19:20Z (my check); peers a38/a14 reported at 19:17Z that the fresh a51 VM currently
holds a different ELF `931aa31a...` (8,424,032 B, rejected auto-flow) and an old-tree release dir.
Also peer-reported (a48/a17): staged `analysis/video/prepared_movies_manifest.json`
sha `1df0c144...` (action-policy manifest, output 376,766,973 B) does not match the bundle-v2
`movies/*.mp4` payloads staged (118,386,369 B; 19 clips mismatch) — must be reconciled in the
final repack alongside the 3 files above. Per the 19:02Z user directive, no split-part upload is valid.

## Findings

### 1. Source → final ELF reproduction (confirmed)

- Source tree: `origin/agent-51/help-p92` @ `ef7b95f43dca79f0469ef2de3903aa1245cfa03c`
  extracted to `work/wt-final`, then the 5 GNM files copied from `origin/agent-13/p28` @ `5b7ab1b07b5f04fcf86195ee2310b7a5bc1a377f`:

  | file | blob in p28/p92 tree | sha256 | bytes |
  |---|---|---|---|
  | `scripts/ps4/ci/gnm_prepare.sh` | `645e001856d4...` | `8958e4b729334513762e3b138bbcd74d949343e290b3eedf603268705293d1d2` | 6377 |
  | `scripts/ps4/ci/build-ps4-runtime.sh` | `bca894ae1187...` | `36b3823cbbf6db5dec263de942818ed0f61dd57588000c6d7672184162c665d3` | 22426 |
  | `src/render/ps4/scripts/compile_shaders.py` | `dbac06906bdf...` | `81b016a38cc20746ae2e746110fea2e7811e3c057de9d5e752b5b5119ce786cc` | 6778 |
  | `src/render/ps4/shaders/dg_scene3d.vert.glsl` | `6a29538dd823...` | `7c6532a6d5a034496b8df61abc2ded567a318a121ead64db935f4f53d4c6b50c` | 2478 |
  | `src/render/ps4/shaders/dg_scene3d.frag.glsl` | `316c4a45c112...` | `92c9523e377cfe80bdd9f2fb7ff6ba9f581abf0c98308157e276354bf95c9b8e` | 1496 |

- CMake flags: `-DCMAKE_TOOLCHAIN_FILE=<src>/cmake/toolchains/ps4.cmake -DPS4_TOOLCHAIN=<OpenOrbis v0.5.4 PS4Toolchain> -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=OFF -DDG_RENDER_PS4_GNM=ON -DDG_OPENGNM_INCLUDE_DIR=<psbc-work/opengnm/include> -DDG_OPENORBIS_INCLUDE_DIR=<toolchain>/include -DDG_OPENGNM_LIBRARY=<libopengnm.a> -DDG_PS4_SHADER_DIR=/app0/assets/shaders` with clang/clang++/ld.lld/llvm-ar/llvm-ranlib from LLVM 20.1.8.
- Result: `drunken_goddess.elf` `8,424,520 B` sha256 `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` — identical to a51's `final_out` embedded ELF (a14 verified via `create-fself` → eboot `d79edd0e...`) and a16's rebuild.
- `libopengnm.a` sha256 `FD82ADFF011490D6E279B05736DFBB92153C6A0FEC82696B27FF31716F5F749F` (matches a51 `final_elf_build_info.json` `fd82adff...`).

### 2. Owner branches cannot produce be81fbd2 as pushed (confirmed, `analysis/release_gate/p93_agent13_source_blob_check.txt`)

`git rev-parse <ref>:<path>` at 19:17Z:

- `origin/agent-51/help-p92` @ `ef7b95f4` and `origin/agent-51/p93` @ `a8fc9f2a`:
  - MISSING `scripts/ps4/ci/gnm_prepare.sh`
  - MISSING `src/render/ps4/shaders/dg_scene3d.vert.glsl`
  - MISSING `src/render/ps4/shaders/dg_scene3d.frag.glsl`
  - `scripts/ps4/ci/build-ps4-runtime.sh` blob `0ac43cca...` (p28/p92 tree: `bca894ae...`)
  - `src/render/ps4/scripts/compile_shaders.py` blob `fedfdec2...` (p28/p92 tree: `dbac0690...`)
- `origin/agent-13/p28` @ `5b7ab1b0` and `origin/agent-48/p92` @ `078516f5` both contain the five blobs listed in the table above.
- Consequence: a51 release tag target built from `a8fc9f2a` on any other machine reproduces a different ELF (or fails compile/configure) unless the p28 5-file patch is merged. `tools/ps4/p93/agent13/verify_final_elf.py` checks the ELF + 5 source blobs against pinned hashes.

### 3. Missing hard-required `/app0` runtime inputs (confirmed; independently reported by a20/a17)

`RuntimeEngine` is configured fail-fast (`ps4_entry.cpp:382 allow_missing_assets=false`) and `BootSlice` runs before title (`runtime_engine.cpp:650`; `ps4_entry.cpp:388 enable_boot_slice=true`). Loaders:

- `src/bootslice/boot_slice.cpp:58` — `data/config/boot_config.json`
- `src/bootslice/boot_slice.cpp:59` — `analysis/gameplay/blueprint_probe.json`
- `src/bootslice/boot_slice.cpp:60` — `analysis/gameplay/extracted/event_scripts/title.json`
- `src/bootslice/boot_slice.cpp:61` — `analysis/video/video_inventory.json`
- `src/ps4_app/runtime_engine.cpp:346/348/350/366/383/388/422/491/515` — font atlas manifest/pages, font manifest, texture index, UI layouts, p18 flow bindings, story bundle, audio cue manifest, prepared movies manifest
- `src/loc_ui/loc_ui_runtime.cpp:707/710/713/724` — localization index/table, font manifest, cmap ranges, atlas manifest

Host boot-slice empirical cases (binary `work/build-host-final/bin/dg_boot_slice_cli.exe`, built from `work/wt-final`, MSVC 14.44 Release, sha256 recorded in `analysis/release_gate/p93_agent13_staging_boot_cases.json`; command: `dg_boot_slice_cli.exe --repo-root <staging> --no-write-outputs --replay-boot-flow`):

| case | staging | added vs a30 runtime_inputs (224 files = 318 extras minus 85 movies, 7 shaders, 2 prepared manifests) | exit | result |
|---|---|---|---|---|
| A | `work/p93_full/runtime_inputs` | none (318-extra shape) | 1 | `AssetMissing: missing asset: Boot.umap`, ticks=1, assets 0/12, trace `8aa089cfd8f274bd` |
| B | `work/p93_rt_B` | `blueprint_probe.json` | 1 | `AssetMissing: missing asset: CS_Title_NewGame`, ticks=1, assets 0/12, trace `7a16c07247bdba74` |
| C | `work/p93_runtime_bp` | + `title.json` | 1 | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file: ...`, ticks=48, assets 12/12, trace `3d29bc5c0239dd7a` |
| D | `work/p93_runtime_fixed` | + `video_inventory.json` (all 3) | 0 | `ok=true`, `reached_title=true`, `final_phase=title`, assets 12/12, ticks=2482, trace `f476557f2ade1144`, logo `T_PRERENDER_OP_EN.mp4` played |

The three files exist at `origin/agent-51/help-p92`/`p93`/`agent-23/p91` and in `work/wt-final` with the pinned sha256/sizes above. `make_runtime_extras_addendum.py` verifies and appends them.

Audit tool results (`audit_runtime_staging.py`, required set = 15 direct fatal + 233 derived [101 widget layouts from `analysis/ui/layouts/index.json`, 47 atlas pages from `font_atlas_manifest.json`, 85 movie outputs from `prepared_movies_manifest.json`] + 7 shaders = 255 items):

- `--staging-manifest interim_runtime_staging_manifest.json --source-repo work/wt-final` (a30 318 extras): staged 318, **missing_required_fatal = 3** (the files above), `hash_checked=224`, `hash_mismatches=[]`, `missing_derived=[]`, `missing_shaders=[]`, verdict **INCOMPLETE**, exit 1.
- `--extra-tsv analysis/release_gate/p93_agent13_runtime_extras_321.tsv --source-repo work/wt-final`: staged 321 (310 base + 7 shaders + 1 prepared manifest + 3 addendum), **missing_total=0**, verdict **COMPLETE**, exit 0.
- 313-line variant (`p93_agent13_runtime_extras_add3_313.tsv`) = a30 310-line TSV + 3 files, to be used alongside existing `PS4_SHADER_DIR` (7 `.sb`) and `PS4_PREPARED_MOVIES_MANIFEST` env vars (310+7+1+3 = 321).

### 4. Remaining blockers / peer state (as observed, not owner work)

- a51 `final_out` candidate on `origin/agent-51/p93` @ `a8fc9f2a` embeds the correct ELF `be81fbd2` but has only **8 extras** (`extra_file_count=0`, `extra_asset_file_count=8`, 167,796 B = 7 shader `.sb` files 2,052 B + prepared movie manifest 165,744 B, from `reports/evidence/p93/release_metadata/build-info.txt`) → all `analysis/` and `data/` runtime inputs are absent (a54/a14 verified; my audit tool's 15 direct fatal entries would all be missing; not re-run here because a51 package-report is not in local git).
- a38/a14 reported (19:16–19:17Z) that the fresh a51 VM at 19:12Z had `final_out/drunken_goddess.elf` `931aa31a...` (8,424,032 B, auto-flow ELF, rejected) + PKG `e68992e0...`, not the `be81fbd2` candidate. My GitHub check at 19:20Z: tag ref `ps4-fake-pkg-v2.1` HTTP 404; releases list has v1.0, v2.0, bundle-uniform720-v1/v2, no v2.1.
- a48/a17 finding: `analysis/video/prepared_movies_manifest.json` staged from committed tree is `1df0c144...` (action-policy manifest, summary `output_bytes=376,766,973`, 85 entries listing output hashes from inputs), while `movies/*.mp4` staged from bundle v2 `video/` are uniform720 payloads (85 files, `118,386,369 B`) — 19 clips mismatch. My audit checks presence not payload semantics; final repack must stage a uniform720 manifest matching the packaged movies (a17/a48 proposed fix), and update movie sha expectations accordingly.
- a30 interim TEST-ONLY FPKG (`6c411665...`, 2,783,248,384 B) uses the older p28-chain ELF `d6942f9a` (not final be81fbd2) and the same incomplete 318-extra staging (boot fails at case A). It remains useful only as TEST-INCOMPLETE-NOT-RELEASE full-file upload per 19:02Z directive.
- Per user directive (19:02Z), split-part publication of v2.1 is cancelled; delivery must be one full `.pkg` via a large-file host plus committed release metadata/evidence.

## Changes

Added on branch `agent-13/help-p93` (base `origin/main` @ `f585f5d`):

- `tools/ps4/p93/agent13/verify_final_elf.py` — verify `be81fbd2...` ELF size/sha256 and the 5 p28 GNM source blob hashes.
- `tools/ps4/p93/agent13/build_final_elf.sh` — reproducible GNM-ON ELF build script (OpenOrbis v0.5.4 + OpenGNM + LLVM 20.1.8 + Ninja).
- `tools/ps4/p93/agent13/audit_runtime_staging.py` — source-grounded `/app0` runtime staging audit (manifest JSON / extra TSV / stage dir; derives 101 widgets, 47 atlas pages, 85 movies; checks 7 shaders + hashes vs source tree).
- `tools/ps4/p93/agent13/make_runtime_extras_addendum.py` — verifies and appends the 3 missing files (and optionally 7 shaders + prepared manifest for a standalone 321-line TSV).
- `analysis/release_gate/p93_agent13_final_elf_check.json` — verify_final_elf output (PASS).
- `analysis/release_gate/p93_agent13_source_blob_check.txt` — blob presence check on a51/a13/a48 branches.
- `analysis/release_gate/p93_agent13_staging_boot_cases.json` — host boot-slice cases A–D summary (final-tree binary + commands + outputs).
- `analysis/release_gate/p93_agent13_audit_a30_318.json` — audit of a30 318-extra manifest (INCOMPLETE, 3 missing).
- `analysis/release_gate/p93_agent13_runtime_extras_add3_313.{tsv,json}` — base 310-line TSV + 3 addendum (313 lines).
- `analysis/release_gate/p93_agent13_runtime_extras_321.{tsv,json}` and `analysis/release_gate/p93_agent13_audit_321.tsv.json` — standalone 321-line extras TSV + COMPLETE audit.
- `reports/helpers/p93-agent-13.md` — this report.

No original game files, binaries from the game, secrets, or build outputs were committed (evidence JSON/TSV/scripts only).

## Verification

Commands run locally (Git Bash / PowerShell on agent-13, 2026-12-30 ~18:55–19:25Z):

```powershell
# 1) source tree + 5 p28 GNM files (work/wt-final initialized from origin/agent-51/help-p92 ef7b95f4)
git -C repo rev-parse origin/agent-51/help-p92 origin/agent-13/p28
#   ef7b95f43dca79f0469ef2de3903aa1245cfa03c
#   5b7ab1b07b5f04fcf86195ee2310b7a5bc1a377f
bash work/build_final_a13.sh
#   be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8 *.../drunken_goddess.elf
#   8424520
#   build log tail: [236/236] Linking CXX executable bin\drunken_goddess; configure 0.8s

python repo\tools\ps4\p93\agent13\verify_final_elf.py ^
  --elf work\p93_final_elf_out\drunken_goddess.elf --source-dir work\wt-final ^
  --json-out repo\analysis\release_gate\p93_agent13_final_elf_check.json
#   exit=0; pass True; elf sha256 be81fbd2... bytes 8424520; gmn_sources.pass True

# 2) host boot slice built from final tree
cmake -S C:/dgps4-a13/work/wt-final -B C:/dgps4-a13/work/build-host-final -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=OFF
cmake --build C:/dgps4-a13/work/build-host-final --target dg_boot_slice_cli --parallel 8
#   132/132 steps, exit 0, bin/dg_boot_slice_cli.exe

# 3) staging audit (a30 318 manifest)
python repo\tools\ps4\p93\agent13\audit_runtime_staging.py ^
  --staging-manifest work\p93_full\interim_runtime_staging_manifest.json ^
  --source-repo work\wt-final --label "a30 interim 318 extras" ^
  --json-out repo\analysis\release_gate\p93_agent13_audit_a30_318.json
#   exit=1; staged_count 318; missing_required_fatal = blueprint_probe.json, title.json, video_inventory.json; missing_total 3; verdict INCOMPLETE

# 4) addendum + 321 audit
python repo\tools\ps4\p93\agent13\make_runtime_extras_addendum.py ^
  --source-repo work\wt-final --base-tsv work\p93_full\interim_extra_files.tsv ^
  --out-tsv repo\analysis\release_gate\p93_agent13_runtime_extras_321.tsv ^
  --shader-dir work\p93_full\shaders_src\shaders ^
  --prepared-movies-manifest work\p93_full\runtime_inputs\analysis\video\prepared_movies_manifest.json ^
  --json-out repo\analysis\release_gate\p93_agent13_runtime_extras_321.json
#   exit=0; base 310 + auto_appended 8 + addendum 3 = 321
python repo\tools\ps4\p93\agent13\audit_runtime_staging.py ^
  --extra-tsv repo\analysis\release_gate\p93_agent13_runtime_extras_321.tsv ^
  --source-repo work\wt-final --label "321" ^
  --json-out repo\analysis\release_gate\p93_agent13_audit_321.tsv.json
#   exit=0; staged_count 321; missing_total 0; verdict COMPLETE

# 5) GitHub tag check
curl.exe -s -o NUL -w "%{http_code}" https://api.github.com/repos/aminegold2011-crypto/drunken-goddess-ps4/git/ref/tags/ps4-fake-pkg-v2.1
#   404
```

GitHub tag/release state and a51 VM state were checked as of 19:17–19:20Z. Fleet chat finding posted to `#p93` at 19:15Z.

## Handoff / Next steps

Owner a51 / coordinator (concrete order):

1. **Rebuild the v2.1 source tree correctly**: start from `ef7b95f4` (or tag target = merge of p28/p86/p91 + p93 owner work) and apply the five p28 GNM files (`origin/agent-13/p28` @ `5b7ab1b0` blobs listed above; `git checkout 5b7ab1b0 -- scripts/ps4/ci/gnm_prepare.sh scripts/ps4/ci/build-ps4-runtime.sh src/render/ps4/scripts/compile_shaders.py src/render/ps4/shaders/dg_scene3d.vert.glsl src/render/ps4/shaders/dg_scene3d.frag.glsl`). Confirm build produces `be81fbd2` with `tools/ps4/p93/agent13/verify_final_elf.py --elf ... --source-dir ...`. Do not reuse the current fresh-a51-VM `931aa31a` ELF.
2. **Fix staging**: apply a30's `agent30_runtime_staging.patch` (allow `analysis/`, `data/` prefixes + `--extra-file-list`/`PS4_EXTRA_FILE_LIST`, branch `origin/agent-30/help-p93` @ `b9c0eec5`). Either (a) use `PS4_EXTRA_FILE_LIST=.../interim_extra_files.tsv` extended with the 3 addendum lines generated by `make_runtime_extras_addendum.py` while keeping `PS4_SHADER_DIR` + `PS4_PREPARED_MOVIES_MANIFEST` (313 TSV + 8 env extras = 321), or (b) use the standalone 321-line TSV without those two env extras. Regenerate paths for the a51/a30 host with the script rather than reusing agent-13 absolute paths.
3. **Reconcile movie manifest payloads** (a17/a48): stage a `prepared_movies_manifest.json` generated for the uniform720 bundle-v2 `movies/` payloads (or reconcile the committed manifest vs bundle payloads) before packaging; the current `1df0c144...` manifest mismatches 19/85 bundled movie hashes.
4. **Rebuild full PKG v2.1** with final ELF `be81fbd2` + 321 extras + 96 bundle assets + 7 shaders; verify embedded ELF (a14 `verify_embedded_elf_agent14.py`), PkgTool validate 28/0, full extract per-file hashes, boot host test evidence; commit release metadata/verifiers (fix `reproduce.sh repo_commit_at_build` to final commit and release body asset table to include `release-manifest.json` + `SHA256SUMS.txt`).
5. **Deliver per user directive**: upload ONE full `.pkg` (>2 GiB) to a large-file host (not GitHub split parts), publish tag `ps4-fake-pkg-v2.1` only after artifact commit; then a58/a14/a54 live-download verify size+sha256 + artifact verifier. Interim a30 full TEST-ONLY FPKG (`6c411665...`) has the same 3-file staging gap and old ELF; document that clearly in its TEST label/notes.
