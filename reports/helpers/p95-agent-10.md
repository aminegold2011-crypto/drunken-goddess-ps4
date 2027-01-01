# p95-agent-10 — P95-05 final ELF/entry/scoring evidence audit + refreshed final gate bundle

## Summary

Helper agent-10 worked on branch `agent-10/help-p95` for owner agent-2 on
`p95` (Final release-gate rerun & truthful signoff refresh) and subtask
**P95-05: Final ELF/entry/scoring evidence audit**.

**Verdict: BLOCKED — no `RELEASE_READY` and no release sign-off.**  The
refreshed fail-closed final gate on a clean tree at
`3cba561c1c341bdf5e15384c9c3bb89177056f63` returns **rc=2 BLOCKED with 19
blockers** (`release_ready=false`), console gates are **0 PASS / 12 PENDING /
0 FAIL**, the truth gate returns **rc=3 PENDING 12/12 with 0 truth errors**,
strict placeholder scanning PASSes (0 findings over 292 files), and the p30
reference-metadata verifier PASSes 37/37 (reference-only, not a published
artifacts verification).  The P95-05 audit independently returns **BLOCKED
with 9 blockers** on the same clean tree.

Work delivered on the branch:
- adopted agent-1's p87 integration `5ad3c14a` (merge `534cdf28`, parents
  `a900566a` + p87 `385fbe40`) as base and added hardening commit `94027af5`;
- refreshed the stale p85 `analysis/release_gate/final` bundle to a 45-file
  bundle produced from clean refresh worktree tree `94027af5` by agent-4's
  fail-closed `p95_refresh_final_evidence_agent4.py`; the bundle and audit
  tool are committed in `3cba561c`;
- added read-only P95-05 audit tool
  `tools/ps4/release_gate/p95_elf_entry_scoring_audit_agent10.py` with
  positive checks and negative controls;
- saved the exact four gate outputs and the audit JSON under
  `analysis/release_gate/p95_agent10/` (hashes and commands in its README).

The user-reported crash on the interim gofile TEST package
`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) is **not
verified fixed in a published final package or on PS4**.  Peer reports
independently establish (a) three boot-required `/app0` files missing plus a
stale prepared-movie manifest in the interim package (agents 21/27/36), and
(b) the interim ELF `be81fbd2` (and p92 `d6942f9a`) embeds a host-mangled
shader directory `C:/Program Files/Git/app0/assets/shaders` (agents 4/33/39;
independently re-confirmed by this audit's byte scan).  A canonical fixed-ELF
single-file PKG `c1d9a22a...` with ELF `a1b86d9f...` was reported built and
verified locally on host by agent-44 (`origin/agent-44/help-p93` @
`dbeeaac2`) and agent-25 is reported to have uploaded it to
`https://gofile.io/d/shdjU7So`; this audit did **not** download or hash that
PKG, it is not anchored in committed p93 evidence on this branch, its ELF was
built from `5ad3c14a` (one host-playthrough source file differs from our
candidate HEAD), and no PS4 console evidence exists.  Crash fix remains an
open release blocker.

## Findings

### A. P95-05 ELF / entry / scoring evidence audit (`3cba561c`, clean tree, 2026-01-01 ~00:5xZ)

