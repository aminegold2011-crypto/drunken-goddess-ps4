# p49 owner capture automation (agent-37)

Deterministic capture harness for the **original** Drunken Goddess Reflux
Windows UE 5.8 shipping build (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) running
under **D3D11 WARP** (`-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11
-AllowSoftwareRendering -nosplash`) inside the logged-in Windows console session.

Every screenshot is a live BitBlt/PrintWindow capture of the game window and
every input is a real Win32 `SendInput` event recorded in `trace.jsonl`
(schema `dgps4.capture_trace/1`, p02 envelope). Nothing is synthesized.

## Files

| File | Purpose |
| --- | --- |
| `p49_capture.py` | Declarative plan driver + interactive control server. Launches the exe, positions the window, drives real SendInput keys/mouse, captures client frames as PNG (<= 1 MiB, auto-downscale if needed), writes `trace.jsonl`, `env.json`, `agent_done.json`. |
| `p49_ctl.py` | Control client for `p49_capture.py --mode interactive` (`--file` one batch, or `--batches` a JSON object of batch id -> steps). |
| `p49_scenario_b.py` | Closed-loop fresh-launch replay driver gated on 16x9 luma signature references (`refs/p02_golden_refs.json`, `sigs/boot_title.json`, `sigs/owner_b.json`). |
| `p49_evidence.py` | `make-sigs`, `publish` (raw run -> compact `shots/*.png.b64` + `.sha256` + `manifest.json` + LF `trace.jsonl` + `env.json`/`scenario.json`/`provenance.json`), `decode`, `verify`, `compare`. |
| `p49_verify_independent.py` | Second, independent verifier (own PNG/zlib decoder; re-checks exe hash, trace, manifest, pixel stats, <=1 MiB cap, optional `--tamper-check`). |
| `run_in_session.ps1` | Registers a one-shot Task Scheduler task (`/ru runneradmin /it`) so the driver runs in the interactive console session, where a WARP swapchain can present. |
| `scenarios/` | `boot_title.json` (fresh first-run boot -> title -> settings -> difficulty -> opening quote/cutscene), `late_seeded.json` (scripted plan from seeded autosave), `late_flow_seeded_steps.json` (51 interactive ctl batches used for the owner late-flow run), `scenario_b_stages.json` (Scenario B stage spec). |
| `sigs/`, `refs/` | Luma signatures for boot/owner states and a read-only copy of the p02 golden reference signatures. |

## Requirements

- Original exe populated: `python bin/ps4-fetch.py ensure` (from `C:\dgps4-a37`),
  then check size 151,393,064 B and the sha256 above.
- A logged-in console desktop (the driver refuses to fake capture in session 0);
  the fleet RDP session is 1024x768 and the game window is 960x540 at (0,0).
- Python 3.12 stdlib only (ctypes Win32).

## Reproduce the fresh-launch boot/title bundle

```powershell
# from the repo root, in an interactive console session (or via run_in_session.ps1)
python tools\rev\capture\p49_capture.py --mode plan ^
  --out C:\dgps4-a37\work\p49\runs\boot_title_v3 ^
  --plan tools\rev\capture\scenarios\boot_title.json ^
  --sigs tools\rev\capture\sigs\boot_title.json ^
  --capture-method screen --input-mode auto --fresh-userdata
```

`boot_title.json` uses `launch`, `wait_window`, `wait_nonblack`,
`wait_nearest_sig`/`wait_any_sig`, `wait_change`, `click`, `move`, `key`,
`sleep` and `shot` steps, closed-loop gated on the live frame. It ends with
`session_end` and `process_terminated` in `trace.jsonl`.

## Reproduce the seeded late-flow run (interactive ctl mode)

