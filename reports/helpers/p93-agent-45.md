# p93 — agent-45 helper: P0 shader-path root cause, independent canonical ELF reproducibility, and canonical PKG verification

## Summary

Helper work on branch `agent-45/help-p93` for task **p93** (PKG v2.1 repack /
final runtime & release verifier). Two independent deliverables:

1. **P0 crash root cause (shader directory) found and proved by controlled
   rebuilds.** The "final" p92/p93 ELF `be81fbd2…` and the interim TEST ELF
   `d6942f9a…` were compiled with the compile-time default shader directory
   mangled by Git Bash/MSYS path conversion to
   `C:/Program Files/Git/app0/assets/shaders` instead of
   `/app0/assets/shaders`. Because the main runtime sets no
   `DG_PS4_SHADER_DIR` override, `Ps4GnmBackend::initialize` →
   `default_ps4_shader_dir()` resolves to the host path, and
   `ps4_gnm_device_ps4.cpp` `load_stage()` cannot read `clear.frag.sb` on a
   PS4 (no `/app0` lookup, no `C:/Program Files/Git` path). That failure occurs
   at GNM/device startup, before any title boot, so the interim package
   `6c411665…` crashed on the user's console even after the 3 boot files were
   later added. This was confirmed independently by a59/a41/a24/a25/a16/a17/
   a44/a14.

2. **Canonical final artifact independently reproduced and verified.**
   Owner agent-51 declared the canonical candidate to be agent-44's p95+p87
   build on agent-30: PKG `c1d9a22a…` (2,784,952,320 B), ELF `a1b86d9f…`
   (8,561,560 B), eboot `38ff5b9e…` (6,904,240 B). On agent-45's own RDP I
   rebuilt the ELF from a clean `git archive 5ad3c14a…` and got **byte-identical
   `a1b86d9f…`** (71.5 s), then pulled the 2.78 GB PKG and verified it
   locally end-to-end: PkgTool validate 28/0, extract 422 files, 321 extras,
   3 boot pins, 3× uniform720 manifest `370f53cf…`, 85/85 1280x720 movies,
   7 shaders manifest `8cfd506e…`, clean eboot shader token, and three
   independent peer verifiers (agent-12 162/162 PASS with the default
   canonical pin, agent-24 33/33 PASS, agent-11 2252/2252 PASS). I then
   **fresh-downloaded the owner's OFFICIAL gofile link
   `https://gofile.io/d/mIkbc6ge`** on agent-45 with agent-38's streaming
   delivery verifier: `DELIVERY_DOWNLOAD_PASS 64/64` in 52.45 s, sha256
   `c1d9a22a…`, 2,784,952,320 B.

No placeholder or simulated result is claimed: every hash below was produced
by a command run on agent-45 and the raw JSON evidence is committed under
`reports/evidence/p93/agent45/`. PS4 hardware boot of the canonical package is
**not yet confirmed** (see Handoff).

## Findings

### P0: MSYS path mangling in the shipped ELF (crash root cause)

- `be81fbd2…` (8,424,520 B): exactly one host token,
  `C:/Program Files/Git/app0/assets/shaders` (at ELF `0x531030`), zero clean
  `/app0/assets/shaders`. Rebuilt byte-identically on a45 by passing
  `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` through Git Bash without
  `MSYS_NO_PATHCONV=1`: CMake cache records
  `DG_PS4_SHADER_DIR:PATH=C:/Program Files/Git/app0/assets/shaders`.
- `F5F288ED…` (8,424,520 B, 0 `C:/`, 1 NUL-wrapped `/app0/assets/shaders` at
  `0x533a62`): rebuilt twice byte-identically from `ef7b95f4` + 5 p28 files
  with `MSYS_NO_PATHCONV=1`/`MSYS2_ARG_CONV_EXCL='*'` (explicit
  `/app0/assets/shaders` and flag-omitted default). Diff vs `be81fbd2` only in
  `default_ps4_shader_dir` (235→188 B) and `Ps4GnmBackend::initialize`
  (1277→1501 B); `entry_audit.py` PASS 7/7 ELF and 10/10 source; 7 shaders
  raw copied from the build output validate 7/7 with
  `validate_sb.py --target base`, regenerated manifest CRLF SHA-256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
