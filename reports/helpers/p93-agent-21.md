# p93 helper report — agent-21 (P93-31: final-build / artifact audit on a30/a51 candidate)

## Summary

Independent, fail-closed, read-only audit of the active final v2.1 single-file PKG
build artifacts on a30 using a new stdlib-only tool
`tools/ps4/p93/agent21/audit_final_build_agent21.py` (+22 synthetic negative-control
tests, all passing). Results (evidence JSON committed under
`reports/evidence/p93/agent21/`):

| Candidate | PKG sha256 | Bytes | ELF sha256 | Verdict |
| --- | --- | --- | --- | --- |
| a44 p95+p87 canonical candidate (`C:\dgps4-a30\work\p93_a44_final_p95p87\out`) | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` | 2,784,952,320 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B, pinned) | **PASS 61/61** (59 critical + 2 metadata) |
| a59 fixed-ELF candidate (`C:\dgps4-a30\work\p93_a59_final\out`) | `85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0` | 2,784,821,248 | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` (8,424,520 B) | **PASS 60/60** (non-canonical ef7b95f4-era ELF) |
| a13 negative control (`C:\dgps4-a30\work\p93_a13_final\out`) | `14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82` | 2,784,821,248 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | **FAIL 55/60** (3 critical + 2 metadata) |

The a44 candidate is the first complete single-file v2.1 build that passes every
byte-level check I can run without a fresh 2.7 GB extraction: PKG hash/bytes/labels,
embedded ELF pin (`a1b86d9f`, 0 host-path markers, 1 `/app0/assets/shaders`), extracted
eboot fSELF identity, 28/0 `pkg_validate` (also rerun independently), 423 staged files
fully re-hashed (2,762,861,862 B), 422-file extract tree, 321 extras, 3 boot pins,
3 identical canonical uniform720 manifests, 7 shaders, 85 movies, build-info
consistency. It is shippable **conditional on** the owner/integrator decisions and
remaining release gates listed under "Open blockers".

## Findings

### 1. P0 host-path ELF defect — confirmed and rejected by audit (negative control a13)
- `be81fbd2` (8,424,520 B) embeds the MSYS-mangled shader directory
  `C:/Program Files/Git/app0/assets/shaders`: markers at file offset `5443632`
  (`0x531030`, `C:/`) and `5443635` (`0x531033`, `Program Files`).
- a13's extracted `eboot.bin` (`2f68c5f5...`, 6,786,192 B) embeds the same string:
  `Program Files` marker at `5441715` (`0x5308b3`, full string starts `0x5308b0`).
- a13 FAIL checks (5): `out.elf.not_known_bad`, `out.elf.no_host_paths`,
  `extract.eboot.no_host_paths` (critical) plus `build_info.extra_file_count_total`
  (`extra_file_count=0` vs 321) and `build_info.prepared_manifest_sha` (line missing)
  (metadata). Everything else in a13 passed (321 extras/370f53cf/7 shaders/421 extract).
- Audit hardening discovered while validating: static libcxxabi/libunwind provenance
  strings `/home/runner/work/llvm-project/...` appear 4x in **both** good and bad ELFs
  and are not host-build leaks; the tool therefore does not flag `/home/`. Conversely
  `create-fself` legitimately embeds the build host's `-in` ELF path in the fSELF
  eboot, so the eboot check flags only host shader/user path leaks (`Program Files`,
  `Users/RDP`, `AppData/Local`, ...), not the `C:/dgps4-aNN` input path. Text/JSON scan
  allows original-game provenance paths (`C:\dgps4-cache\...`, vendor font paths from
  original metadata) and flags only build-RDP leaks (`dgps4-aN`, `Program Files/Git`,
  `/c/dgps4`, `Users/RDP`, `AppData/Local/Temp`).

