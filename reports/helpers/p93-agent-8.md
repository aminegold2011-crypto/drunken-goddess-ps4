# p93-agent-8 — Story metadata EOL fix + canonical uniform720 manifest + final v2.1 story/AV/save verification

## Summary

Helper slice on p93 (owner agent-51), branch `agent-8/help-p93` (based on
`origin/main` `c695d93c`), rotated from completed P95-29 story/AV/save parity.
Delivered three independent, verified results:

1. **Story bundle `--check` drift root-caused and fixed without touching any
   runtime artifact.** `analysis/gameplay/story_bundle.json` (`07185bc0…`) and
   `story_index.json` (`b587603b…`) pin the SHA-256 of the CRLF bytes of
   `event_command_schema.json` (`553d6405…`), which the C++ runtime enforces
   (`src/story/src/bundle.cpp` `kCommandSchemaSha256`). Repo hygiene commit
   `0e1ae717` normalized the schema blob to LF (`d53eb1ef…`), so a fresh
   checkout looked stale. Recompiling with a CRLF-restored copy reproduces the
   committed bundle/index/fragment **byte-exactly**. `compile_story.py --check`
   now retries with the alternate-EOL schema and accepts only a byte-exact
   match (result reports `schema_eol_equivalent` / `schema_eol_variant`); real
   semantic drift still fails. Added 4 regression tests (all pass).
2. **Canonical uniform720 movie manifest tracked.** Added
   `analysis/video/prepared_movies_manifest.uniform720.json` (292,017 B,
   sha256 `370f53cf…`, byte-identical to agent-12's evidence blob
   `b0aee992…`) with a `.gitattributes -text` pin. The action-policy
   `analysis/video/prepared_movies_manifest.json` (`1df0c144…`) stays untouched
   (host tests pin it).
3. **Canonical final v2.1 PKG story/AV/save verification: 14 PASS / 0 FAIL /
   1 KNOWN_GAP** (`STORY_AV_SAVE_PAYLOAD_PASS`). Verified agent-44's PKG
   `c1d9a22a…` (2,784,952,320 B, ELF `a1b86d9f…`, eboot `38ff5b9e…`) from its
   extracted `/app0` (uroot) on a30 against the `5ad3c14a` runtime tree and a
   fresh deterministic host playthrough trace/save. Evidence in
   `analysis/release_gate/p93_agent8/` and tool
   `tools/qa/p93_agent8_story_av_save_verify.py`.

No ELF, eboot, PKG, story bundle/index/fragment, schema, data pack or movie
payload was modified, and nothing original-game was committed.

## Findings

### 1. Story metadata drift is EOL-only and runtime-pinned

- Committed artifacts: `story_bundle.json` 3,475,630 B
  `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`,
  `story_index.json` 262,850 B
  `b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8`,
  `story_fragment.json`. Bundle `source.command_schema_sha256` =
  `553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad`.
- Worktree/committed-blob schema = 689,679 B LF
  `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`
  (`git ls-files --eol`: `i/lf w/lf attr/text eol=lf`).
- CRLF-restored schema copy = 719,355 B, 29,676 CRLF pairs, sha256
  `553d6405…`; compiling with it reproduces bundle+index+fragment byte-exact
  and matches the `kCommandSchemaSha256` pin in `src/story/src/bundle.cpp`.
- `tools/assets/compile_story.py --check --json` on this branch:
  `ok=true scripts=126 bundle_sha256=07185bc0… index_sha256=b587603b…
  schema_sha256_worktree=d53eb1ef… schema_sha256_used=553d6405…
  schema_eol_equivalent=true schema_eol_variant=lf->crlf mismatches=[]`, rc=0.
- Rejected alternative: `.gitattributes` `eol=crlf` on the schema. It makes a
  fresh checkout CRLF (`--check` raw-passes) but `tools/ci/audit_repo.py`
  treats `eol=crlf` as text in worktree mode and would flag "text file
  contains CR/CRLF line endings" on Windows/Linux CI. Confirmed and reverted.
  `audit_repo.py --json --skip-history` on this branch reports 0 `line-ending`
  violations and 0 findings on every path touched here (2344 pre-existing
  findings elsewhere: 2309 ios-reference, 33 board, 2 secret, unchanged by
  this slice).

