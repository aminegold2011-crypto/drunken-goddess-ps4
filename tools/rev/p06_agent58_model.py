"""Deterministic model of the search/collection profile-persistence slice.

Recovered from the shipping UE 5.8 executable
``PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`` (SHA-256
``9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082``).
The functions and offsets below were read from the shipping executable; see
``docs/rev/p06_agent58_persistence.md`` and
``analysis/rev/p06_agent58_persistence.json`` for the static evidence.

This module deliberately models only the persistence logic in the
``BCS_SearchModeSubsystem`` / ``BCS_SoulSubsystem`` / ``BCS_SaveGame`` slice:

* ``BCS_SearchModeSubsystem::SnapshotStateToSave`` (0x144e20ec0)
* ``BCS_SoulSubsystem::WriteToSaveData`` (0x144e35e90)
* ``BCS_SoulSubsystem::ReadFromSaveData`` (0x144e31ec0)
* ``BCS_SoulSubsystem::GetSearchAssignments`` (0x144e2de00) and
  ``ConvertSearchAssignments`` (0x144e2cc20)
* ``FilterSavedAssignments`` (0x144e2b930) and
  ``ApplySavedAssignments`` (0x144e357c0)
* ``SaveProfile`` version write + snapshot gate (0x144e06510)
* ``CanResumeFromSave`` (0x144e181a0) / ``ResumeFromSave`` gates (0x144e1e040)
* the legacy and v0x0e+ branches of the saved rabbit-assignment restore
  (0x144e16ae0)

FName values are modeled as their string names (or ``None`` for the zero /
``NAME_None`` qword). In the shipping binary an FName is an 8-byte interned
name handle; persistence compares the 8-byte handle, while the snapshot and
restore paths resolve it through the enum table. Using the resolved name in
this host model preserves the comparisons and lookup behavior without baking
in a process-local FName index table. One legacy rabbit path reads a
process-wide FName from the uninitialized ``.data`` tail at 0x148b00408; its
value is not present in the image, so the model represents it with the
explicit sentinel ``LEGACY_GLOBAL_MEMO_FNAME``.

The native ``SnapshotStateToSave``, ``WriteToSaveData`` and
``ReadFromSaveData`` return ``void``; their Python counterparts return a bool
as a host-side convenience (e.g. ``False`` when the early snapshot guard
fires or the save pointer is null).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Version and layout constants
# ---------------------------------------------------------------------------

SAVE_DATA_VERSION = 0x13  # SaveProfile writes 0x13 at SaveGame+0x28
MIN_RESUME_SAVE_VERSION = 7  # cmp dword [save+0x28], 7 / jl reject
MIN_RABBIT_ASSIGNMENTS_VERSION = 0x0E  # cmp dword [save+0x28], 0xe / jl legacy

SAVE_GAME_SIZE = 0x2D0
SEARCH_SAVE_STATE_SIZE = 0x50
SOUL_ASSIGNMENT_SAVED_STRIDE = 0x10  # {FName SpotName, FName SoulID}
RABBIT_ASSIGNMENT_SAVED_STRIDE = 0x14  # {FName SpotName, FName MemoID, bool bFound}
SEARCH_ASSIGNMENT_RUNTIME_STRIDE = 0x0C  # {byte Slot, FName SoulID}
RABBIT_ASSIGNMENT_RUNTIME_STRIDE = 0x20  # {byte Slot, FName MemoID, FName Extra, bool bFound}
SPARSE_MAP_ELEMENT_STRIDE = 0x14  # {FName Key, int32 Value, ...}
SAVE_ACQUIRED_MAP_SIZE = 0x50
SOUL_ACQUIRED_MAP_SIZE = 0x50
RECENT_ACQUIRED_CAP = 5

# Offsets inside BCS_SaveGame (descriptor array @0x1478e05b0 and disassembly).
SAVE_OFF_SAVE_DATA_VERSION = 0x28
SAVE_OFF_LAST_SAVED_TIME = 0x1E8
SAVE_OFF_ACQUIRED_SOUL_COUNTS = 0x1F0
SAVE_OFF_OWNED_KEY_ITEM_IDS = 0x240
SAVE_OFF_EVER_ACQUIRED_KEY_ITEM_IDS = 0x250
SAVE_OFF_PENDING_NEXT_ROUND_SOUL_IDS = 0x260
SAVE_OFF_RECENT_ACQUIRED_SOUL_IDS = 0x270
SAVE_OFF_SEARCH_STATE = 0x280
SAVE_OFF_SEARCH_STATE_BINPROGRESS = 0x280  # SearchState+0x00
SAVE_OFF_SEARCH_STATE_BWIN = 0x281  # SearchState+0x01
SAVE_OFF_SEARCH_STATE_PLAYER_ALCOHOL = 0x284  # SearchState+0x04
SAVE_OFF_SEARCH_STATE_FAM_ALCOHOL = 0x288  # SearchState+0x08
SAVE_OFF_SEARCH_STATE_REMAINING = 0x28C  # SearchState+0x0c
SAVE_OFF_SEARCH_STATE_MAX = 0x290  # SearchState+0x10
SAVE_OFF_SEARCH_STATE_SOUL_ASSIGNMENTS = 0x298  # SearchState+0x18
SAVE_OFF_SEARCH_STATE_SOUL_ASSIGNMENTS_COUNT = 0x2A0
SAVE_OFF_SEARCH_STATE_RABBIT_SPOT_NAME = 0x2A8  # SearchState+0x28
SAVE_OFF_SEARCH_STATE_BRABBIT_FOUND = 0x2B0  # SearchState+0x30
SAVE_OFF_SEARCH_STATE_RABBIT_ASSIGNMENTS = 0x2B8  # SearchState+0x38
SAVE_OFF_SEARCH_STATE_RABBIT_ASSIGNMENTS_COUNT = 0x2C0
SAVE_OFF_SEARCH_STATE_FAM_DOCS_READ = 0x2C8  # SearchState+0x48
SAVE_OFF_SEARCH_STATE_BAR_DRINK_USED = 0x2C9  # SearchState+0x49

# Offsets inside BCS_SearchSaveState (descriptor array @0x1478dd960 + disasm).
SEARCH_STATE_OFF_BINPROGRESS = 0x00
SEARCH_STATE_OFF_BWIN = 0x01
SEARCH_STATE_OFF_PLAYER_ALCOHOL = 0x04
SEARCH_STATE_OFF_FAM_ALCOHOL = 0x08
SEARCH_STATE_OFF_REMAINING = 0x0C
SEARCH_STATE_OFF_MAX = 0x10
SEARCH_STATE_OFF_SOUL_ASSIGNMENTS = 0x18
SEARCH_STATE_OFF_RABBIT_SPOT_NAME = 0x28
SEARCH_STATE_OFF_BRABBIT_FOUND = 0x30
SEARCH_STATE_OFF_RABBIT_ASSIGNMENTS = 0x38
SEARCH_STATE_OFF_FAM_DOCS_READ = 0x48
SEARCH_STATE_OFF_BAR_DRINK_USED = 0x49

# Runtime offsets (used by the static probe and documentation).
SEARCH_MODE_OFF_BWIN = 0x70
SEARCH_MODE_OFF_MAX = 0x74
SEARCH_MODE_OFF_REMAINING = 0x78
SEARCH_MODE_OFF_SNAPSHOT_BLOCKED = 0x1F1
SEARCH_MODE_OFF_FLAG_1F0 = 0x1F0
SEARCH_MODE_OFF_FLAG_1F2 = 0x1F2
SEARCH_MODE_OFF_RABBIT_SPOT_SLOT = 0x1F3
SEARCH_MODE_OFF_BRABBIT_FOUND = 0x1FC
SEARCH_MODE_OFF_RABBIT_ASSIGNMENTS = 0x200
SEARCH_MODE_OFF_RABBIT_ASSIGNMENTS_COUNT = 0x208
SEARCH_MODE_OFF_FAM_DOCS_READ = 0x211
SEARCH_MODE_OFF_BAR_DRINK_USED = 0x212
SEARCH_MODE_OFF_ALCOHOL_OVERRIDE = 0x213
SEARCH_MODE_OFF_OVERRIDE_PLAYER_ALCOHOL = 0x218
SEARCH_MODE_OFF_OVERRIDE_FAM_ALCOHOL = 0x21C
SEARCH_MODE_OFF_C8 = 0xC8

SOUL_OFF_ACQUIRED_SOUL_COUNTS = 0x78
SOUL_OFF_ACQUIRED_SOUL_COUNTS_COUNT = 0x80
SOUL_OFF_OWNED_KEY_ITEM_IDS = 0xC8
SOUL_OFF_EVER_ACQUIRED_KEY_ITEM_IDS = 0xD8
SOUL_OFF_KEY_ITEMS_RETURNED_THIS_WIN = 0xE8
SOUL_OFF_KEY_ITEMS_RETURNED_THIS_WIN_COUNT = 0xF0
SOUL_OFF_KEY_ITEMS_SPIT_THIS_WIN = 0xF8
SOUL_OFF_KEY_ITEMS_SPIT_THIS_WIN_COUNT = 0x100
SOUL_OFF_PENDING_NEXT_ROUND_SOUL_IDS = 0x108
SOUL_OFF_RECENT_ACQUIRED_SOUL_IDS = 0x118
SOUL_OFF_QWORD_128 = 0x128
SOUL_OFF_POINTER_130 = 0x130
SOUL_OFF_SEARCH_ASSIGNMENTS = 0x140
SOUL_OFF_SEARCH_ASSIGNMENTS_COUNT = 0x148
SOUL_OFF_SEARCH_ASSIGNMENTS_MAX = 0x14C
SOUL_OFF_SEARCH_ASSIGNMENTS_BITSET = 0x150
SOUL_OFF_SEARCH_ASSIGNMENTS_BITSET_PTR = 0x160
SOUL_OFF_SEARCH_ASSIGNMENTS_BOUND = 0x168
SOUL_OFF_FLAG_318 = 0x318
SOUL_OFF_FLAG_31A = 0x31A
SOUL_OFF_SOUL_LOOKUP_MAP = 0x320
SOUL_OFF_CACHE_STALE_3C0 = 0x3C0
SOUL_OFF_CACHE_VER_3C1 = 0x3C1

OWNER_OFF_SAVE_GAME = 0x3D8
OWNER_OFF_SEARCH_OWNER_1F0 = 0x1F0
OWNER_OFF_41C = 0x41C
OWNER_OFF_1B7 = 0x1B7

# Descriptor-backed layouts (name, offset, kind) for assertion/tests.
SEARCH_SAVE_STATE_LAYOUT: Tuple[Tuple[str, int, str], ...] = (
    ("bInProgress", SEARCH_STATE_OFF_BINPROGRESS, "bool"),
    ("bWin", SEARCH_STATE_OFF_BWIN, "bool"),
    ("PlayerAlcohol", SEARCH_STATE_OFF_PLAYER_ALCOHOL, "int32"),
    ("FamAlcohol", SEARCH_STATE_OFF_FAM_ALCOHOL, "int32"),
    ("RemainingSearchCount", SEARCH_STATE_OFF_REMAINING, "int32"),
    ("MaxSearchCount", SEARCH_STATE_OFF_MAX, "int32"),
    ("SoulAssignments", SEARCH_STATE_OFF_SOUL_ASSIGNMENTS, "TArray<SoulAssignment>"),
    ("RabbitSpotName", SEARCH_STATE_OFF_RABBIT_SPOT_NAME, "FName"),
    ("bRabbitFound", SEARCH_STATE_OFF_BRABBIT_FOUND, "bool"),
    ("RabbitAssignments", SEARCH_STATE_OFF_RABBIT_ASSIGNMENTS, "TArray<RabbitAssignment>"),
    ("bFamRoomDocumentsRead", SEARCH_STATE_OFF_FAM_DOCS_READ, "bool"),
    ("bBarDrinkUsed", SEARCH_STATE_OFF_BAR_DRINK_USED, "bool"),
)

SAVE_GAME_LAYOUT: Tuple[Tuple[str, int, str], ...] = (
    ("SaveDataVersion", SAVE_OFF_SAVE_DATA_VERSION, "int32"),
    ("LastSavedTime", SAVE_OFF_LAST_SAVED_TIME, "int64"),
    ("AcquiredSoulCounts", SAVE_OFF_ACQUIRED_SOUL_COUNTS, "TMap<FName,int32>"),
    ("OwnedKeyItemIDs", SAVE_OFF_OWNED_KEY_ITEM_IDS, "TArray<FName>"),
    ("EverAcquiredKeyItemIDs", SAVE_OFF_EVER_ACQUIRED_KEY_ITEM_IDS, "TArray<FName>"),
    ("PendingNextRoundSoulIDs", SAVE_OFF_PENDING_NEXT_ROUND_SOUL_IDS, "TArray<FName>"),
    ("RecentAcquiredSoulIDs", SAVE_OFF_RECENT_ACQUIRED_SOUL_IDS, "TArray<FName>"),
    ("SearchState", SAVE_OFF_SEARCH_STATE, "BCS_SearchSaveState"),
)

# FName model: a resolved interned name, or None for the zero / NAME_None handle.
FName = Optional[str]

# UTF-16 literal "Resume" at 0x14793cfe0, converted through 0x141304720 and
# stored into every restored runtime rabbit entry at +0x0c.
RESUME_EXTRA_FNAME = "Resume"
RESUME_EXTRA_LITERAL_VA = 0x14793CFE0

# Legacy rabbit restore (0x144e16d05) loads the MemoID qword from a
# process-wide FName at 0x148b00408 (uninitialized .data tail, no image
# bytes). The host model uses this clearly-labelled sentinel instead of
# inventing a name.
LEGACY_GLOBAL_MEMO_FNAME_VA = 0x148B00408
LEGACY_GLOBAL_MEMO_FNAME = "<global FName @0x148b00408>"


def fname_is_zero(fname: FName) -> bool:
    return fname is None


# ---------------------------------------------------------------------------
# Enum table model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EnumTable:
    """Model of the ``EBCS_SearchModeInteractPointID`` UEnum table.

    ``slot_to_name`` maps enum index bytes to display/enum names. The binary
    accessor ``0x144d10460`` returns a lazily created UEnum pointer; the lookup
    helper ``0x141415bd0(enum, out_string, byte_slot)`` scans the value array
    at ``enum+0x48`` / count ``enum+0x50`` and returns an empty string when no
    entry matches. ``0x1414168a0(enum, string, 0)`` maps a string back to an
    index, and ``0x141419a70(enum, index)`` tests index validity.
    """

    slot_to_name: Dict[int, str] = field(default_factory=dict)

    def name_for_slot(self, slot: int) -> FName:
        name = self.slot_to_name.get(int(slot) & 0xFF)
        if name is None or name == "":
            return None
        return name

    def index_of_name(self, name: FName) -> int:
        if name is None:
            return -1
        for slot, candidate in self.slot_to_name.items():
            if candidate == name:
                return int(slot)
        return -1

    def is_valid_index(self, index: int) -> bool:
        return index > 0 and index in self.slot_to_name and self.slot_to_name[index] != ""

    def lookup_slot(self, name: FName) -> int:
        """Return the enum index for a saved SpotName, or <= 0 when invalid.

        Mirrors: FName->string (0x1413126a0) -> enum string lookup
        (0x1414168a0) -> validity check (0x141419a70) plus the explicit
        nonzero slot check at 0x144e2ba0f..0x144e2ba17 and 0x144e16d7b..
        0x144e16d95.
        """
        index = self.index_of_name(name)
        if index + 1 <= 1:  # index == -1 or index == 0
            return index
        if not self.is_valid_index(index):
            return -1
        return index


# ---------------------------------------------------------------------------
# Saved structures
# ---------------------------------------------------------------------------


@dataclass
class SoulAssignment:
    """Element of BCS_SearchSaveState::SoulAssignments (stride 0x10)."""

    spot_name: FName = None
    soul_id: FName = None


@dataclass
class RabbitAssignment:
    """Element of BCS_SearchSaveState::RabbitAssignments (stride 0x14)."""

    spot_name: FName = None
    memo_id: FName = None
    found: bool = False


@dataclass
class SearchSaveState:
    """BCS_SearchSaveState object (0x50 bytes, descriptor @0x1478dd960)."""

    b_in_progress: bool = False
    b_win: bool = False
    player_alcohol: int = 0
    fam_alcohol: int = 0
    remaining_search_count: int = 0
    max_search_count: int = 0
    soul_assignments: List[SoulAssignment] = field(default_factory=list)
    rabbit_spot_name: FName = None
    b_rabbit_found: bool = False
    rabbit_assignments: List[RabbitAssignment] = field(default_factory=list)
    b_fam_room_documents_read: bool = False
    b_bar_drink_used: bool = False

    def copy(self) -> "SearchSaveState":
        return SearchSaveState(
            b_in_progress=self.b_in_progress,
            b_win=self.b_win,
            player_alcohol=self.player_alcohol,
            fam_alcohol=self.fam_alcohol,
            remaining_search_count=self.remaining_search_count,
            max_search_count=self.max_search_count,
            soul_assignments=[SoulAssignment(a.spot_name, a.soul_id) for a in self.soul_assignments],
            rabbit_spot_name=self.rabbit_spot_name,
            b_rabbit_found=self.b_rabbit_found,
            rabbit_assignments=[
                RabbitAssignment(a.spot_name, a.memo_id, a.found) for a in self.rabbit_assignments
            ],
            b_fam_room_documents_read=self.b_fam_room_documents_read,
            b_bar_drink_used=self.b_bar_drink_used,
        )


@dataclass
class SaveGame:
    """Subset of BCS_SaveGame (0x2d0 bytes, descriptor @0x1478e05b0)."""

    version: int = 0
    last_saved_time: int = 0
    acquired_soul_counts: Dict[FName, int] = field(default_factory=dict)
    owned_key_item_ids: List[FName] = field(default_factory=list)
    ever_acquired_key_item_ids: List[FName] = field(default_factory=list)
    pending_next_round_soul_ids: List[FName] = field(default_factory=list)
    recent_acquired_soul_ids: List[FName] = field(default_factory=list)
    search_state: SearchSaveState = field(default_factory=SearchSaveState)


# ---------------------------------------------------------------------------
# Runtime structures
# ---------------------------------------------------------------------------


@dataclass
class RuntimeRabbitAssignment:
    """Element of SearchModeSubsystem+0x200 (runtime stride 0x20)."""

    slot: int = 0
    memo_id: FName = None
    extra: FName = None
    found: bool = False


@dataclass
class SearchModeRuntime:
    """Fields of BCS_SearchModeSubsystem touched by the persistence slice."""

    b_win: bool = False  # +0x70
    max_search_count: int = 0  # +0x74
    remaining_search_count: int = 0  # +0x78
    snapshot_blocked: bool = False  # +0x1f1 (early-return byte)
    flag_1f0: bool = False  # +0x1f0
    flag_1f2: bool = False  # +0x1f2
    rabbit_spot_slot: int = 0  # +0x1f3
    b_rabbit_found: bool = False  # +0x1fc
    rabbit_assignments: List[RuntimeRabbitAssignment] = field(default_factory=list)
    b_fam_room_documents_read: bool = False  # +0x211
    b_bar_drink_used: bool = False  # +0x212
    alcohol_override: bool = False  # +0x213
    override_player_alcohol: int = 0  # +0x218
    override_fam_alcohol: int = 0  # +0x21c
    c8_flag: int = 0  # +0xc8
    owner_41c_flag: int = 0  # save-owner object +0x41c
    owner_1b7_flag: int = 0  # save-owner object +0x1b7


@dataclass
class SearchAssignment:
    """Runtime element of soul+0x140 (stride 0x14: byte slot, qword soulID)."""

    slot: int = 0
    soul_id: FName = None


@dataclass
class SoulRuntime:
    """Fields of BCS_SoulSubsystem touched by the persistence slice."""

    acquired_soul_counts: Dict[FName, int] = field(default_factory=dict)
    owned_key_item_ids: List[FName] = field(default_factory=list)
    ever_acquired_key_item_ids: List[FName] = field(default_factory=list)
    key_items_returned_this_win: List[FName] = field(default_factory=list)
    key_items_spit_this_win: List[FName] = field(default_factory=list)
    pending_next_round_soul_ids: List[FName] = field(default_factory=list)
    recent_acquired_soul_ids: List[FName] = field(default_factory=list)
    qword_128: int = 0
    pointer_130: Optional[object] = None
    search_assignments: List[SearchAssignment] = field(default_factory=list)
    flag_318: int = 0
    flag_31a: int = 0
    cache_stale_3c0: int = 0
    cache_version_3c1: int = 0


@dataclass
class AlcoholState:
    """Values reached through world -> 0x144d49b10 -> {+0xb0/+0xb8} containers.

    ``None`` means the container chain is absent, so that side is not written
    by SnapshotStateToSave (the previously stored int32 remains).
    """

    player_alcohol: Optional[int] = None
    fam_alcohol: Optional[int] = None


# ---------------------------------------------------------------------------
# SnapshotStateToSave (0x144e20ec0)
# ---------------------------------------------------------------------------


def snapshot_state_to_save(
    sm: SearchModeRuntime,
    save: SaveGame,
    *,
    soul: Optional[SoulRuntime] = None,
    enum_table: Optional[EnumTable] = None,
    alcohol: Optional[AlcoholState] = None,
) -> bool:
    """Model BCS_SearchModeSubsystem::SnapshotStateToSave(sm, save+0x280).

    The native function returns void and leaves ``save.search_state``
    untouched when the early-return guard ``byte[sm+0x1f1] != 0`` fires
    (0x144e20ed9..). As a host convenience this model returns ``False`` on
    that early return and ``True`` after writing the snapshot.

    Snapshot writes:
      * bInProgress=1, bWin, Remaining, Max;
      * RabbitSpotName = enum lookup of ``byte[sm+0x1f3]`` (empty lookup
        converts to a zero FName); bRabbitFound = ``byte[sm+0x1fc]``;
      * RabbitAssignments copied from runtime stride 0x20 (slot byte@0,
        MemoID@4, bFound@0x1c) to saved stride 0x14 (SpotName, MemoID,
        bFound), with SpotName resolved through the enum;
      * bFamRoomDocumentsRead = ``byte[sm+0x211]`` and bBarDrinkUsed =
        ``byte[sm+0x212]``;
      * alcohol: if ``byte[sm+0x213]`` != 0 both ints come from
        sm+0x218/+0x21c; otherwise the player and family values are each
        read independently when the world/alcohol containers are present,
        leaving the previously stored int32 in place for an absent side;
      * SoulAssignments: replaced only when the soul getter
        (0x144e0b870) returns non-null, using GetSearchAssignments +
        ConvertSearchAssignments.
    """
    if sm.snapshot_blocked:
        return False

    state = save.search_state
    state.b_in_progress = True
    state.b_win = sm.b_win
    state.remaining_search_count = sm.remaining_search_count
    state.max_search_count = sm.max_search_count

    if sm.rabbit_spot_slot != 0 and enum_table is not None:
        state.rabbit_spot_name = enum_table.name_for_slot(sm.rabbit_spot_slot)
    else:
        state.rabbit_spot_name = None
    state.b_rabbit_found = sm.b_rabbit_found

    converted_rabbits: List[RabbitAssignment] = []
    for entry in sm.rabbit_assignments:
        if enum_table is not None:
            spot_name = enum_table.name_for_slot(entry.slot)
        else:
            spot_name = None
        converted_rabbits.append(
            RabbitAssignment(spot_name=spot_name, memo_id=entry.memo_id, found=entry.found)
        )
    state.rabbit_assignments = converted_rabbits

    state.b_fam_room_documents_read = sm.b_fam_room_documents_read
    state.b_bar_drink_used = sm.b_bar_drink_used

    if sm.alcohol_override:
        state.player_alcohol = sm.override_player_alcohol
        state.fam_alcohol = sm.override_fam_alcohol
    elif alcohol is not None:
        if alcohol.player_alcohol is not None:
            state.player_alcohol = alcohol.player_alcohol
        if alcohol.fam_alcohol is not None:
            state.fam_alcohol = alcohol.fam_alcohol

    if soul is not None:
        runtime_assignments = get_search_assignments(soul)
        state.soul_assignments = convert_search_assignments(runtime_assignments, enum_table)

    return True


# ---------------------------------------------------------------------------
# Soul persistence: WriteToSaveData (0x144e35e90) / ReadFromSaveData (0x144e31ec0)
# ---------------------------------------------------------------------------


def write_to_save_data(soul: SoulRuntime, save: Optional[SaveGame]) -> bool:
    """Model BCS_SoulSubsystem::WriteToSaveData(soul, save).

    The native function returns void (and does nothing when save is null);
    the bool return is a host convenience.

    Copy order in the binary:
      1. soul+0x78 AcquiredSoulCounts -> save+0x1f0 (deep map copy)
      2. soul+0xc8 OwnedKeyItemIDs -> save+0x240, then remove every entry
         equal to an element of soul+0xe8 KeyItemsReturnedThisWin
      3. soul+0xd8 EverAcquiredKeyItemIDs -> save+0x250
      4. soul+0x108 PendingNextRoundSoulIDs -> save+0x260
      5. soul+0x118 RecentAcquiredSoulIDs -> save+0x270
    """
    if save is None:
        return False

    # Step 1: deep copy of the sparse map.
    save.acquired_soul_counts = dict(soul.acquired_soul_counts)

    # Step 2: copy owned IDs then run-length filter out returned IDs.
    owned = list(soul.owned_key_item_ids)
    returned = list(soul.key_items_returned_this_win)
    filtered: List[FName] = []
    for item in owned:
        if item in returned:
            continue
        filtered.append(item)
    save.owned_key_item_ids = filtered

    # Steps 3-5.
    save.ever_acquired_key_item_ids = list(soul.ever_acquired_key_item_ids)
    save.pending_next_round_soul_ids = list(soul.pending_next_round_soul_ids)
    save.recent_acquired_soul_ids = list(soul.recent_acquired_soul_ids)
    return True


def _clear_soul_runtime_for_read(soul: SoulRuntime) -> None:
    """First half of ReadFromSaveData: unconditional runtime clear."""
    soul.acquired_soul_counts = {}
    soul.owned_key_item_ids = []
    soul.ever_acquired_key_item_ids = []
    soul.key_items_returned_this_win = []
    soul.key_items_spit_this_win = []
    soul.pending_next_round_soul_ids = []
    soul.recent_acquired_soul_ids = []
    soul.qword_128 = 0
    soul.pointer_130 = None
    soul.flag_31a = 0


def _clear_soul_search_tail(soul: SoulRuntime) -> None:
    """Tail 0x144e2a9c0.. and following calls, executed even when save is null."""
    soul.search_assignments = []
    soul.flag_318 = 0


def read_from_save_data(soul: SoulRuntime, save: Optional[SaveGame]) -> bool:
    """Model BCS_SoulSubsystem::ReadFromSaveData(soul, save).

    The native function returns void; the bool return is a host convenience.

    Always clears runtime collection/search state first
    (acquired counts, owned/ever-acquired, returned/spit, pending, recent,
    +0x128 qword, +0x130 pointer, flag +0x31a). When ``save`` is not null it
    then loads (in order): positive-count entries of the sparse
    AcquiredSoulCounts map, non-zero OwnedKeyItemIDs, non-zero
    EverAcquiredKeyItemIDs, non-zero PendingNextRoundSoulIDs (all appended),
    and non-zero RecentAcquiredSoulIDs capped to the last 5 elements. The
    tail always clears the runtime search-assignment sparse container at
    soul+0x140 (0x144e2a9c0), clears flag +0x318, and runs the unmodeled tail
    helpers 0x144e365b0 (soul+0x2b0) / 0x144e32490 and value-changed
    broadcasts on soul+0x58/+0x68.
    """
    _clear_soul_runtime_for_read(soul)

    if save is not None:
        # Sparse map iteration: skip key==0 or value<=0; insert positive values.
        for key, value in save.acquired_soul_counts.items():
            if fname_is_zero(key):
                continue
            if value <= 0:
                continue
            soul.acquired_soul_counts[key] = value

        # Owned/Ever acquired arrays: append each non-zero element.
        for item in save.owned_key_item_ids:
            if not fname_is_zero(item):
                soul.owned_key_item_ids.append(item)
        for item in save.ever_acquired_key_item_ids:
            if not fname_is_zero(item):
                soul.ever_acquired_key_item_ids.append(item)

        # PendingNextRoundSoulIDs: manual append of each non-zero element.
        for item in save.pending_next_round_soul_ids:
            if not fname_is_zero(item):
                soul.pending_next_round_soul_ids.append(item)

        # RecentAcquiredSoulIDs: append non-zero, then if count > 5 memmove the
        # trailing 5 elements to the front and set count=5 (0x144e323b8..).
        for item in save.recent_acquired_soul_ids:
            if fname_is_zero(item):
                continue
            soul.recent_acquired_soul_ids.append(item)
            if len(soul.recent_acquired_soul_ids) > RECENT_ACQUIRED_CAP:
                excess = len(soul.recent_acquired_soul_ids) - RECENT_ACQUIRED_CAP
                del soul.recent_acquired_soul_ids[:excess]

    # Tail is unconditional, including when save is null.
    _clear_soul_search_tail(soul)
    return True


# ---------------------------------------------------------------------------
# Search assignment serialization: GetSearchAssignments + converter
# ---------------------------------------------------------------------------


def get_search_assignments(soul: SoulRuntime) -> List[SearchAssignment]:
    """Model BCS_SoulSubsystem::GetSearchAssignments (0x144e2de00).

    Copies each element of soul+0x140 into an output array of stride 0x0c:
    ``{byte Slot, FName SoulID}``. The binary first guards
    ``count(+0x148) - max(+0x174) < 0`` and raises; this model assumes a
    well-formed sparse container.
    """
    return [SearchAssignment(slot=a.slot & 0xFF, soul_id=a.soul_id) for a in soul.search_assignments]


def convert_search_assignments(
    assignments: Sequence[SearchAssignment],
    enum_table: Optional[EnumTable],
) -> List[SoulAssignment]:
    """Model ConvertSearchAssignments 0x144e2cc20.

    For each input element stride 0x0c -> output stride 0x10:
    skip when the enum table is null, slot byte is 0, or SoulID qword is 0.
    Output SpotName is the enum lookup result converted to FName (NAME_None
    when the lookup string is empty); SoulID is copied unchanged.
    """
    if enum_table is None:
        return []
    out: List[SoulAssignment] = []
    for assignment in assignments:
        slot = assignment.slot & 0xFF
        if slot == 0:
            continue
        if fname_is_zero(assignment.soul_id):
            continue
        spot_name = enum_table.name_for_slot(slot)
        out.append(SoulAssignment(spot_name=spot_name, soul_id=assignment.soul_id))
    return out


# ---------------------------------------------------------------------------
# Saved assignment read-back: FilterSavedAssignments + ApplySavedAssignments
# ---------------------------------------------------------------------------


def filter_saved_assignments(
    state: SearchSaveState,
    enum_table: Optional[EnumTable],
    soul_lookup: Callable[[FName], bool],
) -> List[SearchAssignment]:
    """Model the filter loop in 0x144e2b930.

    Requirements per saved element (stride 0x10):
      * state.bInProgress (+0x00) must be non-zero, otherwise the whole
        function returns an empty array (checked once before the loop).
      * enum_table must be non-null; SpotName converts to a valid non-zero
        enum index (``+1 > 1`` and UEnum validity test).
      * slot byte has not been accepted yet (duplicates are skipped).
      * SoulID qword is non-zero.
      * callback at 0x144e2a6b0 passes: ``soul_lookup(SoulID)`` returns true
        (0x144e2d440 finds the soul entry in soul+0x320's lookup map).
    Accepted elements are emitted as stride 0x0c ``{byte Slot, qword SoulID}``
    and only then inserted into the local slot dedup set.
    """
    if not state.b_in_progress:
        return []
    if enum_table is None:
        return []

    accepted: List[SearchAssignment] = []
    seen_slots = set()
    for saved in state.soul_assignments:
        slot = enum_table.lookup_slot(saved.spot_name)
        if not enum_table.is_valid_index(slot):
            continue
        if slot in seen_slots:
            continue
        if fname_is_zero(saved.soul_id):
            continue
        if not soul_lookup(saved.soul_id):
            continue
        accepted.append(SearchAssignment(slot=slot & 0xFF, soul_id=saved.soul_id))
        seen_slots.add(slot)
    return accepted


def apply_saved_assignments(
    soul: SoulRuntime,
    state: SearchSaveState,
    enum_table: Optional[EnumTable],
    soul_lookup: Callable[[FName], bool],
) -> List[SearchAssignment]:
    """Model 0x144e357c0: filter then replace soul+0x140 sparse container.

    The function first calls FilterSavedAssignments (0x144e2b930) with the
    fixed callback 0x144e2a6b0, replaces the soul cache pointer at +0x190
    with a fresh allocation (0x144e291f0), resets the sparse container at
    soul+0x140 and inserts every filtered ``{slot, SoulID}`` pair via
    0x144e27e50. For each pair it conditionally checks the lookup cache
    state (+0x3c0 byte / +0x3c1 version, helpers 0x144480680/0x144e29da0),
    looks the SoulID up in soul+0x320 (0x144c67fe0) and appends the looked-up
    qword (or 0) to a temporary array, then calls 0x144e30f80 and (when an
    old cache existed) 0x144e33a40 and frees the old cache. This model keeps
    only the resulting assignment list; cache pointers/callbacks are
    documented as unmodeled in docs/rev/p06_agent58_persistence.md.
    """
    filtered = filter_saved_assignments(state, enum_table, soul_lookup)
    soul.search_assignments = [
        SearchAssignment(slot=a.slot, soul_id=a.soul_id) for a in filtered
    ]
    return filtered


def owner_restore_should_use_saved_assignments(
    owner_in_search: bool, save: Optional[SaveGame]
) -> bool:
    """Condition in 0x144e175b0 selecting 0x144e357c0 vs 0x144e2e4e0.

    The saved SoulAssignments are applied only when byte[owner+0x1f0] != 0
    and the save-owner returned save pointer [owner+0x3d8] is non-null. The
    other branch calls 0x144e2e4e0 and does not read saved assignments.
    """
    return bool(owner_in_search) and save is not None


# ---------------------------------------------------------------------------
# Rabbit assignment read-back (0x144e16ae0, legacy + v0xe+ saved branches)
# ---------------------------------------------------------------------------


def rabbit_restore_uses_legacy_path(state: SearchSaveState, save_version: int) -> bool:
    """Branch selector at 0x144e16c20..0x144e16c3c.

    The legacy single-entry path (0x144e16cb2) is taken when the save version
    is below 0x0e, or when version >= 0x0e, the saved RabbitAssignments array
    is empty, and the saved legacy RabbitSpotName qword (+0x2a8) is non-zero.
    """
    if save_version < MIN_RABBIT_ASSIGNMENTS_VERSION:
        return True
    return (not state.rabbit_assignments) and (not fname_is_zero(state.rabbit_spot_name))


def restore_rabbit_assignments_from_save(
    state: SearchSaveState,
    save_version: int,
    enum_table: Optional[EnumTable],
    memo_predicate: Callable[[FName], bool],
) -> List[RuntimeRabbitAssignment]:
    """Model the RabbitAssignments read-back branch at 0x144e16c1b..0x144e16e5e.

    Caller-side preconditions in 0x144e16ae0 (not part of this helper): the
    runtime array at owner+0x200 is cleared first (count +0x208 = 0, bytes
    +0x1f3/+0x1fc = 0, +0x1f4 qword = 0); byte[owner+0xc8] must be 0; the
    auxiliary object from 0x144e03a70 must be non-null with float at +0x20c
    > 0.0; byte[owner+0x1f0] must be non-zero; a save-owner pointer with
    [saveOwner+0x3d8] non-null must exist; the UEnum table is fetched through
    0x144d10460.

    Saved-entry selection:
      * version < 0x0e -> legacy path;
      * version >= 0x0e with empty RabbitAssignments and non-zero legacy
        RabbitSpotName -> legacy path;
      * version >= 0x0e otherwise -> copy the saved RabbitAssignments array
        (empty array and zero RabbitSpotName yields no entries).

    Legacy path (0x144e16cb2): if the saved RabbitSpotName is zero the temp
    list is empty; otherwise one temp entry is built with SpotName = saved
    RabbitSpotName, MemoID = the opaque process-wide FName loaded from
    0x148b00408 (uninitialized .data tail; modeled as
    LEGACY_GLOBAL_MEMO_FNAME), and bFound = saved bRabbitFound (+0x2b0).

    Common loop (0x144e16d50..0x144e16e3d) over temp entries stride 0x14
    ``{SpotName@0, MemoID@8, bFound@0x10}``:
      * SpotName is resolved through the enum; invalid/zero slots are skipped;
      * runtime entry stride 0x20 is appended with ``slot byte@0``,
        ``MemoID@4``, ``extra@0xc`` = FName("Resume") from the UTF-16 literal
        at 0x14793cfe0 (0x141304720), and ``bFound@0x1c``;
      * if bFound != 0 the entry stays;
      * if bFound == 0: a zero MemoID skips the check and the entry stays;
        otherwise the predicate at 0x144e0bdb0(saveOwner, MemoID) is called.
        When it returns true the just-appended entry is rolled back
        (``dec dword [arr+8]`` then element memmove 0x14113fd70); when it
        returns false the entry stays. 0x144e0bdb0 returns true when MemoID is
        in the save+0x180 array (count +0x188) or matches special globals
        subject to byte[save+0x17d]; its gameplay meaning is unresolved, so
        this model exposes it as a caller-supplied predicate.
    """
    if enum_table is None:
        return []

    if rabbit_restore_uses_legacy_path(state, save_version):
        if fname_is_zero(state.rabbit_spot_name):
            entries: List[RabbitAssignment] = []
        else:
            entries = [
                RabbitAssignment(
                    spot_name=state.rabbit_spot_name,
                    memo_id=LEGACY_GLOBAL_MEMO_FNAME,
                    found=state.b_rabbit_found,
                )
            ]
    else:
        entries = list(state.rabbit_assignments)

    restored: List[RuntimeRabbitAssignment] = []
    for saved in entries:
        slot = enum_table.lookup_slot(saved.spot_name)
        if not enum_table.is_valid_index(slot):
            continue
        if (not saved.found) and (not fname_is_zero(saved.memo_id)) and memo_predicate(saved.memo_id):
            # Binary appends then rolls back the last element with dec+memmove.
            continue
        restored.append(
            RuntimeRabbitAssignment(
                slot=slot & 0xFF,
                memo_id=saved.memo_id,
                extra=RESUME_EXTRA_FNAME,
                found=bool(saved.found),
            )
        )
    return restored


# ---------------------------------------------------------------------------
# SaveProfile version + snapshot gate (0x144e06510)
# ---------------------------------------------------------------------------


def save_profile_should_snapshot(
    *,
    sm_present: bool,
    vfunc_2e8_nonzero: bool,
    sm_c8_flag: int,
    owner_41c_flag: int,
) -> bool:
    """Model the four snapshot guards inside SaveProfile.

    ``0x144e067bf``: virtual +0x170 -> 0x144db9a00 -> sm; non-null.
    ``0x144e067e7``: virtual +0x2e8(sm) must return non-zero (test al/al je).
    ``0x144e067ed``: byte[sm+0xc8] == 0.
    ``0x144e067f6``: byte[owner+0x41c] == 0.
    """
    return (
        bool(sm_present)
        and bool(vfunc_2e8_nonzero)
        and sm_c8_flag == 0
        and owner_41c_flag == 0
    )


def save_profile(
    save: SaveGame,
    *,
    soul: Optional[SoulRuntime] = None,
    sm: Optional[SearchModeRuntime] = None,
    enum_table: Optional[EnumTable] = None,
    alcohol: Optional[AlcoholState] = None,
    vfunc_2e8_nonzero: bool = True,
) -> bool:
    """Model the persistence ordering in SaveProfile (0x144e06510..0x144e06a1d).

    1. save+0x28 = 0x13 (0x144e06799)
    2. if soul subsystem non-null -> WriteToSaveData(soul, save)
    3. snapshot gate -> SnapshotStateToSave(sm, save+0x280)
    (The surrounding unrelated profile fields and the later save finalization
    are not part of this model.)
    """
    save.version = SAVE_DATA_VERSION
    if soul is not None:
        write_to_save_data(soul, save)
    if sm is not None and save_profile_should_snapshot(
        sm_present=True,
        vfunc_2e8_nonzero=vfunc_2e8_nonzero,
        sm_c8_flag=sm.c8_flag,
        owner_41c_flag=sm.owner_41c_flag,
    ):
        snapshot_state_to_save(sm, save, soul=soul, enum_table=enum_table, alcohol=alcohol)
    return True


# ---------------------------------------------------------------------------
# Resume gates (0x144e181a0 / 0x144e1e040)
# ---------------------------------------------------------------------------


def can_resume_from_save(save: Optional[SaveGame]) -> bool:
    """Model BCS_SearchModeSubsystem::CanResumeFromSave.

    Gates: save-owner getter returns non-null, [owner+0x3d8] save non-null,
    dword[save+0x28] >= 7, byte[save+0x280] (SearchState.bInProgress) != 0.
    """
    if save is None:
        return False
    if save.version < MIN_RESUME_SAVE_VERSION:
        return False
    if not save.search_state.b_in_progress:
        return False
    return True


@dataclass
class ResumeOutcome:
    ok: bool
    reason: str
    transitioned_max_count: bool = False
    transitioned_remaining_count: bool = False


def try_resume_search_state(
    sm: SearchModeRuntime,
    save: Optional[SaveGame],
    *,
    world_available: bool = True,
    alcohol_available: bool = True,
    vfunc_2e8_before: bool = False,
    vfunc_2e8_after: bool = True,
    start_fn: Optional[Callable[[SearchModeRuntime, bool], None]] = None,
) -> ResumeOutcome:
    """Model the gated search-state application in ResumeFromSave.

    Gate order (0x144e1e040..0x144e1e21e):
      1. save owner getter 0x144e1a2a0 non-null, [saveOwner+0x3d8] save
         non-null, version >= 7, SearchState.bInProgress (+0x280) != 0.
      2. pre-check virtual +0x2e8 on sm must return 0; if it returns non-zero
         the function returns false before any persistent mutation.
      3. world getter 0x142f07690 non-null and alcohol getter
         0x144d49b10(world) non-null; otherwise returns false.
    The function then deep-copies the whole saved SearchState to the stack
    (not modeled beyond field reads) and:
      * word[sm+0x1f0] = 0x101 (flag_1f0=1, byte+0x1f1=0),
        byte[sm+0x1f2] = 1;
      * writes save-owner round counter +0x26c from 0x144e0a7a0(saveOwner)
        (+1 when saved bWin == 0) (not modeled);
      * updates family/player alcohol containers from saved +4/+8 through
        0x144df1330 / 0x144daafa0 / 0x144dab010 (not modeled);
      * copies saved max/remaining into sm+0x74/+0x78 and calls Start
        0x144e200f0(sm, saved bWin, 0); ``start_fn(sm, saved_b_win)`` hooks
        this call and defaults to a no-op;
      * byte[sm+0x1f1] = 0;
      * post-Start virtual +0x2e8 must be non-zero (0x144e1e314..31c). If it
        returns 0, rolls back max/remaining to the pre-call sm values,
        byte+0x1f2=0, byte+0x1f0=0, byte+0x1f1 stays 0, and returns false.

    Success path: copies saved SearchState.bFamRoomDocumentsRead (+0x48) and
    bBarDrinkUsed (+0x49) into sm+0x211/+0x212, clears byte+0x1f2,
    broadcasts max/remaining changes to sm+0x90/+0x80, calls
    0x144e1d560(sm+0x2a8, playerContainer, famContainer), re-applies alcohol,
    clears byte+0x1f2 again, clears save-owner bytes +0x41c and +0x1b7, and
    returns true. The notifications/alcohol/counter calls are reported via
    the outcome flags or documented as unmodeled.
    """
    if save is None or save.version < MIN_RESUME_SAVE_VERSION or not save.search_state.b_in_progress:
        return ResumeOutcome(False, "save_gate")
    if vfunc_2e8_before:
        return ResumeOutcome(False, "vfunc_pre_gate")
    if not world_available:
        return ResumeOutcome(False, "world_missing")
    if not alcohol_available:
        return ResumeOutcome(False, "alcohol_missing")

    state = save.search_state
    sm.flag_1f0 = True
    sm.snapshot_blocked = False  # byte +0x1f1 set to 0 by word write 0x101
    sm.flag_1f2 = True

    old_max = sm.max_search_count
    old_remaining = sm.remaining_search_count
    sm.max_search_count = state.max_search_count
    sm.remaining_search_count = state.remaining_search_count
    if start_fn is not None:
        start_fn(sm, state.b_win)
    sm.snapshot_blocked = False

    if not vfunc_2e8_after:
        sm.max_search_count = old_max
        sm.remaining_search_count = old_remaining
        sm.flag_1f2 = False
        sm.flag_1f0 = False
        return ResumeOutcome(False, "vfunc_post_rollback")

    changed_max = old_max != sm.max_search_count
    changed_remaining = old_remaining != sm.remaining_search_count
    sm.b_fam_room_documents_read = state.b_fam_room_documents_read
    sm.b_bar_drink_used = state.b_bar_drink_used
    sm.flag_1f2 = False
    sm.owner_41c_flag = 0
    sm.owner_1b7_flag = 0
    return ResumeOutcome(
        True,
        "resumed",
        transitioned_max_count=changed_max,
        transitioned_remaining_count=changed_remaining,
    )


__all__ = [
    "SAVE_DATA_VERSION",
    "MIN_RESUME_SAVE_VERSION",
    "MIN_RABBIT_ASSIGNMENTS_VERSION",
    "SAVE_GAME_SIZE",
    "SEARCH_SAVE_STATE_SIZE",
    "RECENT_ACQUIRED_CAP",
    "RESUME_EXTRA_FNAME",
    "RESUME_EXTRA_LITERAL_VA",
    "LEGACY_GLOBAL_MEMO_FNAME",
    "LEGACY_GLOBAL_MEMO_FNAME_VA",
    "SEARCH_SAVE_STATE_LAYOUT",
    "SAVE_GAME_LAYOUT",
    "EnumTable",
    "SoulAssignment",
    "RabbitAssignment",
    "SearchSaveState",
    "SaveGame",
    "RuntimeRabbitAssignment",
    "SearchModeRuntime",
    "SearchAssignment",
    "SoulRuntime",
    "AlcoholState",
    "ResumeOutcome",
    "snapshot_state_to_save",
    "write_to_save_data",
    "read_from_save_data",
    "get_search_assignments",
    "convert_search_assignments",
    "filter_saved_assignments",
    "apply_saved_assignments",
    "owner_restore_should_use_saved_assignments",
    "rabbit_restore_uses_legacy_path",
    "restore_rabbit_assignments_from_save",
    "save_profile_should_snapshot",
    "save_profile",
    "can_resume_from_save",
    "try_resume_search_state",
]
