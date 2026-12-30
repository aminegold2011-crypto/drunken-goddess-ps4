# Audio/Video Asset Inventory and Cue Map (p56)

Generated deterministically by `tools/av/build_av_inventory.py`. Do not edit by hand; rerun the generator and validator. No timestamps or machine-specific workspace paths are embedded. The JSON artifacts are authoritative; this document is the human-readable summary.

## Authority and scope

- **Audio:** 898 original WAVs from `analysis/audio/extracted_manifest.json` (e03): **890 in-game playable** waves (BGM 31, ME 6, SE 144, Voice 709) plus **8 EditorUI engine_vreditor-only** WAVs flagged `in_game_audio=false` and excluded from the game bundle/cue mapping.
- **Video:** **85 original MP4s**. The authoritative PS4 bundle mapping is `analysis/video/video_fragment_uniform720.json` (U7) and `analysis/bundle/manifest.json` (85 video entries): `video/movie_00.mp4`..`movie_84.mp4`, all 1280x720, loose/ondemand, align 4096. `analysis/video/video_inventory.json` (vi) supplies original source metadata/associations; `analysis/video/prepared_movies_manifest.json` (e10) is **secondary evidence only** and has 19 action-policy divergences.
- **Flipbooks:** **74 PaperFlipbook assets** (61 fam, 13 ui) from `analysis/flipbooks/flipbook_manifest.json`, with source WebP hashes/sizes and 77 converted zlib atlas pages.
- **Source of truth:** original shipping bundle/manifests, original SoundWave metadata, decoded EventScripts, original data assets and localization tables. No clean-room placeholders. Console GNM/audio/video runtime behaviour is **PS4-PENDING**; this task provides host asset evidence and deterministic cue metadata only.

## Asset totals

| Kind | Assets | Bytes (canonical) | Duration / frames | Notes |
| --- | --- | --- | --- | --- |
| WAV total (898) | 898 | 990,381,320 | 6937.061641 s / 332,976,854 frames | e03 decoded WAV; 16-bit PCM |
|   game playable | 890 | 988,859,396 | 6929.136787 s | raw PCM 988,820,236 B = WAV - 44 B header |
|   editor-only | 8 | 1,521,924 | 7.924854 s | engine_vreditor UI sounds; not in bundle |
| Video original | 85 | 484,012,981 | 354.183290 s / 8,811 frames | vi original MP4 metadata |
| Video PS4 bundle (U7) | 85 | 118,386,369 | 1280x720 uniform720 transcode | authoritative bundle entries |
| Video e10 secondary | 85 | 376,766,973 | 66 U7-match; 19 divergences | NOT the runtime authority |
| Flipbooks | 74 | 138,630,354 WebP source | 1762 playback frames / 624 unique | atlas raw 1,495,966,620 B across 77 zlib pages |

## Audio inventory

Canonical IDs preserve original case: `bgm/<name>`, `me/<name>`, `se/<name>`, `voice/<name>`; editor assets use `editor_ui/<name>`. Bundle/AF paths are lower-case `audio/<catlower>/<name>` paired by canonical ID.

| Category | Count | Decoded WAV bytes | Raw PCM bytes | Duration (s) | Sample rates | Channels |
| --- | --- | --- | --- | --- | --- | --- |
| bgm | 31 | 566,939,564 | 566,938,200 | 2952.803125 | {"48000": 31} | {"2": 31} |
| me | 6 | 5,059,292 | 5,059,028 | 26.349104 | {"48000": 6} | {"2": 6} |
| se | 144 | 59,419,452 | 59,413,116 | 309.487162 | {"44100": 1, "48000": 143} | {"2": 144} |
| voice | 709 | 357,441,088 | 357,409,892 | 3640.497396 | {"48000": 709} | {"1": 699, "2": 10} |
| editor_ui | 8 | 1,521,924 | 0 | 7.924854 | {"48000": 8} | {"2": 8} |

