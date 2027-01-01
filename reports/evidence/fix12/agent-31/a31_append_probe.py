import os, sys
wt = sys.argv[1] if len(sys.argv) > 1 else r"C:\dgps4-a31\work\a31-final"
p = os.path.join(wt, "tests", "gameplay", "test_main_game_session_results.cpp")
s = open(p, encoding="utf-8").read()
assert "a31_probe_both_bust_overkill_player_busted" not in s, "already appended"
if "#include <cstdio>" not in s:
    s = s.replace("#include <cstddef>", "#include <cstddef>\n#include <cstdio>", 1)
s += r'''
DG_TEST(a31_probe_both_bust_overkill_player_busted) {
    Rig rig({}, false);
    rig.progress->set_coin(5);
    rig.ctx().active_fam_rule_id = 1;
    rig.ctx().has_miser_soul = false;
    rig.ctx().player_intoxication = 13;
    rig.ctx().player_alcohol_max = 14;
    rig.ctx().fam_intoxication = 100;
    rig.ctx().fam_alcohol_max = 6;
    rig.ctx().player_drink_id = 10;
    rig.ctx().fam_drink_id = 40;
    rig.enter(StateIndex::Cheer);
    std::printf("A31_PROBE0 excess=%d p_bust=%d f_bust=%d top=%s coin=%d\n",
                rig.ctx().overkill_excess, (int)rig.ctx().last_player_busted,
                (int)rig.ctx().last_fam_busted, top_name(rig).c_str(), rig.progress->coin());
    rig.session.pump(rig.machine);
    rig.step(2);
    std::printf("A31_PROBE1 top=%s coin=%d excess=%d p_bust=%d f_bust=%d\n",
                top_name(rig).c_str(), rig.progress->coin(), rig.ctx().overkill_excess,
                (int)rig.ctx().last_player_busted, (int)rig.ctx().last_fam_busted);
    for (const auto& e : rig.ctx().trace) {
        if (e.action == "overkill" || e.action == "busted_select" ||
            e.action == "victory_coin" || e.action == "script_command" ||
            e.action == "transition" || e.action == "bust_outcome") {
            std::printf("A31_TRACE %s|%s|%s\n", e.action.c_str(), e.state.c_str(), e.detail.c_str());
        }
    }
    for (const auto& e : rig.presentation->events()) {
        std::printf("A31_EVT %s|%s\n", e.kind.c_str(), e.detail.c_str());
    }
    DG_CHECK(true);
}
'''
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("appended", len(s))
