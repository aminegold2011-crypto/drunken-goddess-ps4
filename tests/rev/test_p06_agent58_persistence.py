#!/usr/bin/env python3
"""Model/evidence tests for the p06 search/collection profile-persistence slice.

Run from the repository root either way:

  python -m unittest tests.rev.test_p06_agent58_persistence -v
  python tests/rev/test_p06_agent58_persistence.py -v
  python -m pytest tests/rev/test_p06_agent58_persistence.py -q

The model in ``tools/rev/p06_agent58_model.py`` is a host-side executable
summary of the shipping-binary logic recovered in
``analysis/rev/p06_agent58_persistence.json``. These tests pin the layout
constants, gate order, copy/filter semantics and resume rollback behavior; the
enum names and soul/memo IDs used below are synthetic test vectors, not game
data. No original game file is read by the model tests; the artifact test
reads only the committed small JSON evidence.
"""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_REV = REPO_ROOT / "tools" / "rev"
if str(TOOLS_REV) not in sys.path:
    sys.path.insert(0, str(TOOLS_REV))

import p06_agent58_model as m  # noqa: E402

PROBE_JSON = REPO_ROOT / "analysis" / "rev" / "p06_agent58_persistence.json"

# Synthetic enum table used only by these tests.
ENUM = m.EnumTable(
    {
        0: "ZeroSlot",
        1: "Val1",
        2: "Val2",
        3: "Val3",
        5: "Val5",
    }
)


def make_enum_with_empty() -> m.EnumTable:
    return m.EnumTable({0: "ZeroSlot", 1: "", 2: "Val2"})


class TestLayoutsAndConstants(unittest.TestCase):
    def test_version_and_size_constants(self) -> None:
        self.assertEqual(m.SAVE_DATA_VERSION, 0x13)
        self.assertEqual(m.SAVE_DATA_VERSION, 19)
        self.assertEqual(m.MIN_RESUME_SAVE_VERSION, 7)
        self.assertEqual(m.MIN_RABBIT_ASSIGNMENTS_VERSION, 0x0E)
        self.assertEqual(m.SAVE_GAME_SIZE, 0x2D0)
        self.assertEqual(m.SEARCH_SAVE_STATE_SIZE, 0x50)
        self.assertEqual(m.SOUL_ASSIGNMENT_SAVED_STRIDE, 0x10)
        self.assertEqual(m.RABBIT_ASSIGNMENT_SAVED_STRIDE, 0x14)
        self.assertEqual(m.SEARCH_ASSIGNMENT_RUNTIME_STRIDE, 0x0C)
        self.assertEqual(m.RABBIT_ASSIGNMENT_RUNTIME_STRIDE, 0x20)
        self.assertEqual(m.RECENT_ACQUIRED_CAP, 5)
        self.assertEqual(m.RESUME_EXTRA_FNAME, "Resume")
        self.assertEqual(m.LEGACY_GLOBAL_MEMO_FNAME_VA, 0x148B00408)
        self.assertTrue(m.LEGACY_GLOBAL_MEMO_FNAME.startswith("<global FName @"))

    def test_save_game_layout_offsets(self) -> None:
        layout = dict((name, (offset, kind)) for name, offset, kind in m.SAVE_GAME_LAYOUT)
        self.assertEqual(layout["SaveDataVersion"], (0x28, "int32"))
        self.assertEqual(layout["LastSavedTime"], (0x1E8, "int64"))
        self.assertEqual(layout["AcquiredSoulCounts"], (0x1F0, "TMap<FName,int32>"))
        self.assertEqual(layout["OwnedKeyItemIDs"], (0x240, "TArray<FName>"))
        self.assertEqual(layout["EverAcquiredKeyItemIDs"], (0x250, "TArray<FName>"))
        self.assertEqual(layout["PendingNextRoundSoulIDs"], (0x260, "TArray<FName>"))
        self.assertEqual(layout["RecentAcquiredSoulIDs"], (0x270, "TArray<FName>"))
        self.assertEqual(layout["SearchState"], (0x280, "BCS_SearchSaveState"))
        self.assertEqual(m.SAVE_OFF_ACQUIRED_SOUL_COUNTS, 0x1F0)
        self.assertEqual(m.SAVE_OFF_SEARCH_STATE, 0x280)
        self.assertEqual(m.SAVE_OFF_SEARCH_STATE_RABBIT_ASSIGNMENTS_COUNT, 0x2C0)
        self.assertEqual(m.SAVE_OFF_SEARCH_STATE_FAM_DOCS_READ, 0x2C8)
        self.assertEqual(m.SAVE_OFF_SEARCH_STATE_BAR_DRINK_USED, 0x2C9)

    def test_search_save_state_layout_offsets_are_unique(self) -> None:
        offsets = {}
        for name, offset, kind in m.SEARCH_SAVE_STATE_LAYOUT:
            self.assertNotIn(offset, offsets, f"duplicate offset 0x{offset:x}")
            offsets[offset] = (name, kind)
        self.assertEqual(
            offsets,
            {
                0x00: ("bInProgress", "bool"),
                0x01: ("bWin", "bool"),
                0x04: ("PlayerAlcohol", "int32"),
                0x08: ("FamAlcohol", "int32"),
                0x0C: ("RemainingSearchCount", "int32"),
                0x10: ("MaxSearchCount", "int32"),
                0x18: ("SoulAssignments", "TArray<SoulAssignment>"),
                0x28: ("RabbitSpotName", "FName"),
                0x30: ("bRabbitFound", "bool"),
                0x38: ("RabbitAssignments", "TArray<RabbitAssignment>"),
                0x48: ("bFamRoomDocumentsRead", "bool"),
                0x49: ("bBarDrinkUsed", "bool"),
            },
        )
        # The state must fit exactly in its 0x50-byte descriptor size.
        self.assertLessEqual(0x49 + 1, m.SEARCH_SAVE_STATE_SIZE)

    def test_runtime_offsets(self) -> None:
        self.assertEqual(m.SEARCH_MODE_OFF_BWIN, 0x70)
        self.assertEqual(m.SEARCH_MODE_OFF_MAX, 0x74)
        self.assertEqual(m.SEARCH_MODE_OFF_REMAINING, 0x78)
        self.assertEqual(m.SEARCH_MODE_OFF_FLAG_1F0, 0x1F0)
        self.assertEqual(m.SEARCH_MODE_OFF_SNAPSHOT_BLOCKED, 0x1F1)
        self.assertEqual(m.SEARCH_MODE_OFF_FLAG_1F2, 0x1F2)
        self.assertEqual(m.SEARCH_MODE_OFF_RABBIT_SPOT_SLOT, 0x1F3)
        self.assertEqual(m.SEARCH_MODE_OFF_BRABBIT_FOUND, 0x1FC)
        self.assertEqual(m.SEARCH_MODE_OFF_RABBIT_ASSIGNMENTS, 0x200)
        self.assertEqual(m.SEARCH_MODE_OFF_RABBIT_ASSIGNMENTS_COUNT, 0x208)
        self.assertEqual(m.SEARCH_MODE_OFF_FAM_DOCS_READ, 0x211)
        self.assertEqual(m.SEARCH_MODE_OFF_BAR_DRINK_USED, 0x212)
        self.assertEqual(m.SEARCH_MODE_OFF_ALCOHOL_OVERRIDE, 0x213)
        self.assertEqual(m.SEARCH_MODE_OFF_OVERRIDE_PLAYER_ALCOHOL, 0x218)
        self.assertEqual(m.SEARCH_MODE_OFF_OVERRIDE_FAM_ALCOHOL, 0x21C)
        self.assertEqual(m.SOUL_OFF_ACQUIRED_SOUL_COUNTS, 0x78)
        self.assertEqual(m.SOUL_OFF_SEARCH_ASSIGNMENTS, 0x140)
        self.assertEqual(m.SOUL_OFF_SOUL_LOOKUP_MAP, 0x320)
        self.assertEqual(m.OWNER_OFF_SAVE_GAME, 0x3D8)
        self.assertEqual(m.OWNER_OFF_SEARCH_OWNER_1F0, 0x1F0)
        self.assertEqual(m.OWNER_OFF_41C, 0x41C)
        self.assertEqual(m.OWNER_OFF_1B7, 0x1B7)

    def test_enum_table_lookup_edges(self) -> None:
        self.assertEqual(ENUM.name_for_slot(1), "Val1")
        self.assertEqual(ENUM.name_for_slot(0), "ZeroSlot")
        self.assertIsNone(ENUM.name_for_slot(4))
        # Runtime slots are bytes (movzx byte ptr) and the model truncates the
        # same way; an int above 0xff aliases its low byte.
        self.assertEqual(ENUM.name_for_slot(0x102), "Val2")
        self.assertEqual(ENUM.index_of_name("Val2"), 2)
        self.assertEqual(ENUM.index_of_name(None), -1)
        self.assertEqual(ENUM.index_of_name("Missing"), -1)
        self.assertEqual(ENUM.lookup_slot("Val2"), 2)
        self.assertEqual(ENUM.lookup_slot("ZeroSlot"), 0)
        self.assertFalse(ENUM.is_valid_index(0))
        self.assertTrue(ENUM.is_valid_index(1))
        self.assertEqual(ENUM.lookup_slot("Missing"), -1)
        self.assertEqual(ENUM.lookup_slot(None), -1)

        with_empty = make_enum_with_empty()
        self.assertIsNone(with_empty.name_for_slot(1))
        self.assertEqual(with_empty.index_of_name(""), 1)
        self.assertFalse(with_empty.is_valid_index(1))
        self.assertEqual(with_empty.lookup_slot(""), -1)
        self.assertEqual(with_empty.lookup_slot("Val2"), 2)
        self.assertTrue(m.fname_is_zero(None))
        self.assertFalse(m.fname_is_zero("Val1"))


