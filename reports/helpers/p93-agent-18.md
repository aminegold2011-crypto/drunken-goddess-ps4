# p93 — helper agent-18: independent live-download crash-fix audit (final v2.1 PKG vs interim TEST PKG)

## Summary

Helper slice (disjoint from p93 peers): independently downloaded fresh copies of the
canonical final PKG (`https://gofile.io/d/shdjU7So`) and the user-crash interim TEST PKG
(`https://gofile.io/d/izfkEH6A`) from the live gofile links, pinned every byte, extracted
both with PkgTool.Core, and executed a side-by-side crash reproduction on the extracted
payloads with the clean `5ad3c14a` host boot slice (`dg_boot_slice_cli.exe`).

Result: **VERDICT=PASS 35/35 required checks** on the final package, and all three
interim defects reproduce exactly on the live interim bytes. The final package carries the
three missing `/app0` boot pins (blueprint_probe `f65d1295`, title.json `f393fbe3`,
video_inventory `a706f8b9`), the uniform720 movie manifest `370f53cf` (semantic pack
digest `a670e088`, 85/85 movie files matching), and a clean eboot `38ff5b9e` whose shader
token is NUL-wrapped `/app0/assets/shaders` with no host path. Executed boot slice on the
final extract reaches the title screen (ticks=2482, `trace_hash=f476557f2ade1144`,
identical to the committed golden); the interim extract fails at tick 1 with
`AssetMissing: missing asset: Boot.umap`; removing only the three boot pins from the final
extract reproduces that exact failure.

Delivered: self-contained stdlib audit tool, generated JSON/Markdown evidence, swapped-input
verifier negative control, and this report. Residual gaps are disclosed below and are not
hidden behind the PASS verdict: the canonical ELF has OpenH264 decode compiled out, the
repo-side manifest pin in `5ad3c14a` is stale vs the packaged copy, no PS4 hardware test is
possible from the fleet, and GitHub release `ps4-fake-pkg-v2.1` was **not yet published**
at audit time (00:58Z).

## Findings

### 1. Fresh live downloads and byte pins (this helper, 2027-01-01 ~00:50Z)

| Artifact | Link | Bytes | SHA-256 | MD5 | Magic |
|---|---|---:|---|---|---|
| final `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | `https://gofile.io/d/shdjU7So` | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` | `2ff15c6578807a96f54cb398f18ca41a` | `7f434e54` |
| interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` | `https://gofile.io/d/izfkEH6A` | 2,783,248,384 | `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191` | `b969116a7c79717b5c768f4bb501d628` | `7f434e54` |

The final download already matched the canonical pins. The filename is a single `.pkg`
with no split/part/TEST/interim tokens.

### 2. PkgTool.Core checks (copied from agent-30 OpenOrbis PS4Toolchain, run with `DOTNET_ROLL_FORWARD=LatestMajor`)

- final: `pkg_validate` rc=0, 28 `[OK]` / 0 `[FAIL]` (Hash 25, Limit 1, Signature 2);
  `pkg_listentries` rc=0, 14 entries; `pkg_extract` rc=0, 422 files / 2,762,823,233 B.
- interim: `pkg_validate` rc=0, 28 `[OK]` / 0 `[FAIL]`; `pkg_listentries` rc=0, 14 entries;
  `pkg_extract` rc=0, 419 files / 2,761,293,162 B.
- Important: the interim container is structurally valid (28/0). The user crash is a
  **payload** defect, not a container/signature failure.

### 3. Differential: final extract vs interim extract

415 files byte-identical; 0 files only-in-interim; 3 files only-in-final; 4 files changed.

- Only in final — the three boot pins:
  - `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`
  - `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`
  - `analysis/video/video_inventory.json` 491,557 B `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
- Changed (4):
  - `analysis/video/prepared_movies_manifest.json`, `assets/prepared_movies_manifest.json`,
    `movies/prepared_movies_manifest.json`: interim `1df0c144…` 165,744 B policy `action`
    → final `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` 292,017 B
    policy `uniform720`.
  - `eboot.bin`: interim `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f`
    6,372,928 B → final `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
    6,904,240 B.
- Interim manifest semantics: action policy, 85 videos, mixed resolutions
  (`1280x720`, `1320x600`, `1920x1080`) and profiles (`High@L4.0`, `High@L4.2`,
  `Main@L3.1`, `Main@L4.2`), output_bytes 376,766,973; its declared pack digest
  `0ad3fad8…` recomputes, but the packaged movies match only 66/85 of its declared
  output hashes (19 mismatched).