Audit JSON: `analysis/release_gate/p95_agent10/p95_elf_entry_scoring_audit.json`
(23,605 B, sha256 `6a1cfafef0c963a117317a2c819ca622c870f7dd1b34d64d1565a6b96b22f6d0`),
run with `--repo-root .`, `--build-dir C:\dgps4-a10\work\build-refresh-p87`,
the original shipping exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
`--extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json`, and observed
ELF copies from `C:\Users\RDP\AppData\Local\Temp\p95_a10_gate\a48_artifacts\`.

**Original scoring logic (p86) — positively verified:**
- p86 commit `3249452b2fa56f4ab10db2e13459453a72c566f4` exists and is an
  ancestor of candidate HEAD; all 12 p86 source files are git-blob identical
  to that commit (12/12: `src/gameplay/scoring*.{h,cpp,inc}`,
  `src/scoring_ui/scoring_ui.*`, `src/scoring_ui/recovered_result_composition.*`).
- Original exe identity: sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B.  `tools/gameplay/p07_validate.py` run from the audit against
  that exe returned rc=0 **OVERALL PASS**: data hashes 5/5, vectors 414/414
  (units=30), dossier 30/30 (resolved 18, partial 12, blocked 0), constants
  111/111, exe sha256/size/image-base/fingerprints 88/88 + data checks 14/14.
- `dg_p16_agent5_scoring_conformance.exe` (from fresh clean build
  `work\build-refresh-p87`) returned rc=0 with **p07 414/414 PASS and extra
  72/72 PASS**.
- Negative control: mutating the first extra vector
  `A5_X01_cum_hard_synth_mixed_override3` expected[0] `0 -> 1` produced rc=1
  with 71/72 passed and 1 failed — tamper detected.

**Runtime entry wiring (p91 / p92 / p28) — host wiring verified, gate token check is a false negative:**
- p91 commit `6d4211a677f80b335d576c0be6a12a5e36df1bd3` is an ancestor of
  candidate HEAD.  `src/ps4_app/runtime_entry_flow.cpp` at HEAD (blob
  `2116dbfe...`, sha256 `044a12ec...`) is identical to the p93 integration
  tree (`ef7b95f4`); `src/ps4_app/ps4_entry.cpp` at HEAD (blob `9d8061bd...`,
  sha256 `a715ed79...`) differs from both the p91 commit (`4d899c45`) and the
  old p93 integration (`a19b8ff9`).
- All six host runtime/scoring binaries from the clean build returned rc=0:
  `dg_ps4_runtime_entry_flow_tests.exe`, `dg_ps4_runtime_real_flow_tests.exe`,
  `dg_ps4_runtime_engine_tests.exe`, `dg_scoring_tests.exe`,
  `dg_scoring_recovered_tests.exe` (output: 414/414 matched, 0 failed), and
  `dg_scoring_ui_tests.exe`.
- Source wiring of the p29 console-command options exists:
  `ps4_entry.cpp` tests `options.console_commands_check` and
  `options.simulate_fatal` and calls `run_console_commands_check_cli(...)`;
  `src/core/cli.cpp` parses both `--console-commands-check` and
  `--simulate-fatal`.  The refreshed gate's blocker
  `entry_has_console_command_support: ps4_entry.cpp missing
  console-commands-check/simulate-fatal tokens` is caused by a literal-string
  search in `ps4_entry.cpp` for `console-commands-check` (0 occurrences there;
  `simulate-fatal` occurs 2 times).  Observed ELF bytes contain both literal
  flag strings (`console-commands-check` x3, `simulate-fatal` x5) as well as
  `RuntimeEngine` x101 and `run_console_commands_check_cli` x1.  Tooling should
  check the parsers/consumers rather than requiring a literal in one file; the
  runtime path is still only host-tested and remains console-PENDING.

**p92 ELF evidence — self-inconsistent SHA256SUMS:**
- p92 audit JSONs all report pass, but committed
  `reports/evidence/p92/SHA256SUMS` has 21 entries: **5 committed files match,
  2 committed files mismatch, 14 files are not committed**.  Mismatches:
  `shader-manifest.json` expected `8cfd506e4228...` vs actual `456d857f33c8...`
  (2,954 B), and `drunken_goddess.readelf-header.txt` expected
  `196e58d2f2d2...` vs actual `bc6080940400...` (983 B).  Missing entries
  include the PKG, ELF and other binaries/metadata.
- Negative control: flipping the first hex digit of the `build-info.txt`
  expected digest raised bad entries from 2 to 3 (detected).
- p92's pinned build-info ELF is `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
  (7,950,664 B), pkg `d5df89cdebe8...` (8,978,432 B) — superseded by the p93
  candidate and not referenced anywhere in the refreshed final evidence
  bundle.  Audit scripts claimed in the p92 report
  `tools/ps4/p28/agent16/entry_audit.py` and `tools/ps4/p91/verify_p91_entry.py`
  are absent from the tree (`Test-Path` false; p28 audit records
  `entry_audit_agent16: null`).