- **Format:** sample rates `{"44100": 1, "48000": 897}`, channels `{"1": 699, "2": 199}`, bits `{"16": 898}` (all 16-bit PCM WAV; game 48 kHz x889 + 44.1 kHz x1).
- **Bundle packs (game audio):** `{"audio": 6, "audio_bgm": 31, "audio_se": 144, "audio_voice": 709}`; storage `{"pack": 890}`; x02 residency `{"ondemand": 817, "stream": 73}`; streaming mode `{"ondemand": 817, "stream": 73}`.
- **Loop metadata:** original SoundWave `properties.looping=true` on **37** game assets (31 BGM + 6 SE); derived bundle/x02 hint true on **33**; **4** discrepancies, all SE assets listed below. **Original SoundWave metadata is authoritative**; bundle/x02 `meta.loop` is a heuristic (BGM category or name ending `_Loop`).
- **Sound system:** 11 controls (1 SoundAttenuation, 4 SoundClass, 1 SoundMix, 5 VoiceEffect assets), 5 SoundCue graphs, 890 original SoundWave metadata cues, 886 distinct raw cue IDs expanded to 890 unique `<cat>/<id>` IDs. Of the 5 SoundCue graphs, 3 are referenced by decoded script cues (`SC_MainGame_Board_Count_Up` x4, `SC_bgm010_Once` x1, `SC_bgm210_Once` x1); `SC_MainGame_Board_Count_Down`, `SC_MainGame_Serach_FootStep` have no static script/data reference in the current cue map and remain unreferenced in `by_asset` (they are SoundCue assets, not counted in the 1,057 WAV/MP4/flipbook assets). See `cue_map.runtime_mix` for volumes/fades/ducking/pooling and `cue_map.audio_controls`.

### Loop discrepancies (SE metadata)

| Asset ID | Original looping | Bundle/x02 hint | Signed/comment |
| --- | --- | --- | --- |
| se/EVE_END09_SE_NOISE | True | False | authoritative original vs heuristic bundle hint |
| se/Footstep_Outside | True | False | authoritative original vs heuristic bundle hint |
| se/T_PRERENDER_PAINFUL | True | False | authoritative original vs heuristic bundle hint |
| se/TextType_SOUL | True | False | authoritative original vs heuristic bundle hint |

### Audio controls

