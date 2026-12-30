"""Deterministic tests for the U08 (p06/agent-12) targeting reference model.

Run from the repo root:
    python -m pytest -q tests/rev/test_p06_agent12_u08.py

The exe-dependent tests only run when the original shipping exe is present at
C:\\dgps4-cache\\original\\... (or DG_ORIGINAL_EXE is set); they read the exe
in place and never copy it.
"""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "tools" / "rev" / "p06_agent12_u08_probe.py"

_spec = importlib.util.spec_from_file_location("p06_agent12_u08_probe", MODULE_PATH)
u08 = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
sys.modules["p06_agent12_u08_probe"] = u08
_spec.loader.exec_module(u08)


def _f32(x):
    return u08.f32(x)


# ---------------------------------------------------------------------------
# Addresses / struct layout constants
# ---------------------------------------------------------------------------

def test_confirmed_addresses_and_offsets():
    assert u08.FUNCS["front_yaw_helper"] == 0x144DC94A0
    assert u08.FUNCS["filter_interact_side_slot87"] == 0x144DCD460
    assert u08.FUNCS["filter_occluded_slot87"] == 0x144DCD600
    assert u08.FUNCS["filter_actor_class_slot87"] == 0x144C7D870
    assert u08.FUNCS["sort_by_distance_exec"] == 0x144C77BE0
    assert u08.FUNCS["trace_exec_slot85"] == 0x144C77B30
    assert u08.FUNCS["trace_complex_path"] == 0x144C78390
    assert u08.FUNCS["trace_legacy_path"] == 0x144C79480
    assert u08.FUNCS["hit_to_result_convert"] == 0x144C7C910
    assert u08.FUNCS["sort_by_distance_get_score"] == 0x144C7A990
    assert u08.FUNCS["div_guard"] == 0x14297A570
    assert u08.FUNCS["occluded_ctor"] == 0x144D31770
    assert u08.FUNCS["sort_by_distance_ctor"] == 0x144C74BE0
    assert u08.FUNCS["trace_ctor"] == 0x144C74D90
    assert u08.CANDIDATE == {
        "hit_location": 0x28, "actor_flag": 0xAD, "weak_object": 0xB8,
        "weak_actor": 0xD8, "score": 0x100, "stride": 0x108,
    }
    assert u08.TASK_TRACE["flags"] == 0x170
    assert u08.TASK_TRACE["explicit_direction"] == 0x158
    assert u08.TASK_FILTER_SORT_BY_DISTANCE["flags"] == 0x28
    assert u08.TASK_FILTER_OCCLUDED["ignore_shape_components"] == 0x29
    assert u08.TASK_FILTER_OCCLUDED["source_offset"] == 0x30


def test_verified_constants():
    assert u08.DBL_ONE == 1.0
    assert u08.DBL_NEG_ONE == -1.0
    assert 9e-9 < u08.DBL_EPS_NORM < 1.1e-8
    assert 9.9e-5 < u08.DBL_DEADZONE < 1.01e-4
    assert u08.FLT_NEG_ONE == -1.0
    assert abs(u08.DBL_360 - 360.0) < 1e-12
    assert abs(u08.DBL_DEG2RAD - math.pi / 180.0) < 1e-15


# ---------------------------------------------------------------------------
# Front-yaw helper 0x144dc94a0
# ---------------------------------------------------------------------------

def test_front_helper_disabled_returns_true_even_behind():
    obj = u08.InteractObject(front_restricted=False)
    assert u08.front_has_target(obj, u08.Vec3(-999, -999, 0)) is True


def test_front_helper_basic_cone_is_2d_and_strict():
    obj = u08.InteractObject(front_restricted=True, root_rotator=u08.Rotator(0, 0, 0))
    assert u08.front_has_target(obj, u08.Vec3(10, 0, 0)) is True
    assert u08.front_has_target(obj, u08.Vec3(-10, 0, 0)) is False
    # dot == 0 is not > 0
    assert u08.front_has_target(obj, u08.Vec3(0, 10, 0)) is False
    # Z is ignored in the delta and in the XY projection
    assert u08.front_has_target(obj, u08.Vec3(10, 0, 12345.0)) is True


