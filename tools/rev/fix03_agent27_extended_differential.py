#!/usr/bin/env python3
"""fix03 / agent-27 H2: extended P02-C differential probe (shipping exe emulation
vs candidate scoring model).

Complements agent-17's reports/evidence/par02/agent17/p02c_probe.py with cases
requested in the fix03 brief H2:
  * XPMultiplier +inf / -inf / NaN / -0.0 / subnormal / huge across total_xp
    {-5, 0, 1, 37, INT_MAX} and difficulties {0,1,7,0xff,0x100,0x101,0x102,0x1ff,0x201,-255,-1};
  * difficulty low-byte (uint8) truncation in effective_total_xp,
    calc_level_for_xp, get_cumulative_xp_table, get_difficulty_preview,
    get_difficulty (state byte);
  * apply_level_row full matrix: flag_0x41a {0,1} x f1ec {0,1} x alcohol
    {unchanged, changed} x cache {same, changed} with broadcast sequence and
    payloads (+0xb0 byte {1}, +0xa0 {old,new}) and 0x144e07e80 call count;
  * add_battle_xp ordering incl. +0xa0 from ApplyLevelRow (+0x1ec==0 cache
    change), no-level-up trailing +0xb0, early-exit +0xb0, old-row-null path,
    hard inf multiplier level-up.

Shipping exe functions are executed unmodified under Unicorn using agent-17's
documented harness (verbatim copy under reports/evidence/fix03/agent27/
harness_agent17/, from origin/agent-17/help-par02 @ acd90eb5128c7465d73cd002ce69b42d1c5397d7).
Only UE helper callees are hooked as documented in emu_lib.py.  No original
game bytes are emitted; results contain only derived integers, sequences and
delegate offsets.
"""
from __future__ import annotations

import argparse
import inspect
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DEFAULT_HARNESS = REPO / "reports" / "evidence" / "fix03" / "agent27" / "harness_agent17"

MATCH = "MATCH"
MISMATCH = "MISMATCH"


def _json_safe(v):
    if isinstance(v, float) and (v != v or abs(v) == float("inf")):
        return str(v)
    return v


def _rule_desc(ov):
    if ov is None:
        return None
    out = {}
    for k, v in ov.items():
        if isinstance(v, dict):
            out[k] = {kk: _json_safe(vv) for kk, vv in v.items()}
        else:
            out[k] = _json_safe(v)
    return out


