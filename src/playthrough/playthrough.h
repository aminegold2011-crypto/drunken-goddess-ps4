// Drunken Goddess Reflux PS4 port - host full-playthrough composition (p20).
//
// Composes ONE deterministic `dg-parity-trace-v1` trace from the recovered
// modules in the order requested by p20:
//
//   boot/title/pause/settings  -> dg::boot_harness replay_boot_flow prefix
//                                 (Section 1 of the committed scenario: notice,
//                                 logo video, title, Continue gameplay
//                                 boundary, pause, embedded settings, return to
//                                 title; its scripted Quit Game tail is omitted
//                                 because the playthrough continues from Title)
//   menu                       -> real extracted WB_DifficultySelect mounted by
//                                 UiFlowRuntime (p18 bindings scenario
//                                 `difficulty_select`) + r17
//                                 scoring_ui::bind_difficulty_select
//   bar_round                  -> r15 MainGameSession full-round scenario
//                                 (MapEntry From=NewGame -> Cheer/Turn.End loop
//                                 -> BustBartender -> BustPlayer -> GameOver)
//                                 + real WB_MainGame / WB_MainGame_Board HUD
//                                 (p18 scenario `bar_hud`)
//   search                     -> r18 SearchRuntime over g03 default catalog
//                                 (start_search_from_lose, interaction, soul
//                                 collection, rabbit resolve, counter reduce)
//                                 + real WB_SearchMode HUD (p18 scenario
//                                 `search_mode`)
//   result                     -> r17 WB_GameOver + WB_Choise mounted through
//                                 UiFlowRuntime (p18 scenario `game_over` +
//                                 choice modal) with bind_game_over (g02 growth
//                                 transition)
//   save / load                -> p73 dg_save recovered UE 5.8 format:
//                                 GameData.sav (BCS_SaveGame GVAS), SystemData.sav
//                                 (BCS_SystemSaveGame GVAS), GameUserSettings.ini
//                                 (BCS_GameUserSettings); bytes written by the
//                                 recovered serializers, re-read from disk and
//                                 parsed by the recovered loaders with value and
//                                 digest verification
//
// Every record is emitted through the strict canonical JSON helpers in
// boot_harness/trace_json.h, so the output matches Python
// json.dumps(sort_keys=True, separators=(",",":"), ensure_ascii=True).
// No host paths, timestamps or process data enter the trace.
//
// Honest scope notes (documented in docs/parity_playthrough.md):
//   * The session trace is the deterministic host scenario from r15, not a
//     captured original playthrough; audio records are projected from the
//     recovered p13 unconditional PlaySE/PlayBGM trigger table
//     (analysis/parity/p20_av_cue_table.json) at each executed script's
//     dispatch tick. Intra-script Wait timing is not modelled, and conditional
//     cues plus StopBGM/StopSE controls are not emitted.
//   * Save payloads use the recovered p73 GVAS/INI serializers, not a live
//     original-game save capture; LastSavedTime is pinned to 0 and the fresh
//     GameUserSettings.ini is the captured 2,232-byte original first-run
//     template (4 sections, 72 keys, ";METADATA" prelude, CRLF, borderless
//     960x720; sha256 270902ab...).  The r04 bFaceDown rabbit field is mapped
//     to native bFound as bFound = !bFaceDown (labelled hypothesis).
//   * Screens are mounted from the real converted layouts; no pixels are
//     rendered here (p88 owns screenshots; p75 snapshots are structural).
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <vector>

namespace dg::playthrough {

struct PlaythroughOptions {
    std::string repo_root = ".";
    std::string output_dir = "playthrough_output";
    // Save/config root for the save/load stage. Empty ->
    // <output_dir>/save_state.
    std::string save_dir;
    // Remove save_dir before the run so repeated runs observe identical bytes.
    bool reset_save_dir = true;
    // Deterministic r15 scenario RNG seed.
    std::uint64_t session_seed = 20261229;
};

struct PlaythroughResult {
    bool ok = false;
    std::string error;

    std::string trace_text;
    std::string trace_sha256;

    int records = 0;        // header + body + summary
    int body_records = 0;   // excluding header and summary
    int final_tick = 0;
    int harness_records = 0;
    int harness_ticks = 0;
    int session_entries = 0;
    int session_ticks = 0;
    int search_events = 0;

    std::string final_screen;
    std::vector<std::string> screens;
    std::map<std::string, long long> counters;
    std::vector<std::string> notes;
};

// Runs the composed full playthrough in memory. The save/load stage writes
// GameData.sav, SystemData.sav and GameUserSettings.ini under the resolved
// save directory (and removes that directory first when reset_save_dir is
// true). The trace text itself contains no host paths.
PlaythroughResult run_playthrough(const PlaythroughOptions& options);

// Writes <output_dir>/trace.jsonl (LF, ASCII, UTF-8). Returns false and fills
// `error` on I/O failure.
bool write_playthrough_trace(const PlaythroughResult& result,
                             const std::string& output_dir,
                             std::string* error = nullptr);

}  // namespace dg::playthrough