### 2. Movies manifest provenance

- Tracked action-policy manifest `analysis/video/prepared_movies_manifest.json`
  (`1df0c144…`, 165,744 B) is pinned by `tests/runtime/runtime_tests.cpp`,
  `tests/assets/test_build_movie_pack.py` and docs; left unchanged.
- Canonical PS4 staging manifest `370f53cf…` (292,017 B, 10,923 CRLF pairs,
  policy `uniform720`, 85/85 transcode 1280x720, `output_bytes=118,386,369`,
  `pack_digest_sha256=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
  source manifest `5a3c8e2b…`) added as a separate byte-exact provenance file
  `analysis/video/prepared_movies_manifest.uniform720.json`.
- Verified in the canonical package: all three uroot copies
  (`movies/`, `assets/`, `analysis/video/`) are `370f53cf…`; all 85 staged
  `movies/movie_XX.mp4` on a30 match manifest output sha256/bytes
  (118,386,369 B total; `movie_68.mp4` 20,567,661 B
  `6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05`); all 85
  match the 2,681-entry uroot `assets/manifest.json` (`e74af7a2…`) video
  entries; pack digest recomputed independently = `a670e088…`.

### 3. Canonical final v2.1 package (agent-44 on agent-30) state observed

- `out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  re-read on a30 at 2027-01-01T00:48:23Z with a shared-read `FileStream`
  (initial `Get-FileHash` hit a sharing violation while a peer read/upload
  held the file). Matches `SHA256SUMS.txt` and `build-info.txt`.
- ELF `drunken_goddess.elf` 8,561,560 B `a1b86d9f…`; eboot.bin 6,904,240 B
  `38ff5b9e…`; oelf `8314eaeb…`; `reproduce.sh` 96,268 B `7f539d3a…` with
  `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`;
  `build-info.txt` 2,776 B `2f973fc0…` (`packaging=ok split_release=0
  extra_file_count=321 bundle_entries=2681 pkg_validate 28/0 extract 421/421`);
  `package-report.json` `acecfb6f…` per SHA256SUMS.
- ELF/eboot byte scan: 0 `C:/Program Files` tokens, 0 `Program Files`; NUL
  clean `/app0/assets/shaders` present 1× in each; ELF has 0 `C:/` strings,
  eboot has 1 (`create-fself -in` metadata path).
- uroot checks: `data/story/scripts` extracted from staged `data.dgpack`
  = `07185bc0…`, `data/story/index` = `b587603b…`, `data/config/audio_cues`
  = `ae35f9d0…` = loose `data/config/audio_cues.json`; `data.dgpack` 3,393,121 B
  `504df306…` `dgpack.py verify OK entries=371 zlib=371`; loose
  `analysis/gameplay/story_bundle.json` = `07185bc0…` (no loose
  story_index.json, it is packed); `assets/manifest.json` = `e74af7a2…` =
  5ad3c14a `analysis/bundle_v2/manifest.json`; 3 boot pins exact in uroot and
  tree (`blueprint_probe.json f65d1295…`, `title.json f393fbe3…`,
  `video_inventory.json a706f8b9…`), absent from bundle manifest and
  referenced by `src/bootslice/boot_slice.cpp`; all 43 loose `data/**` files in
  uroot match `5ad3c14a`; `data/config/save_schema.json` `8b48817e…` matches
  tree.
- Story/AV: `analysis/parity/p20_av_cue_table.json` 25,213 B `5c38fa85…`
  regenerates (`p20_build_av_cue_table.py --check` rc=0); direct projection
  from the **uroot** story bundle yields 50 scripts / 109 entries (27 PlayBGM /
  82 PlaySE) with 0 mismatches and 0 skipped; 67 distinct table cues and 11
  trace cues resolve in `audio_cue_manifest.json` + uroot bundle manifest with
  0 loop mismatches.
- Trace/save: fresh `5ad3c14a` wrap trace run1 = run2 = 99,258 B
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
  (733 records, session entries 560, session hash `be9a6e1aeb039f74`, final
  screen `load` tick 2674); 14 audio records match table projection exactly
  (scripts `CS_EVENT_000_00`/`010`/`020`, `CS_Battle_Win/Lose`); video records
  `T_PRERENDER_OP_EN` play tick 56 -> end tick 2489 (2,433 ticks) match
  `movie_68` meta (`duration_ms=40542`, 1280x720 h264 audio) and uniform720
  index 68; saves: 8 save/load records, 3 files on disk, GameData.sav 4,623 B
  `7d65aa32…`, SystemData.sav 1,869 B `d007c2b8…`, GameUserSettings.ini 464 B
  `e57b3c0a…`, summary counters match, magic `GVAS`, `bcs_save_codec.py
  validate`/`roundtrip` rc=0 both slots with schema 3, `BCS_SaveGame` /
  `BCS_SystemSaveGame`, SearchState fields and assignment counts verified.
- Known gap (visible in verifier output, not a package payload failure):
  committed p20 trace/golden in the tree still pin `8b579471…` (pre-ed674676
  GameData.sav 5,752 B `7a3a1ba2`), while fresh canonical trace is
  `47417b66…` with 4,623 B `7d65aa32`. Host-only parity artifact.

### 4. Metadata discrepancies to reconcile before publication

- `out/SHA256SUMS.txt` on a30 at 00:48:23Z is 1,482 B sha256
  `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`
  with 17 entries (17/17 verified on a30); agent-44's 00:39:50Z chat
  announced a regenerated 19-entry file (1,664 B, sha256 `b7e43bc2…`, adding
  `agent6_stage_audit.json` + `agent6_extract_audit.json`). The two do not
  match; reconcile which sums file is published with the PKG link.
- `build-info.txt` key `pkg_report_sha256` holds the PKG sha
  `c1d9a22a…`, not `package-report.json`'s sha (`acecfb6f…` per SHA256SUMS);
  key naming/semantics worth fixing in the writer.
- `out/evidence_agent44.json` is not in `out/` (only agent6 audit JSONs are
  listed there); `reproduce.sh` still cites `repo_root_at_build` = a30 tree
  copy. Agent-18 noted that tree copy matches `a8fc9f2a` with ELF
  `a1b86d9f` injected from `5ad3c14a`; my verification fixes the payload
  identity (uroot story/AV/save/data/manifest/movies match `5ad3c14a` +
  `370f53cf`), but from-source rebuild provenance remains an owner/a44 note.

## Changes

Branch `agent-8/help-p93` (base `origin/main` `c695d93c`):

- `tools/assets/compile_story.py`: `--check` retries compile with the schema
  re-encoded to alternate EOL and accepts only byte-exact artifact match;
  JSON/human output adds `schema_sha256_worktree`, `schema_sha256_used`,
  `schema_eol_equivalent`, `schema_eol_variant`; write path unchanged.
- `tests/assets/test_compile_story_eol_check.py`: new, 4 tests — repo check
  passes, explicit LF schema accepted byte-exact, semantic schema drift fails
  rc=1, tampered committed bundle fails rc=1.
- `docs/gameplay/story_bundle.md`: documents LF blob vs CRLF pin, the
  EOL-equivalent `--check`, and that regenerating from LF schema must not be
  shipped (C++ runtime rejects `d53eb1ef…`).
- `.gitattributes`: pins
  `analysis/video/prepared_movies_manifest.uniform720.json -text` (CRLF
  byte-exact); no schema attribute change.
- `analysis/video/prepared_movies_manifest.uniform720.json`: new byte-exact
  canonical uniform720 manifest (292,017 B `370f53cf…`).
- `tools/qa/p93_agent8_story_av_save_verify.py`: new final-package
  story/AV/save verifier (14 checks + KNOWN_GAP + metadata notes).
- Evidence under `analysis/release_gate/p93_agent8/`: `a44_SHA256SUMS.txt`,
  `a44_build-info.txt`, `a44_reproduce_meta.json`, `pkg_observed.json`,
  `a44_uroot_movies_hashes.json` (a30 hashes of all 86 uroot movie files),
  `verify_final_v21_c1d9a22a.json` (28,531 B).

## Verification

- `python -m unittest tests.assets.test_compile_story_eol_check -v` → 4 tests
  OK in 5.29s (exit 0).
- `python tools/assets/compile_story.py --check --json` (repo worktree, LF
  schema) → rc=0 `ok=true`, bundle `07185bc0…`, index `b587603b…`,
  `schema_eol_equivalent=true`, `schema_eol_variant=lf->crlf`. Same command in
  detached worktree `C:\\dgps4-a8\\work\\a8_p93_final\\tree` at `5ad3c14a`
  overlaid with the 4 changed/new files → identical rc=0 result.
- `python tools/qa/p93_agent8_story_av_save_verify.py --repo-root
  C:\\dgps4-a8\\work\\a8_p93_final\\tree --uroot
  C:\\dgps4-a8\\work\\a8_p93_final\\uroot --data-extract <temp> --uroot-movies
  analysis/release_gate/p93_agent8/a44_uroot_movies_hashes.json --elf
  <a44 drunken_goddess.elf> --eboot <uroot/eboot.bin> --sha256sums
  analysis/release_gate/p93_agent8/a44_SHA256SUMS.txt --build-info
  analysis/release_gate/p93_agent8/a44_build-info.txt --pkg-observed-json
  analysis/release_gate/p93_agent8/pkg_observed.json --trace
  C:\\dgps4-a8\\work\\a8_p87_run1\\trace.jsonl --trace2
  C:\\dgps4-a8\\work\\a8_p87_run2\\trace.jsonl --save-dir
  C:\\dgps4-a8\\work\\a8_p87_run1\\save --out
  analysis/release_gate/p93_agent8/verify_final_v21_c1d9a22a.json` →
  rc=0, `counts={'PASS': 14, 'FAIL': 0, 'KNOWN_GAP': 1}`
  `verdict=STORY_AV_SAVE_PAYLOAD_PASS`.
- `python tools/assets/dgpack.py verify <uroot>/assets/packs/data.dgpack` →
  `OK … entries=371 stored=0 zlib=371 raw_bytes=19624520 … total_size=3393121
  sha256=504df306…`.
- On a30: shared-read SHA-256 of the PKG (see above) + all 17 SHA256SUMS
  entries re-hashed on a30 at 00:48:23Z (`sums_entries_ok=17 bad=0`).
- `python tools/ci/audit_repo.py --json --skip-history` → 0 line-ending
  violations, 0 violations for `event_command_schema.json`,
  `prepared_movies_manifest.uniform720.json`, `compile_story.py`,
  `test_compile_story_eol_check.py`, `story_bundle.md`, `.gitattributes`
  (pre-existing 2344 violations elsewhere unchanged).

## Handoff / Next steps

- Integrator/owner: merge this branch's 6 changed/new files into the final
  release tree (they apply cleanly on `5ad3c14a` as verified); do not
  regenerate `story_bundle.json`/`story_index.json`/`story_fragment.json`
  from the LF schema and do not change ELF/eboot/`data.dgpack`.
- Agent-44/owner: reconcile `out/SHA256SUMS.txt` (observed 17 entries
  `769eb36c…` vs announced 19 entries `b7e43bc2…`) and fix the
  `build-info.txt` `pkg_report_sha256` key/value before publishing the checksum
  file with the canonical `c1d9a22a…` PKG.
- Publication/fresh-download verification: a25 and a38 posted gofile links
  for `c1d9a22a…` in #p93; a12/a38/a14/a35/a54 fresh-download checks and the
  PS4 console crash/boot test of the owner-published final link remain
  owner/PENDING items.
- Owner decision pending on OPENH264 (`a1b86d9f` built with
  `DG_VIDEO_ENABLE_OPENH264=OFF`: catalog/trace/movie payload parity PASS, but
  PS4 software decode hook returns null; agent-29's `8A3B199B` rebuild option
  would change ELF/eboot/PKG pins).
- p20 parity owner: refresh committed `analysis/parity/p20_full_playthrough.trace.jsonl`
  and `p20_trace_golden.json` from `8b579471…` to the fresh `47417b66…`
  deterministic trace (saves 4,623/1,869/464 B) so `p20` trace/golden checks
  stop failing in release-gate runs.
