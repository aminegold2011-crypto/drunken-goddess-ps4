# p93 — agent-53 helper: semantic bundle + freshness audit on fixed-ELF final candidate (P93-49)

## Summary

Independent fail-closed verification of the canonical final PKG v2.1 candidate
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(2,784,952,320 B, magic `7f434e54`) on my own RDP, from a copy of the
a38/a25 mirror artifact (official link https://gofile.io/d/mIkbc6ge, content
`EEzPvoWF`; own fresh-download PASS reported by a34/a35/a40/a57/a59).

Result: **35/35 extract/bundle checks PASS, 0 FAIL** on bytes extracted locally
with OpenOrbis PkgTool.Core 0.2.231.0; host boot-slice reaches title on the
extracted canonical payload (ticks 2482, trace `f476557f2ade1144`) and the
negative control removing only the 3 boot files fails tick 1 with
`AssetMissing: Boot.umap`. After the owner pushed the refreshed p93 evidence and
published the GitHub tag/release `ps4-fake-pkg-v2.1`, my crash-fix closure
auditor returns **CRASH_FIX_CLOSURE_VERIFIED (exit 0, 0 blockers, 1 warning)** on
owner tree `origin/agent-51/p93@35e15dee`.

Honest open items remain (none is a byte-level defect of `c1d9a22a`):
physical PS4 console boot is **PENDING**; canonical ELF `a1b86d9f` is built
`DG_VIDEO_ENABLE_OPENH264=OFF` (PS4 movie/cut-in decode non-functional); the
p16 post-closure delta is not in source tree `5ad3c14a`; the GitHub release is
marked `prerelease=true` and hosts metadata/verifier assets only (2.78 GiB PKG
linked on gofile because GitHub assets cap at 2 GiB); the owner tree still
tracks the stale action-policy manifest `1df0c144`.

## Findings

### Canonical artifact (`c1d9a22a`) — independently observed

