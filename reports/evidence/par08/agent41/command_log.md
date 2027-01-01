# par08 / P08-D helper audit — command log (agent-41)

Generated for the evidence bundle in this directory. Host: agent-41 RDP (`C:\dgps4-a41`),
Windows, Python 3.12.10. No original game binary or media is committed here.

## Inputs and pins

| Item | Pin |
|---|---|
| Board task / row | `par08` / **P08-D** (story audio/video cue links vs original cue tables / 14-cue trace) |
| Pinned candidate commit | `2c594d427ecd8ce812937b0572227aa940326d69` (source tree `C:\dgps4-a41\work\par08_agent41\cand`; all 35 audited candidate files re-checked byte-identical to this commit via `git show` — 35/35) |
| Candidate worktree | `C:\dgps4-a41\work\par08_agent41\cand` (pinned detached tree; source files verified against commit) |
| Fresh host runs | `C:\dgps4-a41\work\par08_agent41\run1\trace.jsonl` and `run2\trace.jsonl`, SHA-256 both `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58` (99,258 B) |
| Fresh p13 recovery | `C:\dgps4-a41\work\par08_agent41\av_cues_recovered_fresh.json` SHA-256 `25f47d646129ac437d171a33358c6ec7e9cf89024f5481737607dd5f15f73b73` (6,852,781 B) |
| Fresh exe verification | `reports/evidence/par08/agent41/av_cues_exe_verify_fresh.json` SHA-256 `e591dcc4713bd4650b56dd5e463df0198d0fdc89532bb7f44ca18036391d6557` (51,962 B); captured earlier in this helper session against original CONFIG exe SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151,393,064 B) |
| Canonical extracted PKG uroot | `C:\dgps4-a41\work\p93_agent41\extract_fresh\uroot` (85 `movies/movie_XX.mp4`, 85 `assets/video/movie_XX.mp4`, three identical `prepared_movies_manifest.json` copies SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B; `eboot.bin` SHA-256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, 6,904,240 B) |
| Canonical PKG audit | `C:\dgps4-a41\work\p93_agent41\audit_fresh\audit_final.json` (74,393 B; generated 2027-01-01T01:19:31Z, 184/184 checks PASS, pins PKG SHA-256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B; ELF SHA-256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B) |
| Canonical ELF local copy | `C:\dgps4-a41\work\p93_agent41\declared_a30\out\drunken_goddess.elf` — locally re-hashed in this audit: SHA-256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B |
| Owner report (read-only cross-check) | `origin/agent-26/par08:reports/tasks/par08.md`, commit `c7af6d672354c42e0c58afc665ce947c6e4fc3f5`, 40,048 B, SHA-256 `ae3c62106045c2c1e0cd9d3301a1b597454c1a10fca8a6186f2dac27507c8539` |
| Original cache note | `C:\dgps4-cache` is absent on this RDP in this final pass (`Test-Path C:\dgps4-cache` -> `False`). Original-exe and original-cache re-hashing was not rerun here; this audit uses the committed original-derived manifests plus the freshly captured `av_cues_exe_verify_fresh.json` above. |

## Primary command

Run from `C:\dgps4-a41`:

```powershell
$env:PYTHONIOENCODING='utf-8'
python repo\tools\par08\agent41_av_cue_audit.py `
  --candidate C:\dgps4-a41\work\par08_agent41\cand `
  --fresh-dir C:\dgps4-a41\work\par08_agent41 `
  --uroot C:\dgps4-a41\work\p93_agent41\extract_fresh\uroot `
  --audit-final C:\dgps4-a41\work\p93_agent41\audit_fresh\audit_final.json `
  --elf C:\dgps4-a41\work\p93_agent41\declared_a30\out\drunken_goddess.elf `
  --exe-verify C:\dgps4-a41\repo\reports\evidence\par08\agent41\av_cues_exe_verify_fresh.json `
  --git-repo C:\dgps4-a41\repo `
  --out C:\dgps4-a41\repo\reports\evidence\par08\agent41\audit.json
```

Console output:

```text
{"wrote": "C:\\dgps4-a41\\repo\\reports\\evidence\\par08\\agent41\\audit.json", "bytes": 184705, "sha256": "e13cb0793e53cbcf245fb2939cbea041b0c0ae6f7d5410cf8be94b71483a6e67", "verdicts": [{"P08-D.1": "PASS"}, {"P08-D.2": "PASS"}, {"P08-D.3": "MISMATCH"}, {"P08-D.4": "PASS"}, {"P08-D.5": "MISMATCH"}, {"P08-D.6": "BLOCKED"}, {"P08-D.7": "BLOCKED / PS4 PENDING"}]}
```

Artifact pins:

- `tools/par08/agent41_av_cue_audit.py` — 95,598 B, SHA-256 `fbda26daa139d795c0d7afa7d11bee4096fadd5957a25bee49d0c824ba8b0a15` (tool version 1.0.0, schema `dgps4.par08.agent41-audit/1`).
- `reports/evidence/par08/agent41/audit.json` — 184,705 B, SHA-256 `e13cb0793e53cbcf245fb2939cbea041b0c0ae6f7d5410cf8be94b71483a6e67`.
- Re-ran the same tool to a scratch output and compared SHA-256: byte-identical (`e13cb079...` both runs).

## Supporting command log (read-only verification)

1. `git -C repo log -1 --format="%H %ci %s" 2c594d427ecd8ce812937b0572227aa940326d69` -> commit exists; candidate worktree files were compared to `git show 2c594d42...:<path>` for all 35 input paths (35/35 SHA-256 match, recorded in `inputs.candidate_tree_vs_pinned_commit`).
2. `python repo\tools\par08\agent41_av_cue_audit.py ... --out C:\dgps4-a41\work\par08_agent41\audit_rerun.json` -> same SHA-256 as committed `audit.json`.
3. `Test-Path C:\dgps4-cache` -> `False`.
4. `(Get-FileHash work\p93_agent41\extract_fresh\uroot\eboot.bin -Algorithm SHA256).Hash.ToLower()` -> `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`.
5. `(Get-FileHash repo\reports\evidence\par08\agent41\av_cues_exe_verify_fresh.json -Algorithm SHA256).Hash.ToLower()` -> `e591dcc4713bd4650b56dd5e463df0198d0fdc89532bb7f44ca18036391d6557`.

All derived counts, hashes and mismatch lists referenced in `reports/helpers/par08-agent-41.md` are present in `audit.json`.
