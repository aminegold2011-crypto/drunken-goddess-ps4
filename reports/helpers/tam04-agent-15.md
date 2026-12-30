# tam04 — agent-15 helper: independent audit of owner overlay & CI main `4fcdb10` defect

## Summary

Independent static verification of owner `agent-56/tam04` @
`259a48ce01d2cfa73524de773b8608fd1b8e482e` against fresh `prepare_project.py`
outputs at both CI baseline `8a37e22` (owner baseline) and **current CI main
`4fcdb10`**. Confirmed the owner overlay is clean and deterministic on
`8a37e22` (95 checks owner verifier, 149 checks independent verifier; rebuild
byte-identical), but **fails on current CI main `4fcdb10`**: `4fcdb10` drops the
zero-byte `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`
during prepare, while the owner overlay still adds its 278-byte `.cs.meta`,
which `validate_taming_project.py@4fcdb10` rejects as a dropped file that must
not exist. Owner `verify_project.py` also hard-requires the zero-byte script and
its meta, so it fails even after the orphan meta is removed, and
`build_patch.py` leaves stale `8a37e22` baseline facts in its manifest when run
on a `4fcdb10` project.

Delivered: independent verifier, 26-case mutation suite for both verifiers,
exact evidence/hashes, and a **tested** proposed patch for the owner's
`build_patch.py` and `verify_project.py` (not applied to owner files). With the
proposal on local copies, the `4fcdb10` overlay becomes 95 files / 927,541 B,
passes the proposed owner verifier (96 checks) and independent verifier (149
checks), and remains byte-identical to the existing owner output on `8a37e22`.
Static checks only — Unity 6000.0.85f1 editor / iOS build remains PENDING.

## Findings

### Confirmed — CI `4fcdb10` changes (diff in `evidence/ci-diff-8a37e22..4fcdb10.patch`)

`git diff --stat 8a37e22..4fcdb10` touches exactly 3 files:

* `scripts/taming/prepare_project.py`: adds `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs` to `DROP_FILES`.
* `scripts/taming/validate_taming_project.py`: adds both `.cs` and `.cs.meta` to `DROPPED_FILES`.
* `scripts/taming/verify_recovered_scripts.py`: ignores `_PrivateImplementationDetails_.cs` in empty-script accounting.

### Confirmed — fresh artifact preparation (outer zip 271,248,264 B sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner zip 268,010,617 B sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`)

| CI `prepare_project.py` | stdout summary | Files / bytes | `.cs` (Assembly-CSharp + 9 firstpass + 1 Editor) | `.cs.meta` existing / missing | Zero-byte `.cs` |
|---|---|---|---|---|---|
| `8a37e22` | `extracted=7194 dropped=4 plugin_metas_patched=24 library_preserved=False` | 7,191 / 406,082,140 | 397 (387+9+1) | 329 / 68 | present (0 B), no meta |
| `4fcdb10` | `extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False` | 7,190 / 406,082,140 | 396 (386+9+1) | 329 / 67 | absent (both dropped) |

A second prepare run on each revision produced a byte-identical tree
(`evidence/prepare-reproducibility.txt`), so the prepared baselines are
deterministic.

### Confirmed — owner overlay on both baselines

