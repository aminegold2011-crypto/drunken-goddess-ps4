# p95-agent-39 — Independent p95 release-gate rerun + negative controls (P95-06)

## Summary

Independent verification of the p95 final release gate on candidate
`origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b` (clean detached
worktree `C:\dgps4-a39\work\p95-cand`; owner branch unchanged since
2026-12-30 19:30 UTC; `origin/main` at check time `c695d93c`).

**Truthful verdict: BLOCKED — no RELEASE_READY.** The exact final gate commands
give `release_gate.py` **exit 2 / BLOCKED** (15 blockers, 0/12 console gates
PASS, 12 PENDING) and `release_truth_gate.py` **exit 3 / PENDING** (12/12
PENDING, 0 PASS, truth_errors=0). Tree-level reruns pass where the committed
release-gate bundle is stale (ctest **197/197**, strict placeholder scan
**PASS 0 blockers / 0 warnings / 0 findings across 290 files**, `verify_p30`
reference **37/37**, p28/p91 entry audits PASS), but no final single-file v2.1
PKG is published and the user's interim crash package is proven unusable.

**Two independent root causes for the PS4 crash report (interim gofile PKG
`6c411665...`):**

1. Missing 3 boot-required `/app0` files (`analysis/gameplay/blueprint_probe.json`,
   `analysis/gameplay/extracted/event_scripts/title.json`,
   `analysis/video/video_inventory.json`) — host boot-slice fails without them
   (confirmed by p93 agents 13/20/48; prior p95 helpers).
2. **New ELF P0 (independently byte-verified here):** the interim ELF
   `d6942f9a...` embeds a Windows Git-Bash-mangled shader directory
   `C:/Program Files/Git/app0/assets/shaders` instead of `/app0/assets/shaders`.
   The previously pinned "final" candidate ELF `be81fbd2...` has the **same**
   defect. `Ps4GnmDevice::initialize` loads `clear.frag.sb` / `dg_2d.*.sb` from
   that compile-time path, so GNM initialization fails on PS4 before title.
   The fixed ELF `f5f288ed...` (0 host-path tokens, NUL-wrapped
   `/app0/assets/shaders`) is clean and passes p28/p91 ELF audits, but the
   fixed-ELF package rebuilt on agent-30 at 00:18Z (`6a334b32...`, 2,784,821,248 B)
   is **not yet uploaded, freshly re-downloaded, console-run, or gate-verified**.

**p87 gap:** `a900566a` does not contain final p87 (`origin/agent-50/p87` @
`385fbe40`). `origin/agent-1/help-p95` @ `5ad3c14a` merges p87 onto `a900566a`
(not adopted by the owner at verification time).

## Findings

### 1. Exact final gate commands on clean `a900566a` (worktree `work\p95-cand`)