class TestSnapshotStateToSave(unittest.TestCase):
    def test_early_return_leaves_save_state_untouched(self) -> None:
        sm = m.SearchModeRuntime(
            b_win=True,
            max_search_count=9,
            remaining_search_count=8,
            snapshot_blocked=True,
            rabbit_spot_slot=2,
            b_rabbit_found=True,
            rabbit_assignments=[m.RuntimeRabbitAssignment(slot=1, memo_id="Memo1", found=True)],
            b_fam_room_documents_read=True,
            b_bar_drink_used=True,
            alcohol_override=True,
            override_player_alcohol=4,
            override_fam_alcohol=5,
        )
        original = m.SearchSaveState(
            b_in_progress=False,
            b_win=False,
            player_alcohol=11,
            fam_alcohol=12,
            remaining_search_count=13,
            max_search_count=14,
            soul_assignments=[m.SoulAssignment("Val1", "SoulOld")],
            rabbit_spot_name="Val3",
            b_rabbit_found=False,
            rabbit_assignments=[m.RabbitAssignment("Val3", "MemoOld", True)],
            b_fam_room_documents_read=False,
            b_bar_drink_used=False,
        )
        save = m.SaveGame(search_state=copy.deepcopy(original))
        self.assertFalse(
            m.snapshot_state_to_save(
                sm,
                save,
                soul=m.SoulRuntime(search_assignments=[m.SearchAssignment(1, "SoulNew")]),
                enum_table=ENUM,
                alcohol=m.AlcoholState(1, 2),
            )
        )
        self.assertEqual(save.search_state, original)

    def test_normal_snapshot_copies_scalars_rabbits_and_flags(self) -> None:
        sm = m.SearchModeRuntime(
            b_win=True,
            max_search_count=6,
            remaining_search_count=4,
            rabbit_spot_slot=2,
            b_rabbit_found=True,
            rabbit_assignments=[
                m.RuntimeRabbitAssignment(slot=1, memo_id="Memo1", extra="Old", found=True),
                m.RuntimeRabbitAssignment(slot=4, memo_id="Memo4", found=False),
                m.RuntimeRabbitAssignment(slot=0, memo_id=None, found=True),
            ],
            b_fam_room_documents_read=True,
            b_bar_drink_used=True,
        )
        save = m.SaveGame()
        self.assertTrue(
            m.snapshot_state_to_save(
                sm, save, enum_table=ENUM, alcohol=m.AlcoholState(3, 7)
            )
        )
        st = save.search_state
        self.assertTrue(st.b_in_progress)
        self.assertTrue(st.b_win)
        self.assertEqual(st.max_search_count, 6)
        self.assertEqual(st.remaining_search_count, 4)
        self.assertEqual(st.rabbit_spot_name, "Val2")
        self.assertTrue(st.b_rabbit_found)
        self.assertEqual(
            st.rabbit_assignments,
            [
                m.RabbitAssignment("Val1", "Memo1", True),
                # Slot 4 is absent from the synthetic enum -> empty lookup.
                m.RabbitAssignment(None, "Memo4", False),
                # Unlike RabbitSpotName/SoulAssignments, the rabbit-entry loop
                # has no explicit slot!=0 guard; it looks up slot 0 normally,
                # so the synthetic enum's index-0 name is preserved here.
                m.RabbitAssignment("ZeroSlot", None, True),
            ],
        )
        self.assertTrue(st.b_fam_room_documents_read)
        self.assertTrue(st.b_bar_drink_used)
        self.assertEqual(st.player_alcohol, 3)
        self.assertEqual(st.fam_alcohol, 7)
        # No soul injected -> existing SoulAssignments retained.
        self.assertEqual(st.soul_assignments, [])

    def test_rabbit_spot_name_zero_slot_and_null_enum(self) -> None:
        sm = m.SearchModeRuntime(
            rabbit_spot_slot=0,
            rabbit_assignments=[m.RuntimeRabbitAssignment(slot=1, memo_id="Memo1", found=True)],
        )
        save = m.SaveGame(search_state=m.SearchSaveState(soul_assignments=[m.SoulAssignment("Val1", "S")]))
        m.snapshot_state_to_save(sm, save, enum_table=ENUM)
        self.assertIsNone(save.search_state.rabbit_spot_name)
        self.assertEqual(
            save.search_state.rabbit_assignments,
            [m.RabbitAssignment("Val1", "Memo1", True)],
        )

        sm2 = m.SearchModeRuntime(
            rabbit_spot_slot=2,
            rabbit_assignments=[m.RuntimeRabbitAssignment(slot=1, memo_id="Memo1", found=True)],
        )
        save2 = m.SaveGame()
        m.snapshot_state_to_save(sm2, save2, enum_table=None)
        self.assertIsNone(save2.search_state.rabbit_spot_name)
        self.assertEqual(
            save2.search_state.rabbit_assignments,
            [m.RabbitAssignment(None, "Memo1", True)],
        )

    def test_alcohol_override_and_independent_world_sides(self) -> None:
        base_state = m.SearchSaveState(player_alcohol=10, fam_alcohol=20)
        sm_override = m.SearchModeRuntime(
            alcohol_override=True, override_player_alcohol=1, override_fam_alcohol=2
        )
        save = m.SaveGame(search_state=copy.deepcopy(base_state))
        m.snapshot_state_to_save(sm_override, save, alcohol=m.AlcoholState(8, 9))
        self.assertEqual(save.search_state.player_alcohol, 1)
        self.assertEqual(save.search_state.fam_alcohol, 2)

        sm_plain = m.SearchModeRuntime(alcohol_override=False)
        # Only player side present: fam keeps prior stored value.
        save = m.SaveGame(search_state=copy.deepcopy(base_state))
        m.snapshot_state_to_save(sm_plain, save, alcohol=m.AlcoholState(player_alcohol=8))
        self.assertEqual(save.search_state.player_alcohol, 8)
        self.assertEqual(save.search_state.fam_alcohol, 20)

        # Only fam side present: player keeps prior stored value.
        save = m.SaveGame(search_state=copy.deepcopy(base_state))
        m.snapshot_state_to_save(sm_plain, save, alcohol=m.AlcoholState(fam_alcohol=9))
        self.assertEqual(save.search_state.player_alcohol, 10)
        self.assertEqual(save.search_state.fam_alcohol, 9)

        # Container chain absent: both keep prior stored values.
        save = m.SaveGame(search_state=copy.deepcopy(base_state))
        m.snapshot_state_to_save(sm_plain, save, alcohol=m.AlcoholState())
        self.assertEqual(save.search_state.player_alcohol, 10)
        self.assertEqual(save.search_state.fam_alcohol, 20)

    def test_soul_assignments_replaced_only_when_soul_present(self) -> None:
        old = [m.SoulAssignment("Val3", "SoulOld")]
        sm = m.SearchModeRuntime()
        save = m.SaveGame(search_state=m.SearchSaveState(soul_assignments=copy.deepcopy(old)))
        m.snapshot_state_to_save(sm, save, enum_table=ENUM, soul=None)
        self.assertEqual(save.search_state.soul_assignments, old)

        soul = m.SoulRuntime(
            search_assignments=[
                m.SearchAssignment(1, "SoulA"),
                m.SearchAssignment(0, "SoulZeroSlot"),
                m.SearchAssignment(2, None),
                m.SearchAssignment(4, "SoulUnknownSlot"),
                m.SearchAssignment(3, "SoulB"),
            ]
        )
        save = m.SaveGame(search_state=m.SearchSaveState(soul_assignments=copy.deepcopy(old)))
        m.snapshot_state_to_save(sm, save, enum_table=ENUM, soul=soul)
        self.assertEqual(
            save.search_state.soul_assignments,
            [
                m.SoulAssignment("Val1", "SoulA"),
                m.SoulAssignment(None, "SoulUnknownSlot"),
                m.SoulAssignment("Val3", "SoulB"),
            ],
        )

        # Soul present with enum null -> Convert produces empty array, replacing old.
        save = m.SaveGame(search_state=m.SearchSaveState(soul_assignments=copy.deepcopy(old)))
        m.snapshot_state_to_save(sm, save, enum_table=None, soul=soul)
        self.assertEqual(save.search_state.soul_assignments, [])


