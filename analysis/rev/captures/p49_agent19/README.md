# p49 helper agent-19 — original-runtime capture bundle (960x540, fresh launch)

Compact text-only evidence from a scripted fresh launch of the original Windows UE 5.8
shipping build (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`) under D3D11 WARP.
Raw `.png` files stay on the capture runner (`work/p49/final_960x540/`) because
`bin/ps4-git.py` rejects raw image files on delivery branches; each `.png.b64` below
decodes to the exact PNG bytes.

## Provenance

| field | value |
|---|---|
| task / helper | `p49` / helper `agent-19` |
| host / user | `runnervm4wwbs` (Windows Server 2022, 10.0.20348), `runneradmin`, interactive console session, desktop 1920x1080 |
| exe | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| exe SHA-256 / bytes | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` / 151,393,064 |
| game args | `-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash` |
| renderer | D3D11 WARP (Microsoft Hyper-V Video adapter, no GPU) |
| client area | 960x540, `UnrealWindow`, positioned at 0,0; capture method `screen` (desktop BitBlt of the client rect) |
| input | `SendInput` only (11 records: 9 mouse, 2 key) targeting the foreground game window |
| fresh launch | `--fresh-userdata` deleted `LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK` (`SystemData.sav`, `GameData.sav`) and `Local\PUKEY_GODDESS_SHOT_TRICK\Saved\Config` before launch |
| run window | 2026-12-30T08:15:36Z .. 08:17:20Z, elapsed 103.7 s, `session_end.ok=true` |
| profile | `trace.jsonl` 200 records (49 plan steps, 12 wait gates, 13 screenshots, 22 polls) |
| producer | `tools/rev/capture/p49_agent19_capture.py`, `p49_agent19_run_session.ps1`, `p49_agent19_pack.py`, `p49_agent19_verify.py` |

Fresh userdata is required to see the first-run flow: once `SystemData.sav` exists the
build remembers the confirmed language and skips Language Select straight to the Legal
Notice. The `userdata_reset` trace record lists the files removed.

## Contents

| file | description |
|---|---|
| `manifest.json` | `dgps4.capture_bundle/1`: hashes/sizes/states/stats for every screen + session summary |
| `trace.jsonl` | `dgps4.capture_trace/1` JSONL, LF-only (CRLF-normalised from the raw run; `manifest.files.trace.raw_*` keeps the raw hash) |
| `env.json` | `dgps4.capture_env/1` host/runtime/args snapshot, LF-only |
| `scenario_960x540.json` | `dgps4.capture_plan/1` plan that was executed (49 steps, 12-shot/13-shot flow) |
| `repro_check.json` | second independent fresh run vs this bundle's run: all 13 tags/states/dims match, all <= 1 MiB |
| `verify.json` | output of `p49_agent19_verify.py` for this directory (`ok: true`, no errors/warnings) |
| `shots/NNN_<tag>.png.b64` | single-line base64 of the raw PNG (LF-terminated) |
| `shots/NNN_<tag>.png.sha256` | `<sha256>  <basename>\n` sidecar |

## Screens (13 shots, 12 distinct states, all 960x540, all <= 1 MiB)

| # | tag | state | PNG bytes | PNG SHA-256 |
|---|---|---|---|---|
| 1 | `01_lang_select` | `lang_select` | 53,582 | `644518a9f19b11791dbf65308b4c17fe17dda894b05a87efa1686f41d86f820f` |
| 2 | `02_lang_select_confirm_hover` | `lang_select_hover` | 52,830 | `191bf238f022aa7663192791bf37cd7b0a2f217765b24447a787a19fc545aa16` |
| 3 | `03_legal_notice` | `legal_notice` | 28,757 | `bf223c1d9e43e7e922d9dbfc015b04486bf99e3c7843f8d206893b741634b448` |
| 4 | `04_splash_alliance` | `splash_alliance` | 92,208 | `1e02c743f0696c7657caaf53734f91f0a55476150d47543efa45587338c8fb2b` |
| 5 | `04b_boot_video_card` | `boot_video_card` | 543,051 | `2efae52da860140a16ff3ff540834506c068b2badbbe220d693bb331582e6384` |
| 6 | `05_title` | `title` | 521,549 | `0ead9649f8faf2775dbbb2af7c4739f0be10282e2f1f64d746d43d78940b1be2` |
| 7 | `06_settings_general` | `settings_general` | 347,779 | `9876236f58d5ec1d954571b08624af04181ca807ffdb6f3a427f00b12fd098ca` |
| 8 | `07_settings_sound` | `settings_sound` | 364,032 | `766589905a5394b56a3b534c6417aa910bb9fed1c98182047ec6d8a55d7db12e` |
| 9 | `08_settings_language` | `settings_language` | 407,626 | `c1ea17ff1f255860c9bfbe9e7ca7f803ef4960d47af8de853530d55f54501b82` |
| 10 | `09_title_after_settings` | `title` | 573,597 | `2c2ad8bd1f842497f2a65f59325b4302ef89c9493c0f92b002e616017179f669` |
| 11 | `10_difficulty` | `difficulty` | 415,205 | `9a3aea5c6b5744cf53d24b57c056ba40020a87495ceeac6d950b402d6d71ff06` |
| 12 | `11_opening_quote` | `opening_quote` | 4,415 | `5d493ae1e91a84b4114817e8f08c8c636dd19d30b505ff7a4593784081ed6fda` |
| 13 | `12_opening_cutscene` | `opening_cutscene` | 321,846 | `301d43bbd0075f9394cee569c414c54955a11b7a52c879c27909e007b3f6bed8` |

Total PNG bytes: 3,726,477. Largest: 573,597 B (`09_title_after_settings`, limit 1,048,576 B).

## Decode one screenshot

```powershell
python -c "import base64,hashlib,pathlib; p=pathlib.Path(r'analysis/rev/captures/p49_agent19/shots/001_01_lang_select.png.b64'); png=base64.b64decode(p.read_bytes()); side=pathlib.Path(str(p)[:-4]).with_suffix('.png.sha256').read_text().split()[0]; assert hashlib.sha256(png).hexdigest()==side; pathlib.Path('001_01_lang_select.png').write_bytes(png); print(len(png), side)"
```

## Verify the bundle

```powershell
python tools/rev/capture/p49_agent19_verify.py --bundle analysis/rev/captures/p49_agent19 --json-out analysis/rev/captures/p49_agent19/verify.json
```

Exit 0 means: manifest/trace/env/scenario hashes and byte counts match; the trace is
LF-only, `seq` contiguous, one fresh launch of the expected exe SHA-256 with the WARP
flags, real `SendInput` records, wait gates and `session_end ok`; every `.png.b64`
decodes strictly to <= 1 MiB, matches its `.sha256` sidecar and trace record, passes an
independent chunk-CRC/inflate/unfilter PNG decode, and reproduces the manifest
`pixel_sha256`, the trace luma statistics and the trace 16x9 luma signature; >= 6
distinct states with unique pixel digests; no raw `.png` in the bundle.
