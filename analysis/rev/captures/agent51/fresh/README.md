# Agent-51 / p49 capture bundle (text-only, fresh-launch WARP replay)

- Original exe sha256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151393064 bytes)
- Game args: `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`
- Trace: `trace.jsonl` (911 records, sha256 `7988a08e25b714fedfe724ab3bda3f8684d54fcffc55b1e0b7d16c135bbc0e28`)
- Selected screenshots: 14 (decoded PNG total 6858558 B; base64 text 9265093 B)
- Raw run: 95 screenshots, 112 real SendInput records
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
| 1 | `language_select` | 16 | `language_select_first_launch` | `002_probe_02.png` (0.0169) | `cdd3f9c1c46bbcb986cd673ca411fdd03a2c66fac1cb9a6545da7323cd9289de` | first-launch Language Select (15 languages, English preselected, Confirm) |
| 2 | `boot_video_frame_1` | 35 | `boot_logo_video_frame` | - | `4d061d197925ae036a64c467cdbe3f3fce108e7759ffaf05c913b33c1ab79f6d` | boot logo video frame after language confirm (Alliance Arts splash) |
| 3 | `boot_video_and_title` | 68 | `title_main_menu` | `006_video_05.png` (0.0694) | `23685a41f2511635708b2d3c9024cd07cd34044d0f9b9dc8006e217d9a5edb0e` | boot videos -> title screen (New Game, Continue disabled, Settings, Quit Game) |
| 4 | `title_settings_general` | 80 | `title_settings_general` | `010_settings_from_title.png` (0.0061) | `7ae3fcf155057df9dd7067a3088e4f4f13523350dc47bb1e791753f3de1c0eff` | settings_from_title |
| 5 | `title_settings_language` | 96 | `title_settings_language` | `012_settings_language.png` (0.0018) | `ace1623b51bca3925830922570f1960e1e5a4a9fcdaf50657e61bbf6de997e7e` | settings_language |
| 6 | `newgame_difficulty` | 176 | `newgame_difficulty` | `014_after_newgame_click.png` (0.0) | `977eaad04d1008cd66f7aa886e868424ad8b69c5f7ac821283e06ff8d9f7f329` | after_newgame_click |
| 7 | `story_cutscene_1` | 264 | `event_scene_story_dialogue_quote` | `018_story_a1.png` (0.0) | `56f4135879d06dda4a6e2f700c503305529bc57d48533195cd16139573fc97a0` | Event-scene cutscene: black quote screen with typewriter text (Abandon all despair, ye who e...) and Skip button (fresh-run recovery probe: double-click Confirm, fade, ENTER; matches golden 018_story_a1) |
| 8 | `story_skip_dialog` | 296 | `skip_event_scenes_confirm_dialogue` | `021_after_skip_story.png` (0.0) | `10f6422a9baebaf78693a2b1f6023d58c9adb30618ad0e3481429a9d5e3ece13` | after_skip_story |
| 9 | `fam_intro_walk` | 382 | `fam_soule_intro_dialogue_bar` | `030_walk_03.png` (0.071) | `524db6b3bdc77a7121f772d2d36f52289daa27631ea7a95f4db51465efc8fe37` | Soule portrait dialogue after corridor walk (fresh run: W holds repeated manually because the first holds happened before the corridor loaded); matches golden 030_walk_03 |
| 10 | `tutorial_drink_event` | 440 | `bar_tutorial_drink_event` | - | `aeebf27d55aa453128da5fd6c21de553f0bfa693400173964d9c77eb3ef17d5e` | bar tutorial drink event cut-in after Skip->YES: framed text + I refuse / Okay choice hands |
| 11 | `bar_round_idle` | 620 | `bar_round1_turn1_idle` | `057_bar_idle_1.png` (0.0932) | `13cc9ad29d60aa62e099620b00d797bc439e12a1b9c350ee956af520812562a7` | Level 1 Round 1 TURN 1 idle after tutorial OK: bottles 5/5/1, score 100 vs 0/15, Change 0 / Lock In (fresh-launch RNG roll 5/5/1 differs from golden 057 5/1/1; layout score 0.0932 <= 0.10 threshold) |
| 12 | `drink_choose` | 742 | `drink_select_three_glasses` | `086_drink_choose_mid.png` (0.073) | `55a248c20acb052baa4956f495544a3daafda33f973a2731754480a11d61c20c` | Drink selection: 3 glasses with ? marks, Choose button, View Status, FEMME 0/6 vs YOU 0/15 |
| 13 | `turn2_view_hand` | 858 | `turn2_view_hand_overlay` | - | `083a9508a3edc64ee339512e1edd7d10824fa2c511d99974e77cfa5a5893d7b7` | Turn 2 View Hand overlay: face-up skill card 'Drunken Deception - Check Lv.1', Back button, FEMME 3/6 vs YOU 1/15 |
| 14 | `turn2_pick_a_shot` | 903 | `turn2_pick_a_shot_screen` | - | `ec70bf7ca3fb41a4c8bec651551d5615426c8a790ce3a4b8a99bf2022ecde626` | Turn 2 'Pick a Shot!' skill screen: framed Drunken Deception card in hand, 3 glasses with ?, View Status, Pick a Shot button |

## Verify

```bash
python tools/rev/capture/p49_agent51_verify.py --bundle <bundle-dir>
```

Verification decodes every `.png.b64`, checks its sha256 against the sidecar, manifest, PNG header
dimensions and the matching p02 trace `screenshot` record, and checks the trace sha256.