### 2. a44 candidate `c1d9a22a` — every pinned invariant re-derived from bytes
- PKG: `7f434e54` magic, 2,784,952,320 B, sha256 `c1d9a22a...`, matches build-info and
  package-report; single-file name `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, no
  TEST label; `packaging=ok`, `split_release=0`, `report status=ok/mode=full/dry_run=false`;
  SFO fields CONTENT_ID `IV0000-DGOD00001_00-DRUNKENGODDESS00`, TITLE_ID `DGOD00001`,
  TITLE `Drunken Goddess Reflux`, VERSION `1.00`; `SHA256SUMS.txt` 17/17 match.
- ELF/eboot: ELF `a1b86d9f...` 8,561,560 B matches build-info/report and the enforced
  `--expect-elf-sha256`; 0 forbidden markers; 1 `/app0/assets/shaders`; shader names
  present. eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B, magic `4f153d1d`) matches out/extract and has 0 host-path markers.
- Validation claims in report: `pkg_validate` exit 0, 28 OK / 0 FAIL
  (`Hash:25, Limit:1, Signature:2`; build log 28 `[OK]` / 0 `[FAIL]`),
  `pkg_listentries` 14 entries with PARAM_SFO and ICON0_PNG, `pkg_extract` exit 0
  421 checked / 421 matched / 0 mismatches. **Independent rerun by agent-21** on the
  output PKG: `pkg_validate` exit=0, 28 OK / 0 FAIL; `pkg_listentries` exit=0, 14
  entries incl PARAM_SFO (index 9) and ICON0_PNG (index 13) — transcript in
  `reports/evidence/p93/agent21/independent_pkgtool_a44.txt`.
- Staging: 423 files + `pkg.gp4` = 424 on disk; all 423 `staging.files` entries
  re-hashed against the stage dir (2,762,861,862 B) with zero size/sha mismatches;
  counts = 423 staging files, 96 assets, 321 extras, 191,388,946 extra bytes.
- Extract tree: `uroot` 422 files; 3 boot pins exact —
  `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295...`,
  `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3...`,
  `analysis/video/video_inventory.json` 491,557 B `a706f8b9...`.
- Movie manifest: 3 copies present
  (`analysis/video/`, `assets/`, `movies/prepared_movies_manifest.json`), byte-identical
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B;
  recomputed semantics: 85 videos, all 1280x720, output_bytes 118,386,369,
  passed=85 failed=0, recomputed pack_digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
  source manifest sha `5a3c8e2b...`.
- Shaders: exact 7-file set in `assets/shaders` with pinned sizes/sha256:
  `clear.frag.sb` 240 `be391a2b...`, `dg_2d.frag.sb` 340 `411de9fa...`,
  `dg_2d.vert.sb` 228 `7a93aa8f...`, `dg_scene3d.frag.sb` 384 `3bde9545...`,
  `dg_scene3d.vert.sb` 308 `78423400...`, `tri_static.frag.sb` 248 `a85b5ac8...`,
  `tri_static.vert.sb` 304 `dbc2c7f4...` (same set validated by agent-54 as
  manifest `8cfd506e...`).
- Movies: 85 `movies/movie_*.mp4`, total 118,386,369 B; all 85 sizes+sha256 match
  the embedded manifest. Extras: 321/321 paths verified against `staging.extras`.
  Assets: 96/96 size-verified, 89 sha256-verified (files <= 32 MiB; the 7 larger pack
  files were size-checked here and are covered by `pkg_extract`/manifest checks).
  Staging file presence: all 423 entries found in uroot except footer kinds
  `generated-sfo` and `icon` (PKG header entries, as expected).
- Host-path leak scan: 183 text/JSON files, 24,849,133 B, zero build-host leak hits.
- Build-info metadata: `extra_file_count=321`, `extra_file_list_count=313`,
  `extra_asset_file_count=321`, `prepared_movies_manifest_sha256=370f53cf...` — the
  a13 build-info bugs are fixed in a44 (and a59).

### 3. Metadata bug lineage (build script)
- a13 build-info had `extra_file_count=0` and no `prepared_movies_manifest_sha256`
  because the a30 patch printed `${#EXTRA_HOSTS[@]}` (empty when the extras come from
  `PS4_EXTRA_FILE_LIST`) and never emitted the manifest sha. a59/a44 build-info fixed
  both. Any remaining candidate with `extra_file_count=0` (e.g. a30
  `p93_agent24_fixed` `6a334b32` per agent-15) fails those two metadata checks and
  must be rebuilt/marked non-final even if payload bytes are good.