class TestWriteToSaveData(unittest.TestCase):
    def test_null_save_is_noop(self) -> None:
        soul = m.SoulRuntime(acquired_soul_counts={"Soul1": 2})
        self.assertFalse(m.write_to_save_data(soul, None))
        self.assertEqual(soul.acquired_soul_counts, {"Soul1": 2})

    def test_copies_map_and_filters_owned_by_returned_this_win(self) -> None:
        soul = m.SoulRuntime(
            acquired_soul_counts={"Soul1": 2, "Soul2": 3},
            owned_key_item_ids=["KeyA", "KeyB", "KeyC", "KeyB", "KeyD"],
            ever_acquired_key_item_ids=["KeyA", "KeyE"],
            key_items_returned_this_win=["KeyB"],
            key_items_spit_this_win=["KeyA"],
            pending_next_round_soul_ids=["Soul3", "Soul4"],
            recent_acquired_soul_ids=["Soul1", None, "Soul2"],
        )
        save = m.SaveGame(owned_key_item_ids=["Stale"], acquired_soul_counts={"Stale": 9})
        self.assertTrue(m.write_to_save_data(soul, save))

        self.assertEqual(save.acquired_soul_counts, {"Soul1": 2, "Soul2": 3})
        self.assertIsNot(save.acquired_soul_counts, soul.acquired_soul_counts)
        # Keys returned this win are removed, preserving remaining order and duplicates.
        self.assertEqual(save.owned_key_item_ids, ["KeyA", "KeyC", "KeyD"])
        self.assertEqual(save.ever_acquired_key_item_ids, ["KeyA", "KeyE"])
        self.assertEqual(save.pending_next_round_soul_ids, ["Soul3", "Soul4"])
        self.assertEqual(save.recent_acquired_soul_ids, ["Soul1", None, "Soul2"])

    def test_copy_independence_and_all_returned(self) -> None:
        soul = m.SoulRuntime(
            acquired_soul_counts={"Soul1": 1},
            owned_key_item_ids=["KeyA", "KeyB"],
            ever_acquired_key_item_ids=["KeyA"],
            key_items_returned_this_win=["KeyA", "KeyB"],
            pending_next_round_soul_ids=["SoulX"],
            recent_acquired_soul_ids=["SoulY"],
        )
        save = m.SaveGame()
        m.write_to_save_data(soul, save)
        self.assertEqual(save.owned_key_item_ids, [])
        soul.acquired_soul_counts["Soul1"] = 99
        soul.ever_acquired_key_item_ids.append("Mutated")
        soul.pending_next_round_soul_ids.append("Mutated")
        soul.recent_acquired_soul_ids.append("Mutated")
        self.assertEqual(save.acquired_soul_counts, {"Soul1": 1})
        self.assertEqual(save.ever_acquired_key_item_ids, ["KeyA"])
        self.assertEqual(save.pending_next_round_soul_ids, ["SoulX"])
        self.assertEqual(save.recent_acquired_soul_ids, ["SoulY"])


