# Agent-36 tam05 helper — tam04 + tam05 cross-overlay composition gate

Text-only helper slice for board task `tam05` (Taming Massage Parlor, Unity
6000.0.85f1). It answers the cross-overlay question that neither owner task
covers on its own: **what happens when the tam04 project-repair overlay
(`agent-56/tam04`) and the tam05 rendering overlay applier
(`agent-52/tam05`) are applied to the same fresh export, in both orders?**

Everything here is stdlib-only Python plus small derived JSON evidence. No
Unity editor, no network access at runtime, no original game assets or raw
overlay bodies are committed. Static verification only: no Unity 6000.0.85f1
editor/license is available on this host, so Unity import/compile/Metal render
remains **PENDING** and is not claimed.

## Inputs tested

- Fresh export run `52768422933`, artifact `18249570915`
  - outer zip `taming-unity-export-new.zip` 271,248,264 B
    sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`
  - inner `taming-unity-export.zip` 268,010,617 B
    sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`
  - prepared with CI `scripts/taming/prepare_project.py` @
    `4fcdb108046176bd626e7ed0981ce727f546e13f`:
    `extracted=7194 dropped=5 plugin_metas_patched=24` → 7,190 files,
    406,082,140 B, tree digest
    `ed6fb5a644b4f298bd846b081d2b25530a78791b39cfc7f755152b864d5cc8a6`
    (396 `.cs`, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1)
- tam04 overlay `agent-56/tam04` @
  `a794459a0000219a6783af2b0c034406849584d4` (overlay commit `259a48c`,
  manifest sha256 `3f2f7f9e…`, 96 files = 28 replace + 68 add; the proposed
  95-file variant omits `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`)
- tam05 applier `agent-52/tam05` @
  `b4bf4545065f7d8910b25e5b69d5a713ef04d051` (manifest sha256 `00e90ce7…`,
  `apply_tam05.py` sha256 `52fbd3f9…`, 91 files + 6 removed stubs + conditional
  MassageRoom prune)
- agent-45 overlay gate `agent-45/help-tam05` @
  `e841e7914c86e0e1474938069b76b7932410d578` (independent audit/gate, used as
  a cross-check)
- agent-15 tam04 fix proposal `agent-15/help-tam04` @
  `a756c2b14bd1e71467fa6a76747ff4ffbf487074` (owner-fix-proposal.patch sha256
  `ce0f967c…`; patched tam04 verifier used as cross-check)

## Confirmed findings

1. **Overlay target sets are disjoint.** tam04's 96 file paths ∩ tam05's 91
   file targets = ∅; tam04 ∩ tam05's 6 removed stub targets = ∅. All
   composition effects are therefore additive except the MassageRoom scene,
   which both overlays can write.

2. **Both apply orders converge to the exact same bytes.**
   - 95-file tam04 + tam05: 7,279 files, 407,194,112 B, tree digest
     `fbbc587d9746802e4b99f33827c8507eb52cbdc0e6f218e519358665d5872b6d`
     (+95 / −6 / 67 changed vs pristine), identical for
     tam04→tam05 and tam05→tam04.
   - 96-file tam04 + tam05: 7,280 files, 407,194,390 B, digest
     `e44b11ca42cb5f3b00a1e5320e5208e84f69a8a92e994a364f35ad13b1ee8481`,
     also order-independent. The **only** difference between the 95 and 96
     trees is the orphan `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`.
   - Second apply is idempotent: re-running `apply_tam05.py --apply` on the
     composed tree reports `written=0`, `scene_unchanged`, digest unchanged;
     re-applying the tam04 overlay leaves the digest unchanged.

3. **MassageRoom scene ownership conflict (verifier-level, not tree-level).**
   Both overlays prune unresolved MonoBehaviours, differently:
   - tam05 conditionally prunes 2 (`1108` `ActionOrder`/`MassageDebugTool`,
     `1388` `Debug`/`LanguageDebugSwitcher`, unresolved script GUIDs) →
     scene sha256 `0d956730…`, 874,596 B, 1,504 docs, 481 MB, leaving 3
     scriptless MBs (`1209`, `1333`, `1412`).
   - tam04 replaces the scene with a 5-orphan prune (`1108`, `1388`, `1209`,
     `1333`, `1412`) → sha256
     `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`,
     873,642 B, 1,501 docs, 478 MB, 0 unresolved/scriptless, normalized hash
     `94b2556c261cdf524d3f16cbac814d8f78208732ca3571c9bed6400f2232ec3e`.
   - Order A (tam04→tam05): tam05 sees no unresolved MBs and leaves the scene
     untouched (`scene_unchanged`). Order B (tam05→tam04): tam05 prunes its 2,
     then tam04's overlay copy replaces the scene with the 5-prune version.
     Final bytes are identical; **tam04 is the de facto sole owner of
     MassageRoom.unity in the composed project**.
   - tam05's owner verifier expects only its own 2-prune scene
     (`1aff2de2…` / normalized `0f3d295e…`), so it fails
     `massage_room_scene_patch` on the composed tree (14/15) and additionally
     `baseline_tree_diff` with `--baseline-project` (14/16: added 95 / removed
     6 / changed 67; 67 tam04-added files and 3 tam04-changed settings files —
     `Packages/manifest.json`, `ProjectSettings/ProjectSettings.asset`,
     `ProjectSettings/ProjectVersion.txt` — are not in tam05's allow-list; the
     verifier JSON truncates `unexpected_added` to 20 entries).