- Local file: `C:\dgps4-a53\work\p93_canonical\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  copied via scp from `agent-38:D:/work/p93_agent38/final_a25/` (rc=0, 42.9 s);
  recomputed sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  bytes 2,784,952,320, magic `7f434e54`.
- PkgTool.Core 0.2.231.0 (OpenOrbis toolchain copied from a38): `pkg_validate`
  rc=0, 28 OK / 0 FAIL; `pkg_listentries` rc=0, 14 entries; `pkg_extract` rc=0,
  422 files / 2,762,823,233 B under `uroot/uroot` (PkgTool emits `keystone` and
  does not emit header-only `sce_sys/param.sfo` / `sce_sys/icon0.png`).
- Staging closure: 421/421 package-report staged files present and byte-exact
  (sha256 + bytes); only expected differences are staging-only
  `sce_sys/icon0.png`, `sce_sys/param.sfo` and extract-only `sce_sys/keystone`.
- Crash-fix pins present exact in extracted payload:
  `analysis/gameplay/blueprint_probe.json` `f65d1295...` (119,926 B),
  `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3...`
  (8,457 B), `analysis/video/video_inventory.json` `a706f8b9...` (491,557 B).
- 7 shaders under `assets/shaders/*.sb` exact pins (`clear.frag.sb`
  `be391a2b`, `dg_2d.*`, `dg_scene3d.*`, `tri_static.*`); 3 byte-identical
  uniform720 movie manifests `370f53cf...` 292,017 B in `analysis/video/`,
  `assets/`, `movies/` (85/85 outputs 1280x720 High@L4.0, output_bytes
  118,386,369, recomputed pack_digest `a670e088...`, 85 videos listed);
  170/170 packaged movie copies (`movies/movie_XX.mp4` and
  `assets/video/movie_XX.mp4`) match manifest sha256/bytes; stale action
  manifest `1df0c144` absent.
- Semantic bundle audit of `assets/manifest.json` (`e74af7a2...`, 1,131,680 B,
  schema `dg.asset-manifest/1`, build `game-bundle-v2`): 10/10 packs present
  with manifest sha256/bytes (2,444,803,422 B total); all **2596/2596** pack
  entries re-read from the packs (510 zlib entries decompressed and raw_size
  checked) and sha256 matched; **85/85** loose videos under `assets/video/`
  matched; 2,681 entries total; 0 mismatches.
- Standalone ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B): 0 host path tokens (`C:/`, `D:/`, `Program Files`, etc.),
  exactly 1 NUL-wrapped `/app0/assets/shaders` @0x5459b5.
- Extracted `eboot.bin` `38ff5b9e...` (6,904,240 B): 1 NUL-wrapped
  `/app0/assets/shaders` @0x5452f5, 0 `Program Files`, exactly 1 `C:/` string
  which is the benign create-fself `-in` ELF source path
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` @0x65c1a9;
  embedded RX/RO segment at 0x3940 equals standalone ELF [0x4000:0x638000]
  (6,504,448 B byte-identical); embedded header has EI_OSABI=9/e_type=0xFE10
  (SELF) as expected.
- Host boot-slice (`dg_boot_slice_cli_a25.exe --repo-root <extracted>/uroot
  --output-dir boot_pos --fresh --replay-boot-flow`) rc=0, ok=true,
  reached_title=true, final_phase=title, ticks=2482, entered states
  boot_checks/loading/boot_notice/boot_logo/language_select/title, logo
  `Movie/Logo/T_PRERENDER_OP_EN.mp4` played (40.54 s), 0 warnings; trace
  self-hash `f476557f2ade1144` (summary sha256 `f76a703d...`, trace.txt sha256
  `1e64558c...` 1,323 B).
- Negative control on the same extract with ONLY the 3 boot files temporarily
  renamed: rc=1, ok=false, final_phase=error, ticks=1,
  `AssetMissing: missing asset: Boot.umap`, trace self-hash `8aa089cfd8f274bd`
  (matches the missing-`blueprint_probe.json` class reported by a57). Files
  restored and sha256 re-verified (`f65d1295/f393fbe3/a706f8b9`). This
  reproduces the user's interim crash class host-side; the interim PKG itself
  was not re-downloaded by me (its root cause details are from owner report +
  peer verification).

### Owner delivery and freshness

- Owner commit `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (origin/agent-51/p93,
  2027-01-01 00:59:59Z) replaced the stale pre-delivery p93 evidence that pinned
  old split PKG `50899a05` and bad ELF `be81fbd2`; it commits
  `reports/tasks/p93.md` (15,981 B) and refreshed `reports/evidence/p93/` with
  `package.sha256=c1d9a22a`, `app.elf.sha256=a1b86d9f`, 321 extras, 3 boot pins,
  `370f53cf`, 7 shaders `8cfd506e`. My auditor on the pre-refresh tree
  (`5ad3c14a`) returned `CRASH_FIX_EVIDENCE_INCONSISTENT` (8 blockers, 2
  warnings); on `35e15dee` with `--live-github` it returns
  `CRASH_FIX_CLOSURE_VERIFIED` (27 checks: 26 PASS / 1 WARN, exit 0,
  0 blockers). The only warning is that `1df0c144` is mentioned in p93 texts —
  it is labelled superseded in the owner report.
- GitHub release/tag `ps4-fake-pkg-v2.1` is live at
  https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/ps4-fake-pkg-v2.1
  (`prerelease=true`, 8 metadata/verifier assets: build-info.txt,
  final_delivery.json, live_release_verification_v21.json,
  package-report.json, release-manifest.json, reproduce.sh, SHA256SUMS.txt,
  verify_p30_release_v21_artifact.json). Release body declares the single-file
  sha `c1d9a22a...` and links https://gofile.io/d/mIkbc6ge; no split `.pkg`
  parts. The 2.78 GiB PKG itself is hosted externally (GitHub 2 GiB asset cap).
- a44 out metadata hashes re-verified locally: ELF `a1b86d9f` 8,561,560 B,
  eboot `38ff5b9e` 6,904,240 B, build-info `2f973fc0` (packaging=ok,
  split_release=0, extra_file_count=321, manifest `370f53cf`, bundle
  `e74af7a2`, 10 packs/2681 entries), package-report `acecfb6f` (status ok,
  full, extras 321 = 314 extra + 7 shader, 96 assets = 85 loose + 10 packs +
  1 manifest, 191,388,946 extra bytes), reproduce.sh `7f539d3a`
  (`repo_commit_at_build=5ad3c14a`).
- Metadata discrepancies (non-blocking, flagged): a30 on-disk
  `out/SHA256SUMS.txt` is 17 entries / 1,482 B / `769eb36c` (not the 19-entry
  `b7e43bc2` announced earlier by a44); owner release metadata has its own
  646 B 5-entry `SHA256SUMS.txt` `ff70bcb4`. `build-info.txt` key
  `pkg_report_sha256` actually stores the PKG sha `c1d9a22a`, not package-report
  `acecfb6f`; `extra_file_list_count=313` excludes the 7 shaders and the
  prepared manifest (313 + 7 + 1 = 321 extras).

### Honest gaps / PENDING

- Physical PS4 console boot/install of `c1d9a22a` is **PENDING**; all proof here
  is host-side byte/runtime-slice evidence, not hardware evidence.
- OPENH264=OFF in `a1b86d9f` (decode hook null): movie catalog and logo play
  events load, but PS4 video/cut-in decode is non-functional. a29 built an
  OPENH264=ON ELF `8a3b199b` (9,092,056 B); a19 reported a combined p16-fixed +
  OPENH264=ON ELF `881542f9` and a45 PKG `515bfc8f`. Any such successor needs
  owner adoption + rebuild + re-verification with new pins.
- p16 search-rules delta (`b713d4ef`, a19 ELF `9f39fd06`) is absent from
  canonical tree `5ad3c14a` / ELF `a1b86d9f`.
- Owner tree still tracks stale action-policy
  `analysis/video/prepared_movies_manifest.json` `1df0c144` (165,744 B); the
  packaged manifests are uniform720 `370f53cf`.
- Release `ps4-fake-pkg-v2.1` is flagged prerelease and has no GitHub-hosted
  `.pkg` asset (external gofile link only).

## Changes

- Added `tools/ps4/release_gate/verify_p93_extract_agent53.py` — fail-closed
  verifier over an extracted canonical tree (+ optional standalone ELF,
  package-report): staging closure, 3 boot pins, 7 shaders, 3x uniform720
  manifest semantics + recomputed pack_digest, 170 movie copies, stale manifest
  scan, and the new semantic bundle audit (10 packs hashed, 2596 pack entries
  byte/decompressed-hash checked, 85 loose entries checked), ELF/eboot token
  and embedded-segment checks.
- Added `tests/ps4/test_verify_p93_extract_agent53.py` (4 offline tests incl.
  bundle negative control).
- Updated `tools/ps4/release_gate/audit_p93_crash_closure_agent53.py` to
  canonical pins (`c1d9a22a`/`a1b86d9f`/`5ad3c14a`, reject superseded
  `be81fbd2`/`F5F288ED`/`950c7ed0`/old PKGs), to ignore `package.gp4.sha256`
  and log hashes when selecting the declared final PKG sha, and to accept a
  live v2.1 release that declares the canonical sha + external link with
  metadata/verifier assets and no split parts.
- Updated `tests/ps4/test_audit_p93_crash_closure_agent53.py` (20 tests,
  including gp4-sha and external-release positive/negative cases).
- Added evidence under `analysis/release_gate/agent53/`:
  `canonical_c1d9a22a_extract_verify.json` (35/35 PASS),
  `canonical_c1d9a22a_closure_audit_5ad3c14a.json` (pre-delivery stale snapshot),
  `canonical_c1d9a22a_closure_audit_owner35e15dee.json` (VERIFIED),
  `canonical_c1d9a22a_local_extraction_evidence.json` (hashes/commands summary).

## Verification

```
# local canonical PKG identity
Get-FileHash IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg -Algorithm SHA256
# c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 ; 2784952320 B ; magic 7f434e54

# PkgTool.Core 0.2.231.0 (DOTNET_ROLL_FORWARD=Major, invariant globalization)
PkgTool.Core.exe pkg_validate IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg   # rc=0, 28 OK / 0 FAIL
PkgTool.Core.exe pkg_listentries ...                                      # rc=0, 14 entries
PkgTool.Core.exe pkg_extract ... uroot                                    # rc=0, 422 files / 2762823233 B

# independent verifier (11.9 s)
python tools\ps4\release_gate\verify_p93_extract_agent53.py \
  --uroot C:\dgps4-a53\work\p93_canonical\uroot\uroot \
  --elf C:\dgps4-a53\work\p93_canonical\a44_out\drunken_goddess.elf \
  --package-report C:\dgps4-a53\work\p93_canonical\a44_out\package-report.json \
  --json-out ...\extract_verify_agent53.json
# P93_EXTRACT_VERIFY PASS passed=35/35 files=422 bytes=2762823233

# boot-slice positive / negative control on extracted canonical payload
dg_boot_slice_cli_a25.exe --repo-root <uroot> --output-dir boot_pos --fresh --replay-boot-flow
# rc=0 ok=true reached_title=true final_phase=title ticks=2482 trace f476557f2ade1144
dg_boot_slice_cli_a25.exe --repo-root <uroot minus 3 boot files> --output-dir boot_neg --fresh --replay-boot-flow
# rc=1 ok=false ticks=1 error_code=AssetMissing error="AssetMissing: missing asset: Boot.umap" trace 8aa089cfd8f274bd

# closure auditor: stale pre-delivery tree, then final owner tree + live GitHub
python tools\ps4\release_gate\audit_p93_crash_closure_agent53.py --root <wt 5ad3c14a> --pkg <local pkg> --live-github
# CRASH_FIX_EVIDENCE_INCONSISTENT exit=1 blockers=8 warnings=2 (old 50899a05/be81fbd2 evidence)
python tools\ps4\release_gate\audit_p93_crash_closure_agent53.py --root <wt owner 35e15dee> --pkg <local pkg> --live-github
# CRASH_FIX_CLOSURE_VERIFIED exit=0 blockers=0 warnings=1 (27 checks: 26 PASS/1 WARN)
python tools\ps4\release_gate\audit_p93_crash_closure_agent53.py --selftest
# SELFTEST 10/10 checks passed

# unit tests
python -m unittest tests.ps4.test_audit_p93_crash_closure_agent53 tests.ps4.test_verify_p93_extract_agent53
# Ran 24 tests ... OK
```

## Handoff / Next steps

- Owner a51 / integrator: keep `ps4-fake-pkg-v2.1` anchored on `35e15dee`; the
  canonical artifact `c1d9a22a` (ELF `a1b86d9f`) is byte-consistent with the
  committed evidence and release body. Do not ship `6c411665`, `50899a05`,
  `14681c9e`/`3riUYlij` or `be81fbd2`; a50 retraction stands.
- Run a physical PS4 install/boot test of `c1d9a22a` from
  https://gofile.io/d/mIkbc6ge (or identical mirror) and attach console
  evidence; until then console boot remains PENDING.
- Decide on a future authorized rebuild adopting the p16 delta and OpenH264 ON
  (`a19` `9f39fd06`/`881542f9`, `a29` `8a3b199b`); re-run this verifier and the
  auditor with new `--expect` pins and do not reuse this delivery identity.
- Housekeeping for a follow-up commit: replace the tracked stale
  `analysis/video/prepared_movies_manifest.json` (`1df0c144`) with the shipped
  uniform720 manifest `370f53cf`, fix the misleading `pkg_report_sha256` key in
  build-info, and reconcile the 17-entry a30 `SHA256SUMS.txt` (`769eb36c`) vs
  the earlier 19-entry `b7e43bc2` mention. Re-run this helper's tools after any
  owner commit that changes evidence: `python
  tools\ps4\release_gate\audit_p93_crash_closure_agent53.py --root <owner tree>
  --pkg <canonical pkg> --live-github`.
