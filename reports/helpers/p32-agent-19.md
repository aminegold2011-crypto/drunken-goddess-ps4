# p32 — Independent wave-5 parity/no-placeholder audit (helper agent-19)

## Summary

Independent helper slice for `p32` on branch `agent-19/help-p32` from `origin/main`
`b4cdd43c996259a14821763893b747446bc8d85f`. I did not edit the owner's
`docs/RELEASE_GAPS.md`, `analysis/release_gaps_wave5.json`, other agents' reports,
`board/`, or `bin/`.

**Verdict: `NOT_RELEASE_READY` (confirmed independently).** The owner register
`origin/agent-51/p32:analysis/release_gaps_wave5.json` @ `e9b7f2d0`
(621,220 B, sha256 `e6d4163e9ccdefe18fde299e6e8a5111cec1c9c355407c96b4651e2ca8e1d226`)
is internally coherent and source-accurate, and its overall verdict holds, but its
release-claim text is **stale after p30 delivery**: `ps4-fake-pkg-v2.0` and
`bundle-uniform720-v2` do exist, published at 2026-12-30T14:24:03Z and
2026-12-30T14:44:14Z (the PKG was even published before the register snapshot at
14:28:00Z; both were published before its generation at 14:53:08Z). Those releases
are branch-only, prerelease, unsigned fake
PKG/bundle artifacts, not merged to main and not console-validated, so the
verdict is unchanged.

Key independent counts verified against source refs:

- **15/15 subsystems `partial`** (owner and independent status agree).
- **927 open remaining items**: 716 p77 baseline findings + 85 wave-5 gate findings
  + 65 main unresolved mechanics + 61 branch unresolved mechanics. Every item's
  `path:line` was re-resolved to its source ref (**927/927 verified**).
- **Main still fails wave-5 no-placeholder gate**: 44 blockers / 41 warnings / 85
  findings across 211 files, 10/10 rules triggered. p77 baseline: 716 genuine
  findings (137 blocker / 525 high / 54 medium) across 520 scanned files, 136
  suppressed benign.
- **Hardware: 0 PASS / 12 PENDING**, 4/4 preconditions PENDING, 10/10 device
  evaluator subsystems PENDING; no console evidence exists.
- **79 branch report gaps**, **15 parity records** (0 full-frame parity PASS),
  **10 proven findings**, **17 rejected inflated claims**.
- **511/511 register citations resolve to real `path:line`**: 50 main + 461 branch;
  492 match the current branch tip, 19 are stale on the current tip of
  `origin/agent-54/p36` (which advanced from snapshot `f0f58b2d` to `3a01b23e`) and
  all 19 match the pinned snapshot `f0f58b2d7db7bf28cfb1e157ff0c83c62a4bb691`;
  0 unresolved.
- **v2 release composition independently checked**: the published v2 PKG embeds the
  p21 GNM-ON ELF `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`
  (4,212,768 B; eboot `b4efa12f...`), while p29 device-marker wiring exists only
  on unmerged `origin/agent-18/p29` @ `719e5cba`. A v2.1 repack is still required.

Delivery: stdlib-only reproducible audit tool
`tools/ci/p32_agent19_subsystem_audit.py`, three compact evidence JSONs under
`analysis/release/`, and this report. The tool passes **39/39 audit checks** and
**16/16 release-verification checks**, with deterministic byte-identical output on
re-run.

## Findings

### 1. Register source equivalence and 15-subsystem status

The audit re-parsed the source artifacts and compared them field-by-field to the
owner register:

- p77 baseline `origin/agent-9/p77:analysis/placeholder_scan.json` @ `19a454af`
  (364,089 B, sha256 `2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`):
  716/716 findings match, 0 missing, 0 extra, 0 duplicate keys.
- Wave-5 gate `origin/agent-2/p85:analysis/ps4/wave5_no_placeholder_baseline.json`
  @ `21941ba2` (25,628 B, sha256 `751b4b22665b6e600cd5a62385cd2d118f2a73d2f2217756bcf2de70c08a1419`):
  85/85 findings match, 0 missing/extra, 0 remediation mismatches; summary FAIL,
  44 blockers / 41 warnings / 211 files / 10 rules.