4. **Zero-byte dropped-file orphan meta is a hard CI error on the 96-file
   tam04 overlay.** CI `prepare_project.py@4fcdb10` drops
   `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`
   (raw export has no `.meta` for it; `dropped=5` = two `AssemblyInfo.cs`,
   `UnityEngine.UnityConsentModule.dll` + `.meta`, and this `.cs`). The
   96-file tam04 overlay still adds `_PrivateImplementationDetails_.cs.meta`.
   On a composed 96 tree:
   - CI `validate_taming_project.py` reports an extra hard error
     `duplicate exported file must be dropped: .../_PrivateImplementationDetails_.cs.meta`
     (2 errors total vs 1 on the 95 tree);
   - agent-45's full gate fails with `ERR_ORPHAN_META` (4 failures vs 3);
   - `compose_gate.py` fails `files.dropped_absent` and
     `metas.unique_and_no_orphans`.
   The 95-file overlay (meta omitted) is clean on all three. tam04's owner
   `verify_project.py@259a48c` hard-requires the dropped script+meta and fails
   on **both** 95 and 96 trees under CI 4fcdb10; agent-15's proposed fix makes
   it PASS 95/0 on tam04-only and both composed 95 trees, and fail only the two
   orphan checks on 96 trees.

5. **TMP SRP ShaderGraph flattened filenames (inherited tam05 gap).** The
   tam05 overlay stores the 3 graphs as
   `TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph` etc. while GraphData
   `m_Path` is `TextMeshPro/SRP`, so Unity would generate
   `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-...` instead of the exported stub
   names `TextMeshPro/SRP/TMP_SDF-...`. On the composed 95 tree:
   agent-45 full gate FAIL 26 checks / 3 failures; `compose_gate.py` FAIL
   13 checks / 1 failure (`shadergraph.canonical_names`). Renaming the 3 graph
   assets + `.meta` to `TMP_SDF-HDRP LIT` / `TMP_SDF-HDRP UNLIT` /
   `TMP_SDF-URP Lit` (GUIDs and bytes unchanged; tree digest
   `7dd22361c5b71bee4e2ff426a27c6dcc41baf27cf9b0df0ea6c7a3489c51b28c`,
   same 7,279 files / 407,194,112 B) makes agent-45 full gate PASS 26/26 and
   `compose_gate.py` PASS 12/12 (with expected renamed digest). tam05's own
   `verify_overlay.py` then fails 4 checks because it hard-codes the flattened
   manifest paths (`stub_guid_preservation`, `shader_names_match_stubs`,
   `tmp_shadergraphs_and_half`, plus the scene check).

6. **CI dummy-shader warning is a substring false positive.** The two
   reconstructed UI shaders (`UI_HeartSaturation.shader`,
   `UI_Multiply.shader`) mention `DummyShaderTextExporter` in a line-2 prose
   comment; there are **0** exact `//DummyShaderTextExporter` marker lines in
   the composed tree. CI `validate_taming_project.py` checks the substring and
   warns `2/56 shader(s) are AssetRipper DummyShaderTextExporter stubs`.
   agent-45 `ref_audit` and `compose_gate.py` report `dummy_shaders=0` and the
   gate emits warning `CI_DUMMY_SUBSTRING_FALSE_POSITIVE` (not a failure).

7. **Pre-existing, not composition:** CI still fails with 1 hard error — 6 C#
   files (18 occurrences) with unrecovered IL markers from upstream tam02
   (same on pristine). agent-45 tolerates the 3
   `WARN_TMP_STORED_FONT_GUID_UNRESOLVED` warnings in full mode. Neither is
   affected by tam04/tam05 composition.

### Verifier matrix (both orders identical)

| Tree | tam04 owner verify | tam04 fixed verify (agent-15) | tam05 owner verify | CI validate@4fcdb10 | agent-45 full gate | compose_gate |
|---|---|---|---|---|---|---|
| tam05 only | — | — | PASS 15/15 (16/16 w/ baseline) | 1 err / 2 warn | FAIL 26 / 4 | FAIL 11 / 6 (expected) |
| tam04 only (95) | FAIL 94 / 2 | PASS 95 / 0 | — | 1 err / 1 warn | — | — |
| tam04 only (96) | FAIL 94 / 1 | FAIL 95 / 2 (orphan checks) | — | 2 err / 1 warn | — | — |
| composed 95 | FAIL 94 / 2 | PASS 95 / 0 | FAIL 14/15 (`massage_room_scene_patch`; 14/16 w/ baseline) | 1 err / 1 warn | FAIL 26 / 3 (graph names) | FAIL 13 / 1 (graph names) |
| composed 95 renamed graphs | — | — | FAIL 11/15 (4 checks) | — | **PASS 26/26** | **PASS 12/12** |
| composed 96 | FAIL 94 / 1 | FAIL 95 / 2 (orphan checks) | FAIL 14/15 (same) | 2 err / 1 warn | FAIL 26 / 4 (+`ERR_ORPHAN_META`) | FAIL 12 / 3 (orphan meta + graph names) |