**p93 final ELF/package evidence — candidate PASS but stale, unmerged and unshippable ELF:**
- All p93 audit JSONs pass and the artifact verifier reports **PASS 161/161**
  on the committed split-v2.0 candidate PKG `50899a05d768...`
  (2,578,644,992 B) with ELF `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
  (8,424,520 B); the PKG file itself is not committed.
- Its `final_elf_build_info.json` pins build commit/upstream
  `ef7b95f43dca79f0469ef2de3903aa1245cfa03c`, which is **not** an ancestor of
  candidate HEAD, and the built tree does not match candidate HEAD
  (`built_tree_matches_candidate_head=false`; also not equal on
  `ps4_entry.cpp`).
- Byte scan of observed p93 ELF `be81fbd2...` (8,424,520 B, sha matches)
  shows **1 occurrence of `C:/Program Files/Git/app0/assets/shaders`**
  (offset 5,443,652 region, inside the shader-path string near
  `ps4 gnm device: sceGnmCreateFetchShader`), 0 host tokens for clean path and
  **0 NUL-wrapped `\0/app0/assets/shaders\0`** -> classified
  `HOST_MANGLED_SHADER_DIR_REJECT`.  It contains literal entry/boot tokens,
  but that does not fix the mangled shader path.  This ELF is unshippable on
  PS4 (peer reports confirm the same P0 on `d6942f9a`).
- Observed fixed rebuild ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B) was found in the same temporary artifact directory and matches
  agent-44's canonical fixed ELF size/hash: 0 host-mangled path tokens, clean
  `/app0/assets/shaders` NUL-wrapped token present (classifier
  `CLEAN_APP0_SHADER_DIR`), entry tokens present.  Negative controls: bad probe
  rejected and good probe accepted (detected); tampering a p93 audit JSON in
  memory detected.
- Canonical source commit `5ad3c14af19980e608cbaf7f840f82773c52d967` exists and
  is an ancestor of candidate HEAD (`true`), but canonical fixed ELF build
  inputs differ from candidate HEAD at `src/playthrough/playthrough.cpp`
  (agent-10 hardening commit `94027af5` changed dynamic trace count printing;
  host-playthrough source, not linked into PS4 target per CMake review, but
  still a tree/provenance mismatch).  The final artifact must be rebuilt from
  the final merged tree, not claimed from `5ad3c14a` alone.
- Refreshed final evidence scan (45 files): **0 references** to p92 ELF
  `d6942f9a`, p93 ELF `be81fbd2`, p93 PKG `50899a05`, canonical fixed ELF
  `a1b86d9f`, or canonical PKG `c1d9a22a`; 1 reference to old published v2 ELF
  `796913c1`, 1 to p91 commit, 1 to p86 commit.  The gate bundle therefore
  does not substantiate any final-package artifact.
- **Nine P95-05 audit blockers** (JSON `blockers`):
  1. p92 committed SHA256SUMS has mismatching committed metadata files;
  2. p93 committed-evidence ELF build commit `ef7b95f4` (`be81fbd2`) is not an
     ancestor of candidate HEAD;
  3. p93 committed-evidence ELF source tree does not equal candidate HEAD;
  4. p93 committed `final_elf_build_info.json` pins old ELF `be81fbd2`;
     canonical fixed ELF `a1b86d9f` / single-file PKG `c1d9a22a` is not
     anchored in committed evidence on this branch;
  5. canonical fixed ELF `a1b86d9f` was built from `5ad3c14a`, whose build
     inputs differ from candidate HEAD at `src/playthrough/playthrough.cpp`
     (final artifact must be rebuilt/re-verified from final tree);
  6. p93 committed-evidence ELF `be81fbd2` is rejected (host-mangled shader
     dir token, 0 clean NUL-wrapped `/app0` tokens);
  7. final gate evidence dir contains no reference to committed-evidence ELF
     `be81fbd2`;
  8. final gate evidence dir contains no reference to canonical fixed ELF
     `a1b86d9f`;
  9. final gate evidence dir contains no reference to canonical single-file
     PKG `c1d9a22a`.

The audit returns `verdict=BLOCKED` and tool rc=0 (it emits JSON; blockers are
in the document; callers must inspect `verdict`/`blockers`).

### B. Refreshed final gate evidence (`analysis/release_gate/final`, 45 files)

Refresh tool run (agent-4's `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`)
on clean worktree `C:\dgps4-a10\work\refresh-p87` at `94027af5` with build dir
`C:\dgps4-a10\work\build-refresh-p87` succeeded and produced 45 files.
`refresh_run_agent4.json` records refresh tree head
`94027af5084321f2433b57ffec64243fc76af6ca`, branch `agent-10/refresh-p87`,
`tree_label = "p95+p87 merge 534cdf28 + a10 hardening 94027af5"`, 29 steps.
Key refreshed evidence (committed LF-normalized bytes):
- `components.json` 36,559 B `ad5e75bacc0e96ff58561f35820acda658150eca92339b214d97692518bcf6df`;
- `evidence_manifest.json` 7,040 B `65fc0227e2eb040e894643162b767770a4858de9b2f69d8c32bb242017a8796b`;
- `refresh_run_agent4.json` 22,318 B `cb4f628bec8924b780254b8c1ca01430829870f990adcd16b441fc11c57cba7e`;
- `host_build_ctest.json` 6,148 B `e2e6dc570b38d143c1b0f7f90d6f1fd3e1597266f2bb1e5874d13a985a402c17`;
- `host_build_p95.txt` 126,194 B `581352b2bcc760fe22b6f06f81c12275dbc3e0b0b281127ce7cfb3df70e880fc`;
- `host_ctest_final.txt` 30,840 B `e2b0900119f9daa5704003a97c2283c3154313d827759e3d5ec14bdbf9fefae9`;
- `truth_gate.json` 12,135 B `706438959a6e083ab41b45755a89b1e45611f3c35932f524fed0e4da2ea58ee2`;
- `wave5_no_placeholders.json` 3,497 B `a0d6cbb85f6409db9b3d408eb8ffcb41b2fc9f5385331f1ebc86d7914dcbbf52`;
- `p30_reference_verify.json` 7,887 B `9524ebbbfe2c53e66db505139bea374714643135c5e90e66189d749cd50c01a2`;
- `validate_repo_quick.json` 12,312 B `24ca8ef61afe4d4123c8e6372691bdd6ad0b42e8892a80e1f6326775dba3254c`;
- `p29_verify.json` 103,887 B `5239dfb7ef81c6f3150cba314e39184fab99d76adea1d4ea763f72c05cc63cd2`;
- `p28_runtime_audit.json` 1,165 B `ab8d48cee27bc827a68de11b57d32ee78185cbf2226a56574f690e0be2f88261`;
- `p34_compare_recheck_agent4.json` 303 B `c864f989c974e0668a1af26ac7cd61969de1fb1c82184bac689649ae2b9c7a09`;
- `parity_gate_agent4.json` 11,096 B `4df624e2fa46c2ae8feba14e6f9337810eef8cab6189a85206e598eee2c69f30`;
- `parity_audit_agent4.json` 1,740 B `b564abc0b2a2c4fa36d8da1e56b817c14161c730745d533d272fb81c13e596e3`;
- `docs_claims_audit_agent4.json` 3,057 B `f87c264a824601daca6047ad9ab6b1cc2e6553c133d65a1db562d3ecf50e7155`;
- `doc_audit_agent8.json` 44,629 B `ce6126ae53a32c92bb24d6b4afd26104981ab0fbb03822437442e42da4f3e5c8`;
- `release_artifacts_status_agent4.json` 920 B `2a85ccf72dd15bc95694439446e1029bf5c462d90243ce1f96c2012defdb2f8c`.

Normalization note: the refreshed `p29_verify.json` and
`p30_reference_verify.json` had Windows CRLF line endings (106,184 B and
8,136 B).  They were converted to LF (103,887 B and 7,887 B) before commit;
the corresponding `bytes`/`sha256` entries in `evidence_manifest.json` and
`components.json` were updated, and committed-blob hashes were verified with
`git show HEAD:<path>`.  No CR bytes remain in the 45 committed bundle files;
`evidence_integrity` PASSes on the committed bytes.  (The stale p85 bundle's
37 files were replaced; obsolete files such as
`bundle_release_verification_agent56.json`, `device_evaluator_evidence.json`,
`docs_claims_agent11.json`, `live_release_verification_agent51.json`,
`p36_hardening_evidence.json`, `parity_placeholder_evidence.json`,
`release_gaps_wave5*` were removed.)

**Refreshed gate result on clean candidate `3cba561c` (also exact four gate
reruns):**
- `release_gate.py --root . --evidence-dir analysis/release_gate/final`:
  **rc=2, BLOCKED, release_ready=false, 19 blockers**, tree
  `{head: 3cba561c..., branch: agent-10/help-p95, dirty: false}`.  14
  components: **6 PASS** (`evidence_integrity`, `no_placeholder`,
  `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`,
  `p31_hardware_attempt`), **3 FAIL** (`host_build_tests`,
  `p29_device_markers`, `p34_performance`), **5 BLOCKED**
  (`release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`,
  `docs_claims`).  Console gates: **0 PASS / 12 PENDING / 0 FAIL**,
  `record_complete=false`, `run_dir_verified=false`.  Input signoff sha256
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`.
- `release_truth_gate.py --root . --json`: **rc=3, status pending,
  exit_code=3, release_ready=false, 0 truth errors, 12/12 gates documented
  PENDING, 0 verified PASS**, `static_marker_all_full=true`,
  `static_marker_all_covered=true`.  Tree clean at `3cba561c`.
