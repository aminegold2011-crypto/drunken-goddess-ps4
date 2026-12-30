#!/usr/bin/env python3
"""p41 agent-48: profile-persistence layout, save/search state write+read path,
U05 rabbit memo natives, U03 asset-side mappings and CS_EVENT_060 dead-branch
byte facts for the Drunken Goddess Reflux shipping exe (UE 5.8 Win64).

Deterministic, self-contained PE decoder + pure-Python model vectors (no
pefile/capstone/Unicorn dependency). Only derived facts are written; no game
bytes beyond short instruction prefixes/anchors are stored.

Usage:
  python tools/rev/p41_agent48_save_layout.py --write
  python tools/rev/p41_agent48_save_layout.py --check
"""
import argparse
import copy
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
OUT_JSON = ROOT / "analysis" / "rev" / "p41_agent48_save_layout.json"
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

MEMO_KEY = "Memo000"
MEMO_ALIAS = "RabbitMemo"


# --------------------------------------------------------------------------
# Minimal PE reader
# --------------------------------------------------------------------------
class PE:
    def __init__(self, path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.size = len(self.data)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        d = self.data
        if d[:2] != b"MZ":
            raise ValueError("not MZ")
        e_lfanew = struct.unpack_from("<I", d, 0x3C)[0]
        if d[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not PE")
        coff = e_lfanew + 4
        nsec = struct.unpack_from("<H", d, coff + 2)[0]
        opt_size = struct.unpack_from("<H", d, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", d, opt)[0]
        if magic != 0x20B:
            raise ValueError("expected PE32+")
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.sections = []
        sec = opt + opt_size
        for i in range(nsec):
            off = sec + i * 40
            name = d[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, va, rsize, raw = struct.unpack_from("<IIII", d, off + 8)
            self.sections.append({
                "name": name, "vsize": vsize, "va": va,
                "rsize": rsize, "raw": raw,
            })

    def va2off(self, va):
        rva = va - self.image_base
        for s in self.sections:
            span = max(s["vsize"], s["rsize"])
            if s["va"] <= rva < s["va"] + span:
                delta = rva - s["va"]
                if delta >= s["rsize"]:
                    raise ValueError(f"VA {va:#x} unbacked in {s['name']}")
                return s["raw"] + delta
        raise ValueError(f"VA {va:#x} not mapped")

    def read(self, va, n):
        off = self.va2off(va)
        return self.data[off:off + n]

    def u16(self, va):
        return struct.unpack_from("<H", self.read(va, 2), 0)[0]

    def u32(self, va):
        return struct.unpack_from("<I", self.read(va, 4), 0)[0]

    def i32(self, va):
        return struct.unpack_from("<i", self.read(va, 4), 0)[0]

    def u64(self, va):
        return struct.unpack_from("<Q", self.read(va, 8), 0)[0]

    def cstr(self, va):
        off = self.va2off(va)
        end = self.data.index(b"\0", off)
        return self.data[off:end].decode("utf-8", "replace")

    def utf16z(self, va, limit=64):
        raw = self.read(va, limit * 2)
        out = []
        for i in range(0, len(raw) - 1, 2):
            ch = raw[i] | (raw[i + 1] << 8)
            if ch == 0:
                break
            out.append(chr(ch))
        return "".join(out)

    def pdata_extent(self, va):
        """Return end VA for a function whose .pdata RUNTIME_FUNCTION chunk
        chain starts exactly at va, else None."""
        pdata = next((s for s in self.sections if s["name"] == ".pdata"), None)
        if pdata is None:
            return None
        raw = self.data[pdata["raw"]:pdata["raw"] + pdata["rsize"]]
        chunks = []
        for i in range(0, len(raw) - 11, 12):
            b, e, _u = struct.unpack_from("<III", raw, i)
            if b or e:
                chunks.append((self.image_base + b, self.image_base + e))
        chunks.sort()
        starts = {a: b for a, b in chunks}
        if va not in starts:
            return None
        end = starts[va]
        while end in starts and starts[end] > end:
            end = starts[end]
        return end


# --------------------------------------------------------------------------
# Descriptor decoding
# --------------------------------------------------------------------------
def decode_bool_setter_offset(pe, setter_va):
    """Bool descriptor +0x38 points at a setter thunk: c6 81 disp32 01 c3 /
    c6 41 disp8 01 c3 / c6 01 01 c3 (or an e9 jmp to one)."""
    va = setter_va
    for _ in range(4):
        b = pe.read(va, 8)
        if b[0] == 0xE9:
            va = va + 5 + struct.unpack_from("<i", b, 1)[0]
            continue
        if b[0] == 0xC6 and b[1] == 0x81:
            disp = struct.unpack_from("<I", b, 2)[0]
            if b[6] != 1 or b[7] != 0xC3:
                raise ValueError(f"unexpected bool thunk at {va:#x}: {b.hex()}")
            return disp, va
        if b[0] == 0xC6 and b[1] == 0x41:
            if b[3] != 1 or b[4] != 0xC3:
                raise ValueError(f"unexpected bool thunk at {va:#x}: {b.hex()}")
            return b[2], va
        if b[0] == 0xC6 and b[1] == 0x01:
            if b[2] != 1 or b[3] != 0xC3:
                raise ValueError(f"unexpected bool thunk at {va:#x}: {b.hex()}")
            return 0, va
        raise ValueError(f"unexpected bool setter at {va:#x}: {b.hex()}")
    raise ValueError(f"jmp chain too deep at {setter_va:#x}")


def decode_descriptor_array(pe, arr_va, count, owner_size=None):
    entries = []
    for i in range(count):
        desc = pe.u64(arr_va + i * 8)
        name_ptr = pe.u64(desc)
        name = pe.cstr(name_ptr) if name_ptr else ""
        flags = pe.u64(desc + 0x10)
        typ = pe.read(desc + 0x18, 1)[0]
        w0 = pe.u16(desc + 0x30)
        w32 = pe.u16(desc + 0x32)
        d34 = pe.u32(desc + 0x34)
        d38 = pe.u64(desc + 0x38)
        if flags == 0:
            entries.append({
                "index": i, "kind": "metadata", "name": name,
                "name_va": f"{name_ptr:#x}", "flags": "0x0",
                "type": f"0x{typ:02x}", "type_name": f"0x{typ:02x}",
                "descriptor_va": f"{desc:#x}",
            })
            continue
        if w0 != 1:
            raise ValueError(f"descriptor {name} w0={w0} != 1")
        if typ == 0x4C:
            offset, thunk_va = decode_bool_setter_offset(pe, d38)
            if owner_size is not None and d34 != owner_size:
                raise ValueError(
                    f"bool {name} owner size {d34:#x} != {owner_size:#x}")
            if w32 != 1:
                raise ValueError(f"bool {name} w32={w32} != 1")
            entry = {
                "index": i, "kind": "field", "name": name,
                "type": "0x4c", "type_name": "bool",
                "flags": f"0x{flags:x}", "offset": offset,
                "offset_hex": f"0x{offset:x}",
                "offset_source": "bool_setter_thunk",
                "setter": f"0x{thunk_va:x}", "descriptor_va": f"{desc:#x}",
            }
        else:
            entry = {
                "index": i, "kind": "field", "name": name,
                "type": f"0x{typ:02x}", "type_name": f"0x{typ:02x}",
                "flags": f"0x{flags:x}", "offset": w32,
                "offset_hex": f"0x{w32:x}",
                "offset_source": "descriptor_+0x32",
                "setter": None, "descriptor_va": f"{desc:#x}",
            }
        entries.append(entry)
    return entries


EXPECTED_SAVEGAME = [
    ("SaveDataVersion", 0x28), ("ClearRoundIndex", 0x2C), ("GameLevel", 0x30),
    ("LevelWinCount", 0x34), ("ChallengeMaxStartedInternalLevel", 0x38),
    ("ChallengeBattleRound", 0x3C), ("bChallengeBattleUsesLevel4", 0x40),
    ("ChallengeBGMGameLevel", 0x44), ("EachRoundWinCounts", 0x48),
    ("UnlockedDrinkIDs", 0x98), ("CurrentSkillItemIDs", 0xA8),
    ("SkillItemRanks", 0xB8), ("SeenSkillRanks", 0x108),
    ("AchievedEndingIDs", 0x158), ("EndingIDsReachedThisRun", 0x168),
    ("bHasSeenFamRuleSuggest", 0x178), ("bHasSeenDrinkDeckHelp", 0x179),
    ("bHasSeenFirstPlayHelp", 0x17A), ("bHasSeenLevelHelp", 0x17B),
    ("bHasSeenFamTrickHelp", 0x17C), ("bHasAcquiredRabbitMemo", 0x17D),
    ("AcquiredTipIDs", 0x180), ("ReadTipIDs", 0x190),
    ("SeenPaintingIDs", 0x1A0), ("bHasPressedChallengeButton", 0x1B0),
    ("bFamInRoom", 0x1B1), ("bFamRoomMorningTalkPending", 0x1B2),
    ("OneNightCount", 0x1B4), ("bHasWonAgainstFam", 0x1B8),
    ("AlcoholMax", 0x1BC), ("PersistentAlcoholMaxBonus", 0x1C0),
    ("Coins", 0x1C4), ("LP", 0x1C8), ("InitialActiveTrickCount", 0x1CC),
    ("PlayerLevel", 0x1D0), ("TotalXP", 0x1D4), ("Difficulty", 0x1D8),
    ("RunAlcoholConsumed", 0x1DC), ("bBarDrinkBonusPending", 0x1E0),
    ("LastSavedTime", 0x1E8), ("AcquiredSoulCounts", 0x1F0),
    ("OwnedKeyItemIDs", 0x240), ("EverAcquiredKeyItemIDs", 0x250),
    ("PendingNextRoundSoulIDs", 0x260), ("RecentAcquiredSoulIDs", 0x270),
    ("SearchState", 0x280),
]
EXPECTED_SEARCHSTATE = [
    ("bInProgress", 0x00), ("bWin", 0x01), ("PlayerAlcohol", 0x04),
    ("FamAlcohol", 0x08), ("RemainingSearchCount", 0x0C),
    ("MaxSearchCount", 0x10), ("SoulAssignments", 0x18),
    ("RabbitSpotName", 0x28), ("bRabbitFound", 0x30),
    ("RabbitAssignments", 0x38), ("bFamRoomDocumentsRead", 0x48),
    ("bBarDrinkUsed", 0x49),
]
EXPECTED_SOULASSIGN = [("SpotName", 0x0), ("SoulID", 0x8)]
EXPECTED_RABBITASSIGN = [("SpotName", 0x0), ("MemoID", 0x8), ("bFound", 0x10)]


def build_layout(pe):
    specs = [
        ("BCS_SaveGame", 0x1478E05B0, 66, 0x2D0, EXPECTED_SAVEGAME, 46, 20),
        ("BCS_SearchSaveState", 0x1478DD960, 14, 0x50,
         EXPECTED_SEARCHSTATE, 12, 2),
        ("BCS_SearchSavedSoulAssignment", 0x1478DC3A0, 2, None,
         EXPECTED_SOULASSIGN, 2, 0),
        ("BCS_SearchSavedRabbitAssignment", 0x1478DB520, 3, None,
         EXPECTED_RABBITASSIGN, 3, 0),
    ]
    layout = {}
    for name, arr_va, count, owner_size, expected, n_real, n_meta in specs:
        entries = decode_descriptor_array(pe, arr_va, count, owner_size)
        real = [e for e in entries if e["kind"] == "field"]
        meta = [e for e in entries if e["kind"] == "metadata"]
        if len(real) != n_real or len(meta) != n_meta:
            raise ValueError(f"{name}: real={len(real)} meta={len(meta)}")
        got = [(e["name"], e["offset"]) for e in real]
        if got != expected:
            raise ValueError(f"{name}: decoded fields differ from expected")
        layout[name] = {
            "param_array_va": f"{arr_va:#x}",
            "entry_count": count,
            "real_field_count": n_real,
            "metadata_entry_count": n_meta,
            "owner_struct_size": (f"0x{owner_size:x}" if owner_size else None),
            "fields": [
                {
                    "name": e["name"], "offset": e["offset"],
                    "offset_hex": e["offset_hex"], "type": e["type"],
                    "type_name": e["type_name"], "flags": e["flags"],
                    "offset_source": e["offset_source"],
                    "setter": e["setter"],
                    "descriptor_va": e["descriptor_va"],
                } for e in real
            ],
            "metadata_entries": [
                {"index": e["index"], "name": e["name"],
                 "descriptor_va": e["descriptor_va"]} for e in meta
            ],
        }
    # absolute save offsets for SearchState (embedded at save + 0x280)
    for f in layout["BCS_SearchSaveState"]["fields"]:
        f["save_abs_hex"] = f"0x{0x280 + f['offset']:x}"
    return layout


# --------------------------------------------------------------------------
# Function catalog / anchors
# --------------------------------------------------------------------------
# name: (va, expected first-20 bytes (or first-8 for short thunks/stubs),
#        expected pdata size or None, kind, note)
FUNCTIONS = {
    "BCS_SoulSubsystem::ReadFromSaveData": (
        0x144E31EC0, "48895c2418488954241055565741544155415641", 1474,
        "decoded", "resets transient soul state, loads save+0x1f0/0x240/0x250/"
        "0x260/0x270, caps RecentAcquiredSoulIDs to last 5, calls 0x144e2a9c0"),
    "BCS_SoulSubsystem::WriteToSaveData": (
        0x144E35E90, "4885d20f849b020000488bc44889501055415548", 677,
        "decoded", "null save returns; save+0x1f0..0x270 written from soul "
        "+0x78/+0xc8(filtered by +0xe8)/+0xd8/+0x108/+0x118"),
    "BCS_SearchModeSubsystem::CanResumeFromSave": (
        0x144E181A0, "4883ec28e8f72000004885c07422488b80d80300", 55,
        "decoded", "save!=0 && int32[save+0x28]>=7 && byte[save+0x280]!=0"),
    "BCS_SearchModeSubsystem::ResumeFromSave": (
        0x144E1E040, "405557488d6c24b14881eca8000000488bf9e849", 1103,
        "decoded", "copies BCS_SearchSaveState into transient SearchMode; "
        "sm+0x74<-save+0x290, sm+0x78<-save+0x28c; rollback on 2nd vt+0x2e8==0"),
    "BCS_SearchModeSubsystem::ReduceSearchCount": (
        0x144E1B8D0, "40534883ec2080b95901000000488bd9740dc681", 101,
        "decoded", "if byte[this+0x159]: clear it and return; else --[this+0x78] "
        "(no lower clamp), broadcast +0x80 {old,new}, tail 0x144e06500(progress)"),
    "BCS_SearchModeSubsystem::ForceEndSearch": (
        0x144E1A020, "40534883ec208b4178488bd985c07e4933c98944", 95,
        "decoded", "if [this+0x78]<=0 return; [this+0x78]=0; broadcast +0x80 "
        "and +0xa0 {old,0}; tail 0x144e06500(progress)"),
    "SearchMode::ResolveProgressSave": (
        0x144E1A2A0, "40574883ec20e8e5d30efe4885c00f8483000000", 159,
        "decoded", "weak subsystem holder -> BCS_PlayerProgressSubsystem "
        "(save at +0x3d8)"),
    "SearchMode::SnapshotStateToSave": (
        0x144E20EC0, "488bc4488950105357415641574883ec684533ff", 888,
        "decoded", "void(sm rcx, BCS_SearchSaveState* rdx): if byte[sm+0x1f1] "
        "return; fills search state (write path)"),
    "PlayerProgress::SaveProfile": (
        0x144E06510, "48895c2420555741574883ec30488b81d8030000", 1294,
        "decoded", "fills save fields from transient, SnapshotStateToSave -> "
        "local, CopySearchSaveState 0x144e04cb0 -> save+0x280, save+0x28=19, "
        "SoulSubsystem::WriteToSaveData"),
    "SearchSaveState::CopyAssign": (
        0x144E04CB0, "48895c240848896c2410488974241848897c2420", 324,
        "decoded", "deep-copies 0x50-byte BCS_SearchSaveState incl. arrays "
        "stride 0x10 and 0x14"),
    "SearchSaveState::MoveAssign": (
        0x144E04BC0, "48895c240848896c2410488974241848897c2420", 235,
        "decoded", "moves 0x50-byte BCS_SearchSaveState, zeroes source arrays"),
    "PlayerProgress::ApplyLoadedProfileCandidate": (
        0x144E0F912, "33c9488974244848896c2440e8fdb8efff4c8bcd", None,
        "candidate", "copies +0x280 via 0x144e04cb0, sets +0x1d0/+0x1d4/"
        "+0x1d8/+0x1b4 from progress+0x24c/0x250/0x254/0x260; caller chain "
        "not yet named (hypothesis: apply loaded save payload)"),
    "PlayerProgress::CopyFromSourceCandidate": (
        0x144E0608A, "8b8b58020000eb068b8fdc010000488b83d80300", 597,
        "candidate", "copies byte +0x1b1/+0x1b2/+0x1e0 and +0x280 struct "
        "(0x144e04cb0) from rdi-shaped source into save; hypothesis: "
        "save-payload apply/copy helper"),
    "BCS_SaveGame::GetSaveData": (
        0x144E09C70, "40534883ec204883b9e003000000488bd90f859b", 191,
        "decoded", "[progress+0x3e0] override, else cached [progress+0x3d8] "
        "unless byte[progress+0x3f0]!=0"),
    "Progress::HasTipOrMemoImpl": (
        0x144E0BDB0, "4c8b91e00300004d85d27515443891f003000075", None,
        "decoded", "leaf; not in .pdata chunk starts (extent from disasm "
        "0x144e0be4a). true iff key in AcquiredTipIDs, or key in "
        "{Memo000,RabbitMemo} and (legacy bool +0x17d or either alias in list)"),
    "Progress::HasAcquiredRabbitMemoThunk": (
        0x144E0BDA0, "488b156146cf03e904000000cccccccc4c8b91e0", None,
        "decoded", "mov rdx,[0x148b00408] ('Memo000'); jmp 0x144e0bdb0"),
    "Progress::MarkRabbitMemoAcquiredImpl": (
        0x144E0D9C0, "48895c24084889742418574883ec20488b1d322a", 289,
        "decoded", "if HasTip(Memo000) return false; append Memo000 to "
        "[save+0x180]; notify 0x144e0d290; return true"),
    "Progress::MarkTipAcquiredImpl": (
        0x144E0DC30, "48895c24084889742418574883ec20488bda488b", 292,
        "decoded", "if key=='RabbitMemo' key='Memo000'; if HasTip(key) "
        "return false; append; notify 0x144e0d290; return true"),
    "Progress::NotifyTipAcquiredOnce": (
        0x144E0D290, "4883ec2880b91a04000000751dc6811a04000001", 47,
        "decoded", "if byte[progress+0x41a]==0: set 1 and broadcast "
        "0x142302eb0(progress+0xb0, {1})"),
    "Progress::HasReadTipCandidate": (
        0x144E0DD60, "48895c24084889742418574883ec20488bda488b", 405,
        "candidate", "calls 0x144e09c70, 0x144e0bdb0 then scans save+0x190 "
        "ReadTipIDs; hypothesis: HasReadTip(save-side reader)"),
    "Progress::ReadSaveSearchFlagsCandidate": (
        0x144E0FD00, "48895c2410574883ec20488bb9d8030000488bd9", 248,
        "candidate", "reads byte[rax+0x280] on save; hypothesis: resume/active "
        "flag reader"),
    "Progress::BigSyncCandidate": (
        0x144E10780, "48899c24500100004038b7b60100000f84af0000", 3514,
        "candidate", "contains call chain into 0x144e05f80 (which writes save "
        "fields from another source); not fully named"),
    "Progress::SyncFromSourceCandidate": (
        0x144E05F80, "4885d2", None, "candidate",
        "called only from 0x144e10813; writes save+0x30/+0x34... from rdi; "
        "not fully decoded, see doc"),
    "Progress::ScanRabbitRecordsCandidate": (
        0x144E16AE0, "4c8bdc554155498dab58ffffff4881ec98010000", 2758,
        "candidate", "touches +0x2a8..+0x2c0 on its object; not decoded"),
    "Condition::RabbitMemoAcquired::Evaluate": (
        0x144D92700, "4883ec28e87740fcff4885c07427488bc8e81a46", 60,
        "decoded", "progress=weak(+0x1f8) from world ctx; calls "
        "0x144e0bdb0(progress, [0x148b00408]='Memo000')"),
    "Condition::RabbitHasMemo::Evaluate": (
        0x144D92640, "48895c2408574883ec20e83141fcff488bf84885", 143,
        "decoded", "separate live spot/rabbit memo check: scans sm+0x200 "
        "records stride 0x20, weakptr rec+0x14==rabbit, byte[rec+0x1c]==0, "
        "returns qword[rec+4] (MemoID); not a profile flag"),
    "Command::MarkRabbitMemoAcquired": (
        0x144D73100, "4883ec28e83736feff4885c07415488bc8e81a3c", 42,
        "decoded", "world ctx -> progress(+0x1f8) -> 0x144e0d9c0; returns false"),
    "Command::MarkTipAcquired": (
        0x144D73160, "40534883ec20488bd9e8d235feff4885c0741c48", 55,
        "decoded", "world ctx -> progress(+0x1f8); key=[cmd+0x98]; "
        "0x144e0dc30; returns false"),
    "Condition::DemoBuild::EvaluateStub": (
        0x144D90F80, "e9fbf66effcccccc", None, "decoded",
        "jmp rel32 -> 0x144480680"),
    "Condition::DemoBuild::StubBody": (
        0x144480680, "32c0c3cccccccccc", None, "decoded",
        "xor al,al; ret (returns false); no .pdata entry"),
}


def build_functions(pe):
    funcs = {}
    for name, (va, prefix, size, kind, note) in FUNCTIONS.items():
        raw = pe.read(va, len(prefix) // 2).hex()
        if raw != prefix:
            raise ValueError(
                f"anchor mismatch {name} @{va:#x}: got {raw} expected {prefix}")
        end = pe.pdata_extent(va)
        got_size = (end - va) if end is not None else None
        if size is not None and got_size is not None and got_size != size:
            raise ValueError(f"size mismatch {name}: {got_size} != {size}")
        funcs[name] = {
            "va": f"{va:#x}", "end": (f"{end:#x}" if end else None),
            "size": got_size, "anchor_hex": raw, "kind": kind, "note": note,
        }
    return funcs


def decode_global_init(pe, name, init_va, expected_global, expected_literal,
                       expected_literal_va):
    raw = pe.read(init_va, 15)
    if raw[0:3] != b"\x48\x8d\x15":
        raise ValueError(f"{name}: expected lea rdx,[rip+d] at {init_va:#x}")
    lit_va = init_va + 7 + struct.unpack_from("<i", raw, 3)[0]
    if raw[7:10] != b"\x48\x8d\x0d":
        raise ValueError(f"{name}: expected lea rcx,[rip+d] at +7")
    glob_va = init_va + 14 + struct.unpack_from("<i", raw, 10)[0]
    jmp = pe.read(init_va + 14, 5)
    if jmp[0] != 0xE9:
        raise ValueError(f"{name}: expected jmp FName ctor at +14")
    jmp_tgt = init_va + 19 + struct.unpack_from("<i", jmp, 1)[0]
    if lit_va != expected_literal_va or glob_va != expected_global:
        raise ValueError(
            f"{name}: lit={lit_va:#x} glob={glob_va:#x} unexpected")
    if jmp_tgt != 0x141304720:
        raise ValueError(f"{name}: jmp target {jmp_tgt:#x} != FName ctor")
    literal = pe.utf16z(lit_va)
    if literal != name:
        raise ValueError(f"{name}: literal {literal!r} != {name!r}")
    return {
        "fname": name, "fname_global": f"{glob_va:#x}",
        "init_fn": f"{init_va:#x}", "literal_va": f"{lit_va:#x}",
        "literal_utf16le": literal, "init_fn_jmp_target": f"{jmp_tgt:#x}",
        "init_prefix20": pe.read(init_va, 20).hex(),
    }


def decode_thunk_0bda0(pe):
    va = 0x144E0BDA0
    b = pe.read(va, 12)
    if b[0:3] != b"\x48\x8b\x15":
        raise ValueError("0x144e0bda0: expected mov rdx,[rip+d]")
    glob = va + 7 + struct.unpack_from("<i", b, 3)[0]
    if glob != 0x148B00408:
        raise ValueError(f"0x144e0bda0 global {glob:#x} != 0x148b00408")
    if b[7] != 0xE9:
        raise ValueError("0x144e0bda0: expected jmp")
    tgt = va + 12 + struct.unpack_from("<i", b, 8)[0]
    if tgt != 0x144E0BDB0:
        raise ValueError(f"0x144e0bda0 jmp {tgt:#x} != 0x144e0bdb0")
    return {"thunk_va": f"{va:#x}", "loads_global": f"{glob:#x}",
            "jmp_target": f"{tgt:#x}", "bytes12": b.hex()}


def decode_demobuild(pe):
    w = 0x144D90F80
    wb = pe.read(w, 8)
    if wb[:1] != b"\xe9":
        raise ValueError("DemoBuild wrapper is not e9 jmp")
    tgt = w + 5 + struct.unpack_from("<i", wb, 1)[0]
    if tgt != 0x144480680:
        raise ValueError(f"DemoBuild target {tgt:#x} != 0x144480680")
    stub = pe.read(tgt, 8)
    if stub[:3] != bytes.fromhex("32c0c3"):
        raise ValueError(f"DemoBuild stub bytes {stub.hex()}")
    return {
        "wrapper_va": f"{w:#x}", "wrapper_bytes": wb.hex(),
        "target_va": f"{tgt:#x}", "stub_bytes": stub.hex(),
        "decoded": "xor al,al; ret -> always false",
        "condition_result": False,
    }


# --------------------------------------------------------------------------
# Pure-Python models (semantics of decoded native functions)
# --------------------------------------------------------------------------
def new_search_state():
    return {
        "bInProgress": False, "bWin": False, "PlayerAlcohol": 0,
        "FamAlcohol": 0, "RemainingSearchCount": 0, "MaxSearchCount": 0,
        "SoulAssignments": [], "RabbitSpotName": None,
        "bRabbitFound": False, "RabbitAssignments": [],
        "bFamRoomDocumentsRead": False, "bBarDrinkUsed": False,
    }


def copy_search_state(src):
    return {
        "bInProgress": src["bInProgress"], "bWin": src["bWin"],
        "PlayerAlcohol": src["PlayerAlcohol"],
        "FamAlcohol": src["FamAlcohol"],
        "RemainingSearchCount": src["RemainingSearchCount"],
        "MaxSearchCount": src["MaxSearchCount"],
        "SoulAssignments": [dict(x) for x in src["SoulAssignments"]],
        "RabbitSpotName": src["RabbitSpotName"],
        "bRabbitFound": src["bRabbitFound"],
        "RabbitAssignments": [dict(x) for x in src["RabbitAssignments"]],
        "bFamRoomDocumentsRead": src["bFamRoomDocumentsRead"],
        "bBarDrinkUsed": src["bBarDrinkUsed"],
    }


def move_search_state(src):
    dst = copy_search_state(src)
    src["bInProgress"] = False
    src["bWin"] = False
    src["PlayerAlcohol"] = 0
    src["FamAlcohol"] = 0
    src["RemainingSearchCount"] = 0
    src["MaxSearchCount"] = 0
    src["SoulAssignments"] = []
    src["RabbitSpotName"] = None
    src["bRabbitFound"] = False
    src["RabbitAssignments"] = []
    src["bFamRoomDocumentsRead"] = False
    src["bBarDrinkUsed"] = False
    return dst


def can_resume_from_save(save):
    return bool(
        save is not None
        and save.get("SaveDataVersion", 0) >= 7
        and save.get("SearchState", {}).get("bInProgress", False)
    )


def resume_from_save(sm, save, fallback_name=None):
    sm2 = copy.deepcopy(sm)
    result = {"ok": False, "rollback": False, "sm": sm2}
    if not can_resume_from_save(save):
        return result
    if sm.get("vt2e8_first", 0) != 0:
        return result
    ss = save["SearchState"]
    sm2["i32_74"] = ss["MaxSearchCount"]
    sm2["i32_78"] = ss["RemainingSearchCount"]
    sm2["word_1f0"] = 0x0101
    sm2["byte_1f2"] = 1
    sm2["current_round"] = sm.get("current_round", 0) + 1
    sm2["byte_1f1"] = 0
    if sm.get("vt2e8_second", 0) == 0:
        sm2["i32_74"] = sm.get("i32_74", 0)
        sm2["i32_78"] = sm.get("i32_78", 0)
        sm2["word_1f0"] = 0
        sm2["byte_1f2"] = 0
        result["rollback"] = True
        return result
    sm2["byte_211"] = 1 if ss["bFamRoomDocumentsRead"] else 0
    sm2["byte_212"] = 1 if ss["bBarDrinkUsed"] else 0
    sm2["progress_41c"] = 0
    sm2["progress_1b7"] = 0
    result["ok"] = True
    return result


def reduce_search_count(sm):
    sm = copy.deepcopy(sm)
    if sm.get("byte_159", 0) != 0:
        sm["byte_159"] = 0
        return {"sm": sm, "skipped": True, "broadcast": None}
    old = sm.get("i32_78", 0)
    new = old - 1
    sm["i32_78"] = new
    broadcast = {"channel": "0x80", "old": old, "new": new} \
        if old != new else None
    return {"sm": sm, "skipped": False, "broadcast": broadcast,
            "tail_call_progress": True}


def force_end_search(sm):
    sm = copy.deepcopy(sm)
    old = sm.get("i32_78", 0)
    if old <= 0:
        return {"sm": sm, "broadcasts": [], "tail_call_progress": False}
    sm["i32_78"] = 0
    return {
        "sm": sm,
        "broadcasts": [
            {"channel": "0x80", "old": old, "new": 0},
            {"channel": "0xa0", "old": old, "new": 0},
        ],
        "tail_call_progress": True,
    }


def snapshot_state_to_save(sm, fallback_name=None):
    """0x144e20ec0: SearchMode transient -> BCS_SearchSaveState."""
    out = new_search_state()
    if sm.get("byte_1f1", 0) != 0:
        return out
    out["bInProgress"] = True
    out["bWin"] = bool(sm.get("byte_70", 0))
    out["RemainingSearchCount"] = sm.get("i32_78", 0)
    out["MaxSearchCount"] = sm.get("i32_74", 0)
    table = sm.get("spot_table", {})
    idx = sm.get("byte_1f3", 0)
    if idx != 0 and idx in table:
        out["RabbitSpotName"] = table[idx]
    else:
        out["RabbitSpotName"] = None
    out["bRabbitFound"] = bool(sm.get("byte_1fc", 0))
    out["RabbitAssignments"] = []
    for rec in sm.get("rabbit_records", []):
        spot_idx = rec.get("spot_index", 0)
        spot = table.get(spot_idx) if spot_idx else None
        out["RabbitAssignments"].append({
            "SpotName": spot,
            "MemoID": rec.get("memo_id"),
            "bFound": bool(rec.get("bFound", 0)),
        })
    out["bFamRoomDocumentsRead"] = bool(sm.get("byte_211", 0))
    out["bBarDrinkUsed"] = bool(sm.get("byte_212", 0))
    if sm.get("byte_213", 0) != 0:
        out["PlayerAlcohol"] = sm.get("i32_218", 0)
        out["FamAlcohol"] = sm.get("i32_21c", 0)
    elif sm.get("manager") is not None:
        mgr = sm["manager"]
        if mgr.get("player_status") is not None:
            out["PlayerAlcohol"] = mgr["player_status"].get(
                "alcohol_current", 0)
        if mgr.get("bartender_status") is not None:
            out["FamAlcohol"] = mgr["bartender_status"].get(
                "alcohol_current", 0)
    out["SoulAssignments"] = [dict(x) for x in sm.get("soul_assignments", [])]
    return out


def save_profile(progress, fallback_name=None):
    """0x144e06510: fill save from transient + snapshot + copy + soul write."""
    save = copy.deepcopy(progress["save"])
    sm = progress["sm"]
    save["SaveDataVersion"] = 19
    save["AlcoholMax"] = min(max(
        progress.get("i32_23c", 0) + progress.get("i32_240", 0),
        -2147483648), 2147483647)
    save["PersistentAlcoholMaxBonus"] = progress.get("i32_240", 0)
    save["Coins"] = progress.get("i32_238", 0)
    save["LP"] = progress.get("i32_244", 0)
    save["ClearRoundIndex"] = progress.get("i32_270", 0)
    save["GameLevel"] = progress.get("i32_19c", 0)
    snap = snapshot_state_to_save(sm, fallback_name)
    save["SearchState"] = copy_search_state(snap)
    save = soul_write_save(progress["soul"], save)
    save["SoulWriteCalled"] = True
    return save


def soul_default():
    return {"map_78": {}, "arr_c8": [], "arr_d8": [], "arr_108": [],
            "arr_118": [], "set_e8": []}


def soul_read_save(save):
    """0x144e31ec0."""
    t = soul_default()
    t["map_78"] = dict(save.get("AcquiredSoulCounts", {}))
    t["arr_c8"] = list(save.get("OwnedKeyItemIDs", []))
    t["arr_d8"] = list(save.get("EverAcquiredKeyItemIDs", []))
    t["arr_108"] = list(save.get("PendingNextRoundSoulIDs", []))
    recent = list(save.get("RecentAcquiredSoulIDs", []))
    if len(recent) > 5:
        recent = recent[-5:]
    t["arr_118"] = recent
    return t


def soul_write_save(soul, save):
    """0x144e35e90."""
    if save is None:
        return None
    s = copy.deepcopy(save)
    s["AcquiredSoulCounts"] = dict(soul["map_78"])
    removed = set(soul.get("set_e8", []))
    s["OwnedKeyItemIDs"] = [k for k in soul["arr_c8"] if k not in removed]
    s["EverAcquiredKeyItemIDs"] = list(soul["arr_d8"])
    s["PendingNextRoundSoulIDs"] = list(soul["arr_108"])
    s["RecentAcquiredSoulIDs"] = list(soul["arr_118"])
    return s


def has_tip(save, key):
    """0x144e0bdb0 (key=None for raw; Memo000 via 0x144e0bda0)."""
    if key is None:
        return False
    arr = save.get("AcquiredTipIDs", [])
    if key in arr:
        return True
    if key != MEMO_ALIAS and key != MEMO_KEY:
        return False
    if save.get("bHasAcquiredRabbitMemo", False):
        return True
    return (MEMO_ALIAS in arr) or (MEMO_KEY in arr)


def mark_tip(save, key, notify_flag):
    """0x144e0dc30 MarkTipAcquired / 0x144e0d9c0 MarkRabbitMemoAcquired."""
    save = copy.deepcopy(save)
    notify_flag = bool(notify_flag)
    if key is None:
        return {"result": False, "save": save, "notify_flag": notify_flag,
                "broadcast": False, "appended": None}
    if key == MEMO_ALIAS:
        key = MEMO_KEY
    if has_tip(save, key):
        return {"result": False, "save": save, "notify_flag": notify_flag,
                "broadcast": False, "appended": None}
    save.setdefault("AcquiredTipIDs", []).append(key)
    broadcast = not notify_flag
    if broadcast:
        notify_flag = True
    return {"result": True, "save": save, "notify_flag": notify_flag,
            "broadcast": broadcast, "appended": key}


def rabbit_has_memo_live(records, rabbit):
    """0x144d92640: live per-rabbit spot memo record scan (not profile)."""
    if rabbit is None:
        return None
    for rec in records:
        if rec.get("rabbit") == rabbit and rec.get("bFound", 0) == 0:
            return rec.get("memo_id")
    return None


def cs_search_rabbit_script(executions, challenge_mode, rabbit_has_memo):
    """BP script CS_Search_Rabbit: +50 coin per completed execution; memo
    popup iff NOT ChallengeMode AND RabbitHasMemo."""
    coin = 0
    popups = 0
    for _ in range(executions):
        coin += 50
        if (not challenge_mode) and rabbit_has_memo:
            popups += 1
    return {"coin": coin, "memo_popups": popups}


def confirm_finish_branch0(has_key_gold, demo_build):
    """CS_Serach_ConfirmFinishSearch case 0 gate (DemoBuild AND HasKey)."""
    return bool(demo_build and has_key_gold)


# --------------------------------------------------------------------------
# Vectors
# --------------------------------------------------------------------------
class Vec:
    def __init__(self):
        self.items = []
        self.assert_count = 0
        self.failed = 0

    def add(self, group, vid, desc, checks):
        asserts = []
        for what, expected, got in checks:
            ok = expected == got
            asserts.append({"what": what, "expected": expected, "got": got,
                            "pass": ok})
            self.assert_count += 1
            if not ok:
                self.failed += 1
        self.items.append({"id": vid, "group": group, "desc": desc,
                           "asserts": asserts,
                           "pass": all(a["pass"] for a in asserts)})


def build_vectors(layout, funcs, globals_, demobuild, scans, fallback_name):
    v = Vec()
    sg = layout["BCS_SaveGame"]
    ss = layout["BCS_SearchSaveState"]
    sa = layout["BCS_SearchSavedSoulAssignment"]
    ra = layout["BCS_SearchSavedRabbitAssignment"]

    # ---- G1 layout -------------------------------------------------------
    def fmap(tbl):
        return {f["name"]: f["offset"] for f in tbl["fields"]}
    sg_map = fmap(sg)
    ss_map = fmap(ss)
    v.add("layout", "layout_savegame_counts",
          "BCS_SaveGame 66 descriptor entries: 46 real + 20 metadata",
          [("entry_count", 66, sg["entry_count"]),
           ("real", 46, sg["real_field_count"]),
           ("meta", 20, sg["metadata_entry_count"]),
           ("owner_size", "0x2d0", sg["owner_struct_size"]),
           ("SearchState offset", 0x280, sg_map["SearchState"]),
           ("bHasAcquiredRabbitMemo offset", 0x17D,
            sg_map["bHasAcquiredRabbitMemo"]),
           ("AcquiredTipIDs offset", 0x180, sg_map["AcquiredTipIDs"]),
           ("Coins offset", 0x1C4, sg_map["Coins"]),
           ("RecentAcquiredSoulIDs offset", 0x270,
            sg_map["RecentAcquiredSoulIDs"])])
    v.add("layout", "layout_searchstate",
          "BCS_SearchSaveState 14 entries (12 fields + 2 struct metadata), "
          "size 0x50, embedded at save+0x280",
          [("entry_count", 14, ss["entry_count"]),
           ("real", 12, ss["real_field_count"]),
           ("meta", 2, ss["metadata_entry_count"]),
           ("size", "0x50", ss["owner_struct_size"]),
           ("bInProgress", 0x00, ss_map["bInProgress"]),
           ("bWin", 0x01, ss_map["bWin"]),
           ("PlayerAlcohol", 0x04, ss_map["PlayerAlcohol"]),
           ("FamAlcohol", 0x08, ss_map["FamAlcohol"]),
           ("RemainingSearchCount", 0x0C, ss_map["RemainingSearchCount"]),
           ("MaxSearchCount", 0x10, ss_map["MaxSearchCount"]),
           ("SoulAssignments", 0x18, ss_map["SoulAssignments"]),
           ("RabbitSpotName", 0x28, ss_map["RabbitSpotName"]),
           ("bRabbitFound", 0x30, ss_map["bRabbitFound"]),
           ("RabbitAssignments", 0x38, ss_map["RabbitAssignments"]),
           ("bFamRoomDocumentsRead", 0x48,
            ss_map["bFamRoomDocumentsRead"]),
           ("bBarDrinkUsed", 0x49, ss_map["bBarDrinkUsed"])])
    v.add("layout", "layout_assignment_structs",
          "Saved soul assignment size 0x10 / rabbit assignment size 0x14",
          [("soul fields", {"SpotName": 0, "SoulID": 8}, fmap(sa)),
           ("rabbit fields", {"SpotName": 0, "MemoID": 8, "bFound": 0x10},
            fmap(ra))])
    bool_src = [f for f in sg["fields"] if f["type"] == "0x4c"]
    v.add("layout", "layout_bool_offsets_from_setter_thunks",
          "all 12 SaveGame bool offsets derived from setter thunks",
          [("bool field count", 12, len(bool_src)),
           ("all from setter", True,
            all(f["offset_source"] == "bool_setter_thunk" for f in bool_src)),
           ("all SaveGame bools d34==0x2d0", True,
            all(f["type"] == "0x4c" for f in bool_src))])

    # ---- G2 can_resume ---------------------------------------------------
    base_save = {"SaveDataVersion": 19, "SearchState": {"bInProgress": True}}
    v.add("can_resume", "can_resume_none", "null save -> false",
          [("result", False, can_resume_from_save(None))])
    v.add("can_resume", "can_resume_old_version",
          "version 6 with bInProgress -> false",
          [("result", False, can_resume_from_save(
              {"SaveDataVersion": 6,
               "SearchState": {"bInProgress": True}}))])
    v.add("can_resume", "can_resume_v7_true",
          "version 7 + bInProgress -> true",
          [("result", True, can_resume_from_save(
              {"SaveDataVersion": 7,
               "SearchState": {"bInProgress": True}}))])
    v.add("can_resume", "can_resume_not_in_progress",
          "version 19 but bInProgress false -> false",
          [("result", False, can_resume_from_save(
              {"SaveDataVersion": 19,
               "SearchState": {"bInProgress": False}}))])
    v.add("can_resume", "can_resume_v19_true", "version 19 true",
          [("result", True, can_resume_from_save(base_save))])

    # ---- G3 resume -------------------------------------------------------
    ss_src = {
        "bInProgress": True, "bWin": True, "PlayerAlcohol": 3,
        "FamAlcohol": 2, "RemainingSearchCount": 4, "MaxSearchCount": 6,
        "SoulAssignments": [{"SpotName": "WallMirror", "SoulID": "SOUL_A"}],
        "RabbitSpotName": "BackRoom", "bRabbitFound": True,
        "RabbitAssignments": [{"SpotName": "BackRoom",
                               "MemoID": "Memo000", "bFound": True}],
        "bFamRoomDocumentsRead": True, "bBarDrinkUsed": False,
    }
    save_ok = {"SaveDataVersion": 19, "SearchState": ss_src}
    sm_in = {"i32_74": 1, "i32_78": 1, "byte_211": 0, "byte_212": 1,
             "current_round": 2, "vt2e8_first": 0, "vt2e8_second": 1,
             "progress_41c": 1, "progress_1b7": 1}
    r = resume_from_save(sm_in, save_ok, fallback_name)
    v.add("resume", "resume_success_mapping",
          "ResumeFromSave copies counts/state and restores sm+0x74/+0x78",
          [("ok", True, r["ok"]),
           ("rollback", False, r["rollback"]),
           ("sm+0x74 <- save+0x290 MaxSearchCount", 6, r["sm"]["i32_74"]),
           ("sm+0x78 <- save+0x28c RemainingSearchCount", 4,
            r["sm"]["i32_78"]),
           ("word sm+0x1f0 == 0x0101", 0x0101, r["sm"]["word_1f0"]),
           ("sm+0x1f1 cleared", 0, r["sm"]["byte_1f1"]),
           ("sm+0x1f2 set", 1, r["sm"]["byte_1f2"]),
           ("current round incremented", 3, r["sm"]["current_round"]),
           ("sm+0x211 <- save+0x2c8 bFamRoomDocumentsRead", 1,
            r["sm"]["byte_211"]),
           ("sm+0x212 <- save+0x2c9 bBarDrinkUsed", 0,
            r["sm"]["byte_212"]),
           ("progress+0x41c cleared", 0, r["sm"]["progress_41c"]),
           ("progress+0x1b7 cleared", 0, r["sm"]["progress_1b7"])])
    sm_rb = dict(sm_in, vt2e8_second=0)
    r = resume_from_save(sm_rb, save_ok, fallback_name)
    v.add("resume", "resume_second_virtual_fail_rollback",
          "2nd vt+0x2e8 returning 0 rolls back counts and flags",
          [("ok", False, r["ok"]),
           ("rollback", True, r["rollback"]),
           ("restored sm+0x74", 1, r["sm"]["i32_74"]),
           ("restored sm+0x78", 1, r["sm"]["i32_78"]),
           ("word sm+0x1f0 cleared", 0, r["sm"]["word_1f0"]),
           ("sm+0x1f2 cleared", 0, r["sm"]["byte_1f2"]),
           ("sm+0x211 untouched", 0, r["sm"]["byte_211"])])
    sm_vf = dict(sm_in, vt2e8_first=1)
    r = resume_from_save(sm_vf, save_ok, fallback_name)
    v.add("resume", "resume_first_virtual_nonzero_abort",
          "1st vt+0x2e8 nonzero aborts before copying",
          [("ok", False, r["ok"]), ("sm unchanged 74", 1, r["sm"]["i32_74"]),
           ("sm unchanged 78", 1, r["sm"]["i32_78"]),
           ("no rollback path", False, r["rollback"])])
    r = resume_from_save(sm_in, {"SaveDataVersion": 6,
                                 "SearchState": ss_src}, fallback_name)
    v.add("resume", "resume_guard_version",
          "version<7 returns false without touching sm",
          [("ok", False, r["ok"]), ("sm 74 unchanged", 1, r["sm"]["i32_74"]),
           ("sm 78 unchanged", 1, r["sm"]["i32_78"])])

    # ---- G4 reduce -------------------------------------------------------
    r = reduce_search_count({"i32_78": 3, "byte_159": 0})
    v.add("reduce", "reduce_normal",
          "3 -> 2 with broadcast {old:3,new:2}",
          [("count", 2, r["sm"]["i32_78"]), ("skipped", False, r["skipped"]),
           ("broadcast", {"channel": "0x80", "old": 3, "new": 2},
            r["broadcast"]), ("tail progress", True,
                              r["tail_call_progress"])])
    r = reduce_search_count({"i32_78": 3, "byte_159": 1})
    v.add("reduce", "reduce_skip_flag",
          "byte[this+0x159]!=0 clears flag and does not decrement",
          [("count", 3, r["sm"]["i32_78"]),
           ("flag cleared", 0, r["sm"]["byte_159"]),
           ("skipped", True, r["skipped"]),
           ("broadcast", None, r["broadcast"])])
    r = reduce_search_count({"i32_78": 0, "byte_159": 0})
    v.add("reduce", "reduce_no_lower_clamp",
          "0 -> -1 (signed decrement, no clamp), broadcast",
          [("count", -1, r["sm"]["i32_78"]),
           ("broadcast", {"channel": "0x80", "old": 0, "new": -1},
            r["broadcast"])])
    r = reduce_search_count({"i32_78": 1, "byte_159": 0})
    v.add("reduce", "reduce_one_to_zero", "1 -> 0 broadcast",
          [("count", 0, r["sm"]["i32_78"]),
           ("broadcast", {"channel": "0x80", "old": 1, "new": 0},
            r["broadcast"])])

    # ---- G5 force end ----------------------------------------------------
    r = force_end_search({"i32_78": 3})
    v.add("force_end", "force_end_positive",
          "3 -> 0 with broadcasts on +0x80 and +0xa0 (no +0x90)",
          [("count", 0, r["sm"]["i32_78"]),
           ("broadcast count", 2, len(r["broadcasts"])),
           ("broadcast 0", {"channel": "0x80", "old": 3, "new": 0},
            r["broadcasts"][0]),
           ("broadcast 1", {"channel": "0xa0", "old": 3, "new": 0},
            r["broadcasts"][1]),
           ("tail progress", True, r["tail_call_progress"])])
    r = force_end_search({"i32_78": 0})
    v.add("force_end", "force_end_zero_noop", "0 -> no-op, no broadcast",
          [("count", 0, r["sm"]["i32_78"]),
           ("broadcasts", [], r["broadcasts"]),
           ("tail", False, r["tail_call_progress"])])
    r = force_end_search({"i32_78": -2})
    v.add("force_end", "force_end_negative_noop",
          "negative -> no-op, no broadcast",
          [("count", -2, r["sm"]["i32_78"]),
           ("broadcasts", [], r["broadcasts"])])

    # ---- G6 snapshot -----------------------------------------------------
    sm = {
        "byte_1f1": 0, "byte_70": 1, "i32_78": 3, "i32_74": 6,
        "byte_1f3": 2, "spot_table": {2: "BackRoom", 5: "ToiletMirror"},
        "byte_1fc": 1,
        "rabbit_records": [
            {"spot_index": 5, "memo_id": "Memo000", "bFound": 1},
            {"spot_index": 9, "memo_id": "MemoX", "bFound": 0},
        ],
        "byte_211": 1, "byte_212": 0, "byte_213": 0,
        "manager": {"player_status": {"alcohol_current": 4},
                    "bartender_status": {"alcohol_current": 2}},
        "soul_assignments": [{"SpotName": "WallMirror", "SoulID": "SOUL_A"}],
    }
    out = snapshot_state_to_save(sm)
    v.add("snapshot", "snapshot_full_mapping",
          "0x144e20ec0 maps transient SearchMode fields into SearchSaveState",
          [("bInProgress", True, out["bInProgress"]),
           ("bWin", True, out["bWin"]),
           ("RemainingSearchCount", 3, out["RemainingSearchCount"]),
           ("MaxSearchCount", 6, out["MaxSearchCount"]),
           ("RabbitSpotName", "BackRoom", out["RabbitSpotName"]),
           ("bRabbitFound", True, out["bRabbitFound"]),
           ("RabbitAssignments", [
               {"SpotName": "ToiletMirror", "MemoID": "Memo000",
                "bFound": True},
               {"SpotName": None, "MemoID": "MemoX", "bFound": False}],
            out["RabbitAssignments"]),
           ("bFamRoomDocumentsRead", True, out["bFamRoomDocumentsRead"]),
           ("bBarDrinkUsed", False, out["bBarDrinkUsed"]),
           ("PlayerAlcohol from mgr player status +0x124", 4,
            out["PlayerAlcohol"]),
           ("FamAlcohol from mgr bartender status +0x124", 2,
            out["FamAlcohol"]),
           ("SoulAssignments", [{"SpotName": "WallMirror",
                                 "SoulID": "SOUL_A"}],
            out["SoulAssignments"])])
    sm_guard = copy.deepcopy(sm)
    sm_guard["byte_1f1"] = 1
    out = snapshot_state_to_save(sm_guard)
    v.add("snapshot", "snapshot_guard_1f1",
          "byte[sm+0x1f1]!=0 -> early return, out stays default",
          [("bInProgress", False, out["bInProgress"]),
           ("RemainingSearchCount", 0, out["RemainingSearchCount"]),
           ("RabbitSpotName", None, out["RabbitSpotName"]),
           ("RabbitAssignments", [], out["RabbitAssignments"])])
    sm_ov = copy.deepcopy(sm)
    sm_ov["byte_213"] = 1
    sm_ov["i32_218"] = 7
    sm_ov["i32_21c"] = 5
    out = snapshot_state_to_save(sm_ov)
    v.add("snapshot", "snapshot_alcohol_override",
          "byte[sm+0x213]!=0 uses i32[sm+0x218]/[sm+0x21c]",
          [("PlayerAlcohol", 7, out["PlayerAlcohol"]),
           ("FamAlcohol", 5, out["FamAlcohol"])])
    sm_nomgr = copy.deepcopy(sm)
    sm_nomgr["manager"] = None
    sm_nomgr["byte_213"] = 0
    out = snapshot_state_to_save(sm_nomgr)
    v.add("snapshot", "snapshot_no_manager_zero_alcohol",
          "no manager and no override leaves alcohol at 0",
          [("PlayerAlcohol", 0, out["PlayerAlcohol"]),
           ("FamAlcohol", 0, out["FamAlcohol"])])
    sm_nullstat = copy.deepcopy(sm)
    sm_nullstat["manager"] = {"player_status": None,
                              "bartender_status": {"alcohol_current": 9}}
    out = snapshot_state_to_save(sm_nullstat)
    v.add("snapshot", "snapshot_null_player_status",
          "null player status leaves PlayerAlcohol 0, bartender still read",
          [("PlayerAlcohol", 0, out["PlayerAlcohol"]),
           ("FamAlcohol", 9, out["FamAlcohol"])])
    sm_miss = copy.deepcopy(sm)
    sm_miss["byte_1f3"] = 7
    out = snapshot_state_to_save(sm_miss)
    v.add("snapshot", "snapshot_table_miss_none",
          "table miss / index 0 maps to NAME_None (None)",
          [("RabbitSpotName", None, out["RabbitSpotName"])])

    # ---- G7 profile save / copy+memo -------------------------------------
    prog = {
        "save": {
            "SaveDataVersion": 5, "Coins": 0, "LP": 0, "SearchState": {},
            "AcquiredSoulCounts": {}, "OwnedKeyItemIDs": [],
            "EverAcquiredKeyItemIDs": [], "PendingNextRoundSoulIDs": [],
            "RecentAcquiredSoulIDs": [],
        },
        "sm": sm,
        "i32_23c": 10, "i32_240": 2, "i32_238": 77, "i32_244": 55,
        "i32_270": 4, "i32_19c": 3,
        "soul": {
            "map_78": {"SOUL_A": 2}, "arr_c8": ["KEY_SILVER", "TMP_REMOVED"],
            "arr_d8": ["KEY_SILVER", "TMP_REMOVED"], "arr_108": ["SOUL_P"],
            "arr_118": ["SOUL_A"], "set_e8": ["TMP_REMOVED"],
        },
    }
    save = save_profile(prog)
    v.add("save_flow", "save_profile_pipeline",
          "0x144e06510: version 19, progress fields, snapshot->save+0x280, "
          "soul WriteToSaveData",
          [("SaveDataVersion", 19, save["SaveDataVersion"]),
           ("AlcoholMax = +0x23c + +0x240", 12, save["AlcoholMax"]),
           ("PersistentAlcoholMaxBonus", 2,
            save["PersistentAlcoholMaxBonus"]),
           ("Coins", 77, save["Coins"]), ("LP", 55, save["LP"]),
           ("ClearRoundIndex", 4, save["ClearRoundIndex"]),
           ("GameLevel", 3, save["GameLevel"]),
           ("SearchState.bInProgress", True,
            save["SearchState"]["bInProgress"]),
           ("SearchState.MaxSearchCount", 6,
            save["SearchState"]["MaxSearchCount"]),
           ("SearchState.RemainingSearchCount", 3,
            save["SearchState"]["RemainingSearchCount"]),
           ("SoulWriteCalled", True, save["SoulWriteCalled"]),
           ("AcquiredSoulCounts written", {"SOUL_A": 2},
            save["AcquiredSoulCounts"]),
           ("OwnedKeyItemIDs filtered by soul+0xe8", ["KEY_SILVER"],
            save["OwnedKeyItemIDs"]),
           ("RecentAcquiredSoulIDs", ["SOUL_A"],
            save["RecentAcquiredSoulIDs"])])
    # copy-assign deep copy
    src = copy_search_state(ss_src)
    dstc = copy_search_state(src)
    dstc["SoulAssignments"][0]["SoulID"] = "MUTATED"
    dstc["RabbitAssignments"][0]["MemoID"] = "MUTATED"
    v.add("save_flow", "copy_assign_deep",
          "0x144e04cb0 deep copies arrays (mutating dst leaves src)",
          [("src soul intact", "SOUL_A", src["SoulAssignments"][0]["SoulID"]),
           ("src rabbit intact", "Memo000",
            src["RabbitAssignments"][0]["MemoID"]),
           ("dst scalar copied", True, dstc["bFamRoomDocumentsRead"]),
           ("dst 0x49 copied", False, dstc["bBarDrinkUsed"])])
    # move-assign steals and clears source
    srcm = copy_search_state(ss_src)
    dstm = move_search_state(srcm)
    v.add("save_flow", "move_assign_clears_source",
          "0x144e04bc0 moves arrays and zeroes source",
          [("dst list", ss_src["SoulAssignments"],
            dstm["SoulAssignments"]),
           ("dst rabbit list", ss_src["RabbitAssignments"],
            dstm["RabbitAssignments"]),
           ("src soul list empty", [], srcm["SoulAssignments"]),
           ("src bInProgress false", False, srcm["bInProgress"]),
           ("src RabbitSpotName none", None, srcm["RabbitSpotName"])])
    # Scan names
    v.add("save_flow", "function_anchors_and_extents",
          "function anchors/extents decoded from shipping exe",
          [("ReadFromSaveData size", 1474,
            funcs["BCS_SoulSubsystem::ReadFromSaveData"]["size"]),
           ("WriteToSaveData size", 677,
            funcs["BCS_SoulSubsystem::WriteToSaveData"]["size"]),
           ("CanResumeFromSave size", 55,
            funcs["BCS_SearchModeSubsystem::CanResumeFromSave"]["size"]),
           ("ResumeFromSave size", 1103,
            funcs["BCS_SearchModeSubsystem::ResumeFromSave"]["size"]),
           ("ReduceSearchCount size", 101,
            funcs["BCS_SearchModeSubsystem::ReduceSearchCount"]["size"]),
           ("ForceEndSearch size", 95,
            funcs["BCS_SearchModeSubsystem::ForceEndSearch"]["size"]),
           ("SnapshotStateToSave size", 888,
            funcs["SearchMode::SnapshotStateToSave"]["size"]),
           ("SaveProfile size", 1294,
            funcs["PlayerProgress::SaveProfile"]["size"]),
           ("CopyAssign size", 324,
            funcs["SearchSaveState::CopyAssign"]["size"]),
           ("MoveAssign size", 235,
            funcs["SearchSaveState::MoveAssign"]["size"]),
           ("MarkRabbitMemoAcquiredImpl size", 289,
            funcs["Progress::MarkRabbitMemoAcquiredImpl"]["size"]),
           ("MarkTipAcquiredImpl size", 292,
            funcs["Progress::MarkTipAcquiredImpl"]["size"]),
           ("NotifyTipAcquiredOnce size", 47,
            funcs["Progress::NotifyTipAcquiredOnce"]["size"])])

    # ---- G8 soul_read ----------------------------------------------------
    sv = {
        "AcquiredSoulCounts": {"A": 1, "B": 3},
        "OwnedKeyItemIDs": ["K1", "K2"], "EverAcquiredKeyItemIDs": ["K1"],
        "PendingNextRoundSoulIDs": ["P1"],
        "RecentAcquiredSoulIDs": ["R1", "R2", "R3", "R4", "R5", "R6", "R7"],
    }
    t = soul_read_save(sv)
    v.add("soul_read", "soul_read_full_and_recent_cap",
          "0x144e31ec0 maps 0x1f0/0x240/0x250/0x260/0x270 and caps recent "
          "to last 5",
          [("map", {"A": 1, "B": 3}, t["map_78"]),
           ("owned", ["K1", "K2"], t["arr_c8"]),
           ("ever", ["K1"], t["arr_d8"]),
           ("pending", ["P1"], t["arr_108"]),
           ("recent capped", ["R3", "R4", "R5", "R6", "R7"],
            t["arr_118"]),
           ("recent count", 5, len(t["arr_118"]))])
    t = soul_read_save({"RecentAcquiredSoulIDs": ["R1", "R2", "R3",
                                                 "R4", "R5"]})
    v.add("soul_read", "soul_read_recent_exactly_five",
          "exactly 5 recent entries untouched",
          [("recent", ["R1", "R2", "R3", "R4", "R5"], t["arr_118"])])
    t = soul_read_save({})
    v.add("soul_read", "soul_read_defaults",
          "missing arrays -> empty transient defaults",
          [("map", {}, t["map_78"]), ("owned", [], t["arr_c8"]),
           ("ever", [], t["arr_d8"]), ("pending", [], t["arr_108"]),
           ("recent", [], t["arr_118"])])

    # ---- G9 soul_write ---------------------------------------------------
    soul = {
        "map_78": {"A": 4}, "arr_c8": ["KEEP", "DROP"],
        "set_e8": ["DROP"], "arr_d8": ["KEEP", "DROP"],
        "arr_108": ["P2"], "arr_118": ["R9"],
    }
    save_out = soul_write_save(soul, {"Coins": 1, "OwnedKeyItemIDs": ["OLD"]})
    v.add("soul_write", "soul_write_mapping",
          "0x144e35e90 writes 0x1f0/0x240(filtered)/0x250/0x260/0x270",
          [("AcquiredSoulCounts", {"A": 4},
            save_out["AcquiredSoulCounts"]),
           ("OwnedKeyItemIDs keeps keys absent from soul+0xe8", ["KEEP"],
            save_out["OwnedKeyItemIDs"]),
           ("EverAcquiredKeyItemIDs", ["KEEP", "DROP"],
            save_out["EverAcquiredKeyItemIDs"]),
           ("PendingNextRoundSoulIDs", ["P2"],
            save_out["PendingNextRoundSoulIDs"]),
           ("RecentAcquiredSoulIDs", ["R9"],
            save_out["RecentAcquiredSoulIDs"]),
           ("other save fields kept", 1, save_out["Coins"])])
    v.add("soul_write", "soul_write_null_save",
          "null save -> no-op, returns None",
          [("result", None, soul_write_save(soul, None))])
    # independence
    s_save = soul_write_save(soul, {})
    soul["arr_c8"].append("LATER")
    soul["map_78"]["A"] = 99
    v.add("soul_write", "soul_write_copies_independent",
          "written save arrays/maps are copies, not aliases",
          [("owned unchanged", ["KEEP"], s_save["OwnedKeyItemIDs"]),
           ("map unchanged", {"A": 4}, s_save["AcquiredSoulCounts"])])

    # ---- G10 tips / memo -------------------------------------------------
    v.add("tips", "has_tip_direct",
          "HasTip true if key present in AcquiredTipIDs",
          [("direct", True, has_tip({"AcquiredTipIDs": ["Tip05"]},
                                    "Tip05")),
           ("absent unrelated", False, has_tip(
               {"AcquiredTipIDs": ["Tip05"], "bHasAcquiredRabbitMemo": True},
               "Tip06"))])
    v.add("tips", "has_tip_memo_aliases",
          "Memo000/RabbitMemo equivalence via either alias or legacy bool",
          [("Memo000 by Memo000", True, has_tip(
              {"AcquiredTipIDs": ["Memo000"]}, "Memo000")),
           ("Memo000 by RabbitMemo", True, has_tip(
               {"AcquiredTipIDs": ["RabbitMemo"]}, "Memo000")),
           ("Memo000 by legacy bool", True, has_tip(
               {"AcquiredTipIDs": [], "bHasAcquiredRabbitMemo": True},
               "Memo000")),
           ("RabbitMemo by Memo000", True, has_tip(
               {"AcquiredTipIDs": ["Memo000"]}, "RabbitMemo")),
           ("RabbitMemo by legacy bool", True, has_tip(
               {"AcquiredTipIDs": [], "bHasAcquiredRabbitMemo": True},
               "RabbitMemo")),
           ("Memo000 absent", False, has_tip(
               {"AcquiredTipIDs": ["Other"]}, "Memo000")),
           ("None key", False, has_tip({"AcquiredTipIDs": ["Memo000"]},
                                       None))])
    m = mark_tip({}, "RabbitMemo", False)
    v.add("tips", "mark_tip_alias_canonicalizes",
          "MarkTipAcquired('RabbitMemo') appends 'Memo000' and notifies once",
          [("result", True, m["result"]),
           ("appended canonical key", "Memo000", m["appended"]),
           ("list", ["Memo000"], m["save"]["AcquiredTipIDs"]),
           ("broadcast first time", True, m["broadcast"]),
           ("notify flag set", True, m["notify_flag"])])
    m2 = mark_tip(m["save"], "Memo000", m["notify_flag"])
    v.add("tips", "mark_tip_idempotent",
          "second MarkTipAcquired/MarkRabbitMemo returns false, no append/"
          "broadcast",
          [("result", False, m2["result"]),
           ("list", ["Memo000"], m2["save"]["AcquiredTipIDs"]),
           ("no broadcast", False, m2["broadcast"]),
           ("appended none", None, m2["appended"])])
    ml = mark_tip({"AcquiredTipIDs": [], "bHasAcquiredRabbitMemo": True},
                  "Memo000", False)
    v.add("tips", "mark_tip_legacy_bool_blocks_append",
          "legacy bool already satisfies HasTip -> Mark returns false",
          [("result", False, ml["result"]),
           ("list empty", [], ml["save"]["AcquiredTipIDs"]),
           ("no broadcast", False, ml["broadcast"])])
    mr = mark_tip({"AcquiredTipIDs": []}, "Memo000", False)
    v.add("tips", "mark_rabbit_memo_uses_memo000",
          "MarkRabbitMemoAcquired appends Memo000 (0x148b00408) and notifies",
          [("result", True, mr["result"]),
           ("list", ["Memo000"], mr["save"]["AcquiredTipIDs"]),
           ("broadcast", True, mr["broadcast"])])
    mn = mark_tip({}, None, False)
    v.add("tips", "mark_tip_none",
          "null key -> false, nothing appended",
          [("result", False, mn["result"]),
           ("list", [], mn["save"].get("AcquiredTipIDs", []))])
    v.add("tips", "has_memo_thunk_global",
          "0x144e0bda0 loads Memo000 FName global 0x148b00408 and jumps "
          "0x144e0bdb0",
          [("loads global", "0x148b00408",
            globals_["HasAcquiredRabbitMemoThunk"]["loads_global"]),
           ("jmp target", "0x144e0bdb0",
            globals_["HasAcquiredRabbitMemoThunk"]["jmp_target"])])
    recs = [
        {"rabbit": "R_A", "memo_id": None, "bFound": 1},
        {"rabbit": "R_B", "memo_id": "Memo777", "bFound": 0},
    ]
    v.add("tips", "rabbit_has_memo_live_records",
          "RabbitHasMemo condition 0x144d92640 is a live record scan, not "
          "the profile flag",
          [("found rabbit R_A (already bFound=1) -> None", None,
            rabbit_has_memo_live(recs, "R_A")),
           ("unfound rabbit R_B -> memo id", "Memo777",
            rabbit_has_memo_live(recs, "R_B")),
           ("null rabbit -> None", None,
            rabbit_has_memo_live(recs, None))])
    v.add("tips", "rabbit_memo_global_literals",
          "FName globals Memo000 / RabbitMemo verified from init functions "
          "and UTF-16 literals",
          [("Memo000 global", "0x148b00408",
            globals_["Memo000"]["fname_global"]),
           ("Memo000 literal_va", "0x14792c3b8",
            globals_["Memo000"]["literal_va"]),
           ("RabbitMemo global", "0x148b00400",
            globals_["RabbitMemo"]["fname_global"]),
           ("RabbitMemo literal_va", "0x14792c340",
            globals_["RabbitMemo"]["literal_va"]),
           ("distinct globals", True,
            globals_["Memo000"]["fname_global"]
            != globals_["RabbitMemo"]["fname_global"])])

    # ---- G11 CS_EVENT_060 / DemoBuild ------------------------------------
    db = demobuild["condition_result"]
    v.add("cs_event_060", "demobuild_stub_bytes",
          "DemoBuild condition wrapper jumps to xor al,al; ret (false)",
          [("wrapper bytes", "e9fbf66effcccccc", demobuild["wrapper_bytes"]),
           ("target", "0x144480680", demobuild["target_va"]),
           ("stub bytes", "32c0c3cccccccccc", demobuild["stub_bytes"]),
           ("result", False, db)])
    v.add("cs_event_060", "confirm_finish_case0_unreachable",
          "case 0 gate DemoBuild AND HasKey(KEY_GOLD) is always false since "
          "DemoBuild stub returns false",
          [("no key", False, confirm_finish_branch0(False, db)),
           ("key gold present", False, confirm_finish_branch0(True, db)),
           ("hypothetical demobuild true+key", True,
            confirm_finish_branch0(True, True))])
    v.add("cs_event_060", "cs_event_strings_absent_from_exe",
          "CS_EVENT_060_00 and CS_EVENT_060_01 absent from exe (ASCII and "
          "UTF-16LE)",
          [("CS_EVENT_060_00 ascii", 0,
            scans["strings"]["CS_EVENT_060_00"]["ascii"]),
           ("CS_EVENT_060_00 utf16", 0,
            scans["strings"]["CS_EVENT_060_00"]["utf16le"]),
           ("CS_EVENT_060_01 ascii", 0,
            scans["strings"]["CS_EVENT_060_01"]["ascii"]),
           ("CS_EVENT_060_01 utf16", 0,
            scans["strings"]["CS_EVENT_060_01"]["utf16le"])])

    # ---- G12 rabbit reward script (BP facts from agent-2 / search_mode.md) -
    v.add("u05_rabbit", "cs_search_rabbit_no_once_gate",
          "CS_Search_Rabbit adds +50 coin per execution; memo popup only "
          "NOT ChallengeMode AND RabbitHasMemo",
          [("3 execs, normal, has memo",
            {"coin": 150, "memo_popups": 3},
            cs_search_rabbit_script(3, False, True)),
           ("2 execs, challenge, has memo",
            {"coin": 100, "memo_popups": 0},
            cs_search_rabbit_script(2, True, True)),
           ("1 exec, normal, no memo",
            {"coin": 50, "memo_popups": 0},
            cs_search_rabbit_script(1, False, False))])

    # ---- G13 U03 assets --------------------------------------------------
    ip = json.loads((ROOT / "analysis/gameplay/extracted/data/"
                     "interact_points.json").read_text(encoding="utf-8"))
    so = json.loads((ROOT / "analysis/gameplay/extracted/data/"
                     "souls.json").read_text(encoding="utf-8"))
    ip_assets = ip["assets"]
    spot_ids = sorted(a["properties"]["SpotID"].split("::")[-1]
                      for a in ip_assets)
    appear_on_ip = {a["name"]: a["properties"]["AppearOn"]
                    for a in ip_assets if "AppearOn" in a["properties"]}
    v.add("u03_assets", "u03_interact_points",
          "14 BCS_InteractPointDataAsset spot ids; explicit AppearOn only "
          "BookPile=Win",
          [("asset count", 14, len(ip_assets)),
           ("spot count", 14, len(spot_ids)),
           ("spot ids", sorted([
               "BackRoomDoor", "BarPainting", "BookPile", "DoorToBar",
               "DoorToToilet", "FamRoomDocuments", "FamRoomDoorInside",
               "FamRoomMemo", "FamRoomPainting", "KeyItemSpot00",
               "KeyItemSpot01", "SpecialPoint00", "Stool",
               "ToiletPainting"]), spot_ids),
           ("AppearOn map", {"DA_InteractPoint_BookPile":
                             "EBCS_SoulSearchResult::Win"}, appear_on_ip)])
    soul_assets = so["assets"]
    appear_on_so = sorted(a["name"] for a in soul_assets
                          if "AppearOn" in a["properties"])
    guaranteed = sorted(a["name"] for a in soul_assets
                        if a["properties"].get("bGuaranteedWhenAvailable"))
    fixed = {a["name"]: a["properties"]["FixedSpotCandidates"]
             for a in soul_assets if "FixedSpotCandidates" in a["properties"]}
    acq_scripts = {a["name"]: a["properties"]["AcquireScript"]["asset"]
                   for a in soul_assets if "AcquireScript" in a["properties"]}
    v.add("u03_assets", "u03_souls_guaranteed_and_scripts",
          "54 soul assets; Ice01-03 appear on Lose; guaranteed set and "
          "fixed spots/acquire scripts",
          [("asset count", 54, len(soul_assets)),
           ("AppearOn == Lose only Ice01-03",
            ["DA_Soul_Unique_Ice01", "DA_Soul_Unique_Ice02",
             "DA_Soul_Unique_Ice03"], appear_on_so),
           ("all AppearOn are Lose", True,
            all(a["properties"]["AppearOn"]
                == "EBCS_SoulSearchResult::Lose"
                for a in soul_assets if "AppearOn" in a["properties"])),
           ("guaranteed set", [
               "DA_Soul_Special_Gold01", "DA_Soul_Special_Silver01",
               "DA_Soul_Unique_Ice01", "DA_Soul_Unique_Ice02",
               "DA_Soul_Unique_Ice03"], guaranteed),
           ("fixed spots map", {
               "DA_Soul_Special_Gold01":
                   ["EBCS_SearchModeInteractPointID::WallMirror"],
               "DA_Soul_Special_Silver01":
                   ["EBCS_SearchModeInteractPointID::WallMirror"],
               "DA_Soul_Unique_Ice01":
                   ["EBCS_SearchModeInteractPointID::ToiletMirror"],
               "DA_Soul_Unique_Ice02":
                   ["EBCS_SearchModeInteractPointID::ToiletMirror"],
               "DA_Soul_Unique_Ice03":
                   ["EBCS_SearchModeInteractPointID::ToiletMirror"],
           }, fixed),
           ("acquire scripts", {
               "DA_Soul_Special_Gold01":
                   "/Game/Bacchus/EventScript/Search/CS_Search_GetKey_Gold",
               "DA_Soul_Special_Silver01":
                   "/Game/Bacchus/EventScript/Search/CS_Search_GetKey_Silver",
           }, acq_scripts)])
    cat_count = sum(1 for a in soul_assets if "Category" in a["properties"])
    v.add("u03_assets", "u03_souls_categories",
          "Category enum strings present on 43 assets; numeric enum values "
          "not present in cooked JSON (blocker)",
          [("assets with Category", 43, cat_count),
           ("categories are enum names only", True, all(
               a["properties"]["Category"].startswith("EBCS_SoulCategory::")
               for a in soul_assets if "Category" in a["properties"]))])
    return v


# --------------------------------------------------------------------------
# Document assembly
# --------------------------------------------------------------------------
def compute(exe_path):
    pe = PE(exe_path)
    if pe.size != EXE_SIZE or pe.sha256 != EXE_SHA256:
        raise ValueError(
            f"unexpected exe size/sha256: {pe.size} {pe.sha256}")
    if pe.image_base != 0x140000000:
        raise ValueError(f"unexpected image base {pe.image_base:#x}")
    layout = build_layout(pe)
    funcs = build_functions(pe)
    globals_ = {
        "Memo000": decode_global_init(
            pe, "Memo000", 0x1411062D0, 0x148B00408, 0x14792C3B8,
            0x14792C3B8),
        "RabbitMemo": decode_global_init(
            pe, "RabbitMemo", 0x1411064F0, 0x148B00400, 0x14792C340,
            0x14792C340),
        "HasAcquiredRabbitMemoThunk": decode_thunk_0bda0(pe),
    }
    demobuild = decode_demobuild(pe)
    strings = {}
    for s in ("Memo000", "RabbitMemo", "CS_EVENT_060_00", "CS_EVENT_060_01"):
        strings[s] = {
            "ascii": pe.data.count(s.encode("ascii")),
            "utf16le": pe.data.count(s.encode("utf-16le")),
        }
    fallback = pe.utf16z(0x146922A20, 16)
    scans = {
        "strings": strings,
        "fallback_fname_literal_candidate_va": "0x146922a20",
        "fallback_fname_literal_utf16": fallback,
    }
    vec = build_vectors(layout, funcs, globals_, demobuild, scans, fallback)
    if vec.failed:
        bad = [it["id"] for it in vec.items
               if not it["pass"]]
        raise ValueError(f"vector failures: {bad}")
    doc = {
        "schema": "p41_agent48_save_layout_v1",
        "generated_by": "tools/rev/p41_agent48_save_layout.py",
        "exe": {
            "path_basename":
                "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "size": pe.size, "sha256": pe.sha256,
            "image_base": f"{pe.image_base:#x}",
        },
        "confidence": {
            "descriptors": "confirmed (decoded from shipping exe property "
                           "descriptor arrays; bool offsets from setter "
                           "thunks)",
            "function_semantics": "confirmed static decode + pure-Python "
                                  "model vectors; cross-checked against "
                                  "peer Unicorn vectors where noted",
            "writer_candidates": "hypothesis where kind=candidate",
        },
        "layout": layout,
        "functions": funcs,
        "globals": globals_,
        "scans": scans,
        "demobuild": demobuild,
        "u03_blockers": [
            {"id": "u03_enum_numeric_values",
             "status": "blocker",
             "detail": "Cooked JSON encodes EBCS_SearchModeInteractPointID / "
                       "EBCS_SoulCategory / EBCS_SoulSearchResult as enum "
                       "names only; numeric values were not located in "
                       "analysis/gameplay/*.json. Name-level mapping is "
                       "verified; numeric mapping needs enum metadata from "
                       "the exe or a runtime capture."},
            {"id": "u03_spot_da_vs_searchmode_enum",
             "status": "note",
             "detail": "interact_points.json has 14 BCS_InteractPointDataAsset "
                       "spot ids; search_mode.md spot table additionally lists "
                       "search-mode spot ids (WallMirror, ToiletMirror, "
                       "PaintingLeft, PaintingRight, ...) used only by soul "
                       "FixedSpotCandidates and the SearchMode spot table "
                       "(SnapshotStateToSave 0x144e20ec0 maps byte indexes "
                       "through a 0x144d10460 table), not by DA assets."},
        ],
        "vectors": {
            "summary": {
                "groups": sorted({it["group"] for it in vec.items}),
                "vectors": len(vec.items),
                "assertions": vec.assert_count,
                "failed": vec.failed,
            },
            "items": vec.items,
        },
    }
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    if not args.write and not args.check:
        ap.error("specify --write or --check")
    if args.write:
        if not Path(args.exe).exists():
            print(f"ERROR: original exe not found: {args.exe}")
            return 2
        doc = compute(args.exe)
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(doc, indent=1, sort_keys=False) + "\n"
        OUT_JSON.write_text(text, encoding="utf-8", newline="\n")
        s = doc["vectors"]["summary"]
        print(f"WROTE {OUT_JSON.relative_to(ROOT)} "
              f"({len(text.encode('utf-8'))} bytes)")
        print(f"  exe size={doc['exe']['size']} sha256={doc['exe']['sha256']}")
        print(f"  layout: " + ", ".join(
            f"{k}={v['entry_count']}({v['real_field_count']} fields)"
            for k, v in doc["layout"].items()))
        print(f"  functions={len(doc['functions'])} "
              f"vectors={s['vectors']} assertions={s['assertions']} "
              f"failed={s['failed']}")
        print(f"  groups={','.join(s['groups'])}")
        return 0 if s["failed"] == 0 else 1
    # --check
    if not OUT_JSON.exists():
        print(f"ERROR: missing {OUT_JSON}; run --write")
        return 2
    committed = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    summary = committed["vectors"]["summary"]
    if summary["failed"] != 0:
        print(f"CHECK FAIL: committed vectors failed={summary['failed']}")
        return 1
    if not all(it["pass"] for it in committed["vectors"]["items"]):
        print("CHECK FAIL: a committed vector has pass=false")
        return 1
    if Path(args.exe).exists():
        regen = compute(args.exe)
        if regen != committed:
            print("CHECK FAIL: regenerated JSON differs from committed file")
            return 1
        print(f"CHECK PASS: exe verified ({regen['exe']['size']} bytes, "
              f"sha256 {regen['exe']['sha256']})")
    else:
        print("CHECK PASS (offline): exe not present; committed JSON "
              "structure/vectors validated")
    print(f"  layout tables: " + ", ".join(
        f"{k}:{v['entry_count']} entries/{v['real_field_count']} fields"
        for k, v in committed["layout"].items()))
    print(f"  functions anchored: {len(committed['functions'])}")
    print(f"  vectors={summary['vectors']} groups={len(summary['groups'])} "
          f"assertions={summary['assertions']} failed={summary['failed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