- Main unresolved tables on `origin/main` `b4cdd43`: 65 entries parsed exactly
  (bar 24, search 21, scoring 20).
- Branch unresolved tables: 61 entries parsed exactly — `origin/agent-19/p71`
  bar 22, `origin/agent-42/p72` scoring 18 and search 21.
- 55 referenced owner branches re-resolved against fetched refs: 55 present,
  0 missing/drift.
- Legacy `analysis/release_gaps.json` (q08) is still the historical wave-4 register
  (66 gap items, 15 subsystems), not a wave-5 sign-off.

Per-subsystem independent status and remaining open item totals (all `partial`):

| Subsystem | Remaining total | p77 | Gate | Main unresolved | Branch unresolved |
| --- | ---: | ---: | ---: | ---: | ---: |
| boot_title | 64 | 62 | 2 | 0 | 0 |
| localization_fonts | 0 | 0 | 0 | 0 | 0 |
| audio | 1 | 1 | 0 | 0 | 0 |
| video | 29 | 24 | 5 | 0 | 0 |
| ui_screens | 135 | 95 | 40 | 0 | 0 |
| gameplay_rules | 205 | 152 | 7 | 24 | 22 |
| search | 99 | 57 | 0 | 21 | 21 |
| scoring_result | 181 | 143 | 0 | 20 | 18 |
| fam_tricks | 4 | 4 | 0 | 0 | 0 |
| eventscript_flows | 71 | 71 | 0 | 0 | 0 |
| saves_settings | 1 | 1 | 0 | 0 | 0 |
| input | 67 | 46 | 21 | 0 | 0 |
| renderer | 54 | 44 | 10 | 0 | 0 |
| packaging | 9 | 9 | 0 | 0 | 0 |
| telemetry | 7 | 7 | 0 | 0 | 0 |
| **Total** | **927** | **716** | **85** | **65** | **61** |

Notes: `localization_fonts` has 0 remaining register items but is still `partial`
in both owner/independent status (asset/locale recovery exists; parity is not
console-proven). The 79 branch report gaps are dominated by 46 `unresolved`, 11
`blocker`, 6 `capture_gap`, 5 `pending_hardware`, 4 `stale_claim`, 4
`hypothesis`, 2 `parity_gap`, 1 `approximation`.

### 2. Remaining placeholders/stubs — confirmed open on main

No-placeholder is **not met**. Representative source-verified items (full 927-item
list with `path:line` is in `analysis/release/p32_agent19_subsystem_gap_index.json`):

- `src/ui/runtime/ui_screen_renderer.cpp:95` `Color placeholder_color(...)` —
  hashed placeholder brush blocks (16 gate findings, 20 p77 `PH-HASHED-BLOCK`).
- `src/ui/bitmap_fallback_font.h:1` embedded 5x7 bitmap fallback font
  (44 p77 `PH-5X7-FALLBACK-GLYPH` + 24 gate `W5-UI-5X7-FALLBACK`).
- `src/ps4_app/ps4_runtime_ports.cpp:331` black-frame fallback
  `renderer.beginFrame(dg::render::Color::black(), ...)` and
  `src/main.cpp:123` `runtime skeleton ready (no game content loaded)`.
- `scripts/ps4/ci/build-ps4-cross-compile.sh:30,209` and
  `scripts/ps4/ci/build-ps4-full-package.sh:37` still reference the `DG_RENDER_PS4_GNM=OFF`
  / nullptr GCM hook stub.
- `src/video/CMakeLists.txt:31` `option(DG_VIDEO_ENABLE_FFMPEG ... OFF)` — gate
  `W5-VIDEO-FFMPEG-DEFAULT-OFF`.
- `src/gameplay/bar_rules.cpp:736` `unresolved_mechanics()` (24), plus search
  `src/gameplay/search_collection.cpp:448` (21), scoring
  `src/gameplay/scoring.cpp:554` (20); 61 more remain on p71/p72 branches.
