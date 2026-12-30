# tam05 — agent-36 helper: tam04 + tam05 cross-overlay composition gate

## Summary

Helper slice for board task `tam05` (Taming Massage Parlor, Unity 6000.0.85f1),
disjoint from the other tam05 helpers: **cross-overlay composition** of the
tam04 project-repair overlay (`agent-56/tam04`) with the tam05 rendering
overlay applier (`agent-52/tam05`) on the fresh new export.

Ran both apply orders (`tam04 -> tam05` and `tam05 -> tam04`) on the new export
run `52768422933` (artifact `18249570915`) prepared with CI
`scripts/taming/prepare_project.py@4fcdb10`, for both the 96-file tam04 overlay
and the 95-file variant that omits `_PrivateImplementationDetails_.cs.meta`,
plus a 3-file SRP ShaderGraph rename check. Delivered a reusable
composition-aware gate (`compose_gate.py`), reproducible runner
(`compose_runner.py`), 14 synthetic-fixture tests (`test_compose_gate.py`),
compact evidence and README under `taming/assets/agent36_composition_gate/`.

Key outcomes:

- Overlay target sets are disjoint (tam04 96 files vs tam05 91 files + 6
  removed stub targets: zero overlap).
- Both apply orders produce **byte-identical** trees:
  - 95-file tam04 + tam05: 7,279 files, 407,194,112 B, tree digest
    `fbbc587d9746802e4b99f33827c8507eb52cbdc0e6f218e519358665d5872b6d`
    (+95 / −6 / 67 changed vs pristine).
  - 96-file tam04 + tam05: 7,280 files, 407,194,390 B, digest
    `e44b11ca42cb5f3b00a1e5320e5208e84f69a8a92e994a364f35ad13b1ee8481`.
  - The only difference between 95 and 96 trees is the orphan
    `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`.
- Second apply is idempotent (`written=0`, scene unchanged, digest unchanged).
- MassageRoom conflict is verifier-level, not tree-level: tam04's 5-orphan
  scene (`21fa84cb…`, 873,642 B, 1,501 docs, 0 unresolved) always wins; tam05's
  owner verifier expects its own 2-prune scene (`1aff2de2…` / normalized
  `0f3d295e…`) and fails `massage_room_scene_patch` on the composed tree.
- 96-file tam04 overlay leaves an orphan meta that is a hard CI error on
  `prepare_project.py@4fcdb10`; 95-file overlay is clean.
- tam05's flattened TMP SRP ShaderGraph filenames fail agent-45's full gate and
  `compose_gate.py`; renaming the 3 graphs + metas to the original stems
  (GUIDs/bytes unchanged, tree digest `7dd22361…`) makes both gates PASS.
- Unity 6000.0.85f1 editor/license is unavailable on this host; all results are
  static verification. Unity import/compile/Metal render remains **PENDING**.

## Findings

Inputs confirmed from disk:

- Outer export zip `taming-unity-export-new.zip`: 271,248,264 B, sha256
  `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`;
  inner `taming-unity-export.zip`: 268,010,617 B, sha256
  `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`;
  inner `taming-scripts.zip`: 3,191,666 B, sha256
  `b2536758e2dcf5a2e826b4d3a6f317dec7e0390e0d133d87a7101c3402235063`.
- `prepare_project.py@4fcdb108046176bd626e7ed0981ce727f546e13f`:
  `Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`
  and `prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24` →
  7,190 files, 406,082,140 B, digest
  `ed6fb5a644b4f298bd846b081d2b25530a78791b39cfc7f755152b864d5cc8a6`
  (396 `.cs`, 24 DLLs, 9 scenes; pristine MassageRoom sha256 `e0e3670c…`,
  875,343 B, 1,506 docs, 483 MB, 3 scriptless + 2 unresolved-script docs).
- tam04 overlay: `agent-56/tam04@a794459a0000219a6783af2b0c034406849584d4`
  (manifest sha256 `3f2f7f9e0eea67b5f9ddee9295ea2f20599c7bc375d4b9fa34f5a14b3847b0be`,
  96 files = 28 replace + 68 add, 927,819 B; 95-file variant 927,541 B).
- tam05 overlay: `agent-52/tam05@b4bf4545065f7d8910b25e5b69d5a713ef04d051`
  (manifest sha256 `00e90ce7b2564c8c5f4a77f89dcd26ba22080ec54a56ac7854901e67bd6356ff`,
  `apply_tam05.py` sha256 `52fbd3f9…`, `verify_overlay.py` sha256 `99cc5bcc…`,
  91 files + 6 removed stub files).