class TestReadFromSaveData(unittest.TestCase):
    def test_null_save_still_clears_runtime_state(self) -> None:
        soul = m.SoulRuntime(
            acquired_soul_counts={"Soul1": 1},
            owned_key_item_ids=["KeyA"],
            ever_acquired_key_item_ids=["KeyA"],
            key_items_returned_this_win=["KeyA"],
            key_items_spit_this_win=["KeyB"],
            pending_next_round_soul_ids=["SoulP"],
            recent_acquired_soul_ids=["SoulR"],
            qword_128=123,
            pointer_130=object(),
            search_assignments=[m.SearchAssignment(1, "SoulS")],
            flag_318=1,
            flag_31a=1,
            cache_stale_3c0=1,
            cache_version_3c1=2,
        )
        self.assertTrue(m.read_from_save_data(soul, None))
        self.assertEqual(soul.acquired_soul_counts, {})
        self.assertEqual(soul.owned_key_item_ids, [])
        self.assertEqual(soul.ever_acquired_key_item_ids, [])
        self.assertEqual(soul.key_items_returned_this_win, [])
        self.assertEqual(soul.key_items_spit_this_win, [])
        self.assertEqual(soul.pending_next_round_soul_ids, [])
        self.assertEqual(soul.recent_acquired_soul_ids, [])
        self.assertEqual(soul.qword_128, 0)
        self.assertIsNone(soul.pointer_130)
        self.assertEqual(soul.search_assignments, [])
        self.assertEqual(soul.flag_318, 0)
        self.assertEqual(soul.flag_31a, 0)
        # Cache fields are not written by ReadFromSaveData itself.
        self.assertEqual(soul.cache_stale_3c0, 1)
        self.assertEqual(soul.cache_version_3c1, 2)

    def test_loads_filtered_values_and_caps_recent_to_last_five(self) -> None:
        save = m.SaveGame(
            acquired_soul_counts={
                None: 5,
                "SoulZero": 0,
                "SoulNeg": -2,
                "SoulPos": 4,
                "SoulPos2": 1,
            },
            owned_key_item_ids=[None, "KeyA", "KeyA", "KeyB"],
            ever_acquired_key_item_ids=[None, "KeyC"],
            pending_next_round_soul_ids=["Soul1", None, "Soul2"],
            recent_acquired_soul_ids=[
                "R1",
                "R2",
                None,
                "R3",
                "R4",
                "R5",
                "R6",
                "R7",
            ],
        )
        soul = m.SoulRuntime(
            acquired_soul_counts={"Stale": 1},
            search_assignments=[m.SearchAssignment(2, "StaleSoul")],
            flag_318=1,
        )
        self.assertTrue(m.read_from_save_data(soul, save))
        self.assertEqual(soul.acquired_soul_counts, {"SoulPos": 4, "SoulPos2": 1})
        self.assertEqual(soul.owned_key_item_ids, ["KeyA", "KeyA", "KeyB"])
        self.assertEqual(soul.ever_acquired_key_item_ids, ["KeyC"])
        self.assertEqual(soul.pending_next_round_soul_ids, ["Soul1", "Soul2"])
        # Non-zero sequence is R1..R7; last five are R3..R7.
        self.assertEqual(soul.recent_acquired_soul_ids, ["R3", "R4", "R5", "R6", "R7"])
        self.assertEqual(soul.search_assignments, [])
        self.assertEqual(soul.flag_318, 0)
        self.assertEqual(soul.flag_31a, 0)

    def test_recent_exactly_five_is_unchanged(self) -> None:
        save = m.SaveGame(recent_acquired_soul_ids=["A", "B", "C", "D", "E"])
        soul = m.SoulRuntime(recent_acquired_soul_ids=["Stale"])
        m.read_from_save_data(soul, save)
        self.assertEqual(soul.recent_acquired_soul_ids, ["A", "B", "C", "D", "E"])


