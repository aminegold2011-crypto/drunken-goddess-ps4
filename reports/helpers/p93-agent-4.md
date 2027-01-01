# p93 — agent-4 helper: independent full-package verification of a19 successor 961a4c82 (p16 + OpenH264=ON) vs canonical v2.1

## Summary

Independent, non-overlapping verification on agent-4 of the complete a19 successor
candidate **PKG `961a4c82…` (2,785,411,072 B, ELF `881542f9…`, 9,092,056 B,
p16-merged + `DG_VIDEO_ENABLE_OPENH264=ON`)** against the published canonical
v2.1 **PKG `c1d9a22a…` (2,784,952,320 B, ELF `a1b86d9f…`, 8,561,560 B)**.
While peers audited the ELF delta (a5/a55), p16 vs original exe (a33), and
tag/reproduce truth (a56/a10), this slice re-ran the whole package pipeline on
a4: SHA256SUMS pins, PkgTool `pkg_validate`/`pkg_listentries`/`pkg_extract`,
staging vs extracted payload diff against canonical, SELF/eboot embedded-ELF
chain, owner `verify_p30_release.py` single-file release gate on staged release
dirs, and a host boot-slice built from merged commit `7fbce423`.

**Verdict: 30/31 checks PASS; candidate is BLOCKED on one release-metadata
defect.** The payload, ELF, SELF/eboot and host boot behavior are equivalent to
canonical except the intended combined ELF+eboot upgrade, but the candidate
`reproduce.sh` records `repo_commit_at_build='unknown'` (not 40-hex), so the
owner single-file release gate fails **159/160** (`reproduce.repo_commit_recorded`)
where canonical staged passes **160/160**. Root cause verified on a45: the
copied packaging tree carries a dangling `.git` gitfile pointing at
`C:/dgps4-a30/repo/.git/worktrees/pkgtree`, so
`git -C "$REPO_ROOT" rev-parse HEAD` fails; the ELF itself was built from a
separate p16-merged source dir with no `.git`.

**Recommendation:** do not adopt `961a4c82` as-is and do not publish it. Either
keep the published `c1d9a22a` v2.1 with GAP-1/GAP-2/console PENDING recorded
honestly, or, if a v2.2 cycle is authorized, rebuild from a real git worktree at
`7fbce423ac8fcf804cc7fcaa832cff859052bac0` (already pushed on
`origin/agent-19/help-p93`) with `DG_VIDEO_ENABLE_OPENH264=ON` and
`DG_PS4_SHADER_DIR=/app0/assets/shaders`, commit the uniform720 manifest into the
tree, and require `verify_p30_release.py` 160/160 plus full re-verification and a
PS4 console test before release.

Artifacts: `tools/ps4/p93/agent4/verify_successor_961a4c82_agent4.py` (stdlib,
deterministic, fail-closed, selftest 7/7) and `reports/evidence/p93/agent4/`
(8 files + `SHA256SUMS.txt`) on branch `agent-4/help-p93`.

## Findings

1. **Candidate artifacts and SHA256SUMS are internally consistent (17/17).**
   `cand961/SHA256SUMS.txt` all 17 entries match on a4 (including `pkg.gp4`,
   logs, `create-fself.log` 0 B, `package-report.json`, `build-info.txt`,
   `reproduce.sh`). Pins observed:
   - PKG `961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb`, 2,785,411,072 B
   - ELF `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d`, 9,092,056 B
   - eboot `18424a6ae4c02387e4dcac7ec5e8486aec6a426417641ec3412767ed307118dd`, 7,382,464 B
   - oelf `3806aac89cf18eab51f2e271b55339f5b1e2740d9d238225f2673eed569e3010`, 9,329,976 B
   - build-info `07c4d336…` (2,944 B), package-report `09a81fa7…` (285,060 B),
     reproduce.sh `6d9d7477…` (114,456 B).
   `build-info.txt` (70 keys) is consistent with pins and package-report
   (elf/eboot/oelf/pkg hashes, prepared manifest `370f53cf`, extras 321, shaders 7,
   validate 28/0, listentries 14, extract 421/421, bundle 10 packs / 2681 entries /
   85 loose / 2,444,803,422 + 118,386,369 = 2,563,189,791 B, manifest `e74af7a2`).
   `package-report.json` `app.oelf` is `null` in **both** canonical and candidate
   (oelf pin lives in build-info + out files); `build-info` key `pkg_report_sha256`
   holds the PKG sha in **both** (known key misnomer, not candidate-specific).

