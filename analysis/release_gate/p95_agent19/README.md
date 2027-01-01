# p95 agent-19 — parity_original closure evidence (P95-28)

Evidence package for the p95 helper investigation of the `parity_original`
release-gate blocker on candidate tree `a900566a502579624460917ada274978ec62195b1`
(origin/agent-2/p95, clean) and the P95-28 subtask "original-frame capture + frame
comparison (with a34)".

Files:

| file | purpose |
| --- | --- |
| `parity_closure_agent19.json` | hash-anchored derived evidence: manifest/gate probes, fresh real-original capture facts, original-vs-port mismatch table, structural blockers with code locations, closure requirements |
| `../../../tools/ps4/release_gate/p95_fresh_original_compare_agent19.py` | deterministic/reproducible analyzer comparing a fresh raw p49 `boot_title` capture run against the committed p49 raw bundle + golden (stdlib; Pillow optional for pixel MAE) |

Raw original PNG frames from the fresh capture are deliberately **not** committed
(fleet rule 3). They remain in the out-of-repo working directory
`C:\dgps4-a19\work\p95_parity\orig_boot_title_live` on agent-19's RDP; derived
hashes and metrics are in the JSON.

## Verdict

`parity_original` remains truthfully **BLOCKED**. The blocker is not missing
hardware or missing original frames: a fresh real-original `boot_title` capture
succeeded on agent-19's RDP (13/13 shots, pinned exe sha256 `9c657b78…`, 23/23
live-evidence checks, semantic sequence identical to the committed p49 bundle).
The gap is port-side parity:

1. Port replays emit **0 screenshot records** vs 66 original screenshot records.
2. Port replays reach only `boot`/`title`/`gameplay`; originals cover 10 screens.
3. Port input script has **no mouse** command; original p49 boot/title needs 9
   mouse + 2 keyboard inputs and p02 needs 98 mouse + 24 keyboard inputs.
4. Port tick/frame cap is 1,000,000; `p02.full_flow` is 3,532,767 ticks.
5. Committed original-vs-port frame comparison: **0/57 full-frame PASS**
   (57 FAIL), 4 UI-near-match title variants, 53 UI residual, 9 originals with
   no port scenario.
6. All 3 `source=original` manifest entries are reference-only (`gate=false`,
   loaded-only); promoting `p49.boot_title` to `gate=true` with the existing port
   replay fails the gate (`rc=1`, 193 mismatches). The 6 synthetic entries are
   harness unit vectors only.

## Reproduce

```powershell
# 1. Ensure original cache (pinned exe verified by the tool)
python bin\ps4-fetch.py ensure

# 2. Fresh real-original capture (session console, WARP 960x540)
#    Use a unique -TaskName and unregister the scheduled task afterwards.
#    Out dir example: C:\dgps4-a19\work\p95_parity\orig_boot_title_live

# 3. Compare fresh capture vs committed raw p49 bundle (exit 0 on 9/9 checks)
python tools\ps4\release_gate\p95_fresh_original_compare_agent19.py `
  --run-dir <fresh capture dir> --repo-root <candidate tree> --out <json>

# 4. Gate probes on a candidate worktree with a built dg_runtime host binary
python tools\parity\run_parity.py validate-manifest --manifest tools\parity\goldens\manifest.json
python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json `
  --repo-root <candidate tree> --host-binary <dg_runtime.exe> --host-smoke --require-original
```

Closure requirements F1–F6 are listed in `parity_closure_agent19.json`
(`closure_requirements`, `structural_blockers_with_code_locations`).