def test_front_helper_yaw_offset_and_deadzone():
    obj = u08.InteractObject(
        front_restricted=True, root_rotator=u08.Rotator(0, 0, 0), front_yaw_offset_deg=50.0
    )
    p40 = u08.Vec3(10 * math.cos(math.radians(40)), 10 * math.sin(math.radians(40)), 0)
    p160 = u08.Vec3(10 * math.cos(math.radians(160)), 10 * math.sin(math.radians(160)), 0)
    assert u08.front_has_target(obj, p40) is True     # 10 deg from front
    assert u08.front_has_target(obj, p160) is False   # 110 deg from front
    # dead zone: both |dx| and |dy| <= ~1e-4 returns True even behind
    plain = u08.InteractObject(front_restricted=True, root_rotator=u08.Rotator(0, 0, 0))
    assert u08.front_has_target(plain, u08.Vec3(-5e-5, -5e-5, 0)) is True
    assert u08.front_has_target(plain, u08.Vec3(-2e-4, 0, 0)) is False


def test_front_helper_projection_and_gimbal_zero_xy():
    # pitch=60, yaw=45 forward XY norm is 0.7071; model normalizes XY (sign unchanged)
    obj = u08.InteractObject(front_restricted=True, root_rotator=u08.Rotator(60, 45, 0))
    f = u08.rotator_forward(u08.Rotator(60, 45, 0))
    assert abs(f.len_sq() - 1.0) < 1e-12
    assert u08.front_has_target(obj, u08.Vec3(f.x, f.y, 0)) is True
    assert u08.front_has_target(obj, u08.Vec3(-f.x, -f.y, 0)) is False
    # straight down: XY length squared 0 < 1e-8 -> projected vector (0,0) -> dot 0 -> False
    down = u08.InteractObject(front_restricted=True, root_rotator=u08.Rotator(-90, 0, 0))
    assert u08.front_has_target(down, u08.Vec3(100, 0, 0)) is False


# ---------------------------------------------------------------------------
# InteractSide 0x144dcd460
# ---------------------------------------------------------------------------

def test_interact_side_subsystem_mismatch_and_inverted_front():
    obj = u08.InteractObject(front_restricted=True, root_rotator=u08.Rotator(0, 0, 0), subsystem_tag=0)
    front_req = u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(5, 0, 0)))
    behind_req = u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(-5, 0, 0)))
    # mismatch -> filter out
    assert u08.filter_interact_side(obj, 1, front_req) is True
    # equal / absent subsystem -> check source
    assert u08.filter_interact_side(obj, 0, front_req) is False
    assert u08.filter_interact_side(obj, None, front_req) is False
    assert u08.filter_interact_side(obj, None, behind_req) is True


def test_interact_side_source_position_fallbacks():
    obj = u08.InteractObject(front_restricted=True, root_rotator=u08.Rotator(0, 0, 0))
    # unable to resolve request record -> keep
    assert u08.filter_interact_side(obj, None, None) is False
    # actor present without root component -> source (0,0,0); object at origin -> deadzone -> keep
    assert u08.filter_interact_side(obj, None, u08.RequestRecord(actor=u08.Actor(root_loc=None))) is False
    # object away from origin: source (0,0,0) is behind a +X-facing object at (10,0,0) -> filter out
    far_obj = u08.InteractObject(root_loc=u08.Vec3(10, 0, 0), front_restricted=True, root_rotator=u08.Rotator(0, 0, 0))
    assert u08.filter_interact_side(far_obj, None, u08.RequestRecord(actor=u08.Actor(root_loc=None))) is True
    # actor absent + rec.source_vector zero -> early keep
    assert u08.filter_interact_side(obj, None, u08.RequestRecord(actor=None)) is False
    # actor absent + nonzero source_vector used
    assert u08.filter_interact_side(obj, None, u08.RequestRecord(actor=None, source_vector=u08.Vec3(5, 0, 0))) is False
    assert u08.filter_interact_side(obj, None, u08.RequestRecord(actor=None, source_vector=u08.Vec3(-5, 0, 0))) is True