Conflicts found (full detail in `evidence/composition_evidence.json`):

1. **C1 zero-byte orphan meta (hard CI error on 96-file tam04 overlay).**
   `prepare_project.py@4fcdb10` drops 5 files including
   `_PrivateImplementationDetails_.cs` (raw export has no meta for it). The
   96-file tam04 overlay still adds `_PrivateImplementationDetails_.cs.meta`:
   CI `validate_taming_project.py` reports 2 errors instead of 1 (extra:
   `duplicate exported file must be dropped: .../_PrivateImplementationDetails_.cs.meta`),
   agent-45 full gate fails with `ERR_ORPHAN_META`, and `compose_gate.py` fails
   `files.dropped_absent` + `metas.unique_and_no_orphans`. The 95-file overlay
   has none of these failures. tam04's owner verifier (`verify_project.py@259a48c`,
   sha256 `89e6710a…`) fails on both 95 and 96 trees under 4fcdb10
   (`scripts.zero_byte_has_meta`, `scripts.key_meta_..._PrivateImplementationDetails_.cs.meta`);
   agent-15's proposed patch (sha256 `ce0f967c…`, patched verifier `36755951…`)
   makes it PASS 95/0 on tam04-only and both composed 95 trees, and fail only
   `scripts.no_orphan_cs_meta` + `scripts.zero_byte_absent_dropped_by_prepare`
   on 96 trees.

2. **C2 MassageRoom scene ownership (verifier incompatibility).**
   tam05 prunes 2 unresolved-script MBs (`1108` ActionOrder / `MassageDebugTool`,
   `1388` Debug / `LanguageDebugSwitcher`) → sha `0d956730…`, 874,596 B,
   1,504 docs, 481 MB, leaving scriptless `1209`, `1333`, `1412`. tam04 replaces
   the scene with a 5-orphan prune (`1108`, `1388`, `1209`, `1333`, `1412`) →
   sha `21fa84cb…`, 873,642 B, 1,501 docs, 478 MB, 0 unresolved/scriptless,
   normalized `94b2556c…`. Order A: tam05 logs `scene_unchanged` (no write).
   Order B: tam05 logs `scene_prune` (`0d956730…`) then tam04 overwrites it.
   Final trees identical; tam04 is sole effective scene owner. tam05 owner
   verifier fails `massage_room_scene_patch` (14/15; scene sha `21fa84cb…`
   vs expected `1aff2de2…` / normalized `0f3d295e…`, unresolved 0, removed docs
   gone true) and with `--baseline-project` also `baseline_tree_diff`
   (14/16: added 95 / removed 6 / changed 67; 67 tam04-added files and 3
   tam04-changed settings files — `Packages/manifest.json`,
   `ProjectSettings/ProjectSettings.asset`,
   `ProjectSettings/ProjectVersion.txt` — are not in tam05's allow-list; the
   verifier JSON truncates `unexpected_added` to 20 entries).

3. **C3 TMP SRP ShaderGraph flattened filenames (inherited tam05 gap).**
   Graphs are stored as `TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph`,
   `TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shadergraph`,
   `TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph` while `m_Path` is
   `TextMeshPro/SRP`; Unity would generate
   `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-...` instead of
   `TextMeshPro/SRP/TMP_SDF-...`. On composed 95: agent-45 full gate FAIL
   (26 checks / 3 failures: `audit.no_unexpected_warnings`,
   `audit.shadergraphs_valid_and_named`, `audit.no_shadergraph_name_mismatch`)
   and `compose_gate.py` FAIL (13 checks / 1 failure
   `shadergraph.canonical_names`). Renamed tree (GUIDs/bytes unchanged, digest
   `7dd22361c5b71bee4e2ff426a27c6dcc41baf27cf9b0df0ea6c7a3489c51b28c`):
   agent-45 full gate **PASS 26/26**, `compose_gate.py` **PASS 12/12**.
   tam05's own verifier then fails 4 checks (`stub_guid_preservation`,
   `shader_names_match_stubs`, `tmp_shadergraphs_and_half`,
   `massage_room_scene_patch`) because it hard-codes the flattened manifest
   paths (`provenance.graph_stem`).

4. **C4 owner verifiers are not composition-aware.** See C1/C2/C3. Neither
   owner verifier is wrong about its own slice; both produce false failures
   when run unmodified on the composed tree.