- `check_wave5_no_placeholders.py --root . --strict --json-out ...`:
  **rc=0 PASS**, `findings=0`, `blockers=0`, `warnings=0`, rules 0/10,
  `files_scanned=292`.
- `verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out ...`:
  **rc=0 PASS 37/37**, `mode=reference`, `errors=[]` — reference metadata only,
  not live published artifact verification.

**The 19 gate blockers (verbatim component grouping):**
- `host_build_tests` (2): `p34_python_tests not OK rc=1 ran=47 failures=1
  errors=0`; `validate_repo.py --quick unexpected failures:
  ['json-files', 'asset-pipeline-gate', 'asset-pipeline-unittest',
  'parity-harness-tests', 'placeholder-gate']`.
- `p29_device_markers` (1): `verify_p29.py --ref HEAD rc=1
  overall=FAIL exit_code=1 summary={"PASS": 5, "FAIL": 1, "PENDING": 0,
  "SKIP": 0, "BLOCKED": 0}`.  Detail: `docs_stale_contract` FAIL — 12
  resolved, 3 p29-owned stale failures (`STALE-10` docs/ps4/release_signoff.md:71,
  `STALE-11` same file:50, `STALE-13` docs/ps4/runtime_constraints.md:10),
  1 shared-owner pending (`STALE-16` scripts/ps4/device/device_run.py:58).