def test_interact_side_unresolved_and_wrong_class_kept():
    assert u08.filter_interact_side(None, 1, u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(-5, 0, 0)))) is False
    wrong = u08.InteractObject(is_interact_object=False)
    assert u08.filter_interact_side(wrong, 1, u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(-5, 0, 0)))) is False


# ---------------------------------------------------------------------------
# ActorClass 0x144c7d870
# ---------------------------------------------------------------------------

def test_actor_class_required_ignored_and_empty():
    chain = ("BP_InteractObject_Rabbit", "BP_InteractObject", "BCS_InteractObject", "Actor")
    assert u08.filter_actor_class(chain, [], []) is False
    assert u08.filter_actor_class(chain, ["BP_InteractObject_Rabbit"], []) is False
    assert u08.filter_actor_class(chain, ["BP_InteractObjectReward"], []) is True
    assert u08.filter_actor_class(chain, ["BP_InteractObject_Rabbit"], ["BP_InteractObject_Rabbit"]) is True
    assert u08.filter_actor_class(chain, ["BP_X"], ["BP_Y"]) is True
    assert u08.filter_actor_class(chain, [], ["BCS_InteractObject"]) is True
    assert u08.filter_actor_class(None, [], []) is True
    # DT preset: two required BP classes -> other interact objects are filtered out
    req = ["BP_InteractObjectReward", "BP_InteractObject_Rabbit"]
    assert u08.filter_actor_class(("BP_InteractObjectReward",), req, []) is False
    assert u08.filter_actor_class(("BP_OtherInteract",), req, []) is True


# ---------------------------------------------------------------------------
# Occluded 0x144dcd600
# ---------------------------------------------------------------------------

def test_occluded_skip_flag_and_missing_inputs_keep():
    src = u08.Actor(name="player", root_loc=u08.Vec3(0, 0, 0))
    cand = u08.InteractObject(name="reward", root_loc=u08.Vec3(50, 0, 0))
    calls = []

    def trace(s, t, ig):
        calls.append((s, t, ig))
        return None

    r = u08.filter_occluded(cand, 0x02, u08.Vec3(), None, src, u08.Vec3(0, 0, 80), 3, True, trace)
    assert r.filtered is False and r.traces == 0 and calls == []
    # unresolved candidate / missing source actor / missing world
    assert u08.filter_occluded(None, 0, u08.Vec3(), None, src, u08.Vec3(), 3, True, trace).filtered is False
    assert u08.filter_occluded(cand, 0, u08.Vec3(), None, None, u08.Vec3(), 3, True, trace).filtered is False
    assert u08.filter_occluded(cand, 0, u08.Vec3(), None, src, u08.Vec3(), 3, True, trace, world_available=False).filtered is False
    assert calls == []


def test_occluded_trace_start_target_and_ignore_list():
    src = u08.Actor(name="player", root_loc=u08.Vec3(1, 2, 3))
    cand = u08.InteractObject(name="reward", root_loc=u08.Vec3(50, 0, 0))
    calls = []

    def trace(s, t, ig):
        calls.append((s, t, tuple(ig)))
        return None

    r = u08.filter_occluded(cand, 0x00, u08.Vec3(999, 999, 999), None, src, u08.Vec3(0, 0, 80), 3, True, trace)
    assert r.filtered is False and r.traces == 1
    assert calls[0][0] == u08.Vec3(1, 2, 83)
    assert calls[0][1] == u08.Vec3(50, 0, 0)
    assert set(calls[0][2]) == {"player", "reward"}
    # flag bit0 uses candidate hit location instead
    calls.clear()
    hit_loc = u08.Vec3(49, 1, 80)
    u08.filter_occluded(cand, 0x01, hit_loc, None, src, u08.Vec3(0, 0, 80), 3, True, trace)
    assert calls[0][1] == hit_loc


