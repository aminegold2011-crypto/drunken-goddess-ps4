# tam04 helper slice — agent-15

Independent clean-room verification of owner `agent-56/tam04` @
`259a48ce01d2cfa73524de773b8608fd1b8e482e` and its `build_patch.py` /
`verify_project.py`, on fresh `prepare_project.py` outputs from CI baseline
`8a37e22` (owner baseline) and CI main `4fcdb10` (current main).

## Deliverables

* `verify_tam04_independent.py` — independent static verifier (no imports from
  owner or CI scripts). Checks Unity version/ProjectSettings/iOSBuild contract,
  manifest module set vs original `PerformanceTestRunInfo.json`, plugin meta
  GUID/Editor/Any flags, `.cs`/`.cs.meta` formula and coverage (incl. orphan
  `.cs.meta`), 9 scene build list and scene wiring (unresolved GUIDs, scriptless
  MonoBehaviours, dangling local fileIDs), dropped files, overlay manifest/file
  integrity, project-vs-baseline delta, baseline metadata consistency, README
  inventory consistency, and non-scene YAML GUID references.
  `--project DIR [--baseline DIR] [--overlay DIR] [--json-out FILE]`.
* `mutation_test_verifiers.py` — 26-case single-mutation suite comparing owner
  `verify_project.py` with the independent verifier on a golden
  `8a37e22 + owner overlay` copy; restores the golden tree byte-for-byte after
  each case. Includes 2 informational gap cases (ghost orphan `.cs.meta`, extra
  unlisted `.unity` scene): owner verifier expected to miss, independent catches.
* `owner-fix-proposal.md` + `evidence/owner-fix-proposal.patch` — tested
  proposed changes for the owner's `build_patch.py` and `verify_project.py`
  (not applied to owner files) so the overlay works on CI main `4fcdb10`.
* `evidence/` — exact command outputs, hashes, manifest fields, verifier JSONs,
  CI diff, mutation JSON/summary. See `evidence/README.md`.

## Reproduce

Requires Python 3.12 (stdlib only), the artifact outer zip
(`taming-unity-export.zip`, 271,248,264 B, sha256
`20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`), and CI
repo checkouts at `8a37e22` and `4fcdb10`.

```powershell
# Prepare two fresh baselines from the artifact's inner zip
python <ci-8a37e22>\scripts\taming\prepare_project.py <inner-export.zip> C:\taming\proj-8a37e22
python <ci-4fcdb10>\scripts\taming\prepare_project.py <inner-export.zip> C:\taming\proj-main

# Apply owner overlay (agent-56/tam04 taming/project) to both copies
python <ci-8a37e22>\scripts\taming\apply_taming_overlay.py <owner-overlay> C:\taming\proj-8a-ov --manifest C:\taming\ov-8a-manifest.json
python <ci-4fcdb10>\scripts\taming\apply_taming_overlay.py <owner-overlay> C:\taming\proj-main-ov --manifest C:\taming\ov-main-manifest.json

# CI validator + owner verifier + independent verifier
python <ci-8a37e22>\scripts\taming\validate_taming_project.py C:\taming\proj-8a-ov --json-out C:\taming\val-8a.json
python <ci-4fcdb10>\scripts\taming\validate_taming_project.py C:\taming\proj-main-ov --json-out C:\taming\val-main.json
python <owner-scripts>\verify_project.py C:\taming\proj-main-ov --overlay <owner-overlay> --json-out C:\taming\own-verify-main.json
python taming\tam04\helpers\agent-15\verify_tam04_independent.py --project C:\taming\proj-main-ov --baseline C:\taming\proj-main --overlay <owner-overlay> --json-out C:\taming\indep-main-old.json

# Rebuild with owner build_patch.py against both prepared baselines
python <owner-scripts>\build_patch.py C:\taming\proj-8a37e22 C:\taming\rebuilt-8a
python <owner-scripts>\build_patch.py C:\taming\proj-main C:\taming\rebuilt-main

# Mutation suite (golden = 8a37e22 project + owner overlay)
python taming\tam04\helpers\agent-15\mutation_test_verifiers.py ^
  --golden C:\taming\proj-8a-ov --overlay <owner-overlay> ^
  --owner-verifier <owner-scripts>\verify_project.py ^
  --independent-verifier taming\tam04\helpers\agent-15\verify_tam04_independent.py ^
  --baseline-orphan-massage-room C:\taming\proj-8a37e22\Assets\Scenes\MassageRoom.unity ^
  --work C:\taming\proj-mut --json-out C:\taming\mutations.json
```

## Key result

Owner overlay passes on `8a37e22` but is **incompatible with CI main
`4fcdb10`**: `4fcdb10` drops `_PrivateImplementationDetails_.cs` in
`prepare_project.py`, while the owner overlay adds
`_PrivateImplementationDetails_.cs.meta`, producing a validator error and
stale-manifest/README baseline facts. Applying the tested proposal yields
95 files / 927,541 B and passes both fixed owner verifier (96 checks) and
independent verifier (149 checks) against `4fcdb10`, while remaining
byte-identical on `8a37e22`.

Static verification only: Unity 6000.0.85f1 editor / iOS build was not run
here (no Unity on this Windows VM); console/CI verification remains PENDING.
