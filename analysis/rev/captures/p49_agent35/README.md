# Agent-35 / p49 helper — seeded post-round -> search-branch capture bundle

Text-only derived evidence for the **original shipping exe** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) launched fresh under D3D11 WARP at 960x540.
Driver: `tools/rev/capture/p49_agent35_search.py` (deps materialized by `tools/rev/capture/p49_agent35_prepare.py`).

## Curated screens

| trace_seq | stage | golden ref | declared score | threshold | match | nearest | d162 |
| ---: | --- | --- | ---: | ---: | --- | --- | ---: |
| 14 | seed_title_continue | 139_title_after_save_b.png | 0.0994 | 0.15 | YES | 139_title_after_save_b.png (0.0994) | 0.7601 |
| 22 | postround_explore | 142_continue_load3.png | 0.0251 | 0.15 | YES | 142_continue_load3.png (0.0251) | 0.7165 |
| 26 | post_round_pause | 127_ingame_pause4.png | 0.005 | 0.12 | YES | 127_ingame_pause4.png (0.005) | 0.8059 |
| 28 | deception_cards | 144_deception_click_b.png | 0.0 | 0.06 | YES | 144_deception_click_b.png (0.0) | 0.7666 |
| 31 | to_title_confirm | 137_to_title_dlg_b.png | 0.0009 | 0.06 | YES | 137_to_title_dlg_b.png (0.0009) | 0.8385 |
| 34 | title_after_autosave | 139_title_after_save_b.png | 0.0444 | 0.15 | YES | 139_title_after_save_b.png (0.0444) | 0.7754 |
| 36 | continue_explore | 142_continue_load3.png | 0.0398 | 0.15 | YES | 142_continue_load3.png (0.0398) | 0.7185 |
| 40 | explore_deception_cards | 144_deception_click_b.png | 0.0 | 0.06 | YES | 144_deception_click_b.png (0.0) | 0.7668 |
| 45 | explore_walk_w3 | 149_explore_w3.png | 0.0036 | 0.15 | YES | 149_explore_w3.png (0.0036) | 0.7594 |
| 49 | search_talk | 152_search_talk_d1.png | 0.0779 | 0.15 | YES | 152_search_talk_d1.png (0.0779) | 0.8825 |
| 53 | search_talk_c4 | 157_search_talk_c4.png | 0.0072 | 0.1 | YES | 157_search_talk_c4.png (0.0072) | 0.7474 |
| 55 | search_bar_choose1 | 162_search_bar_choose5.png | 0.7473 | 0.15 | no | 157_search_talk_c4.png (0.0173) | 0.7473 |
| 56 | search_bar_choose2 | 162_search_bar_choose5.png | 0.8113 | 0.15 | no | 157_search_talk_c4.png (0.5627) | 0.8113 |
| 58 | search_bar_choose3 | 162_search_bar_choose5.png | 0.7805 | 0.15 | no | 157_search_talk_c4.png (0.5735) | 0.7805 |
| 60 | search_bar_choose4 | 162_search_bar_choose5.png | 0.8839 | 0.15 | no | 152_search_talk_d1.png (0.0774) | 0.8839 |
| 54 | search_bar_result_missed | 162_search_bar_choose5.png | 0.7466 | 0.15 | no | 157_search_talk_c4.png (0.0192) | 0.7466 |
| 66 | final_explore | 142_continue_load3.png | 0.0643 | 0.15 | YES | 142_continue_load3.png (0.0643) | 0.7082 |

Curated screens: 17 (matched 12); all <= 1 MiB, 960x540. Trace: 529 records, sha256 `dc4fe26e4e6066b89729ece3c97e70ff62efc378ca6d2e0b7ae7734803e03b06`.

## Verify offline

```bash
python tools/rev/capture/p49_agent35_bundle.py verify --bundle analysis/rev/captures/p49_agent35
```

The verifier re-decodes every `.b64`, validates PNG CRCs, dims, sha256 sidecars and the 1 MiB limit, recomputes 4x4 block-luma signatures against the embedded 32 golden ref signatures, and cross-checks each trace screenshot record.