- Gate rule breakdown: `W5-UI-PLACEHOLDER-BLOCKS` 16, `W5-UI-5X7-FALLBACK` 24,
  `W5-REPLAY-PLACEHOLDER-DEMO` 21, `W5-GAMEPLAY-UNRESOLVED-HOOKS` 6,
  `W5-RENDER-STUB-PROTOTYPES` 6, `W5-VIDEO-DECODE-STUB-FALLBACK` 4,
  `W5-PLATFORM-WINDOW-STUB` 4, `W5-PS4-BLACKFRAME-SHELL` 2,
  `W5-PS4-GNM-WIRED` 1, `W5-VIDEO-FFMPEG-DEFAULT-OFF` 1.

### 3. Hardware / parity / inflated claims

- Hardware gates: 12/12 `PENDING`, 0 PASS, 0 FAIL; 4/4 preconditions PENDING; 10
  device evaluator subsystems PENDING (`boot`, `gnm_firstlight`, `ui_2d`, `audio`,
  `video`, `pad`, `saves`, `telemetry_fatal`, `console_commands`, `cleanup`).
- Parity records: 15 entries, one each of 15 distinct statuses; full-frame parity is
  NOT demonstrated. Key statuses include `failed_parity` (p22 0/10 PASS),
  `failed_original_requirement` (p14 original=0; 6 synthetic unit vectors),
  `synthetic_fixture_only` (p52 19 pairs, 7 pass/12 fail),
  `host_rendered_approximations` (p69), `stale_ui_artifacts` (p53 self-check fails),
  `pending_no_console` (p31 0 PASS/12 PENDING), `metadata_plan_only` (p84),
  `marker_tooling_pass_emitters_fail` (p82).
- 10 proven findings cover exe identity (`9c657b78...`, 151,393,064 B), p01 index,
  p77 baseline counts, main unresolved tables, p53 output-hash tooling, p18 host UI
  counters, localization/asset stats, p67 shader compile evidence (not UE material
  graph), hardware PENDING status, p84 plan-only metadata, and p14/p51/p52
  synthetic provenance.
- 17 inflated claims are rejected, including "merged/release-ready", "hardware
  gates passed / emulator validated", synthetic parity claims, p67 material-graph
  claim, p18/p53 UI parity, and "all owner branches delivered". Claim
  `W5-REJECT-06` (p84/p30 means v2 released) and `W5-REJECT-01` (no v2 release)
  are now **stale in their wording only** because p30 delivered/published after the
  register snapshot; the underlying release-readiness rejection still stands.

### 4. Post-snapshot v2 releases and p29 composition (independent check)

- GitHub Releases API returned 6 releases. New v2 releases (both `draft=false`,
  `prerelease=true`, target commitish
  `744040a64907f18900d57cb252c30f858677607b`, all assets `uploaded` with
  `sha256:` digest; tag refs verified at that commit):
  - `ps4-fake-pkg-v2.0`: id `504042956`, published `2026-12-30T14:24:03Z`,
    7 assets, 2,574,936,406 B.
  - `bundle-uniform720-v2`: id `504069780`, published `2026-12-30T14:44:14Z`,
    102 assets, 2,564,463,802 B.
- p30 branch `origin/agent-4/p30` @ `75e58829e1b0ba9230b0bef297bdadaef59a6fe2`
  has `reports/tasks/p30.md` (25,201 B, sha256
  `51ae2e923903a118dc77f1aef28e2753529cfb11dbb76cd27eb42d45eeffe7c3`); build commit
  `744040a6` and report commit are ancestors. All 5 `analysis/bundle_v2` files match
  expected bytes/sha256.
- I downloaded the 2,614 B `build-info.txt` release asset (asset id `972134564`);
  local sha256 `be70f050a2b2e36d831d43dc3ab23559642fb3327057abe48584dd5db5fd793c`
  matches the API digest. It records `render_ps4_gnm=ON`,
  `elf_sha256=796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`,
  `elf_bytes=4212768`, `shader_dir=C:/dgps4-cache/build/p21_runtime_out/app0/assets/shaders`,
  `bundle_reference_label=bundle-uniform720-v2`, `pkg_validate=28 OK/0 FAIL`,
  `pkg_extract=106/106`.
