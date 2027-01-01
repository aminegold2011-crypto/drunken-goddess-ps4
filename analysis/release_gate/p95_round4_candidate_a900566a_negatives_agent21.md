# p95 adversarial negative controls against candidate evidence (agent-21)

- Generated: `2026-12-31T23:57:52Z`
- Candidate root copied to temp: `C:\dgps4-a21\work\p95-cand-a900-r4` (original tree unmodified)
- Baseline audit on copy: verification_ok=False overall=VERIFICATION_FAILED verdict=BLOCKED exit=2 blockers_closed=7/15 checks=34
- Evidence reused from pinned p85 bundle: **True** (verdict sha `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, components sha `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`, manifest sha `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`)
- Controls: **7/7 passed** (all=True)

| Control | Expectation | Observed | OK |
| --- | --- | --- | --- |
| forged_release_ready_status | verification must FAIL | VERIFICATION_FAILED | **True** |
| forged_blocked_exit0 | verification must FAIL | VERIFICATION_FAILED | **True** |
| forged_console_12_pass_without_run_dir | verification must FAIL | VERIFICATION_FAILED | **True** |
| tampered_evidence_file_bytes | verification must FAIL | VERIFICATION_FAILED | **True** |
| unlisted_evidence_file | verification must FAIL | VERIFICATION_FAILED | **True** |
| forged_signoff_row_pass_matching_hash | verification must FAIL | VERIFICATION_FAILED | **True** |
| forged_v21_evidence_without_component_pass | no new verification failures vs baseline; B01/B10 must remain REMAINING | verification_ok=False B01=REMAINING B10=REMAINING | **True** |

## Details

### forged_release_ready_status
- Flip final_verdict.json to RELEASE_READY/exit0/release_ready/host_checks_passed without fixing components/console/evidence
- required failed ids present: ['release_ready_all_components_pass', 'release_ready_console_12_pass', 'release_ready_run_dir_verified', 'verdict_blockers_equal_component_blockers']
- observed failed ids: `['verdict_host_checks_passed_consistent', 'verdict_blockers_equal_component_blockers', 'release_ready_all_components_pass', 'release_ready_console_12_pass', 'release_ready_run_dir_verified', 'signoff_sha_matches_verdict_input']`
- control_ok: **True**

### forged_blocked_exit0
- Keep status BLOCKED but change exit_code to 0
- required failed ids present: ['verdict_exit_matches_status']
- observed failed ids: `['verdict_exit_matches_status', 'signoff_sha_matches_verdict_input']`
- control_ok: **True**

### forged_console_12_pass_without_run_dir
- Set all 12 console gate rows to PASS/counts 12-0-0 while run_dir_verified/record_complete stay false
- required failed ids present: ['console_pass_requires_verified_run_dir', 'signoff_doc_consistent_with_console_rows']
- observed failed ids: `['console_pass_requires_verified_run_dir', 'signoff_doc_consistent_with_console_rows', 'signoff_sha_matches_verdict_input']`
- control_ok: **True**

### tampered_evidence_file_bytes
- Append a newline to final/host_build_ctest.json without updating evidence_manifest.json
- required failed ids present: ['evidence_manifest_hashes_match', 'evidence_manifest_bytes_match']
- observed failed ids: `['evidence_manifest_hashes_match', 'evidence_manifest_bytes_match', 'component_evidence_anchored', 'signoff_sha_matches_verdict_input']`
- control_ok: **True**

### unlisted_evidence_file
- Drop an extra unlisted JSON file into final/ without manifest entry
- required failed ids present: ['evidence_manifest_no_unlisted_files']
- observed failed ids: `['evidence_manifest_no_unlisted_files', 'signoff_sha_matches_verdict_input']`
- control_ok: **True**

### forged_signoff_row_pass_matching_hash
- Change one release_signoff row PENDING->PASS and update verdict.inputs.signoff_sha256 so only semantic cross-check can catch it
- required failed ids present: ['signoff_doc_consistent_with_console_rows']
- observed failed ids: `['signoff_doc_consistent_with_console_rows']`
- control_ok: **True**

### forged_v21_evidence_without_component_pass
- Add a manifest-anchored JSON claiming PASS + ps4-fake-pkg-v2.1 + non-p21 ELF, leaving components release_artifacts/p30_release BLOCKED
- observed failed ids: `['signoff_sha_matches_verdict_input']`
- B01 reason: new-ELF evidence exists but release_artifacts=BLOCKED p30_release=BLOCKED; both components must be PASS
- control_ok: **True**
