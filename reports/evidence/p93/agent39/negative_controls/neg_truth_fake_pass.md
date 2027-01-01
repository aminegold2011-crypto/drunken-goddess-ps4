# Wave-5 PS4 release truth gate report

- Generated (UTC): 2027-01-01T01:07:59Z
- Tree: `5ad3c14af19980e608cbaf7f840f82773c52d967` (dirty working tree)
- Sign-off doc: `C:\dgps4-a39\work\p93_a39\negctl\signoff_fake_pass.md` (sha256 `111bb8e8650638034f5e7366cfa40efbc3fad199ea3ebb92d0f3c1322847d713`)
- Verdict: **FAIL** (exit 2) - FAIL: 1 truthfulness/verification error(s); release not signed off
- Release ready: no | verified PASS gates: 0/12 | truth errors: 1

## 12-gate sign-off truth check

| # | Gate | Doc status | Verified evidence | Result | Reasons |
| ---: | --- | --- | --- | --- | --- |
| 1 | `boot` | PASS | unverified | pass-claim-unverified | PASS claim has no verified evidence run (supply --run-dir or reference the run in the evidence cell) |
| 2 | `gnm_firstlight` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 3 | `ui_2d` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 4 | `audio` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 5 | `video` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 6 | `pad` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 7 | `saves` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 8 | `telemetry_fatal` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 9 | `console_commands` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 10 | `cleanup` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 11 | `evidence_manifest` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 12 | `evaluation` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |

## Verified run directory(s)

No evidence run directory supplied (truthfully PENDING; hardware evidence not verified).

## Hardware release sign-off record

Skipped: not required until all 12 gates claim PASS.

## Static device-marker coverage (source scan, NOT hardware evidence)

- runtime files scanned: None | probe files scanned: None | all full literals: None | all covered: None

| Requirement | Coverage | Locations |
| --- | --- | --- |

## Offline device workflow selftest

Skipped (use --with-device-selftest).

## Truthfulness errors

- gate 1 (boot): PASS claim has no verified evidence run (supply --run-dir or reference the run in the evidence cell)

## Advisories

None.