class ExtProbe:
    def __init__(self, candidate_root: Path, harness_dir: Path):
        self.cand = Path(candidate_root)
        self.harness_dir = Path(harness_dir)
        sys.path.insert(0, str(self.harness_dir))
        from emu_lib import Emu, PE, real_rows_from_candidate  # type: ignore
        self.Emu = Emu
        self.PE = PE
        self.real_rows_from_candidate = real_rows_from_candidate
        self.pe = PE()
        self.e = Emu(self.pe)
        self._e2 = None
        self.rows = real_rows_from_candidate(self.cand)
        sys.path.insert(0, str(self.cand / "tools" / "gameplay"))
        import p07_scoring_model as M  # type: ignore
        self.M = M
        self.results = []
        params = inspect.signature(M.PlayerState.__init__).parameters
        self.ps_params = set(params)
        self.p_flag_1ec = self._find_param(
            ["cached_alcohol_flag", "flag_1ec", "cache_valid_1ec", "cached_flag_1ec",
             "cache_1ec_flag", "cached_valid"],
            lambda n: "1ec" in n)
        self.p_cached_1e8 = self._find_param(
            ["cached_alcohol", "cached_1e8", "cached_alcohol_max", "cache_1e8", "alcohol_cache"],
            lambda n: "1e8" in n or ("cache" in n and "flag" not in n and "valid" not in n))
        self.p_f240 = self._find_param(
            ["alcohol_max_base", "base_alcohol_max", "alcohol_base_max", "base_alcohol", "f240"],
            lambda n: "240" in n or ("base" in n and "alcohol" in n))

    def _find_param(self, candidates, predicate):
        for c in candidates:
            if c in self.ps_params:
                return c
        for n in self.ps_params:
            if predicate(n):
                return n
        return None

    def add(self, group, name, inputs, emu_val, port_val, note=""):
        equal = emu_val == port_val
        self.results.append({
            "group": group, "name": name, "inputs": inputs,
            "exe_emulated": emu_val, "port_model": port_val,
            "equal": equal, "status": MATCH if equal else MISMATCH,
            "note": note,
        })
        return equal

    # ------------------------------------------------------------- setup
    def sync_rule(self, rule, emu=None):
        if rule is None:
            return 0
        e = emu if emu is not None else self.e
        base = e.alloc(0x200)
        e.write_rule(
            base,
            xp_mult=rule.xp_multiplier,
            max_alcohol=rule.max_alcohol_max,
            game_levels=rule.game_level_count,
            max_level_override=rule.max_player_level_override,
        )
        return base

    def setup(self, *, emu=None, rows=None, rule=None, table=True, level=1, total=0,
              lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=0,
              flag=0, f1ec=0, f1e8=0, f240=0, calc_ret=0):
        e = emu if emu is not None else self.e
        st = e.setup_state()
        e.set_rows(rows if rows is not None else None)
        rule_ptr = self.sync_rule(rule, emu=e)
        e.w64(st + 0x2D0, rule_ptr)
        e.w64(st + 0x2D8, e.table_ptr if table and rows is not None else 0)
        e.wi32(st + 0x24C, level)
        e.wi32(st + 0x250, total)
        e.wi32(st + 0x244, lp)
        e.wi32(st + 0x248, max_lp)
        e.wi32(st + 0x23C, alc)
        e.wi32(st + 0x238, coin)
        e.wi32(st + 0x19C, cur)
        e.wi32(st + 0x254, saved_diff)
        e.wi32(st + 0x258, run)
        e.uc.mem_write(st + 0x41A, bytes([flag & 0xFF]))
        e.uc.mem_write(st + 0x1EC, bytes([f1ec & 0xFF]))
        e.wi32(st + 0x1E8, f1e8)
        e.wi32(st + 0x240, f240)
        e.calc_cached_return = calc_ret
        e.cached_calc_calls.clear()
        return st, rule_ptr

    def make_ps(self, **kw):
        accepted = {k: v for k, v in kw.items() if k in self.ps_params}
        alias = {}
        if self.p_flag_1ec and "flag_1ec" in kw:
            alias[self.p_flag_1ec] = kw["flag_1ec"]
        if self.p_cached_1e8 and "cached_1e8" in kw:
            alias[self.p_cached_1e8] = kw["cached_1e8"]
        if self.p_f240 and "f240" in kw:
            alias[self.p_f240] = kw["f240"]
        accepted.update(alias)
        return self.M.PlayerState(**accepted)

    def ps_cached(self, ps):
        if self.p_cached_1e8:
            return getattr(ps, self.p_cached_1e8, "field_absent")
        return getattr(ps, "cached_1e8", "field_absent")

    def ps_flag(self, ps):
        if self.p_flag_1ec:
            return getattr(ps, self.p_flag_1ec, "field_absent")
        return getattr(ps, "flag_1ec", "field_absent")

    def ps_f240(self, ps):
        if self.p_f240:
            return getattr(ps, self.p_f240, "field_absent")
        return getattr(ps, "f240", "field_absent")

    # ------------------------------------------------------------- events
    @staticmethod
    def _norm_delegate(name: str) -> str:
        low = name.lower()
        if "alcohol_max_changed" in low or "0x23c" in low:
            return "synthetic_0x23c"
        if "0xa0" in low or "cached" in low or "cache" in low or "1ec" in low:
            return "0xa0"
        if "0xb0" in low or "one_shot" in low or ("flag" in low):
            return "0xb0"
        if "0xc0" in low or "lp_changed" in low:
            return "0xc0"
        if "0x148" in low or "level_changed" in low:
            return "0x148"
        if "0x158" in low or "effective" in low:
            return "0x158"
        return name

    @classmethod
    def norm_port_events(cls, events):
        out = []
        for ev in events or []:
            if isinstance(ev, dict):
                name = str(ev.get("name") or ev.get("event") or ev.get("type") or ev.get("delegate") or "")
                payload = ev.get("payload", ev)
            elif isinstance(ev, (tuple, list)):
                name = str(ev[0]) if ev else ""
                payload = ev[1] if len(ev) > 1 else None
            else:
                name = str(ev)
                payload = None
            d = cls._norm_delegate(name)
            out.append({"delegate": d, "payload": cls._norm_payload(d, payload), "raw_name": name})
        return out

    @staticmethod
    def _norm_payload(delegate, payload):
        if delegate == "0xb0":
            if isinstance(payload, bool):
                return int(payload) & 0xFF
            if isinstance(payload, int):
                return payload & 0xFF
            if isinstance(payload, (tuple, list)) and payload:
                return int(payload[0]) & 0xFF
            if isinstance(payload, dict):
                for k in ("byte0", "value", "new", "flag"):
                    if k in payload:
                        return int(payload[k]) & 0xFF
                return payload
            return None
        if delegate in ("0xa0", "0xc0", "0x148"):
            if isinstance(payload, (tuple, list)) and len(payload) >= 2:
                return [int(payload[0]), int(payload[1])]
            if isinstance(payload, dict):
                if "old" in payload and "new" in payload:
                    return [int(payload["old"]), int(payload["new"])]
                if "dwords" in payload:
                    return [int(x) for x in payload["dwords"][:2]]
                return payload
            return None
        if delegate == "0x158":
            if isinstance(payload, int):
                return [payload]
            if isinstance(payload, (tuple, list)) and payload:
                return [int(payload[0])]
            if isinstance(payload, dict) and "dwords" in payload:
                return [int(payload["dwords"][0])]
            return None
        return payload

    @classmethod
    def norm_exe_broadcasts(cls, broadcasts):
        out = []
        for b in broadcasts:
            off = b.get("delegate_off")
            d = f"0x{off:x}" if off is not None else f"abs{b['delegate_abs']:#x}"
            dw = list(b.get("dwords", []))
            if d == "0xb0":
                payload = b.get("byte0")
            elif d in ("0xa0", "0xc0", "0x148"):
                payload = dw[:2]
            elif d == "0x158":
                payload = dw[:1]
            else:
                payload = dw
            out.append({"delegate": d, "payload": payload})
        return out

    # ------------------------------------------------- group: effective
    def probe_effective_ext(self):
        M = self.M
        inf = float("inf")
        nan = float("nan")
        mults = [
            ("posinf", inf), ("neginf", -inf), ("nan", nan),
            ("negzero", -0.0), ("zero", 0.0), ("neg2", -2.0),
            ("neg_subnormal", -1e-45), ("subnormal", 1e-45),
            ("1.5", 1.5), ("2", 2.0), ("max_float", 3.4028234663852886e38),
        ]
        totals = [-5, 0, 1, 37, 2147483647]
        for ml, mv in mults:
            ov = {"modifiers": {"XPMultiplier": mv}}
            rule = M.Rule(ov)
            for total in totals:
                st, _ = self.setup(rows=self.rows, rule=rule, total=total)
                emu = self.e.call("effective_total_xp_impl", (st, 1)) & 0xFFFFFFFF
                port = M.effective_total_xp(total, 1, rule)
                self.add("effective_total_xp_ext", f"mult_{ml}_total_{total}",
                         {"difficulty": 1, "total_xp": total, "XPMultiplier": ml}, emu, port)
        # hard with +inf for M1 edge (mirrors M1 notes)
        rule_inf = M.Rule({"modifiers": {"XPMultiplier": inf}})
        rule_nan = M.Rule({"modifiers": {"XPMultiplier": nan}})
        rule_neginf = M.Rule({"modifiers": {"XPMultiplier": -inf}})
        diff_cases = [
            (0x100, 37, rule_inf, "0x100_inf"),
            (0x101, 37, rule_inf, "0x101_inf"),
            (0x102, 37, rule_inf, "0x102_inf"),
            (0x1ff, 37, rule_inf, "0x1ff_inf"),
            (0x201, 37, rule_inf, "0x201_inf"),
            (0xff, 37, rule_inf, "0xff_inf"),
            (-255, 37, rule_inf, "-255_lowbyte1_inf"),
            (-256, 37, rule_inf, "-256_lowbyte0_inf"),
            (0x201, 37, rule_nan, "0x201_nan"),
            (0x201, 37, rule_neginf, "0x201_neginf"),
        ]
        for diff, total, rule, label in diff_cases:
            st, _ = self.setup(rows=self.rows, rule=rule, total=total)
            emu = self.e.call("effective_total_xp_impl", (st, diff)) & 0xFFFFFFFF
            port = M.effective_total_xp(total, diff, rule)
            self.add("effective_total_xp_ext", f"diff_{label}",
                     {"difficulty": diff, "total_xp": total, "rule_mult": label.split("_")[-1]},
                     emu, port,
                     note="exe reads dl (difficulty & 0xff); port compares full integer == 1" if diff not in (0, 1) else "")
        # rule null with hard difficulty -> default mult 1.0
        st, _ = self.setup(rows=self.rows, rule=None, total=37)
        emu = self.e.call("effective_total_xp_impl", (st, 1)) & 0xFFFFFFFF
        self.add("effective_total_xp_ext", "rule_null_diff1", {"difficulty": 1, "total_xp": 37, "rule": None},
                 emu, M.effective_total_xp(37, 1, None))

    # ------------------------------------------------- group: calc level
    def probe_calc_level_ext(self):
        M = self.M
        cases = []
        for diff in (0, 1, 7, 0xff, 0x100, 0x101, 0x102, 0x1ff, 0x201, -255, -1):
            cases.append((diff, 30, None, f"diff_{diff}_xp30"))
            cases.append((diff, 33, {"0x180": 5}, f"diff_{diff}_xp33_override5"))
        cases += [
            (0x101, 0, None, "0x101_xp0"),
            (0x101, 62, None, "0x101_xp62"),
            (0x101, 63, None, "0x101_xp63"),
            (0x101, 1372, None, "0x101_xp1372"),
            (0x201, 70, None, "0x201_xp70"),
            (0x1ff, 71, None, "0x1ff_xp71"),
        ]
        for diff, xp, ov, label in cases:
            rule = None if ov is None else M.Rule(ov)
            st, _ = self.setup(rows=self.rows, rule=rule)
            emu = self.e.call("calc_level_for_xp", (st, xp, diff)) & 0xFFFFFFFF
            port = M.calc_level_for_xp(xp, diff, self.rows, rule)
            self.add("calc_level_for_xp_ext", label,
                     {"xp": xp, "difficulty": diff, "rule": _rule_desc(ov)}, emu, port,
                     note="exe reads r8b (low byte)" if diff not in (0, 1) else "")

    # ------------------------------------------------- group: cumulative
    def probe_cumulative_ext(self):
        M = self.M
        e = self.e
        for diff in (0, 1, 7, 0xff, 0x100, 0x101, 0x102, 0x1ff, 0x201, -255, -1):
            for rule_ov, rl in ((None, "noov"), ({"0x180": 6}, "ov6")):
                rule = None if rule_ov is None else M.Rule(rule_ov)
                st, _ = self.setup(rows=self.rows, rule=rule)
                out = e.alloc(0x40)
                e.uc.mem_write(out, b"\x00" * 16)
                e.call("get_cumulative_xp_table", (st, out, diff))
                ptr = e.r64(out)
                cnt = e.r32(out + 8)
                emu = [e.ri32(ptr + 4 * i) for i in range(cnt)] if ptr and cnt else []
                port = M.get_cumulative_xp_table(self.rows, diff, rule)
                self.add("cumulative_ext", f"diff_{diff}_{rl}",
                         {"difficulty": diff, "rule": rule_ov}, emu, port,
                         note="exe reads r8b (low byte)" if diff not in (0, 1) else "")

    # ------------------------------------------------- group: preview
    def probe_preview_ext(self):
        M = self.M
        e = self.e
        inf = float("inf")
        nan = float("nan")
        cases = []
        for diff in (0, 1, 0xff, 0x100, 0x101, 0x102, 0x1ff, 0x201, -255, -1):
            cases.append((f"diff_{diff}_xp30", diff, 30, 50, None))
            cases.append((f"diff_{diff}_xp33", diff, 33, 50, None))
        for ml, mv in (("posinf", inf), ("neginf", -inf), ("nan", nan), ("neg2", -2.0), ("1.5", 1.5)):
            for total in (0, 37, 2147483647):
                cases.append((f"mult_{ml}_total_{total}", 1, total, 50, {"modifiers": {"XPMultiplier": mv}}))
        for label, diff, total, coin, ov in cases:
            rule = None if ov is None else M.Rule(ov)
            st, _ = self.setup(rows=self.rows, rule=rule, level=1, total=total, coin=coin)
            out = e.alloc(0x40)
            e.uc.mem_write(out, b"\x00" * 0x30)
            e.call("get_difficulty_preview", (st, out, diff))
            emu = list(struct.unpack("<12i", e.uc.mem_read(out, 48)))
            ps = self.make_ps(level=1, total_xp=total, coin=coin)
            port = M.get_difficulty_preview(ps, diff, self.rows, rule)
            self.add("preview_ext", label,
                     {"difficulty": diff, "state": {"level": 1, "total_xp": total, "coin": coin}, "rule": _rule_desc(ov)},
                     emu, port, note="exe reads r8b (low byte)" if diff not in (0, 1) else "")

    # ------------------------------------------------- group: get_difficulty byte
    def probe_difficulty_ext(self):
        M = self.M
        e = self.e
        for cur, saved, count in [
            (3, 0x101, 5), (3, 0x1ff, 5), (3, 0x201, 5), (3, 0x100, 5),
            (3, 0xff, 5), (3, -255, 5), (2, 0x101, 2), (5, 0x101, 5),
            (5, 0, 5), (5, 2, 5),
        ]:
            rule = M.Rule({"0x120": count})
            st, _ = self.setup(rows=self.rows, rule=rule, cur=cur, saved_diff=saved)
            emu = e.call("get_difficulty", (st,)) & 0xFF
            port = M.get_difficulty(self.make_ps(current_game_level=cur, difficulty=saved), rule, False)
            self.add("get_difficulty_byte", f"cur{cur}_saved{saved}_count{count}",
                     {"cur": cur, "saved": saved, "count": count}, emu, port,
                     note="exe returns zero-extended byte[state+0x254]; port should store/return uint8")

    # ------------------------------------------------- group: apply_level_row matrix
    def _get_e2(self):
        """Second emulator where CalcCachedAlcohol 0x144e07e80 runs its REAL body.

        The vendored agent-17 harness hooks 0x144e07e80 (V_CALC_CACHED) so
        ApplyLevelRow scenarios can supply a synthetic cache value.  Here the
        original shipping-exe bytes at that VA are restored, the hook removed,
        and only the UE-global progress lookup 0x144e0b870 (not a state field;
        see H1 evidence) is hooked to return a synthetic progress object or null.
        """
        if self._e2 is not None:
            return self._e2
        import unicorn.x86_const as ux  # type: ignore
        e2 = self.Emu(self.pe)
        e2.hooked.pop(0x144E07E80, None)
        e2.uc.mem_write(0x144E07E80, self.pe.read(0x144E07E80, 0x78))
        self._e2_progress_ptr = 0
        holder = self

        def _h_progress(uc):
            uc.reg_write(ux.UC_X86_REG_RAX, holder._e2_progress_ptr)

        e2._install_hook(0x144E0B870, _h_progress)
        self._e2_progress = e2.alloc(0x400)
        self._e2 = e2
        return e2

    def _set_progress(self, e2, base=0, f2b0=0, p248=0):
        if not base:
            self._e2_progress_ptr = 0
            return
        e2.uc.mem_write(self._e2_progress, b"\x00" * 0x380)
        e2.wi32(self._e2_progress + 0x2B0, f2b0)
        e2.wi32(self._e2_progress + 0x248, p248)
        self._e2_progress_ptr = self._e2_progress

    @staticmethod
    def _s32(v):
        v &= 0xFFFFFFFF
        return v - 0x100000000 if v >= 0x80000000 else v

    @classmethod
    def _cached_reference(cls, f240, alc, cap, prog_2b0=0, prog_248=0):
        cap_eff = max(0, cap)
        total = cls._s32(f240) + cls._s32(alc) + cls._s32(prog_2b0) + cls._s32(prog_248)
        return max(0, min(total, cap_eff))

    def _apply_fields(self, st, emu=None):
        e = emu if emu is not None else self.e
        return {
            "alcohol_max": e.ri32(st + 0x23C),
            "lp": e.ri32(st + 0x244),
            "max_lp": e.ri32(st + 0x248),
            "trick_count": e.ri32(st + 0x278),
            "hand_limit": e.ri32(st + 0x234),
            "soul_capacity": e.ri32(st + 0x264),
            "soul_variety": e.ri32(st + 0x268),
            "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "flag_1ec": e.uc.mem_read(st + 0x1EC, 1)[0],
            "cached_1e8": e.ri32(st + 0x1E8),
        }

    def _port_apply_fields(self, ps):
        return {
            "alcohol_max": ps.alcohol_max, "lp": ps.lp, "max_lp": ps.max_lp,
            "trick_count": ps.trick_count, "hand_limit": ps.hand_limit,
            "soul_capacity": ps.soul_capacity, "soul_variety": ps.soul_variety,
            "broadcast_flag": ps.broadcast_flag,
            "flag_1ec": self.ps_flag(ps),
            "cached_1e8": self.ps_cached(ps),
        }

    def _apply_scenarios(self):
        M = self.M
        row_idx = 6  # DT row 6: AlcoholMax=20, Trick=1, Hand=4, LP=2, SoulCap=4, SoulVar=7
        row = self.rows[row_idx - 1]
        out = []
        for flag in (0, 1):
            for f1ec in (0, 1):
                for alc_in in (10, 20):
                    for cached_in in (7, 20):
                        rule = M.Rule()
                        new_alc = max(0, min(rule.max_alcohol_max, row["AlcoholMax"]))
                        calc_ret = self._cached_reference(0, new_alc, rule.max_alcohol_max)
                        out.append((f"flag{flag}_f1ec{f1ec}_alc{alc_in}_cache{cached_in}",
                                    dict(flag=flag, f1ec=f1ec, alc_in=alc_in,
                                         cached_in=cached_in, f240=0, calc_ret=calc_ret),
                                    None))
        extra = [
            ("f240_5_flag0_f1ec0_cache_change", dict(flag=0, f1ec=0, alc_in=10, cached_in=7, f240=5), None),
            ("f240_5_flag1_f1ec0_cache_change", dict(flag=1, f1ec=0, alc_in=10, cached_in=7, f240=5), None),
            ("f240_5_flag0_f1ec1_cache_unchanged", dict(flag=0, f1ec=1, alc_in=10, cached_in=7, f240=5), None),
            ("f240_5_flag0_f1ec0_cache_same25", dict(flag=0, f1ec=0, alc_in=10, cached_in=25, f240=5), None),
            ("f240_neg100_flag0_f1ec0_cache_to_0", dict(flag=0, f1ec=0, alc_in=10, cached_in=7, f240=-100), None),
            ("f240_neg100_flag1_f1ec0_cache_same0", dict(flag=1, f1ec=0, alc_in=20, cached_in=0, f240=-100), None),
            ("cap15_f240_5_flag0_f1ec0", dict(flag=0, f1ec=0, alc_in=10, cached_in=7, f240=5), {"0xf8": 15}),
            ("cap_neg5_f2400_flag0_f1ec0", dict(flag=0, f1ec=0, alc_in=10, cached_in=7, f240=0), {"0xf8": -5}),
            ("cap_neg5_flag1_f1ec0_cache_same0", dict(flag=1, f1ec=0, alc_in=20, cached_in=0, f240=0), {"0xf8": -5}),
            ("cap0_f240_5_flag0_f1ec0", dict(flag=0, f1ec=0, alc_in=10, cached_in=7, f240=5), {"0xf8": 0}),
        ]
        for label, kw, ov in extra:
            rule = M.Rule(ov)
            new_alc = max(0, min(rule.max_alcohol_max, row["AlcoholMax"]))
            calc_ret = self._cached_reference(kw["f240"], new_alc, rule.max_alcohol_max)
            out.append((label, dict(kw, calc_ret=calc_ret), ov))
        return row_idx, row, out

    def _run_apply(self, *, emu, row_idx, row, kw, rule):
        e = emu
        st, _ = self.setup(emu=emu, rows=self.rows, rule=rule, alc=kw["alc_in"],
                           flag=kw["flag"], f1ec=kw["f1ec"], f1e8=kw["cached_in"],
                           f240=kw["f240"], calc_ret=kw["calc_ret"])
        e.broadcasts.clear()
        e.cached_calc_calls.clear()
        e.call("apply_level_row", (st, e.rows[row_idx]))
        return {
            "fields": self._apply_fields(st, emu),
            "broadcasts": self.norm_exe_broadcasts(e.broadcasts),
        }

    def _run_port_apply(self, row, kw, rule):
        M = self.M
        ps = self.make_ps(alcohol_max=kw["alc_in"], lp=0, max_lp=0, trick_count=0,
                          hand_limit=0, soul_capacity=0, soul_variety=0,
                          broadcast_flag=kw["flag"], flag_1ec=kw["f1ec"],
                          cached_1e8=kw["cached_in"], f240=kw["f240"])
        M.apply_level_row(ps, row, rule)
        pev = self.norm_port_events(ps.events)
        return {
            "fields": self._port_apply_fields(ps),
            "broadcasts": [{"delegate": x["delegate"], "payload": x["payload"]} for x in pev],
        }

    def probe_apply_ext(self):
        M = self.M
        row_idx, row, scenarios = self._apply_scenarios()
        for label, kw, ov in scenarios:
            rule = M.Rule(ov)
            exe_val = self._run_apply(emu=self.e, row_idx=row_idx, row=row, kw=kw, rule=rule)
            port_val = self._run_port_apply(row, kw, rule)
            self.add("apply_level_row_matrix", label,
                     {"flag": kw["flag"], "f1ec": kw["f1ec"], "alcohol_in": kw["alc_in"],
                      "cached_in": kw["cached_in"], "f240": kw["f240"],
                      "calc_ret": kw["calc_ret"], "row": row_idx, "rule": _rule_desc(ov)},
                     exe_val, port_val,
                     note=("missing port state fields: "
                           + ",".join(x for x in (
                               "" if self.p_flag_1ec else "flag_1ec",
                               "" if self.p_cached_1e8 else "cached_1e8",
                               "" if self.p_f240 else "f240") if x))
                     if (not self.p_flag_1ec or not self.p_cached_1e8 or not self.p_f240) else "")

    def probe_apply_realcalc_ext(self):
        """ApplyLevelRow against REAL exe CalcCachedAlcohol body (0x144e07e80).

        Progress lookup 0x144e0b870 returns null: verifies end-to-end cached
        alcohol computation (f240 + new alcohol_max, cap clamp incl. negative).
        """
        M = self.M
        e2 = self._get_e2()
        self._set_progress(e2, 0)
        row_idx, row, scenarios = self._apply_scenarios()
        for label, kw, ov in scenarios:
            rule = M.Rule(ov)
            exe_val = self._run_apply(emu=e2, row_idx=row_idx, row=row, kw=kw, rule=rule)
            port_val = self._run_port_apply(row, kw, rule)
            self.add("apply_level_row_realcalc", label,
                     {"flag": kw["flag"], "f1ec": kw["f1ec"], "alcohol_in": kw["alc_in"],
                      "cached_in": kw["cached_in"], "f240": kw["f240"],
                      "row": row_idx, "rule": _rule_desc(ov), "progress": None},
                     exe_val, port_val)

    def probe_calc_cached_ext(self):
        """Direct exe-emulation of CalcCachedAlcohol 0x144e07e80 (with progress)."""
        e2 = self._get_e2()
        M = self.M
        cases = [
            # label, f240, alc, rule override, use_progress, progress+0x2b0, progress+0x248
            ("base_only", 0, 16, None, False, 0, 0),
            ("f240_plus_alc", 5, 16, None, False, 0, 0),
            ("negative_sum_clamps_0", -100, 16, None, False, 0, 0),
            ("cap_clamps_sum", 50, 16, {"0xf8": 40}, False, 0, 0),
            ("cap_negative_clamps_0", 5, 16, {"0xf8": -5}, False, 0, 0),
            ("cap_zero", 5, 16, {"0xf8": 0}, False, 0, 0),
            ("progress_adds", 5, 16, None, True, 10, 3),
            ("progress_negative", 5, 16, None, True, -100, 3),
            ("progress_cap_clamp", 5, 16, {"0xf8": 20}, True, 10, 3),
            ("large_sum_cap_intmax", 2147483647, 2147483647, None, False, 0, 0),
            ("large_progress_cap", 2147483647, 100, {"0xf8": 2147483646}, True, 100, 100),
            ("rule_null", 12, 34, "null_rule", False, 0, 0),
        ]
        for label, f240, alc, ov, use_prog, p2b0, p248 in cases:
            if ov == "null_rule":
                rule = None
                cap = 0x7FFFFFFF
            else:
                rule = M.Rule(ov)
                cap = rule.max_alcohol_max
            st, _ = self.setup(emu=e2, rows=self.rows, rule=rule, alc=alc, f240=f240,
                               f1e8=0, f1ec=0)
            self._set_progress(e2, True if use_prog else 0, p2b0, p248)
            raw = e2.call("calc_cached_alcohol", (st,)) & 0xFFFFFFFF
            emu_val = self._s32(raw)
            expect = self._cached_reference(f240, alc, cap,
                                            p2b0 if use_prog else 0,
                                            p248 if use_prog else 0)
            self.add("calc_cached_alcohol_exe_truth", label,
                     {"f240": f240, "alcohol": alc, "cap": cap,
                      "progress": {"f2b0": p2b0, "f248": p248} if use_prog else None,
                      "rule": None if ov == "null_rule" else _rule_desc(ov)},
                     emu_val, expect,
                     note="exe 0x144e07e80 body with 0x144e0b870 progress hook; compare against audited formula (port has no progress input)")
            self._set_progress(e2, 0)

    # ------------------------------------------------- group: add_battle_xp order
    def _run_emu_add(self, *, rows, rule, amount, level, total, lp, max_lp, alc, coin,
                     cur, saved_diff, run, flag, f1ec, f1e8, f240, calc_ret, table=True):
        e = self.e
        st, _ = self.setup(rows=rows, rule=rule, table=table, level=level, total=total,
                           lp=lp, max_lp=max_lp, alc=alc, coin=coin, cur=cur,
                           saved_diff=saved_diff, run=run, flag=flag, f1ec=f1ec,
                           f1e8=f1e8, f240=f240, calc_ret=calc_ret)
        out = e.alloc(0x20)
        e.uc.mem_write(out, b"\x00" * 0x20)
        e.broadcasts.clear()
        e.param_diff_calls.clear()
        e.cached_calc_calls.clear()
        e.call("add_battle_xp", (st, out, amount & 0xFFFFFFFF))
        state = {
            "total_xp": e.ri32(st + 0x250), "level": e.ri32(st + 0x24C),
            "lp": e.ri32(st + 0x244), "max_lp": e.ri32(st + 0x248),
            "alcohol_max": e.ri32(st + 0x23C), "trick_count": e.ri32(st + 0x278),
            "hand_limit": e.ri32(st + 0x234), "soul_capacity": e.ri32(st + 0x264),
            "soul_variety": e.ri32(st + 0x268),
            "run_alcohol_consumed": e.ri32(st + 0x258),
            "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "cached_1e8": e.ri32(st + 0x1E8),
        }
        eff = None
        for b in e.broadcasts:
            if b.get("delegate_off") == 0x158:
                eff = b["dwords"][0]
        return {
            "state": state,
            "effective_xp": eff,
            "broadcasts": self.norm_exe_broadcasts(e.broadcasts),
            "calc_cached_calls": len(e.cached_calc_calls),
            "param_diff_calls": len(e.param_diff_calls),
            "out_num": e.r32(out + 8),
        }, st

    def probe_add_ext(self):
        M = self.M
        inf = float("inf")
        scenarios = [
            # label, kwargs, rule overrides
            ("lvlup_flag0_f1ec1_xp50", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15,
                                            coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1,
                                            f1e8=0, f240=0, calc_ret=0), None),
            ("lvlup_flag0_f1ec0_xp63_lp_c0_a0", dict(amount=63, level=1, total=0, lp=0, max_lp=0, alc=15,
                                                     coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=0,
                                                     f1e8=7, f240=0, calc_ret=17), None),
            ("lvlup_flag1_f1ec0_xp63_lp_c0_a0", dict(amount=63, level=1, total=0, lp=0, max_lp=0, alc=15,
                                                     coin=300, cur=1, saved_diff=0, run=0, flag=1, f1ec=0,
                                                     f1e8=7, f240=0, calc_ret=17), None),
            ("lvlup_flag1_f1ec1_xp63_lp_c0", dict(amount=63, level=1, total=0, lp=0, max_lp=0, alc=15,
                                                  coin=300, cur=1, saved_diff=0, run=0, flag=1, f1ec=1,
                                                  f1e8=7, f240=0, calc_ret=17), None),
            ("lvlup_flag0_f1ec0_cache_same", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15,
                                                  coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=0,
                                                  f1e8=16, f240=0, calc_ret=16), None),
            ("lvlup_flag0_f1ec0_alc_down_20_to_16", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=20,
                                                      coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=0,
                                                      f1e8=7, f240=0, calc_ret=16), None),
            ("no_lvlup_flag0_xp10", dict(amount=10, level=1, total=0, lp=0, max_lp=0, alc=15,
                                         coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1,
                                         f1e8=0, f240=0, calc_ret=0), None),
            ("no_lvlup_flag1_xp10", dict(amount=10, level=1, total=0, lp=0, max_lp=0, alc=15,
                                         coin=300, cur=1, saved_diff=0, run=0, flag=1, f1ec=1,
                                         f1e8=0, f240=0, calc_ret=0), None),
            ("early_amount0_run8_flag0", dict(amount=0, level=1, total=10, lp=0, max_lp=0, alc=0,
                                              coin=300, cur=1, saved_diff=0, run=8, flag=0, f1ec=1,
                                              f1e8=0, f240=0, calc_ret=0), None),
            ("early_amount0_run8_flag1", dict(amount=0, level=1, total=10, lp=0, max_lp=0, alc=0,
                                              coin=300, cur=1, saved_diff=0, run=8, flag=1, f1ec=1,
                                              f1e8=0, f240=0, calc_ret=0), None),
            ("early_amount0_run0_flag0", dict(amount=0, level=1, total=10, lp=0, max_lp=0, alc=0,
                                              coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1,
                                              f1e8=0, f240=0, calc_ret=0), None),
            ("lvlup_oldrow_null_level0", dict(amount=50, level=0, total=0, lp=0, max_lp=0, alc=15,
                                              coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1,
                                              f1e8=0, f240=0, calc_ret=0), None),
            ("hard_posinf_levelup_flag0_f1ec0", dict(amount=10, level=1, total=37, lp=0, max_lp=0, alc=15,
                                                     coin=300, cur=1, saved_diff=1, run=0, flag=0, f1ec=0,
                                                     f1e8=7, f240=0, calc_ret=34), {"modifiers": {"XPMultiplier": inf}}),
            ("hard_nan_levelup_flag0_f1ec1", dict(amount=10, level=1, total=37, lp=0, max_lp=0, alc=15,
                                                  coin=300, cur=1, saved_diff=1, run=0, flag=0, f1ec=1,
                                                  f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": float("nan")}}),
            ("hard_neginf_levelup_flag0_f1ec1", dict(amount=10, level=1, total=37, lp=0, max_lp=0, alc=15,
                                                     coin=300, cur=1, saved_diff=1, run=0, flag=0, f1ec=1,
                                                     f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": -inf}}),
            ("hard_lowbyte_0x101_mult1.5", dict(amount=10, level=1, total=39, lp=0, max_lp=0, alc=15,
                                                coin=300, cur=1, saved_diff=0x101, run=0, flag=0, f1ec=1,
                                                f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": 1.5}}),
            ("final_level_hard_mult1.5", dict(amount=10, level=1, total=39, lp=0, max_lp=0, alc=15,
                                              coin=300, cur=5, saved_diff=0, run=0, flag=0, f1ec=1,
                                              f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": 1.5}}),
            ("lvlup_f240_5_f1ec0_xp50_cache_change", dict(amount=50, level=1, total=0, lp=0, max_lp=0,
                                                          alc=15, coin=300, cur=1, saved_diff=0, run=0,
                                                          flag=0, f1ec=0, f1e8=7, f240=5, calc_ret=21), None),
            ("lvlup_f240_neg100_f1ec0_cache_to_0", dict(amount=50, level=1, total=0, lp=0, max_lp=0,
                                                        alc=15, coin=300, cur=1, saved_diff=0, run=0,
                                                        flag=0, f1ec=0, f1e8=7, f240=-100, calc_ret=0), None),
            ("overflow_sum_to_intmax_level20", dict(amount=20, level=1, total=2147483640, lp=0, max_lp=0,
                                                   alc=15, coin=300, cur=1, saved_diff=0, run=0,
                                                   flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("negative_total_low32_no_lower_clamp", dict(amount=1, level=1, total=-2147483648, lp=0, max_lp=0,
                                                         alc=15, coin=300, cur=1, saved_diff=0, run=0,
                                                         flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("negative_amount_clamped_early", dict(amount=-5, level=1, total=10, lp=0, max_lp=0,
                                                   alc=0, coin=300, cur=1, saved_diff=0, run=0,
                                                   flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("early_no_table_run8_flag0", dict(amount=10, level=1, total=10, lp=0, max_lp=0,
                                               alc=0, coin=300, cur=1, saved_diff=0, run=8,
                                               flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0,
                                               table=False), None),
        ]
        for label, kw, ov in scenarios:
            rule = None if ov is None else M.Rule(ov)
            table = kw.pop("table", True)
            exe_val, _ = self._run_emu_add(rows=self.rows if table else None, rule=rule,
                                           table=table, **kw)
            ps = self.make_ps(
                total_xp=kw["total"], level=kw["level"], coin=kw["coin"], lp=kw["lp"],
                max_lp=kw["max_lp"], alcohol_max=kw["alc"], difficulty=kw["saved_diff"],
                current_game_level=kw["cur"], run_alcohol_consumed=kw["run"],
                broadcast_flag=kw["flag"], flag_1ec=kw["f1ec"], cached_1e8=kw["f1e8"],
                f240=kw["f240"],
            )
            pres = M.add_battle_xp(ps, kw["amount"], self.rows if table else None, rule)
            pstate = {
                "total_xp": ps.total_xp, "level": ps.level, "lp": ps.lp, "max_lp": ps.max_lp,
                "alcohol_max": ps.alcohol_max, "trick_count": ps.trick_count,
                "hand_limit": ps.hand_limit, "soul_capacity": ps.soul_capacity,
                "soul_variety": ps.soul_variety,
                "run_alcohol_consumed": ps.run_alcohol_consumed,
                "broadcast_flag": ps.broadcast_flag,
                "cached_1e8": self.ps_cached(ps),
            }
            pev = self.norm_port_events(ps.events)
            port_val = {
                "state": pstate,
                "effective_xp": pres.get("effective_xp"),
                "broadcasts": [{"delegate": x["delegate"], "payload": x["payload"]} for x in pev],
                "param_diff_calls": 1 if pres.get("level_up_params") else 0,
            }
            exe_cmp = dict(exe_val)
            exe_cmp.pop("out_num", None)
            # calc_cached_calls is exe instrumentation only: the port model does
            # not expose call counts; cached_1e8 state + 0xa0 broadcast cover it.
            exe_cmp.pop("calc_cached_calls", None)
            self.add("add_battle_xp_order", label,
                     dict(kw, table=table, rule=_rule_desc(ov)),
                     exe_cmp, port_val)

    # ------------------------------------------------------------- run
    def run(self):
        self.probe_effective_ext()
        self.probe_calc_level_ext()
        self.probe_cumulative_ext()
        self.probe_preview_ext()
        self.probe_difficulty_ext()
        self.probe_apply_ext()
        self.probe_apply_realcalc_ext()
        self.probe_calc_cached_ext()
        self.probe_add_ext()
        summary = {"total": len(self.results), "match": 0, "mismatch": 0}
        by_group = {}
        for r in self.results:
            g = by_group.setdefault(r["group"], {"total": 0, "match": 0, "mismatch": 0})
            g["total"] += 1
            if r["status"] == MATCH:
                summary["match"] += 1
                g["match"] += 1
            else:
                summary["mismatch"] += 1
                g["mismatch"] += 1
        return {
            "schema": "dgps4.fix03.agent27.extended_differential.v1",
            "candidate_root": str(self.cand),
            "exe": {"sha256": self.pe.sha256, "size": self.pe.size, "image_base": hex(self.pe.image_base)},
            "port_fields_detected": {
                "flag_1ec": self.p_flag_1ec, "cached_1e8": self.p_cached_1e8, "f240": self.p_f240,
            },
            "summary": summary,
            "by_group": by_group,
            "results": self.results,
        }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=str(REPO))
    ap.add_argument("--harness", default=str(DEFAULT_HARNESS))
    ap.add_argument("--out", default=str(REPO / "work" / "fix03_agent27" / "ext_results.json"))
    args = ap.parse_args(argv)
    p = ExtProbe(Path(args.candidate), Path(args.harness))
    out = p.run()
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, indent=1, ensure_ascii=True), encoding="utf-8", newline="\n")
    print(json.dumps({"summary": out["summary"], "by_group": out["by_group"],
                      "port_fields_detected": out["port_fields_detected"]}, indent=1))
    for r in out["results"]:
        if r["status"] != MATCH:
            print(r["status"], r["group"], r["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