class TestSearchAssignmentConversion(unittest.TestCase):
    def test_get_search_assignments_copies_and_masks_slot(self) -> None:
        soul = m.SoulRuntime(
            search_assignments=[
                m.SearchAssignment(1, "SoulA"),
                m.SearchAssignment(0x102, "SoulB"),
                m.SearchAssignment(0, None),
            ]
        )
        out = m.get_search_assignments(soul)
        self.assertEqual(
            out,
            [
                m.SearchAssignment(1, "SoulA"),
                m.SearchAssignment(2, "SoulB"),
                m.SearchAssignment(0, None),
            ],
        )
        self.assertIsNot(out, soul.search_assignments)
        self.assertEqual(m.get_search_assignments(m.SoulRuntime()), [])

    def test_convert_assignments_skip_rules_and_name_resolution(self) -> None:
        inputs = [
            m.SearchAssignment(1, "SoulA"),
            m.SearchAssignment(0, "SoulZeroSlot"),
            m.SearchAssignment(2, None),
            m.SearchAssignment(4, "SoulUnknown"),
            m.SearchAssignment(3, "SoulB"),
            m.SearchAssignment(0x101, "SoulMasked"),
        ]
        out = m.convert_search_assignments(inputs, ENUM)
        self.assertEqual(
            out,
            [
                m.SoulAssignment("Val1", "SoulA"),
                m.SoulAssignment(None, "SoulUnknown"),
                m.SoulAssignment("Val3", "SoulB"),
                m.SoulAssignment("Val1", "SoulMasked"),
            ],
        )
        self.assertEqual(m.convert_search_assignments(inputs, None), [])
        # Empty-string enum names convert to a zero FName (None).
        self.assertEqual(
            m.convert_search_assignments([m.SearchAssignment(1, "SoulA")], make_enum_with_empty()),
            [m.SoulAssignment(None, "SoulA")],
        )


class TestFilterAndApplySavedAssignments(unittest.TestCase):
    def test_filter_requires_in_progress_and_enum(self) -> None:
        state = m.SearchSaveState(
            b_in_progress=False,
            soul_assignments=[m.SoulAssignment("Val1", "SoulA")],
        )
        calls = []
        self.assertEqual(
            m.filter_saved_assignments(state, ENUM, lambda sid: calls.append(sid) or True),
            [],
        )
        self.assertEqual(calls, [])
        state.b_in_progress = True
        self.assertEqual(m.filter_saved_assignments(state, None, lambda sid: True), [])

    def test_filter_dedup_order_checks_and_first_accepted_wins(self) -> None:
        state = m.SearchSaveState(
            b_in_progress=True,
            soul_assignments=[
                m.SoulAssignment("Val1", "SoulA"),
                m.SoulAssignment("Val1", "SoulB"),
                m.SoulAssignment("Unknown", "SoulX"),
                m.SoulAssignment(None, "SoulX"),
                m.SoulAssignment("ZeroSlot", "SoulX"),
                m.SoulAssignment("Val2", None),
                m.SoulAssignment("Val2", "SoulC"),
                m.SoulAssignment("Val3", "SoulMissing"),
                m.SoulAssignment("Val3", "SoulD"),
                m.SoulAssignment("Val5", "SoulE"),
            ],
        )
        calls = []

        def lookup(soul_id: m.FName) -> bool:
            calls.append(soul_id)
            return soul_id != "SoulMissing" and soul_id != "SoulE"

        out = m.filter_saved_assignments(state, ENUM, lookup)
        self.assertEqual(
            out,
            [
                m.SearchAssignment(1, "SoulA"),
                m.SearchAssignment(2, "SoulC"),
                m.SearchAssignment(3, "SoulD"),
            ],
        )
        # Zero slot / zero SoulID / invalid names / already-accepted duplicate
        # slots never reach the callback; a failed callback does not reserve
        # the slot because the dedup set is inserted only after acceptance.
        self.assertEqual(
            calls,
            ["SoulA", "SoulC", "SoulMissing", "SoulD", "SoulE"],
        )

    def test_apply_replaces_runtime_assignments_even_when_filtered_empty(self) -> None:
        state = m.SearchSaveState(
            b_in_progress=True,
            soul_assignments=[
                m.SoulAssignment("Val2", "SoulB"),
                m.SoulAssignment("Val1", "SoulA"),
            ],
        )
        soul = m.SoulRuntime(search_assignments=[m.SearchAssignment(5, "Stale")])
        out = m.apply_saved_assignments(soul, state, ENUM, lambda sid: sid in {"SoulA", "SoulB"})
        self.assertEqual(out, [m.SearchAssignment(2, "SoulB"), m.SearchAssignment(1, "SoulA")])
        self.assertEqual(soul.search_assignments, out)

        state.b_in_progress = False
        out2 = m.apply_saved_assignments(soul, state, ENUM, lambda sid: True)
        self.assertEqual(out2, [])
        self.assertEqual(soul.search_assignments, [])

    def test_owner_restore_uses_saved_assignments_only_in_search_with_save(self) -> None:
        save = m.SaveGame()
        self.assertTrue(m.owner_restore_should_use_saved_assignments(True, save))
        self.assertFalse(m.owner_restore_should_use_saved_assignments(False, save))
        self.assertFalse(m.owner_restore_should_use_saved_assignments(True, None))
        self.assertFalse(m.owner_restore_should_use_saved_assignments(False, None))


