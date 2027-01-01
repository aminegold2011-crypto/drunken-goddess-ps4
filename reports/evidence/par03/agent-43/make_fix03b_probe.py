from pathlib import Path
src = Path(r'C:\dgps4-a43\work\par03_probe43.py').read_text(encoding='utf-8')

src = src.replace('CAND = WORK / "cand_par03"', 'CAND = WORK / "fix03_a43"')
src = src.replace('"candidate": "a520f1f1 (origin/agent-2/p95 detached worktree work/cand_par03)"',
                  '"candidate": "fa616d3c (origin/agent-37/fix03 worktree work/fix03_a43, adapted probe)"')
src = src.replace('p = WORK / "par03_agent43_results.json"', 'p = WORK / "par03_agent43_results_fix03b.json"')

old_map = '''    code = {
        "effective_xp_changed": "0x158", "alcohol_max_changed": "(port:synthetic_alc_event)",
        "lp_changed": "0xc0", "level_changed": "0x148",
        "one_shot_flag_broadcast": "0xb0", "coin_changed_0x40": "0x40",
    }'''
new_map = '''    code = {
        "effective_xp_changed": "0x158", "alcohol_max_changed": "(port:synthetic_alc_event)",
        "cached_alcohol_changed": "0xa0",
        "lp_changed": "0xc0", "level_changed": "0x148",
        "one_shot_flag_broadcast": "0xb0", "coin_changed_0x40": "0x40",
    }'''
assert old_map in src
src = src.replace(old_map, new_map)