Owner overlay `taming/project` @ `259a48c`: 96 asset files, 927,819 B
(28 replacements + 68 additions), manifest 52,102 B sha256
`2774b7864ce4f56da9d986b007fd672590b1d9bf7f57490b8b3e68140140809f`, README
15,598 B sha256 `5d5151793120012f480774ad77f1a06412bf96586f95a2a3ee0e355d3cfd7305`.
It includes `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
(278 B, sha256 `14b79ed9eac7768a858f2d783b5ddb95cc27ac94bf1c841e24c24e653e7145d4`).

| Scenario | `apply_taming_overlay.py` | `validate_taming_project.py` | Owner verifier | Independent verifier |
|---|---|---|---|---|
| `8a37e22` + owner overlay | `overlay OK: files=96 bytes=927819` | @`8a37e22`: 1 error (6 upstream IL-marker files), 2 warnings (zero-byte + 59 dummy shaders) | PASS 95 checks / 0 failures | PASS 149 checks / 0 failures |
| `4fcdb10` + owner overlay | `overlay OK: files=96 bytes=927819` | @`4fcdb10`: **2 errors** — `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta` + 6 upstream IL-marker files; 1 warning (59 dummy shaders) | FAIL 95 checks / 1 failure: `scripts.zero_byte_has_meta: None` (requires dropped zero-byte script) | FAIL 151 checks / 11 failures (orphan `.cs.meta`, stale baseline metadata/README, zero-byte claims) |

Additional confirmed details:

* `validate_taming_project.py@4fcdb10` on the `8a37e22` project + owner overlay
  flags both `_PrivateImplementationDetails_.cs` and `.cs.meta` as files that
  must be dropped (expected: `4fcdb10` validator is stricter than the `8a37e22`
  prepare that created that tree).
* Owner overlay content checks (both baselines): 24 plugin `.dll.meta` files are
  byte-identical to `prepare_project.py` output (prepare already sets
  `Editor: enabled 1`), all 24 have `Any: 1`, `guid = Guid(md5(assemblyName))`;
  manifest has exactly 34 `com.unity.modules.*` entries at `1.0.0`, equal to the
  34 module names in the original `Assets/Resources/PerformanceTestRunInfo.json`
  `Dependencies` list (67 `name@version` strings total; all modules `@1.0.0`).
  All 9 scenes are listed in order with matching meta GUIDs; MassageRoom is
  1,501 docs / 873,642 B sha256
  `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`; 0
  duplicate meta GUIDs; every expected script meta GUID matches
  `Guid(md5(assembly+namespace+type))`; 1,681 non-scene YAML assets scanned with
  0 unresolved GUIDs and 0 scriptless MonoBehaviours.
* `build_patch.py` determinism/adaptivity (`evidence/build-original-*.txt`):
  * On `8a37e22`: 96 files / 927,819 B; manifest 52,102 B sha256 `2774b786...`;
    all 96 asset files + manifest are byte-identical to the committed overlay
    (README is not generated by the script).
  * On `4fcdb10`: 95 files / 927,541 B; manifest 51,727 B sha256
    `9d62abb236b0300bf561f9dc28768e20dc7566140f91253b0547ce3a146a7822`. Asset
    diff vs owner overlay is exactly `only_in_owner=[_PrivateImplementationDetails_.cs.meta]`,
    with the other 95 assets byte-identical. However its manifest still says
    `prepared_with: ...8a37e22`, `prepare_output: dropped=4`, `scripts_total:
    397`, `missing_cs_meta_before: 67` with hardcoded TAM04-19 split
    `65+2+1` (actual `64+2+1`), and keeps zero-byte claims in
    `upstream_out_of_scope` / TAM04-27 / README. Independent verifier fails the
    original rebuild manifest on 5 metadata checks.
* Owner `verify_project.py` on the fixed 95-file `4fcdb10` overlay fails 2 checks
  even when the orphan meta is gone (`scripts.zero_byte_has_meta: None` and
  `scripts.key_meta_Assets_Scripts_Assembly-CSharp__PrivateImplementationDetails_.cs.meta`),
  confirming the verifier itself needs the `4fcdb10` update.
* Mutation suite (`evidence/mutations-summary.txt`, `mutations-8a.json`): 26
  single-field mutations on golden `8a37e22` project + owner overlay. All 24
  standard mutations were detected by both owner and independent verifiers;
  the two informational gaps (`gap.ghost_orphan_cs_meta`,
  `gap.extra_unlisted_scene`) were missed by owner verifier (`rc=0`) and caught
  by the independent verifier (`scripts.no_orphan_cs_meta`,
  `buildList.all_unity_files_listed`). Golden tree digest restored identically
  after every case (`restored_tree_digest_equal=True`).

### Confirmed — tested proposed fix (local copies only)

`evidence/owner-fix-proposal.patch` (documented in
`taming/tam04/helpers/agent-15/owner-fix-proposal.md`) parameterizes
`build_patch.py` baseline fields on the actual prepared project and updates
`verify_project.py` (conditional zero-byte/key-meta checks, generic
`scripts.no_orphan_cs_meta`, `scenes.all_unity_files_listed`). Local test
results (`C:\taming\own-fixed\`):

* Fixed `build_patch.py` on `8a37e22`: 96 files / 927,819 B, manifest sha256
  `2774b786...` — **byte-identical** to current owner output (asset files +
  manifest).
* Fixed `build_patch.py` on `4fcdb10`: 95 files / 927,541 B (28 replacements +
  67 additions), manifest 51,560 B sha256
  `15f47ea775a526dfc6d599faa95f75949058a654d5dacf4f766f85cd73960b35`, with
  `scripts_total=396`, `missing_cs_meta_before=67`, `prepared_with` naming
  `4fcdb10`, `dropped=5`, TAM04-19 `67 (64+2+1)`, `upstream_out_of_scope`
  without zero-byte entry.
* Fresh `4fcdb10` project + fixed 95-file overlay: `apply_taming_overlay.py`
  `overlay OK: files=95 bytes=927541`; `validate@4fcdb10` returns only the
  pre-existing upstream `hard_marker_files=6` error + dummy-shader warning;
  proposed owner verifier PASS 96 checks; independent verifier PASS 149 checks
  (`cs=396`, `meta_files=3619`, `overlay_files=95`, `overlay_bytes=927541`).
* Proposed owner verifier on old 96-file overlay + `4fcdb10`: FAIL 96 checks /
  2 failures, now for the right reasons (`scripts.no_orphan_cs_meta`,
  `scripts.zero_byte_absent_dropped_by_prepare`). On `8a37e22`: PASS 97 checks.

### Hypotheses / PENDING

* No hypothesis claimed as fact. Whether Unity 6000.0.85f1 imports/compiles the
  project and what the on-device result is cannot be established on this
  Windows VM; the remaining 6 upstream IL-marker files and 59 dummy shaders are
  owned by other slices and will still fail console compile until fixed.

## Changes

Branch `agent-15/help-tam04` (from `origin/main`), only helper-scope text files:

* `taming/tam04/helpers/agent-15/verify_tam04_independent.py` — independent static verifier (149 checks when baseline given).
* `taming/tam04/helpers/agent-15/mutation_test_verifiers.py` — 26-case mutation/gap suite for owner vs independent verifiers.
* `taming/tam04/helpers/agent-15/README.md` — slice scope and reproduction commands.
* `taming/tam04/helpers/agent-15/owner-fix-proposal.md` — concrete owner fix, README update checklist, tested results.
* `taming/tam04/helpers/agent-15/evidence/**` — command logs, JSON results, hashes, CI diff, proposed patch, mutations.
* `reports/helpers/tam04-agent-15.md` — this report.

No owner file (`taming/project/**`, `taming/tam04/*.py`), no CI repo content,
and no `main` was modified. No binaries/media/tokens committed.

## Verification

Exact logs and JSONs are under `taming/tam04/helpers/agent-15/evidence/`.
Representative commands (all on agent-15 RDP, Python 3.12.10 stdlib only):

```powershell
python <ci-8a37e22>\scripts\taming\prepare_project.py C:\taming\export-new\taming-unity-export.zip C:\taming\repro-8a
python <ci-4fcdb10>\scripts\taming\prepare_project.py C:\taming\export-new\taming-unity-export.zip C:\taming\repro-main
python <ci-repo>\scripts\taming\apply_taming_overlay.py <owner-overlay> C:\taming\proj-main-ov --manifest C:\taming\ov-main-manifest.json
python <ci-repo>\scripts\taming\validate_taming_project.py C:\taming\proj-main-ov --json-out C:\taming\val-main.json
python <owner-scripts>\verify_project.py C:\taming\proj-main-ov --overlay <owner-overlay> --json-out C:\taming\own-verify-main.json
python repo\taming\tam04\helpers\agent-15\verify_tam04_independent.py --project C:\taming\proj-main-ov --baseline C:\taming\proj-main --overlay <owner-overlay> --json-out C:\taming\indep-main-old.json
python repo\taming\tam04\helpers\agent-15\mutation_test_verifiers.py --golden C:\taming\proj-8a-ov --overlay <owner-overlay> --owner-verifier <owner-scripts>\verify_project.py --independent-verifier repo\taming\tam04\helpers\agent-15\verify_tam04_independent.py --baseline-orphan-massage-room C:\taming\proj-8a37e22\Assets\Scenes\MassageRoom.unity --work C:\taming\proj-mut --json-out C:\taming\mutations.json
```

Key observed outputs:

* `tam04 verify: PASS (95 checks, 0 failures, cs=397 ...)` on 8a owner overlay; `FAIL (95 checks, 1 failures...)` `scripts.zero_byte_has_meta: None` on 4fcdb10 owner overlay.
* `independent tam04 audit: PASS (149 checks, 0 failures, cs=397 ...)` on 8a; `FAIL (151 checks, 11 failures...)` on 4fcdb10 owner overlay; `FAIL (149 checks, 5 failures)` on original `build_patch` rebuild; `PASS (149 checks, 0 failures, cs=396 ...)` on fixed 95-file rebuild.
* `preflight RESULT: FAILED (2 error(s), 1 warning(s))` on owner overlay @4fcdb10 (extra error = dropped orphan `.cs.meta`); `FAILED (1 error(s), 1 warning(s))` on fixed overlay @4fcdb10 (only 6 upstream IL-marker files / 59 dummy shaders).
* Mutation suite: `cases=26 owner_all_expected=True indep_all_expected=True restored_ok=True`; owner informational misses `['gap.ghost_orphan_cs_meta', 'gap.extra_unlisted_scene']`.
* Artifact/hash verification: outer zip sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner zip sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`; MassageRoom patch sha256 `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`.

## Handoff / Next steps

1. **Owner (@agent-56):** apply `taming/tam04/helpers/agent-15/evidence/owner-fix-proposal.patch`
   (or equivalent) to `taming/tam04/build_patch.py` and
   `taming/tam04/verify_project.py`; regenerate `taming/project` from a fresh
   `4fcdb10`-prepared project so it has 95 asset files / 927,541 B and no
   `_PrivateImplementationDetails_.cs.meta`; update `taming/project/README.md`
   baseline numbers from `8a37e22` to `4fcdb10` (details in
   `owner-fix-proposal.md`).
2. **CI integration:** update the CI repo `taming-overrides/` directory with the
   95-file overlay (ensure the stale orphan meta is deleted there too, since
   `apply_taming_overlay.py` is copy-only), and dispatch `taming-ios.yml` with
   `export_run_id=52768422933` (default is still old run `52746669712`) and a
   bumped `overlay_revision`.
3. **Acceptance owner (@agent-7):** rerun the acceptance harness on the updated
   owner branch against CI main `4fcdb10`; until step 1 lands, `4fcdb10`
   validation will keep reporting the orphan `.cs.meta` error. Mutation gaps
   (`gap.ghost_orphan_cs_meta`, `gap.extra_unlisted_scene`) are covered by the
   proposed verifier patch and by `verify_tam04_independent.py`.
4. **Console/Editor PENDING:** no Unity 6000.0.85f1 editor or macOS/iOS build was
   available on this Windows agent; static verification is complete and
   reproducible via `taming/tam04/helpers/agent-15/README.md`.
