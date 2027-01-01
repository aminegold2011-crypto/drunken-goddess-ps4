#!/usr/bin/env python3
"""Cross-check the p47 recovered A/V cue events against peer task p13.

p13 (agent-2) recovered a broader 42-command cue table
(analysis/rev/av_cues_recovered.json on agent-2/p13, 1782 cue events).  The
peer artifact is ~6.8 MB and is intentionally NOT committed here.  This tool
reads a local copy of p13's JSON (default: the temp-file copy used during the
p47 cross-check), compares it with the p47 23-command extraction, and writes a
compact deterministic delta artifact:

    analysis/rev/av_cue_p13_crosscheck.json

Usage:
  python tools/rev/crosscheck_p13.py
  python tools/rev/crosscheck_p13.py --p13 PATH --out PATH

The committed crosscheck JSON is an input to build_av_cue_dossier.py, so the
dossier build is reproducible without the p13 temp file or the original exe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import av_cue_extract as E  # noqa: E402
import av_cue_semantics as S  # noqa: E402

DEFAULT_P13 = Path(
    r"C:\Users\RDP\AppData\Local\Temp\opencode\p13_av_cues_recovered.json"
)
DEFAULT_OUT = REPO / "analysis" / "rev" / "av_cue_p13_crosscheck.json"
SCHEMA = "dgps4.av-cue-p13-crosscheck/1"


def _evidence() -> dict:
    """Exe evidence for the VoiceSyncDialogue voice-gating correction."""
    return {
        "command": "VoiceSyncDialogue",
        "own_channel_policy": list(S.COMMAND_SEMANTICS["VoiceSyncDialogue"]["channels"]),
        "peer_channel_policy": ["voice", "text"],
        "summary": (
            "VoiceSyncDialogue inherits DialogueNoVoice (+0xc0=1) and sets the "
            "additional UI voice-sync byte +0xc1=1. dialogue_exec only enters the "
            "voice-playback branch when *(byte *)(param_1 + 0x18) == 0, i.e. "
            "+0xc0 == 0. VoiceSyncDialogue therefore never starts automatic or "
            "explicit Voice playback; p13's 12 auto-voice refs for this class are "
            "over-attributed. +0xc1 is passed to the UI subsystem as a voice-sync "
            "parameter."
        ),
        "addresses": {
            "VoiceSyncDialogue_ctor": "0x144d8c660",
            "DialogueNoVoice_ctor": "0x144d7e720",
            "Dialogue_ctor": "0x144d7bee0",
            "dialogue_exec": "0x144d7c790",
            "ui_voice_sync_call_a": "0x144de2ce0",
            "ui_voice_sync_call_b": "0x144de29b0",
            "VoiceSyncDialogue_vtable": "0x147891320",
        },
        "exe_facts": [
            "DialogueNoVoice ctor 0x144d7e720 calls Dialogue ctor 0x144d7bee0 and "
            "stores byte +0xc0 = 1 (voice playback suppressed).",
            "VoiceSyncDialogue ctor 0x144d8c660 calls DialogueNoVoice ctor "
            "0x144d7e720 and additionally stores byte +0xc1 = 1 (voice-sync UI flag).",
            "dialogue_exec 0x144d7c790 gates the entire Voice branch on "
            "*(byte *)(param_1 + 0x18) == 0 (object offset 0xc0; 0x18 is the "
            "dialogue object pointer's +0x18 byte); +0xc0=1 skips voice start.",
            "dialogue_exec copies +0xc1 into the UI parameter structure passed to "
            "0x144de2ce0 / 0x144de29b0; that is the voice-sync request, not an "
            "automatic audio asset play.",
        ],
        "own_verification": {
            "file": "analysis/rev/av_cue_exe_verification.json",
            "checks": [
                "constructors: VoiceSyncDialogue ctor stored +0xc0/+0xc1 bytes "
                "and call to DialogueNoVoice ctor",
                "executor_calls: VoiceSyncDialogue executes 0x144d7c790",
            ],
        },
        "recommended_peer_action": (
            "Change VoiceSyncDialogue channels to ['text'], suppress automatic "
            "voice refs for its 12 events, and keep confirming that +0xc1 is a "
            "UI voice-sync flag separately from asset playback."
        ),
    }


def _p13_file_info(path: Path, data: bytes) -> dict:
    return {
        "file": path.name,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "committed": False,
        "note": (
            "Compact crosscheck is committed as "
            "analysis/rev/av_cue_p13_crosscheck.json; the full peer JSON is not "
            "copied into this repo."
        ),
    }


def _sig_refs(refs: list[dict]) -> list[list]:
    out = []
    for r in refs:
        out.append([
            r.get("role"),
            r.get("kind"),
            r.get("logical_path"),
            r.get("status"),
        ])
    out.sort(key=lambda row: tuple("" if x is None else str(x) for x in row))
    return out


def _compact_ref(ref: dict) -> dict:
    return {
        "role": ref.get("role"),
        "kind": ref.get("kind"),
        "logical_path": ref.get("logical_path"),
        "status": ref.get("status"),
        "sha256": ref.get("sha256"),
        "asset_name": ref.get("asset_name"),
        "category": ref.get("category"),
        "member_sha256s": ref.get("member_sha256s"),
    }


def build_crosscheck(p13_path: Path) -> dict:
    raw = p13_path.read_bytes()
    p13 = json.loads(raw.decode("utf-8"))
    resolver = E.AssetResolver()
    own_events = E.extract_events(resolver)
    own_voice = E.build_voice_links(resolver, own_events)

    own_by_node = {e["node_id"]: e for e in own_events}
    p13_cmds = set(S.COMMANDS)
    peer_all = p13["cue_events"]
    peer_scoped = [e for e in peer_all if e.get("command") in p13_cmds]
    peer_extra = [e for e in peer_all if e.get("command") not in p13_cmds]
    peer_by_node = {e["node_id"]: e for e in peer_scoped}

    if len(peer_by_node) != len(peer_scoped):
        raise SystemExit("duplicate p13 node_id inside p47 scope")

    own_keys = set(own_by_node)
    peer_keys = set(peer_by_node)
    inter = sorted(own_keys & peer_keys)
    own_only = sorted(own_keys - peer_keys)
    peer_only = sorted(peer_keys - own_keys)

    # Command counts must match for the 23 scoped commands.
    own_counts = Counter(e["command"] for e in own_events)
    peer_counts = Counter(e["command"] for e in peer_scoped)
    command_counts = {}
    for cmd in S.COMMANDS:
        command_counts[cmd] = {
            "own": own_counts.get(cmd, 0),
            "p13": peer_counts.get(cmd, 0),
            "match": own_counts.get(cmd, 0) == peer_counts.get(cmd, 0),
        }

    # Defaults comparison over the 23 commands.
    peer_sem = p13.get("command_semantics", {})
    default_deltas = {}
    for cmd in S.COMMANDS:
        od = S.COMMAND_DEFAULTS[cmd]
        pd = (peer_sem.get(cmd) or {}).get("defaults", {})
        fields = {}
        for field in sorted(set(od) | set(pd)):
            ov = od.get(field, "<missing>")
            pv = pd.get(field, "<missing>")
            if ov != pv:
                fields[field] = {"own": ov, "p13": pv}
        if fields:
            if cmd == "DialogueNoVoice":
                note = (
                    "p13 omits the null default for Voice on DialogueNoVoice; the "
                    "field is still present-but-suppressed in own semantics "
                    "(Voice None + defaulted)."
                )
            elif cmd in ("AcceptDialogue", "ChoiceDialogue"):
                note = (
                    "p13 omits Style='EBCS_DialogueStyle::Default' for %s; own "
                    "defaults include it (ctor writes byte +0xa8=0; enum name "
                    "from class metadata/observed properties)." % cmd
                )
            else:
                note = "unexpected default delta"
            default_deltas[cmd] = {"fields": fields, "note": note}

    # Per-event effective-property deltas: missing keys and float32 rounding.
    presence_deltas = Counter()
    float_rounding_deltas = Counter()
    semantic_deltas = Counter()
    semantic_examples = []
    float_examples = {}
    defaulted_set_deltas = Counter()
    for node in inter:
        o = own_by_node[node]
        q = peer_by_node[node]
        oe = o["effective_properties"]
        qe = q["effective_properties"]
        for prop in set(oe) | set(qe):
            if prop not in qe:
                presence_deltas[(o["command"], prop, "missing_in_p13")] += 1
            elif prop not in oe:
                presence_deltas[(o["command"], prop, "missing_in_own")] += 1
            elif oe[prop] != qe[prop]:
                a, b = oe[prop], qe[prop]
                if (
                    isinstance(a, (int, float))
                    and isinstance(b, (int, float))
                    and not isinstance(a, bool)
                    and not isinstance(b, bool)
                    and abs(float(a) - float(b)) < 1e-6
                ):
                    float_rounding_deltas[(o["command"], prop)] += 1
                    float_examples.setdefault(
                        (o["command"], prop),
                        {"example_node": node, "own": a, "p13": b},
                    )
                else:
                    semantic_deltas[(o["command"], prop)] += 1
                    if len(semantic_examples) < 20:
                        semantic_examples.append({
                            "node_id": node,
                            "command": o["command"],
                            "property": prop,
                            "own": a,
                            "p13": b,
                        })
        od = set(o["defaulted_properties"])
        qd = set(q.get("defaulted_properties", []))
        if od != qd:
            defaulted_set_deltas[(
                o["command"],
                tuple(sorted(od - qd)),
                tuple(sorted(qd - od)),
            )] += 1

    presence = [
        {"command": k[0], "property": k[1], "kind": k[2], "event_count": v}
        for k, v in sorted(presence_deltas.items())
    ]
    float_rounding = [
        {
            "command": k[0],
            "property": k[1],
            "event_count": v,
            "example": float_examples[k],
            "classification": (
                "float32_exact_vs_rounded_decimal; own value is the exact "
                "IEEE-754 float32 widened to Python float, p13 stores the "
                "rounded decimal (0.3 / 1.9)"
            ),
        }
        for k, v in sorted(float_rounding_deltas.items())
    ]
    defaulted_deltas = [
        {
            "command": k[0],
            "own_only_defaulted": list(k[1]),
            "p13_only_defaulted": list(k[2]),
            "event_count": v,
        }
        for k, v in sorted(defaulted_set_deltas.items(), key=lambda x: (x[0][0], x[0][1], x[0][2]))
    ]

    # Per-event asset reference comparison.
    ref_deltas = []
    sig_mismatch_other = []
    resolved_hash_checked = 0
    resolved_hash_mismatches = []
    shared_ref_occurrences = 0
    for node in inter:
        o = own_by_node[node]
        q = peer_by_node[node]
        so = _sig_refs(o["asset_refs"])
        sq = _sig_refs(q["asset_refs"])
        # Hash/member integrity check for shared resolved refs (logical path + role).
        om = {
            (r.get("kind"), r.get("logical_path"), r.get("role")): r
            for r in o["asset_refs"]
        }
        qm = {
            (r.get("kind"), r.get("logical_path"), r.get("role")): r
            for r in q["asset_refs"]
        }
        for key in set(om) & set(qm):
            shared_ref_occurrences += 1
            a, b = om[key], qm[key]
            if a.get("status") != "resolved" or b.get("status") != "resolved":
                continue
            resolved_hash_checked += 1
            if key[0] == "audio_wave":
                if a.get("sha256") != b.get("sha256"):
                    resolved_hash_mismatches.append({
                        "node_id": node, "kind": key[0], "logical_path": key[1],
                        "own": a.get("sha256"), "p13": b.get("sha256"),
                    })
            elif key[0] == "video_movie":
                if a.get("sha256") != b.get("sha256"):
                    resolved_hash_mismatches.append({
                        "node_id": node, "kind": key[0], "logical_path": key[1],
                        "own": a.get("sha256"), "p13": b.get("sha256"),
                    })
            elif key[0] == "audio_sound_cue":
                if sorted(a.get("member_sha256s") or []) != sorted(b.get("member_sha256s") or []):
                    resolved_hash_mismatches.append({
                        "node_id": node, "kind": key[0], "logical_path": key[1],
                        "own_members": a.get("member_sha256s"),
                        "p13_members": b.get("member_sha256s"),
                    })
        if so == sq:
            continue
        rec = {
            "node_id": node,
            "command": o["command"],
            "script_id": o["script_id"],
            "script_basename": o["script_basename"],
            "relative_path": o["relative_path"],
            "export_index": o["export_index"],
            "own_refs": so,
            "p13_refs": sq,
        }
        if o["command"] == "VoiceSyncDialogue":
            text = o["effective_properties"].get("Text")
            rec["text"] = text
            rec["classification"] = "p13_auto_voice_ref_over_attribution"
            rec["reason"] = (
                "VoiceSyncDialogue inherits DialogueNoVoice +0xc0=1; the voice "
                "branch in dialogue_exec 0x144d7c790 is skipped, so the event has "
                "no voice playback ref. p13 emitted a resolved auto text-key voice."
            )
        else:
            rec["classification"] = "p13_omits_dialogue_auto_voice_candidate"
            rec["reason"] = (
                "Dialogue event has a Text key with no /Game/Bacchus/Audio/Voice "
                "asset; own emits the unresolved candidate (name-convention), p13 "
                "emitted no voice ref for this event."
            )
            sig_mismatch_other.append(node)
        ref_deltas.append(rec)

    vs_events = [d for d in ref_deltas if d["command"] == "VoiceSyncDialogue"]
    vs_voice_keys = sorted({
        d["p13_refs"][0][2] for d in vs_events if d.get("p13_refs")
    })

    # Voice-links comparison.
    p13_vl = p13.get("voice_links", {})
    p13_vl_keys = {
        (k.get("text_table"), k.get("text_key")): k
        for k in p13_vl.get("keys", [])
    }
    own_vl_keys = {
        (k["table_id"], k["key"]): k for k in own_voice["keys"]
    }
    p13_matched = {
        kk for kk, k in p13_vl_keys.items() if k.get("status") == "resolved"
    }
    own_matched = {
        kk for kk, k in own_vl_keys.items() if k.get("matched")
    }
    p13_only_vl = sorted(set(p13_vl_keys) - set(own_vl_keys), key=lambda x: (str(x[0]), str(x[1])))
    own_only_vl = sorted(set(own_vl_keys) - set(p13_vl_keys), key=lambda x: (str(x[0]), str(x[1])))
    p13_only_by_table = Counter(str(k[0]) for k in p13_only_vl)
    own_only_by_table = Counter(str(k[0]) for k in own_only_vl)
    voice_links_delta = {
        "own_summary": own_voice["summary"],
        "p13_summary": p13_vl.get("summary"),
        "key_set_comparison": {
            "own_keys": len(own_vl_keys),
            "p13_keys": len(p13_vl_keys),
            "intersection": len(set(own_vl_keys) & set(p13_vl_keys)),
            "own_only": len(own_only_vl),
            "own_only_matched": sum(
                1 for k in own_only_vl if k in own_matched
            ),
            "own_only_by_table": dict(sorted(own_only_by_table.items())),
            "own_only_missing_keys": [
                {"table_id": k[0], "key": k[1]}
                for k in own_only_vl if k not in own_matched
            ],
            "p13_only": len(p13_only_vl),
            "p13_only_matched": sum(
                1 for k in p13_only_vl if k in p13_matched
            ),
            "p13_only_by_table": dict(sorted(p13_only_by_table.items())),
            "p13_only_keys": [
                {"table_id": k[0], "key": k[1],
                 "p13_status": p13_vl_keys[k].get("status")}
                for k in p13_only_vl
            ],
            "matched_intersection": len(own_matched & p13_matched),
            "matched_mismatches": [
                {"table_id": k[0], "key": k[1],
                 "own": k in own_matched, "p13": k in p13_matched}
                for k in sorted(set(own_vl_keys) & set(p13_vl_keys),
                                key=lambda x: (str(x[0]), str(x[1])))
                if (k in own_matched) != (k in p13_matched)
            ],
        },
        "explanation": (
            "p13's voice_links table is a filtered subset (663 keys): it covers "
            "Dialogue and other commands' text keys but omits most "
            "DialogueNoVoice keys (26 PAST_* + 5 Event keys) and omits the "
            "Dialogue Event key EVE_END03_020 (which p13's own event list also "
            "contains but its voice_links missed). p13 adds 11 "
            "DA_LocalizeTextData_EndingCall keys from ShowEnding/ShowDeathCall, "
            "which are outside p47's 23-command scope. Own voice_links is "
            "comprehensive for all p47 dialogue text keys (684 keys), marks "
            "non-Dialogue commands as auto_voice_playback_active=false, and "
            "shows the full 10-key missing-voice list."
        ),
    }

    # Out-of-scope p13 events.
    audio_channels = {"bgm", "se", "me", "voice", "voice_effect", "bgm_cue"}
    extra_kind = Counter(e.get("av_kind") for e in peer_extra)
    extra_command = Counter(e.get("command") for e in peer_extra)
    audio_like = []
    for e in sorted(peer_extra, key=lambda x: (x.get("relative_path", ""), x.get("export_index", 0))):
        chans = [c for c in e.get("channels", []) if c in audio_channels]
        if e.get("av_kind") == "audio":
            audio_like.append({
                "node_id": e.get("node_id"),
                "script_id": e.get("script_id"),
                "script_basename": e.get("script_basename"),
                "relative_path": e.get("relative_path"),
                "export_index": e.get("export_index"),
                "command": e.get("command"),
                "av_kind": e.get("av_kind"),
                "channels": e.get("channels", []),
                "action": e.get("action"),
                "observed_properties": e.get("observed_properties"),
                "effective_properties": e.get("effective_properties"),
                "asset_refs": [_compact_ref(r) for r in e.get("asset_refs", [])],
                "owner_note": (
                    "Embedded SE property on a gameplay/UI command outside p47's "
                    "23-command scope; p13 owns this event."
                ),
            })
    voice_channel_visual = sum(
        1 for e in peer_extra
        if e.get("av_kind") != "audio" and "voice" in (e.get("channels") or [])
    )

    # Unique ref comparison.
    own_unique = {}
    for e in own_events:
        for r in e["asset_refs"]:
            own_unique[(r.get("kind"), r.get("logical_path"))] = r
    peer_unique = {}
    for e in peer_scoped:
        for r in e.get("asset_refs", []):
            peer_unique[(r.get("kind"), r.get("logical_path"))] = r
    unique_kind_own = Counter(k[0] for k in own_unique)
    unique_kind_peer = Counter(k[0] for k in peer_unique)
    own_only_refs = sorted(
        [k for k in set(own_unique) - set(peer_unique)],
        key=lambda x: (str(x[0]), str(x[1])),
    )
    peer_only_refs = sorted(
        [k for k in set(peer_unique) - set(own_unique)],
        key=lambda x: (str(x[0]), str(x[1])),
    )

    # Status comparison.
    def _status_counts(events):
        c = Counter()
        for e in events:
            for r in e.get("asset_refs", []):
                c[r.get("status", "unknown")] += 1
        return dict(sorted(c.items()))

    own_ref_total = sum(len(e["asset_refs"]) for e in own_events)
    peer_ref_total = sum(len(e.get("asset_refs", [])) for e in peer_scoped)

    partial_in_scope = sorted(
        set(p13.get("unresolved", {}).get("partial_or_ctor_only_handlers", [])) & set(S.COMMANDS)
    )

    source_exe_p13 = p13.get("source_exe", {})
    return {
        "schema": SCHEMA,
        "task": "p47",
        "peer_task": "p13",
        "generated_by": "tools/rev/crosscheck_p13.py",
        "peer_input": _p13_file_info(p13_path, raw),
        "peer_metadata": {
            "schema": p13.get("schema"),
            "task": p13.get("task"),
            "generator": p13.get("generator"),
            "generator_version": p13.get("generator_version"),
            "source_exe_sha256": source_exe_p13.get("sha256"),
            "source_exe_size_bytes": source_exe_p13.get("size_bytes"),
            "total_cue_events": len(peer_all),
            "scoped_cue_events": len(peer_scoped),
            "out_of_scope_cue_events": len(peer_extra),
            "asset_tables": {
                k: len(v) for k, v in sorted((p13.get("assets") or {}).items())
                if isinstance(v, (list, dict))
            },
        },
        "scope": {
            "commands": list(S.COMMANDS),
            "audio_commands": list(S.AUDIO_COMMANDS),
            "video_commands": list(S.VIDEO_COMMANDS),
            "dialogue_commands": list(S.DIALOGUE_COMMANDS),
            "key": "node_id = <script_id>#<export_index>",
        },
        "summary": {
            "own_cue_events": len(own_events),
            "own_distinct_node_ids": len(own_by_node),
            "p13_total_cue_events": len(peer_all),
            "p13_scoped_cue_events": len(peer_scoped),
            "p13_out_of_scope_cue_events": len(peer_extra),
            "intersection": len(inter),
            "own_only": len(own_only),
            "p13_only_in_scope": len(peer_only),
            "all_23_command_counts_match": all(v["match"] for v in command_counts.values()),
            "default_delta_commands": sorted(default_deltas),
            "effective_property_presence_deltas": sum(
                1 for d in presence
            ),
            "effective_property_float_rounding_deltas": sum(
                d["event_count"] for d in float_rounding
            ),
            "effective_property_semantic_deltas": sum(semantic_deltas.values()),
            "event_asset_ref_differences": len(ref_deltas),
            "event_asset_ref_differences_by_command": dict(sorted(
                Counter(d["command"] for d in ref_deltas).items()
            )),
            "shared_resolved_refs_hash_checked": resolved_hash_checked,
            "shared_resolved_ref_hash_mismatches": len(resolved_hash_mismatches),
            "shared_ref_occurrences_compared": shared_ref_occurrences,
            "own_asset_refs_total": own_ref_total,
            "p13_scoped_asset_refs_total": peer_ref_total,
            "own_ref_status_counts": _status_counts(own_events),
            "p13_scoped_ref_status_counts": _status_counts(peer_scoped),
            "p13_out_of_scope_by_av_kind": dict(sorted(extra_kind.items())),
            "p13_out_of_scope_by_command": dict(sorted(extra_command.items())),
            "p13_out_of_scope_audio_kind_events": len(audio_like),
            "p13_out_of_scope_visual_voice_channel_events": voice_channel_visual,
            "voice_sync_voice_ref_delta": len(vs_events),
            "voice_links_own_keys": len(own_vl_keys),
            "voice_links_p13_keys": len(p13_vl_keys),
            "p13_partial_handlers_in_p47_scope": partial_in_scope,
        },
        "command_counts": command_counts,
        "keys": {
            "intersection_count": len(inter),
            "own_only": own_only,
            "p13_only_in_scope": peer_only,
            "intersection_hash": hashlib.sha256(
                "\n".join(inter).encode("utf-8")
            ).hexdigest(),
        },
        "default_deltas": default_deltas,
        "effective_property_deltas": {
            "presence": presence,
            "float32_rounding": float_rounding,
            "semantic": {
                "count": sum(semantic_deltas.values()),
                "examples": semantic_examples,
            },
            "defaulted_property_set": defaulted_deltas,
        },
        "event_asset_ref_deltas": ref_deltas,
        "voice_sync_gating_correction": {
            "delta_count": len(vs_events),
            "affected_event_node_ids": [d["node_id"] for d in vs_events],
            "p13_lookup_voice_paths": vs_voice_keys,
            "evidence": _evidence(),
        },
        "asset_ref_set_comparison": {
            "own_unique_refs": len(own_unique),
            "p13_scoped_unique_refs": len(peer_unique),
            "own_by_kind": dict(sorted(unique_kind_own.items())),
            "p13_scoped_by_kind": dict(sorted(unique_kind_peer.items())),
            "intersection": len(set(own_unique) & set(peer_unique)),
            "own_only": [
                {"kind": k[0], "logical_path": k[1]} for k in own_only_refs
            ],
            "p13_only": [
                {"kind": k[0], "logical_path": k[1]} for k in peer_only_refs
            ],
            "resolved_hash_mismatches": resolved_hash_mismatches,
        },
        "voice_links_delta": voice_links_delta,
        "p13_audio_like_out_of_scope_events": audio_like,
        "p13_partial_or_ctor_only_handlers_in_scope": partial_in_scope,
        "p13_known_semantic_blockers": list(
            p13.get("unresolved", {}).get("known_semantic_blockers", [])
        ),
        "differences_to_carry_into_dossier": [
            "VoiceSyncDialogue: own emits no voice refs (exe-confirmed +0xc0 gate); "
            "p13 emits 12 resolved auto-voice refs.",
            "Dialogue EVE_END03_020: own emits 1 unresolved auto-voice candidate; "
            "p13 emitted no voice ref and omits the key from voice_links.missing_keys.",
            "Defaults: p13 omits Style on AcceptDialogue/ChoiceDialogue and Voice "
            "on DialogueNoVoice; own includes exact ctor defaults.",
            "Float representation: own stores exact float32-widened values "
            "(0.30000001192092896, 1.899999976158142); p13 stores rounded 0.3/1.9.",
            "p47 scope excludes 454 p13 events from other commands (416 fam, "
            "30 visual, 8 audio-kind embedded SE; ShowEnding additionally carries "
            "a voice channel on 11 visual events).",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--p13", default=str(DEFAULT_P13), help="path to p13 recovered JSON")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output crosscheck JSON")
    args = ap.parse_args(argv)
    p13_path = Path(args.p13)
    if not p13_path.exists():
        print(
            "ERROR: p13 JSON not found at %s; this generator-only tool needs the "
            "local peer artifact (the committed compact crosscheck is already in "
            "analysis/rev/av_cue_p13_crosscheck.json)." % p13_path,
            file=sys.stderr,
        )
        return 2
    doc = build_crosscheck(p13_path)
    out = Path(args.out)
    E.write_text_lf(out, E.canonical_json_text(doc))
    s = doc["summary"]
    print(
        "p13 crosscheck: intersection=%d own_only=%d p13_only=%d ref_deltas=%d "
        "voice_sync_delta=%d hash_checked=%d hash_mismatch=%d out=%s"
        % (
            s["intersection"], s["own_only"], s["p13_only_in_scope"],
            s["event_asset_ref_differences"], s["voice_sync_voice_ref_delta"],
            s["shared_resolved_refs_hash_checked"],
            s["shared_resolved_ref_hash_mismatches"], out,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