class TestRestoreRabbitAssignments(unittest.TestCase):
    def test_legacy_branch_selector(self) -> None:
        nonempty = m.SearchSaveState(
            rabbit_assignments=[m.RabbitAssignment("Val1", "Memo1", True)],
            rabbit_spot_name="Val2",
        )
        empty_with_spot = m.SearchSaveState(rabbit_spot_name="Val2")
        empty_no_spot = m.SearchSaveState(rabbit_spot_name=None, rabbit_assignments=[])
        self.assertTrue(m.rabbit_restore_uses_legacy_path(nonempty, 0x0D))
        self.assertFalse(m.rabbit_restore_uses_legacy_path(nonempty, 0x0E))
        self.assertFalse(m.rabbit_restore_uses_legacy_path(nonempty, 0x13))
        self.assertTrue(m.rabbit_restore_uses_legacy_path(empty_with_spot, 0x0E))
        self.assertTrue(m.rabbit_restore_uses_legacy_path(empty_with_spot, 0x13))
        self.assertFalse(m.rabbit_restore_uses_legacy_path(empty_no_spot, 0x0E))
        self.assertFalse(m.rabbit_restore_uses_legacy_path(empty_no_spot, 0x13))

    def test_saved_entries_filter_and_unfound_rollback_predicate(self) -> None:
        state = m.SearchSaveState(
            rabbit_spot_name="Val5",  # ignored when saved list is non-empty (v>=0x0e)
            rabbit_assignments=[
                m.RabbitAssignment("Val1", "MemoFound", True),
                m.RabbitAssignment("Val2", None, False),
                m.RabbitAssignment("Val3", "MemoKeep", False),
                m.RabbitAssignment("Val1", "MemoDupSlot", True),
                m.RabbitAssignment("Unknown", "MemoUnknown", True),
                m.RabbitAssignment("ZeroSlot", "MemoZero", True),
                m.RabbitAssignment("Val5", "MemoDrop", False),
            ],
        )
        calls = []

        def predicate(memo_id: m.FName) -> bool:
            calls.append(memo_id)
            return memo_id == "MemoDrop"

        out = m.restore_rabbit_assignments_from_save(state, 0x0E, ENUM, predicate)
        self.assertEqual(
            out,
            [
                m.RuntimeRabbitAssignment(1, "MemoFound", "Resume", True),
                m.RuntimeRabbitAssignment(2, None, "Resume", False),
                m.RuntimeRabbitAssignment(3, "MemoKeep", "Resume", False),
                m.RuntimeRabbitAssignment(1, "MemoDupSlot", "Resume", True),
            ],
        )
        # Predicate is only called for unfound entries with non-zero MemoID.
        self.assertEqual(calls, ["MemoKeep", "MemoDrop"])

    def test_enum_null_returns_empty(self) -> None:
        state = m.SearchSaveState(
            rabbit_assignments=[m.RabbitAssignment("Val1", "Memo1", True)]
        )
        self.assertEqual(
            m.restore_rabbit_assignments_from_save(state, 0x13, None, lambda _m: False),
            [],
        )

    def test_legacy_entry_for_old_version_or_empty_list_with_legacy_spot(self) -> None:
        enum = m.EnumTable({1: "Val1", 2: "Val2"})
        state = m.SearchSaveState(
            rabbit_spot_name="Val1",
            b_rabbit_found=True,
            rabbit_assignments=[m.RabbitAssignment("Val2", "SavedMemo", True)],
        )
        # Version < 0x0e ignores saved entries and uses legacy single entry.
        calls = []
        out = m.restore_rabbit_assignments_from_save(
            state, 0x0D, enum, lambda memo: calls.append(memo) or True
        )
        self.assertEqual(
            out,
            [
                m.RuntimeRabbitAssignment(
                    1, m.LEGACY_GLOBAL_MEMO_FNAME, "Resume", True
                )
            ],
        )
        self.assertEqual(calls, [])

        # Version >= 0x0e with non-empty saved list uses saved list, not legacy spot.
        out2 = m.restore_rabbit_assignments_from_save(state, 0x13, enum, lambda _m: False)
        self.assertEqual(out2, [m.RuntimeRabbitAssignment(2, "SavedMemo", "Resume", True)])

        # Version >= 0x0e, empty list, non-zero legacy spot -> legacy entry.
        state_empty = m.SearchSaveState(
            rabbit_spot_name="Val1",
            b_rabbit_found=False,
            rabbit_assignments=[],
        )
        calls2 = []
        kept = m.restore_rabbit_assignments_from_save(
            state_empty, 0x13, enum, lambda memo: calls2.append(memo) or False
        )
        self.assertEqual(
            kept,
            [
                m.RuntimeRabbitAssignment(
                    1, m.LEGACY_GLOBAL_MEMO_FNAME, "Resume", False
                )
            ],
        )
        self.assertEqual(calls2, [m.LEGACY_GLOBAL_MEMO_FNAME])
        dropped = m.restore_rabbit_assignments_from_save(
            state_empty, 0x13, enum, lambda _m: True
        )
        self.assertEqual(dropped, [])

        # Version < 0x0e with zero legacy RabbitSpotName -> no legacy entry.
        state_no_spot = m.SearchSaveState(
            rabbit_spot_name=None,
            rabbit_assignments=[m.RabbitAssignment("Val2", "SavedMemo", True)],
        )
        self.assertEqual(
            m.restore_rabbit_assignments_from_save(state_no_spot, 0x0D, enum, lambda _m: True),
            [],
        )

        # Version >= 0x0e, empty list, zero legacy spot -> empty.
        self.assertEqual(
            m.restore_rabbit_assignments_from_save(
                m.SearchSaveState(rabbit_spot_name=None), 0x13, enum, lambda _m: True
            ),
            [],
        )