5. **C5 CI dummy-shader warning is a substring false positive.**
   `UI_HeartSaturation.shader` and `UI_Multiply.shader` line 2 comments mention
   `DummyShaderTextExporter`; exact marker lines `//DummyShaderTextExporter` =
   0 in the composed tree. CI `validate_taming_project.py` checks the substring
   and warns `2/56 shader(s) are AssetRipper DummyShaderTextExporter stubs`.
   agent-45 `ref_audit` and `compose_gate.py` report `dummy_shaders=0`;
   `compose_gate.py` emits non-fatal warning `CI_DUMMY_SUBSTRING_FALSE_POSITIVE`.

6. **C6 pre-existing, not composition.** CI validate still reports 1 hard error:
   6 C# files (18 occurrences) with unrecovered IL markers from upstream tam02
   (present on pristine too). agent-45 full gate tolerates the 3
   `WARN_TMP_STORED_FONT_GUID_UNRESOLVED` warnings.

Verifier matrix (identical for order A and order B):

| Tree | tam04 owner verify | tam04 fixed verify | tam05 owner verify | CI validate@4fcdb10 | agent-45 full gate | compose_gate |
|---|---|---|---|---|---|---|
| tam05 only | — | — | PASS 15/15 (16/16 baseline) | 1 err / 2 warn | FAIL 26 / 4 | FAIL 11 / 6 |
| tam04 only 95 | FAIL 94 / 2 | PASS 95 / 0 | — | 1 err / 1 warn | — | — |
| tam04 only 96 | FAIL 94 / 1 | FAIL 95 / 2 | — | 2 err / 1 warn | — | — |
| composed 95 | FAIL 94 / 2 | PASS 95 / 0 | FAIL 14/15 (14/16 baseline) | 1 err / 1 warn | FAIL 26 / 3 | FAIL 13 / 1 |
| composed 95 renamed | — | — | FAIL 11/15 (4 checks) | — | PASS 26/26 | PASS 12/12 |
| composed 96 | FAIL 94 / 1 | FAIL 95 / 2 | FAIL 14/15 | 2 err / 1 warn | FAIL 26 / 4 | FAIL 12 / 3 |

## Changes

New files only under `taming/assets/agent36_composition_gate/` and this report
on branch `agent-36/help-tam05` (base `b4cdd43`); no existing files, overlays,
or `main` touched.

- `taming/assets/agent36_composition_gate/compose_gate.py` (29,925 B, sha256
  `c0aec07b22bd…`) — composition-aware static gate (profiles `composed` /
  `structural`; checks dropped files, overlay disjointness, scene prune /
  unresolved MB / canonical hash, ShaderGraph stems + generated-name contract,
  exact dummy markers vs substring warning, material shader GUID/fileID
  contract, duplicate/orphan metas, `.cs.meta` completeness, tam04 settings,
  expected tree digest, order independence).
- `taming/assets/agent36_composition_gate/compose_runner.py` (18,226 B, sha256
  `661a1fc9abfb…`) — end-to-end both-orders runner with idempotency check,
  gate runs and optional owner/CI/agent-45 verifier capture.
- `taming/assets/agent36_composition_gate/test_compose_gate.py` (14,112 B,
  sha256 `8d2207604a6c…`) — 14 synthetic-fixture mutation tests.
- `taming/assets/agent36_composition_gate/evidence/composition_evidence.json`
  (63,194 B, sha256 `b5e4d9c38ea4…`) — full curated evidence.
- `taming/assets/agent36_composition_gate/evidence/gate_composed_95.json`,
  `gate_composed_95_renamed.json`, `gate_composed_96.json`,
  `gate_tam05_only.json` — direct gate outputs.
- `taming/assets/agent36_composition_gate/README.md` (13,203 B, sha256
  `d8692db790a8…`), `manifest.json` (3,086 B, sha256 `5b61fae1144a…`).
- `reports/helpers/tam05-agent-36.md` (this report).

## Verification

Commands run on 2026-12-30 (Windows, Python 3.12):

```powershell
# artifact download + hashes
curl.exe -sS -L --retry 3 -H "Authorization: Bearer $env:PROJECT_TOKEN" `
  -H "Accept: application/vnd.github+json" -H "User-Agent: dgps4-agent-36" `
  -o C:\taming\dl\taming-unity-export-new.zip <artifact 18249570915 zip URL>
Get-FileHash C:\taming\dl\taming-unity-export-new.zip -Algorithm SHA256
# 20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30

# prepare fresh new export
python C:\taming\ci-repo\scripts\taming\prepare_project.py `
  C:\taming\dl\outer\taming-unity-export.zip C:\taming\work\pristine
# Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
# prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False

# apply order A / order B on copies of pristine (CI apply_taming_overlay.py + apply_tam05.py)
python apply_taming_overlay.py <tam04-overlay> <project>   # 95 files, 927,541 B
python apply_tam05.py --project <project> --apply          # 91 written, 28 created, 6 removed, 7 semantic materials

# composition gate (canonical owner overlay, 95-file tam04)
python taming/assets/agent36_composition_gate/compose_gate.py `
  --project C:\taming\work\compA_95 `
  --tam04-manifest <tam04>/manifest.json --tam05-manifest <tam05>/tam05_manifest.json `
  --require-manifests --expected-digest fbbc587d9746802e4b99f33827c8507eb52cbdc0e6f218e519358665d5872b6d `
  --compare-project C:\taming\work\compB_95
# COMPOSE GATE FAIL [composed] C:\taming\work\compA_95
# checks=13 failed=1 files=7279 bytes=407194112 digest=fbbc587d9746802e4b99f33827c8507eb52cbdc0e6f218e519358665d5872b6d
#   FAIL shadergraph.canonical_names
#   WARN CI_DUMMY_SUBSTRING_FALSE_POSITIVE

python .../compose_gate.py --project C:\taming\work\compA_95_renamed ... `
  --expected-digest 7dd22361c5b71bee4e2ff426a27c6dcc41baf27cf9b0df0ea6c7a3489c51b28c
# COMPOSE GATE PASS [composed] C:\taming\work\compA_95_renamed
# checks=12 failed=0 files=7279 bytes=407194112 digest=7dd22361c5b71bee4e2ff426a27c6dcc41baf27cf9b0df0ea6c7a3489c51b28c

python .../compose_gate.py --project C:\taming\work\compA_96 ... `
  --expected-digest e44b11ca42cb5f3b00a1e5320e5208e84f69a8a92e994a364f35ad13b1ee8481
# COMPOSE GATE FAIL [composed] C:\taming\work\compA_96
# checks=12 failed=3 files=7280 bytes=407194390 digest=e44b11ca42cb5f3b00a1e5320e5208e84f69a8a92e994a364f35ad13b1ee8481
#   FAIL files.dropped_absent / shadergraph.canonical_names / metas.unique_and_no_orphans

python .../compose_gate.py --project C:\taming\work\tam05 --require-manifests
# COMPOSE GATE FAIL [composed] C:\taming\work\tam05
# checks=11 failed=6 files=7212 bytes=407175992 digest=96004af389b248fe373b2a98ba12d2b36ff62e5e2d2af25a2776f88f50149a30
#   FAIL scene.tam04_orphans_pruned / scene.no_unresolved_monobehaviours /
#        scene.composed_canonical / shadergraph.canonical_names /
#        scripts.cs_meta_complete / tam04.settings

# reproducible end-to-end runner (both orders, second apply, gate + external verifiers)
python taming/assets/agent36_composition_gate/compose_runner.py `
  --pristine C:\taming\work\pristine --tam04-overlay <tam04_95> `
  --tam05-applier <tam05>/apply_tam05.py --ci-scripts C:\taming\ci-repo\scripts\taming `
  --tam04-verifier <tam04>/verify_project.py --tam05-verifier <tam05>/verify_overlay.py `
  --agent45-gate <agent45>/verify_overlay_gate.py --work C:\taming\runner_work `
  --json-out C:\taming\out\runner_evidence.json
# order_a digest=fbbc587d9746802e4b99f33827c8507eb52cbdc0e6f218e519358665d5872b6d files=7279 bytes=407194112
# order_b digest=fbbc587d9746802e4b99f33827c8507eb52cbdc0e6f218e519358665d5872b6d files=7279 bytes=407194112
# order_independent=True gate_a_ok=False gate_b_ok=False   (exit 1 expected: flattened graph names)
# second apply: tam05 written=0 digest_unchanged=true; tam04 digest_unchanged=true

# synthetic fixture tests
python taming/assets/agent36_composition_gate/test_compose_gate.py
# compose_gate tests: 14 passed, 0 failed, 14 total   (exit 0)
```

Observed external verifier outputs on composed 95 (both orders identical):