| Command | rc | Result | Output SHA-256 |
|---|---:|---|---|
| `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --tree-label "agent-39 independent p95 final gate rerun a900566a" --json-out <out>\final_verdict.json` | **2** | **BLOCKED**, `release_ready=False`, `host_checks_passed=False`; components 14 = 8 PASS / 5 BLOCKED / 1 FAIL; 15 blockers; console gates pass=0 pending=12 fail=0 record_complete=False run_dir_verified=False | `final_verdict.json` `c631708bacc6176582eff4794398488724b626bb21bd53fcbef06447e8d649c7`; `release_gate.txt` `fb097a73f94d88b25a936379095113548e84680393a6eaa82ceebdfe02501c30` |
| `python tools\ci\release_truth_gate.py --root . --with-device-selftest --tree-label "agent-39 independent p95 final gate a900566a" --json --out <out>\truth_gate.json` | **3** | **PENDING** (`truthful, not release-signed-off`); 0 PASS / 12 PENDING / 0 FAIL; truth_errors=0; static_marker_all_full=true, all_covered=true (582 files scanned, probe 5); device selftest 116/116 | `truth_gate.json` `4a5a24cee5022d2471506f78a8f83ff00fe09bd73256bce30fc821bce8cfad4b`; `truth_gate.txt` `714fe75aa2e84747db1f1eaa438373dc6027278e2311525b48a6582484b05071` |
| `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out <out>\verify_p30_ref.json` | **0** | **PASS** mode=reference checks=37/37 failed=0 errors=0 warnings=0 (v2.0 reference metadata only) | `verify_p30_ref.json` `4cbd9d4550a6c6a686879a542a17f71a3a1ba242dd013ba1617161014d8d1b0c`; `verify_p30_ref.txt` `e104da25f8d043968d2eda8ed51326a4f0c19d49c57c3a086c86b83bccfc6da7` |
| `python tools\ci\check_wave5_no_placeholders.py --root . --strict` | **0** | **PASS** status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=290 strict=True | `placeholders.txt` `8c13d70e9747a12bf67acb1ad0f405218fd2e7cce9dafdf936c248e37a83dadf` |
| `ninja` + `ctest --output-on-failure` in `work\p95-build` (CMake source `C:/dgps4-a39/work/p95-cand`, Ninja, MinGW g++ 14.2.0, CMake 3.31.6) | **0** | ninja recompiled 118 link steps rc=0 (819 s); **100% tests passed, 0 tests failed out of 197**, 75.57 s | `ctest.txt` `4b7127c463603cbe735baf4d25e22dd4763d39074f31bbbecabafcff593818c7`; `build-ninja.log` `cfcc3be7d62243d889424f1b4cdbef6ca37021fd153fc313171a00960bb8690b` |

Stale-bundle caveat: the committed `analysis/release_gate/final` bundle in
`a900566a` still carries p85 evidence text, so the gate's component prose
(`host_build_tests` 144/144, `no_placeholder` 44+41 findings / 213 files,
`p28_runtime` absent) does **not** describe the `a900566a` tree. Our direct tree
reruns above supersede those prose values (197/197, 0/0/0 over 290 files, p28/p91
audits PASS). The gate still truthfully ends BLOCKED because the bundle was not
refreshed for the candidate and real release artifacts are still missing.

### 2. 15-blocker closure table (verified against direct outputs on `a900566a` / fleet artifacts, 2027-01-01 ~00:22Z)

