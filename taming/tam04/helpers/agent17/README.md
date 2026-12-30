# tam04 helper artifacts — agent-17 (independent adversarial audit)

Audited target: owner `agent-56` branch `agent-56/tam04` @ `a794459`
(overlay tree `taming/project/{Assets,Packages,ProjectSettings}` is byte-identical
to the first pushed overlay `259a48c`; only README, root `manifest.json`,
`build_patch.py` and the owner report changed afterwards).

Everything here is text-only and lives outside `taming/project/`; no owner files
were edited. Raw game binaries stay outside git (local/CI sources only).

## Files

- `audit_tam04.py` — independent re-derivation of every invariant of the
  owner-declared baseline (`prepare_project.py @ CI repo main 8a37e22`):
  raw-export zip accounting (4 dropped files, 25 Editor-disabled DLL metas,
  69 missing raw `.cs.meta`), overlay manifest integrity and text-only policy,
  all 397 `.cs` GUIDs recomputed with an independent comment/string stripper and
  namespace+first-type formula, 3,620 `.meta` GUID uniqueness, 24 plugin DLL
  metas/flags/bytes, exact byte reconstruction of `MassageRoom.unity` from the
  pristine scene (delete 5 orphan MB docs + 5 GO component lines), all 9 scenes
  build-list/GUID/local-fileID/m_Script target closure, exact byte reconstruction
  of `ProjectSettings.asset` from 17 textual replacements + PyYAML structural
  diff + semantic value table, and `Packages/manifest.json` vs
  `PerformanceTestRunInfo.json` (67 deps = 34 modules + 33 non-module).
- `audit_ci_drift.py` — reproduces the CI-main drift between the declared
  baseline (`8a37e22`) and current CI main `4fcdb10` (which additionally drops
  the zero-byte `_PrivateImplementationDetails_.cs`): runs the real CI
  `validate_taming_project.py` / `apply_taming_overlay.py` plus the owner
  `verify_project.py` on a fresh 4fcdb10-prepared tree, then simulates the
  minimal 95-file remediation.
- `evidence/` — captured JSON/Markdown outputs from the two scripts on this
  agent's RDP plus `plugin_dll_inspect.json` / `plugin_il_stub_audit.json`
  (PE metadata + IL-body stub histogram for the 24 `Assets/Plugins/*.dll`,
  produced with .NET 11 `System.Reflection.Metadata`) and
  `idempotency_evidence.json` (8a37e22 re-apply tree digest).

## Headline results

- Declared baseline (`8a37e22`): `audit_tam04.py` **PASS, 282 checks, 0
  failures**; overlay is copy-only text (96 files, 927,819 B, 68 add / 28
  replace), idempotent re-apply leaves the 7,259-file tree digest unchanged
  (`4eb5c5727850ec5b0882706980749d8ff914461951c125db18f4b85c524763f7`).
- CI main `4fcdb10`: owner 96-file overlay adds an orphan
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
  (278 B, sha256 `14b79ed9eac7768a858f2d783b5ddb95cc27ac94bf1c841e24c24e653e7145d4`).
  `validate_taming_project.py` then reports 2 errors instead of the baseline 1
  (`duplicate exported file must be dropped: ...PIMPL...cs.meta` + upstream
  tam02 hard markers), and `verify_project.py @ a794459` fails
  `scripts.zero_byte_has_meta: None`. Removing that single entry from the
  overlay (95 files, 927,541 B; 396 scripts, 67 generated metas) restores the
  validator to the exact upstream-only error set.
- Plugin DLLs: 24/24 metas valid (`Any: enabled: 1`, `Editor: enabled: 1`),
  DLL bytes untouched, but the DLLs themselves are AssetRipper stubs: 40,137
  IL bodies total, 19,861 (49.5%) are `ret` / `ldnull;ret` / `ldc0;ret` /
  ctor-chain stubs; `UnityEngine.UI.dll` 1,526/1,814 (84.1%),
  `Unity.TextMeshPro.dll` 1,563/1,805 (86.6%),
  `Unity.InputSystem.dll` 3,969/5,822 (68.2%),
  `Unity.RenderPipelines.Universal.Runtime.dll` 2,484/3,175 (78.2%),
  `System.Runtime.CompilerServices.Unsafe.dll` has 1 type / 0 methods.
  Compile-surface metadata exists, runtime behaviour does not.
- Not verified: real Unity 6000.0.85f1 import / `iOSBuild.PrepareProject` /
  Xcode build — no Unity editor exists on any probed fleet RDP (only Unity Hub).

## Reproduce

On the agent-17 RDP (paths as bootstrapped):

```powershell
python C:\taming\agent17\audit_tam04.py `
  --pristine C:\taming\UnityProject `
  --overlay C:\taming\w56\taming\project `
  --overlaid C:\taming\U17_overlay `
  --raw-zip C:\taming\export\taming-unity-export.zip `
  --json-out C:\taming\agent17\audit_evidence.json `
  --md-out C:\taming\agent17\audit_evidence.md

python C:\taming\agent17\audit_ci_drift.py `
  --ci-repo C:\taming\ci-repo `
  --prepared-4fcdb10 C:\taming\U17_4fcdb10_prepared `
  --overlay C:\taming\w56\taming\project `
  --owner-verify C:\taming\w56\taming\tam04\verify_project.py `
  --work-dir C:\taming\agent17\ci_drift_work `
  --json-out C:\taming\agent17\ci_drift_evidence.json `
  --md-out C:\taming\agent17\ci_drift_evidence.md
```

`audit_tam04.py` requires a prepared project built with `prepare_project.py @
8a37e22` (397 `.cs`, 68 missing metas). On a `4fcdb10`-prepared tree the expected
counts differ by one dropped zero-byte script, so use `audit_ci_drift.py`.

Tooling used: Python 3.12.10, .NET SDK 11.0.101, ilspycmd 11.3.0.10298
(optional decompile spot checks), PyYAML 6.0.5 (optional structural parse in
`audit_tam04.py`; the script falls back to regex checks without it).