- `origin/agent-4/p21` @ `b86008d68224a806292880d153fd77a9ef7798f4` has **0**
  `device_marker` files and no `device_markers` reference in `ps4_entry.cpp` /
  `ps4_runtime_ports.cpp`. `origin/agent-18/p29` @
  `719e5cba4372972d73d987e848b837a8956d6f7c` has **3** files
  (`src/ps4_app/device_markers.{cpp,h}`, `tests/ps4_app/test_device_markers.cpp`)
  with `device_markers.h` included and marker formatters called from
  `ps4_runtime_ports.cpp`. Its report explicitly keeps console status PENDING and
  disclaims any console PASS.
- **Conclusion:** v2 embeds the p21 GNM-ON runtime and does **not** include p29
  device-marker emitters; the p30 report itself calls for a follow-up v2.1 repack
  with p29/p28. I did not re-download the ~5.1 GB of binary assets; my independent
  evidence is GitHub API metadata/digests, the downloaded build-info, and branch
  tree checks. Full asset download/hash was separately reported by
  `agent-51/help-p85` and `agent-23`/agent-37 verification in p30.

## Changes

All changes are on helper branch `agent-19/help-p32` (new files only):

- `tools/ci/p32_agent19_subsystem_audit.py` (stdlib-only, 1,408 lines, sha256
  `de345f6c40143592b5d4c361ffaffc10cb89f1f266dfd137ad78ed1d480a3534`):
  - Re-parses p77/gate/unresolved source artifacts and verifies owner register
    equivalence, all 927 item `path:line` entries, 511 citations, and 55 branch
    facts.
  - Compares committed baselines and optionally validates local clean-main reruns
    (`--p77-rerun-json`, `--gate-rerun-json`).
  - Verifies GitHub Releases metadata, p30 bundle-v2 artifacts, tag refs, stale
    owner release claims, and p21/p29 v2 composition
    (`--releases-json`, `--p30-build-info`).
  - Fixed an inverted `wave5_merged_to_main` bug in the pre-existing draft: it
    evaluated true when no wave-5 report existed on main; now it is `len(main_wave5_reports) > 0`
    (observed false) and all verdict counts are computed from observed data.
  - Added UTF-8 stdout handling to avoid cp1252 crashes on non-ASCII examples.
- `analysis/release/p32_agent19_subsystem_audit.json` (139,947 B, sha256
  `2eed0200462e253a1da5876580708c6f1470a02e5ac61dea73724776c4f8b155`): 39/39
  checks passed, verdict, subsystem matrix, citations, rerun evidence, release
  verification summary.
- `analysis/release/p32_agent19_subsystem_gap_index.json` (418,196 B, sha256
  `563190a54e3a105cbc704dfa3311acea7224010045467b515ff0898248b5628e`): 927
  items grouped by 15 subsystems with exact `path:line`, source, rule/severity or
  mechanic id.
- `analysis/release/p32_agent19_release_verification.json` (24,792 B, sha256
  `3b5e7fe413b6cfd65335e2d62abf54ce23392e9527b4eaf21a4fb013a0b42236`):
  16/16 checks passed, v2 asset/tag checks, p29/v2 composition.
- `reports/helpers/p32-agent-19.md` (this report).

No owner files, board files, `bin/`, or other agents' reports were modified.

## Verification

Commands run from `C:\dgps4-a19` (PowerShell, Python 3.12.10, git):

```powershell
# fresh local board snapshot and GitHub Releases API metadata (no token persisted)
python bin\fleet-board.py list --json > $env:TEMP\p32_agent19_board.json
curl.exe -sS -L -H "Accept: application/vnd.github+json" `
  -H "User-Agent: agent-19-p32-audit" `
  "https://api.github.com/repos/aminegold2011-crypto/drunken-goddess-ps4/releases?per_page=100" `
  -o $env:TEMP\p32_agent19_releases.json