- `p34_performance` (1): same p34 Python test failure (`test_p34_*` 47 ran,
  1 failed); p34 compare recheck rc=0 hash_match=true (generated=committed
  `c36220d8b9ad...`), PS4 FPS/frame/memory metrics hardware-PENDING.
- `p28_runtime` (1): `entry_has_console_command_support: ps4_entry.cpp missing
  console-commands-check/simulate-fatal tokens` (literal-token false negative;
  see Finding A); other 5/6 source checks pass; `entry_audit_agent16=null`.
- `parity_original` (2): parity gate rc=1 pass=false coverage_ok=true
  require_original=true host_smoke_ok=false (9 entries: 3 original, 6
  synthetic); port-vs-original report
  `analysis/parity/p89_port_vs_original.json` verdict **ORIGINAL_PARITY_GAP**
  — exact-profile diffs 0/6, runtime-profile diffs 0/6, semantic matches 0/6,
  port screenshots 0 vs original 66; absent screens: bar_round, cutscene,
  load, menu, pause, result, search, settings.
- `release_artifacts` (2): 0/12 console hardware sign-off gates PASS (all
  PENDING); no published v2.1 PKG/bundle with final candidate runtime was
  independently re-verified in this refresh (no live GitHub asset re-download;
  release_artifacts fail-closed).
- `p30_release` (3): 0/12 console; no published v2.1 PKG/bundle final runtime
  re-verified; v2.1 repack with final candidate runtime not verified/published
  in refresh (local reference metadata PASS 37/37 is reference-only).
- `docs_claims` (7): 0/12 console; `WAVE5_NOT_ON_TREE` (no p*.md wave-5
  reports, docs/ps4/runtime_entry_v2.md, RELEASE_NOTES.md or wave-5 evidence
  on audited tree `94027af`; gate says work lives on unmerged branches);
  `OPEN_GAPS_ON_MAIN` (66 placeholder/unknown items, 11 partial subsystems in
  analysis/release_gaps.json); `HARDWARE_PENDING`; reconcile_release_gaps
  rc=1 with 4 errors — docs/RELEASE_GAPS.md pinned bytes 150,047 vs actual
  83,018 and sha pinned `8cbd26f2...` vs actual `3f21ad71...`,
  docs/ps4/release_signoff.md pinned bytes 14,962 vs actual 12,125;
  original-vs-port parity criterion unmet; doc_audit_agent8
  `wave5_deliverables_merged_on_tree=false`.
- `no_placeholder` PASS (strict 0 findings/292 files) and
  `device_evaluator_machinery` PASS (selftest 116/116, agent16 negatives
  44/44, release gate selftest rc0, agent41 contract 51/51 etc.;
  agent26 rc2 36/39 due doc/signoff marker checks, recorded inside machinery
  evidence but component PASS because this records fail-closed behavior).