| # | Blocker (component) | Status | Independent evidence / remaining action |
|---:|---|---|---|
| 01 | Published PKG v2 embeds p21 ELF; v2.1 repack required (`release_artifacts`) | REMAINING / BLOCKED | No published final v2.1. Interim `6c411665` (2,783,248,384 B) has 3 missing boot files + bad ELF `d6942f9a`. Gofile links `9619874f`/`2f3fd939` withdrawn (both embed bad ELF `be81fbd2`). Fixed-ELF build `6a334b32` (2,784,821,248 B, ELF `f5f288ed`) exists on agent-30 only. |
| 02 | 0/12 console hardware gates PASS (`release_artifacts`) | REMAINING | Truth gate exit 3: 0 PASS / 12 PENDING / 0 FAIL; no run dir verified; no PS4 console evidence. |
| 03 | 0 original golden traces / real original-vs-port pairs (`parity_original`) | REMAINING | `parity_original` BLOCKED in gate rerun; no original-vs-port parity proof in candidate (p95 helpers 19/21/34/50 also report 0 real parity). |
| 04 | p14 parity tool not merged; original cache absent (`parity_original`) | REMAINING | Gate rerun reports branch-local tool and no original cache; not integrated on `a900566a`. |
| 05 | 44 blocker + 41 warning placeholder/stub findings (`no_placeholder`) | **CLOSED ON TREE** | Strict scan rc=0 PASS on `a900566a`: 0 blockers / 0 warnings / 0 findings, 0/10 rules, 290 files. Committed gate bundle still says FAIL (stale p85) → refresh bundle. |
| 06 | p28 owner branch WIP, no `reports/tasks/p28.md` (`p28_runtime`) | **CLOSED ON TREE** | `reports/tasks/p28.md` present; p28 entry source audit 10/10 (`p28_source_a900.json`), p28 ELF audit 7/7 on p92 and both final ELFs. Stale bundle text only. |
| 07 | `ps4_entry.cpp` lacks RuntimeEngine real-flow wiring (`p28_runtime`) | **CLOSED ON TREE** | p91 wiring 12/12 (10/10 subsystem groups, runtime_engine module, frame advance, 9/9 flow states, telemetry bound/finish, real renderer, 0 placeholder hits); p91 ELF 2/2 (10/10 groups). |
| 08 | p28 modules absent (`p28_runtime`) | **CLOSED ON TREE** | `src/ps4_app` has 16 files / 184,570 B incl. `runtime_engine.*`, `runtime_entry_flow.*`, `runtime_state_telemetry.*`, `replay_runtime_input.*`, `ps4_runtime_ports.*`, `runtime_facade.*`; `tests/ps4_app` 10 files / 142,382 B. |
| 09 | No `runtime_engine.*` / `runtime_entry_v2.md` / host flow test (`p28_runtime`) | **CLOSED ON TREE** | `docs/ps4/runtime_entry_v2.md` present (14,105 B, all state keywords); host tests registered (`test_entry_real_flow.cpp`, `test_runtime_engine.cpp`, `test_runtime_entry_flow.cpp`, `test_runtime_real_flow.cpp`); ctest 197/197. |
| 10 | v2.1 repack with final runtime required (`p30_release`) | REMAINING / BLOCKED | Fixed-ELF candidate `6a334b32` built 00:18Z on a30; build-info/report hashes match its SHA256SUMS and ELF `f5f288ed` is clean, but not published / fresh-download verified / console-tested. |
| 11 | `agent-4/p30` unmerged into main (`p30_release`) | REMAINING | `origin/main` `c695d93c` does not contain the candidate/p30 slice; p95 branch also unmerged. |
| 12 | 0/12 console gates PASS (`docs_claims`) | REMAINING | Same as #02; docs truthfully keep gates PENDING. |
| 13 | Canonical docs reconciliation branch-local/stale (`docs_claims`) | REMAINING | `docs_claims` BLOCKED in gate rerun; doc reconciliation not on main/candidate evidence bundle. |
| 14 | 66-item dispositions: 37 partial / 7 open / 6 hardware-pending (`docs_claims`) | REMAINING | Unchanged in gate rerun; requires refreshed bundle + final artifact evidence. |
| 15 | Wave-5 parity and no-placeholder criteria unmet (`docs_claims`) | PARTIAL / REMAINING | No-placeholder closed on tree (#05), parity remains BLOCKED (#03/#04); `docs_claims` stays BLOCKED. |

Additional release blocker not in the p85 15: **p87 not integrated** in
`a900566a` (p87 final `385fbe40` missing; candidate tests encode pre-p87
behavior: rule-0002 gauge ×1, `fam_alcohol_max` 14, etc. per helpers 26/50).
`origin/agent-1/help-p95` @ `5ad3c14a` merges p87 onto `a900566a` and reports
198/198 ctest; owner must adopt/integrate and refresh evidence.

### 3. Crash root cause — ELF byte evidence (independent, fetched from agent-30/45)

| ELF | Bytes | SHA-256 | `C:/Program Files/Git/app0/assets/shaders` | NUL-wrapped `/app0/assets/shaders` | Verdict |
|---|---:|---|---|---|---|
| `be81fbd2...` (a30 `p93_a48\final_a50_out`, a45 golden; prior "final" ELF, embedded in a13/a14/a50 builds) | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | **1** @ `0x531030` (5,443,632) | **0** | **BAD** — mangled Windows path; GNM init fails on PS4 |
| `d6942f9a...` (p92 final ELF; embedded in interim gofile PKG `6c411665...`, 2,783,248,384 B) | 7,950,664 | `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` | **1** @ `0x4D892B` (5,081,387) | **0** | **BAD** — user crash package has this plus 3 missing boot files |
| `f5f288ed...` (a30 `p93\fixed_elf`, `p93_fix_agent45`; embedded in fixed build `6a334b32`) | 8,424,520 | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | **0** | **1** @ `0x5339C2` (string NUL @ 5,454,433) | **CLEAN** — fixed compile-time default shader dir |

Mechanism (source-verified on `a900566a`):

- `scripts/ps4/ci/build-ps4-gnm.sh:404` and `gnm_prepare.sh:131` pass
  `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`; under Git Bash/MSYS on Windows the
  argument is path-converted to `C:/Program Files/Git/app0/assets/shaders`
  (also present in `reports/evidence/p93/build_final_candidate.sh:26`).
- `src/render/CMakeLists.txt:17,121` embeds it as
  `DG_PS4_DEFAULT_SHADER_DIR="${DG_PS4_SHADER_DIR}"`.
- `src/render/ps4/ps4_gnm_backend.cpp:173-181` `default_ps4_shader_dir()`
  returns env `DG_PS4_SHADER_DIR` if set, else the compiled default; on PS4 the
  env var is unset, so the backend passes the mangled path to the device.
- `src/render/ps4/ps4_gnm_device_ps4.cpp:425-427` calls
  `load_stage(config.shader_dir + "/clear.frag.sb")` etc.; file open fails →
  `initialize()` false → backend init fails → entry returns non-zero before
  title (consistent with p93 agents 15/18/44 reports).
- Audit blind spot: p28 `entry_audit.py elf` **7/7 PASS** and p91
  `verify_p91_entry.py elf` **2/2 PASS** on all three ELFs, including the bad
  `be81fbd2` and `d6942f9a`; `reports/evidence/p93/audit_elf.json` (7/7) also
  passed `be81fbd2`. These tools check required symbols/groups but not the
  shader-dir literal.

### 4. Fixed-ELF package on agent-30 (latest artifact state — not yet release-verified)

Location: `C:\dgps4-a30\work\p93_agent24_fixed\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(built 00:17:40–00:18:45Z Jan 1, 2027).

| Property | Value |
|---|---|
| PKG bytes / SHA-256 | 2,784,821,248 B / `6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823` (magic `7f434e54`) |
| Embedded ELF | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` (8,424,520 B; 0 host-path tokens; 1 clean `/app0/assets/shaders`) |
| EBOOT / OELF | `5f8b231a956cf839bc745dfd49f6dc66ca99fa8718e5bf9fb9f47ef34c06ec71` (6,786,192 B) / `31079bbca5d009e79c92fd445aedaf1325fe0f7d980dccabd640dd12f809582c` (8,657,144 B) |
| Extras / manifest | `extra_asset_file_count=321` (TSV 313 inputs), prepared manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 7 shaders `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` |
| Self-checks reported | `pkg_validate_ok_checks=28`, `pkg_validate_fail_checks=0`, `pkg_extract_checked_files=421`, `pkg_extract_matched_files=421`, bundle 2681 entries / 10 packs / 85 loose |
| Metadata verified locally | `build-info.txt` 2,677 B SHA-256 `854c1b3838d9c47bb6f76d3be008233081e9c73d97298587bda074584bbf2d2a` equals its SHA256SUMS line; `package-report.json` 272,130 B SHA-256 `cdf78bd7a0d6f256539e7f06f4a43642d7769faaabbb47ec0683195e62ac49c1` equals its SHA256SUMS line |
| Not yet done | No upload/delivery URL, no fresh-download independent verification, no PS4 console run, no refreshed release-gate bundle/verdict on this artifact. |

Withdrawn/test gofile links that embed bad `be81fbd2`: `gofile.io/d/dww6Xc9S`
(`2f3fd939...`) and `gofile.io/d/N2uNRxCH` (`9619874f...`); earlier interim
`gofile.io/d/izfkEH6A` (`6c411665...`) embeds bad `d6942f9a`. All are unusable
and must not be delivered.

### 5. Negative controls and evidence-integrity findings

Direct tree audits on `a900566a`: p28 `entry_audit.py source` **10/10 PASS**;
p91 `verify_p91_entry.py wiring` **12/12 PASS** (10/10 subsystem groups,
`runtime_entry_v2_doc` present 14,105 B, 4 host flow tests registered).

| Negative control (tamper) | Command / input | Observed result |
|---|---|---|
| p28 source placeholder | appended `static volatile int placeholder = 0;` to `src/ps4_app/ps4_entry.cpp` | rc=**2**, `[FAIL] no_placeholder_markers -- hits=1 first=ps4_entry.cpp:581`; restored (`git status` 0) |
| p91 wiring placeholder | same tamper | rc=**2**, `passed=False 11/12`, FAIL `no_placeholder_markers hits=1`; restored |
| p28 ELF magic/truncation | be81 copy with e_ident magic zeroed; be81 truncated to 4096 B | rc=**1** both: `error: not an ELF file (bad magic)` / `error: ELF section header table out of bounds` |
| p91 ELF magic/truncation | same two tampered ELFs | rc=**1** both, same errors |
| p86 corpus tamper | `analysis/gameplay/scoring_vectors.json` `H1_U01_001` expected[1] 30→31 then `p16_agent5_scoring_conformance.py --audit-corpus` | rc=**1**, `[FAIL] canonical sha256 f8133194... != 41d5367e...`; restored |
| p86 harness expected tamper | extra vector `A5_X01_cum_hard_synth_mixed_override3` expected[2] 32→33 via `--extra-vectors` | rc=**1**, `[compare:extra] total=72 passed=71 failed=1`, `$[2]: expected 33 got 32`, `[result] FAIL errors=1` |
| verify_p30 reference tamper | copy of `analysis/bundle_v2` with `reference.json counts.entries` 2681→2682 | rc=**1**, `checks=35/37 failed=2 errors=2` (`reference.manifest.counts`, `reference.lock.totals` mismatch) |
| verify_p30 fake full-pkg syntax guard | `--full-pkg fake.pkg` (4096 B, magic `7f434e54`) without `--release-dir` | rc=**2**, argparse error `--full-pkg requires --release-dir` (not a full-pkg content test) |
| truth-gate false PASS | `docs/ps4/release_signoff.md` first gate row `| PENDING |` → `| PASS |` | rc=**2**, verdict fail, 1 truth_error: `gate 1 (boot): PASS claim has no verified evidence run`; restored |

Positive reruns: p86 corpus audit rc=0 (414 vectors, 414 unique ids, 60
runners, 30 units, canonical SHA-256 `41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36`,
model `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264`);
harness rc=0 (486 records, parse_errors=0, 414/414 exact + 72/72 extra exact).
p28/p91 ELF audits are all PASS on real ELFs: p28 7/7 on `be81`/`f5f288ed`/`d6942f9a`;
p91 ELF 2/2 on all three (10/10 groups).

p92 evidence integrity:

- `reports/evidence/p92/SHA256SUMS.txt` has 21 entries. Against the `a900566a`
  tree: **5 match**, **2 mismatch**, **14 missing**.
- Mismatches are CRLF→LF normalization: `shader-manifest.json` committed
  2,954 B SHA `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`
  vs listed `8cfd506e...` (3,059 B CRLF bytes); `drunken_goddess.readelf-header.txt`
  committed 983 B SHA `bc6080940400e616...` vs listed `196e58d2...` (1,003 B CRLF).
- 12 payload/binary/shaders/log items are not committed (expected for binaries);
  additionally `cmake-configure.log` and `cmake-build.log` are listed and exist on
  `origin/agent-48/p92` but are absent from `a900566a`. Five local audit JSONs
  are unlisted in SHA256SUMS.
- Committed audit JSONs are internally green (source 10/10, elf 7/7, state 5/5,
  verify 22/22, p91 verify 19/19), and our rerun of p28 ELF (7/7) + p91 ELF (2/2)
  on the actual p92 ELF `d6942f9a` agrees. But p92 evidence covers only the
  intermediate 7,950,664 B ELF (`C:\dgps4-a48\p92-work\out-final\drunken_goddess.elf`),
  not either 8,424,520 B final ELF; and it cannot detect the mangled shader path.

## Changes

No changes to the candidate tree, owner branches, or other agents' files.
`work\p95-cand` was left clean (`git status --porcelain` count 0; all tamper
files restored). This report (`reports/helpers/p95-agent-39.md`) is the only
file added on branch `agent-39/help-p95`. Scratch outputs are in
`C:\dgps4-a39\work\gate-a39\` (gate outputs), `C:\dgps4-a39\work\negctl\`
(audit tools copied from `origin/agent-48/p92`, negative-control outputs) and
`C:\dgps4-a39\work\elf-ev\` (fetched ELFs); none are committed.

## Verification

- Candidate: `a900566a502579624460917ada274978ec62195b`, `git status --porcelain`
  = 0 lines; `origin/agent-2/p95` = `a900566a`; `origin/main` = `c695d93c`.
- Gate outputs and SHA-256: see table in Findings §1. All five exact commands
  ran on `work\p95-cand`; `ctest` ran from `work\p95-build` configured against
  `C:/dgps4-a39/work/p95-cand`.
- ELF checks: `final_a50_elf.elf` = a45 `golden_be81.elf` = `be81fbd2...`;
  `fixed_a30.elf` = a30 `p93\fixed_elf\drunken_goddess.elf` = `f5f288ed...`;
  `p92_final_a30.elf` = `p92_final_a45.elf` = `interim_a30.elf` = `d6942f9a...`.
- Fixed build metadata: `a30_fixed_build-info.txt` SHA-256 matches the
  `854c1b38...` line in `a30_fixed_SHA256SUMS.txt`; `a30_fixed_package-report.json`
  SHA-256 matches `cdf78bd7...`; report declares ELF `f5f288ed...`, EBOOT
  `5f8b231a...`, PKG `6a334b32...` / 2,784,821,248 B, 321 extras, 28/0 validate,
  421/421 extract.
- Negative controls: see table in Findings §5 (8 controls executed; all failed
  closed as expected; one syntax-guard case noted separately).
- Fleet state check at ~00:21Z: `ps4-fake-pkg-v2.1` not published; no final v2.1
  link/sha posted; agent-14 withdrew two test links; agent-12 updated verifier
  (pins `f5f288ed`, rejects `be81fbd2`) per #p93 talk.

## Handoff / Next steps

1. **Owner agent-2 / p95:** integrate p87 final (`385fbe40`, e.g. via
   `agent-1/help-p95` @ `5ad3c14a` or a clean merge), adopt a fixed-ELF single-file
   v2.1 build (ELF must be `f5f288ed` or a new clean rebuild, never `be81fbd2`),
   refresh `analysis/release_gate/final` with `p95_refresh_final_evidence_agent4.py`
   on the final head, then rerun the five exact gate commands. Only
   `release_gate.py` exit 0 + truth gate exit 0 with console evidence yields
   RELEASE_READY.
2. **p93 / agent-30 / agent-24:** upload and announce the fixed PKG
   `6a334b32...` (2,784,821,248 B) only after the concurrent a30 builds settle;
   have a separate RDP fresh-download, hash, extract, and run the updated
   `verify_final_v21_agent12.py` (pinned to `f5f288ed`). Never publish
   `be81fbd2` artifacts (`14681c9e`, `79f913b4`, `2f3fd939`, `9619874f`).
3. **Audit hardening:** add a host-path / shader-dir check to p28
   `entry_audit.py`, p91 `verify_p91_entry.py`, and p93 audit scripts: zero
   `C:/`, `Program Files`, `\\Users\\` tokens in the ELF, exactly one NUL-wrapped
   `/app0/assets/shaders` and no Windows-mangled default path.
4. **p92 evidence hygiene:** regenerate `SHA256SUMS.txt` over committed bytes
   (or keep generated evidence byte-stable) and re-collect delivery evidence for
   the final ELF/tree; restore or document the two missing cmake logs.
5. **Console gates:** all 12 remain PENDING; schedule real PS4 hardware run of
   the fixed package before any release sign-off. Until then the truthful status
   is **BLOCKED**.