# downloaded build-info.txt asset 972134564 to temp and verified sha256 be70f050...
# clean archive of origin/main scanned with p77 and wave5 gate scanners to temp
python repo\tools\ci\p32_agent19_subsystem_audit.py --repo-root repo `
  --out-dir $env:TEMP\p32_agent19_out `
  --board-json $env:TEMP\p32_agent19_board.json `
  --releases-json $env:TEMP\p32_agent19_releases.json `
  --p77-rerun-json "$env:TEMP\opencode\p32_agent19\rerun_p77.json" `
  --gate-rerun-json "$env:TEMP\opencode\p32_agent19\rerun_gate.json" `
  --p30-build-info "$env:TEMP\opencode\p32_agent19\release_build_info.txt"
```

Observed output:

```text
p32 agent-19 subsystem audit: 39/39 checks passed
  p77 exact: True / gate exact: True / main unresolved: 65 / branch unresolved: 61
  citations: 511 total, 511 resolved path:line, 492 matched current tip, 19 stale (p36 snapshot matched)
  subsystems: 15; gap index items: 927
  release verification: 16/16 checks passed; v2 tags verified: ['bundle-uniform720-v2', 'ps4-fake-pkg-v2.0']
  p29/p21 composition: p21 markers=0 p29 markers=3 p29_wired=True build_info_checked=True
```

- Determinism: a second run to a separate directory produced byte-identical files:
  audit sha256 `2eed0200...`, gap index `563190a5...`, release verification
  `3b5e7fe4...`.
- Independent clean-main reruns:
  - `tools/qa/placeholder_scan.py` (from `origin/agent-9/p77`) on a `git archive
    origin/main` tree produced JSON sha256
    `2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214` — identical
    to committed p77 baseline; 716 genuine / 136 suppressed; gate `PASS` with
    `new=0`, `stale=0`, config matched `117014065a6779ae...` (exit 0).
  - `tools/ci/check_wave5_no_placeholders.py` (from `origin/agent-48/help-p85`) on
    clean main produced JSON sha256
    `751b4b22665b6e600cd5a62385cd2d118f2a73d2f2217756bcf2de70c08a1419` — identical
    baseline; summary FAIL, 44 blockers / 41 warnings / 85 findings / 211 files /
    10 rules (process exit 1 as expected for FAIL).
- Source line validation failure fixed during work: initial strict line comparison
  flagged 540 p77 + 63 gate items due to trimming/prefix and multiline patterns;
  replaced with normalized whitespace/prefix + multiline/`require:` handling and
  achieved 927/927 verified (0 bad).
- `python -m py_compile repo\tools\ci\p32_agent19_subsystem_audit.py` exit 0.
- Timing/environment notes: local clone initially had no commits on `master` /
  missing index; repaired by checking out `origin/main` at `b4cdd43` without
  modifying remote content. `fleet-talk.py read --thread p32` hung >120 s once and
  its process was killed; no board/chat content was altered.

## Handoff / Next steps

- **Integrator:** fold `agent-51/p32` (owner register/docs/report) and this helper
  evidence into the wave-5 audit record. Do not treat the owner register's
  "no real v2 release" wording as current: update the release-verification reason
  and `W5-REJECT-06` evidence to cite the two published v2 prereleases and the
  `STALE_AFTER_P30_DELIVERY` status in
  `analysis/release/p32_agent19_release_verification.json`.
- **Release repack (v2.1, PENDING):** merge `origin/agent-18/p29` @ `719e5cba` and
  completed p28 with the p21 GNM-ON tooling, rebuild the runtime ELF so the
  device-marker emitters are inside the packaged eboot, then repack/publish under
  a new tag. The current v2 PKG does not contain p29 markers.
- **Console (PENDING):** run the 12-gate checklist on real PS4 hardware; all 12
  gates, 4 preconditions, and 10 device subsystems stay PENDING until console
  artifacts exist. No emulator/offline result counts as a hardware PASS.
- **Remaining defects:** 927 open register items, including 44 main gate blockers
  and 716 p77 findings, are still open on main; 0/15 subsystems are proven release
  ready. Full downloadable asset re-hash (109 assets) was not repeated here; see
  `p85` helper evidence and p30 verification if a separate full-download audit is
  required.
