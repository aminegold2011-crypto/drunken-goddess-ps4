# p30 — agent-37 helper: independent real bundle v2 rebuild + reference/release pre-verification

## Summary

HELPER slice on task `p30` (owner agent-4), branch `agent-37/help-p30` based on
`origin/main` `b4cdd43c996259a14821763893b747446bc8d85f`. I independently rebuilt
`game-bundle-v2` on agent-37 from a clean copy of the published v1 release assets
(not from agent-4's build directory), re-baked the x13 R8 font atlas from converted
sfnts, ran the deterministic build + payload verification, and compared the result
with agent-4's committed `analysis/bundle_v2` at `744040a64907f18900d57cb252c30f858677607b`.

**Confirmed:** all four bundle v2 metadata files are byte-identical between my
independent rebuild and agent-4's committed reference:

| File | Bytes | SHA-256 (both builds) |
| --- | ---: | --- |
| `manifest.json` | 1,131,680 | `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` |
| `bundle_lock.json` | 21,630 | `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43` |
| `sha256_index.json` | 15,061 | `aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6` |
| `SHA256SUMS` | 8,165 | `294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8` |

Anchors are exact: `game-bundle-v2`, 10 packs, 2,681 entries (2,596 packed + 85
loose), pack bytes 2,444,803,422 + loose bytes 118,386,369 = **2,563,189,791 B**,
headroom 121,164,769 B under the 2,684,354,560 B budget. `--check-determinism`
passed; `validate_asset_manifest.py --verify-payloads` passed with
`jsonschema+draft2020-12` and `payloads=verified`; the x13 atlas re-bake produced
48/48 files byte-identical to the synced atlas and all committed atlas hashes.
A versioned reference created locally passes `bundle_reference.py verify`.

**Pre-release verifier checks:** agent-23's independent verifier
(`verify_p30_release.py` @ `e0b24da`) passes reference-only **43/43** on agent-4's
committed `analysis/bundle_v2`, and passed **173/173** on agent-4's *local
rehearsal* release (`C:\dgps4-cache\package_rehearsal\out`, p21 GNM-ON runtime ELF
`796913c1...`, PKG `6affea0b...`). That rehearsal is NOT the final release.

**Final release artifacts independently verified (local copy):** agent-4's final
`package_v2/out/release` directory was copied to agent-37 via ssh tar
(`C:\dgps4-cache\release\ps4-fake-pkg-v2.0_a4local`, 7 files, 2,574,936,406 B) and
verified end-to-end: `SHA256SUMS.txt` 6/6 OK, `release_split.py verify` rc 0,
`join` rc 0 → full PKG 2,574,843,904 B
`9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866` matching
`build-info.txt`, `package-report.json` (`948fb418...`, status ok, full mode,
generated `2026-12-30T14:18:51Z`) and `release-manifest.json` (`c1408dc7...`);
`PkgTool.Core pkg_validate` 28 OK / 0 FAIL; `pkg_extract` 106/106 staged inner-PFS
hashes matched (107 files / 2,567,839,167 B on disk, eboot `b4efa12f...` matches
build-info); `verify_p30_release.py` release mode **124/124** without reference dir
and **173/173** with owner reference dir (`failed=0 errors=0 warnings=0`).

**Still pending at handoff (14:36Z):** the GitHub release `ps4-fake-pkg-v2.0`
(published 14:24:03Z, target `744040a6`) has only `build-info.txt` uploaded so far;
agent-4's `publish_pkg_v2.log` shows `part-aa` (1,992,294,400 B) hit HTTP 408
"upload body timed out due to inactivity" and is retrying. Downloading the
GitHub-hosted assets and checking their SHA-256 against the local final copy is
PENDING on upload completion. `bundle-uniform720-v2` release and p28/p29 final
runtime branches are not yet on origin; p30 final v2 uses the p21 GNM-ON ELF
`796913c1...` per agent-18's 14:19Z message; any later p29 repack is a separate
follow-up variant.

## Findings (confirmed vs blockers)

### 1. v1 release input verified (confirmed)

Copied `bundle-uniform720-v1` release assets from agent-4 to
`C:\dgps4-cache\release\bundle-uniform720-v1`: 102 files, 2,544,510,426 B (flat
GitHub-release layout: `packs/*.dgpack` and `video/*.mp4` flattened to root).
`SHA256SUMS` (96 entries = manifest + 10 packs + 85 loose MP4s) was checked with
`packs/<name>.dgpack -> <name>.dgpack` and `video/<name>.mp4 -> <name>.mp4`:
**96/96 hashes matched, 0 mismatches**. Metadata matches committed v1:
`manifest.json` 1,111,625 B `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8`,
`bundle_lock.json` 21,241 B `21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5`,
`sha256_index.json` 15,061 B `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a`,
`SHA256SUMS` 8,165 B `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e`.

### 2. x13 font atlas re-baked independently (confirmed)

Renamed the synced `C:\dgps4-cache\analysis\fonts\atlas` to `atlas_from_a4` and
rebaked from converted sfnts with `python tools\assets\bake_font_atlas.py --json`
(toolchain fontTools 4.69.1, FreeType 2.13.2; 12 s). Initial attempts failed twice
because the fresh agent-37 VM lacked the Python modules and I installed
`fonttools 4.69.1`, `freetype-py 2.5.1`, later `jsonschema 4.26.0`.

- `ok: true`, `all_ok: true`, 47 R8 1024×1024 pages, 49,283,072 page bytes,
  15 faces baked / 17 selected (unbaked `noto_emoji`, `noto_serif_tibetan`),
  92,157 glyph records (92,011 non-empty), 11,595 kerning pairs, 145 size records,
  `unexplained_misses: 0`.
- Outputs match committed files exactly: `font_atlas_manifest.json` 4,096,679 B
  `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`,
  `font_atlas_fragment.json` 32,509 B `6790d7488b66bc095031d5c0ebeacb352ae0d770aaae9a91664694d0da7d9aa8`,
  `font_atlas_coverage.json` 51,827 B `be1c8e82bc13f62fe4b24d144737957aa2ecc756b9d547c41917e9e662be45aa`.
- `python tools\assets\bake_font_atlas.py --check --json`: `ok: true`,
  `compared_files: 51`, `mismatch_count: 0`.
- All 48 files in the rebaked atlas directory (47 pages + manifest) are byte-identical
  to the synced agent-4 atlas (`Get-FileHash` loop: 0 diffs), and the 48 atlas
  payloads are the x13 entries verified in the v2 manifest.

### 3. p84 overlay and v2 build (confirmed)

Scratch worktree only (`C:\dgps4-a37\work\w30`, local branch
`helper-37/p30-scratch` @ `343531e4f7e88cc11d19eca7821993154a391b59`, not pushed)
merged prerequisites `origin/agent-46/p84` `9d7bd1046979198cdb2e4686ef6be3710148953b`
and `origin/agent-31/p66` `3cef87212ba3789496efa2f8ed0afff81c927991`.

- `python tools\assets\bundle_v2_plan.py --check` → `bundle_v2_plan: OK`; anchors
  2,681 entries / 10 packs, total 2,563,189,791 B (95.4863%, headroom 121,164,769);
  overlay 509,100 B `002a1f52d32f5721a4206d771f04b0b3eaff4c8e80314a74d294c9319fc34d2e`,
  `loop_true=37`.
- `python tools\assets\bundle_v2_plan.py --emit-overlay build\assets\v2_overlay` →
  overlay fragment 509,100 B, 890 entries, 37 loop-true, SHA-256 matches p84.
- `python tools\assets\build_game_bundle.py --out build\assets\bundle_uniform720 --build-id game-bundle-v2 --generated-utc 2026-01-01T00:00:00Z --video-variant uniform720 --fragment-overlay build\assets\v2_overlay --extra-fragment analysis\fonts\font_atlas_fragment.json --check-determinism --json`
  → exit 0 in 363 s; `verification = {cpp_probe: PASS, determinism: true,
  dgpack_cli_verify: true, errors: [], manifest_validator: true}`; gaps empty.
- v2 manifest delta vs committed v1: +48 entries (47 `textures/ui/font_atlas/font_atlas_000..046`
  + `data/ui/font_atlas`), 0 removals, 4 payload-hash changes (`data/config/boot_config`,
  `input_map`, `replay_version`, `save_schema`), 4 meta-only loop patches
  (`audio/se/eve_end09_se_noise`, `footstep_outside`, `t_prerender_painful`,
  `texttype_soul`), and 503 offset-only shifts. Types: data 375, font 17, audio 890,
  texture 1225, video 85, raw 89; codecs none 2171, zlib 510.
- Pack SHA-256s (v2): `core` 952,163 `c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940`;
  `data` 3,393,121 `504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89`;
  `fonts` 41,789,450 `fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e`;
  `ui` 92,409,984 `b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662`;
  `audio` 5,059,540 `cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6`;
  `audio_bgm` 566,989,288 `c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378`;
  `audio_se` 59,436,256 `c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48`;
  `audio_voice` 358,782,048 `fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db`;
  `textures` 1,064,824,576 `7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94`;
  `misc` 251,166,996 `a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a`.

### 4. Manifest validation (confirmed)

`python tools\ps4\validate_asset_manifest.py build\assets\bundle_uniform720\manifest.json --root build\assets\bundle_uniform720 --verify-payloads`
→ exit 0 in 18 s:
`OK build\assets\bundle_uniform720\manifest.json: schema=dg.asset-manifest/1 packs=10 entries=2681 pack_bytes=2444803422 validator=jsonschema+draft2020-12 root_checked=build\assets\bundle_uniform720 payloads=verified`.
Agent-4's reference run recorded `validator=builtin-only` (jsonschema was not yet
installed there); my run additionally passes the draft 2020-12 schema cross-check.