| Control ID | Kind | Source asset | Runtime meaning |
| --- | --- | --- | --- |
| attenuation/SA_Seach_Soul | attenuation | /Game/Bacchus/Audio/Attenuation/SA_Seach_Soul | {"attenuation": {"AttenuationShapeExtents": {"X": 50.0, "Y": 0.0, "Z": 0.0}, "FalloffDistance": 350.0}, "used_by": [{"package": "Bacchus/Audio/SE/SoulAura_Loop.uasset", "kind": "au... |
| master/SC_BGM | sound_class | /Game/Bacchus/Audio/SC_BGM | {"bus": "BGM", "parent": "SC_Master", "children": []} |
| master/SC_Master | sound_class | /Game/Bacchus/Audio/SC_Master | {"bus": "Master", "parent": null, "children": ["SC_BGM", "SC_SE", "SC_Voice"]} |
| master/SC_SE | sound_class | /Game/Bacchus/Audio/SC_SE | {"bus": "SFX", "parent": "SC_Master", "children": []} |
| master/SC_Voice | sound_class | /Game/Bacchus/Audio/SC_Voice | {"bus": "Voice", "parent": "SC_Master", "children": []} |
| master/SMix_UserSettings | sound_mix | /Game/Bacchus/Audio/SMix_UserSettings | {"mix": {"sample_rate": 48000, "channels": 2, "buses": {"Master": 1.0, "BGM": 1.0, "SFX": 1.0, "Voice": 1.0, "UI": 1.0}, "bgm_slots": ["A", "B"], "bgm_fade_in_ms": 100.0, "bgm_cros... |
| voiceeffect/SEP_VoiceAbyss_Reflections | voice_effect_preset | /Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_Reflections | {"b12_voice_effect": {"path": "/Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_Reflections", "preset_refs": [], "chunk": {"chunk": 5512, "length": 388, "compression": ["none"]}, "gu... |
| voiceeffect/SEP_VoiceAbyss_Reverb | voice_effect_preset | /Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_Reverb | {"b12_voice_effect": {"path": "/Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_Reverb", "preset_refs": [], "chunk": {"chunk": 4871, "length": 373, "compression": ["none"]}, "guessed... |
| voiceeffect/SEP_VoiceAbyss_ReverbBand | voice_effect_preset | /Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_ReverbBand | {"b12_voice_effect": {"path": "/Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_ReverbBand", "preset_refs": [], "chunk": {"chunk": 3818, "length": 363, "compression": ["none"]}, "gue... |
| voiceeffect/SMX_VoiceAbyss_Reflections | voice_effect_preset | /Game/Bacchus/Audio/VoiceEffect/SMX_VoiceAbyss_Reflections | {"b12_voice_effect": {"path": "/Game/Bacchus/Audio/VoiceEffect/SMX_VoiceAbyss_Reflections", "preset_refs": ["/Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_Reflections"], "chunk": ... |
| voiceeffect/SMX_VoiceAbyss_Reverb | voice_effect_preset | /Game/Bacchus/Audio/VoiceEffect/SMX_VoiceAbyss_Reverb | {"b12_voice_effect": {"path": "/Game/Bacchus/Audio/VoiceEffect/SMX_VoiceAbyss_Reverb", "preset_refs": ["/Game/Bacchus/Audio/VoiceEffect/SEP_VoiceAbyss_Reverb", "/Game/Bacchus/Audio... |

Runtime mix defaults from g05: BGM A/B slots with 100 ms fade-in / 400 ms crossfade, SFX pool 16/24 with max 4 per cue, Voice 2 slots, voice-active ducking of BGM gain 0.398 (50 ms attack / 250 ms release), bus gains Master/BGM/SFX/Voice/UI = 1.0. These are original compact manifest runtime model values, not a PS4 hardware claim.

## Video inventory

- **Original source:** 85 MP4s, 484,012,981 B, 354.183290 s, 8,811 frames; H.264 yuv420p, AAC LC 48 kHz stereo on 84/85 (silent: `T_FAM_RULE_CUTIN`).
- **Original resolution/fps:** `{"1320x600": 1, "1920x1080": 18, "2560x1440": 66}`, `{"24/1": 75, "30/1": 10}`; **PS4 bundle (U7):** `{"1280x720": 85}`, fps `{"24.0": 75, "30.0": 10}`.
- **Category breakdown:** Event: 14 movies / 114,515,253 B orig / 32,590,185 B bundle; Fam: 54 movies / 70,432,027 B orig / 12,659,846 B bundle; Logo: 3 movies / 221,319,230 B orig / 61,433,381 B bundle; Player: 14 movies / 77,746,471 B orig / 11,702,957 B bundle.
- **Mapping validation:** U7=85 bundle entries, e10 filename order=U7 index order, unique basename mapping to vi=85; e10 input/source match vi=85; U7 hash equals e10 output hash on **66/85** and differs on **19** (18 copy + 1 remux_faststart). The 17 U7 note flattened standby paths still match vi by unique basename.
- **Reference graph (vi):** 111 movie-to-package edges, 85 movies referenced; all 85 movies referenced by at least one original package.

### Video policy divergences (U7/bundle authoritative vs e10 secondary)

| # | Movie | e10 action | e10 dims | U7 dims | U7 bundle sha256 (prefix) | e10 output sha256 (prefix) |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | T_EVENT_010_090 | copy | 1320x600 | 1280x720 | 2d677fa41f4a842f | 6a3a400293abac59 |
| 2 | T_PRERENDER_CORRIDO | copy | 1920x1080 | 1280x720 | 6e5286eee1592012 | 748f7bb746c95422 |
| 3 | T_PRERENDER_DOOR_OPEN | copy | 1920x1080 | 1280x720 | ea25d428128f55f7 | a5c596a9afea5a39 |
| 4 | T_PRERENDER_PAINFUL | copy | 1920x1080 | 1280x720 | 1dd796b1bcd66983 | 1340b9d7fbf1937b |
| 5 | T_PRERENDER_PUKEY | copy | 1920x1080 | 1280x720 | cecd59f28f7b3da5 | c53ab00dba65f151 |
| 6 | T_PRERENDER_PUKEY_CORRIDO | copy | 1920x1080 | 1280x720 | d37095c4890efdf4 | 49c3fc0f35199594 |
| 7 | T_PRERENDER_TITLE | copy | 1920x1080 | 1280x720 | 7a542f91eccf8517 | 779cd44b41ca62ec |
| 8 | T_PRERENDER_TOILET_STAIRS | copy | 1920x1080 | 1280x720 | 62257e1967357393 | 05781f159ea25125 |
| 9 | T_PRERENDER_TOILET_STAIRS_DEATH | copy | 1920x1080 | 1280x720 | 61da4e667b93d776 | 8733676c27c29815 |
| 10 | T_SPECIALART_000 | copy | 1920x1080 | 1280x720 | 2444f0655b2c3b4c | ca2b81125e81fe4c |
| 11 | T_SPECIALART_010 | copy | 1920x1080 | 1280x720 | f467b5d12e614c3b | beb0d990c87c7f88 |
| 12 | T_SPECIALART_020 | copy | 1920x1080 | 1280x720 | 247bd7ece15b2788 | cb4b068a8b886f09 |
| 13 | T_SPECIALART_030 | copy | 1920x1080 | 1280x720 | 273cd6ac332fff64 | 0325a1b54d84ca00 |
| 51 | T_FAM_RULE_CUTIN | remux_faststart | 1920x1080 | 1280x720 | 727efba09d16524d | 3592f4097c382497 |
| 68 | T_PRERENDER_OP_EN | copy | 1920x1080 | 1280x720 | 6badd1bab26d38f4 | 3fa300817f7a1131 |
| 69 | T_PRERENDER_OP_JP | copy | 1920x1080 | 1280x720 | a72717add2086612 | d71372d4e483d77f |
| 70 | T_PRERENDER_OP_SC | copy | 1920x1080 | 1280x720 | bf4044890a1fde39 | a9d4badb1d4dcdb2 |
| 83 | T_PRERENDER_CRIME | copy | 1920x1080 | 1280x720 | 342642e5aa180a37 | beb29909f55c7ecd |
| 84 | T_PRERENDER_PUNISHMENT | copy | 1920x1080 | 1280x720 | fe325dba32b179e5 | 2558c247aa12f41f |

For all 85 videos the bundle/U7 entry (`sha256`, `raw_size`) is the runtime asset authority; e10 output hashes/sizes/dimensions are preserved only as secondary pipeline evidence. `PlayMovie`/`PlaySkillMovie`/`PlayFullscreenMovie` targets in the cue map resolve to U7 bundle video IDs.

## Flipbook inventory

| Category | Count |
| --- | --- |
| effect_fire | 3 |
| effect_trick | 5 |
| fam_character | 15 |
| fam_event_010 | 6 |
| fam_trick | 9 |
| ghost | 13 |
| ghost_menu | 13 |
| prop_coinflip | 5 |
| prop_glass | 4 |
| rabbit | 1 |

- **Totals:** 74 flipbooks; 1762 playback frames (624 unique); 77 zlib atlas pages; source WebP 138,630,354 B; atlas raw 1,495,966,620 B.
- **Groups:** `{"fam": 61, "ui": 13}`; fps `{"12.0": 2, "15.0": 9, "24.0": 61, "40.0": 1, "60.0": 1}`; loop true/false = 37/37; loop source `{"default_policy": 54, "fam_animation_data_asset": 20}`; fam-bound flipbooks 20.
- **Materials:** `{"BaseM_SpriteMaterial": 11, "BaseM_SpriteMaterial_DisableDepthTest": 30, "MI_SpriteMaterialMask": 4, "None": 29}`. Every flipbook record in the JSON inventory keeps canvas/content rect, pixel format, fps, frames, atlas pages with hashes, keyframes, source WebP hash/size and DA_FamAnim bindings.

## Cue map

The cue map has **1,062** target catalog entries (898 audio + 85 video + 74 flipbook + 5 SoundCue graph nodes), **1,726** decoded script AV cue rows, data cue tables, 95 script-package audio scan records, 698 text→voice links, 51 package-reference cues, 4 UI media-reference cues, 1 gameplay Blueprint-reference cue entries, per-asset references (`by_asset`) and explicit unresolved/out-of-scope lists.

### Script AV cues by command

| Command | Cue rows |
| --- | --- |
| AcceptDialogue | 3 |
| BreakAllGlasses | 1 |
| ChoiceDialogue | 1 |
| ClearVoiceEffect | 4 |
| CountUpFamAlcoholMax | 3 |
| Dialogue | 978 |
| HideFullscreenMovie | 3 |
| PauseMovie | 1 |
| PlayBGM | 38 |
| PlayFamAnim | 95 |
| PlayFamAnimKeepCamera | 2 |
| PlayFamAnimNoVoice | 6 |
| PlayFamTrickCutIn | 1 |
| PlayFullscreenFlipbook | 1 |
| PlayFullscreenMovie | 9 |
| PlayMovie | 13 |
| PlaySE | 116 |
| PlaySearchFamAnim | 309 |
| PlaySkillMovie | 2 |
| PreloadFamAnim | 2 |
| PreloadFamTrickCutIn | 1 |
| PreloadMovie | 2 |
| SetBGMVolume | 59 |
| SetChallengeBGMLevel | 5 |
| SetVoiceEffect | 4 |
| ShowBoardPlayerAlcoholMaxPreview | 1 |
| ShowComicFlipbook | 3 |
| ShowDeathCall | 1 |
| ShowEnding | 11 |
| StopBGM | 24 |
| StopFullscreenFlipbook | 1 |
| StopMovie | 1 |
| StopSE | 4 |
| VanishActor | 1 |
| VoiceSyncDialogue | 12 |
| WaitFullscreenMovie | 4 |
| WaitMovieTime | 2 |
| WaitPickKeyItems | 2 |
| **Total** | **1,726** |

Resolution status counts: `{"missing_text_voice": 5, "no_text_property": 107, "resolved": 578, "resolved_chooser_tag_candidates": 20, "resolved_comic_data_asset": 15, "resolved_control": 104, "resolved_explicit_voice": 1, "resolved_sound_cue_expanded": 2, "resolved_table_candidates": 2, "resolved_text_voice": 888, "unresolved_profile_mapping": 4}`. Every script cue's `target_ids` resolves to `target_catalog`; `metadata` carries transition/fade/loop/volume notes per command, while `runtime_mix` holds global bus gains, fades, ducking and pooling. `ScriptCue` path-typed properties are normalized in `properties`; raw decoded script evidence remains in `analysis/gameplay/event_scripts_decoded.json` (source hash pinned).

### Data cues

| Data cue table | Count |
| --- | --- |
| game_levels | 5 |
| game_level_bgm cues | 20 |
|   battle BGM | 15 |
|   search BGM | 5 |
| skill_videos | 9 |
| fam_mouth_clips | 11 |
| fam_trick_cutin entries | 9 |
| chobi flipbook refs | 1 |
| souls | 54 |
| souls flipbook refs | 108 |
| souls distinct flipbooks | 26 |
| nega_pulse cues | 1 |
| comic movie data assets | 11 |
| fam_animations | 72 |
|   media-backed | 62 |
|   flipbook-backed | 10 |
| chooser tables | 2 |
| shipping chooser tags | 33 |
| tag candidate sets | 33 |

All 72 FamAnimationData assets are resolved (62 media-backed -> 53 distinct videos, 10 flipbook-backed). Of the 33 shipping chooser tags, 16 are referenced by script cues (13 multi-candidate subtable tags resolved to their full candidate sets, never falsely single-resolved; 3 directly resolved tags: `Cheers.1frame`, `Win.A`, `Win.B`); 17 of 33 tags have no script references in the source scan. `PlayMovie`/`PreloadMovie` resolve DA_ComicMovie_* -> MediaSource -> video. Skill videos resolve via unique basename after trailing-underscore alias normalization. `StopSE` names resolve via `PlaySE` Name labels. `PlayFamTrickCutIn` lists the 9 flipbook candidates from `DA_FamTrickCutIn`.

### Text → voice links

| Localization table | Entries | Voice links |
| --- | --- | --- |
| DA_LocalizeTextData_BarTalk | 200 | 200 |
| DA_LocalizeTextData_Bar_Femme | 36 | 33 |
| DA_LocalizeTextData_Bar_Souls | 162 | 0 |
| DA_LocalizeTextData_Battle | 235 | 235 |
| DA_LocalizeTextData_DEMO | 5 | 0 |
| DA_LocalizeTextData_Drink | 12 | 0 |
| DA_LocalizeTextData_EndingCall | 26 | 11 |
| DA_LocalizeTextData_Event | 200 | 168 |
| DA_LocalizeTextData_FamRule | 38 | 0 |
| DA_LocalizeTextData_Help | 14 | 0 |
| DA_LocalizeTextData_Item | 38 | 0 |
| DA_LocalizeTextData_Past | 26 | 26 |
| DA_LocalizeTextData_SoulsSkill | 108 | 0 |
| DA_LocalizeTextData_System | 33 | 25 |
| DA_LocalizeTextData_Trick | 72 | 0 |
| DA_LocalizeTextData_Trophy | 70 | 0 |
| DA_LocalizeTextData_UI | 172 | 0 |

Total **698** links to **698** distinct voice assets (exact text key == voice asset name). The 11 voice assets with no text-table key are listed under unresolved; 6 dialogue text keys have no voice asset (one has an explicit `TextType_SOUL` fallback).

### Script audio package scan (static coverage)

95 EventScript package entries resolve to **768** distinct audio assets (95 entries with refs). This static scan is complementary to the 1,726 decoded per-command script cues; g05's 100 statically unmapped waves are a coverage note, not proof those waves are unused.

### Package/UI reference cues (non-script static evidence)

- **Package reference cues (b12 `used_by`):** 51 game audio assets without script/data/text/EventScript-package references have static references from original non-EventScript packages (UMG widgets, Blueprints, LevelSequences): 100 package reference instances. These confirm package-level dependency, not the exact runtime trigger event.
- **UI media reference cues (vi `reference_details`):** 4 videos without script/data cues are referenced by original UI widgets: `T_PRERENDER_DOOR_OPEN` (video/movie_03.mp4; `Bacchus/Art/UI/Title/WB_Title.uasset`); `T_PRERENDER_OP_EN` (video/movie_68.mp4; `Bacchus/Art/UI/Boot/WB_Boot.uasset`); `T_PRERENDER_OP_JP` (video/movie_69.mp4; `Bacchus/Art/UI/Boot/WB_Boot.uasset`); `T_PRERENDER_OP_SC` (video/movie_70.mp4; `Bacchus/Art/UI/Boot/WB_Boot.uasset`). Playback/loop selection is controlled by the widget's MediaPlayer/FileMediaSource logic (see `association` in each entry).
- **Gameplay Blueprint reference cues (search_mode.json):** 1 otherwise unreferenced AV asset is wired into original gameplay Blueprint components: `PF_RabbitSmoke_Temp` (flipbook/PF_RabbitSmoke_Temp; `/Game/Bacchus/Gameplay/Search/Rabbit/BP_InteractObject_Rabbit` components[SmokeFlipbook:PaperFlipbookComponent].SourceFlipbook -> `/Game/Bacchus/Gameplay/Search/Rabbit/PF_RabbitSmoke_Temp`). Component-level evidence only; the runtime play/visibility condition is not decoded here.

### Unresolved / coverage limitations

| Unresolved kind | Entries |
| --- | --- |
| av_assets_without_static_cue_reference | 1 |
| control_default_parameters_not_serialized | 1 |
| dialogue_text_key_missing_voice | 6 |
| dialogue_without_text_property | 1 |
| flipbooks_without_static_cue_reference | 1 |
| payload_cache_absent | 1 |
| se_loop_metadata_discrepancy | 4 |
| static_scan_unmapped_waves | 1 |
| unreferenced_audio_or_control_asset | 14 |
| video_u7_e10_policy_divergence | 19 |
| voice_effect_profile_mapping_unresolved | 1 |

- **Missing dialogue voice keys (6):** `DA_LocalizeTextData_Event:EVE_090_035` (Event/EVENT_090/CS_EVENT_090_00 export 14), `DA_LocalizeTextData_Event:EVE_220_000_00` (Event/EVENT_220/CS_EVENT_220_00 export 4), `DA_LocalizeTextData_Event:EVE_220_000_01` (Event/EVENT_220/CS_EVENT_220_00 export 5), `DA_LocalizeTextData_Event:EVE_220_000_02` (Event/EVENT_220/CS_EVENT_220_00 export 6), `DA_LocalizeTextData_Event:EVE_END02_045` (Event/EVENT_END02/CS_EVENT_END02_00 export 28), `DA_LocalizeTextData_Event:EVE_END03_020` (Event/EVENT_END03/CS_EVENT_END03_00 export 8).
- **Unreferenced by static scans (14):** 11 voice assets (`BATTLE_TRICK_PUKEYKISS_000_`, `EVE_020_000..060`, `EVE_270_000..020`), `se/TextNext`, and two VoiceEffect SoundMix controls. Kept in inventory; dynamic/runtime use remains unconfirmed.
- **Dialogue without Text property:** 107 commands (106 empty properties + 1 only `Auto=true`); all occurrences in `cue_map.unresolved`. No static text key/voice link exists.
- **Voice effect profile:** 4 `SetVoiceEffect Profile="Abyss"` occurrences have no serialized pointer; candidate SoundMix/preset controls are recorded but the exact active asset is unresolved.
- **Static reference coverage gap:** 35 AV assets have no static reference in our scans (editor_ui=8, flipbook=15, se=1, voice=11); 8 are engine_vreditor-only. Remaining in-game gaps: 15 flipbooks, 11 voice assets and 1 SE asset (`se/TextNext`); see `flipbooks_without_static_cue_reference` and `unreferenced_audio_or_control_asset` unresolved entries for next probes.
- **Video policy divergence:** 19 e10 copy/remux_faststart outputs differ from U7/bundle 720p assets; U7/bundle is authoritative.
- **Payload hash limitation (blocker for byte re-extraction):** decoded WAV/MP4 payload caches are absent in this workspace (the original UE5 core cache contains game archives but no decoded media files); hashes/sizes are verified against committed original-derived manifests, not recomputed from raw media bytes. Next probe: restore or extract the decoded payload caches and re-run extraction probes, then compare SHA-256/sizes.

### Out-of-scope AV-adjacent script commands

| Command | Occurrences | Reason code |
| --- | --- | --- |
| ChangeComicImage | 58 | non_av_asset |
| DialogueNoVoice | 42 | silent_dialogue |
| EndComic | 4 | ui_timing |
| HideEnding | 11 | ui_timing |
| PlayPlayerAnim | 11 | non_av_asset |
| PlaySequence | 1 | non_av_asset |
| PlayStaffRoll | 2 | non_av_asset |
| ShowComicImageOverlay | 2 | non_av_asset |
| StartComic | 16 | ui_timing |
| StartComicNoSkip | 2 | ui_timing |
| WaitNext | 34 | ui_timing |

Total 183 out-of-scope occurrences across 11 commands. They target non-AV textures/fonts/staff-roll data/level sequences/2D player animation textures or UI timing; their occurrences and next probes are in `cue_map.out_of_scope`.

## Sources

| Source path | Role | Bytes | SHA-256 (prefix) |
| --- | --- | --- | --- |
| analysis/audio/audio_cues.json | b12_audio_cue_system_manifest | 1,830,326 | 33fe93edb902ff91 |
| analysis/audio/audio_fragment.json | x02_raw_audio_fragment | 509,104 | aa328659d8e1ac15 |
| analysis/audio/extracted_manifest.json | e03_decoded_wav_manifest | 1,339,186 | 3405774243b7f710 |
| analysis/bundle/manifest.json | game_bundle_manifest | 1,111,625 | 2e4720f653ec9286 |
| analysis/flipbooks/flipbook_manifest.json | flipbook_manifest | 449,221 | 1de77a3d2be7b824 |
| analysis/gameplay/event_scripts_decoded.json | decoded_event_scripts | 3,447,156 | 4033434e0ee73f34 |
| analysis/gameplay/extracted/data/chobi_asset_table.json | data_chobi_asset_table | 1,330 | 3ba0587999e5fbf2 |
| analysis/gameplay/extracted/data/fam_mouth_table.json | data_fam_mouth_table | 13,746 | 2b4990f9105301c4 |
| analysis/gameplay/extracted/data/fam_trick_cutin.json | data_fam_trick_cutin | 1,553 | 414a2244833bf89d |
| analysis/gameplay/extracted/data/game_levels.json | data_game_levels | 31,339 | d832d43a6ab688ce |
| analysis/gameplay/extracted/data/nega_pulse.json | data_nega_pulse | 763 | b518ee942c82a228 |
| analysis/gameplay/extracted/data/skill_items.json | data_skill_items | 68,653 | c5107e1aa0ab4209 |
| analysis/gameplay/extracted/data/souls.json | data_souls | 56,694 | 2def7b5edf0fa03b |
| analysis/gameplay/extracted/ui/comic_movies.json | data_comic_movies | 8,597 | 0f487b3c9ab79b87 |
| analysis/gameplay/fam_animations.json | fam_animations_choosers_inventory | 3,088,333 | 08ccdad2772c1af4 |
| analysis/gameplay/search_mode.json | search_mode_asset_references | 1,358,834 | c01d12ea01316188 |
| analysis/video/prepared_movies_manifest.json | e10_action_policy_prepared_movies | 165,744 | 1df0c14414401366 |
| analysis/video/video_fragment_uniform720.json | x10_uniform720_video_fragment | 58,122 | 326d39c7ac0981c7 |
| analysis/video/video_inventory.json | a11_original_video_inventory | 491,557 | a706f8b9012a70c7 |
| data/audio/audio_cue_manifest.json | g05_compact_audio_cue_manifest | 125,487 | 2d0a4858e2355180 |
| data/gameplay/audio_metadata.json | x05_original_soundwave_cues_metadata | 578,734 | c2f3c9e6a9a647e5 |
| data/gameplay/text.json | localization_text_tables | 1,500,726 | 10ef04679e05efc5 |

Full 64-hex source SHA-256 values are recorded in `analysis/audio/av_asset_inventory.json` and `analysis/av/cue_map.json` under `sources`.

## Reproduce and validate

```powershell
python tools/av/build_av_inventory.py
python tools/av/validate_av_inventory.py
```

The validator checks asset counts/uniqueness, WAV math, AF/BM/U7 hash-size equality, cue target resolution, required data-row counts, source hash pins, schema shape, and byte-for-byte determinism by rerunning the generator twice into temporary directories. It does not claim fresh decoded-media hashing while payload caches are absent, and it does not claim PS4 console runtime PASS.