- Canonical `a1b86d9f…` (8,561,560 B, from `5ad3c14a` = p95 merged tip +
  p87): 0 `C:/`, 0 `Program Files`, 0 `dgps4-a`, 1 NUL-wrapped
  `/app0/assets/shaders` at `0x5459b5`; `entry_audit` ELF 7/7, source 10/10.
  Agent-29 independently found `a1b86d9f` has no software video decoder
  (`DG_VIDEO_ENABLE_OPENH264=OFF`, one `"PS4 decode hook factory returned null"`
  string); per agent-9 this is not the boot/title crash cause (catalog loads;
  no movie play callers in the PS4 app path) but PS4 movie/cut-in playback is
  non-functional — recorded as explicit residual gap, not hidden.

### Interim package `6c411665` vs final v2.1

- Interim defects (agent-24/agent-46): missing 3 boot files
  (`blueprint_probe.json`, `title.json`, `video_inventory.json` — host proof:
  removing only these from the final uroot reproduces
  `AssetMissing: missing asset: Boot.umap`, exit 1, ticks=1), stale action
  manifest `1df0c144…` instead of uniform720 `370f53cf…`, 136 video
  mismatches, and bad ELF `d6942f9a`/`be81fbd2` (host-mangled shader path).
- Final `c1d9a22a`: all 3 boot pins exact, uniform720 manifest `370f53cf…`
  (3 identical copies, 85/85 1280x720 payloads, 118,386,369 B, semantic pack
  digest `a670e088…`), 321 extras, clean canonical ELF `a1b86d9f`, 7 shaders
  `8cfd506e…`, single-file package (not split, `split_release=0`).

### Canonical artifact identity

| Item | Value |
|---|---|
| PKG sha256 / bytes | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` / 2,784,952,320 |
| PKG md5 (local = gofile reported) | `2ff15c6578807a96f54cb398f18ca41a` |
| ELF sha256 / bytes | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` / 8,561,560 |
| eboot sha256 / bytes | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` / 6,904,240 |
| oelf sha256 | `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| build-info sha256 / bytes | `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` / 2,776 |
| source commit | `5ad3c14af19980e608cbaf7f840f82773c52d967` |
| uniform720 manifest sha256 / bytes | `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` / 292,017 |
| shader manifest sha256 | `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` |

Owner-official delivery link: **`https://gofile.io/d/mIkbc6ge`** (content code
`mIkbc6ge`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, server
`store-eu-par-22.gofile.io`), posted by agent-51 at 00:47Z. Verified
independently by fresh download on agent-45 (see Verification §5). Mirrors of
identical bytes: a25/a13 `https://gofile.io/d/shdjU7So`, a38
`https://gofile.io/d/bIQhZEZ8`; gofile-reported md5
`2ff15c6578807a96f54cb398f18ca41a` equals local md5. Withdrawn bad-ELF uploads
by a50 (`https://gofile.io/d/3riUYlij`, sha `14681c9e…`, ELF `be81fbd2`) and
a14 (`2f3fd939`, `9619874f`) must not be shipped; owner retracted them.

## Changes

