# Evidence index — agent-10 tam05 finalize

All runs on Windows, Python 3.12.10, against a fresh copy of the NEW export
(run `52768422933`, artifact `18249570915`, 7,194 files; pristine MassageRoom
SHA-256 `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`) and the
owner package `origin/agent-52/tam05` @ `b4bf4545065f7d8910b25e5b69d5a713ef04d051`.
The pristine tree was never mutated; each scenario used a fresh recursive copy.

| file | what it records |
| --- | --- |
| `finalize_check.json` | dry-run on raw owner assets: `state=raw`, 10 planned actions, no writes |
| `finalize_apply.json` | `--apply`: 6 renames + 4 file patches; manifest `00e90ce7...` -> `ba63fd4c...`; `state_after=final` |
| `finalize_second.json` | second `--apply --require-final`: `already_final`, `written=[]` |
| `raw_owner_verify.json` | owner `verify_overlay.py` on raw-owner-applied fresh export: 16/16 PASS |
| `raw_a45_gate.json` | agent-45 gate `--slice-only` on same tree: `GATE FAIL`, 3/20 failed (3 graph name mismatches) |
| `final_owner_verify.json` | owner `verify_overlay.py` on finalized-applied fresh export: 16/16 PASS |
| `final_a45_gate.json` | agent-45 gate `--slice-only` on finalized tree: `GATE PASS`, 20/20, 0 failed |
| `final_a5_verify.json` | agent-5 independent strict verifier on finalized tree: 20/20 PASS (with finalized manifest dir) |
| `apply1.json` / `apply2.json` | finalized `apply_tam05.py` run 1 (91 written/28 created/6 removed/7 mats) and run 2 (0 writes) |
| `tests_owner_final.txt` | `python test_tam05.py` in finalized assets dir: 14 tests OK |
| `tests_finalize.txt` | `python -m unittest discover -s tests -v`: 6 tests OK |

Reproduce (paths are machine-local):

```powershell
Copy-Item -Recurse <owner-assets> C:\work\assets_final
python taming\assets\agent10_tam05_finalize\finalize_tam05.py --assets-dir C:\work\assets_final
python taming\assets\agent10_tam05_finalize\finalize_tam05.py --assets-dir C:\work\assets_final --apply
python C:\work\assets_final\test_tam05.py
Copy-Item -Recurse <pristine> C:\work\patched
python C:\work\assets_final\apply_tam05.py --project C:\work\patched --apply
python C:\work\assets_final\verify_overlay.py --project C:\work\patched --baseline-project <pristine>
python taming\assets\agent45_overlay_gate\verify_overlay_gate.py --project C:\work\patched --slice-only
python taming\assets\agent5_ui_shader_audit\verify_tam05_agent5.py --project C:\work\patched --pristine <pristine> --upstream-tgz <tmp-tgz> --manifest-dir C:\work\assets_final
```