start = src.index('def probe_apply_level_row(e: Emu43):')
end = src.index('# ===========================================================================\n# 5. AddBattleXP')
new_apply = '''def _exe_bcast_canon(bs):
    out = []
    for b in bs:
        if b.get("off") == "0xb0":
            out.append(("0xb0", b.get("byte0")))
        elif b.get("off") == "0xa0":
            dw = b.get("dwords") or [0, 0]
            out.append(("0xa0", dw[0], dw[1]))
        else:
            out.append((b.get("off"), tuple(b.get("dwords") or []), b.get("byte0")))
    return out


def _port_ev_canon(events):
    out = []
    for ev in events:
        name, payload = ev[0], ev[1]
        if name == "one_shot_flag_broadcast":
            out.append(("0xb0", 1 if payload else 0))
        elif name == "cached_alcohol_changed":
            out.append(("0xa0", payload[0], payload[1]))
        elif name == "alcohol_max_changed":
            out.append(("synthetic_alcohol_max_changed", tuple(payload)))
        else:
            out.append((name, payload))
    return out


def probe_apply_level_row(e: Emu43):
    e.set_rows(REAL_ROWS)
    row6 = REAL_ROWS[5]
    def run(name, *, alc, flag, f1ec, f1e8, f240, row, ov=None, rule_none=False):
        rule = None if rule_none else (M.Rule(ov) if ov else M.Rule())
        st = setup(e, rule, REAL_ROWS, alcohol_max=alc, flag=flag, f1ec=f1ec, f1e8=f1e8, f240=f240)
        reset_logs(e)
        if isinstance(row, int):
            row_ptr = e.rows[row]
        else:
            row_ptr = e.alloc(0x30, 0x10)
            for off, key in [(0x08, "XPToThisLevel"), (0x0C, "XPToThisLevelHard"),
                             (0x10, "AlcoholMax"), (0x14, "TrickCount"), (0x18, "HandLimit"),
                             (0x1C, "LP"), (0x20, "SoulCapacity"), (0x24, "SoulVariety")]:
                e.wi32(row_ptr + off, int(row.get(key, 0)))
        e.call(0x144E05E50, (st, row_ptr))
        exe_fields = {
            "alcohol_max": e.ri32(st + 0x23C), "lp": e.ri32(st + 0x244),
            "max_lp": e.ri32(st + 0x248), "trick_count": e.ri32(st + 0x278),
            "hand_limit": e.ri32(st + 0x234), "soul_capacity": e.ri32(st + 0x264),
            "soul_variety": e.ri32(st + 0x268), "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "cached_1e8": e.ri32(st + 0x1E8),
        }
        exe_b = broadcast_summary(e)
        ps = M.PlayerState(alcohol_max=alc, lp=0, max_lp=0, trick_count=0, hand_limit=0,
                           soul_capacity=0, soul_variety=0, broadcast_flag=flag,
                           cached_alcohol_flag=f1ec, cached_alcohol=f1e8,
                           alcohol_max_base=f240)
        rowdict = row6 if row == 6 else row
        M.apply_level_row(ps, rowdict, rule)
        port_fields = {
            "alcohol_max": ps.alcohol_max, "lp": ps.lp, "max_lp": ps.max_lp,
            "trick_count": ps.trick_count, "hand_limit": ps.hand_limit,
            "soul_capacity": ps.soul_capacity, "soul_variety": ps.soul_variety,
            "broadcast_flag": ps.broadcast_flag, "cached_1e8": ps.cached_alcohol,
        }
        ec = _exe_bcast_canon(exe_b)
        pc = _port_ev_canon(ps.events)
        exe_full = {**exe_fields, "broadcast_canon": ec, "broadcasts": exe_b}
        port_full = {**port_fields, "broadcast_canon": pc, "events": ps.events}
        _cmp_keys = ("alcohol_max", "lp", "max_lp", "trick_count", "hand_limit",
                     "soul_capacity", "soul_variety", "broadcast_flag", "cached_1e8")
        status = "MATCH" if (all(exe_fields[k] == port_fields[k] for k in _cmp_keys) and ec == pc) else "MISMATCH"
        diffs = []
        for k in ("alcohol_max", "lp", "max_lp", "trick_count", "hand_limit",
                  "soul_capacity", "soul_variety", "broadcast_flag", "cached_1e8"):
            if exe_fields[k] != port_fields[k]:
                diffs.append(f"{k}: exe={exe_fields[k]} port={port_fields[k]}")
        if ec != pc:
            diffs.append(f"broadcast seq: exe={ec} port={pc}")
        add("apply_level_row", name, exe_full, port_full, status=status, note="; ".join(diffs))
        return exe_fields, exe_b, ps, ec, pc
    run("row6_full_f1ec0_flag0", alc=10, flag=0, f1ec=0, f1e8=7, f240=35, row=6)
    run("exe_broadcast_flag_set", alc=10, flag=0, f1ec=1, f1e8=0, f240=0, row=6)
    run("exe_cached_1e8_update", alc=10, flag=1, f1ec=0, f1e8=7, f240=35, row=6)
    run("alcohol_unchanged_still_sets_flag_broadcast", alc=20, flag=0, f1ec=1, f1e8=0, f240=0, row=6)
    run("flag1_calc_cached_unchanged", alc=10, flag=1, f1ec=0, f1e8=55, f240=35, row=6)
    run("flag1_cached_changes_only_a0", alc=10, flag=1, f1ec=0, f1e8=7, f240=35, row=6)
    synrow = {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 150, "TrickCount": 9,
              "HandLimit": -2, "LP": 5, "SoulCapacity": 3, "SoulVariety": 4}
    run("synthetic_caps_row_fields", alc=0, flag=1, f1ec=1, f1e8=0, f240=0, row=synrow,
        ov={"0xf8": 99})
    run("synthetic_null_rule_caps", alc=0, flag=1, f1ec=1, f1e8=0, f240=0, row=synrow,
        rule_none=True)
    run("synthetic_caps_row_fields_flag0_f1ec0", alc=0, flag=0, f1ec=0, f1e8=5, f240=10,
        row=synrow, ov={"0xf8": 99})
    run("synthetic_null_rule_flag1_f1ec0", alc=12, flag=1, f1ec=0, f1e8=5, f240=10,
        row=synrow, rule_none=True)
    run("row1_f1ec0_flag0", alc=0, flag=0, f1ec=0, f1e8=0, f240=0, row=REAL_ROWS[0])


'''
src = src[:start] + new_apply + src[end:]