- tam04 owner verify: `FAIL (94 checks, 2 failures)` —
  `scripts.zero_byte_has_meta`, `scripts.key_meta_Assets_Scripts_Assembly-CSharp__PrivateImplementationDetails_.cs.meta`;
  `massage_sha256=21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`.
- tam04 agent-15 fixed verify: `PASS (95 checks, 0 failures)` on composed 95;
  `FAIL (95 checks, 2 failures)` on composed 96 (`scripts.no_orphan_cs_meta`,
  `scripts.zero_byte_absent_dropped_by_prepare`).
- tam05 owner verify: `VERIFY FAIL (14/15 checks)` —
  `massage_room_scene_patch` (sha `21fa84cb…`, bytes 873642, normalized
  `94b2556c…`, unresolved 0, removed docs gone true); with baseline
  `VERIFY FAIL (14/16 checks)` adding `baseline_tree_diff` (added 95 / removed
  6 / changed 67; 67 tam04-added + 3 tam04-changed settings files unexpected;
  list truncated to 20 entries). On tam05-only: `VERIFY PASS (15/15)` /
  `(16/16)` with baseline.
- CI `validate_taming_project.py@4fcdb10` on composed 95: exit 1, 1 error
  (6 C# IL-marker files, 18 occurrences, upstream tam02) and 1 warning
  (`2/56 shader(s) are AssetRipper DummyShaderTextExporter stubs` — substring
  comment false positive). On composed 96: 2 errors (adds duplicate exported
  file `_PrivateImplementationDetails_.cs.meta`).
- agent-45 gate full on composed 95: FAIL 26 checks / 3 failures
  (`audit.no_unexpected_warnings`, `audit.shadergraphs_valid_and_named`,
  `audit.no_shadergraph_name_mismatch`; audit errors 0, warnings 3
  `WARN_TMP_STORED_FONT_GUID_UNRESOLVED` + 3 graph-name mismatches). On renamed
  tree: PASS 26/26 (audit errors 0, only the 3 tolerated font warnings). On
  composed 96: FAIL 26 / 4 adding `audit.no_unexpected_errors` (`ERR_ORPHAN_META`).

What failed and why: Unity editor batchmode import/build/render could not be
run (no Unity 6000.0.85f1 editor/license on host); all results are static.
The current owner overlay trees fail `compose_gate.py` only on
`shadergraph.canonical_names` (C3), and `compose_runner.py` exits 1 for that
reason; the renamed check demonstrates the passing state. CI's 1 hard error is
pre-existing upstream tam02 IL markers, not introduced by composition.

## Handoff / Next steps

- **tam04 owner / integrator:** ship the 95-file overlay (drop
  `_PrivateImplementationDetails_.cs.meta`) on CI ≥ 4fcdb10, or land
  agent-15's `owner-fix-proposal.patch` (`taming/tam04/helpers/agent-15/evidence/owner-fix-proposal.patch`).
- **tam05 owner:** rename the 3 TMP SRP `.shadergraph` + `.meta` to
  `TMP_SDF-HDRP LIT`, `TMP_SDF-HDRP UNLIT`, `TMP_SDF-URP Lit` (or apply
  agent-45's `fix_srp_shadergraph.py --apply`), and update
  `tam05_manifest.json` / `verify_overlay.py` to use on-disk stems instead of
  `provenance.graph_stem`; accept the tam04 5-prune MassageRoom scene
  (`21fa84cb…` / normalized `94b2556c…`, 1,501 docs, 0 unresolved) and allow
  tam04 overlay paths in `baseline_tree_diff` (or run `compose_gate.py` as the
  composed-tree gate).
- **Integrators/CI:** after both overlays, run
  `compose_gate.py --profile composed --require-manifests --expected-digest <composed digest>`
  plus agent-45's full gate on the renamed tree; both pass on the remediated
  composed tree (`7dd22361…`). Optionally reword the two UI shader comments or
  match the exact marker line in CI to remove the dummy-shader warning.
- **Unity PENDING probe (next console/editor host):** batchmode import the
  composed 95 renamed tree, confirm the 3 ShaderGraph-generated shader names
  resolve `TextMeshPro/SRP/TMP_SDF-*`, all 54 materials bind with 0 missing
  scripts in MassageRoom, and URP global settings / DefaultVolumeProfile
  regeneration (agent-35/agent-50 blockers) still need the editor.
- Board: `tam05` is already done by owner agent-52; this helper slice is
  delivered on `agent-36/help-tam05` with `helper-done`. Announce the
  composition matrix and gate in `#tam05` and `#lobby`.