class TestSaveProfileAndResumeGates(unittest.TestCase):
    def test_snapshot_gate_requires_all_four_conditions(self) -> None:
        self.assertTrue(
            m.save_profile_should_snapshot(
                sm_present=True,
                vfunc_2e8_nonzero=True,
                sm_c8_flag=0,
                owner_41c_flag=0,
            )
        )
        self.assertFalse(
            m.save_profile_should_snapshot(
                sm_present=False,
                vfunc_2e8_nonzero=True,
                sm_c8_flag=0,
                owner_41c_flag=0,
            )
        )
        self.assertFalse(
            m.save_profile_should_snapshot(
                sm_present=True,
                vfunc_2e8_nonzero=False,
                sm_c8_flag=0,
                owner_41c_flag=0,
            )
        )
        self.assertFalse(
            m.save_profile_should_snapshot(
                sm_present=True,
                vfunc_2e8_nonzero=True,
                sm_c8_flag=1,
                owner_41c_flag=0,
            )
        )
        self.assertFalse(
            m.save_profile_should_snapshot(
                sm_present=True,
                vfunc_2e8_nonzero=True,
                sm_c8_flag=0,
                owner_41c_flag=1,
            )
        )

    def test_save_profile_writes_version_then_soul_then_gated_snapshot(self) -> None:
        soul = m.SoulRuntime(acquired_soul_counts={"Soul1": 2}, owned_key_item_ids=["KeyA"])
        sm = m.SearchModeRuntime(max_search_count=5, remaining_search_count=3)
        save = m.SaveGame()
        self.assertTrue(
            m.save_profile(save, soul=soul, sm=sm, enum_table=ENUM, alcohol=m.AlcoholState(1, 2))
        )
        self.assertEqual(save.version, 0x13)
        self.assertEqual(save.acquired_soul_counts, {"Soul1": 2})
        self.assertEqual(save.owned_key_item_ids, ["KeyA"])
        self.assertTrue(save.search_state.b_in_progress)
        self.assertEqual(save.search_state.max_search_count, 5)
        self.assertEqual(save.search_state.remaining_search_count, 3)

        # Snapshot gate blocked -> version+soul still written, search state untouched.
        blocked_state = m.SearchSaveState(player_alcohol=42)
        save2 = m.SaveGame(search_state=copy.deepcopy(blocked_state))
        sm2 = m.SearchModeRuntime(max_search_count=9, remaining_search_count=9, c8_flag=1)
        m.save_profile(save2, soul=soul, sm=sm2, enum_table=ENUM)
        self.assertEqual(save2.version, 0x13)
        self.assertIn("Soul1", save2.acquired_soul_counts)
        self.assertEqual(save2.search_state, blocked_state)

        sm3 = m.SearchModeRuntime(max_search_count=9, remaining_search_count=9)
        save3 = m.SaveGame(search_state=copy.deepcopy(blocked_state))
        m.save_profile(save3, soul=None, sm=sm3, enum_table=ENUM, vfunc_2e8_nonzero=False)
        self.assertEqual(save3.version, 0x13)
        self.assertEqual(save3.search_state, blocked_state)

        save4 = m.SaveGame(search_state=copy.deepcopy(blocked_state))
        m.save_profile(save4, soul=soul, sm=None, enum_table=ENUM)
        self.assertEqual(save4.version, 0x13)
        self.assertIn("Soul1", save4.acquired_soul_counts)
        self.assertEqual(save4.search_state, blocked_state)

    def test_can_resume_from_save_gates(self) -> None:
        self.assertFalse(m.can_resume_from_save(None))
        self.assertFalse(m.can_resume_from_save(m.SaveGame(version=6)))
        s = m.SearchSaveState(b_in_progress=True)
        self.assertFalse(m.can_resume_from_save(m.SaveGame(version=6, search_state=s)))
        self.assertTrue(m.can_resume_from_save(m.SaveGame(version=7, search_state=s)))
        self.assertTrue(m.can_resume_from_save(m.SaveGame(version=0x13, search_state=s)))
        self.assertFalse(
            m.can_resume_from_save(
                m.SaveGame(version=0x13, search_state=m.SearchSaveState(b_in_progress=False))
            )
        )


