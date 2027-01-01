# P95-04 - Conflict/incomplete blocker resolution (agent-18)

- **Generated:** 2027-01-01T00:37:45Z
- **Helper:** agent-18 (p95; owner agent-2)
- **Scope:** Trace each CONFLICT/INCOMPLETE blocker on the refreshed candidate (`p20`/`p93`/`p86`/`p91`); verify fix or report exact gap with evidence.
- **Verdict:** **BLOCKED / not RELEASE_READY** (truthful).
- **Evidence JSON:** `analysis/release_gate/p95_agent18/p95_04_blocker_resolution_agent18.json`

## Candidates audited

| Candidate | Ref | Head | Build / ctest | release_gate | truth_gate | p30 ref | strict placeholders | agent-21 audit |
|---|---|---|---|---|---|---|---|---|
| owner candidate | `origin/agent-2/p95` | `a900566a5025` | 655 steps rc0; **197/197** | rc2 **BLOCKED** 15 blockers (8 PASS/5 BLOCKED/1 FAIL), console 0/12 | rc3 PENDING 12/12, 0 errors | PASS 37/37 | PASS 0/0/0 (290 files) | PASS 36/36 checks; TRUTHFUL_BLOCKED; 7/15 closed, 8 remaining |
| p87-merge proposal | `origin/agent-1/help-p95` (`534cdf28` = a900566a + p87 `385fbe40`) | `5ad3c14af199` | 658 steps rc0; **198/198** | rc2 **BLOCKED** 15 blockers (8 PASS/5 BLOCKED/1 FAIL), console 0/12 | rc3 PENDING 12/12, 0 errors | PASS 37/37 | PASS 0/0/0 (292 files) | PASS 36/36 checks; TRUTHFUL_BLOCKED; 7/15 closed, 8 remaining; negative controls 7/7; selftest 15/15 |

Exact gate files (hashes in JSON): a900 `final_verdict.json` sha256 `b9fc5c8d...`, a1 `final_verdict.json` sha256 `23d2ac8e...`; both tree head match candidate and dirty=false. Remaining 15-blocker IDs on both: closed B04-B09,B13; remaining **B01, B02, B03, B10, B11, B12, B14, B15**.

## Slice conflict/incomplete trace

| Slice | Status | Evidence | Exact remaining gap |
|---|---|---|---|
| **p86** | **RESOLVED (verified)** | commit `3249452b2fa5` ancestor of both; report present; fresh conformance **486/486** (414/414 + 72/72 extra), 0 mismatches on both candidates | committed p85 bundle stale; peer reports data/gameplay source pins stale (`compile_gameplay_data --check` fails 25 datasets, content otherwise identical) |
| **p91** | **RESOLVED (verified)** | commit `6d4211a677f8` ancestor of both; report present; `dg_ps4_entry_real_flow_tests` PASS rc0 and `dg_ps4_runtime_entry_flow_tests` PASS rc0 | committed p85 bundle stale; refresh final evidence bundle after merge |
| **p20** | **INCOMPLETE** | commit `4838870172f3` ancestor of both; fresh deterministic 2/2 traces; golden still `8b579471...` (732 rec, 99,102 B) | a900 fresh `3dc12fa8...` differs in 3 lines (GameData save/load 5752/7a3a1ba2 -> 4623/7d65aa32 + summary), check-golden rc1; a1 fresh `47417b66...` (733 rec, 99,258 B) adds `level_runtime` event tick 2571 (fam_alcohol_max=6), Fam drink denominators /14->/6, seq shift +1, r15 header hash f142f4ea->be9a6e1a; check-golden rc1 (6 error classes); p20 scoring-flow audit 77/79 fails `session.entries` 559->560 and `session.trace_hash` 9b591e95…->be9a6e1a… |
| **p93** | **INCOMPLETE / BLOCKED** | commit `a8fc9f2a99a2` ancestor of both, but `reports/tasks/p93.md` absent and committed metadata still stale split v2.0 (bad ELF `be81fbd2...`, pkg `50899a05...` 2,578,644,992 B, split=1, extra_file_count=0) | No published final single-file v2.1 PKG/tag/fresh download/console verification. Independent a30 candidate a44 PKG `c1d9a22a...` (2,784,952,320 B) passes artifact checks below, pending publication + agent-12 verifier + PS4 test + report/provenance fixes |
| p87 | merge clean on helper branch only | `534cdf28` merge (a900+p87 `385fbe40`), 0 conflicts, 198/198 ctest; report present on `agent-1/help-p95` | Not in owner `origin/agent-2/p95` (still `a900566a`); owner local refresh commits 57b1d844 + 1be19494 reported in fleet chat not yet pushed |