def test_occluded_closest_point_override():
    src = u08.Actor(name="player", root_loc=u08.Vec3(0, 0, 0))
    cand = u08.InteractObject(name="reward", root_loc=u08.Vec3(50, 0, 0))
    weak_actor = u08.Actor(name="reward_actor", is_shape_component=False)
    calls = []

    def trace(s, t, ig):
        calls.append(t)
        return None

    u08.filter_occluded(cand, 0, u08.Vec3(), weak_actor, src, u08.Vec3(0, 0, 80), 3, True, trace,
                        closest_point_fn=lambda a, p: (2.5, u08.Vec3(42, 0, 80)))
    assert calls[0] == u08.Vec3(42, 0, 80)
    u08.filter_occluded(cand, 0, u08.Vec3(), weak_actor, src, u08.Vec3(0, 0, 80), 3, True, trace,
                        closest_point_fn=lambda a, p: (0.0, u08.Vec3(42, 0, 80)))
    assert calls[1] == u08.Vec3(50, 0, 0)
    u08.filter_occluded(cand, 0, u08.Vec3(), weak_actor, src, u08.Vec3(0, 0, 80), 3, True, trace,
                        closest_point_fn=lambda a, p: (-1.0, u08.Vec3(42, 0, 80)))
    assert calls[2] == u08.Vec3(50, 0, 0)


def test_occluded_shape_component_retry_and_32_limit():
    src = u08.Actor(name="player", root_loc=u08.Vec3(0, 0, 0))
    cand = u08.InteractObject(name="reward", root_loc=u08.Vec3(50, 0, 0))
    wall = u08.Actor(name="wall", is_shape_component=False)
    # non-shape hit occludes immediately
    r = u08.filter_occluded(cand, 0, u08.Vec3(), None, src, u08.Vec3(0, 0, 80), 3, True, lambda s, t, ig: wall)
    assert r.filtered is True and r.traces == 1
    # trace miss keeps the candidate
    r = u08.filter_occluded(cand, 0, u08.Vec3(), None, src, u08.Vec3(0, 0, 80), 3, True, lambda s, t, ig: None)
    assert r.filtered is False and r.traces == 1
    # hit present but weak hit actor unresolved (OccludedTraceHit(None)) -> occluded
    r = u08.filter_occluded(cand, 0, u08.Vec3(), None, src, u08.Vec3(0, 0, 80), 3, True,
                            lambda s, t, ig: u08.OccludedTraceHit(None))
    assert r.filtered is True and r.traces == 1
    # sequence: shape hit ignored, added to ignore list, then wall occludes
    seq = [u08.Actor(name="shield", is_shape_component=True), wall]
    ignores = []

    def trace(s, t, ig):
        ignores.append(tuple(ig))
        return seq.pop(0)

    r = u08.filter_occluded(cand, 0, u08.Vec3(), None, src, u08.Vec3(0, 0, 80), 3, True, trace)
    assert r.filtered is True and r.traces == 2
    assert "shield" in ignores[1]

    # 32 consecutive ShapeComponent hits exhaust the loop -> keep
    count = 0

    def always_shape(s, t, ig):
        nonlocal count
        count += 1
        return u08.Actor(name=f"shape{count}", is_shape_component=True)

    r = u08.filter_occluded(cand, 0, u08.Vec3(), None, src, u08.Vec3(0, 0, 80), 3, True, always_shape)
    assert r.filtered is False and r.traces == 32 and count == 32

    # ignore_shape_components off (task+0x29 == 0): shape hit occludes at once
    r = u08.filter_occluded(cand, 0, u08.Vec3(), None, src, u08.Vec3(0, 0, 80), 3, False,
                            lambda s, t, ig: u08.Actor(name="shield", is_shape_component=True))
    assert r.filtered is True and r.traces == 1