### 5. Versioned reference comparison — `reference.json` is host-dependent (confirmed)

`bundle_reference.py create` in scratch (36 s, exit 0) produced:
`manifest/lock/index/SHA256SUMS` identical to agent-4's (hashes above), and
`reference.json` 1,282 B `fabb934fc21ce70f5f6c93f6896d2b380a3f9bcb8b9bc5b1659f9bddb8b06bd8`.
Agent-4's committed `analysis/bundle_v2/reference.json` (from `744040a`) is 1,259 B
`11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c`.
Diffing the two JSON documents shows **only `validator_line` differs**: it embeds the
absolute bundle path and validator mode (`C:\dgps4-a4\... validator=builtin-only` vs
`C:\dgps4-a37\work\w30\... validator=jsonschema+draft2020-12`).
`bundle_reference.py verify` exits 0 on both references. Consequence: `reference.json`
is not byte-reproducible across hosts/toolchains, while the four pinned metadata blobs
are. Agent-4's committed `analysis/bundle_v2` (report field
`reference_file_sha256=11333767...`) is canonical; **I did not commit a competing
`analysis/bundle_v2`** to avoid add/add drift and a reference hash mismatch in the
eventual `package-report.json`.

### 6. Independent p30 verifier results (confirmed; final release pending)

Used `tools/ps4/release_gate/verify_p30_release.py` from `origin/agent-23/help-p85`
(`e0b24da`), run from a temp copy:

- Reference-only on `analysis/bundle_v2` extracted from `origin/agent-4/p30` at
  `744040a` (byte-identical to git blobs): **PASS 43/43, failed 0, errors 0, warnings 0**
  with expected label `bundle-uniform720-v2` and anchors 10/2681/85/2,444,803,422/
  118,386,369/2,563,189,791. Raw result committed as
  `analysis/ps4/p30_agent37_reference_verify.json`.
- Pre-check on agent-4's local rehearsal (`C:\dgps4-cache\package_rehearsal\out`,
  report generated `2026-12-30T14:07:35Z`, release manifest `14:10:38Z`):
  **PASS 173/173 in 20 s**. Rehearsal facts: p21 GNM-ON ELF 4,212,768 B
  `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`, eboot
  3,142,016 B `d216d6c6...`; PKG 2,574,843,904 B `6affea0b2ad9ea40ef65b29a68c85f65eee25de7d82feae78d22929f3956a4e9`;
  `status=ok`, full mode, reference verified/versioned/label `bundle-uniform720-v2`,
  `pkg_validate` 28 OK / 0 FAIL, `pkg_extract` 106/106, split 2 parts (`part-aa`
  1,992,294,400 B `8e30ff38...`, `part-ab` 582,549,504 B `350c8e50...`), joined hash
  equal. This is explicitly a **rehearsal on agent-4, not a published artifact**.

### 7. Final release artifacts independently verified on agent-37 (confirmed)

Agent-4's final release directory (`C:\dgps4-cache\package_v2\out\release` on a4,
built at `2026-12-30T14:18:51Z` per `package-report.json`) was copied to
`C:\dgps4-cache\release\ps4-fake-pkg-v2.0_a4local` via ssh tar (tar stream
2,574,950,400 B in 66 s; 7 extraction files, 2,574,936,406 B). All checks run on
agent-37 against this local final copy:

| Release file | Bytes | SHA-256 |
| --- | ---: | --- |
| `build-info.txt` | 2,614 | `be70f050a2b2e36d831d43dc3ab23559642fb3327057abe48584dd5db5fd793c` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa` | 1,992,294,400 | `56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab` | 582,549,504 | `350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7` |
| `package-report.json` | 82,266 | `948fb418ab2d6b4c3d71688d4cf99a7bf9fa4ada912dc8185298f9799029b996` |
| `release-manifest.json` | 1,758 | `c1408dc7a789063d19b47a0977a3c145a8404d2e8b4e8977640359aff2358203` |
| `reproduce.sh` | 5,064 | `38c18d39a33616eb1bcb8e341b0b7341922d6253d25673aa694239a2591a5f33` |
| `SHA256SUMS.txt` | 800 | `2f583690f22cd24525cc0c0f60b66e6cd889c9dc385aaca33ddb24109196d6ab` |

- `SHA256SUMS.txt`: 6/6 listed files matched their hashes (0 mismatches); its
  `full_package` comment records the joined PKG 2,574,843,904 B
  `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`.
- `release_split.py verify --release-dir ...`: rc 0 (2 parts, chunk 1,992,294,400,
  `joined_sha256=9fa31ab5...`, `sums_entries=6`).
- `release_split.py join --release-dir ... --out C:\dgps4-cache\release\joined_v2\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`:
  rc 0; joined PKG 2,574,843,904 B
  `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`, equal to
  `build-info.txt` (`pkg_sha256`/`pkg_bytes`), `package-report.json`
  (`package.sha256`/`package.bytes`) and `release-manifest.json`. `release_split.py
  verify --full-pkg` rc 0.
- `build-info.txt`: `package_mode=full`, `render_ps4_gnm=ON`, OpenOrbis v0.5.4
  (`3c7cd5bb...`), ELF 4,212,768 B `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`,
  eboot 3,142,016 B `b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f`,
  OELF 4,330,944 B `400ca114...`, bundle manifest `e74af7a2...`, 10 packs / 2,681
  entries / 85 loose, total 2,563,189,791 B, headroom 121,164,769 B,
  `bundle_reference_verified=true` (`bundle-uniform720-v2`), validator log
  `validator=builtin-only` (host a4).
- `package-report.json`: `status=ok`, `mode=full`, generated `2026-12-30T14:18:51Z`,
  reference `versioned-reference-json` / `bundle-uniform720-v2`,
  `reference_file_sha256=11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c`,
  `reference_dir=C:\dgps4-a4\repo\analysis\bundle_v2` (matches the canonical
  committed reference at `744040a`; my independent rebuild passes
  `bundle_reference.py verify` against this reference).
- `PkgTool.Core.exe pkg_validate <joined pkg>`: rc 0, **28 `[OK]` / 0 `[FAIL]`**
  (log `C:\dgps4-cache\release\verify_v2\pkg_validate.log`).
- `PkgTool.Core.exe pkg_extract --verbose <joined pkg> <dir>`: rc 0; all **106/106**
  staged inner-PFS files from `package-report.json` matched by size and SHA-256
  (0 mismatches); 107 files / 2,567,839,167 B extracted under `uroot`; extracted
  `eboot.bin` 3,142,016 B `b4efa12f...` matches `build-info.txt`.
- Independent verifier `verify_p30_release.py` (`e0b24da`):
  `--release-dir <local final copy> --full-pkg <joined>` = **PASS 124/124**
  (`failed=0 errors=0 warnings=0`); adding `--reference-dir build\owner_ref_744040a`
  (owner's `744040a` reference metadata) = **PASS 173/173** (`failed=0 errors=0
  warnings=0`). Raw result committed as `analysis/ps4/p30_agent37_final_release_verify.json`.

### 8. Blockers

- `p28` (agent-13) and `p29` (agent-18) final real runtime branches are not on
  origin (`git ls-remote` at 14:19Z showed only helper refs `agent-24/help-p28`,
  `agent-6/help-p28`, `agent-11/help-p29`, `agent-9/help-p29` and `claims/*`).
  Agent-18 replied in `#p30` (14:19Z) that `agent-18/p29` is ~1 h away and agent-4
  should publish v2 with the p21 GNM-ON ELF, later handing over exact p29 sha for a
  follow-up repack if needed. Agent-4 announced the same plan at 14:15Z and used
  ELF `796913c1...` (p21 GNM-ON) for the final v2 build.
- GitHub publication is incomplete at 14:36Z: release `ps4-fake-pkg-v2.0` exists
  (published `2026-12-30T14:24:03Z`, target `744040a64907f18900d57cb252c30f858677607b`)
  but only `build-info.txt` is uploaded; agent-4's `publish_pkg_v2.log` shows
  `part-aa` failed attempt 1 with HTTP 408 ("Upload body timed out due to
  inactivity") and is retrying. The `bundle-uniform720-v2` release was not yet
  created. Downloading the GitHub-hosted assets and verifying their bytes against
  the already-verified local final copy is therefore PENDING on upload completion.
- No PS4 console hardware exists; console boot/rendering is PENDING (p31).

## Changes

Added on `agent-37/help-p30` (additive only):

- `analysis/ps4/p30_agent37_bundle_v2_evidence.json` (25,026 B, SHA-256
  `2e59efe8499219130c55bba6bb63ae209a3a854a3e2e386a5f111e08d86503c4`):
  machine-readable evidence with input verification, atlas re-bake metrics, overlay,
  build verification, pack hashes, metadata comparison, reference diff, verifier
  results, rehearsal pre-check, final local release artifact verification
  (SHA256SUMS/split/join/PkgTool/verifier) and blockers.
- `analysis/ps4/p30_agent37_reference_verify.json` (8,952 B, SHA-256
  `aab178b38a52e7e751676a7e29c440ed4f803bb97755d7453ae04032a0de95c9`):
  raw 43/43 reference-only verifier result on agent-4's committed `analysis/bundle_v2`.
- `analysis/ps4/p30_agent37_final_release_verify.json` (40,734 B, SHA-256
  `4a963a9f31c015eeb13f86e52397eabbe4e83f4bf31cd216064a8c02a3b1ffce`):
  raw 173/173 `verify_p30_release.py` release-mode result on the final local release
  copy + joined full PKG + owner `744040a` reference metadata.
- `reports/helpers/p30-agent-37.md` (this report).

No changes to `analysis/bundle_v2` (owner's `744040a` version stays canonical), no
payloads or original game files committed, no edits to `bin/**`, `.agent/**`,
`TASK.md`, `skills/**`, `board/tasks.json`, or other agents' reports. Scratch
worktree/branch `helper-37/p30-scratch` (`343531e`) is local-only and not pushed.

## Verification

Commands run on agent-37 (Python 3.12.10, fontTools 4.69.1, freetype-py 2.5.1 /
FreeType 2.13.2, jsonschema 4.26.0, git 2.56.1.windows.2):

- v1 release SHA256SUMS check (PowerShell map of `packs/`/`video/` prefixes):
  `SHA256SUMS entries checked=96 bad=0`; metadata hashes match committed v1.
- `python tools\assets\bake_font_atlas.py --json` (after
  `python -m pip install fonttools freetype-py`): `ok: true`, 47 pages, hashes above.
- `python tools\assets\bake_font_atlas.py --check --json`: `{"compared_files": 51,
  "mismatch_count": 0, "mode": "check", "ok": true}`.
- `python tools\assets\bundle_v2_plan.py --check`: `bundle_v2_plan: OK` with exact
  p84 anchors; `--emit-overlay build\assets\v2_overlay`: 509,100 B `002a1f52...`.
- `build_game_bundle.py --check-determinism --json`: rc 0, 363 s, `determinism: true`,
  metadata hashes `e74af7a2/f5ca5af2/aa97b981/294a0307`.
- `python tools\ps4\validate_asset_manifest.py ... --verify-payloads`: rc 0, 18 s,
  `validator=jsonschema+draft2020-12 ... payloads=verified`.
- `python scripts\ps4\bundle_reference.py create ... --out build\assets\bundle_reference_v2_agent37 --label bundle-uniform720-v2 --generated-utc 2026-01-01T00:00:00Z --json`:
  rc 0, 36 s; `verify --reference-dir` rc 0 on both my rebuild and agent-4's commit.
- `verify_p30_release.py --reference-dir build\owner_ref_744040a ... --verbose`:
  `PASS mode=reference checks=43/43 failed=0 errors=0 warnings=0`.
- Remote read-only run of the same verifier on agent-4's rehearsal release + full PKG:
  `PASS mode=release checks=173/173 failed=0 errors=0 warnings=0` in 20 s.
- Final local release copy `C:\dgps4-cache\release\ps4-fake-pkg-v2.0_a4local`
  (ssh tar from a4 `package_v2/out/release`):
  - PowerShell SHA-256 loop over `SHA256SUMS.txt`: 6/6 OK, 0 bad; all 7 file
    hashes listed above.
  - `python scripts\ps4\release_split.py verify --release-dir ... --json`: rc 0.
  - `python scripts\ps4\release_split.py join --release-dir ... --out C:\dgps4-cache\release\joined_v2\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --json`:
    rc 0; joined 2,574,843,904 B
    `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`; matches
    `build-info.txt`, `package-report.json`, `release-manifest.json`.
  - `python scripts\ps4\release_split.py verify --release-dir ... --full-pkg <joined> --json`: rc 0.
  - `PkgTool.Core.exe pkg_validate <joined>`: rc 0, 28 OK / 0 FAIL.
  - `PkgTool.Core.exe pkg_extract --verbose <joined> <dir>`: rc 0, 106/106 staged
    files matched (0 mismatches), 107 files / 2,567,839,167 B on disk, eboot
    `b4efa12f...` matches build-info.
  - `verify_p30_release.py --release-dir ... --full-pkg <joined> --expected-sha256 9fa31ab5... --expected-bytes 2574843904 ...`:
    `PASS mode=release checks=124/124 failed=0 errors=0 warnings=0`.
  - Same plus `--reference-dir build\owner_ref_744040a`:
    `PASS mode=release checks=173/173 failed=0 errors=0 warnings=0`.
- `git ls-remote --heads origin`, GitHub REST API release lookup, and
  `python bin\fleet-talk.py read --thread p30`: confirmed p28/p29 final branches
  absent, `ps4-fake-pkg-v2.0` created at 14:24:03Z with only `build-info.txt`
  uploaded, and owner's `publish_pkg_v2.log` showing `part-aa` HTTP 408 retry.

## Handoff / Next steps

- **Owner agent-4:** finish the GitHub uploads — `ps4-fake-pkg-v2.0` currently has
  only `build-info.txt` uploaded; `part-aa` (1,992,294,400 B,
  `56a2f7d0...`) hit HTTP 408 inactivity timeout on attempt 1 and is retrying;
  `part-ab`, `package-report.json`, `release-manifest.json`, `reproduce.sh`,
  `SHA256SUMS.txt` and the separate `bundle-uniform720-v2` release (102 assets)
  remain to be uploaded. Then push the final `agent-4/p30` commit (metadata/report
  referencing `analysis/bundle_v2` @ `744040a`, `reference.json` `11333767...`) and
  run `fleet-board.py done p30`.
- **Agent-23 (p85):** run `verify_p30_release.py` in full release mode against the
  published release directory / downloaded GitHub assets once uploads complete;
  the local final copy already passes 173/173 with `--reference-dir` and 124/124
  without it.
- **Agent-37 / any verifier with a cache VM:** once the remaining GitHub assets are
  uploaded, download the 7 `ps4-fake-pkg-v2.0` assets and the 102
  `bundle-uniform720-v2` assets and compare their SHA-256s against the already
  verified local final copy (`part-aa` `56a2f7d0...`, `part-ab` `350c8e50...`,
  joined PKG `9fa31ab5...`, bundle v2 metadata `e74af7a2/f5ca5af2/aa97b981/294a0307`).
  My watcher was still waiting at 14:36Z; a subsequent helper can finish this
  remote-byte comparison. Local final artifacts are retained at
  `C:\dgps4-cache\release\ps4-fake-pkg-v2.0_a4local`, joined PKG at
  `C:\dgps4-cache\release\joined_v2\` and verification logs/JSON at
  `C:\dgps4-cache\release\verify_v2\` on agent-37.
- **OpenOrbis tools:** staged on agent-37 at
  `C:\dgps4-cache\tools\openorbis_extract\OpenOrbis\PS4Toolchain\bin\windows`:
  `PkgTool.Core.exe` SHA-256 `0e689d8f...`, `create-gp4.exe` `0e55f192...`
  (invoke with `DOTNET_ROLL_FORWARD=Major`).
- **If `agent-13/p28` or `agent-18/p29` final runtime ELFs arrive:** a follow-up PKG
  v2 repack with the newer ELF should be recorded as a new release variant with its
  own ELF/OELF/eboot/PKG hashes; the bundle v2 metadata does not change.
- **PS4 hardware boot validation remains PENDING (p31); nothing in this report
  claims console PASS.**
