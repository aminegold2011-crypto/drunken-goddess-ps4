"""Independent Unicorn emulation wrappers for shipping-exe scoring functions (agent-57 P03-E)."""
import math, struct, sys
sys.path.insert(0, r"C:\dgps4-a57\work\par03_e")
from emu_lib import Emu, PE, f32_bits, f64_bits, bits_f64, s32, s64

VA_APPLY_COIN_GAINED = 0x144DEB5F0
VA_GET_EXCESS_ALCOHOL = 0x144DAA4D0
VA_GET_EFFECTIVE_TOTAL_XP = 0x144E07F00
VA_GET_DIFFICULTY = 0x144E0AAD0
VA_RANK_ALCOHOL_FROM_THRESHOLD = 0x144DF1890
VA_BUILD_RANK_THRESHOLDS = 0x144DCFC10
VA_IS_FAM_OVERKILL = 0x144DF26B0
VA_CALC_VICTORY_COIN_REWARD = 0x144DED2B0
VA_RESOLVE_LEVEL_ASSET = 0x144DF17E0   # getter stub in CalcVictoryCoinReward
VA_GET_GAME_LEVEL_DATA = 0x144E0A880    # getter stub
VA_CALC_DRINK_DECK_BONUS = 0x144DECDE0
VA_GET_MAX_PLAYER_LEVEL = 0x144E0B670
VA_CALC_LEVEL_FOR_XP = 0x144E07FB0
VA_GET_CUMULATIVE_XP_TABLE = 0x144E0A7B0
VA_GET_LEVEL_ROW = 0x144E0B130
VA_GET_ROW_COUNT = 0x1427E04A0        # DataTable row-count helper (stubbed)
VA_GET_ROW_BY_KEY = 0x1427DA5D0       # DataTable FindRow (stubbed for CalcLevelForXP)
VA_INDEX_TO_KEY = 0x141162180         # key/index helper (stubbed)
VA_MAKE_NAME = 0x141304720            # FName helper (stubbed)
VA_ROW_KEY_BASE = 0x144D0A010         # row key helper (stubbed)
VA_RELEASE = 0x1411C4430              # ref release (no-op stub)
VA_TA_GROW = 0x14113F360              # TArray grow (stubbed)


def _finite_import(em, uc):
    from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_RAX
    raw = uc.reg_read(UC_X86_REG_XMM0)
    d = bits_f64(raw & 0xFFFFFFFFFFFFFFFF)
    uc.reg_write(UC_X86_REG_RAX, 1 if math.isfinite(d) else 0)


