import argparse, sys, json, struct, copy, math, time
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
_ap.add_argument('--out', default=str(HERE / 'targeted_mismatches.json'))
_args = _ap.parse_args()
cand = Path(_args.candidate).resolve() if _args.candidate else _find_repo_root(HERE)
emu_dir = (Path(_args.emu_dir).resolve() if _args.emu_dir
           else _find_emu_dir(HERE, cand))
e = fd.load_env(cand, emu_dir)
M = fd.M
s32 = fd.s32
INT_MIN = fd.INT_MIN
INT_MAX = fd.INT_MAX
B = [INT_MIN, INT_MIN+1, -1000000000, -1, 0, 1, 1000000000, INT_MAX-1, INT_MAX]
B7 = [INT_MIN, -1000000000, -1, 0, 1, 1000000000, INT_MAX]
mismatches = []
counts = {}

def chk(group, cid, inp, exe, port):
    counts[group] = counts.get(group, 0) + 1
    if exe != port:
        mismatches.append((group, cid, inp, exe, port))

# 1 cumulative pairs
for a in B:
    for b in B:
        rows = [
            dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=a, XPToThisLevelHard=b),
            dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=b, XPToThisLevelHard=a),
            dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=a, XPToThisLevelHard=b),
        ]
        for diff in (0, 1):
            e.set_rows(rows, base=fd.ROWS_ADDR)
            rule = M.Rule()
            st = fd.setup_state(e, rule, rows, st_spec=fd.default_state())
            out = fd.OUT; e.uc.mem_write(out, b'\x00'*0x20)
            e.call(0x144E0A7B0, (st, out, diff))
            ptr, cnt = e.r64(out), e.r32(out+8)
            exe = [e.ri32(ptr + 4*k) for k in range(cnt)] if ptr and cnt else []
            port = list(M.get_cumulative_xp_table(rows, diff, rule))
            chk('cumulative', f'cum_{a}_{b}_{diff}', {'a':a,'b':b,'diff':diff}, exe, port)

# 2 calc_level pairs
for a in B7:
    for b in B7:
        rows = [
            dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=a, XPToThisLevelHard=b),
            dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=b, XPToThisLevelHard=a),
        ]
        for diff in (0, 1):
            for xp in (INT_MIN, -1, 0, 1, INT_MAX):
                e.set_rows(rows, base=fd.ROWS_ADDR)
                rule = M.Rule()
                st = fd.setup_state(e, rule, rows, st_spec=fd.default_state())
                exe = s32(e.call(0x144E07FB0, (st, s32(xp), diff)))
                port = int(M.calc_level_for_xp(xp, diff, rows, rule))
                chk('calc_level', f'cl_{a}_{b}_{diff}_{xp}', {'a':a,'b':b,'diff':diff,'xp':xp}, exe, port)

# 3 preview field pairs
for field in ('LP','TrickCount','HandLimit','AlcoholMax'):
    for a in B7:
        for b in B7:
            rows = [
                dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=1, XPToThisLevelHard=1,
                     AlcoholMax=10, LP=0, TrickCount=0, HandLimit=0),
                dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=1000, XPToThisLevelHard=1000,
                     AlcoholMax=10, LP=0, TrickCount=0, HandLimit=0),
            ]
            rows[0][field] = a
            rows[1][field] = b
            e.set_rows(rows, base=fd.ROWS_ADDR)
            rule = M.Rule()
            st_spec = fd.default_state(total_xp=2000, level=1, coin=0)
            st = fd.setup_state(e, rule, rows, st_spec=st_spec)
            out = fd.OUT; e.uc.mem_write(out, b'\x00'*0x40)
            e.call(0x144E0ABB0, (st, out, 0))
            exe = list(struct.unpack('<12i', bytes(e.uc.mem_read(out, 48))))
            port = list(M.get_difficulty_preview(M.PlayerState(**st_spec), 0, rows, rule))
            chk('preview', f'pv_{field}_{a}_{b}', {'field':field,'a':a,'b':b}, exe, port)

# 4 excess
for a in B:
    for b in B:
        fam = {'alcohol': a, 'alcohol_max': b}
        st = fd.setup_state(e, M.Rule(), fd.REAL_ROWS, st_spec=fd.default_state(), fam=fam)
        exe = s32(e.call(0x144DAA4D0, (fd.FAM_DATA,)))
        port = int(M.get_excess_alcohol(fam))
        chk('excess', f'ex_{a}_{b}', fam, exe, port)

# 5 add_battle_xp LP combos
V5 = [INT_MIN, -1, 0, 1, INT_MAX]
for old_lp in V5:
    for old_max in V5:
        for new_max in V5:
            rows = [
                dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=10, XPToThisLevelHard=10,
                     AlcoholMax=10, LP=old_max, TrickCount=0, HandLimit=0),
                dict(fd.rand_row(__import__('random').Random(0)), XPToThisLevel=100, XPToThisLevelHard=100,
                     AlcoholMax=10, LP=new_max, TrickCount=0, HandLimit=0),
            ]
            e.set_rows(rows, base=fd.ROWS_ADDR)
            rule = M.Rule()
            st_spec = fd.default_state(level=1, total_xp=0, lp=old_lp, max_lp=old_max,
                                       alcohol_max=10, broadcast_flag=1, cached_alcohol_flag=1)
            st = fd.setup_state(e, rule, rows, st_spec=st_spec)
            out = fd.OUT; e.uc.mem_write(out, b'\x00'*0x20)
            fd.reset_logs(e)
            e.call(0x144E05570, (st, out, 2000))
            exe_state = fd.read_state(e, st)
            exe = {'state': exe_state, 'seq': fd.exe_codes(e)}
            ps = M.PlayerState(**st_spec)
            pres = M.add_battle_xp(ps, 2000, rows, rule)
            port = {'state': ps.as_dict(), 'seq': fd.port_event_codes(ps.events)}
            chk('add_xp_lp', f'xp_{old_lp}_{old_max}_{new_max}', {'old_lp':old_lp,'old_max':old_max,'new_max':new_max}, exe, port)

print('COUNTS', counts)
print('MISMATCHES', len(mismatches))
from collections import Counter
print('BY GROUP', Counter(m[0] for m in mismatches))
outp = Path(_args.out)
outp.parent.mkdir(parents=True, exist_ok=True)
outp.write_text(json.dumps(mismatches, default=str), encoding='utf-8')
print('CANDIDATE', cand)
print('EMU_DIR', emu_dir)
for grp in ('calc_level', 'preview', 'add_xp_lp'):
    n = 0
    for m in mismatches:
        if m[0] != grp:
            continue
        print('---', m[0], m[1], json.dumps(m[2]))
        print(' exe:', json.dumps(m[3])[:700])
        print(' port:', json.dumps(m[4])[:700])
        n += 1
        if n >= 6:
            break