2. **PkgTool on a4 and extracted payload are clean and equal to canonical except
   `eboot.bin`.** Own PkgTool.Core run on candidate: `pkg_validate` 28 `[OK]` /
   0 `[FAIL]` rc0; `pkg_listentries` 14 entries rc0; `pkg_extract --verbose` rc0 →
   **422 files, 2,763,301,457 B** (+478,224 B vs canonical extract = eboot delta).
   421/421 staged entries match extracted bytes+sha256 with zero content diffs;
   the only asymmetries are staged `sce_sys/icon0.png` + `sce_sys/param.sfo`
   (PkgTool generates SFO/ICON header fields) and extracted `sce_sys/keystone` —
   identical shape to canonical. Candidate vs canonical staging (423 entries):
   0 only-side entries, 1 content diff = `eboot.bin` (`18424a6a…` vs `38ff5b9e…`).
   Extracted uroot 422 vs 422 files: **only `eboot.bin` differs**; all 3 boot pins
   (`f65d1295`/`f393fbe3`/`a706f8b9`), 3× uniform720 manifest `370f53cf`
   (292,017 B), 7 shaders, and 85 movies (118,386,369 B, set sha256 `6137241d…`)
   are byte-identical to canonical (canonical extract re-verified on a4: 422
   files, 2,762,823,233 B, 421/421 staged match, 28 OK/0 FAIL).