# ---------------------------------------------------------------------------
# SortByDistance 0x144c77be0 / GetScore 0x144c7a990
# ---------------------------------------------------------------------------

def _three_candidates():
    a = u08.InteractObject(name="a", root_loc=u08.Vec3(1, 0, 0))
    b = u08.InteractObject(name="b", root_loc=u08.Vec3(0, 2, 0))
    c = u08.InteractObject(name="c", root_loc=u08.Vec3(0, 0, 3))
    return u08.SortCandidate(c), u08.SortCandidate(a), u08.SortCandidate(b)


def test_sort_by_distance_default_ascending_nearest_first():
    rec = u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(0, 0, 0)))
    cands = list(_three_candidates())
    u08.sort_by_distance(u08.SortTask(), rec, cands)
    assert [x.obj.name for x in cands] == ["a", "b", "c"]
    assert cands[0].score == _f32(1.0 / 9.0)
    assert cands[1].score == _f32(4.0 / 9.0)
    assert cands[2].score == 1.0


def test_sort_by_distance_bit0_descending_and_bit1_variant_flag():
    rec = u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(0, 0, 0)))
    cands = list(_three_candidates())
    u08.sort_by_distance(u08.SortTask(flags=0x00), rec, cands)
    assert [x.obj.name for x in cands] == ["c", "b", "a"]
    assert [x.score for x in cands] == [-1.0, _f32(-4.0 / 9.0), _f32(-1.0 / 9.0)]
    # bit1 selects heap-sift rather than introsort; ascending order is identical
    cands2 = list(_three_candidates())
    t = u08.SortTask(flags=0x01 | 0x02)
    assert t.heap_sort_variant is True and t.ascending is True
    u08.sort_by_distance(t, rec, cands2)
    assert [x.obj.name for x in cands2] == ["a", "b", "c"]


def test_sort_by_distance_zero_max_and_existing_score():
    rec = u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(0, 0, 0)))
    z1 = u08.SortCandidate(u08.InteractObject(name="z1", root_loc=u08.Vec3(0, 0, 0)), initial_score=0.25)
    z2 = u08.SortCandidate(u08.InteractObject(name="z2", root_loc=u08.Vec3(0, 0, 0)), initial_score=0.50)
    u08.sort_by_distance(u08.SortTask(), rec, [z1, z2])
    assert z1.score == 0.25 and z2.score == 0.50
    # failed/unresolved candidate score 0; mixed scores normalize by max
    m = u08.SortCandidate(None)
    x = u08.SortCandidate(u08.InteractObject(name="x", root_loc=u08.Vec3(2, 0, 0)))
    pair = [x, m]
    u08.sort_by_distance(u08.SortTask(), rec, pair)
    assert m.score == 0.0 and x.score == 1.0
    assert pair[0] is m and pair[1] is x
    # additive score update (exe reads existing +0x100 float, adds in double):
    # scores 1 and 4, max 4 -> normalized 0.25 and 1.0 added to existing 0.5
    i1 = u08.SortCandidate(u08.InteractObject(name="i1", root_loc=u08.Vec3(1, 0, 0)), initial_score=0.5)
    i2 = u08.SortCandidate(u08.InteractObject(name="i2", root_loc=u08.Vec3(0, 2, 0)), initial_score=0.5)
    ordered = u08.sort_by_distance(u08.SortTask(), rec, [i2, i1])
    assert i1.score == _f32(0.5 + 0.25) and i2.score == _f32(0.5 + 1.0)
    assert [c.obj.name for c in ordered] == ["i1", "i2"]