class ScoringEmu:
    def __init__(self):
        self.pe = PE()
        self.em = Emu(self.pe)
        self.em.set_import("api-ms-win-crt-math", "_finite", _finite_import)

        # ---- minimal C runtime memory primitives for UE container helpers ----
        from unicorn.x86_const import (UC_X86_REG_RCX as _RCX, UC_X86_REG_RDX as _RDX,
                                       UC_X86_REG_R8 as _R8, UC_X86_REG_RAX as _RAX)
        self._crt_base = self.em.SCRATCH + 0x60000
        self._crt_cur = self._crt_base
        self._crt_sizes = {}

        def _memmove(em, uc):
            dst = uc.reg_read(_RCX); src = uc.reg_read(_RDX); n = uc.reg_read(_R8)
            if n:
                uc.mem_write(dst, bytes(uc.mem_read(src, n)))
            uc.reg_write(_RAX, dst)

        def _memset(em, uc):
            dst = uc.reg_read(_RCX); val = uc.reg_read(_RDX) & 0xFF; n = uc.reg_read(_R8)
            if n:
                uc.mem_write(dst, bytes([val]) * n)
            uc.reg_write(_RAX, dst)

        def _memcmp(em, uc):
            a = bytes(uc.mem_read(uc.reg_read(_RCX), uc.reg_read(_R8)))
            b = bytes(uc.mem_read(uc.reg_read(_RDX), uc.reg_read(_R8)))
            uc.reg_write(_RAX, 0 if a == b else (1 if a > b else 0xFFFFFFFFFFFFFFFF))

        def _crt_alloc(em, uc, n, zero):
            n = max(int(n), 16)
            cur = (self._crt_cur + 15) & ~15
            if cur + n > em.SCRATCH + em.SCRATCH_SIZE:
                raise RuntimeError("crt heap exhausted")
            self._crt_cur = cur + n
            self._crt_sizes[cur] = n
            if zero:
                uc.mem_write(cur, b"\0" * n)
            return cur

        def _malloc(em, uc):
            uc.reg_write(_RAX, _crt_alloc(em, uc, uc.reg_read(_RCX), False))

        def _calloc(em, uc):
            n = uc.reg_read(_RCX) * uc.reg_read(_RDX)
            uc.reg_write(_RAX, _crt_alloc(em, uc, n, True))

        def _realloc(em, uc):
            old = uc.reg_read(_RCX); n = uc.reg_read(_RDX)
            new = _crt_alloc(em, uc, n, False)
            if old and old in self._crt_sizes:
                k = min(self._crt_sizes[old], int(n))
                uc.mem_write(new, bytes(uc.mem_read(old, k)))
            uc.reg_write(_RAX, new)

        def _free(em, uc):
            pass

        for dll_sub, name, fn in [
            ("VCRUNTIME140", "memmove", _memmove), ("VCRUNTIME140", "memcpy", _memmove),
            ("VCRUNTIME140", "memset", _memset), ("VCRUNTIME140", "memcmp", _memcmp),
            ("crt-heap", "malloc", _malloc), ("crt-heap", "calloc", _calloc),
            ("crt-heap", "realloc", _realloc), ("crt-heap", "free", _free),
        ]:
            try:
                self.em.set_import(dll_sub, name, fn)
            except KeyError:
                pass
        self.level_asset_ptr = 0
        self.level_data_ptr = 0

        def stub_level_asset(em, uc):
            from unicorn.x86_const import UC_X86_REG_RAX
            uc.reg_write(UC_X86_REG_RAX, self.level_asset_ptr)

        def stub_level_data(em, uc):
            from unicorn.x86_const import UC_X86_REG_RAX
            uc.reg_write(UC_X86_REG_RAX, self.level_data_ptr)

        self.em.stub_function(VA_RESOLVE_LEVEL_ASSET, stub_level_asset)
        self.em.stub_function(VA_GET_GAME_LEVEL_DATA, stub_level_data)

        # ---- level-table stubs (data access only; scoring logic stays real) ----
        from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                       UC_X86_REG_R8, UC_X86_REG_R8D)
        self.dt_count = 20
        self.rows = []
        self._lookup_level = 1
        self._fname_buf = self.em.SCRATCH + 0x26000
        self._cum_buf = self.em.SCRATCH + 0x27000
        rows_base = self.em.SCRATCH + 0x30000  # room for 256 rows * 0x20

        def stub_row_count(em, uc):
            # rcx=DataTable, rdx=out ptr; returns ptr with [rax+8]=row count
            obj = em.SCRATCH + 0x24000
            em.write_i32(obj + 8, self.dt_count)
            uc.reg_write(UC_X86_REG_RAX, obj)
            out = uc.reg_read(UC_X86_REG_RDX)
            uc.mem_write(out, struct.pack("<Q", 0))

        def stub_index_to_key(em, uc):
            self._lookup_level = uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF
            out = uc.reg_read(UC_X86_REG_RCX)
            uc.mem_write(out, struct.pack("<Q", self._lookup_level))

        def stub_make_name(em, uc):
            uc.reg_write(UC_X86_REG_RAX, self._fname_buf)

        def stub_row_key_base(em, uc):
            uc.reg_write(UC_X86_REG_RAX, 0)

        def stub_find_row(em, uc):
            lvl = self._lookup_level
            rowptr = self._row_ptr(lvl)
            uc.reg_write(UC_X86_REG_RAX, rowptr)

        def stub_release(em, uc):
            pass

        def stub_get_level_row(em, uc):
            lvl = uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF
            if lvl & 0x80000000:
                lvl -= 0x100000000
            uc.reg_write(UC_X86_REG_RAX, self._row_ptr(lvl))

        def stub_ta_grow(em, uc):
            # rcx=flags, rdx=TArray*, r8=&cap
            ta = uc.reg_read(UC_X86_REG_RDX)
            em.uc.mem_write(ta, struct.pack("<Q", self._cum_buf))
            em.uc.mem_write(ta + 0xc, struct.pack("<I", 64))
            uc.reg_write(UC_X86_REG_RAX, 0)

        # ---- native allocator stubs (minimal bump allocator) ----
        # 0x1411cfb60 = FMemory::QuantizeSize wrapper (returns size when GMalloc
        # is null); 0x1411d0190 = FMemory::Realloc wrapper (rcx=old ptr,
        # rdx=size, r8=align).  Stubbing only these low-level allocators lets
        # the real UE TMap helpers inside CalcDrinkDeckBonus execute natively.
        self._alloc_base = self.em.SCRATCH + 0x50000
        self._alloc_cur = self._alloc_base
        self._alloc_log = []

        def stub_quantize(em, uc):
            size = uc.reg_read(UC_X86_REG_RCX)
            uc.reg_write(UC_X86_REG_RAX, size)

        def stub_realloc(em, uc):
            old = uc.reg_read(UC_X86_REG_RCX)
            size = uc.reg_read(UC_X86_REG_RDX)
            align = uc.reg_read(UC_X86_REG_R8) or 16
            self._alloc_log.append((old, size, align))
            sz = max(int(size), 16)
            al = max(int(align), 16)
            cur = (self._alloc_cur + al - 1) & ~(al - 1)
            if cur + sz > em.SCRATCH + em.SCRATCH_SIZE:
                raise RuntimeError("scratch allocator exhausted")
            self._alloc_cur = cur + sz
            em.uc.mem_write(cur, b"\0" * sz)
            if old:
                try:
                    data = bytes(em.uc.mem_read(old, min(int(size), 0x400)))
                    em.uc.mem_write(cur, data[:sz])
                except Exception:
                    pass
            uc.reg_write(UC_X86_REG_RAX, cur)

        self.em.stub_function(0x1411CFB60, stub_quantize)
        self.em.stub_function(0x1411D0190, stub_realloc)

        self._rows_base = rows_base
        self.em.stub_function(VA_GET_ROW_COUNT, stub_row_count)
        self.em.stub_function(VA_INDEX_TO_KEY, stub_index_to_key)
        self.em.stub_function(VA_MAKE_NAME, stub_make_name)
        self.em.stub_function(VA_ROW_KEY_BASE, stub_row_key_base)
        self.em.stub_function(VA_GET_ROW_BY_KEY, stub_find_row)
        self.em.stub_function(VA_RELEASE, stub_release)
        self.em.stub_function(VA_GET_LEVEL_ROW, stub_get_level_row)
        self.em.stub_function(VA_TA_GROW, stub_ta_grow)

    def _row_ptr(self, level):
        rows = self.rows
        if rows is None or level < 1 or level > len(rows):
            return 0
        row = rows[level - 1]
        if row is None:
            return 0
        ptr = self._rows_base + (level - 1) * 0x20
        uc = self.em.uc
        uc.mem_write(ptr, b"\0" * 0x20)
        self.em.write_i32(ptr + 8, int(row.get("XPToThisLevel", 0)))
        self.em.write_i32(ptr + 0xc, int(row.get("XPToThisLevelHard", -1)))
        return ptr

    def calc_drink_deck_bonus(self, components, mult_a=1.0, mult_b=1.0):
        em = self.em
        self._alloc_cur = self._alloc_base
        self._alloc_log = []
        base = em.SCRATCH + 0x1C000
        em.uc.mem_write(base, b"\0" * 0x2000)
        this = base
        comps = []
        for i, comp in enumerate(components):
            if comp is None:
                comps.append(0)
                continue
            obj = base + 0x400 + i * 0x20
            em.uc.mem_write(obj + 0x48, bytes([int(comp.get("is_special", 0)) & 0xFF]))
            em.write_i32(obj + 0x4c, int(comp.get("alcohol", 0)))
            comps.append(obj)
        arr = base + 0x200
        if comps:
            em.uc.mem_write(arr, b"".join(struct.pack("<Q", p) for p in comps))
        em.write_u64(this + 0xc8, arr if comps else 0)
        em.write_i32(this + 0xd0, len(comps))
        em.write_f32(this + 0x398, mult_a)
        em.write_f32(this + 0x3a0, mult_b)
        o_sum = base + 0x800
        o_sp = base + 0x804
        o_same = base + 0x808
        o_bonus = base + 0x80c
        for p in (o_sum, o_sp, o_same, o_bonus):
            em.write_i32(p, 0)
        em.call(VA_CALC_DRINK_DECK_BONUS, rcx=this, rdx=o_sum, r8=o_sp, r9=o_same,
                stack=[o_bonus])
        if em.errors:
            raise RuntimeError(em.errors)
        return {
            "sum_alcohol": em.read_i32(o_sum),
            "special_count": em.read_i32(o_sp),
            "same_alcohol_count": em.read_i32(o_same),
            "bonus": em.read_i32(o_bonus),
        }

    def get_max_player_level(self, rows, rule_override=None, rule_present=True):
        em = self.em
        self.rows = rows
        self.dt_count = 20 if rows is None else len(rows)
        base = em.SCRATCH + 0x1E000
        em.uc.mem_write(base, b"\0" * 0x1000)
        state = base
        rule = base + 0x100
        if rows is not None:
            em.write_u64(state + 0x2d8, em.SCRATCH + 0x24000)
        else:
            em.write_u64(state + 0x2d8, 0)
        if rule_present:
            em.write_u64(state + 0x2d0, rule)
            # rule_override: None => model default rule (override 0)
            em.write_i32(rule + 0x180, 0 if rule_override is None else int(rule_override))
        else:
            em.write_u64(state + 0x2d0, 0)
        ret = em.call(VA_GET_MAX_PLAYER_LEVEL, rcx=state)
        if em.errors:
            raise RuntimeError(em.errors)
        return s32(ret)

    def calc_level_for_xp(self, xp, difficulty, rows, rule_override=None, rule_present=True):
        em = self.em
        self.rows = rows
        self.dt_count = 20 if rows is None else len(rows)
        base = em.SCRATCH + 0x1F000
        em.uc.mem_write(base, b"\0" * 0x1000)
        state = base
        rule = base + 0x100
        if rows is not None:
            em.write_u64(state + 0x2d8, em.SCRATCH + 0x24000)
        else:
            em.write_u64(state + 0x2d8, 0)
        if rule_present:
            em.write_u64(state + 0x2d0, rule)
            em.write_i32(rule + 0x180, 0 if rule_override is None else int(rule_override))
        else:
            em.write_u64(state + 0x2d0, 0)
        ret = em.call(VA_CALC_LEVEL_FOR_XP, rcx=state, rdx=xp & 0xFFFFFFFF, r8=difficulty & 0xFF)
        if em.errors:
            raise RuntimeError(em.errors)
        return s32(ret)

    def get_cumulative_xp_table(self, rows, difficulty, rule_override=None, rule_present=True):
        em = self.em
        self.rows = rows
        self.dt_count = 20 if rows is None else len(rows)
        base = em.SCRATCH + 0x20000
        em.uc.mem_write(base, b"\0" * 0x1000)
        em.uc.mem_write(self._cum_buf, b"\0" * 0x400)
        state = base
        out = base + 0x100
        rule = base + 0x140
        if rows is not None:
            em.write_u64(state + 0x2d8, em.SCRATCH + 0x24000)
        else:
            em.write_u64(state + 0x2d8, 0)
        if rule_present:
            em.write_u64(state + 0x2d0, rule)
            em.write_i32(rule + 0x180, 0 if rule_override is None else int(rule_override))
        else:
            em.write_u64(state + 0x2d0, 0)
        em.call(VA_GET_CUMULATIVE_XP_TABLE, rcx=state, rdx=out, r8=difficulty & 0xFF)
        if em.errors:
            raise RuntimeError(em.errors)
        cnt = em.read_i32(out + 8)
        ptr = struct.unpack("<Q", bytes(em.uc.mem_read(out, 8)))[0]
        if cnt > 64:
            raise RuntimeError(f"unexpected count {cnt}")
        vals = list(struct.unpack("<%di" % cnt, bytes(em.uc.mem_read(ptr, 4 * cnt)))) if cnt else []
        return vals

    # ---------------- pure / scalar functions ----------------
    def apply_coin_gained_multiplier(self, reward, mult_a, mult_b):
        em = self.em
        this = em.SCRATCH + 0x10000
        em.write_f32(this + 0x398, mult_a)
        em.write_f32(this + 0x3a0, mult_b)
        ret = em.call(VA_APPLY_COIN_GAINED, rcx=this, rdx=reward & 0xFFFFFFFF)
        if em.errors:
            raise RuntimeError(em.errors)
        return s32(ret)

    def get_excess_alcohol(self, alcohol, alcohol_max):
        em = self.em
        fam = em.SCRATCH + 0x11000
        em.write_i32(fam + 0x124, alcohol)
        em.write_i32(fam + 0x12c, alcohol_max)
        ret = em.call(VA_GET_EXCESS_ALCOHOL, rcx=fam)
        if em.errors:
            raise RuntimeError(em.errors)
        return s32(ret)

    def effective_total_xp(self, total_xp, difficulty, rule_present=True, xp_mult=1.0):
        em = self.em
        state = em.SCRATCH + 0x12000
        rule = em.SCRATCH + 0x13000
        em.write_i32(state + 0x250, total_xp)
        em.write_u64(state + 0x2d0, rule if rule_present else 0)
        if rule_present:
            em.write_f32(rule + 0x84, xp_mult)
        ret = em.call(VA_GET_EFFECTIVE_TOTAL_XP, rcx=state, rdx=difficulty & 0xFF)
        if em.errors:
            raise RuntimeError(em.errors)
        return s32(ret)

    def get_difficulty(self, difficulty_byte, current_game_level, game_level_count,
                       rule_present=True):
        em = self.em
        state = em.SCRATCH + 0x14000
        rule = em.SCRATCH + 0x15000
        em.uc.mem_write(state, b"\0" * 0x300)
        em.uc.mem_write(state + 0x254, bytes([difficulty_byte & 0xFF]))
        em.write_i32(state + 0x19c, current_game_level)
        em.write_u64(state + 0x2d0, rule if rule_present else 0)
        if rule_present:
            em.write_i32(rule + 0x120, game_level_count)
        ret = em.call(VA_GET_DIFFICULTY, rcx=state)
        if em.errors:
            raise RuntimeError(em.errors)
        return ret & 0xFF

    def rank_alcohol_from_threshold(self, thr, scale, base, adj):
        em = self.em
        ret = em.call(VA_RANK_ALCOHOL_FROM_THRESHOLD, rcx=thr & 0xFFFFFFFF,
                      r8=base & 0xFFFFFFFF, r9=adj & 0xFFFFFFFF,
                      xmm1=f32_bits(scale))
        if em.errors:
            raise RuntimeError(em.errors)
        return s32(ret)

    def build_rank_thresholds(self, item, max_alcohol):
        """item: dict(required_alcohol, percent(bool), arr(list[int]), mode(0/1))"""
        em = self.em
        em.uc.mem_write(em.SCRATCH + 0x15000, b"\0" * 0x400)
        item_va = em.SCRATCH + 0x15000
        arr_va = em.SCRATCH + 0x16000
        out_va = em.SCRATCH + 0x17000
        em.write_i32(item_va + 0x84, int(item.get("required_alcohol", 0)))
        em.uc.mem_write(item_va + 0x88, bytes([1 if item.get("percent", False) else 0]))
        arr = list(item.get("arr", []))
        if arr:
            em.uc.mem_write(arr_va, struct.pack("<%di" % len(arr), *[int(x) for x in arr]))
        em.write_u64(item_va + 0x90, arr_va if arr else 0)
        em.write_i32(item_va + 0x98, len(arr))
        em.uc.mem_write(item_va + 0xa0, bytes([int(item.get("mode", 0)) & 0xFF]))
        em.uc.mem_write(out_va, b"\0" * 16)
        em.call(VA_BUILD_RANK_THRESHOLDS, rcx=item_va, rdx=out_va,
                r8=max_alcohol & 0xFFFFFFFF)
        if em.errors:
            raise RuntimeError(em.errors)
        return [em.read_i32(out_va + 4 * i) for i in range(4)]

    def is_fam_overkill(self, fam, player_status, margin, rule_present=True):
        em = self.em
        base = em.SCRATCH + 0x18000
        em.uc.mem_write(base, b"\0" * 0x1000)
        this = base
        rule = base + 0x100
        if rule_present:
            em.write_u64(this + 0x2d0, rule)
            em.write_i32(rule + 0xec, margin)
        comp_fam = base + 0x200
        fam_obj = base + 0x300
        if fam is not None:
            em.write_u64(this + 0xb8, comp_fam)
            em.write_u64(comp_fam + 0x340, fam_obj)
            em.write_i32(fam_obj + 0x124, fam["alcohol"])
            em.write_i32(fam_obj + 0x12c, fam["alcohol_max"])
        comp_pl = base + 0x400
        st = base + 0x500
        if player_status is not None:
            em.write_u64(this + 0xb0, comp_pl)
            em.write_u64(comp_pl + 0x340, st)
            em.uc.mem_write(st + 0x120, bytes([int(player_status["byte_0x120"]) & 0xFF]))
        ret = em.call(VA_IS_FAM_OVERKILL, rcx=this)
        if em.errors:
            raise RuntimeError(em.errors)
        return (ret & 0xFF) != 0

    def calc_victory_coin_reward(self, fam, player, level_multiplier, rule, mult_a=1.0,
                                 mult_b=1.0, player_status=None,
                                 level_asset_exists=True):
        """level_multiplier=None -> level asset null (fallback 2).
        level_asset_exists=False -> asset resolution returns null.
        player_status: None means status chain absent (only matters for overkill)."""
        em = self.em
        base = em.SCRATCH + 0x19000
        em.uc.mem_write(base, b"\0" * 0x1800)
        this = base
        rule_va = base + 0x200
        fam_comp = base + 0x300
        fam_obj = base + 0x400
        pl_comp = base + 0x500
        pl_obj = base + 0x600
        fake_asset = base + 0x700
        em.write_f32(this + 0x398, mult_a)
        em.write_f32(this + 0x3a0, mult_b)
        em.write_u64(this + 0xb8, fam_comp)
        em.write_u64(fam_comp + 0x340, fam_obj)
        if fam is not None:
            em.write_i32(fam_obj + 0x124, fam["alcohol"])
            em.write_i32(fam_obj + 0x12c, fam.get("alcohol_max", 0))
        # In the shipping object model, this+0xb0 is a single component pointer
        # that exposes both player alcohol (+0x340->+0x124) and the overkill
        # status byte (+0x340->+0x120).  The chain is present iff player or
        # player_status was supplied by the caller.
        if player is not None or player_status is not None:
            em.write_u64(this + 0xb0, pl_comp)
            em.write_u64(pl_comp + 0x340, pl_obj)
            if player is not None:
                em.write_i32(pl_obj + 0x124, player["alcohol"])
            if player_status is not None:
                em.uc.mem_write(pl_obj + 0x120,
                                bytes([int(player_status["byte_0x120"]) & 0xFF]))
        else:
            em.write_u64(this + 0xb0, 0)
        if rule is not None:
            em.write_u64(this + 0x2d0, rule_va)
            em.write_i32(rule_va + 0xec, rule["margin"])
            em.write_i32(rule_va + 0xf0, rule["per"])
        else:
            em.write_u64(this + 0x2d0, 0)
        if not level_asset_exists:
            self.level_asset_ptr = 0
            self.level_data_ptr = 0
        elif level_multiplier is None:
            self.level_asset_ptr = fake_asset
            self.level_data_ptr = 0  # GetGameLevelData fails -> fallback 2
        else:
            self.level_asset_ptr = fake_asset
            self.level_data_ptr = fake_asset
            em.write_i32(fake_asset + 0x54, level_multiplier)
        ret = em.call(VA_CALC_VICTORY_COIN_REWARD, rcx=this)
        if em.errors:
            raise RuntimeError(em.errors)
        return ret


if __name__ == "__main__":
    se = ScoringEmu()
    print("apply", se.apply_coin_gained_multiplier(60, 1.1, 1.1))
    print("excess", se.get_excess_alcohol(50, 30))
    print("effxp", se.effective_total_xp(37, 0))
    print("difficulty", se.get_difficulty(0, 5, 5))
    print("rankreq", se.rank_alcohol_from_threshold(13, 1.0, 0, 0))
    print("thresholds", se.build_rank_thresholds({"required_alcohol": 0, "percent": False,
          "arr": [1, 13, 25, 37], "mode": 0}, 20))
    print("overkill", se.is_fam_overkill({"alcohol": 60, "alcohol_max": 40},
          {"byte_0x120": 0}, 10))
    print("victory", se.calc_victory_coin_reward({"alcohol": 20, "alcohol_max": 50},
          {"alcohol": 10}, None, {"margin": 10, "per": 5}))
