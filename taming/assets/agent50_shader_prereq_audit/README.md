# agent50 — tam05 shader compile-prerequisite + Spine 4.2 chain audit

Helper slice (agent-50) for `tam05` (Taming Massage Parlor iOS Unity recompile).
Static, deterministic audit tooling and small derived evidence. **No original game
files, binaries, media, or vendored Unity package sources are committed here**; the
127 shader-only package files are fetched on demand by a sha256-pinned script.

## Files

| File | Bytes | Purpose |
| --- | ---: | --- |
| `tam05_shader_audit.py` | 86,479 | Independent overlay + iOS/Metal prereq audit. Modes: `overlay`, `prereq`. |
| `spine_chain_audit.py` | 45,090 | Spine 4.2 skeleton → atlas → page PNG → material → shader chain audit (D2). |
| `vendor_urp_core_shader_only.py` | 20,864 | Self-contained, sha256-pinned fetcher for the 3 shader-only embedded package subtrees (127 files). |
| `test_tam05_audit.py` | 40,273 | 31 stdlib `unittest` tests over synthetic projects. |
| `upstream_reference_manifest.json` | 5,687 | Derived sha256/include metadata for Spine 4.2 CGIncludes and TMP 3.2.0-pre.15 essentials (no source bodies). |
| `recommended_manifest_additions.json` | 86,394 | **Recommendation only** (not applied to tam04/owner overlay): file list, sha256s, source URLs, package.json payloads, verification before/after, remaining blockers/options. |
| `evidence/` | 1,488,106 | 10 trimmed audit JSON outputs + `evidence_index.json` (bytes + sha256 for each). |

Full narrative: `reports/helpers/tam05-agent-50.md` on branch `agent-50/help-tam05`.

## Quickstart

Run from `repo/` (or from this directory for the tests):

```powershell
# 1. Verify an existing project that already has the embedded shader-only packages (no network)
python taming\assets\agent50_shader_prereq_audit\vendor_urp_core_shader_only.py --project C:\taming\candidate_pkg --check

# 2. Vendor the 3 packages into any Unity project (package.json + .hlsl only; no .cs/.asmdef/.meta)
python taming\assets\agent50_shader_prereq_audit\vendor_urp_core_shader_only.py --project <UnityProject>

# 3. Independent overlay verification (exit 0 ok, 1 structural fail, 2 structural pass / prereqs blocked)
python taming\assets\agent50_shader_prereq_audit\tam05_shader_audit.py overlay `
  --baseline <pristine_export> --candidate <overlaid_project> --ref <ref> --require-material-fix --json overlay.json --check

# 4. iOS/Metal compile-prerequisite audit
python taming\assets\agent50_shader_prereq_audit\tam05_shader_audit.py prereq `
  --project <project> --ref <ref> --json prereq.json --check

# 5. Spine 4.2 chain audit (exit 0 PASS, 2 chain pass / shader blocked, 1 FAIL)
python taming\assets\agent50_shader_prereq_audit\spine_chain_audit.py --project <project> --ref <ref> --json spine.json --check

# 6. Unit tests
cd taming\assets\agent50_shader_prereq_audit
python -m unittest test_tam05_audit -v
```

`vendor_urp_core_shader_only.py` fetches from
`https://raw.githubusercontent.com/Unity-Technologies/Graphics/6000.0/staging/Packages/<pkg>/<file>`
and verifies every file against the embedded sha256 table. It never creates `.meta`,
`.cs`, or `.asmdef` files. If a project dir exists under `Packages/<pkg>/`, the audit
requires the actual file to exist inside it (no silent fallback to manifest declaration).

## Status (owner overlay `b4bf4545`, new export run 52768422933)

| Project state | overlay | prereq | spine_chain |
| --- | --- | --- | --- |
| Pristine new export | baseline (59 stubs) | BLOCKED blockers=4 | CHAIN_PASS_SHADER_BLOCKED (0/6 shaders non-stub) |
| Owner overlay | STRUCTURAL_PASS_PREREQ_BLOCKED, 0 structural errors, 59/59 logical replaced, 54/54 mats | BLOCKED blockers=3 | CHAIN_PASS_SHADER_BLOCKED (6/6 shaders, 5/5 includes; blocker: core pkg) |
| Owner overlay + embedded shader-only packages | STRUCTURAL_PASS_PREREQ_BLOCKED, 160→0 unresolved package includes, missing packages 4→2 | BLOCKED blockers=2 (HDRP, shadergraph) | **PASS** |
| Owner overlay + fresh `vendor_urp_core_shader_only.py` run | same as embedded (0 unresolved package includes) | BLOCKED blockers=2 | **PASS** |

Confirmed vs pending:

- **Confirmed (static):** overlay structure/GUIDs/materials/includes/fallbacks/keyword fix;
  package include closure resolves 160/160 pairs once core 17.0.4 + universal 17.0.4 +
  universal-config 17.0.3 shader-only subtrees are embedded; Spine 4.2 chain is intact
  (13 skeletons, 13 atlases, 557 regions, 19 mats, 15 bound, 18 scene refs).
- **Warning (fix pending/integrating):** owner graph files are flattened
  (`Assets/Shader/TextMeshPro_SRP_TMP_SDF-*.shadergraph`), so ShaderGraph would generate
  `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` instead of `TextMeshPro/SRP/TMP_SDF-*`.
  Rename the 3 files to `TMP_SDF-<target>.shadergraph` keeping GraphData `m_Path=TextMeshPro/SRP`.
- **Hypothesis (not Unity-verified):** Unity resolves `#include "Packages/<name>/..."` from
  embedded package folders holding `package.json` + `.hlsl` with no `.meta`, and adds no
  assemblies.
- **Blockers / PENDING:** HDRP + ShaderGraph packages are absent (3 TMP `.shadergraph`,
  option A recommended: defer as explicit PENDING; option B: full ShaderGraph 17.0.4 +
  HDRP 17.0.4). No Unity 6000.0.85f1 editor was run: real import / iOS Metal compile /
  console remain PENDING.

## Embedded package subset

| Package | Version | Files | Bytes | iOS/Metal-reachable files |
| --- | --- | ---: | ---: | ---: |
| `com.unity.render-pipelines.core` | 17.0.4 | 60 | 1,017,801 | 52 |
| `com.unity.render-pipelines.universal` | 17.0.4 | 65 | 503,741 | 63 |
| `com.unity.render-pipelines.universal-config` | 17.0.3 | 2 | 711 | 1 |
| **Total** | | **127** (124 `.hlsl` + 3 `package.json`) | **1,522,253** | **116** |

Embedded shader-only subtrees are used instead of adding registry dependencies to
`Packages/manifest.json` because the project already ships 24 precompiled plugin DLLs
(including `Unity.RenderPipelines.Core.Runtime.dll`, `Universal.Runtime.dll`,
`Universal.2D.Runtime.dll`, `ShaderLibrary`) whose assembly names collide with the
full Unity Graphics package `.asmdef` names, and registry resolution needs network.