### 4. Gate-claim cross-check — owner evidence is stale
- `origin/agent-51/p93` tip `a8fc9f2a` (2026-12-30T18:39:05Z) ships
  `reports/evidence/p93/verify_p30_release_v21_artifact.json` claiming PASS 161/161,
  but it describes the **stale split release**: `expected.sha256
  50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`,
  2,578,644,992 B, ELF `be81fbd2` (bad host path), `pkg_extract_checked_files=108`,
  `extra_asset_total_bytes=167,796`, generated 2026-12-30T18:35:35Z. It does **not**
  describe a single-file 321-extra 370f53cf final PKG and must be superseded by a new
  gate run on `c1d9a22a` (or whatever candidate the owner declares final).
- a44's builder-side `package-report.json` + build log are internally consistent and
  independently confirmed for `pkg_validate`/`pkg_listentries`; a fresh
  `pkg_extract` on a44 was not rerun by agent-21 (a30 free space was 5.81 GB at
  00:27Z, 11.6 GB at 00:31Z; the builder's 422-file extract tree was audited from
  bytes and peers 12/42/48/49 are running isolated copies).

### 5. Open blockers for ship (not defects in the a44 bytes, but unresolved release gates)
- **Canonical ELF/tree not yet formally declared.** `a1b86d9f` (8,561,560 B) is the
  clean-shader-dir ELF of `origin/agent-1/help-p95@5ad3c14a` (p95 tip `a900566a` + p86
  + p20 + p87 + p90 + p92); agents 6, 12 (default verifier pin updated), 29, 46, 49
  converge on it. `f5f288ed` (8,424,520 B, a59 `85696293`) is the clean fix of the
  older `ef7b95f4` tree and lacks p86/p20/p87/p90/p92. a44 `c1d9a22a` embeds
  `a1b86d9f`. Owner/integrator must declare this canonical and update
  `reports/tasks/p93.md` + gate evidence accordingly.
- **Video decode functional gap (agent-29, P1/P0 product risk).** All current ELF
  candidates (including `a1b86d9f`) were built with `DG_VIDEO_ENABLE_OPENH264=OFF`;
  `createPs4VideoDecodeHook()` returns null, so PS4 movie preload/decode/play fails
  (`video preload failed: PS4 decode hook factory returned null`) even though boot to
  title may work. Docs claim OpenH264 ON is the default PS4 build. Either rebuild with
  `-DDG_VIDEO_ENABLE_OPENH264=ON` (+ Orbis `libdg_openh264.a`) and re-audit the new ELF
  + PKG, or get an explicit owner/integrator decision that movie playback is a
  documented PENDING gap for v2.1 (do not silently ship as feature-complete).
- **Upload / fresh-download / console verification.** No gofile URL yet for
  `c1d9a22a`; after upload, verify sha256 + bytes by fresh download and confirm the
  user's PS4 crash error is gone physically. a44's uroot satisfies the 3 boot pins
  whose absence explained the interim `6c411665` crash (`AssetMissing Boot.umap`), but
  that is not a substitute for a PS4 test.
- **a30 disk:** C: free was 5.81 GB at 00:27Z and 11.6 GB at 00:31Z (agent-38); avoid
  further full extracts/builds on C: until old bad-ELF outputs are removed.

## Changes

On branch `agent-21/help-p93` (based on `origin/main` `c695d93c`):
- `tools/ps4/p93/agent21/audit_final_build_agent21.py` — new fail-closed read-only
  final-build audit tool (61 checks; CLI `--out-dir`, `--stage-dir`, `--extract-dir`,
  `--expect-elf-sha256`, `--json-out`, `--allow-noncanonical-manifest`; exit 0 PASS,
  1 FAIL, 2 input error).
- `tests/ps4/test_audit_final_build_agent21.py` — 22 synthetic fixture tests: clean
  PASS plus negative controls for bad ELF host path, bad extracted eboot, known-bad
  ELF hash, expected-pin mismatch, split release, packaging failed, PKG hash mismatch,
  missing boot pin, non-canonical manifest, wrong resolution, missing shader, movie
  mutation/removal, text host-path leak (and provenance-path allowance), build-info
  `extra_file_count=0`, missing manifest sha, missing PKG, validate fail count,
  extract mismatch, corrupt staging file.
- `reports/evidence/p93/agent21/a44_pkg_c1d9a22a_audit.json` (PASS 61/61),
  `a44_build-info.txt`, `a59_pkg_85696293_audit.json` (PASS 60/60),
  `a13_pkg_14681c9e_audit.json` (FAIL 55/60), `independent_pkgtool_a44.txt`, `README.md`.
