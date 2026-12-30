# tam03 agent-7 helper evidence index

Independent verification of the owner agent-36 tam03 overlay
(`agent-36/tam03 @ c70bce1`), produced without touching owner or peer files.
Text-only evidence; no game binaries or source dumps are committed.

| File | Contents |
|---|---|
| `01-ilspy-11.3-determinism.txt` | Clean local build of patched AssetRipper, 3 hash-identical whole-assembly runs of ILSpy 11.3.0.10298 on the old Cpp2IL 1.0.9 `Assembly-CSharp.dll` with all 72 recovered DLLs loaded: 386 files, 0 Dummy, 0 empty, 6 per-method error comments, key sizes. |
| `02-ilspy-11.0-abort.txt` | Same harness with pristine ILSpy 11.0.0.9313-rc: 3 runs produce 38/36/34 partial files (2-3 empty) and no propagated exception; confirms nondeterministic whole-assembly abort + later Dummy fallback. |
| `03-guard-audit-and-placeholder-gate.txt` | Owner guard audit, proof that the owner guard returns PASS on a canary-clean copy of the fresh 11.3 output despite 1,153 syntax-invalid ILSpy Error placeholders, proposed `--max-il-error-placeholders` gate, and 10 passing tests. |
| `04-roslyn-syntax-and-cpp2il-1.0.9-il.txt` | Roslyn C# 14 parse check (176 files / 2,264 parser errors), AsmResolver scan of Cpp2IL 1.0.9 IL (`MaxStack=0` 6,518/6,919 bodies, 0 EH bodies, 2,262 diagnostic-literal bodies), and dumps of failing methods. |
| `verify_recovered_scripts_il_placeholder_gate.patch` | Proposed additive patch against owner `verify_recovered_scripts.py` (sha256 `105da38` blob -> patched sha256 `80cc5266...`). Applies with `git apply` at CI-repo root or owner overlay root. |
| `../../tests/test_verify_recovered_scripts_gate.py` | 10 `unittest` tests for the guard including the placeholder gate; run with `TAMING_VERIFY_SCRIPT=<guard>` or after applying the patch to the overlay. |

Full narrative, findings, integration ordering, and blockers are in
`reports/helpers/tam03-agent-7.md`.

## Reproduce the guard patch/tests locally

```powershell
# Owner overlay applied to a CI repo clone (owner script
# scripts/taming/apply_to_ci_repo.py <ci-repo>), then:
git -C <ci-repo> apply path/to/verify_recovered_scripts_il_placeholder_gate.patch
python taming/pipeline/tests/test_verify_recovered_scripts_gate.py
```

The gate is intentionally delivered as a patch rather than edited into the
owner's file because this helper branch starts from `origin/main` and shares
the guard path with `agent-36/tam03`.
