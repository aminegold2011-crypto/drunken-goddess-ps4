"""Exe-vs-model check for the exact int32-wrap fixtures used in regression tests."""
import argparse, sys, json, struct
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fuzz_exe_diff as fd


def _find_repo_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / 'tools' / 'gameplay' / 'p07_scoring_model.py').exists():
            return p
    return start


def _find_emu_dir(start: Path, cand: Path) -> Path:
    for p in (start, start.parent, cand / 'reports' / 'evidence' / 'fix03'):
        if (p / 'par03_emu43.py').exists():
            return p
    return start


_ap = argparse.ArgumentParser()
_ap.add_argument('--candidate', default='')
_ap.add_argument('--emu-dir', default='')
_args = _ap.parse_args()
cand = Path(_args.candidate).resolve() if _args.candidate else _find_repo_root(HERE)
emu_dir = (Path(_args.emu_dir).resolve() if _args.emu_dir
           else _find_emu_dir(HERE, cand))
e = fd.load_env(cand, emu_dir)
M = fd.M
s32 = fd.s32
IMAX = fd.INT_MAX
IMIN = fd.INT_MIN
out = {}

def mkrow(**kw):
    r = fd.rand_row(__import__('random').Random(1))
    r.update(kw)
    return r

def call_cumulative(rows, diff, rule_ov={}):
    rule = fd.make_rule(rule_ov)
    e.set_rows(rows, base=fd.ROWS_ADDR)
    st = fd.setup_state(e, rule, rows, st_spec=fd.default_state())
    o = fd.OUT; e.uc.mem_write(o, b'\x00'*0x20)
    fd.reset_logs(e)
    e.call(0x144E0A7B0, (st, o, diff & 0xFFFFFFFF))
    ptr, cnt = e.r64(o), e.r32(o+8)
    exe = [e.ri32(ptr+4*k) for k in range(cnt)] if ptr and cnt else []
    port = list(M.get_cumulative_xp_table(rows, diff, rule))
    return exe, port

def call_level(rows, xp, diff):
    rule = fd.make_rule({})
    e.set_rows(rows, base=fd.ROWS_ADDR)
    st = fd.setup_state(e, rule, rows, st_spec=fd.default_state())
    fd.reset_logs(e)
    exe = s32(e.call(0x144E07FB0, (st, s32(xp), diff & 0xFFFFFFFF)))
    port = int(M.calc_level_for_xp(xp, diff, rows, rule))
    return exe, port

def call_preview(rows, total_xp=2000):
    rule = fd.make_rule({})
    e.set_rows(rows, base=fd.ROWS_ADDR)
    st_spec = fd.default_state(total_xp=total_xp, level=1, coin=0, broadcast_flag=1, cached_alcohol_flag=1)
    st = fd.setup_state(e, rule, rows, st_spec=st_spec)
    o = fd.OUT; e.uc.mem_write(o, b'\x00'*0x40)
    fd.reset_logs(e)
    e.call(0x144E0ABB0, (st, o, 0))
    exe = list(struct.unpack('<12i', bytes(e.uc.mem_read(o, 48))))
    port = list(M.get_difficulty_preview(M.PlayerState(**st_spec), 0, rows, rule))
    return exe, port

def call_add_xp(rows, old_lp, old_max, amount=2000):
    rule = fd.make_rule({})
    e.set_rows(rows, base=fd.ROWS_ADDR)
    st_spec = fd.default_state(total_xp=0, level=1, lp=old_lp, max_lp=old_max,
                               alcohol_max=0, broadcast_flag=1, cached_alcohol_flag=1)
    st = fd.setup_state(e, rule, rows, st_spec=st_spec)
    o = fd.OUT; e.uc.mem_write(o, b'\x00'*0x20)
    fd.reset_logs(e)
    e.call(0x144E05570, (st, o, s32(amount)))
    exe_state = fd.read_state(e, st)
    exe_seq = fd.exe_codes(e)
    ps = M.PlayerState(**st_spec)
    pres = M.add_battle_xp(ps, amount, rows, rule)
    port_state = ps.as_dict()
    port_seq = fd.port_event_codes(ps.events)
    return {'lp': exe_state['lp'], 'max_lp': exe_state['max_lp'],
            'total_xp': exe_state['total_xp'], 'seq': exe_seq}, \
           {'lp': port_state['lp'], 'max_lp': port_state['max_lp'],
            'total_xp': port_state['total_xp'], 'seq': port_seq}

# 1 cumulative wrap fixture (3 rows)
rows_cum = [mkrow(XPToThisLevel=1933, XPToThisLevelHard=1933),
            mkrow(XPToThisLevel=IMAX, XPToThisLevelHard=IMAX),
            mkrow(XPToThisLevel=32, XPToThisLevelHard=32)]
out['cumulative_wrap'] = call_cumulative(rows_cum, 0)

# 2 calc_level fixtures
rows_cl1 = [mkrow(XPToThisLevel=IMIN, XPToThisLevelHard=IMIN),
            mkrow(XPToThisLevel=-1, XPToThisLevelHard=-1)]
out['calc_level_neg_wrap'] = call_level(rows_cl1, -1, 0)
rows_cl2 = [mkrow(XPToThisLevel=IMAX, XPToThisLevelHard=IMAX),
            mkrow(XPToThisLevel=1, XPToThisLevelHard=1)]
out['calc_level_pos_wrap'] = call_level(rows_cl2, IMAX, 0)

# 3 preview fixtures
def pvrows(**kw):
    r0 = mkrow(XPToThisLevel=1, XPToThisLevelHard=1, AlcoholMax=10, LP=0, TrickCount=0, HandLimit=0)
    r1 = mkrow(XPToThisLevel=1000, XPToThisLevelHard=1000, AlcoholMax=10, LP=0, TrickCount=0, HandLimit=0)
    r0.update(kw.get('r0', {})); r1.update(kw.get('r1', {}))
    return [r0, r1]
out['preview_lp_neg'] = call_preview(pvrows(r0={'LP': IMIN}, r1={'LP': 0}))
out['preview_lp_pos'] = call_preview(pvrows(r0={'LP': 1}, r1={'LP': IMIN}))
out['preview_trick_neg'] = call_preview(pvrows(r0={'TrickCount': IMIN}, r1={'TrickCount': 0}))
out['preview_trick_pos'] = call_preview(pvrows(r0={'TrickCount': 1}, r1={'TrickCount': IMIN}))

# 4 add_battle_xp LP fixtures
rows_xp1 = [mkrow(XPToThisLevel=1, XPToThisLevelHard=1, AlcoholMax=10, LP=0, TrickCount=0, HandLimit=0),
            mkrow(XPToThisLevel=1000, XPToThisLevelHard=1000, AlcoholMax=10, LP=1, TrickCount=0, HandLimit=0)]
out['add_xp_lp_neg_gain'] = call_add_xp(rows_xp1, 0, IMIN)
out['add_xp_lp_pos_wrap'] = call_add_xp(rows_xp1, IMAX, 0)
rows_xp2 = [mkrow(XPToThisLevel=1, XPToThisLevelHard=1, AlcoholMax=10, LP=IMIN, TrickCount=0, HandLimit=0),
            mkrow(XPToThisLevel=1000, XPToThisLevelHard=1000, AlcoholMax=10, LP=1, TrickCount=0, HandLimit=0)]
out['add_xp_lp_oldmax_neg'] = call_add_xp(rows_xp2, 0, IMIN)

for k, v in out.items():
    print(k, json.dumps(v, default=str))
bad = [k for k, v in out.items() if len(v) == 2 and v[0] != v[1]]
print('MISMATCH_FIXTURES', bad)
