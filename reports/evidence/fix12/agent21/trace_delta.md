# fix12 F5 (a18 8898db4e) trace delta on integrated head bf31797d

Tree: bf31797d + cherry-picked a18 8898db4e + agent-21 pause-seam hardening and pin refresh.

## Totals (seed 20261229, full_round)

| metric | base bf31797d (parent pins) | bf31797d + a18 F5 | delta |
|---|---|---|---|
| session trace entries | 568 | 581 | +13 |
| ticks | 32 | 32 | 0 |
| trace hash | aa251774ca587d40 | 090192b9b954a3d9 | changed (GameOver rows) |
| seed 12345 entries | 568 | 581 | +13 |
| seed 12345 hash | 11582cb9482299e1 | dcf65f02bf92e7c2 | changed |
| playthrough records / body | 741 / 739 | 754 / 752 | +13 / +13 |
| playthrough sha256 | c3cb6e61... (base report) | 6dbcff829a1d3ed9f2dc040650094d4036b85d8a505671d1e9575c8c61556861 | changed |
| playthrough trace size | - | 103886 B | - |

Full trace: `trace_full_round_final.txt`. Playthrough summary: `playthrough_summary.json`.

## The 13 added rows (all tick 31, GameOver)

| # | action | detail (matches original WB_GameOver Kismet) |
|---|---|---|
| 1 | wb_gameover_create | K@508 Create WB_GameOver_C SetupChallengeGameOver@561 bPlayFadeIn=false K@603 AddToPlayerScreen(0) @636 |
| 2 | skip_button | SetSkipAvailable(false) K@2338 |
| 3 | gauge_init | WB_GameOver_Gauge.Init(GetTotalXP()=0, GetPlayerLevel()=1) L2466-2471 |
| 4 | delay | K@2660 Delay(self,0.2) -> main flow entry 85 |
| 5-8 | status_up_item x4 | GetLevelParams@131 AddStatusUpItem@611: AlcoholMax 15==15, TrickCount 0==0, HandLimit 2==2, LP 0==0 (arrow=false new_visible=false) |
| 9 | gauge_update | Start Update() @846 BindDelegate OnFinishUpdate @882/905 BindDelegate OnLevelUp @946/969 |
| 10 | skip_button | ResetSkip @1082 SetSkipAvailable(true) @1114 skip_available=true |
| 11 | finish_update | OnFinishUpdate @4367 SkipButton.SetSkipAvailable(false) @4367 |
| 12 | delay | OnFinishUpdate Delay(self,0.2) @4400 -> entry 1650 IsLevelUpOnly |
| 13 | choice_ui | K@1695 ShowChoiseUI @2771 Create WB_Choise_C ... UseMoney=false K@3095 AddToPlayerScreen(0) @3275 |

Retained GameOver rows (base, unchanged count): enter, script, script_completed,
growth_transition, add_battle_xp, async_save_data (K[32]), choice_dialog,
growth_layout, gameover_retry, reset_progress_for_new_game, async_save_data
(K[42]), set_b_start_new_game, transition. 13 + 13 = 26 GameOver rows.

`growth_layout` (unchanged action) now appends fade_out_delay=0.600000
fade_out_choice=0.500000 init_delay=0.200000 b_play_fade_in=false
bPlayFadeIn_source=K@603_EX_False. Retry detail now carries both fade fields.

## Composition warning

These pin values are valid ONLY for bf31797d + a18 8898db4e (+ this helper's
non-trace-change seam hardening). A combined candidate that also merges a13
(BustPlayer), a25/F2 polarity, F7 Ending_01, or other trace-changing slices
must re-derive its own pins; do not copy 090192b9b954a3d9 blindly.