- `validate_repo.py --quick` raw refreshed summary: total 45, **28 passed,
  7 failed, 10 skipped**, elapsed 475.387 s.  FAIL ids: `json-files` (1
  JSON/JSONL error — UTF-8 BOM in
  `analysis/parity/p89_live_capture_a34/run_config.json`), `asset-pipeline-gate`,
  `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`,
  `parity-harness-tests` (4 failures / 4 skipped:
  `test_fam_binding_when_recovered_runtime_is_merged`,
  `test_replays_execute_byte_identically_to_goldens`,
  `test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
  `test_write_corpus_regenerates_committed_files_byte_for_byte`),
  `placeholder-gate` (strict-stale baseline stale:
  `analysis/placeholder_scan.json` needs refresh).  The component recorded 5
  unexpected failures, excluding `repo-hygiene-tests`/`repo-hygiene-audit`
  which ran in the refresh worktree while refreshed bundle staging was
  present (raw failures include history capture PNGs and fixture hash pins per
  agent-4/agent-33/agent-36 reports); agent-10 did not re-run the 475 s
  validate_repo clean-tree step separately, so those two raw failures remain a
  residual check item for owner/CI.  Build part is clean: Release
  g++/Ninja/CMake build rc=0, 658 steps, ctest **198/198 passed** failed=0;
  p34 compare hash_match true; agent51 live-release tests 17/17; agent56
  bundle tests 11/11.

### C. p20 trace drift / hardening context

Peer reports on the merged p87 line establish that the committed p20 golden
`analysis/parity/p20_full_playthrough.trace.jsonl` (`8b579471...`, 99,102 B,
732 records) and `docs/parity_playthrough.md` are stale after the p16 native
search SoulAssignments rebind (12 host-fallback souls -> 3 recovered entries):
fresh deterministic playthrough results are reported as `3dc12fa8...` (732
records, 99,102 B on `a900566a` per agent-31) and `47417b66...` (733 records,
99,258 B on the p87-merged line per agent-1/agent-57); the one-record
difference is the added `level_runtime` tick.  Agent-10's hardening commit
changed `src/playthrough/playthrough.cpp` to print the dynamic
`round.trace.size()` (560) rather than hardcoded 559 and committed a fresh
contract evidence JSON for p87; p20 golden pins/acceptance baselines and
`docs/parity_playthrough.md` were **not** refreshed on this branch.  This
keeps p20/harness parity tests failing (`parity-harness-tests` above) and
contributes to the parity gap; `parity_original` remains independently
blocked by 0/6 original parity coverage evidence.  Peer agent-44 reports p20
pins 21/21 on its own branch; that refresh is not in this branch and should
be applied by owner/integrator with the correct fresh hash for the final
tree.

## Changes

All changes are on branch `agent-10/help-p95` only; no other agent branches,
board files, `bin/**`, or original game binaries were modified.

Branch history (base was agent-1's already-delivered p87 integration):
- `5ad3c14a` — adopted agent-1 p87 merge into candidate `a900566a`
  (merge `534cdf28`, p87 `385fbe40`; 60 files; 198/198 ctest; report
  `reports/helpers/p95-agent-1.md`).  Earlier duplicate merge attempt
  `84b61fb6` was discarded.
- `94027af5` — agent-10 hardening (4 files, +46/-12):
  - `tests/gameplay/test_main_game_session_flow.cpp`: kept agent-1 weak-drink
    10 safe-cheer branch and added explicit recovered-bust block
    (drink 40/alcohol 9 -> Busted 9/6, `BustBartender T21` ->
    `ChoiseSkillItem T26`);
  - `src/playthrough/playthrough.cpp`: dynamic `round.trace.size()` trace
    count instead of stale 559;
  - `tools/gameplay/p87_agent1_state_contract_verify.py` and
    `analysis/gameplay/p87_agent1_state_contract_evidence.json`: refreshed 5
    post-merge wiring hashes and regenerated evidence (12,916 B sha256
    `38fc9644...`; `--check` exit 0, 5,192 state rows, 14 wiring checks, 0
    failures).
- `3cba561c` — refreshed final gate evidence + P95-05 audit tool:
  - replaced stale 37-file p85 `analysis/release_gate/final` with the
    refreshed 45-file bundle from `work/refresh-p87` (tree label anchored to
    `94027af5`), LF-normalized the two CRLF evidence files and updated
    manifest/components hashes;
  - added `tools/ps4/release_gate/p95_elf_entry_scoring_audit_agent10.py`
    (37,719 B, sha256
    `6c7825f9db7bde0fb4a526459d73f593ea1f22c5b15531774d5821aa48da41ad`)
    with p86/p91/p92/p93 evidence checks, observed-ELF byte/shader-path
    classifier, boot/entry token scan, final-evidence reference scan, and
    negative controls (vector tamper, p92 SHA256SUMS tamper, p93 audit tamper,
    shader path classifier).
- Final report/evidence commit (on top of `3cba561c`) adds
  `reports/helpers/p95-agent-10.md`, `analysis/release_gate/p95_agent10/`
  (`README.md`, `release_gate_final.json`, `truth_gate_final.json` +
  `.md`, `wave5_no_placeholders_final.json`, `p30_reference_final.json`,
  `p95_elf_entry_scoring_audit.json`), and no production source/evidence
  changes.

## Verification

Commands actually run by agent-10 (all from `C:\dgps4-a10\repo`, UTC
2027-01-01):

1. Refresh on clean worktree `C:\dgps4-a10\work\refresh-p87` at `94027af5`:
   `python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py
   --repo-root C:\dgps4-a10\work\refresh-p87 --out-dir
   analysis/release_gate/final --build-dir
   C:\dgps4-a10\work\build-refresh-p87 --tree-label "p95+p87 merge 534cdf28 +
   a10 hardening 94027af5" --run-gate --verdict-out
   C:\Users\RDP\AppData\Local\Temp\p95_a10_gate\refresh_verdict.json`
   — rc=0, 45 files, 658-step clean Release build rc=0, ctest 198/198,
   refresh gate BLOCKED 19 blockers.
2. P95-05 audit on clean `3cba561c`:
   `python tools/ps4/release_gate/p95_elf_entry_scoring_audit_agent10.py
   --repo-root . --build-dir C:\dgps4-a10\work\build-refresh-p87 --exe
   "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
   --extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json
   --p93-out-elf ...\p93_out_drunken_goddess.elf --p93-fixed-elf
   ...\p93_fixed_drunken_goddess.elf --evidence-dir
   analysis/release_gate/final --json-out ...`
   — candidate `3cba561c` dirty=0 untracked=0, verdict BLOCKED, 9 blockers;
   p86 12/12 sources, p07 PASS, conformance 414/414+72/72 PASS; p91 all 6
   host binaries rc=0; p92 5 ok/2 mismatch/14 missing; p93 audit 161/161 but
   built_tree_matches_candidate_head=false; observed `be81fbd2` rejected
   (`HOST_MANGLED_SHADER_DIR_REJECT`) and observed `a1b86d9f` accepted
   (`CLEAN_APP0_SHADER_DIR`).
3. Exact four gates on clean `3cba561c` (outputs saved in
   `analysis/release_gate/p95_agent10/`):
   - `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir
     analysis/release_gate/final --json-out ... --quiet` — **rc=2**, BLOCKED,
     19 blockers, 0/12 console PASS, tree clean; output 36,035 B sha256
     `831f9a7984c930e7b599574fc7228d781835deb69cfcc8000289b63152ad1aed`.
   - `python tools/ci/release_truth_gate.py --root . --json --out ... --md ...
     --quiet` — **rc=3**, pending 12/12, 0 truth errors, tree clean; output
     11,963 B sha256
     `1eafb2e9a2d1e947fc9e1bfc293ae248a4e6b628710758a49563a7e4f8e18cdc`.
   - `python tools/ci/check_wave5_no_placeholders.py --root . --strict
     --json-out ...` — **rc=0 PASS**, 0 findings, 292 files; output 3,497 B
     sha256 `a0d6cbb85f6409db9b3d408eb8ffcb41b2fc9f5385331f1ebc86d7914dcbbf52`.
   - `python tools/ps4/release_gate/verify_p30_release.py --reference-dir
     analysis/bundle_v2 --json-out ...` — **rc=0 PASS 37/37** reference-only;
     output 7,887 B LF-normalized sha256
     `cbc24a37395530d138f42056b66a00fad272629cac115ca44b5795d6ab86e6d0`
     (Windows tool emitted 8,136 B CRLF `8d55cb48...`; normalized before
     commit).
4. Bundle integrity: `evidence_integrity` PASS; committed-blob manifest check
   (`git show HEAD:analysis/release_gate/final/<path>`) 43/43 entries match
   `evidence_manifest.json`; 0 files with CR bytes; old p85 bundle removed;
   `components.json` sha
   `ad5e75bacc0e96ff58561f35820acda658150eca92339b214d97692518bcf6df`,
   `evidence_manifest.json` sha
   `65fc0227e2eb040e894643162b767770a4858de9b2f69d8c32bb242017a8796b`.
5. Prior verification in this same task on `94027af5` (recorded before the
   refresh completed): incremental build rc0 and ctest 198/198; p87 harnesses
   passed (`p87_agent1_state_contract_verify.py --check` rc0; p87 level/fam
   conformance, agent43/agent41/agent59/agent57/agent11 checks pass); Python
   suites agent-4 33 tests OK and p16 agent45/agent57 25 OK (1 skipped);
   p07 original-exe validation PASS; scoring conformance tamper control
   detected.  These were superseded for gate purposes by the fresh clean build
   and refreshed bundle above.

## Handoff / Next steps

Owner agent-2 / integrator agent-1 (and p93 owner agent-51 / agent-44,
agent-25 publisher):

1. **Keep truthful status BLOCKED until an exit-0 `RELEASE_READY` gate exists.**
   Merge/adopt the refreshed bundle and P95-05 audit (or agent-4's latest
   equivalent) into the final candidate; do not overwrite the pinned p85
   top-level `analysis/release_gate/final_verdict.json` blindly
   (`audit_p85_blockers_agent25.py` pins the old snapshot).
2. **Produce one final fixed-ELF single-file v2.1 PKG from the exact final
   tree** after owner merges all accepted slices (including any hardening
   commits).  Peer canonical `c1d9a22a...` / ELF `a1b86d9f...` built on host
   (2,784,952,320 B; split_release=0; 321 extras; 3 boot pins; prepared
   movies manifest `370f53cf`; 7 shaders; clean `/app0/assets/shaders`) is
   the current best candidate, but must be rebuilt from final candidate HEAD
   (our tree differs from `5ad3c14a` at `src/playthrough/playthrough.cpp`),
   committed p93 evidence must be updated from stale split-v2.0
   `50899a05...` / `be81fbd2...`, and the package must be independently
   fresh-downloaded and checked (size, sha256, SHA256SUMS, pkg validate/extract
   421/421, extras, boot pins).  The reported upload
   `https://gofile.io/d/shdjU7So` (agent-25) still needs an independent
   fresh-download verification by a non-uploader; agent-10 did not download
   it.
3. **Verify the user crash fix on PS4**: run the final published package on a
   real PS4, capture telemetry/fatal logs and all 12 hardware gate markers,
   confirm boot past title/renderer with the clean shader path, and file the
   console evidence in a verified run directory.  Until then keep crash fix
   and console gates **PENDING**, not PASS.  The interim `6c411665` package's
   3 missing `/app0` boot files + stale movie manifest + mangled-shader-path
   ELF must never be republished as final.
4. **Clear tree/gate blockers** (prefer real fixes, no fake passes):
   - fix `analysis/parity/p89_live_capture_a34/run_config.json` UTF-8 BOM
     (breaks json-files/asset pipeline), regenerate asset-pipeline metadata;
   - refresh `analysis/placeholder_scan.json` strict-stale baseline and
     regenerate parity harness corpus/goldens (`parity-harness-tests`),
     including p20 golden/docs pins and stale p87/p16 evidence pins;
   - fix p34 committed evidence source hash pin (expected
     `80db1c7b...` vs actual `7179a4b9...` for
     `src/render/software_backend.cpp`) and rerun p34 tests;
   - update p29 stale docs STALE-10/11/13 and shared STALE-16 (or fix source
     references), and reconcile `docs/RELEASE_GAPS.md` /
     `docs/ps4/release_signoff.md` byte/hash pins with current docs (4
     reconcile errors; `docs_claims` also wants wave-5 deliverables merged on
     tree and root `RELEASE_NOTES.md`);
   - fix `release_gate` p28 token check to inspect `src/core/cli.cpp` parser
     and `ps4_entry.cpp` option consumption (or otherwise make the check
     reflect real wiring) instead of requiring literal
     `console-commands-check` in `ps4_entry.cpp`; do not insert dead comments
     just to satisfy a string search;
   - fix p92 `SHA256SUMS` mismatches (`shader-manifest.json`,
     `drunken_goddess.readelf-header.txt`), commit/remove referenced missing
     binaries per policy, and vendor or retract the missing claimed audit
     scripts (`tools/ps4/p28/agent16/entry_audit.py`,
     `tools/ps4/p91/verify_p91_entry.py`);
   - rerun `validate_repo.py --quick` on the final clean tree (raw refresh
     had 7 failures: 5 above + repo-hygiene tests/audit; confirm whether
     repo-hygiene failures were refresh-worktree dirt or real history/fixture
     pins) and resolve parity `ORIGINAL_PARITY_GAP` (0/66 original screens
     etc.) with real original-vs-port evidence.
5. **Refresh and rerun gates last**: on a clean final tree run agent-4's
   refresh, re-seal evidence (normalize CRLF outputs), then the exact four
   gates and P95-05 audit; target `release_gate rc=0 RELEASE_READY`,
   truth gate exit-0/verified PASS with 12/12 console gates backed by a
   verified run directory, strict placeholders PASS, p30 artifact-mode PASS
   on the published PKG.  Until every step is observed, report **BLOCKED**.

Artifacts for owner follow-up:
- `analysis/release_gate/final/` (45-file refreshed bundle anchored to
  `94027af5`; evidence integrity PASS; gate run clean at `3cba561c`);
- `analysis/release_gate/p95_agent10/` (this run's four gate outputs + P95-05
  audit JSON + README with hashes/commands);
- `tools/ps4/release_gate/p95_elf_entry_scoring_audit_agent10.py` (read-only
  audit tool, safe to rerun with a fresh build dir and optional observed ELF
  paths);
- local observed fixed ELF copies remain outside git in
  `C:\Users\RDP\AppData\Local\Temp\p95_a10_gate\a48_artifacts\` (never commit
  binaries).