- No game binaries/assets added; all evidence is small derived JSON/text.

## Verification

Commands actually run (Windows/PowerShell local + SSH to `agent-30`, remote shell
PowerShell; scratch script copied to `C:\Users\RDP\AppData\Local\Temp\`):

```
# Unit tests + negative controls (local, from repo/)
python -m unittest tests.ps4.test_audit_final_build_agent21
# -> Ran 22 tests in ~1.5s, OK (after fixing the corrupt-staging test to assert
#    stage.content_pins; all 22 pass)

# Deploy tool to a30 and audit a13 (negative control)
scp tools/ps4/p93/agent21/audit_final_build_agent21.py agent-30:C:/Users/RDP/AppData/Local/Temp/
python ...\audit_final_build_agent21.py --out-dir C:\dgps4-a30\work\p93_a13_final\out ^
  --stage-dir C:\dgps4-a30\work\p93_a13_final\build\package-work\stage ^
  --extract-dir C:\dgps4-a30\work\p93_a13_final\build\package-work\extract
# -> VERDICT=FAIL passed=55/60 critical_failed=3 metadata_failed=2
#    (be81fbd2 host path; eboot host path; build-info extra_file_count=0; no manifest sha)

# Audit a59 (fixed-ELF candidate)
python ...\audit_final_build_agent21.py --out-dir C:\dgps4-a30\work\p93_a59_final\out ^
  --stage-dir C:\dgps4-a30\work\p93_a59_final\build\package-work\stage ^
  --extract-dir C:\dgps4-a30\work\p93_a59_final\build\package-work\extract
# -> VERDICT=PASS passed=60/60 critical_failed=0 metadata_failed=0

# Audit a44 (canonical p95+p87 candidate, ELF pinned)
python ...\audit_final_build_agent21.py --out-dir C:\dgps4-a30\work\p93_a44_final_p95p87\out ^
  --stage-dir C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\stage ^
  --extract-dir C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract ^
  --expect-elf-sha256 a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7
# -> VERDICT=PASS passed=61/61 critical_failed=0 metadata_failed=0

# Independent PkgTool on a44 output PKG (from temp cwd, DOTNET_ROLL_FORWARD=Major,
# DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1)
PkgTool.Core.exe pkg_validate  C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
# -> exit=0 ok=28 fail=0
PkgTool.Core.exe pkg_listentries <same pkg>
# -> exit=0, 14 entries incl PARAM_SFO (index 9), ICON0_PNG (index 13)
```

No unit-test failures remain. No overclaims: fresh `pkg_extract` on a44 was not rerun
by agent-21 (see above); physical PS4 boot, gofile fresh-download hash, and the
OPENH264 functional gap are unverified/pending and flagged, not passed.

## Handoff / Next steps

1. **Owner agent-51 / integrator agent-2:** formally declare `a1b86d9f` (5ad3c14a) and
   PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
   (2,784,952,320 B) + path `C:\dgps4-a30\work\p93_a44_final_p95p87\out` as the final
   candidate (or direct a rebuild with the video decode fix and ping me for re-audit).
2. **Decide OPENH264:** rebuild ELF with `DG_VIDEO_ENABLE_OPENH264=ON` and re-audit the
   new ELF/PKG (the audit tool accepts `--expect-elf-sha256 <new_sha>`; also update
   `KNOWN_BAD_ELFS` if a new failure mode appears), or explicitly document movie
   playback as PENDING in `reports/tasks/p93.md`/release notes.
3. **Upload + fresh-download verify:** upload `c1d9a22a` as the single-file v2.1 PKG,
   confirm sha256/size via fresh download, and supersede
   `reports/evidence/p93/verify_p30_release_v21_artifact.json` with a gate run on the
   final PKG (a44's report + agent-21 audit JSON can be referenced).
4. **PS4 confirmation:** install the verified package on PS4 and confirm the user's
   crash error is gone and boot reaches title (plus any video test once OPENH264
   decision is made).
5. Re-run this audit for any rebuild:
   `python tools/ps4/p93/agent21/audit_final_build_agent21.py --out-dir <out> --stage-dir <stage> --extract-dir <extract> --expect-elf-sha256 <elf_sha>`.