## Files

- `compose_gate.py` — composition-aware static gate. Checks dropped-file
  absence, overlay manifest disjointness, MassageRoom prune/unresolved state
  and canonical hash, ShaderGraph canonical stems + `m_Path` generated-name
  contract, exact dummy markers vs substring warnings, material `m_Shader`
  GUID/fileID contract (graph `-6465566751694194690`, shader `4800000`),
  duplicate/orphan `.meta` GUIDs, `.cs.meta` completeness, tam04 settings
  (6000.0.85f1 `ee7790f1426a`, 34 modules, 24 plugin DLL metas enabled),
  expected tree digest, and order independence against a second tree.
  Profiles: `composed` (real new-export expectations, default) and
  `structural` (synthetic fixtures). Exit 0 PASS / 1 FAIL / 2 input error.
- `compose_runner.py` — reproducible end-to-end runner: copies a prepared
  project twice, applies tam04→tam05 and tam05→tam04, proves tree equality and
  second-apply idempotency, runs `compose_gate.py` on both, and optionally runs
  tam04/tam05 verifiers, CI validate, and agent-45's gate; writes compact JSON.
- `test_compose_gate.py` — 14 synthetic-fixture tests (no game assets) covering
  every gate check with one-defect mutations; 14/14 pass.
- `evidence/composition_evidence.json` — curated matrix of all inputs, trees,
  scenes, apply orders, verifier results, conflicts C1–C6 and remediation.
- `evidence/gate_composed_95.json`, `gate_composed_95_renamed.json`,
  `gate_composed_96.json`, `gate_tam05_only.json` — direct gate outputs.
- `manifest.json` — file hashes/sizes and evidence summary.

## Usage

```powershell
# 1. Gate an existing composed project (expected digest optional)
python taming/assets/agent36_composition_gate/compose_gate.py `
  --project C:\taming\work\compA_95 `
  --tam04-manifest tam04/project/manifest.json `
  --tam05-manifest taming/assets/tam05_manifest.json `
  --require-manifests `
  --expected-digest fbbc587d9746802e4b99f33827c8507eb52cbdc0e6f218e519358665d5872b6d `
  --compare-project C:\taming\work\compB_95

# 2. Reproduce the whole composition from a prepared project
python taming/assets/agent36_composition_gate/compose_runner.py `
  --pristine PREPARED_DIR `
  --tam04-overlay tam04/project `
  --tam05-applier taming/assets/apply_tam05.py `
  --ci-scripts scripts/taming `
  --tam04-verifier tam04/verify_project.py `
  --tam05-verifier taming/assets/verify_overlay.py `
  --agent45-gate taming/assets/agent45_overlay_gate/verify_overlay_gate.py `
  --json-out evidence/composition_evidence.json

# 3. Synthetic-fixture tests
python taming/assets/agent36_composition_gate/test_compose_gate.py
```

## Remediation for integrators

1. **C1** — Ship tam04 as the 95-file overlay (omit
   `_PrivateImplementationDetails_.cs.meta`) on CI ≥ 4fcdb10, or land
   agent-15's `owner-fix-proposal.patch` so the overlay adapts to the prepared
   tree.
2. **C2** — Treat tam04 as the sole writer of `MassageRoom.unity`; update
   tam05 `verify_overlay.py` to accept the 5-prune scene (`21fa84cb…` /
   normalized `94b2556c…`, 1,501 docs, 0 unresolved) and to allow tam04's
   overlay paths in `baseline_tree_diff` (or run the composition gate instead).
3. **C3** — Rename the 3 TMP SRP `.shadergraph` + `.meta` to the original
   stems (or run agent-45 `fix_srp_shadergraph.py --apply`), and update the
   tam05 manifest/verifier to use on-disk stems instead of
   `provenance.graph_stem`.
4. **C5** — Reword the two reconstructed UI shader comments or match the exact
   marker line in CI (warning only).

## Evidence

`evidence/composition_evidence.json` records exact hashes, file counts, tree
digests, apply-order outputs, verifier outputs, the six conflicts and
remediation steps. `compose_runner.py` reproduced the same composed tree
digest `fbbc587d…` and the same verifier outcomes on 2026-12-30 (runner exit 1
because the current owner overlay still has the flattened graph names; gate
failure list is exactly `["shadergraph.canonical_names"]`).