def test_sort_by_distance_custom_metric_and_source_fallbacks():
    st = u08.SortTask(use_custom_metric=True, custom_metric_flag=True)
    obj = u08.InteractObject(name="m", root_loc=u08.Vec3(0, 0, 10))
    rec = u08.RequestRecord(actor=u08.Actor(root_loc=u08.Vec3(0, 0, 0)))
    c = u08.SortCandidate(obj)
    assert u08.sort_get_score(st, rec, c, lambda o, s, flag: 2.5) == _f32(6.25)
    assert u08.sort_get_score(st, rec, c, lambda o, s, flag: -1.0) == 100.0
    # actor without root component -> source zero; actor absent + nonzero rec vector used
    rec_no_root = u08.RequestRecord(actor=u08.Actor(root_loc=None))
    assert u08.sort_get_score(u08.SortTask(), rec_no_root, c) == 100.0
    rec_vec = u08.RequestRecord(actor=None, source_vector=u08.Vec3(0, 0, 8))
    assert u08.sort_get_score(u08.SortTask(), rec_vec, c) == 4.0
    # rec null -> source zero
    assert u08.sort_get_score(u08.SortTask(), None, c) == 100.0
    # div guard returns 0 when denominator 0
    assert u08.div_guard(5.0, 0.0) == 0.0 and u08.div_guard(6.0, 3.0) == 2.0


# ---------------------------------------------------------------------------
# Trace geometry + hit conversion
# ---------------------------------------------------------------------------

def test_dt_preset_trace_plan_and_flags():
    task = u08.dt_target_preset_trace_task()
    player = u08.Actor(name="player", root_loc=u08.Vec3(0, 0, 100), root_rotator=u08.Rotator(0, 0, 0))
    plan = u08.plan_complex_trace(task, u08.RequestRecord(actor=player))
    assert plan.trace_type == 1
    assert plan.shape == {"type": 2, "radius": 5.0}
    assert plan.start == u08.Vec3(0, 0, 180)
    assert plan.end == u08.Vec3(100, 0, 180)
    assert plan.channel_mode == "channel"
    assert plan.query_complex_flag is True
    assert plan.ignore_actors == ("player",)
    # raw ctor default flags are bit1 only
    assert u08.TraceTask().flags == 0x02
    assert u08.TraceTask().trace_type == 0


def test_trace_explicit_direction_and_shape_variants():
    player = u08.Actor(name="player", root_loc=u08.Vec3(1, 2, 3), root_rotator=u08.Rotator(0, 90, 0))
    # explicit direction overrides actor forward; 0,3,4 normalizes to 0,0.6,0.8
    t = u08.TraceTask(
        trace_type=3, collision_profile="BlockAll", box_half_x=1.0, box_half_y=2.0, box_half_z=3.0,
        explicit_direction=u08.Vec3(0, 3, 4), length=10.0, rotation=u08.Rotator(1, 2, 3),
    )
    p = u08.plan_complex_trace(t, u08.RequestRecord(actor=player))
    assert abs(p.direction.x) < 1e-15 and abs(p.direction.y - 0.6) < 1e-15 and abs(p.direction.z - 0.8) < 1e-15
    assert p.shape == {"type": 1, "x": 1.0, "y": 2.0, "z": 3.0}
    assert p.rotation == u08.Rotator(1, 2, 3)
    assert p.channel_mode == "profile" and p.channel_or_profile == "BlockAll"
    assert p.start == u08.Vec3(1, 2, 3)
    assert abs(p.end.x - 1.0) < 1e-12 and abs(p.end.y - 8.0) < 1e-12 and abs(p.end.z - 11.0) < 1e-12
    # zero explicit direction -> actor forward (yaw 90 -> +Y)
    t2 = u08.TraceTask(trace_type=2, radius=7.0, capsule_half_height=11.0, flags=0x02)
    p2 = u08.plan_complex_trace(t2, u08.RequestRecord(actor=player))
    assert p2.shape == {"type": 3, "radius": 7.0, "half_height": 11.0}
    assert abs(p2.direction.y - 1.0) < 1e-12
    # flags bits 2/3 add source / second actor to ignore list
    rec = u08.RequestRecord(actor=player, actor2=u08.Actor(name="instigator"))
    p3 = u08.plan_complex_trace(u08.TraceTask(flags=0x02 | 0x04 | 0x08), rec, ["extra"])
    assert p3.ignore_actors == ("player", "instigator", "extra")
    assert p3.query_complex_flag is False
    # line trace has no shape
    assert u08.plan_complex_trace(u08.TraceTask(), rec).shape == {}