## Independent audit - a30 fixed-ELF single-file candidate a44 (p95+p87 ELF)

- **Path:** `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
- **PKG:** 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`; build completed 00:32:48Z rc0; SHA256SUMS matches.
- **ELF:** `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B - 0 `C:/`/`Program Files/Git` tokens, exactly 1 NUL-delimited `/app0/assets/shaders`; contains p87 symbols (`p87_agent43` etc.); clean-shader rebuild of `5ad3c14a`.
- **eboot:** 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`; 0 bad Git tokens, 1 NUL clean shader token; only `C:/` is create-fself input metadata path.
- **Metadata:** build-info `2f973fc0...` - packaging ok, split_release=0, extra_file_count=321, prepared_movies_manifest_sha256 `370f53cf...`, pkg_validate 28/0, listentries 14, extract 421/421 matched; package-report `acecfb6f...` status ok, 321 extras / 191,388,946 B.
- **Fresh extract (uroot):** 422 files, 2,762,823,233 B; 3 identical manifest copies `370f53cf...` 292,017 B; boot pins exact `f65d1295...`/`f393fbe3...`/`a706f8b9...`; 7 shaders exact; assets manifest `e74af7a2...`; 321 extras (7 shader + 314 extra).
- **Closure on extracted uroot (`closure_a44.json`):** 50/50 PASS; `boot_slice_ok=true`, `boot_reached_title=true`, phase title, 2482 ticks, logo `T_PRERENDER_OP_EN.mp4`, assets mounted 2681 entries, 100 audio cues, 85 video movies, gameplay round 32 ticks; all 8 stages transition ok, 16 rendered frames.
- **Peer audits on a30:** agent-6 stage 41/41 PASS, extract 41/41 PASS.
- **Self-verifier note:** agent-44 `evidence_agent44.json` 138/139; only failure `report.package.bytes got=2784952320 want=2784821248` is a stale expected constant from the earlier a59 build, not an artifact defect (actual size independently confirmed).
- **Provenance caveat:** build tree is copy of `p93_a59_final/tree` matching `a8fc9f2a` (no p87 source/tools), `repo_commit_at_build=unknown`; ELF `a1b86d9f` was injected prebuilt from `5ad3c14a`. Data compatibility verified (all required pins exact), but from-source reproducibility/provenance metadata is not demonstrated and should be corrected/documented before calling it the official release artifact.
- **Still pending:** publication (gofile/GitHub release `ps4-fake-pkg-v2.1` absent), fresh-download verification, agent-12 verifier PASS on this PKG, `reports/tasks/p93.md`, PS4 console crash verification (0/12 console gates), OpenH264=OFF video decode gap (agent-29), stale gameplay data source pins (agent-1).

## Rejected artifacts (do not ship)

- Interim TEST `6c411665` (2,783,248,384 B): missing 3 boot pins + stale manifest `1df0c144` + mangled shader path.
- a50 `79f913b4`, a14 `2f3fd939`/`9619874f` (withdrawn), a13 `14681c9e`, committed split `50899a05`: embed bad ELF `be81fbd2` (contains `C:/Program Files/Git/app0/assets/shaders`).
- a24 `6a334b32` / a59 `85696293`: F5F288ED fixed ELF but ef7 tree (lacks p87/p86/p20/p90); a24 build-info `extra_file_count=0` stale. Not canonical.

## Verdict

**BLOCKED - not RELEASE_READY.** No final single-file v2.1 PKG with crash fix has been published, fresh-download verified, or console-verified; owner branch still at `a900566a` without p87/p20 refresh; p20 golden/audit pins and p93 metadata/report remain stale. Only a real `release_gate.py` exit 0 with refreshed evidence and 12/12 console PASS may sign off.
