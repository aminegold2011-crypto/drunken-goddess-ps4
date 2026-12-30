# Agent-51 / p49 capture bundle (text-only, seeded-save Continue late-flow WARP capture)

- Original exe sha256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151393064 bytes)
- Game args: `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`
- Trace: `trace.jsonl` (705 records, sha256 `2fa91e578cb3c0ac5ef1d9c0a0d905cc76fc68b0984b754f86bef394a782a791`)
- Selected screenshots: 16 (decoded PNG total 8947936 B; base64 text 12087592 B)
- Raw run: 87 screenshots, 68 real SendInput records
- Every screenshot is 960x540, <= 1 MiB, captured by BitBlt in the interactive console session.
- PNG bytes are stored as `shots/<name>.png.b64` (exact base64) with `shots/<name>.png.sha256` sidecars.

## Decode

```python
import base64, pathlib
p = pathlib.Path('shots/001_example.png.b64')
pathlib.Path('001_example.png').write_bytes(base64.b64decode(''.join(p.read_text().split())))
```

## Curated screenshots

| # | stage | seq | state | golden ref (measured score) | png sha256 | description |
|---|-------|-----|-------|-----------------------------|------------|-------------|
| 1 | `seed_title_continue` | 86 | `title_main_menu_continue_lit` | `139_title_after_save_b.png` (0.0546) | `b86603c02d6d7dca25d0d15e8759883685121009bdb1698842a7d003c4ac0572` | title screen after seeded SystemData.sav: Continue enabled (139_title_after_save_b) |
| 2 | `continue_bar_round1` | 146 | `bar_round1_turn1` | `058_bar_viewhand.png` (0.0876) | `9c8b8cb58a6595921068bb0c082eee98d03c7831c22680ce8e7d1a2b6fcd2c88` | Continue from seeded autosave -> bar Level 1 Round 1 Turn 1 board |
| 3 | `continue_bar_round1_b` | 153 | `bar_round1_turn1` | `058_bar_viewhand.png` (0.0918) | `a9e6d15ac7e2a82bb1518ccad624bafd61364873342408caa09533eef2801c95` | bar Round 1 Turn 1 board, 1.5 s later |
| 4 | `ingame_pause_menu` | 169 | `ingame_pause_menu` | `127_ingame_pause4.png` (0.0491) | `f7c58fe87439db04f5214828cb7df84145adb630862c5c76fef5b0bde694161e` | ESC in-round -> pause menu overlay on the bar screen |
| 5 | `ingame_settings_general` | 181 | `ingame_settings_general` | `129_ingame_settings2.png` (0.033) | `a918cdf188593bcf383c05b443acaf89c5f82576b91a71843e47a8e49eb92556` | in-game Settings General tab (opened from pause menu) |
| 6 | `ingame_settings_sound` | 193 | `ingame_settings_sound` | - | `03a89505213abdf3ee710f56fb091b6db903223c94fb2f410498fbbf3ae28b70` | in-game Settings Sound tab (click 482,156) |
| 7 | `ingame_settings_language` | 205 | `ingame_settings_language` | `012_settings_language.png` (0.0516) | `0918244d44142703850d20c88dbb909aba9eef8c8fedd8c3acc85966920531fc` | in-game Settings Language tab |
| 8 | `back_to_pause` | 217 | `back_to_pause` | - | `a3c69842c99a7e74607e5598c674b75351b800259f901943ac0d9dc18ecaa8a7` | Back from Settings Language tab -> pause menu again |
| 9 | `pause_closed` | 229 | `pause_closed` | - | `37601f5ef954fd7618048d5624a0f8d7cff4e619ea0b764a9642227628099b1e` | pause closed (resume button) -> back to bar screen |
| 10 | `bar_resumed` | 236 | `bar_resumed` | `057_bar_idle_1.png` (0.1072) | `ef1469d595f6d2890717d34473944e50575b22325a28632c5331e303638ec424` | bar Round 1 Turn 1 resumed after closing pause/settings |
| 11 | `drink_select` | 342 | `drink_select` | `086_drink_choose_mid.png` (0.061) | `d2ab63830429f4eac7729ef337d56d7c067e645a46c616760e683b13f9950d5f` | drink selection: 3 glasses with ? marks, Choose, View Status |
| 12 | `turn2_board_ready` | 376 | `turn2_turn2_board` | - | `3d9e506414cc677fd61a909b5a8880adabf356aee97723dd26a72c5537cfd7b9` | after first-drink cutscene advance: Turn 2 screen classified as 'turn2_board' |
| 13 | `turn2_viewhand` | 388 | `turn2_view_hand` | `094_turn2_viewhand.png` (0.195) | `88a258f59d4f2d49b89b0c1a7c59b388ab7c8ac996a511fe73391cb7ff1ef309` | Turn 2 View Hand overlay (skill card inspect) |
| 14 | `turn2_after_viewhand_back` | 407 | `turn2_bar` | - | `71fb4c746a85749b31cd4c071afdbbbd2e3404119d6081e204485aaabc900e5c` | Back from Turn 2 View Hand overlay |
| 15 | `level_popup` | 622 | `level_popup` | `118_after_fade.png` (0.0) | `61ec609e7319d26db5d8e887beb1929e22680f3003d2b9635d33dc169eae6d98` | LEVEL tutorial popup with 'Autosave Complete' after round end (118_after_fade) |
| 16 | `level_stats_screen` | 641 | `level_stats_screen` | `121_after_level_ok2.png` (0.01) | `e856215fdbc9577d926cfdf7f2085bbff0c348d2618321a8fb44da0088d1e234` | LEVEL stats result screen (121_after_level_ok2) |

## Verify

```bash
python tools/rev/capture/p49_agent51_verify.py --bundle <bundle-dir>
```

Verification decodes every `.png.b64`, checks its sha256 against the sidecar, manifest, PNG header
dimensions and the matching p02 trace `screenshot` record, and checks the trace sha256.