```powershell
# seeds are real in-game saves (NOT committed): GameData.sav 3985 B
# sha256 a24ddb82... and SystemData.sav 1866 B sha256 7f28e230...
powershell -NoProfile -ExecutionPolicy Bypass -File repo\tools\rev\capture\run_in_session.ps1 ^
  -TaskName DG_P49_A37_LATE -Mode Interactive ^
  -OutDir C:\dgps4-a37\work\p49\runs\late_flow_replay_a37 ^
  -CtlDir C:\dgps4-a37\work\p49\runs\late_flow_replay_a37\ctl ^
  -SeedDir C:\dgps4-a37\work\p49\seed_late -CaptureMethod screen -InputMode auto

python repo\tools\rev\capture\p49_ctl.py ^
  --ctl C:\dgps4-a37\work\p49\runs\late_flow_replay_a37\ctl ^
  --batches repo\tools\rev\capture\scenarios\late_flow_seeded_steps.json --timeout 1800
```

The 51 batches start at seeded Title -> Continue -> bar roam -> Search mode
(interact options, challenge start, lock/select, drink) -> bar rounds (turns 1-4:
drink choose/chosen, skill card, deck discard, Rule Change water chaser) -> LEVEL
result -> in-game pause -> Settings General/Sound/Language -> Drunken Deception
-> `exit`.

## Publish and verify compact evidence

```powershell
# decode a curated subset of a raw run into base64 PNG + sha256 + manifest
python tools\rev\capture\p49_evidence.py publish ^
  --run C:\dgps4-a37\work\p49\runs\late_flow_replay_a37 ^
  --bundle analysis\rev\captures\p49\late_flow ^
  --scenario tools\rev\capture\scenarios\late_flow_seeded_steps.json ^
  --provenance C:\dgps4-a37\work\p49\late_flow_replay_provenance.json ^
  --pick tag1,tag2,... --notes work\p49\late_flow_notes.json ^
  --name p49_owner_late_flow_960x540 --description "..."

# two independent verifiers
python tools\rev\capture\p49_evidence.py verify --bundle analysis\rev\captures\p49\late_flow ^
  --sigs tools\rev\capture\sigs\scenario_b_refs.json
python tools\rev\capture\p49_verify_independent.py --bundle analysis\rev\captures\p49\late_flow
```

`publish` copies only the selected frames as `shots/<raw>.png.b64` +
`shots/<raw>.png.sha256`; it re-decodes every PNG, recomputes stats/signatures
and rejects > 1 MiB frames, trace/pixel mismatches and CRLF traces from the
plan driver. (The p02 interactive harness writes CRLF; `publish` records the raw
trace hash and normalizes newlines to LF without altering records. The owner
`p49_capture.py` writes LF natively.)

`verify` checks manifest hashes, trace hash/record count, exe sha256, PNG
decode/pixel hashes and stats, base64 round-trip, signature match (when
`--sigs` is passed) and the 1 MiB cap. `p49_verify_independent.py` is a second
implementation used for cross-checking.

## Committed bundles

- `analysis/rev/captures/p49/boot_title/` — 13 distinct 960x540 screens from a
  fresh first-run boot (language select, confirm hover, legal notice, splash,
  boot video card, title, settings General/Sound/Language, title again,
  difficulty, opening quote, opening cutscene).
- `analysis/rev/captures/p49/late_flow/` — 21 curated 960x540 screens from the
  seeded Continue interactive run (`search_a37`, 94 raw shots; manifest
  `state`/`note` labels were visually verified from the decoded PNGs via
  `publish --notes` because raw trace tags are calibration names): title with
  Continue, Level 1 Round 2 exploration, talk dialogue + Search choice menu
  (Challenge Femme / Continue Exploring / One Drink, One Chat), challenge intro,
  bar rounds turns 1-4 with Challenge Bonus and glass picks, Drunken Deception
  skills discard (Hand Size Limit Exceeded / Check Lv.1), Rule Change Water
  Chaser cut-in and active-rule round, round-end dialogue, Level Result popup,
  in-game pause MENU, Settings General/Sound/Language, Drunken Deception deck.

A blind re-run of the fixed 51-batch timing script (`late_flow_replay_a37`)
completed at the driver level but visually diverged after the Search menu (see
`reports/tasks/p49.md`); the calibrated reference capture is `search_a37`.

See `reports/tasks/p49.md` for exact commands, hashes, run timings, coverage
and known gaps.