- Final manifest semantics: policy `uniform720`, 85 videos, all `1280x720` `High@L4.0`;
  input_bytes 484,012,981 → output_bytes 118,386,369; declared pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` recomputed from the
  85 `index\taction\tinput_sha\toutput_sha\toutput_bytes` lines; 85/85 packaged movie files
  exist with matching byte size and SHA-256.

### 4. Eboot / ELF analysis

- final `eboot.bin` `38ff5b9e…` (6,904,240 B): one clean NUL-wrapped `/app0/assets/shaders\x00`
  token; 0 occurrences of `Program Files`, `C:/Program Files`, `Git/app0`. Header at 0x120 is
  `\x7fELF` with e_type `0xfe10` (ET_SCE_DYNEXEC, PS4 SELF); the embedded payload slice
  `eboot[0x3940 : 0x3940+0x634000]` is byte-identical to standalone ELF `a1b86d9f` at
  `elf[0x4000 : 0x4000+0x634000]`. One `C:/dgps4-a30/.../drunken_goddess.elf` debug string
  remains in metadata (not a shader/runtime asset path).
- interim `eboot.bin` `7922a2a2…` (6,372,928 B): contains host-mangled
  `C:/Program Files/Git/app0/assets/shaders` at offset 5,078,667 and **no** clean
  NUL-wrapped `/app0/assets/shaders\x00`.
- standalone canonical ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B, copy of the a44 build output; the PKG stores the SELF eboot, not a separate
  ELF): clean shader token, zero host-path tokens, p87 recovered-logic markers present
  (`p87_agent43` x42, `get_reroll_cost` x1, `MultiplyGlassAlcohol` x4,
  `refresh_recovered_level_state` x1).

### 5. Executed crash reproduction (host, clean `5ad3c14a` build `work\build-a1\bin\dg_boot_slice_cli.exe`)

| Extracted uroot | exit | ok | reached_title | phase | ticks | trace_hash | error |
|---|---:|---|---|---|---:|---|---|
| final | 0 | true | true | title | 2482 | `f476557f2ade1144` | — |
| interim | 1 | false | false | error | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |
| final minus only the 3 boot pins (hardlink clone, 419 files) | 1 | false | false | error | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |

The final run enters `boot_checks,loading,boot_notice,boot_logo,language_select,title`,
loads 12/12 assets, plays the EN opening logo, writes 2 memory-save records, and matches the
committed golden `tests/bootslice/golden/boot_slice_golden.txt` key-for-key (ok, reached_title,
final_phase, entered_states, ticks, trace.hash). The negative control shows the three missing
boot pins alone are sufficient to trigger the exact interim failure; the final package fixes
that plus the stale manifest and host-mangled eboot path.

### 6. Shaders

7 `.sb` files present in both extracts and byte-identical between them; they are not the
crash cause. `scripts/ps4/opengnm/validate_sb.py --sb-dir <final>/assets/shaders --target base`
returns rc=0 with 7/7 OK (GNM target mode 1).

### 7. Source-tree comparison with canonical `5ad3c14a`

180 extracted files exist in the `5ad3c14a` tree: 179 byte-identical, 1 different —
`analysis/video/prepared_movies_manifest.json` (tree pins stale `1df0c144` action policy;
packaged copy is `370f53cf` uniform720). The 3 boot pins equal the tree pins; the tree still
contains the 7 shader sources as build inputs rather than `.sb`.

### 8. Residual gaps and release state (disclosed, not hidden)

- **OpenH264 decode is OFF in canonical ELF/eboot:** `WelsCreateDecoder` x0, `ISVCDecoder` x0,
  string `PS4 decode hook factory returned null` x1. Boot-to-title works on host, but PS4
  movie/cut-in decode playback is non-functional in this artifact. Peer agent-29 built an
  `OPENH264=ON` ELF `8a3b199b` (9,092,056 B); owner decision pending.
- **Repo manifest drift:** `5ad3c14a` still commits the stale action-policy manifest.
- **Console PENDING:** no PS4 hardware is attached to the fleet; all evidence is host-side on
  the exact packaged bytes. A user console test of the final PKG is still required to confirm
  the crash is gone on hardware.
- **Release not published at 00:58Z:** GitHub API `releases?per_page=10` shows no
  `ps4-fake-pkg-v2.1` (latest is `ps4-fake-pkg-v2.0`, 2026-12-30T14:24:03Z);
  `origin/agent-51/p93` (`a8fc9f2a`) has no `reports/tasks/p93.md`. Owner/lead publication of
  the final release and task report is still outstanding.
- Do not ship withdrawn artifact hashes: interim `6c411665…`, a50 gofile `14681c9e…`, earlier
  `79f913b4…`, split v2.0 `50899a05…`.

## Changes

- `tools/ps4/p93/agent18/verify_live_crashfix_agent18.py` — new stdlib-only audit tool
  (683 lines) that fails closed on any pin mismatch and asserts the interim defects as part of
  the pass criteria.
- `analysis/release_gate/p93_agent18/live_final_vs_interim_agent18.json` — full evidence
  (29,979 B): pins, PkgTool logs hashes, inventories, bootstrap/boot-pin records, manifest
  semantics, shader validation, eboot/ELF token scans, boot-slice outputs, differential,
  source comparison, 35 checks, advisory gaps.
- `analysis/release_gate/p93_agent18/live_final_vs_interim_agent18.md` — human-readable
  evidence summary.
- `analysis/release_gate/p93_agent18/verifier_negative_control_agent18.json` — swapped
  final/interim inputs: verifier returned FAIL with 23/35 checks failing (rc=1).
- `reports/helpers/p93-agent-18.md` — this report.

No files outside helper scope were edited; no original game binaries/media were committed.

## Verification

All commands were run from `C:\dgps4-a18` on 2027-01-01 UTC.

1. Fresh downloads with agent-38's delivery verifier (fetched from
   `origin/agent-38/help-p93` into `work\a18_p93\dl\`, not committed):
   - `python work\a18_p93\dl\verify_delivery_download.py --url https://gofile.io/d/shdjU7So --mode final --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 --expect-bytes 2784952320 --no-pkgtool --no-payload-pins --work-dir D:/work/a18_p93/final_shdjU7So --json-out D:/work/a18_p93/final_shdjU7So/dl.json`
     → `DELIVERY_DOWNLOAD_PASS mode=final checks=18/18 failed=0 sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 bytes=2784952320 elapsed=19.14s`
   - `python work\a18_p93\dl\verify_delivery_download.py --url https://gofile.io/d/izfkEH6A --mode interim --no-pkgtool --no-payload-pins --work-dir D:/work/a18_p93/interim_izfkEH6A --json-out D:/work/a18_p93/interim_izfkEH6A/dl.json`
     → `DELIVERY_DOWNLOAD_PASS mode=interim checks=17/17 failed=0 sha256=6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191 bytes=2783248384 elapsed=19.9s`