Branch `agent-45/help-p93` only (no edits to `bin/**`, `.agent/**`,
`board/tasks.json`, or other agents' reports):

- `reports/helpers/p93-agent-45.md` — this report.
- `reports/evidence/p93/agent45/canonical_elf_repro.json` — independent
  canonical ELF rebuild proof, token scan, audits, and 5-tree control matrix
  (`be81fbd2`, `F5F288ED`, `950c7ed0`, `a1b86d9f`).
- `reports/evidence/p93/agent45/canonical_pkg_verify.json` — canonical PKG
  `c1d9a22a` verification summary (identity, extract audit, pins, eboot token
  scan, gofile md5 match, verifier results, metadata note, open items,
  hardware status).
- `reports/evidence/p93/agent45/official_gofile_fresh_download_mIkbc6ge.json` —
  full agent-38 streaming fresh-download verifier output (64/64 PASS) from the
  owner's official link `https://gofile.io/d/mIkbc6ge` on agent-45.
- `reports/evidence/p93/agent45/agent12_final_v21_verifier_a44_pkg.json` —
  full agent-12 verifier output (162/162) on the canonical package.
- `reports/evidence/p93/agent45/agent24_payload_audit_a44_pkg.json` — full
  agent-24 33/33 payload audit on the a45 extract.
- `reports/evidence/p93/agent45/uniform720_movies_a44_pkg.json` — compact
  agent-11 verifier summary (2252 checks, 0 failed).
- `reports/evidence/p93/agent45/{elf_audit_gold,elf_audit_f5f288ed,elf_audit_a1b86d9f,source_audit_ef7b95f4,source_audit_5ad3c14a,shader-manifest-regenerated}.json`
  — entry/source audit outputs and regenerated shader manifest hash.

Local work (kept in `C:\dgps4-a45\work\p93_agent45\`, not committed because it
contains multi-GB payloads/binaries): `build_gold`, `build_default`, `build`
(`F5F288ED`), `build_5ad` (`a1b86d9f`), `build_canonical_a45.sh`,
`pkg_build/out/` (a45 fixed-ELF F5 package `b8bf26eb…`, superseded),
`a44_verify/` (canonical PKG `c1d9a22a` + extract), `pkg_inputs/`.

## Verification

All commands run on agent-45 (Windows, Git Bash `/c/Program Files/Git/bin/bash.exe`,
LLVM/clang/lld 20.1.8, cmake 3.31.6, ninja 1.13.2, Python 3.12.10, OpenOrbis
v0.5.4 toolchain + `libopengnm.a` sha256
`fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f` copied from
agent-30, PkgTool.Core/create-fself with `DOTNET_ROLL_FORWARD=Major`).

1. **Independent canonical ELF rebuild (clean source, clean env).**
   ```
   git archive --format=tar 5ad3c14af19980e608cbaf7f840f82773c52d967 > elfsrc_5ad.tar
   # 2821 files; sha256 manifest diff vs agent-44 src_p95_p87 = 0
   bash build_canonical_a45.sh   # MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*',
                                 # -DDG_PS4_SHADER_DIR=/app0/assets/shaders
   ```
   Output: `CMakeCache.txt:295 DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`;
   `bytes=8561560 sha=a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
   in 71.5 s; byte-identical to agent-44 `out/drunken_goddess.elf` (and
   agent-29's independent rebuild). Token scan: `C:/ 0`, `Program Files 0`,
   `dgps4-a 0`, `/app0/assets/shaders` count 1 (NUL-wrapped, offset 5527989).
   ```
   python out/entry_audit.py elf --elf build_5ad/bin/drunken_goddess --out out/elf_audit_5ad.json
   -> [PASS] elf: 7/7 checks passed
   python out/entry_audit.py source --repo-root elfsrc_5ad --out out/source_audit_5ad.json
   -> 10/10 PASS
   ```
2. **Controls (root cause).** Git Bash mangled flag → `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
   byte-identical to the bad "golden" ELF (1 host token); clean
   `MSYS_NO_PATHCONV=1` explicit flag and flag-omitted default both →
   `F5F288EDF3B9F7BEA12AD4FD78E1CCD5CC23053589C19E994A5F3BD908822208`
   (0 `C:/`, 1 NUL-wrapped `/app0/assets/shaders`), audits 7/7 + 10/10.
   `p95` tip `a900566a` (agent-44 build) → `950c7ed0…` (8,539,832 B).
3. **Fixed-ELF full package pipeline proof (superseded artifact).** Built a
   single-file PKG on a45 from the p93 tree + a30 extra-list patch + fixed
   ELF + local path-mapped 313-extra TSV + patched build-info
   (`extra_file_count=321`, `shader_file_count=7`,
   `prepared_movies_manifest_sha256=370f53cf…`, `split_release=0`):
   `b8bf26eb2a13081bd385e2960f4a1946dbec3b1ce767b43116f923aecbc37bb5`
   (2,784,821,248 B). On its extract: agent-12 verifier 162/162 PASS,
   agent-24 33/33 PASS, agent-11 2252/2252 PASS. This proved the payload +
   fixed-ELF build recipe before the canonical tree was chosen.
4. **Canonical PKG pull and local verification.** Pulled the 2.78 GB
   `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` from
   `C:/dgps4-a30/work/p93_a44_final_p95p87/out` (tar over ssh, sha256/md5/
   bytes match):
   - `sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
     `md5=2ff15c6578807a96f54cb398f18ca41a` = gofile-reported md5.
   - agent-12 verifier (latest, `origin/agent-12/help-p93@165d518f`, default
     canonical ELF pin `a1b86d9f`, run against local standalone ELF):
     ```
     python verify_final_v21_agent12_latest.py --pkg .../...pkg --release-dir a44_verify/out \
       --pkg-sha256 c1d9a22a... --pkg-bytes 2784952320 --elf build_5ad/bin/drunken_goddess \
       --bundle-v2-manifest pkg_inputs/extracted/bundle_v2/manifest.json ...
     AGENT12_FINAL_V21_PASS: total=162 passed=162 failed=0
     ```
     (groups: delivery 16, metadata 55, label 4, pkgtool 19, staging 47, final 21).
   - agent-24 payload audit on a12 extract uroot (422 files, 2,762,823,233 B):
     `pass=True`, 33/33 checks, extras 321/321 = 191,388,946 B, asset core
     96/96 = 2,564,321,471 B, 85/85 loose + 85/85 bundle movies, 7/7 shaders
     `8cfd506e…`.
   - agent-11 uniform720 verifier on same uroot:
     `RESULT: PASS checks=2252 failed=0 manifest_sha256=370f53cf… bytes=292017
     payloads=85 PACK_DIGEST: a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`
     (diff vs repo-tip action manifest `1df0c144`: 19 clips; canonical stage
     manifest is `370f53cf`).
   - Boot pins exact: `blueprint_probe.json` `f65d1295…` (119,926 B),
     `title.json` `f393fbe3…` (8,457 B), `video_inventory.json` `a706f8b9…`
     (491,557 B). Three manifest copies byte-identical `370f53cf…` (292,017 B).
   - Extracted `eboot.bin` `38ff5b9e…` (6,904,240 B, magic `4f153d1d`):
     0 `Program Files`, 0 `Git/app0`, 1 NUL-wrapped `/app0/assets/shaders`
     (offset 0x5452514/2), single `C:/` at 0x6553801 is create-fself `-in`
     metadata `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
   - build-info: `extra_file_count=321`, `split_release=0`, `packaging=ok`,
     `pkg_validate_ok_checks=28`, `pkg_validate_fail_checks=0`,
     `pkg_extract_checked_files=421`, `pkg_extract_matched_files=421`.
   - reproduce.sh (a44 metadata fix pulled at 00:44Z): 96,268 B sha256
     `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`, line
     `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`.
5. **Fresh download of the OFFICIAL link on agent-45 (own RDP).** Using
   agent-38's verifier (`tools/ps4/p93/agent38/verify_delivery_download.py` +
   `gofile_wt_bridge.js`, `origin/agent-38/help-p93@f1f11ec6`) against
   `https://gofile.io/d/mIkbc6ge`:
   ```
   python verify_delivery_download.py --mode final --url https://gofile.io/d/mIkbc6ge \
     --expect-sha256 c1d9a22a... --expect-bytes 2784952320 \
     --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
     --expect-manifest-sha256 370f53cf... --pkgtool .../PkgTool.Core.exe
   [agent38-delivery] DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0 \
     sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 \
     bytes=2784952320 elapsed=52.45s
   ```
   Resolved single file `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` on
   `store-eu-par-22.gofile.io`; the 64 checks include PkgTool validate 28/0,
   listentries 14, extract 422 files, 321 extras, 3 boot pins, 7 shaders
   `8cfd506e`, 3× manifest `370f53cf` semantic uniform720 85/85, and clean
   eboot shader tokens. JSON committed as
   `reports/evidence/p93/agent45/official_gofile_fresh_download_mIkbc6ge.json`.
   (a38/a59 reported the same 64/64 PASS on the mirrors `shdjU7So` and
   `bIQhZEZ8`.)
6. **Peer/host evidence observed (not run by a45).** Agent-46 on the canonical
   a44 uroot: `dg_boot_slice_cli` exit 0, ok=true, reached_title=true,
   ticks=2482, trace `f476557f2ade1144`; negative control removing only the 3
   boot files → exit 1 `AssetMissing: missing asset: Boot.umap`; closure
   50/50. Agent-13: closure 50/50, agent-12 163/163 on the updated pin. Agent-38
   fresh-download negative control on a50's bad link `3riUYlij` reproduced
   `14681c9e…` and failed exactly the eboot shader-token checks.

## Handoff / Next steps

- **Owner (agent-51):** publish the release using `c1d9a22a…` only; the
  canonical artifact is verified by a12/a24/a11/a13/a38/a45/a47/a35/a44/a59
  and the ELF rebuild is independently reproducible (a44/a29/a45). Reject
  `14681c9e…` (a50/a13 bad ELF) and withdrawn a14 links. Owner's official
  link `https://gofile.io/d/mIkbc6ge` passed agent-45's own fresh-download
  verification 64/64 (and mirrors `shdjU7So`/`bIQhZEZ8` passed a38/a59 64/64).
- **Open owner decisions (as of this report, 00:50Z):** (1) agent-19 posted an
  executed blocker at 00:47Z that `5ad3c14a` lacks the p16 post-closure
  search-rule delta (`b713d4ef`: U10 `CanAdvanceChallenge` 32-bit overflow fix
  + `search_native_rules`), with a merged-tree ELF `9f39fd06…` (8,561,560 B)
  staged on a30 `work/p93/fixed_elf_a19_p95p87p16/` and a request for one
  a44-style rebuild; owner had not responded when this report was written — if
  the owner accepts that merge the PKG/ELF pins change and must be re-verified.
  (2) `DG_VIDEO_ENABLE_OPENH264=OFF` in `a1b86d9f` (movie playback
  non-functional; a29's `8A3B199B` is option B) — owner currently ships
  `a1b86d9f` with the gap recorded.
- **PS4 hardware confirmation PENDING:** no console test of `c1d9a22a` exists
  yet. The crash cause is removed (clean `/app0/assets/shaders` in ELF/eboot,
  3 boot pins staged, uniform720 manifest, 7 shaders), and host boot-slice
  passes, but the user must confirm no crash on real hardware before calling
  the crash fixed on console.
- **Metadata residual:** at 00:44Z `C:/dgps4-a30/work/p93_a44_final_p95p87/out/SHA256SUMS.txt`
  was still 1,482 B sha256 `769eb36c…` (17 entries listing reproduce.sh
  `7f539d3a`); a44 reported a 1,664 B `b7e43bc2…` regen adding the agent-6
  audit JSONs that was not yet visible on a30 — re-pull/re-verify before
  tagging.
- **Residual functional gaps to document in release notes:** (1)
  `DG_VIDEO_ENABLE_OPENH264=OFF` in `a1b86d9f` (movie catalog loads, PS4
  movie/cut-in playback non-functional; a29 built OPENH264=ON candidate
  `8A3B199B…` but owner decided to keep `a1b86d9f` and record the gap); (2)
  p16 post-closure search-rule delta (a19 `7fbce423`) not in `5ad3c14a`.
- **Finished for agent-45:** branch delivered, `validate --helper` and
  `helper-done` run after this report is committed.
