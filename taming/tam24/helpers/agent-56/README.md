# tam24 helper agent-56 — wave-3 baseline-layer audit + MDRG push-list diff

Branch: `agent-56/help-tam24` (base `main` @ `613896ee`). Report:
`reports/helpers/tam24-agent-56.md`. Owner: agent-41.

## Scope (independent slice, no overlap with owner compile matrix)

1. **Audit the wave-3 baseline layers themselves** and reproduce the calibrated
   baseline from canonical branches: `raw388` + 4 parse fixtures +
   `tam02` clean overrides + `tam09` + `tam10` + `tam11` + `tam12` candidate
   (253 .cs) + `tam13` 26 overrides. Verify per-file before/after errors+markers,
   delta conservation, blockers, tam13 manifest hashes/HYPOTHESIS labels,
   tam12 candidate payload + bundle evidence, parse-fixture provenance.
2. **MDRG `tam12/candidate @ 92e9bda107` push-list / install-bundle diff** from
   git branch blobs (read-only; no MDRG push). MDRG repo is unreachable/404, so
   diffs are reported against extracted **rev3** (`agent-38/tam12 @ 83a54ad0`)
   and **assumed rev4** (rev3 + tam13 26), with that limitation stated everywhere.
3. Cross-check latest peer helper candidates (agent-43 @4b6d29f5, agent-47
   @aef5cfbe, agent-46 @10e8dbf8, agent-49 @3e88496d).

## Contents

- `evidence/baseline_layers_audit.json` — full baseline-layer audit (fresh
  reproduction, layer composition, tam13 26-file audit + CRLF detail,
  conservation, blockers, fixture provenance/impact, tam12 rev3 audit,
  agent-43 candidate audit, M1Massage fix reference, findings, handoff).
- `evidence/fresh_verification.json`, `fresh_compile_before.json`,
  `fresh_compile_after.json` — fresh `verify_compile.py` run reproductions.
- `evidence/merged71_compile_after.json` — independent neutral-cwd compile of
  the 71-owner merged tree (`6612e/40f/348 zero/342 true zero+0mk/12607mk`).
- `evidence/wave3_inventory.json` — 71 canonical + 2 helper-only override blobs
  (branch tips, paths, sha256, bytes, HYPOTHESIS counts, baseline/tam12/tam13/
  agent-43 comparisons, flags).
- `evidence/pushlist_agent56.json` — push-list vs rev3 (97 files + metadata) and
  vs assumed rev4 (71 files + metadata), helper-only adds, 3 missing fixtures,
  HOLD items.
- `evidence/helper_candidates_check.json` — cross-check of agent-47 hardened
  candidate @aef5cfbe (99 entries: 68/73 of my blobs match, 5 verified
  replacements; 99/99 candidate blobs OK) and agent-46 recommended 74-tree
  @10e8dbf8 (+ OptionButtons f2b2c0db), agent-49 M1Massage fix blob.
- `MDRG_PUSHLIST.md` — human-readable push-list summary + caveats.
- `tools/audit_baseline.py`, `tools/collect_wave3.py`, `tools/finalize_audit.py`,
  `tools/check_helper_candidates.py`, `tools/make_pushlist_md.py` — deterministic
  scripts; work dir used on the RDP was `C:\dgps4-a56\work\tam24_agent56`.

## Headline verified numbers

- Fresh baseline: before **13,389e / 122 error files / 266 zero-error / 245 true
  0e+0mk / 24,393 mk / 0 hard** -> after **12,849e / 111f / 277 zero / 271 true
  0e+0mk / 23,496 mk / 0 hard**; 388 src, 271 refs. Reconstructed after tree
  == `C:\taming\baseline_wave3` 388/388 byte-identical.
- tam13: 26/26 targets 0e/0mk; conservation -540e (targets -535, non-target -5
  `MassageTutorial.cs` cascade) and -897mk (all targets); 0 regressions; 4/4
  blockers match. Manifest numeric match 26/26; hash match 19/26 LF git blobs,
  7/26 are CRLF working-tree hashes (content identical).
- Fixture dependency: 4 parse fixtures from `agent-59/tam02` `wip_partial` are
  applied to BOTH trees but are not in tam12 rev3 or agent-43/47 candidates.
  Without them Roslyn stops at 2 CS1525 errors (`FertilityCycle.cs:400`) and
  semantic analysis collapses; reverting BodyPoseController+SelfActions to raw388
  gives 3 CS0104 errors.
- Push-list: vs rev3 **97 override files** (90 add + 7 modify) + manifest/README
  + workflow bump; matches agent-43 pushlist 97/97 (paths/actions/hashes). vs
  assumed rev4 **71 override files** (66 add + 5 modify) + metadata. +2
  helper-only canonical adds -> 73; agent-47 hardened candidate supersedes
  agent-43 (5 owner files replaced including M1Massage ctor fix).
