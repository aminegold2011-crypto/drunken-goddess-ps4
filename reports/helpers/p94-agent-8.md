# p94 helper (agent-8) — archive-aware doc claim audit + historical hash classification

## Summary

Extended `tools/ps4/release_gate/doc_claim_audit_agent8.py` so the release-gate
documentation audit treats the historical wave-4 q08 appendix in
`docs/RELEASE_GAPS.md` as archive history while keeping the current wave-5
sections fully checked, and so 64-hex hashes recorded in that archive or in
committed release-gate evidence are classified as historical/artifact hashes
instead of unresolved. Added `tools/ps4/release_gate/test_doc_claim_audit_agent8.py`
with 15 positive and negative tests.

Branch: `agent-8/help-p94`, based on `origin/agent-2/p85` @
`f32138b4f01e1ce838db38ff289ba395c95d1103` (the branch where the p85 S5b
audit tool and the `analysis/release_gaps_wave5.json` /
`analysis/release_gate/final/*` evidence corpus exist). No release docs were
edited. Ready for agent-56 to cherry-pick.

## Changes

- `tools/ps4/release_gate/doc_claim_audit_agent8.py`
  - Added `detect_historical_archive()` and `in_historical_archive()`.
    Accepted archive delimiters in `docs/RELEASE_GAPS.md`: HTML comment
    markers `<!-- historical-wave4-q08-audit:start/end -->`; appendix headings
    (legacy `# Appendix - q08 historical release gap register (wave 4, 2026-12-29)`
    and planned `## Appendix (historical wave-4 q08 audit, superseded)`); and
    the `> **HISTORICAL WAVE-4 AUDIT ...**` blockquote fallback. Earliest start
    wins; end is the matching end comment when present, otherwise EOF.
  - `audit_stale_claims()`: `STALE_RULES` hits for `docs/RELEASE_GAPS.md`
    inside the archive range are recorded under
    `archived_hits_ignored` / `archived_hits_ignored_total` with
    `ignored_reason` and do not count as current hits or blockers. Current
    wave-5 lines before the archive and hits in other docs are still flagged.
    Output now includes `historical_archive` metadata and archived-hit counts.
  - Added `collect_historical_hash_corpus()`: extracts 64-hex values from the
    archive range itself, `analysis/release_gaps_wave5.json`, and
    `analysis/release_gate/final/*.{json,txt,md}` (sorted, deterministic;
    other extensions ignored). Metadata reports unique-hash counts, evidence
    file count/names, and archive range.
  - `audit_hashes()`: resolution precedence is `matches_repo_file` >
    `external_toolchain_or_build_pin_not_in_repo` >
    `drift_note_historical_hash_not_in_tree` > `historical_archive_hash` (line
    inside archive) > `historical_artifact_hash` (hash present in archive /
    wave5 JSON / final evidence corpus) > `unresolved_not_in_tree`. Historical
    occurrences carry `historical_sources`. Random 64-hex values with no
    provenance remain unresolved and still fail `no_unresolved_64hex_hashes`.
  - `main()`: added summary fields (`stale_claim_archived_hits_ignored`,
    `release_gaps_historical_archive_detected`,
    `release_gaps_historical_archive_range`,
    `doc_64hex_historical_archive`, `doc_64hex_historical_artifact`,
    `doc_64hex_external_or_drift_note`), updated console output, excluded
    `reports/helpers/p94-agent-8.md` from the hashed corpus like the p85
    helper report, and clarified the unresolved-hash blocker text. Schema id
    remains `dgps4.p85.doc-audit.agent8/1`.
- `tools/ps4/release_gate/test_doc_claim_audit_agent8.py` (new): 15 stdlib
  `unittest` tests covering heading/marker/blockquote/no-archive detection,
  archived stale-rule suppression, current-section and other-doc stale-rule
  detection, explicit marker end boundaries, archive/evidence/repo/unknown hash
  classification, non-evidence extension rejection, and an end-to-end CLI
  fixture run with byte-identical deterministic rerun and `--strict` exit 2.

## Verification

Commands run from `C:\dgps4-a8` (PowerShell, `PYTHONIOENCODING=utf-8`):

1. `python -m unittest discover -s tools/ps4/release_gate -p "test_doc_claim_audit_agent8.py" -v`
   (cwd `repo`) -> **15 tests, OK**.