old_ps = '''        ps = M.PlayerState(total_xp=total, level=level, coin=coin, lp=lp, max_lp=max_lp,
                           alcohol_max=alc, trick_count=0, hand_limit=0, soul_capacity=0,
                           soul_variety=0, difficulty=saved_diff, current_game_level=cur,
                           run_alcohol_consumed=run_alcohol, broadcast_flag=flag)
        pres = M.add_battle_xp(ps, amount, rows, rule)
        pcodes = port_event_codes(ps)
        port_core_seq = [c for c in pcodes if c != "(port:synthetic_alc_event)"]
        port = {
            "total_xp": ps.total_xp, "level": ps.level, "lp": ps.lp, "max_lp": ps.max_lp,
            "alcohol_max": ps.alcohol_max, "trick_count": ps.trick_count,
            "hand_limit": ps.hand_limit, "soul_capacity": ps.soul_capacity,
            "soul_variety": ps.soul_variety, "run_alcohol_consumed": ps.run_alcohol_consumed,
            "broadcast_flag": ps.broadcast_flag,
            "effective_xp": pres.get("effective_xp"), "leveled_up": pres.get("leveled_up"),
            "level_up_params": pres.get("level_up_params"),
            "broadcast_seq": pcodes,
        }
        exe_state = {k: exe[k] for k in port if k in exe and k != "effective_xp"}
        exe_cmp = {k: exe[k] for k in ("total_xp", "level", "lp", "max_lp", "alcohol_max",
                                       "trick_count", "hand_limit", "soul_capacity",
                                       "soul_variety", "run_alcohol_consumed", "broadcast_flag")}
        port_cmp = {k: port[k] for k in exe_cmp}
        state_eq = exe_cmp == port_cmp
        result_eq = exe["effective_xp"] == port["effective_xp"]
        seq_eq = exe["broadcast_seq"] == port_core_seq
        status = "MATCH" if (state_eq and result_eq and seq_eq) else "MISMATCH"'''
new_ps = '''        ps = M.PlayerState(total_xp=total, level=level, coin=coin, lp=lp, max_lp=max_lp,
                           alcohol_max=alc, trick_count=0, hand_limit=0, soul_capacity=0,
                           soul_variety=0, difficulty=saved_diff, current_game_level=cur,
                           run_alcohol_consumed=run_alcohol, broadcast_flag=flag,
                           cached_alcohol_flag=f1ec, cached_alcohol=f1e8,
                           alcohol_max_base=f240)
        pres = M.add_battle_xp(ps, amount, rows, rule)
        pcodes = port_event_codes(ps)
        port_core_seq = [c for c in pcodes if c != "(port:synthetic_alc_event)"]
        port = {
            "total_xp": ps.total_xp, "level": ps.level, "lp": ps.lp, "max_lp": ps.max_lp,
            "alcohol_max": ps.alcohol_max, "trick_count": ps.trick_count,
            "hand_limit": ps.hand_limit, "soul_capacity": ps.soul_capacity,
            "soul_variety": ps.soul_variety, "run_alcohol_consumed": ps.run_alcohol_consumed,
            "broadcast_flag": ps.broadcast_flag, "cached_1e8": ps.cached_alcohol,
            "effective_xp": pres.get("effective_xp"), "leveled_up": pres.get("leveled_up"),
            "level_up_params": pres.get("level_up_params"),
            "broadcast_seq": pcodes,
        }
        exe_state = {k: exe[k] for k in port if k in exe and k != "effective_xp"}
        exe_cmp = {k: exe[k] for k in ("total_xp", "level", "lp", "max_lp", "alcohol_max",
                                       "trick_count", "hand_limit", "soul_capacity",
                                       "soul_variety", "run_alcohol_consumed", "broadcast_flag",
                                       "cached_1e8")}
        port_cmp = {k: port[k] for k in exe_cmp}
        state_eq = exe_cmp == port_cmp
        result_eq = exe["effective_xp"] == port["effective_xp"]
        seq_eq = exe["broadcast_seq"] == port_core_seq
        status = "MATCH" if (state_eq and result_eq and seq_eq) else "MISMATCH"'''
assert old_ps in src
src = src.replace(old_ps, new_ps)

# extra fix03 scenarios for cached/flag in add_battle_xp
old_tail = '''    run("rows_nonnull_control", amount=50, f1ec=1)
    # exact saturation boundary: total=INT_MAX-5 amount=100 -> INT_MAX
    run("saturate_exact_intmax", amount=100, total=2147483640, f1ec=1)'''
new_tail = '''    run("rows_nonnull_control", amount=50, f1ec=1)
    run("levelup_with_1ec0_cached_old7_base35_flag0", amount=50, f1ec=0, f1e8=7, f240=35)
    run("levelup_flag1_f1ec0_cached_old7_base35", amount=50, f1ec=0, f1e8=7, f240=35, flag=1)
    # exact saturation boundary: total=INT_MAX-5 amount=100 -> INT_MAX
    run("saturate_exact_intmax", amount=100, total=2147483640, f1ec=1)'''
assert old_tail in src
src = src.replace(old_tail, new_tail)

Path(r'C:\dgps4-a43\work\par03_probe43_fix03b.py').write_text(src, encoding='utf-8')
print('written adapted probe', len(src))