class TestResumeSearchState(unittest.TestCase):
    def make_sm(self) -> m.SearchModeRuntime:
        return m.SearchModeRuntime(
            b_win=False,
            max_search_count=3,
            remaining_search_count=2,
            snapshot_blocked=True,
            flag_1f0=False,
            flag_1f2=False,
            b_fam_room_documents_read=False,
            b_bar_drink_used=False,
            c8_flag=1,
            owner_41c_flag=1,
            owner_1b7_flag=1,
        )

    def make_save(self, version: int = 7) -> m.SaveGame:
        return m.SaveGame(
            version=version,
            search_state=m.SearchSaveState(
                b_in_progress=True,
                b_win=True,
                max_search_count=5,
                remaining_search_count=4,
                b_fam_room_documents_read=True,
                b_bar_drink_used=True,
            ),
        )

    def test_gate_failures_do_not_mutate_runtime(self) -> None:
        cases = [
            (None, {}, "save_gate"),
            (self.make_save(version=6), {}, "save_gate"),
            (
                m.SaveGame(
                    version=0x13,
                    search_state=m.SearchSaveState(b_in_progress=False, max_search_count=9),
                ),
                {},
                "save_gate",
            ),
            (self.make_save(), {"vfunc_2e8_before": True}, "vfunc_pre_gate"),
            (self.make_save(), {"vfunc_2e8_before": True, "world_available": False}, "vfunc_pre_gate"),
            (self.make_save(), {"world_available": False}, "world_missing"),
            (self.make_save(), {"alcohol_available": False}, "alcohol_missing"),
            (self.make_save(), {"world_available": False, "alcohol_available": False}, "world_missing"),
        ]
        for save, kwargs, reason in cases:
            with self.subTest(reason=reason, kwargs=kwargs):
                sm = self.make_sm()
                before = copy.deepcopy(sm)
                out = m.try_resume_search_state(sm, save, **kwargs)
                self.assertFalse(out.ok)
                self.assertEqual(out.reason, reason)
                self.assertEqual(out.transitioned_max_count, False)
                self.assertEqual(out.transitioned_remaining_count, False)
                self.assertEqual(sm, before)

    def test_success_copies_flags_and_clears_owner_bytes(self) -> None:
        sm = self.make_sm()
        save = self.make_save()
        hook_calls = []

        def start_hook(cur_sm: m.SearchModeRuntime, saved_b_win: bool) -> None:
            hook_calls.append(
                (
                    cur_sm.max_search_count,
                    cur_sm.remaining_search_count,
                    saved_b_win,
                    cur_sm.flag_1f0,
                    cur_sm.flag_1f2,
                    cur_sm.snapshot_blocked,
                )
            )

        out = m.try_resume_search_state(sm, save, start_fn=start_hook)
        self.assertTrue(out.ok)
        self.assertEqual(out.reason, "resumed")
        self.assertTrue(out.transitioned_max_count)
        self.assertTrue(out.transitioned_remaining_count)
        self.assertEqual(hook_calls, [(5, 4, True, True, True, False)])
        self.assertEqual(sm.max_search_count, 5)
        self.assertEqual(sm.remaining_search_count, 4)
        self.assertTrue(sm.flag_1f0)
        self.assertFalse(sm.flag_1f2)
        self.assertFalse(sm.snapshot_blocked)
        self.assertTrue(sm.b_fam_room_documents_read)
        self.assertTrue(sm.b_bar_drink_used)
        self.assertEqual(sm.owner_41c_flag, 0)
        self.assertEqual(sm.owner_1b7_flag, 0)
        # Unrelated fields stay as they were.
        self.assertEqual(sm.c8_flag, 1)
        self.assertFalse(sm.b_win)

    def test_success_with_unchanged_counts_has_no_transition_flags(self) -> None:
        sm = self.make_sm()
        save = self.make_save()
        save.search_state.max_search_count = 3
        save.search_state.remaining_search_count = 2
        out = m.try_resume_search_state(sm, save)
        self.assertTrue(out.ok)
        self.assertFalse(out.transitioned_max_count)
        self.assertFalse(out.transitioned_remaining_count)
        self.assertEqual(sm.max_search_count, 3)
        self.assertEqual(sm.remaining_search_count, 2)

    def test_start_hook_mutation_is_reflected_after_start(self) -> None:
        sm = self.make_sm()
        save = self.make_save()

        def start_hook(cur_sm: m.SearchModeRuntime, _saved_b_win: bool) -> None:
            cur_sm.max_search_count = 7
            cur_sm.remaining_search_count = 1

        out = m.try_resume_search_state(sm, save, start_fn=start_hook)
        self.assertTrue(out.ok)
        self.assertTrue(out.transitioned_max_count)
        self.assertTrue(out.transitioned_remaining_count)
        self.assertEqual(sm.max_search_count, 7)
        self.assertEqual(sm.remaining_search_count, 1)

    def test_post_vfunc_failure_rolls_back_counts_and_flags(self) -> None:
        sm = self.make_sm()
        save = self.make_save()
        hook_calls = []

        def start_hook(cur_sm: m.SearchModeRuntime, _saved_b_win: bool) -> None:
            hook_calls.append(True)
            cur_sm.max_search_count = 99
            cur_sm.remaining_search_count = 77

        out = m.try_resume_search_state(
            sm, save, vfunc_2e8_after=False, start_fn=start_hook
        )
        self.assertFalse(out.ok)
        self.assertEqual(out.reason, "vfunc_post_rollback")
        self.assertEqual(hook_calls, [True])
        self.assertEqual(sm.max_search_count, 3)
        self.assertEqual(sm.remaining_search_count, 2)
        self.assertFalse(sm.flag_1f2)
        self.assertFalse(sm.flag_1f0)
        # Byte +0x1f1 was explicitly zeroed before the post-check; rollback does
        # not restore the old snapshot-blocked value.
        self.assertFalse(sm.snapshot_blocked)
        self.assertFalse(sm.b_fam_room_documents_read)
        self.assertFalse(sm.b_bar_drink_used)
        self.assertEqual(sm.owner_41c_flag, 1)
        self.assertEqual(sm.owner_1b7_flag, 1)
        self.assertEqual(sm.c8_flag, 1)


class TestCommittedProbeEvidence(unittest.TestCase):
    def test_probe_artifact_summary_and_key_evidence(self) -> None:
        with PROBE_JSON.open("r", encoding="utf-8") as handle:
            report = json.load(handle)
        self.assertEqual(report["schema"], "dgps4.p06_agent58.persistence_probe/1")
        summary = report["summary"]
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["errors"], [])
        self.assertEqual(summary["functions_checked"], 15)
        self.assertGreaterEqual(summary["instruction_checks"], 228)
        self.assertEqual(summary["instruction_checks_failed"], 0)
        exe = report["executable"]
        self.assertEqual(exe["size"], 151393064)
        self.assertEqual(
            exe["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(exe["image_base"], "0x140000000")
        for func in report["functions"]:
            self.assertTrue(func["range_ok"], func["name"])
            self.assertTrue(func["checks_ok"], func["name"])
            self.assertEqual(func["checks_total"], len(func["checks"]))
            self.assertTrue(all(check["ok"] for check in func["checks"]))
        self.assertTrue(report["xrefs"]["ok"])
        self.assertEqual(report["enum"]["name"], "EBCS_SearchModeInteractPointID")
        literals = report["literal_strings"]
        self.assertEqual(literals["resume_label"]["text"], "Resume")
        self.assertTrue(literals["empty_name_fallback"]["is_empty"])
        legacy = literals["legacy_global_memo_fname"]
        self.assertEqual(legacy["va"], "0x148b00408")
        self.assertEqual(legacy["section"], ".data")
        self.assertFalse(legacy["raw_backed"])
        self.assertEqual(legacy["rip_load_at"], "0x144e16d05")
        self.assertEqual(legacy["rip_target"], "0x148b00408")
        search_state = report["descriptor_arrays"]["BCS_SearchSaveState"]
        self.assertTrue(search_state["ok"])
        self.assertEqual(search_state["entry_count"], 14)
        self.assertEqual(search_state["struct_size"], "0x50")
        self.assertEqual(len(search_state["fields"]), 12)
        self.assertTrue(all(field["ok"] for field in search_state["fields"]))
        save_game = report["descriptor_arrays"]["BCS_SaveGame"]
        self.assertTrue(save_game["ok"])
        self.assertEqual(save_game["entry_count"], 66)
        self.assertEqual(save_game["struct_size"], "0x2d0")
        self.assertTrue(all(field["ok"] for field in save_game["key_fields"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