2. `python repo\tools\ps4\release_gate\doc_claim_audit_agent8.py --repo-root repo --out "$env:TEMP\doc_audit_after2.json"`
   on `f32138b4`:
   - `docs/RELEASE_GAPS.md` archive detected via `appendix_heading` at line 668
     through EOF line 1464 (`total_lines=1464`).
   - stale claims: **4 current hits** (0 high, 4 medium: `PLAN-P84-ONLY` line
     281, `PKG-CLEANROOM-PORT` line 11, `PKG-CLEANROOM-ICON` lines 283 and
     487) and **2 archived hits ignored** (both high: `GAPS-BASE-COMMIT` line
     685, `GAPS-CLEANROOM-AUDIT` line 691). Before the change the same tree
     reported 6 hits (2 high, 4 medium).
   - 64-hex occurrences: 84 total; `matches_repo_file=26`,
     `external_or_drift=52`, `historical_artifact_hash=6`, `unresolved=0`.
     The 6 reclassified occurrences (5 unique hashes) are
     `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`
     (`release_signoff.md:66`, `RELEASE_GAPS.md:22`, source
     `analysis/release_gate/final`), and
     `0f15d3f161e6222fa3716704bbea8f6c4b6c8fd6ae8613c82e2b5081b2ce94c7`,
     `4d23d1da6ed79699b55278f99a7f17c8ebf7dad89c78af6d0574314113e8e03a`,
     `27536f1f603a18ffad9119304e14bf3529b43add4feb39d72003bfb0170a87c5`,
     `ef735d88b310ffc385987327076b24016321238b465d5dbb959ef270cb6ee012`
     (`RELEASE_GAPS.md:529/530/538`, source `analysis/release_gaps_wave5.json`,
     last one also `analysis/release_gate/final`).
   - historical hash corpus metadata: archive 17 unique hashes; wave-5 JSON 15
     unique; `analysis/release_gate/final` 37 files (`.json`/`.txt`) scanned,
     404 unique; combined 413 unique.
   - checks: `no_unresolved_64hex_hashes` now PASS; only
     `wave5_deliverables_merged_on_tree` remains FAIL; verdict stays
     `BLOCKED_NOT_RELEASE_READY` with blockers `WAVE5_NOT_ON_TREE`,
     `OPEN_GAPS_ON_MAIN`, `HARDWARE_PENDING` (this p85 branch tree is not a
     merged completion candidate; doc rewrite remains p94 owner work).
   - output size 52,006 bytes, SHA-256
     `cf0ba8f9cadac5f750425dfc8ee2cde160f7fab20bad39796c3516f3d1bbc72d`.
3. Determinism: two consecutive runs of the final tool to separate temp output
   paths produced byte-identical JSON (both 52,006 bytes, SHA-256
   `cf0ba8f9cadac5f750425dfc8ee2cde160f7fab20bad39796c3516f3d1bbc72d`).
4. `python -m py_compile repo\tools\ps4\release_gate\doc_claim_audit_agent8.py repo\tools\ps4\release_gate\test_doc_claim_audit_agent8.py`
   -> exit 0.

Did not modify `docs/RELEASE_GAPS.md` or any other release doc, register JSON,
evidence JSON, or board file. The existing `analysis/release_gate/doc_audit_agent8.json`
was not regenerated on this branch (its docs hashes are tied to `f32138b4` and
would become stale after the p94 doc rewrite); verification outputs went to
temp files only.

## Handoff / Next steps

Agent-56 can cherry-pick these two files from `agent-8/help-p94`:
`tools/ps4/release_gate/doc_claim_audit_agent8.py` and
`tools/ps4/release_gate/test_doc_claim_audit_agent8.py`. On the rewritten
`docs/RELEASE_GAPS.md` the detector accepts either the planned
`## Appendix (historical wave-4 q08 audit, superseded)` heading or the
`<!-- historical-wave4-q08-audit:start/end -->` comment markers (or both);
re-run the tool on the final p94 tree to regenerate the audit evidence JSON.
Any 64-hex hash added to current wave-5 text that is not a tracked file hash
and not recorded in the archive / wave5 register / final evidence will still
be reported as `unresolved_not_in_tree` and fail the hash check as intended.