def test_trace_direction_normalization_edges():
    assert u08.normalize_trace_direction(u08.Vec3(1, 0, 0)) == u08.Vec3(1, 0, 0)
    assert u08.normalize_trace_direction(u08.Vec3(1e-5, 0, 0)) == u08.Vec3(0, 0, 0)
    n = u08.normalize_trace_direction(u08.Vec3(3, 4, 0))
    assert abs(n.x - 0.6) < 1e-12 and abs(n.y - 0.8) < 1e-12
    # no request/actor and no explicit dir -> zero direction -> end == start
    p = u08.plan_complex_trace(u08.TraceTask(length=25.0), None)
    assert p.direction == u08.Vec3(0, 0, 0) and p.start == p.end == u08.Vec3(0, 0, 0)
    # request without actor: slot95 returns rec.source_vector as source location
    rec_vec = u08.RequestRecord(actor=None, source_vector=u08.Vec3(4, 5, 6))
    p_vec = u08.plan_complex_trace(u08.TraceTask(source_offset=u08.Vec3(0, 0, 80)), rec_vec)
    assert p_vec.start == u08.Vec3(4, 5, 86)


def test_hit_to_result_conversion_and_defaults():
    A = u08.InteractObject(name="A")
    B = u08.InteractObject(name="B")
    C = u08.InteractObject(name="C")
    added = u08.convert_hits_to_results([A], [B, B, None, A, C])
    assert [x.name for x in added] == ["B", "C"]
    assert u08.new_result_defaults() == {
        "hit_field_plus4": 1.0, "field_plus_a4": -1, "weak_plus_c8": 0,
        "score_plus100": 0.0, "copied_bytes": 0x100,
    }


def test_dt_preset_metadata_matches_search_mode_json():
    dt = u08.DT_TARGET_PRESET_INTERACT
    assert dt["tasks_in_order"] == [
        "TargetingSelectionTask_Trace_0",
        "TargetingFilterTask_ActorClass_0",
        "BCS_TargetingFilterTask_InteractSide_0",
        "BCS_TargetingFilterTask_Occluded_0",
        "TargetingFilterTask_SortByDistance_0",
    ]
    tr = dt["trace"]
    assert tr["TraceType"] == "ETargetingTraceType::Sphere"
    assert tr["CollisionProfileName"] == "NoCollision"
    assert tr["DefaultSweptTraceRadius"] == 5.0
    assert tr["DefaultTraceLength"] == 100.0
    assert tr["DefaultSourceOffset"] == (0.0, 0.0, 80.0)
    assert tr["bComplexTrace"] is True and tr["bIgnoreSourceActor"] is True
    assert dt["occluded"]["SourceOffset"] == (0.0, 0.0, 80.0)


def test_module_self_test_passes():
    assert u08.self_test() == 0


# ---------------------------------------------------------------------------
# Optional exe verification (read-only, never copies the exe)
# ---------------------------------------------------------------------------

EXE = os.environ.get(
    "DG_ORIGINAL_EXE",
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
)


@pytest.mark.skipif(not os.path.exists(EXE), reason="original shipping exe not present")
def test_exe_signatures_constants_and_names():
    assert u08.verify_exe(EXE) == 0