2. PkgTool.Core (`DOTNET_ROLL_FORWARD=LatestMajor work\pkgtool-win\PkgTool.Core.exe`):
   `pkg_validate`, `pkg_listentries`, `pkg_extract` all rc=0 for both packages; outputs saved
   under `D:\work\a18_p93\ptlogs_final` / `ptlogs_interim` and hashed into the evidence JSON.
3. Audit tool:
   `python repo\tools\ps4\p93\agent18\verify_live_crashfix_agent18.py --final-pkg D:\work\a18_p93\final_shdjU7So\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --interim-pkg D:\work\a18_p93\interim_izfkEH6A\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg --final-root D:\work\a18_p93\final_uroot\uroot --interim-root D:\work\a18_p93\interim_uroot\uroot --elf D:\work\a18_p93\ref\drunken_goddess.elf --candidate-tree C:\dgps4-a18\work\p95-cand-a1 --boot-slice-exe C:\dgps4-a18\work\build-a1\bin\dg_boot_slice_cli.exe --validate-sb-py C:\dgps4-a18\work\p95-cand-a1\scripts\ps4\opengnm\validate_sb.py --pkgtool-dir-final D:\work\a18_p93\ptlogs_final --pkgtool-dir-interim D:\work\a18_p93\ptlogs_interim --work-dir D:\work\a18_p93\audit_work --json-out C:\dgps4-a18\repo\analysis\release_gate\p93_agent18\live_final_vs_interim_agent18.json --md-out C:\dgps4-a18\repo\analysis\release_gate\p93_agent18\live_final_vs_interim_agent18.md`
   → `VERDICT=PASS passed=35/35 failed=[]`, rc=0.
4. Verifier negative control (final/interim package, root, pkgtool-dir arguments swapped):
   → `VERDICT=FAIL passed=12/35 failed=[23 ids]`, rc=1. This proves the verifier is not a
   rubber stamp: an interim package presented as final fails 23 required checks including all
   pin, boot-pin, manifest, eboot, and boot-slice checks.
5. `git show origin/agent-38/help-p93:analysis/release_gate/p93_agent38/final_gofile_delivery_verify_a25link.json`:
   corroborates the same final pins from a peer download; my audit independently recomputes
   everything from the bytes.

## Handoff / Next steps

- **Owner a51 / integrator:** publish `ps4-fake-pkg-v2.1` with the single PKG whose SHA-256 is
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B), plus
  `reports/tasks/p93.md`; do not publish any other hash. Fresh unauthenticated live download
  from `https://gofile.io/d/shdjU7So` returns exactly this file.
- **Before claiming final-complete:** decide on the OpenH264=OFF gap (accept and document, or
  swap in the a29 `OPENH264=ON` ELF `8a3b199b` rebuild and re-verify), refresh the committed
  `analysis/video/prepared_movies_manifest.json` pin in the source branch so the tree matches
  the packaged copy, and arrange a PS4 console test of the final PKG because host verification
  cannot prove hardware boot.
- **Reuse:** rerun `verify_live_crashfix_agent18.py` against any later candidate (download +
  PkgTool extract + pass the new roots) — it exits non-zero on any pin/payload/boot-slice
  mismatch.