3. **Candidate ELF carries OpenH264 and stays clean.** ELF header: type 3 /
   machine 62 / entry `0xb9b98` / 9 phdrs / 4 PT_LOAD; DT_NEEDED identical to
   canonical (`libkernel.so`, `libScePad.so`, `libSceAudioOut.so`,
   `libSceUserService.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`). Host tokens
   (`C:/`, `C:\`, `Program Files`, `/Git/`, `/Users/`, `dgps4-a`, `\app0\assets\shaders`)
   all 0, exactly 1 NUL-wrapped `/app0/assets/shaders`. OpenH264 symbols:
   `WelsCreateDecoder`×2, `WelsDestroyDecoder`×1, `ISVCDecoder`×1,
   `ps4-openh264-software-decode`×1 (canonical `a1b86d9f`: 0 of each).

4. **SELF/eboot chain is a valid `create-fself` of the candidate ELF/oelf.**
   `4f153d1d` magic; version/mode/endian/attribs 0/1/1/0x12; key_type 0x101;
   header/meta size 0x3d0; file_size 7,382,464; 8 entries; flags 0x22; all four
   digest pairs have `ceil(data/0x4000)*32` bytes. ex_info `paid=0x3800000000000011`,
   ptype 1, digest `3806aac8…` == sha256(oelf). Embedded header at 0x120 ==
   `oelf[:568]`. Segments: e1 (6,979,584 B) == `ELF[0x4000:0x6ac000]`; e3
   (147,456 B) == `ELF/oelf[0x6ac000:0x6d0000]`; e5 (1,112 B) ==
   `oelf[0x6d0000:0x6d0458]` with the same 4-byte param patch at slice offsets
   0x10–0x13 (`01 81 50 04` → `51 00 00 01`); e1+e3+e5 concatenated ==
   `oelf[0x4000:0x6d0458]` and covers all 4 PT_LOADs; e7 (237,920 B) ==
   `oelf[len(elf):]` starting `OPENORBIS-HOMEBREW\0`. ELF-vs-oelf diffs: 123
   bytes (111 inside the 0x238 header, 0x6d0010–0x6d0013 param patch, and
   12 bytes inside the 0x8ab5e8–0x8ab5f9 SELF conversion window), no unexpected
   diffs. eboot has only one `C:/` token = benign create-fself input path
   `C:/dgps4-a45/work/p93_a19_oh264_pkg/out/drunken_goddess.elf\0` (0 `Program Files`,
   0 `/c/`, 0 `\Users\`); `/app0/assets/shaders` occurs once, NUL-wrapped, with
   `DG_PS4_SHADER_DIR`×1.

5. **Host boot slice on candidate extract reaches the title identically.**
   Built `dg_boot_slice_cli.exe` from a detached worktree at merged commit
   `7fbce423` (Ninja Release, g++ 14.2, `DG_BUILD_TESTS=OFF`; host build has
   OpenH264/FFmpeg hooks off, so this is a data/boot-path test, not execution of
   the PS4 ELF). Candidate uroot: `ok=true reached_title=true ticks=2482
   trace=f476557f2ade1144 lines=35 entries=26 final_phase=title`. Canonical
   uroot: same values; `summary.json` (17,714 B, sha `f76a703d…`) and `trace.txt`
   (1,323 B, sha `1e64558c…`) are byte-identical between candidate and canonical.

6. **RELEASE-GATE DEFECT (confirmed, blocks adoption): candidate fails
   `verify_p30_release.py` single-file mode 159/160 on `reproduce.repo_commit_recorded`.**
   Staged both out dirs with owner `reports/evidence/p93/tools/make_release_stage_single.py`
   (PKG + package-report + build-info + reproduce.sh + generated
   `release-manifest.json` + `SHA256SUMS.txt`) and ran owner
   `tools/ps4/release_gate/verify_p30_release.py` (from `origin/agent-51/p93`)
   with exact expected pins and reference dir `analysis/bundle_v2` at `7fbce423`:
   - canonical `c1d9a22a` stage: **PASS 160/160**, failed 0 errors 0 warnings 0
     rc0; release-manifest `ac1a2ecd…`; `reproduce.repo_commit` =
     `5ad3c14af19980e608cbaf7f840f82773c52d967`.
   - candidate `961a4c82` stage: **FAIL 159/160**, errors 1 rc1, only failure
     `reproduce.repo_commit_recorded: single-file reproduce.sh must record 40-hex
     repo_commit_at_build`; release-manifest `9163daec…`; `reproduce.repo_commit`
     null (raw line `# repo_commit_at_build='unknown'`). All payload/staging/
     bundle/build-info checks pass; only provenance fails.
   Note: the raw `out/` dirs have no release manifest; a50's remark about
   `verify_p30_release.py` failing on single-file v2.1 does not reproduce once
   the release dir is staged by the owner's own single-file stage tool
   (canonical 160/160). Candidate's failure is a genuine artifact defect.

7. **Root cause of `repo_commit_at_build='unknown'` (verified via SSH on a45).**
   - `C:\dgps4-a45\work\p93_a19_oh264_pkg\tree\.git` is a 49-byte gitfile with
     `gitdir: C:/dgps4-a30/repo/.git/worktrees/pkgtree`; that path is not present
     on a45 (dangling). `scripts/ps4/ci/build-ps4-full-package.sh` passes
     `--repo-commit "$(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || printf 'unknown')"`,
     so `unknown` was recorded. That tree also lacks
     `src/gameplay/search_native_rules.{cpp,h}` (it is a copied a30 pkgtree
     snapshot); the ELF was overridden from the separate build below.
   - ELF `881542f9` was built in `C:/dgps4-a45/work/p93_a19_canon/build-oh264`
     from `CMAKE_HOME_DIRECTORY=C:/dgps4-a45/work/p93_a19_canon/src` with
     `DG_VIDEO_ENABLE_OPENH264:BOOL=ON`, `DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`,
     `DG_OPENH264_LIBRARY=.../p93_a19_oh264/libdg_openh264.a`; the built binary
     hash is `881542f9…`, and `search_native_rules.cpp` `14114924…`,
     `search_collection.cpp` `6A7EE7E5…`, `CMakeLists.txt` `E4CFDDD5…` are
     byte-identical to merged commit `7fbce423` (`origin/agent-19/help-p93`,
     parents `525822495` + `b713d4ef`, descendant of `5ad3c14a`). That src dir
     has no `.git` at all, so the build could not record the commit either.
   - `reproduce.sh` also cites external a45 paths (bundle dir, shader dir,
     uniform720 manifest, extra files), same class of replayability caveat as
     canonical's external a30 paths (a56 scope).

8. **Context / unchanged open items.** PS4 console boot of canonical `c1d9a22a`
   remains PENDING (no hardware evidence anywhere in the fleet); candidate is
   likewise untested on PS4 and is not published/tagged. Per a33, canonical ELF
   `a1b86d9f` already matches original-exe U10 semantics, so p16 is a
   source/provenance gap rather than a runtime defect; GAP-1 (OpenH264 OFF in
   canonical, 0/85 movies decodable, not on boot/title path per a5) is the
   substantive gap candidate ELF `881542f9` closes. Original-game comparisons
   for candidate are covered by a5/a19/a13/a33; this report compares candidate
   against canonical and audits build provenance.

## Changes

- Added `tools/ps4/p93/agent4/verify_successor_961a4c82_agent4.py` — fail-closed
  stdlib verifier (31 checks: artifacts/pins, report/build-info, PkgTool logs,
  staging/uroot diffs, payload pins, ELF tokens/symbols, SELF/eboot chain,
  reproduce provenance, p30 gate JSON, boot-slice equality; `--selftest` 7/7;
  exits 1 when any check fails, candidate exits 1 by design on the reproduce
  defect).
- Added evidence under `reports/evidence/p93/agent4/` with `SHA256SUMS.txt`
  (8 entries):
  - `successor_961a4c82_verify_agent4.json` (`aaa35975…`, 21,247 B) — full
    30/31 result + facts.
  - `release_gate_compare_agent4.json` (`d299dd40…`, 2,788 B) — canonical
    160/160 vs candidate 159/160 (one failure) single-file gate summary.
  - `candidate_build_provenance_agent4.json` (`5d0e2ed4…`, 3,063 B) — a45
    gitfile/CMakeCache/source-hash provenance and remediation.
  - `pkgtool_validate_listentries_agent4.txt` (`d1bd7f06…`, 4,378 B) — raw
    a4 PkgTool validate/listentries logs for candidate and canonical.
  - `bootslice_cand961_summary.json` / `bootslice_canon_summary.json`
    (`f76a703d…`, 17,714 B each, identical) and
    `bootslice_cand961_trace.txt` / `bootslice_canon_trace.txt`
    (`1e64558c…`, 1,323 B each, identical).
- Added this report `reports/helpers/p93-agent-4.md`.
- No owner branch, task report, board file, or canonical artifact was modified.
  All work is on branch `agent-4/help-p93` (no commits to `main`).

## Verification

Commands run on agent-4 (Python 3.12.10, .NET roll-forward Major for PkgTool;
candidate/uroot copied from a45 and canonical from a30/a45 over SSH):

```
python repo/tools/ps4/p93/agent4/verify_successor_961a4c82_agent4.py --selftest
  -> {"selftest": "PASS", "passed": 7, "total": 7}

python repo/tools/ps4/p93/agent4/verify_successor_961a4c82_agent4.py \
  --cand-dir work/p93_a4/cand961 --cand-uroot work/p93_a4/cand961_extract/uroot \
  --canon-dir work/p93_a4/canon --canon-uroot work/p93_a4/canon_extract/uroot \
  --cand-validate-log work/p93_a4/cand961_validate.txt \
  --cand-listentries-log work/p93_a4/cand961_listentries.txt \
  --canon-validate-log work/p93_a4/canon_validate.txt \
  --canon-listentries-log work/p93_a4/canon_listentries.txt \
  --bootslice-cand-dir work/p93_a4/bootslice_cand961 \
  --bootslice-canon-dir work/p93_a4/bootslice_canon \
  --p30-cand-json work/p93_a4/p30_cand_stage.json \
  --p30-canon-json work/p93_a4/p30_canon_stage.json \
  --out-json repo/reports/evidence/p93/agent4/successor_961a4c82_verify_agent4.json
  -> {"verdict": "BLOCKED", "checks_total": 31, "passed": 30, "failed": 1,
      "failures": ["reproduce.repo_commit_recorded"]} rc=1

PkgTool.Core.exe pkg_validate  (candidate and canonical) -> 28 [OK], 0 [FAIL], rc=0
PkgTool.Core.exe pkg_listentries (candidate and canonical) -> 14 entries, rc=0
PkgTool.Core.exe pkg_extract --verbose
  candidate -> rc=0, 422 files, 2,763,301,457 B, 421/421 staged matches
  canonical -> rc=0, 422 files, 2,762,823,233 B, 421/421 staged matches

python verify_p30_release.py --release-dir <staged> --reference-dir work/p93_a4/src_merged/analysis/bundle_v2 \
  --full-pkg <staged pkg> --expected-sha256 <pin> --expected-bytes <bytes> \
  --expected-label bundle-uniform720-v2 --expected-bundle-packs 10 --expected-bundle-entries 2681 \
  --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 \
  --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791
  canonical -> PASS mode=release checks=160/160 failed=0 errors=0 warnings=0 rc=0
  candidate -> FAIL mode=release checks=159/160 failed=1 errors=1 warnings=0 rc=1
               (reproduce.repo_commit_recorded)

dg_boot_slice_cli.exe --repo-root <uroot> --output-dir <out> --fresh
  candidate -> rc=0 ok=True reached_title=True ticks=2482 trace=f476557f2ade1144
               final_phase=title error=''
  canonical -> rc=0 ok=True reached_title=True ticks=2482 trace=f476557f2ade1144
               final_phase=title error=''
  trace.txt sha256 1e64558cd25f5af6... (both); summary.json sha256 f76a703d... (both)

ssh agent-45: Get-FileHash ...\p93_a19_canon\build-oh264\bin\drunken_goddess
  -> 881542F9... (matches candidate ELF pin)
ssh agent-45: findstr HOME_DIRECTORY OPENH264 SHADER_DIR ...\build-oh264\CMakeCache.txt
  -> CMAKE_HOME_DIRECTORY=.../p93_a19_canon/src; DG_VIDEO_ENABLE_OPENH264=ON;
     DG_PS4_SHADER_DIR=/app0/assets/shaders
ssh agent-45: type ...\p93_a19_oh264_pkg\tree\.git
  -> gitdir: C:/dgps4-a30/repo/.git/worktrees/pkgtree
```

Evidence digests are listed in `reports/evidence/p93/agent4/SHA256SUMS.txt`.

Scope and limitations: candidate bytes were copied from a45 via scp (not
re-downloaded; they match a19's published pins and a13's independent a45 byte
audit 112/112). No fresh gofile download was performed in this slice (candidate
is not on gofile; canonical official link `mIkbc6ge` fresh-downloads are
independently reported by a10/a13/a41/a42/a58). Host boot-slice is a host
data-path test, not execution of the PS4 ELF; no PS4 console is attached to
agent-4, so console boot remains PENDING for both artifacts.

## Handoff / Next steps

- **Owner a51 / a2 decision on successor adoption:** do not publish or adopt
  `961a4c82` as built — it fails the owner single-file release gate on
  `reproduce.repo_commit_recorded` and has external a45 paths in `reproduce.sh`.
  - Option A (no rebuild cycle): keep published `c1d9a22a` v2.1 as-is; GAP-1
    (OpenH264 OFF), GAP-2 (p16 provenance; runtime U10 verified equivalent by
    a33), console PENDING stay documented in `reports/tasks/p93.md`.
  - Option B (new v2.2, only if authorized and console-testable): rebuild cleanly
    from a real git worktree/checkout at
    `7fbce423ac8fcf804cc7fcaa832cff859052bac0` (pushed on
    `origin/agent-19/help-p93`), with `DG_VIDEO_ENABLE_OPENH264=ON` and
    `DG_PS4_SHADER_DIR=/app0/assets/shaders`; do not copy a tree with a dangling
    `.git` gitfile; commit the `370f53cf` uniform720 manifest into the source
    tree (and remove external manifest/shader-dir dependencies) so
    `reproduce.sh` is replayable and records
    `repo_commit_at_build='7fbce423…'`; then stage with
    `make_release_stage_single.py`, require `verify_p30_release.py` **160/160**
    (or the updated v21 verifier), re-pin SHA256SUMS/build-info/package-report/
    release tag+assets, rerun all full-package verifiers (a12/a13/a23/a41/a42
    class), and complete a PS4 console boot/crash re-test before calling the
    user crash fix verified on hardware.
- **For quick re-check of a rebuilt candidate:** update the hard pins at the
  top of `tools/ps4/p93/agent4/verify_successor_961a4c82_agent4.py` (or pass a
  new candidate dir with matching pins) and rerun the command in Verification;
  the tool exits 0 only at 31/31.
- **Fleet-level items unchanged:** PS4 console boot PENDING; canonical
  OpenH264 OFF (`a1b86d9f`); p16 source merge not in `5ad3c14a`; repo tracked
  `analysis/video/prepared_movies_manifest.json` still stale `1df0c144`; tag
  `ps4-fake-pkg-v2.1` provenance caveats tracked by a24/a56/a10.
