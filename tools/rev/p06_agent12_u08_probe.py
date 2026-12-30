#!/usr/bin/env python3
"""U08 (p06 / agent-12): shipping-exe reference model and verifier.

This module encodes the *observed* semantics of the Drunken Goddess Reflux
shipping executable (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, image base
0x140000000) for the search/interact targeting pipeline used by
DT_TargetPreset_Interact and GA_SearchMode_Player_SearchInteractObject.

Two independent things live here:

1. A dependency-free, deterministic reference model of the decoded algorithms
   (front-yaw helper, InteractSide filter, ActorClass filter, Occluded filter,
   SortByDistance scoring/order, complex trace geometry, hit->result dedupe).
   All numbers/offsets/branches come from the exe address map below. Where the
   executable only proves a raw bit and not the UPROPERTY name, the model uses
   an explicit name like ``flag_bit0`` and the hypothesis is recorded in
   ``analysis/rev/p06_agent12_u08.json``.

2. ``verify_exe(path)``: pure-stdlib PE mapping + byte/signature checks against
   the original shipping exe. The exe itself is never copied into the repo; the
   verifier reads it from ``C:\\dgps4-cache\\original`` (or ``--exe``).

Run:
    python tools/rev/p06_agent12_u08_probe.py --verify
    python tools/rev/p06_agent12_u08_probe.py --verify --exe <path-to-shipping.exe>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from dataclasses import dataclass, field, replace
from typing import Callable, Iterable, Optional, Sequence

# ---------------------------------------------------------------------------
# Addresses / constants confirmed from the shipping exe
# ---------------------------------------------------------------------------

EXE_DEFAULT = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_EXPECTED_SIZE = 151393064
EXE_EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# Doubles, verified by byte dump in verify_exe().
DBL_ONE = struct.unpack("<d", bytes.fromhex("000000000000f03f"))[0]  # 0x146926398
DBL_NEG_ONE = struct.unpack("<d", bytes.fromhex("000000000000f0bf"))[0]  # 0x14693f1e8
DBL_EPS_NORM = struct.unpack("<d", bytes.fromhex("000000e08e79453e"))[0]  # 0x1469262f0 ~1e-8
DBL_DEADZONE = struct.unpack("<d", bytes.fromhex("000000e0e2361a3f"))[0]  # 0x14694ed48 ~1e-4 (float-rounded)
DBL_DEG2RAD = struct.unpack("<d", bytes.fromhex("399d52a246df913f"))[0]  # 0x146952d88
DBL_360 = struct.unpack("<d", bytes.fromhex("0000000000807640"))[0]  # 0x146952eb8
FLT_NEG_ONE = struct.unpack("<f", bytes.fromhex("000080bf"))[0]  # 0x14693de90

# key functions (VA, size from .pdata where known)
FUNCS = {
    "front_yaw_helper": 0x144DC94A0,            # 0x144dc94a0
    "filter_interact_side_slot87": 0x144DCD460,  # 0x144dcd460
    "filter_occluded_slot87": 0x144DCD600,      # 0x144dcd600
    "filter_actor_class_slot87": 0x144C7D870,    # 0x144c7d870
    "sort_by_distance_exec": 0x144C77BE0,        # 0x144c77be0
    "trace_exec_slot85": 0x144C77B30,            # 0x144c77b30
    "trace_complex_path": 0x144C78390,           # 0x144c78390
    "trace_legacy_path": 0x144C79480,            # 0x144c79480
    "trace_hit_callback": 0x144C7B9F0,           # 0x144c7b9f0
    "hit_to_result_convert": 0x144C7C910,        # 0x144c7c910
    "sort_by_distance_get_score": 0x144C7A990,   # 0x144c7a990
    "sort_ascending_introsort": 0x144C75040,     # 0x144c75040
    "sort_ascending_sift": 0x144C75CF0,          # 0x144c75cf0
    "div_guard": 0x14297A570,                    # 0x14297a570
    "base_filter_exec": 0x144C776C0,             # 0x144c776c0
    "base_filter_prep_slot84": 0x144C7BA90,      # 0x144c7ba90
    "filter_actor_class_ctor": 0x144C74B70,      # 0x144c74b70
    "sort_by_distance_ctor": 0x144C74BE0,        # 0x144c74be0
    "trace_ctor": 0x144C74D90,                   # 0x144c74d90
    "occluded_ctor": 0x144D31770,                # 0x144d31770
    "interact_side_ctor": 0x144D31740,           # 0x144d31740
    "request_record_get": 0x144C7A260,           # 0x144c7a260
    "request_state_get": 0x144C7A0E0,            # 0x144c7a0e0
    "request_state_get_or_add": 0x144C7A360,     # 0x144c7a360
    "request_register": 0x144C7DAA0,             # 0x144c7daa0
    "request_tick_entry_init": 0x144C7BD90,      # 0x144c7bd90
    "results_get": 0x144C7A3F0,                  # 0x144c7a3f0
    "trace_direction_getter": 0x144C7B7B0,       # 0x144c7b7b0
    "trace_length_getter": 0x144C7B950,          # 0x144c7b950
    "trace_ignore_helper_complex": 0x144C7BBB0,  # 0x144c7bbb0
    "trace_ignore_helper_legacy": 0x144C7BB00,   # 0x144c7bb00
    "interact_object_class_check": 0x144D042A0,  # 0x144d042a0 (StaticClass thunk)
    "shape_component_class_check": 0x1426DA430,  # 0x1426da430
    "weak_resolve_b8": 0x142843B30,              # 0x142843b30
    "weak_resolve_d8": 0x141504AA0,              # 0x141504aa0
    "actor_world": 0x1424009C0,                  # 0x1424009c0
    "actor_closest_point": 0x142CCA750,          # 0x142cca750
    "query_params_ctor": 0x142612F60,            # 0x142612f60
    "query_add_ignore": 0x142619590,             # 0x142619590
    "query_remove_ignore": 0x142619690,          # 0x142619690
    "query_add_ignore_array": 0x1426195F0,       # 0x1426195f0
    "line_trace_single_by_channel": 0x14262B360, # 0x14262b360 (used by Occluded)
    "trace_type_to_collision_channel": 0x14283DE60,  # 0x14283de60
    "complex_sphere_channel": 0x14261BE80,       # 0x14261be80
    "complex_line_channel": 0x14261B370,         # 0x14261b370
    "complex_sphere_profile": 0x14261C000,       # 0x14261c000
    "complex_line_profile": 0x14261B620,         # 0x14261b620
    "legacy_line_profile": 0x14262B460,
    "legacy_channel_line": 0x14262B360,
    "legacy_multi_line_profile": 0x14262B2B0,
    "legacy_multi_line_channel": 0x14262B220,
}

# vtables / static classes
VTABLE_TRACE = 0x14781FC88
STATIC_CLASS_TRACE = 0x144C71D50
VTABLE_ACTOR_CLASS_FILTER = 0x14781EFA0
STATIC_CLASS_ACTOR_CLASS_FILTER = 0x144C73AC0
VTABLE_SORT_BY_DISTANCE = 0x14781F2F0
STATIC_CLASS_SORT_BY_DISTANCE = 0x144C71C70
VTABLE_INTERACT_SIDE = 0x147931D68
VTABLE_OCCLUDED = 0x147932080
STATIC_CLASS_INTERACT_OBJECT = 0x144D042A0   # thunk called by IsA check
STATIC_CLASS_SHAPE_COMPONENT = 0x1426DA430   # thunk called by Occluded hit filter
STATIC_CLASS_SEARCH_SUBSYSTEM = 0x144D061C0  # thunk called by InteractSide subsystem lookup

# ctor defaults encoded as raw bytes in SIGS (0x144d31793 word+0x28 = 0x0103,
# 0x144c74bf9 word+0x30 = 0x0100, byte+0x28 bit0 = 1, 0x144c74dad byte+0x28 = 0)
OCCLUDED_DEFAULT_WORD_28 = 0x0103            # byte +0x28 channel=3, byte +0x29 ignore_shape=True
OCCLUDED_DEFAULT_CHANNEL = 0x03
OCCLUDED_DEFAULT_IGNORE_SHAPE = True
SORT_DEFAULT_FLAGS = 0x01                    # bit0=1 (ascending), bit1=0
SORT_DEFAULT_METRIC_WORD_30 = 0x0100         # byte+0x30=0 (root origin), byte+0x31=1
TRACE_DEFAULT_FLAGS_RO_170 = 0x02            # (old & 0xf2) | 2
TRACE_DEFAULT_TYPE_LINE = 0

# request tables (globals, runtime .bss/data)
TABLE_RESULTS = (0x148AF8A28, 0x148AF8A30)   # data ptr, count; entries 0x18 stride
TABLE_TASK_SLOTS = (0x148AF8A40, 0x148AF8A48)  # stride 0x10
TABLE_STATE = (0x148AF8A58, 0x148AF8A60)      # stride 0x0c
TABLE_TICK_REQUESTS = (0x148AF8A70, 0x148AF8A78)  # stride 0x38
TABLE_SOURCE_RECORDS = (0x148AF8B18, 0x148AF8B20)  # stride 0x40

# constants by VA
CONSTANTS = {
    0x146926398: ("double", 1.0),
    0x14693F1E8: ("double", -1.0),
    0x1469262F0: ("double", DBL_EPS_NORM),
    0x14694ED48: ("double", DBL_DEADZONE),
    0x146952D88: ("double", DBL_DEG2RAD),
    0x146952EB8: ("double", DBL_360),
    0x14693DE90: ("float", FLT_NEG_ONE),
}

# raw signatures checked by verify_exe()
SIGS = {
    0x144DC94A0: "488bc4574881eca0",          # front_yaw_helper
    0x144DCD460: "48897c2418415648",          # InteractSide slot87
    0x144DCD600: "4055535657415441",          # Occluded slot87
    0x144C7D870: "48895c2408574883ec2048",    # ActorClass slot87
    0x144C77BE0: "405356574881ec80",          # SortByDistance exec
    0x144C77B30: "48895c2408488974",          # Trace slot85
    0x144C7C910: "40534883ec60833a",          # hit -> result convert
    0x144C78390: "405556574156488d",          # complex trace path
    0x144C79480: "405553564154488d",          # legacy trace path
    0x144C7A990: "48895c2408574881ec80000000", # GetScore
    0x14297A570: "0f57d2660f2eca7405f20f5ec1c30f57c0c3",  # div_guard (max==0 -> 0)
    0x144C74BF9: "0fb6432824fd66c7433000010c0188432848",  # Sort ctor defaults: bit0=1, word+0x30=0x0100
    0x144C74DAD: "c6432800488d05d0",          # Trace ctor: TraceType default 0 (Line)
    0x144D31793: "66c7432803010f1005d0ba8f030f1143",  # Occluded ctor: word+0x28=0x0103 (channel=3, bool=1)
}

WIDE_STRINGS = {
    "TargetingSelectionTask_Trace": 0x14781AC62,
    "TargetingFilterTask_ActorClass": 0x1478186B2,
    "TargetingFilterTask_SortByDistance": 0x147818A62,
    "TargetingFilterTask_BasicFilterTemplate": 0x1478187C2,
    "ETargetingTraceType": 0x147819D18,
    "BCS_TargetingFilterTask_InteractSide": 0x14792B022,
    "BCS_TargetingFilterTask_Occluded": 0x14792B942,
    "NoCollision": 0x14781F970,
}

ASCII_STRINGS = {
    "BCS_InteractOcclusion": 0x14793AF98,
    "bAscending": 0x14781B910,
    "bComplexTrace": 0x14781ABD0,
    "bMultiTrace": 0x14781ABE0,
    "bIgnoreSourceActor": 0x146D263D0,
    "bIgnoreInstigatorActor": 0x14781BDF0,
    "ExplicitTraceDirection": 0x14781ABB8,
}

# ---------------------------------------------------------------------------
# Struct offsets (candidate/result 0x108, request records, task layouts)
# ---------------------------------------------------------------------------

# Common targeting candidate/result element, stride 0x108. In the exe the weak
# object/actor handles are FWeakObjectPtr-like (qword + dword + byte) resolved by
# 0x142843b30 (+0xb8 object) and 0x141504aa0 (+0xd8 actor).
CANDIDATE = {
    "hit_location": 0x28,      # FVector (three doubles +0x28..+0x40)
    "actor_flag": 0xAD,        # bit0 use hit_location as occluded target; bit1 skip Occluded
    "weak_object": 0xB8,       # resolves to BCS_InteractObject (via 0x142843b30)
    "weak_actor": 0xD8,        # resolves to AActor (via 0x141504aa0)
    "score": 0x100,            # float added by SortByDistance
    "stride": 0x108,
}
RESULT_DEFAULTS = {
    "hit_field_plus4": 1.0,    # float 1.0f written at +4 on new result
    "field_plus_a4": -1,       # dword -1
    "weak_plus_c8": 0,         # qword 0 / dword -1 / byte 0 (weak ptr struct)
    "score_plus100": 0.0,      # float 0.0
    "copy_bytes": 0x100,       # copy of hit struct
}
REQUEST_RECORD_0X40 = {
    "actor": 0x0,              # AActor* (source actor)
    "actor2": 0x8,             # AActor* (second actor, e.g. instigator)
    "source_vector": 0x10,     # FVector doubles +0x10..+0x28
    "state_byte": 0x4,         # byte (request state, set 2/3)
    "flags_byte": 0x5,         # bit0 active, bit1 async pending, bit2 ...
    "stride": 0x40,
}
STATE_RECORD_0X0C = {
    "task_slot_index": 0x0,    # dword consumed by task-slot lookup
    "state_byte": 0x4,         # byte 0/2/3
    "flags_byte": 0x5,         # bit0 active (set by 0x144c7daa0), bit1/bit2 set elsewhere
    "entry_stride": 0x0C,      # 12-byte map entry (4-byte id + payload)
}

TASK_TRACE = {
    "trace_type": 0x28,            # byte enum ETargetingTraceType (0 Line,1 Sphere,2 Capsule,3 Box)
    "trace_channel": 0x29,         # byte ETraceTypeQuery
    "collision_profile_name": 0x2C,  # FName qword (8 bytes) compared with "NoCollision"
    "radius": 0x38,                # float DefaultSweptTraceRadius (default 10.0)
    "capsule_half_height": 0x60,   # float DefaultSweptTraceCapsuleHalfHeight (default 10.0)
    "box_half_x": 0x88,            # float default 10.0
    "box_half_y": 0xB0,            # float default 10.0
    "box_half_z": 0xD8,            # float default 10.0
    "rotation": 0x100,             # FRotator doubles (pitch,yaw,roll) default (0,0,0)
    "length": 0x118,               # float DefaultTraceLength (default 10.0)
    "source_offset": 0x140,        # FVector doubles (0,0,0)
    "explicit_direction": 0x158,   # FVector doubles (0,0,0)
    "flags": 0x170,                # byte: ctor default (old&0xf2)|2 => bit1=1, bit0/2/3=0, bits4..7 preserved
}
TASK_FILTER_ACTOR_CLASS = {
    "required_actor_class_filters": 0x28,  # TArray data
    "required_count": 0x30,
    "ignored_actor_class_filters": 0x38,
    "ignored_count": 0x40,
}
TASK_FILTER_SORT_BY_DISTANCE = {
    "flags": 0x28,                 # ctor: (old&0xfd)|1 => bit0=1 (ascending/nearest-first), bit1=0
    "use_custom_metric": 0x30,     # byte ctor=0; when !=0 call 0x1423f3670
    "custom_metric_bool": 0x31,    # byte ctor=1; passed as 3rd arg to 0x1423f3670
}
TASK_FILTER_OCCLUDED = {
    "trace_channel": 0x28,         # byte ctor default 0x03
    "ignore_shape_components": 0x29,  # byte ctor default 0x01 (word +0x28 = 0x0103)
    "source_offset": 0x30,         # FVector doubles +0x30/+0x38/+0x40
}

TRACE_TYPE_ENUM = {"Line": 0, "Sphere": 1, "Capsule": 2, "Box": 3}
TRACE_TYPE_SHAPE_ID = {0: 0, 1: 2, 2: 3, 3: 1}  # Line=none, Sphere dword 2, Capsule dword 3, Box dword 1

# Values of the DT_TargetPreset_Interact row decoded in analysis/gameplay/search_mode.json.
DT_TARGET_PRESET_INTERACT = {
    "asset": "/Game/Bacchus/Gameplay/Search/Player/Ability/DT_TargetPreset_Interact",
    "tasks_in_order": [
        "TargetingSelectionTask_Trace_0",
        "TargetingFilterTask_ActorClass_0",
        "BCS_TargetingFilterTask_InteractSide_0",
        "BCS_TargetingFilterTask_Occluded_0",
        "TargetingFilterTask_SortByDistance_0",
    ],
    "trace": {
        "class": "TargetingSelectionTask_Trace",
        "TraceType": "ETargetingTraceType::Sphere",       # enum value 1
        "TraceChannel": "ETraceTypeQuery::TraceTypeQuery3",
        "CollisionProfileName": "NoCollision",
        "DefaultSweptTraceRadius": 5.0,
        "DefaultTraceLength": 100.0,
        "DefaultSourceOffset": (0.0, 0.0, 80.0),
        "bComplexTrace": True,
        "bIgnoreSourceActor": True,
    },
    "actor_class": {
        "class": "TargetingFilterTask_ActorClass",
        "RequiredActorClassFilters": [
            "/Game/Bacchus/Gameplay/Search/InteractObject/BP_InteractObjectReward",
            "/Game/Bacchus/Gameplay/Search/InteractObject/BP_InteractObject_Rabbit",
        ],
        "IgnoredActorClassFilters": [],
    },
    "interact_side": {"class": "BCS_TargetingFilterTask_InteractSide", "serialized_properties": {}},
    "occluded": {
        "class": "BCS_TargetingFilterTask_Occluded",
        "SourceOffset": (0.0, 0.0, 80.0),
        # everything else left at ctor defaults: channel=3, ignore_shape_components=True
    },
    "sort_by_distance": {
        "class": "TargetingFilterTask_SortByDistance",
        "serialized_properties": {},
        # ctor defaults: bit0=1 (ascending / nearest first), bit1=0, byte+0x30=0, byte+0x31=1
    },
}


# ---------------------------------------------------------------------------
# Reference model primitives
# ---------------------------------------------------------------------------

def f32(x: float) -> float:
    """Round a Python float to IEEE-754 single precision."""
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


@dataclass(frozen=True)
class Vec3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, o: "Vec3") -> "Vec3":
        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o: "Vec3") -> "Vec3":
        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, s: float) -> "Vec3":
        return Vec3(self.x * s, self.y * s, self.z * s)

    __rmul__ = __mul__

    def dot(self, o: "Vec3") -> float:
        return self.x * o.x + self.y * o.y + self.z * o.z

    def len_sq(self) -> float:
        return self.dot(self)

    def is_zero(self) -> bool:
        return self.x == 0.0 and self.y == 0.0 and self.z == 0.0

    def as_tuple(self) -> tuple:
        return (self.x, self.y, self.z)


@dataclass(frozen=True)
class Rotator:
    """FRotator in degrees (double precision in exe: pitch, yaw, roll)."""
    pitch: float = 0.0
    yaw: float = 0.0
    roll: float = 0.0


def rotator_forward(rot: Rotator) -> Vec3:
    """0x141260e10: FRotator (degrees) -> unit forward vector (double math)."""
    p = math.radians(rot.pitch)
    y = math.radians(rot.yaw)
    cp = math.cos(p)
    return Vec3(cp * math.cos(y), cp * math.sin(y), math.sin(p))


@dataclass
class InteractObject:
    """BCS_InteractObject fields used by the targeting filters."""
    name: str = "obj"
    root_loc: Optional[Vec3] = None          # root comp loc (+0x210/218/220); None => no root comp => (0,0,0)
    root_rotator: Optional[Rotator] = None   # result of quat->rotator (+0x1f0..0x210 via 0x14125cb50); None => (0,0,0)
    front_restricted: bool = False           # byte +0x2e0
    front_yaw_offset_deg: float = 0.0        # float +0x2e4
    subsystem_tag: int = 0                   # byte +0x2e8
    is_interact_object: bool = True          # IsA(BCS_InteractObject)
    class_chain: tuple = ("BCS_InteractObject",)

    @property
    def has_root_component(self) -> bool:
        return self.root_loc is not None


@dataclass
class Actor:
    name: str = "actor"
    root_loc: Optional[Vec3] = None
    root_rotator: Optional[Rotator] = None
    is_shape_component: bool = False
    class_chain: tuple = ()


@dataclass
class RequestRecord:
    """64-byte request/source record returned by 0x144c7a260(handle)."""
    actor: Optional[Actor] = None
    actor2: Optional[Actor] = None
    source_vector: Vec3 = Vec3(0.0, 0.0, 0.0)
    state_byte: int = 0
    flags_byte: int = 0x01


# --------------------------- front-yaw helper -----------------------------

def front_has_target(obj: InteractObject, point: Vec3) -> bool:
    """Model of 0x144dc94a0(obj, &point).

    Returns True when ``point`` lies in front of ``obj`` (or no restriction).
    All arithmetic follows the double-precision branches at 0x144dc94a0:
    - byte[obj+0x2e0] == 0  -> True immediately.
    - delta = point - obj.root_loc (root comp location; (0,0,0) if no comp).
    - if |dx| <= 1e-4 and |dy| <= 1e-4 -> True (dead zone; Z ignored).
    - rotator = cached quat->rotator + (0, float[obj+0x2e4], 0) to Yaw.
    - forward = 0x141260e10(rotator); project to XY:
        len2 == 1.0          -> keep (fx, fy)
        len2 < 1e-8          -> (0, 0)
        otherwise            -> (fx, fy) / sqrt(len2)
    - return (fx*dx + fy*dy) > 0.0  (strict; dot == 0 is False).
    """
    if not obj.front_restricted:
        return True
    loc = obj.root_loc if obj.root_loc is not None else Vec3(0.0, 0.0, 0.0)
    dx = point.x - loc.x
    dy = point.y - loc.y
    if abs(dx) <= DBL_DEADZONE and abs(dy) <= DBL_DEADZONE:
        return True
    rot = obj.root_rotator if obj.root_rotator is not None else Rotator(0.0, 0.0, 0.0)
    rot = Rotator(rot.pitch, rot.yaw + obj.front_yaw_offset_deg, rot.roll)
    fwd = rotator_forward(rot)
    fx, fy = fwd.x, fwd.y
    l2 = fx * fx + fy * fy
    if l2 == 1.0:
        pass  # exact identity: no rescale regardless of Z
    elif l2 < DBL_EPS_NORM:
        fx = 0.0
        fy = 0.0
    else:
        inv = 1.0 / math.sqrt(l2)
        fx *= inv
        fy *= inv
    dot = fx * dx + fy * dy
    return dot > 0.0


# --------------------------- InteractSide filter --------------------------

def filter_interact_side(
    candidate_obj: Optional[InteractObject],
    subsystem_flag: Optional[int],
    request: Optional[RequestRecord],
) -> bool:
    """Model of BCS_TargetingFilterTask_InteractSide slot87 0x144dcd460.

    Returns True = FILTER OUT / remove candidate, False = keep.
    Note the inverted return at the end: returns ``not front_has_target``.
    * weak resolve +0xb8 is modelled by passing ``candidate_obj`` (None if it
      does not resolve); non-InteractObject unresolved/non-matching -> keep.
    * subsystem_flag is byte[BCS_SearchModeSubsystem+0x210] or None if no
      subsystem exists. Mismatch with obj.subsystem_tag (+0x2e8) -> filter out.
    * request is the 64-byte record from 0x144c7a260(handle) or None.
      Source position:
        - actor present and actor.root_loc present -> actor.root_loc
        - actor present and no root component   -> (0,0,0)
        - actor absent: if rec.source_vector == (0,0,0) -> keep (return False)
          else source_vector.
    """
    obj = candidate_obj
    if obj is None or not obj.is_interact_object:
        return False
    if subsystem_flag is not None and subsystem_flag != obj.subsystem_tag:
        return True
    if request is None:
        return False
    if request.actor is not None:
        if request.actor.root_loc is not None:
            src = request.actor.root_loc
        else:
            src = Vec3(0.0, 0.0, 0.0)
    else:
        if request.source_vector.is_zero():
            return False
        src = request.source_vector
    return not front_has_target(obj, src)


# --------------------------- ActorClass filter ----------------------------

def filter_actor_class(
    candidate_chain: Optional[Sequence[str]],
    required_classes: Sequence[str],
    ignored_classes: Sequence[str],
) -> bool:
    """Model of TargetingFilterTask_ActorClass slot87 0x144c7d870.

    Returns True = FILTER OUT. The exe compares the candidate object's class
    chain ([class+0x30], count [class+0x38]) against each filter class
    descriptor pointer; here filter classes are compared by name membership in
    ``candidate_chain`` (the candidate's own class + ancestors).
    1. candidate weak +0xb8 unresolved -> filter out (True).
    2. any ignored class matches -> filter out (True).
    3. any required class matches -> keep (False).
    4. no required match: return len(required_classes) > 0
       (empty required list -> keep; non-empty required with no match -> out).
    """
    if candidate_chain is None:
        return True
    chain = set(candidate_chain)
    if any(c in chain for c in ignored_classes):
        return True
    if any(c in chain for c in required_classes):
        return False
    return len(required_classes) > 0


# --------------------------- Occluded filter ------------------------------

@dataclass
class OccludedTraceHit:
    actor: Optional[Actor] = None


@dataclass
class OccludedResult:
    filtered: bool
    traces: int
    ignored: tuple = ()
    last_target: Optional[Vec3] = None
    last_start: Optional[Vec3] = None


def _actor_root_loc(actor: Optional[Actor]) -> Vec3:
    if actor is not None and actor.root_loc is not None:
        return actor.root_loc
    return Vec3(0.0, 0.0, 0.0)


ClosestPointFn = Callable[[Actor, Vec3], tuple]  # returns (returned_float, out_point)
OccludedTraceFn = Callable[[Vec3, Vec3, tuple], Optional[Actor]]


def filter_occluded(
    candidate_obj: Optional[InteractObject],
    candidate_flags: int,
    candidate_hit_loc: Vec3,
    candidate_weak_actor: Optional[Actor],
    source_actor: Optional[Actor],
    source_offset: Vec3,
    trace_channel: int,
    ignore_shape_components: bool,
    trace_fn: OccludedTraceFn,
    closest_point_fn: Optional[ClosestPointFn] = None,
    world_available: bool = True,
    max_iterations: int = 32,
) -> OccludedResult:
    """Model of BCS_TargetingFilterTask_Occluded slot87 0x144dcd600.

    Returns filtered=True when the candidate is occluded (removed).
    * candidate_flags +0xad bit1 set -> keep immediately (filtered=False).
    * unresolved candidate object, missing source actor, or no world -> keep.
    * TraceStart = source actor root loc (0,0,0 if no root) + SourceOffset.
    * TargetPoint default = candidate object root loc (0,0,0 if none).
      - flags bit0 set -> candidate_hit_loc (+0x28..+0x40).
      - else if weak actor at +0xd8 resolves: out = 0x142cca750(actor,
        &TraceStart, &outPoint, 0) (closest point; float returned). Only if
        returned float > 0.0 does TargetPoint become outPoint.
    * Query context ignores source_actor and candidate_obj, uses channel byte
      (task+0x28; ctor default 3; DT leaves default) and default response.
    * Loop up to 32 traces with 0x14262b360:
      - miss -> keep (False)
      - hit:
          if not ignore_shape_components (byte task+0x29 == 0) -> occluded (True)
          elif hit actor is None -> occluded (True)
          elif hit actor is NOT ShapeComponent class -> occluded (True)
          else (ignore_shape_components and hit actor IsA ShapeComponent):
              add hit actor to query ignore list and retry
      - loop exhausted after 32 shape hits -> keep (False).
    Updates weak globals 0x148b00c60/c68 on any occluding/hit-terminal path.
    """
    ignored: list[str] = []
    if candidate_flags & 0x02:
        return OccludedResult(False, 0, (), None, None)
    if candidate_obj is None or source_actor is None or not world_available:
        return OccludedResult(False, 0, (), None, None)

    start = _actor_root_loc(source_actor) + source_offset
    target: Optional[Vec3] = None
    if candidate_flags & 0x01:
        target = candidate_hit_loc
    else:
        if candidate_weak_actor is not None and closest_point_fn is not None:
            ret, out_point = closest_point_fn(candidate_weak_actor, start)
            if ret > 0.0:
                target = out_point
        if target is None:
            target = candidate_obj.root_loc if candidate_obj.root_loc is not None else Vec3(0.0, 0.0, 0.0)

    ignore_set = {source_actor.name, candidate_obj.name}
    seen_order = [source_actor.name, candidate_obj.name]
    traces = 0
    last_target = target
    for _ in range(max_iterations):
        traces += 1
        hit_result = trace_fn(start, target, tuple(seen_order))
        if hit_result is None:
            # trace miss (0x14262b360 returns false)
            return OccludedResult(False, traces, tuple(seen_order), target, start)
        if isinstance(hit_result, OccludedTraceHit):
            hit_actor = hit_result.actor  # may be None: hit present but weak actor unresolved
        else:
            hit_actor = hit_result
        if not ignore_shape_components or hit_actor is None or not hit_actor.is_shape_component:
            return OccludedResult(True, traces, tuple(seen_order), target, start)
        # ShapeComponent hit while ignore_shape_components is enabled: retry.
        if hit_actor.name not in ignore_set:
            ignore_set.add(hit_actor.name)
            seen_order.append(hit_actor.name)
    return OccludedResult(False, traces, tuple(seen_order), last_target, start)


# --------------------------- SortByDistance -------------------------------

@dataclass
class SortCandidate:
    obj: Optional[InteractObject]
    initial_score: float = 0.0
    score: float = 0.0

    def __post_init__(self) -> None:
        self.initial_score = f32(self.initial_score)
        self.score = self.initial_score


@dataclass
class SortTask:
    flags: int = 0x01          # byte +0x28: bit0 ascending (default 1), bit1 heap-sort variant (default 0)
    use_custom_metric: bool = False  # byte +0x30 (default 0)
    custom_metric_flag: bool = True  # byte +0x31 (default 1)

    @property
    def ascending(self) -> bool:
        return bool(self.flags & 0x01)

    @property
    def heap_sort_variant(self) -> bool:
        return bool(self.flags & 0x02)


CustomMetricFn = Callable[[InteractObject, Vec3, bool], float]


def _request_source_pos(rec: Optional[RequestRecord]) -> Vec3:
    """Source-position resolution shared by GetScore 0x144c7a990."""
    if rec is None:
        return Vec3(0.0, 0.0, 0.0)
    if rec.actor is not None:
        if rec.actor.root_loc is not None:
            return rec.actor.root_loc
        return Vec3(0.0, 0.0, 0.0)
    if rec.source_vector.is_zero():
        return Vec3(0.0, 0.0, 0.0)
    return rec.source_vector


def sort_get_score(
    task: SortTask,
    rec: Optional[RequestRecord],
    candidate: SortCandidate,
    custom_metric_fn: Optional[CustomMetricFn] = None,
) -> float:
    """Model of GetScore 0x144c7a990 -> float (single precision result)."""
    source = _request_source_pos(rec)
    obj = candidate.obj
    if obj is None:
        return 0.0
    if task.use_custom_metric:
        d = 0.0
        if custom_metric_fn is not None:
            d = f32(custom_metric_fn(obj, source, task.custom_metric_flag))
        if d >= 0.0:  # comiss d,0 ; jb falls back (NaN also has CF=1)
            return f32(d * d)
    loc = obj.root_loc if obj.root_loc is not None else Vec3(0.0, 0.0, 0.0)
    # exe subtracts/multiplies in double, then cvtsd2ss to a single-precision result
    dx = loc.x - source.x
    dy = loc.y - source.y
    dz = loc.z - source.z
    return f32(dx * dx + dy * dy + dz * dz)


def div_guard(numerator: float, denominator: float) -> float:
    """0x14297a570: numerator/denominator in doubles, or 0.0 when denom == 0."""
    if denominator == 0.0:
        return 0.0
    return numerator / denominator


def sort_by_distance(
    task: SortTask,
    rec: Optional[RequestRecord],
    candidates: list,
    custom_metric_fn: Optional[CustomMetricFn] = None,
) -> list:
    """Model of TargetingFilterTask_SortByDistance slot85 0x144c77be0.

    * Computes float score for each candidate (GetScore 0x144c7a990).
    * Tracks max = max(0.0, all scores) in single precision.
    * If every candidate produced a score and there is at least one:
        factor = +1.0 (double) if task.flags&1 else -1.0
        for each candidate:
            norm = score / max  (0.0 when max == 0; see div_guard 0x14297a570)
            candidate.score = f32(candidate.score + f32(norm * factor))
    * Sorts candidates ascending by candidate.score using either the
      introsort-style helper 0x144c75040 (task.flags&2 == 0) or the heap-sift
      helper 0x144c75cf0 (task.flags&2 != 0). Both compare ascending.
    * With DT defaults (flags=1) factor is +1 -> ascending normalized score ->
      nearest candidate first.
    * Python's sort is stable; the exe's introsort is not guaranteed stable for
      ties. Ties are not assigned a stronger ordering here.
    Returns the same list reordered in place (also returned for convenience).
    """
    if not candidates:
        return candidates
    scores = []
    for c in candidates:
        s = sort_get_score(task, rec, c, custom_metric_fn)
        scores.append(s)
    max_score = f32(0.0)
    for s in scores:
        # xmm7 starts 0 and uses maxss (single precision); scores are non-negative
        if s > max_score:
            max_score = s
    if len(scores) == len(candidates) and len(candidates) > 0:
        factor = DBL_ONE if task.ascending else DBL_NEG_ONE
        for c, s in zip(candidates, scores):
            norm = div_guard(float(s), float(max_score))
            # exe: movss existing float score -> cvtps2pd; mulsd norm*factor;
            # addsd; cvtpd2ps; store back (0x144c77d7e..0x144c77d99)
            c.score = f32(float(c.score) + norm * factor)
    candidates.sort(key=lambda c: c.score)
    return candidates


# --------------------------- Complex trace path ---------------------------

@dataclass
class TraceTask:
    trace_type: int = 0                       # byte +0x28 (0 Line,1 Sphere,2 Capsule,3 Box)
    trace_channel: int = 0                    # byte +0x29
    collision_profile: str = ""               # +0x2c FName; "NoCollision" selects channel branch
    radius: float = 10.0                      # +0x38
    capsule_half_height: float = 10.0         # +0x60
    box_half_x: float = 10.0                  # +0x88
    box_half_y: float = 10.0                  # +0xb0
    box_half_z: float = 10.0                  # +0xd8
    rotation: Rotator = field(default_factory=lambda: Rotator(0.0, 0.0, 0.0))  # +0x100
    length: float = 10.0                      # +0x118
    source_offset: Vec3 = field(default_factory=lambda: Vec3(0.0, 0.0, 0.0))  # +0x140
    explicit_direction: Vec3 = field(default_factory=lambda: Vec3(0.0, 0.0, 0.0))  # +0x158
    flags: int = 0x02                         # +0x170; ctor default (old&0xf2)|2


def normalize_trace_direction(v: Vec3) -> Vec3:
    """Direction normalization at start of complex trace 0x144c78390.

    len2 == 1.0 -> unchanged; len2 < 1e-8 -> (0,0,0); else v / sqrt(len2).
    """
    l2 = v.len_sq()
    if l2 == 1.0:
        return v
    if l2 < DBL_EPS_NORM:
        return Vec3(0.0, 0.0, 0.0)
    inv = 1.0 / math.sqrt(l2)
    return v * inv


def trace_direction_getter(task: TraceTask, rec: Optional[RequestRecord]) -> Vec3:
    """Model of slot93 getter 0x144c7b7b0 (default trace direction).

    ExplicitTraceDirection (task+0x158..+0x168) non-zero -> return it.
    Else if rec exists and rec.actor exists -> source actor forward vector
    (0x142bae230 actor rotation -> 0x141260e10 rotator->vector; 0x144c7a6d0 is
    the alternative path when the actor lookup fails, same semantic).
    Else (0,0,0).
    """
    if not task.explicit_direction.is_zero():
        return task.explicit_direction
    if rec is not None and rec.actor is not None:
        rot = rec.actor.root_rotator if rec.actor.root_rotator is not None else Rotator(0.0, 0.0, 0.0)
        return rotator_forward(rot)
    return Vec3(0.0, 0.0, 0.0)


@dataclass
class TracePlan:
    direction: Vec3
    start: Vec3
    end: Vec3
    trace_type: int
    shape_id: int
    shape: dict
    rotation: Rotator
    channel_mode: str        # "channel" (profile == "NoCollision") or "profile"
    channel_or_profile: object
    query_complex_flag: bool  # byte task+0x170 & 1 passed to query params ctor
    ignore_actors: tuple


def plan_complex_trace(
    task: TraceTask,
    rec: Optional[RequestRecord],
    additional_ignore_actors: Sequence[str] = (),
) -> TracePlan:
    """Model of the complex trace path 0x144c78390 (active-request path).

    * world = world(rec.actor) or world(rec.actor2) or task world (modelled by
      caller providing rec).
    * direction = 0x144c7b700 -> trace_direction_getter; normalize.
    * start = source location + task.source_offset. Source location comes from
      slot95 0x144c7ac70: rec null -> (0,0,0); rec.actor present ->
      0x142400550(actor, out) (actor location, modelled as actor.root_loc or
      zero if no root); rec.actor absent -> rec.source_vector (+0x10..+0x28).
    * end = start + normalized_direction * task.length.
    * rotation = task.rotation for TraceType 2 (Capsule) and 3 (Box), zero
      rotator otherwise.
    * shape encodings at 0x144c78390:
        Sphere  -> {dword 2, radius}, radius = task.radius
        Capsule -> {dword 3, radius, half_height}
        Box     -> {dword 1, x, y, z}
        Line    -> no shape
    * Query branch: qword[task+0x2c] compared to "NoCollision" via 0x14130a6e0.
        equal     -> channel branch using 0x14283de60(byte[task+0x29])
        different -> profile branch using task.collision_profile
    * Ignore actors helper 0x144c7bbb0:
        byte[task+0x170] & 4 -> add rec.actor (if non-null)
        byte[task+0x170] & 8 -> add rec.actor2 (if non-null)
        plus additional actors from slot87 getter (0x1426195f0).
    * byte[task+0x170] & 1 is passed to query params ctor 0x142612f60.
    """
    direction = normalize_trace_direction(trace_direction_getter(task, rec))
    source_loc = Vec3(0.0, 0.0, 0.0)
    if rec is not None:
        if rec.actor is not None:
            if rec.actor.root_loc is not None:
                source_loc = rec.actor.root_loc
        else:
            source_loc = rec.source_vector
    start = source_loc + task.source_offset
    end = start + direction * task.length
    tt = int(task.trace_type) & 0xFF
    shape_id = TRACE_TYPE_SHAPE_ID.get(tt, 0)
    if tt == 1:
        shape = {"type": 2, "radius": task.radius}
    elif tt == 2:
        shape = {"type": 3, "radius": task.radius, "half_height": task.capsule_half_height}
    elif tt == 3:
        shape = {"type": 1, "x": task.box_half_x, "y": task.box_half_y, "z": task.box_half_z}
    else:
        shape = {}
    rotation = task.rotation if tt in (2, 3) else Rotator(0.0, 0.0, 0.0)
    if task.collision_profile == "NoCollision":
        channel_mode = "channel"
        channel_or_profile = task.trace_channel
    else:
        channel_mode = "profile"
        channel_or_profile = task.collision_profile
    ignore = []
    if task.flags & 0x04 and rec is not None and rec.actor is not None:
        ignore.append(rec.actor.name)
    if task.flags & 0x08 and rec is not None and rec.actor2 is not None:
        ignore.append(rec.actor2.name)
    ignore.extend(additional_ignore_actors)
    return TracePlan(
        direction=direction,
        start=start,
        end=end,
        trace_type=tt,
        shape_id=shape_id,
        shape=shape,
        rotation=rotation,
        channel_mode=channel_mode,
        channel_or_profile=channel_or_profile,
        query_complex_flag=bool(task.flags & 0x01),
        ignore_actors=tuple(ignore),
    )


def dt_target_preset_trace_task(include_inferred_bool_bits: bool = True) -> TraceTask:
    """Build the runtime TraceTask for DT_TargetPreset_Interact/Trace_0.

    Note on +0x170 bits: ctor default sets bit1 only (0x02). The cooked preset
    serializes bComplexTrace=true and bIgnoreSourceActor=true, but the exact
    UPROPERTY->bit assignment is inferred from how the bits are consumed:
      bit0 = complex query flag (passed as 4th arg to query params ctor)
      bit2 = ignore rec->actor (source actor) in 0x144c7bbb0
    This function sets bits 0 and 2 when include_inferred_bool_bits=True,
    yielding flags=0x07; see analysis json hypotheses H1/H2.
    """
    flags = 0x02
    if include_inferred_bool_bits:
        flags |= 0x01 | 0x04
    return TraceTask(
        trace_type=TRACE_TYPE_ENUM["Sphere"],
        trace_channel=2,  # display name ETraceTypeQuery::TraceTypeQuery3; raw enum numeric not asserted
        collision_profile="NoCollision",
        radius=5.0,
        length=100.0,
        source_offset=Vec3(0.0, 0.0, 80.0),
        explicit_direction=Vec3(0.0, 0.0, 0.0),
        flags=flags,
    )


# --------------------------- Hit -> result conversion ---------------------

def new_result_defaults() -> dict:
    """Defaults written by 0x144c7c910 before copying the 0x100 hit bytes."""
    return {
        "hit_field_plus4": 1.0,
        "field_plus_a4": -1,
        "weak_plus_c8": 0,
        "score_plus100": 0.0,
        "copied_bytes": 0x100,
    }


def convert_hits_to_results(
    existing_result_objects: Sequence[Optional[InteractObject]],
    hit_objects: Sequence[Optional[InteractObject]],
) -> list:
    """Model of 0x144c7c910(task, &requestId, hits +0x150).

    For each 0x100-byte hit:
      obj = resolve weak object at hit+0xb8; unresolved/null -> skip.
      dedupe against resolved +0xb8 objects of already-present result entries;
      if duplicate -> skip.
      else append new 0x108 result entry (zero 0x100, defaults written, weak
      ptr struct at +0xc8 = {0,-1,0}, score at +0x100 = 0.0f), copy hit bytes.
    Returns the list of newly appended objects (in order).
    """
    seen = {o.name for o in existing_result_objects if o is not None}
    added = []
    for hit_obj in hit_objects:
        if hit_obj is None:
            continue
        if hit_obj.name in seen:
            continue
        seen.add(hit_obj.name)
        added.append(hit_obj)
    return added


# ---------------------------------------------------------------------------
# Verification (self test + optional exe byte checks)
# ---------------------------------------------------------------------------

def self_test() -> int:
    """Deterministic vector checks for the reference model. Returns #failures."""
    failures = []

    def check(name, cond, detail=""):
        if not cond:
            failures.append(f"{name}: {detail}")

    # --- front yaw helper ---
    o = InteractObject(front_restricted=True, root_loc=Vec3(0, 0, 0), root_rotator=Rotator(0, 0, 0))
    check("front/off", front_has_target(InteractObject(front_restricted=False), Vec3(-5, 0, 0)) is True)
    check("front/front", front_has_target(o, Vec3(10, 0, 0)) is True)
    check("front/behind", front_has_target(o, Vec3(-10, 0, 0)) is False)
    check("front/perpendicular-strict", front_has_target(o, Vec3(0, 10, 0)) is False)
    check("front/z-ignored", front_has_target(o, Vec3(10, 0, 999)) is True)
    oy = InteractObject(front_restricted=True, root_rotator=Rotator(0, 0, 0), front_yaw_offset_deg=50.0)
    import math
    p60 = Vec3(10 * math.cos(math.radians(60)), 10 * math.sin(math.radians(60)), 0)
    p40 = Vec3(10 * math.cos(math.radians(40)), 10 * math.sin(math.radians(40)), 0)
    p160 = Vec3(10 * math.cos(math.radians(160)), 10 * math.sin(math.radians(160)), 0)
    check("yaw/offset60-in", front_has_target(oy, p60) is True)
    check("yaw/offset40-in", front_has_target(oy, p40) is True)
    check("yaw/offset160-out", front_has_target(oy, p160) is False)
    check("deadzone/behind", front_has_target(o, Vec3(-5e-5, -5e-5, 0)) is True)
    check("deadzone/out-behind", front_has_target(o, Vec3(-2e-4, 0, 0)) is False)
    check("gimbal/zero-xy", front_has_target(InteractObject(front_restricted=True, root_rotator=Rotator(-90, 0, 0)), Vec3(10, 0, 0)) is False)

    # --- InteractSide ---
    obj = InteractObject(front_restricted=True, root_rotator=Rotator(0, 0, 0), subsystem_tag=0)
    rec_front = RequestRecord(actor=Actor(root_loc=Vec3(5, 0, 0)))
    rec_behind = RequestRecord(actor=Actor(root_loc=Vec3(-5, 0, 0)))
    check("interact/mismatch", filter_interact_side(obj, 1, rec_front) is True)
    check("interact/front", filter_interact_side(obj, 0, rec_front) is False)
    check("interact/behind", filter_interact_side(obj, 0, rec_behind) is True)
    check("interact/no-subsystem", filter_interact_side(obj, None, rec_front) is False)
    check("interact/no-rec", filter_interact_side(obj, None, None) is False)
    check("interact/non-interact", filter_interact_side(InteractObject(is_interact_object=False), None, rec_behind) is False)
    check("interact/no-root-src-zero", filter_interact_side(obj, None, RequestRecord(actor=Actor(root_loc=None))) is False)
    check("interact/rec-vector-zero", filter_interact_side(obj, None, RequestRecord(actor=None, source_vector=Vec3(0, 0, 0))) is False)
    check("interact/rec-vector-front", filter_interact_side(obj, None, RequestRecord(actor=None, source_vector=Vec3(5, 0, 0))) is False)
    check("interact/rec-vector-behind", filter_interact_side(obj, None, RequestRecord(actor=None, source_vector=Vec3(-5, 0, 0))) is True)

    # --- ActorClass ---
    chain = ("BP_InteractObject_Rabbit", "BP_InteractObject", "BCS_InteractObject", "Actor")
    check("class/empty-required", filter_actor_class(chain, [], []) is False)
    check("class/required-match", filter_actor_class(chain, ["BP_InteractObject_Rabbit"], []) is False)
    check("class/required-miss", filter_actor_class(chain, ["BP_Other"], []) is True)
    check("class/ignored-match", filter_actor_class(chain, ["BP_InteractObject_Rabbit"], ["BP_InteractObject_Rabbit"]) is True)
    check("class/null-obj", filter_actor_class(None, [], []) is True)

    # --- Occluded ---
    src = Actor(name="player", root_loc=Vec3(0, 0, 0))
    cand = InteractObject(name="reward", root_loc=Vec3(50, 0, 0))
    calls = []

    def miss_trace(start, target, ignore):
        calls.append((start, target, ignore))
        return None

    r0 = filter_occluded(cand, 0x02, Vec3(0, 0, 0), None, src, Vec3(0, 0, 80), 3, True, miss_trace)
    check("occl/skip-bit1", r0.filtered is False and r0.traces == 0)
    r1 = filter_occluded(cand, 0x00, Vec3(0, 0, 0), None, src, Vec3(0, 0, 80), 3, True, miss_trace)
    check("occl/start-target", r1.filtered is False and len(calls) == 1 and calls[0][0] == Vec3(0, 0, 80) and calls[0][1] == Vec3(50, 0, 0), str(calls))
    check("occl/initial-ignore", set(calls[0][2]) == {"player", "reward"})
    calls.clear()
    hit_loc = Vec3(49, 1, 80)
    r2 = filter_occluded(cand, 0x01, hit_loc, None, src, Vec3(0, 0, 80), 3, True, miss_trace)
    check("occl/hitloc-target", calls[0][1] == hit_loc)
    # closest point override
    calls.clear()
    hit_actor = Actor(name="corpse", is_shape_component=False)
    r3 = filter_occluded(
        cand, 0x00, Vec3(0, 0, 0), hit_actor, src, Vec3(0, 0, 80), 3, True,
        miss_trace, closest_point_fn=lambda a, p: (2.5, Vec3(42, 0, 80)),
    )
    check("occl/closest-override", calls[0][1] == Vec3(42, 0, 80))
    calls.clear()
    r4 = filter_occluded(
        cand, 0x00, Vec3(0, 0, 0), hit_actor, src, Vec3(0, 0, 80), 3, True,
        miss_trace, closest_point_fn=lambda a, p: (-1.0, Vec3(42, 0, 80)),
    )
    check("occl/closest-negative-fallback", calls[0][1] == Vec3(50, 0, 0))
    # non-shape hit occludes
    non_shape = Actor(name="wall", is_shape_component=False)
    r5 = filter_occluded(cand, 0x00, Vec3(0, 0, 0), None, src, Vec3(0, 0, 80), 3, True, lambda s, t, ig: non_shape)
    check("occl/non-shape-occludes", r5.filtered is True and r5.traces == 1)
    # shape hit ignored then non-shape occludes
    shape_hit = Actor(name="shield", is_shape_component=True)
    seq = [shape_hit, non_shape]
    seen_ignores = []

    def seq_trace(start, target, ignore):
        seen_ignores.append(tuple(ignore))
        return seq.pop(0)

    r6 = filter_occluded(cand, 0x00, Vec3(0, 0, 0), None, src, Vec3(0, 0, 80), 3, True, seq_trace)
    check("occl/shape-retry", r6.filtered is True and r6.traces == 2 and "shield" in seen_ignores[1], str(seen_ignores))
    # 32 shape hits -> not occluded
    n_calls = 0

    def always_shape(start, target, ignore):
        nonlocal n_calls
        n_calls += 1
        return Actor(name=f"shape{n_calls}", is_shape_component=True)

    r7 = filter_occluded(cand, 0x00, Vec3(0, 0, 0), None, src, Vec3(0, 0, 80), 3, True, always_shape)
    check("occl/32-exhausted-keep", r7.filtered is False and r7.traces == 32 and n_calls == 32, str((r7.filtered, r7.traces, n_calls)))
    # ignore_shape_components False -> first shape hit occludes
    r8 = filter_occluded(cand, 0x00, Vec3(0, 0, 0), None, src, Vec3(0, 0, 80), 3, False, lambda s, t, ig: shape_hit)
    check("occl/flag-off-shape-occludes", r8.filtered is True and r8.traces == 1)

    # --- SortByDistance ---
    src_rec = RequestRecord(actor=Actor(root_loc=Vec3(0, 0, 0)))
    a = InteractObject(name="a", root_loc=Vec3(1, 0, 0))
    b = InteractObject(name="b", root_loc=Vec3(0, 2, 0))
    c = InteractObject(name="c", root_loc=Vec3(0, 0, 3))
    cands = [SortCandidate(c), SortCandidate(a), SortCandidate(b)]
    task = SortTask()
    sort_by_distance(task, src_rec, cands)
    order = [x.obj.name for x in cands]
    scores = {x.obj.name: x.score for x in cands}
    check("sort/default-nearest-first", order == ["a", "b", "c"], str(order))
    check("sort/default-norm-scores", scores["a"] == f32(1.0 / 9.0) and scores["b"] == f32(4.0 / 9.0) and scores["c"] == 1.0, str(scores))
    cands2 = [SortCandidate(c), SortCandidate(a), SortCandidate(b)]
    sort_by_distance(SortTask(flags=0x00), src_rec, cands2)
    order2 = [x.obj.name for x in cands2]
    check("sort/descending-farthest-first", order2 == ["c", "b", "a"], str(order2))
    check("sort/descending-negative-scores", cands2[0].score == -1.0 and cands2[1].score == f32(-4.0 / 9.0) and cands2[2].score == f32(-1.0 / 9.0), str([x.score for x in cands2]))
    # max == 0 -> norm 0, no change to existing scores
    z1 = SortCandidate(InteractObject(name="z1", root_loc=Vec3(0, 0, 0)), initial_score=0.25)
    z2 = SortCandidate(InteractObject(name="z2", root_loc=Vec3(0, 0, 0)), initial_score=0.50)
    cands3 = [z1, z2]
    sort_by_distance(SortTask(), src_rec, cands3)
    check("sort/max-zero-no-change", z1.score == 0.25 and z2.score == 0.50, str((z1.score, z2.score)))
    # custom metric path: d>=0 -> d*d; d<0 -> fallback root distance
    cm_cands = [SortCandidate(InteractObject(name="m", root_loc=Vec3(0, 0, 10)))]
    st = SortTask(use_custom_metric=True, custom_metric_flag=True)
    sc = sort_get_score(st, src_rec, cm_cands[0], custom_metric_fn=lambda o, s, flag: 2.5)
    check("sort/custom-metric-d2", sc == f32(6.25), str(sc))
    sc2 = sort_get_score(st, src_rec, cm_cands[0], custom_metric_fn=lambda o, s, flag: -1.0)
    check("sort/custom-metric-fallback", sc2 == 100.0, str(sc2))
    # div_guard max==0 returns 0
    check("div_guard/zero", div_guard(5.0, 0.0) == 0.0 and div_guard(6.0, 3.0) == 2.0)

    # --- Trace geometry ---
    dt_task = dt_target_preset_trace_task()
    player = Actor(name="player", root_loc=Vec3(0, 0, 100), root_rotator=Rotator(0, 0, 0))
    plan = plan_complex_trace(dt_task, RequestRecord(actor=player))
    check("trace/dt-start", plan.start == Vec3(0, 0, 180), str(plan.start))
    check("trace/dt-end", plan.end == Vec3(100, 0, 180), str(plan.end))
    check("trace/dt-shape", plan.shape == {"type": 2, "radius": 5.0}, str(plan.shape))
    check("trace/dt-channel", plan.channel_mode == "channel")
    check("trace/dt-ignore-source", plan.ignore_actors == ("player",), str(plan.ignore_actors))
    check("trace/dt-complex-flag", plan.query_complex_flag is True)
    # explicit direction overrides actor
    t2 = TraceTask(trace_type=3, collision_profile="BlockAll", box_half_x=1.0, box_half_y=2.0, box_half_z=3.0,
                   explicit_direction=Vec3(0, 3, 4), length=10.0, rotation=Rotator(1, 2, 3))
    p2 = plan_complex_trace(t2, RequestRecord(actor=player))
    check("trace/explicit-dir-normalize",
          abs(p2.direction.x) < 1e-15 and abs(p2.direction.y - 0.6) < 1e-15 and abs(p2.direction.z - 0.8) < 1e-15,
          str(p2.direction))
    check("trace/box-shape", p2.shape == {"type": 1, "x": 1.0, "y": 2.0, "z": 3.0} and p2.rotation == Rotator(1, 2, 3))
    check("trace/profile-branch", p2.channel_mode == "profile" and p2.channel_or_profile == "BlockAll")
    check("trace/flags-default-bit1", TraceTask().flags == 0x02)
    t_ign = TraceTask(flags=0x02 | 0x04 | 0x08)
    p3 = plan_complex_trace(t_ign, RequestRecord(actor=player, actor2=Actor(name="instigator")))
    check("trace/ignore-bits-2-3", p3.ignore_actors == ("player", "instigator") and p3.query_complex_flag is False, str(p3))
    # normalization edge cases
    check("trace/norm-unit", normalize_trace_direction(Vec3(1, 0, 0)) == Vec3(1, 0, 0))
    check("trace/norm-small-zero", normalize_trace_direction(Vec3(1e-5, 0, 0)) == Vec3(0, 0, 0))
    n = normalize_trace_direction(Vec3(3, 4, 0))
    check("trace/norm-345", abs(n.x - 0.6) < 1e-12 and abs(n.y - 0.8) < 1e-12)
    # capsule shape
    tc = TraceTask(trace_type=2, radius=7.0, capsule_half_height=11.0, flags=2)
    pc = plan_complex_trace(tc, RequestRecord(actor=player))
    check("trace/capsule-shape", pc.shape == {"type": 3, "radius": 7.0, "half_height": 11.0}, str(pc.shape))

    # --- Hit -> result conversion ---
    A = InteractObject(name="A")
    B = InteractObject(name="B")
    C = InteractObject(name="C")
    added = convert_hits_to_results([A], [B, B, None, A, C])
    check("convert/dedupe", [x.name for x in added] == ["B", "C"], str([x.name for x in added]))
    d = new_result_defaults()
    check("convert/defaults", d == {"hit_field_plus4": 1.0, "field_plus_a4": -1, "weak_plus_c8": 0, "score_plus100": 0.0, "copied_bytes": 0x100})

    # --- DT preset sanity ---
    check("dt/order", DT_TARGET_PRESET_INTERACT["tasks_in_order"][0] == "TargetingSelectionTask_Trace_0"
          and DT_TARGET_PRESET_INTERACT["tasks_in_order"][-1] == "TargetingFilterTask_SortByDistance_0")
    check("dt/occluded-defaults", OCCLUDED_DEFAULT_WORD_28 == 0x0103
          and OCCLUDED_DEFAULT_CHANNEL == 3 and OCCLUDED_DEFAULT_IGNORE_SHAPE is True
          and DT_TARGET_PRESET_INTERACT["occluded"]["SourceOffset"] == (0.0, 0.0, 80.0))
    check("dt/sort-defaults", SORT_DEFAULT_FLAGS == 1 and SORT_DEFAULT_METRIC_WORD_30 == 0x0100)
    check("dt/trace-defaults", TRACE_DEFAULT_FLAGS_RO_170 == 0x02 and TRACE_DEFAULT_TYPE_LINE == 0)

    if failures:
        print("SELF-TEST FAILURES:")
        for f in failures:
            print("  -", f)
    else:
        print("self-test: ALL PASS")
    return len(failures)


class MiniPE:
    """Minimal PE mapper (pure stdlib) for exe signature checks."""

    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValueError("not a PE file (missing PE signature)")
        coff = pe_off + 4
        self.machine, self.n_sections = struct.unpack_from("<HH", data, coff)
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ (0x20b), got 0x{magic:x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.sections = []
        sec_off = opt + opt_size
        for i in range(self.n_sections):
            o = sec_off + i * 40
            name = data[o:o + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, o + 8)
            self.sections.append((name, vaddr, vsize, rptr, rsize))

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for _name, vaddr, vsize, rptr, rsize in self.sections:
            span = max(vsize, rsize)
            if vaddr <= rva < vaddr + span:
                off = rptr + (rva - vaddr)
                if off >= len(self.data):
                    raise ValueError(f"VA 0x{va:x} outside file")
                return off
        raise ValueError(f"VA 0x{va:x} not mapped in any section")

    def bytes(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        return self.data[off:off + n]

    def cstr(self, va: int) -> bytes:
        off = self.va_to_off(va)
        end = self.data.find(b"\0", off)
        if end < 0:
            end = len(self.data)
        return self.data[off:end]


def verify_exe(path: str) -> int:
    with open(path, "rb") as f:
        data = f.read()
    failures = []
    size = len(data)
    sha = hashlib.sha256(data).hexdigest()
    print(f"exe: {path}")
    print(f"size: {size}")
    print(f"sha256: {sha}")
    if size != EXE_EXPECTED_SIZE:
        failures.append(f"size mismatch: {size} != {EXE_EXPECTED_SIZE}")
    if sha != EXE_EXPECTED_SHA256:
        failures.append(f"sha256 mismatch: {sha} != {EXE_EXPECTED_SHA256}")
    pe = MiniPE(data)
    if pe.image_base != IMAGE_BASE:
        failures.append(f"image base mismatch: 0x{pe.image_base:x}")
    checked = 0
    for va, sig_hex in SIGS.items():
        sig = bytes.fromhex(sig_hex)
        got = pe.bytes(va, len(sig))
        checked += 1
        if got != sig:
            failures.append(f"sig mismatch at 0x{va:x}: expected {sig_hex}, got {got.hex()}")
    # constants
    for va, (kind, expected) in CONSTANTS.items():
        checked += 1
        if kind == "double":
            got = struct.unpack("<d", pe.bytes(va, 8))[0]
            if not (got == expected or (math.isclose(got, expected, rel_tol=0, abs_tol=1e-15) if expected in (DBL_EPS_NORM, DBL_DEADZONE, DBL_DEG2RAD) else False)):
                failures.append(f"constant mismatch at 0x{va:x}: {got} != {expected}")
        else:
            got = struct.unpack("<f", pe.bytes(va, 4))[0]
            if got != expected:
                failures.append(f"constant mismatch at 0x{va:x}: {got} != {expected}")
    # strings
    for s, va in WIDE_STRINGS.items():
        checked += 1
        raw = s.encode("utf-16le") + b"\0\0"
        got = pe.bytes(va, len(raw))
        if got != raw:
            failures.append(f"wide string mismatch at 0x{va:x} for {s!r}: {got[:32].hex()}")
    for s, va in ASCII_STRINGS.items():
        checked += 1
        raw = s.encode("ascii") + b"\0"
        got = pe.bytes(va, len(raw))
        if got != raw:
            failures.append(f"ascii string mismatch at 0x{va:x} for {s!r}: {got[:32]!r}")
    print(f"exe checks: {checked} checked, {len(failures)} failed")
    if failures:
        for f in failures:
            print("  FAIL:", f)
        return 1
    print("exe verification: ALL PASS")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true", help="run reference self-tests and optional exe checks")
    ap.add_argument("--exe", default="", help="path to shipping exe (optional; default checks if EXE_DEFAULT exists)")
    ap.add_argument("--dump", action="store_true", help="print the DT preset + address summary as JSON")
    args = ap.parse_args(argv)
    if args.dump:
        out = {
            "addresses": {k: hex(v) for k, v in FUNCS.items()},
            "dt_target_preset_interact": DT_TARGET_PRESET_INTERACT,
        }
        print(json.dumps(out, indent=2))
        return 0
    if not args.verify:
        ap.print_help()
        return 0
    failures = self_test()
    exe = args.exe
    import os
    if not exe and os.path.exists(EXE_DEFAULT):
        exe = EXE_DEFAULT
    if exe:
        failures += verify_exe(exe)
    else:
        print("exe checks skipped: shipping exe not found at default path and --exe not supplied")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
