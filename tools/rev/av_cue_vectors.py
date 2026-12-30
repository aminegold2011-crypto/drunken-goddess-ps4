#!/usr/bin/env python3
"""Pure deterministic evaluator and test vectors for the 23 p47 cue commands.

The evaluator encodes only rules proven from the original exe (constructors,
executors, callbacks) plus explicitly labelled hypotheses (auto dialogue voice
key -> /Game/Bacchus/Audio/Voice/<key> name convention).  It is intentionally
small and side-effect free so the dossier generator and tests can exercise the
recovered dispatch rules without the game, the exe, or the assets.

Every vector is a dict:
    {"id", "command", "properties", "context", "expected"}
where `properties` overrides command defaults and `context` overrides the
default environment for that command. `expected` is evaluate(...)'s output
(computed here, checked for key semantic assertions in tests).
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import av_cue_semantics as S  # noqa: E402

SCHEMA = "dgps4.av-cue-vectors/1"
TASK = S.TASK


def defaults_for(command):
    if command not in S.COMMAND_DEFAULTS:
        raise ValueError("unknown cue command: %s" % command)
    return copy.deepcopy(S.COMMAND_DEFAULTS[command])


def _result(command, *, dispatched, blocks, wait_seconds, calls, params, reason):
    sem = S.COMMAND_SEMANTICS[command]
    return {
        "command": command,
        "action": sem["action"],
        "av_kind": sem["av_kind"],
        "channels": list(sem["channels"]),
        "dispatched": bool(dispatched),
        "blocks": blocks,
        "wait_seconds": wait_seconds,
        "calls": list(calls),
        "params": params,
        "reason": reason,
    }


def _f(x):
    return float(x)


def _dialogue_eval(command, props, ctx, defaults):
    text = props.get("Text")
    text_key = None
    text_table = None
    if isinstance(text, dict):
        text_key = text.get("key")
        text_table = text.get("table_id")
    explicit_requested = props.get("Voice") not in (None, "", {})
    skip = bool(ctx.get("skip", False))
    active_valid = bool(ctx.get("active_instance_valid", True))
    subsystem_valid = bool(ctx.get("subsystem_valid", True))
    ui_available = bool(ctx.get("ui_available", True))
    skip_flag = {}
    if command in ("DialogueNoVoice", "VoiceSyncDialogue"):
        no_voice_gate = 1
    else:
        no_voice_gate = 0
    sync_flag = 1 if command == "VoiceSyncDialogue" else 0
    text_speed_raw = _f(props["TextSpeed"])
    if text_speed_raw >= 0.0:
        if text_speed_raw == 0.0:
            ui_text_speed = 0.0
        else:
            ui_text_speed = min(text_speed_raw, 10.0)
            if ui_text_speed <= 0.1:
                ui_text_speed = 0.1
    else:
        ui_text_speed = 1.0
    max_wait = _f(props["MaxWaitSeconds"])
    wait_seconds = max_wait if max_wait > 0.0 else None
    auto = bool(props["Auto"])
    style = props["Style"]

    if command in ("AcceptDialogue", "ChoiceDialogue") and not ui_available:
        return _result(command, dispatched=False, blocks=None, wait_seconds=None,
                       calls=["accept_choice_ui_lookup"], params={
                           "ui_available": False, "no_voice_gate": no_voice_gate,
                           "voice_sync_flag": sync_flag, "text_key": text_key,
                           "text_table": text_table,
                       }, reason="dialogue_ui_unavailable")
    if not subsystem_valid:
        return _result(command, dispatched=False, blocks=None, wait_seconds=None,
                       calls=["dialogue_reset"], params={
                           "subsystem_valid": False, "no_voice_gate": no_voice_gate,
                           "voice_sync_flag": sync_flag, "max_wait_seconds": max_wait,
                       }, reason="dialogue_subsystem_missing")

    calls = []
    if command in ("AcceptDialogue", "ChoiceDialogue"):
        calls.append("accept_choice_ui_lookup")
    calls.extend(["dialogue_reset", "dialogue_subsystem_start"])
    if wait_seconds is not None:
        calls.append("dialogue_timer_start")
    calls.extend(["dialogue_event_trigger", "dialogue_text_parse",
                  "dialogue_bind_text_callbacks"])

    voice_mode = None
    voice_asset = None
    voice_mapping_confidence = None
    if no_voice_gate == 1:
        voice_mode = "suppressed_no_voice_gate"
    elif skip:
        voice_mode = "skipped_by_skip_flag"
    elif not active_valid:
        voice_mode = "skipped_inactive_instance"
    elif explicit_requested:
        voice_asset_candidate = props["Voice"]
        if isinstance(voice_asset_candidate, dict):
            voice_asset_candidate = voice_asset_candidate.get("Path")
        if not ctx.get("explicit_voice_resolved", True):
            voice_mode = "explicit_voice_unresolved"
            calls.append("resolve_instanced_struct_asset")
        elif not ctx.get("explicit_voice_class_ok", True):
            voice_mode = "explicit_voice_class_invalid"
            calls.append("resolve_instanced_struct_asset")
        else:
            voice_mode = "explicit_voice"
            voice_asset = voice_asset_candidate
            voice_mapping_confidence = "confirmed_exe"
            calls.extend(["resolve_instanced_struct_asset", "weak_object_valid",
                          "dialogue_voice_start"])
    elif text_key:
        if not ctx.get("auto_voice_key_found", True):
            voice_mode = "auto_voice_missing_key"
            calls.append("dialogue_text_parse")
        elif not ctx.get("auto_voice_asset_resolved", True):
            voice_mode = "auto_voice_asset_unresolved"
            calls.extend(["dialogue_text_parse", "resolve_auto_voice_asset"])
        else:
            voice_mode = "auto_voice_name_convention"
            voice_asset = "/Game/Bacchus/Audio/Voice/%s" % text_key
            voice_mapping_confidence = "hypothesis_name_convention"
            calls.extend(["dialogue_text_parse", "resolve_auto_voice_asset",
                          "dialogue_voice_start"])
    else:
        voice_mode = "no_voice_source"

    if voice_asset:
        channels = ["voice", "text"]
    else:
        channels = ["text"]
    res = _result(
        command,
        dispatched=True,
        blocks=None,
        wait_seconds=wait_seconds,
        calls=calls,
        params={
            "auto": auto,
            "style": style,
            "text_key": text_key,
            "text_table": text_table,
            "text_speed_raw": text_speed_raw,
            "ui_text_speed": ui_text_speed,
            "wait_time_after_text": _f(props["WaitTimeAfterFinishTextAnimation"]),
            "max_wait_seconds": max_wait,
            "no_voice_gate": no_voice_gate,
            "voice_sync_flag": sync_flag,
            "explicit_voice_requested": explicit_requested,
            "voice_mode": voice_mode,
            "voice_asset": voice_asset,
            "voice_mapping_confidence": voice_mapping_confidence,
            "skip_flag": skip,
            "active_instance_valid": active_valid,
            "executor_return_kind": "void",
        },
        reason="dialogue_" + voice_mode,
    )
    res["channels"] = channels
    return res


def evaluate(command, properties=None, context=None):
    """Evaluate one cue command against recovered exe rules.

    `properties` overrides constructor defaults; `context` supplies runtime
    facts (director/owner availability, skip flag, media state, etc.).
    Returns a deterministic JSON-safe dict.
    """
    if command not in S.COMMAND_SEMANTICS:
        raise ValueError("unknown cue command: %s" % command)
    props = defaults_for(command)
    if properties:
        props.update(copy.deepcopy(properties))
    ctx = dict(context or {})

    if command in S.DIALOGUE_COMMANDS:
        return _dialogue_eval(command, props, ctx, defaults_for(command))

    skip = bool(ctx.get("skip", False))
    has_director = bool(ctx.get("has_director", True))
    has_owner = bool(ctx.get("has_owner", True))
    sound_resolved = bool(ctx.get("sound_resolved", True))
    sound_class_ok = bool(ctx.get("sound_class_ok", True))
    fade_in_raw = _f(props.get("FadeInTime", 0.0))
    fade_out_raw = _f(props.get("FadeOutTime", 0.0))

    if command == "PlayBGM":
        keep = bool(props["bKeepAfterScriptEnd"])
        if not has_director:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["audio_director_get"],
                           params={"skip_flag": skip, "keep": keep},
                           reason="no_audio_director")
        calls = ["audio_director_get"]
        if not sound_resolved:
            calls.append("resolve_instanced_struct_asset")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls,
                           params={"sound_resolved": False, "skip_flag": skip, "keep": keep},
                           reason="sound_unresolved")
        calls.append("resolve_instanced_struct_asset")
        if not sound_class_ok:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls,
                           params={"sound_resolved": True, "sound_class_ok": False,
                                   "skip_flag": skip, "keep": keep},
                           reason="sound_class_invalid")
        calls.append("skip_flag_read")
        if skip:
            fade_in = 0.0
            fade_out = 0.0
        else:
            fade_in = max(fade_in_raw, 0.0)
            fade_out = max(fade_out_raw, 0.0)
        params = {
            "sound_resolved": True,
            "fade_in": fade_in,
            "fade_out": fade_out,
            "fade_in_raw": fade_in_raw,
            "fade_out_raw": fade_out_raw,
            "skip_flag": skip,
            "keep": keep,
            "owner_bound": False,
        }
        if not keep:
            calls.append("script_owner_lookup")
            if not has_owner:
                return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                               calls=calls, params=params,
                               reason="owner_required_no_play")
            calls.extend(["cmd_playbgm_helper", "aud_play_bgm"])
            params["owner_bound"] = True
            reason = "plays_bgm_bound"
        else:
            calls.append("aud_play_bgm")
            reason = "plays_bgm_kept"
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=calls, params=params, reason=reason)

    if command == "PlaySE":
        keep = bool(props["bKeepAfterScriptEnd"])
        loop = bool(props["Loop"])
        name = props["Name"] or ""
        cue_loop = bool(ctx.get("sound_cue_loop", False))
        volume = _f(props["Volume"])
        if not sound_resolved:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["resolve_instanced_struct_asset"],
                           params={"sound_resolved": False, "skip_flag": skip},
                           reason="sound_unresolved")
        calls = ["resolve_instanced_struct_asset"]
        if not sound_class_ok:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls,
                           params={"sound_resolved": True, "sound_class_ok": False,
                                   "skip_flag": skip},
                           reason="sound_class_invalid")
        calls.append("sound_cue_is_looping")
        effective_fade = fade_in_raw
        skip_dropped = False
        if skip:
            calls.append("skip_flag_read")
            if not loop and not cue_loop and not name and not keep:
                skip_dropped = True
                effective_fade = 0.0
            else:
                effective_fade = 0.0
        simple = (not name) and (not (effective_fade > 0.0)) and \
            (not cue_loop) and (not keep)
        params = {
            "sound_resolved": True,
            "name": name,
            "volume": volume,
            "fade_in_raw": fade_in_raw,
            "fade_in": effective_fade,
            "loop_property": loop,
            "sound_cue_looping": cue_loop,
            "keep": keep,
            "skip_flag": skip,
            "skip_dropped": skip_dropped,
            "path": None,
            "owner_bound": False,
        }
        if skip_dropped:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="skip_drops_untagged_oneshot")
        if not has_director:
            calls.append("audio_director_get")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="no_audio_director")
        calls.append("audio_director_get")
        if not keep:
            calls.append("script_owner_lookup")
            if not has_owner:
                return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                               calls=calls, params=params,
                               reason="owner_required_no_play")
        play_result = int(ctx.get("play_result", 1))
        params["play_result"] = play_result
        if simple:
            calls.append("aud_play_se_oneshot")
            params["path"] = "oneshot"
            reason = "plays_se_oneshot"
        else:
            calls.append("aud_play_se_named")
            params["path"] = "named"
            params["name_owner_supplied"] = not keep
            reason = "plays_se_named"
        if play_result != 0 and has_owner and not keep:
            calls.append("playse_bind_script")
            params["owner_bound"] = True
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=calls, params=params, reason=reason)

    if command == "StopBGM":
        if not has_director:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["audio_director_get"],
                           params={"skip_flag": skip, "fade_out_raw": fade_out_raw},
                           reason="no_audio_director")
        fade = max(fade_out_raw, 0.0)
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=["audio_director_get", "aud_stop_bgm"],
                       params={"fade_out_raw": fade_out_raw, "fade_out": fade,
                               "skip_flag": skip, "skip_ignored": skip},
                       reason="stops_bgm")

    if command == "StopSE":
        name = props["Name"] or ""
        fade = _f(props["FadeOutTime"])
        if not has_director:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["audio_director_get"],
                           params={"name": name, "fade_out_time": fade, "skip_flag": skip},
                           reason="no_audio_director")
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=["audio_director_get", "script_owner_lookup", "aud_stop_se"],
                       params={"name": name, "fade_out_time": fade,
                               "fade_out_time_clamped": False,
                               "owner_present": has_owner, "skip_flag": skip,
                               "literal": "StopSE"},
                       reason="stops_se_tagged" if name else "stops_se_untagged")

    if command == "SetBGMVolume":
        volume = _f(props["Volume"])
        duration_raw = _f(props["Duration"])
        wait_requested = bool(props["Wait"])
        if not has_director:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["audio_director_get"],
                           params={"skip_flag": skip, "wait_requested": wait_requested},
                           reason="no_audio_director")
        if not has_owner:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["audio_director_get", "script_owner_lookup"],
                           params={"skip_flag": skip, "wait_requested": wait_requested,
                                   "volume": volume, "duration_raw": duration_raw},
                           reason="owner_required_no_play")
        duration_effective = 0.0 if skip else duration_raw
        blocks = bool(wait_requested and duration_effective > 0.0)
        calls = ["audio_director_get", "script_owner_lookup",
                 "setbgmvolume_bind_script", "skip_flag_read", "aud_set_bgm_volume"]
        if blocks:
            calls.append("wait_timer_start")
        return _result(command, dispatched=True, blocks=blocks,
                       wait_seconds=duration_raw if blocks else None, calls=calls,
                       params={
                           "volume": volume,
                           "duration_raw": duration_raw,
                           "duration_effective": duration_effective,
                           "skip_flag": skip,
                           "wait_requested": wait_requested,
                           "owner_bound": True,
                           "timer_uses_raw_duration": True,
                       },
                       reason="fades_bgm_volume_wait" if blocks
                       else "fades_bgm_volume_no_wait")

    if command == "SetChallengeBGMLevel":
        level = int(props["Level"])
        if not ctx.get("has_audio_subsystem", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["game_instance_get", "audio_subsystem_get"],
                           params={"level": level, "skip_flag": skip},
                           reason="no_audio_subsystem")
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=["game_instance_get", "audio_subsystem_get",
                              "aud_set_challenge_level"],
                       params={"level": level, "skip_flag": skip},
                       reason="sets_challenge_bgm_level")

    if command == "SetVoiceEffect":
        profile_raw = props["Profile"] or ""
        fade = _f(props["Fade"])
        if not ctx.get("world_has_effect_object", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["voice_effect_lookup"],
                           params={"profile_raw": profile_raw, "fade": fade,
                                   "skip_flag": skip},
                           reason="no_voice_effect_object")
        if len(profile_raw) <= 1 or profile_raw == "None":
            profile_name = "None"
        else:
            profile_name = profile_raw
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=["voice_effect_lookup", "aud_set_voice_effect"],
                       params={
                           "profile_raw": profile_raw,
                           "profile_name": profile_name,
                           "fade": fade,
                           "skip_flag": skip,
                           "skip_ignored": skip,
                       },
                       reason="sets_voice_effect_none" if profile_name == "None"
                       else "sets_voice_effect_profile")

    if command == "ClearVoiceEffect":
        fade_raw = _f(props["Fade"])
        if not ctx.get("world_has_effect_object", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=["voice_effect_lookup"],
                           params={"fade_raw": fade_raw, "skip_flag": skip},
                           reason="no_voice_effect_object")
        fade = 0.0 if skip else fade_raw
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=["voice_effect_lookup", "skip_flag_read",
                              "aud_clear_voice_effect"],
                       params={"fade_raw": fade_raw, "fade": fade, "skip_flag": skip,
                               "skip_forces_zero": True},
                       reason="clears_voice_effect")

    if command == "PlayMovie":
        wait_for_start = bool(props["WaitForStart"])
        max_wait = _f(props["MaxWaitSeconds"])
        calls = ["playmovie_cleanup"]
        params = {
            "wait_for_start": wait_for_start,
            "max_wait_seconds": max_wait,
            "skip_flag": skip,
            "owner_bound": False,
        }
        if not ctx.get("has_subsystem", True):
            calls.append("movie_subsystem_get")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="no_movie_subsystem")
        calls.append("movie_subsystem_get")
        if not ctx.get("movie_resolved", True):
            calls.append("resolve_instanced_struct_asset")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_unresolved")
        calls.append("resolve_instanced_struct_asset")
        if not ctx.get("movie_class_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_class_invalid")
        calls.append("script_find_func")
        if not ctx.get("script_func_valid", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="script_func_missing")
        calls.append("animation_proxy_create")
        params["proxy_created"] = True
        if not wait_for_start:
            calls.extend(["proxy_start_play"])
            return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="play_movie_fire_and_forget")
        proxy_wait_flag = bool(ctx.get("proxy_wait_flag", True))
        calls.extend(["wait_timer_start", "bind_handle_play_movie",
                      "bind_handle_finished", "proxy_start_play"])
        params["proxy_wait_flag_after_start"] = proxy_wait_flag
        if proxy_wait_flag:
            calls.append("cmd_common_abort")
            return _result(command, dispatched=True, blocks=True, wait_seconds=max_wait,
                           calls=calls, params=params,
                           reason="play_movie_wait_for_start")
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=calls, params=params,
                       reason="play_movie_started_synchronously")

    if command == "PlayFullscreenMovie":
        wait = bool(props["Wait"])
        keep = bool(props["KeepOnEnd"])
        chroma = bool(props["ChromaKey"])
        max_wait = _f(props["MaxWaitSeconds"])
        active_id = ctx.get("active_entry_id")
        calls = ["playfullscreen_cleanup"]
        params = {
            "wait": wait,
            "keep_on_end": keep,
            "chroma_key": chroma,
            "max_wait_seconds": max_wait,
            "skip_flag": skip,
            "owner_lifetime_bound": False,
            "replaced_active": bool(active_id),
            "replaced_entry_id": active_id if active_id else None,
            "replacement_reason": "Replaced" if active_id else None,
        }
        if not ctx.get("movie_resolved", True):
            calls.append("resolve_instanced_struct_asset")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_unresolved")
        calls.append("resolve_instanced_struct_asset")
        if not ctx.get("movie_class_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_class_invalid")
        if not ctx.get("has_world_map", True):
            calls.append("world_fullscreen_map_lookup")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="no_fullscreen_entry_map")
        calls.extend(["world_fullscreen_map_lookup", "fullscreen_entry_play"])
        if not ctx.get("entry_play_ok", True):
            params["failure_reason"] = "Failed"
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="fullscreen_play_failed")
        if (not wait) or keep:
            if has_owner:
                calls.append("playfullscreen_bind_script")
                params["owner_lifetime_bound"] = True
        if wait:
            calls.extend(["bind_finish_callback", "wait_timer_start"])
            return _result(command, dispatched=True, blocks=True, wait_seconds=max_wait,
                           calls=calls, params=params, reason="plays_fullscreen_wait")
        reason = "plays_fullscreen_no_wait_keep" if keep else "plays_fullscreen_no_wait"
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=calls, params=params, reason=reason)

    if command == "PlaySkillMovie":
        max_wait = _f(props["MaxWaitSeconds"])
        script_requested = props.get("Script") not in (None, "", {})
        calls = ["skillmovie_cleanup", "cmd_complete_wait"]
        params = {
            "max_wait_seconds": max_wait,
            "script_requested": script_requested,
            "script_resolved": bool(ctx.get("script_resolved", True)),
            "flags_0x10200000": bool(ctx.get("flags_0x10200000", False)),
            "widget_action_invoked": False,
            "widget_action_result": None,
            "abort_flag": bool(ctx.get("abort_flag", False)),
            "timeout_flag": bool(ctx.get("timeout_flag", False)),
            "stop_widget": False,
            "skip_flag": skip,
        }
        if not ctx.get("movie_resolved", True):
            calls.append("resolve_instanced_struct_asset")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_unresolved")
        calls.append("resolve_instanced_struct_asset")
        if not ctx.get("movie_class_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_class_invalid")
        if script_requested:
            if not ctx.get("script_resolved", True):
                return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                               calls=calls, params=params, reason="script_unresolved")
            calls.append("resolve_instanced_struct_asset")
        calls.append("skill_director_get")
        if not ctx.get("has_director", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="no_skill_director")
        calls.append("skill_movie_class_check")
        if not ctx.get("director_movie_class_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="director_movie_class_invalid")
        calls.append("skill_widget_get")
        if not ctx.get("has_widget", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="no_skill_widget")
        calls.append("skill_widget_class_check")
        if not ctx.get("widget_class_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="skill_widget_class_invalid")
        calls.append("skill_director_play")
        if not ctx.get("director_play_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="director_play_failed")
        calls.extend(["widget_callback_bind", "wait_timer_start"])
        params["timer_requested_seconds"] = max_wait
        flags = params["flags_0x10200000"]
        action_result = bool(ctx.get("widget_action_result", True))
        if not flags:
            calls.append("skill_widget_action")
            params["widget_action_invoked"] = True
            params["widget_action_result"] = action_result
        abort_flag = params["abort_flag"]
        timeout_flag = params["timeout_flag"]
        if abort_flag:
            if not flags:
                calls.append("stop_skill_widget")
                params["stop_widget"] = True
            return _result(command, dispatched=True, blocks=True, wait_seconds=max_wait,
                           calls=calls, params=params,
                           reason="skill_movie_aborted")
        if timeout_flag:
            calls.extend(["unbind_widget_callback", "stop_skill_widget", "cmd_complete_wait"])
            params["stop_widget"] = True
            return _result(command, dispatched=True, blocks=True, wait_seconds=max_wait,
                           calls=calls, params=params,
                           reason="skill_movie_timeout")
        if params["widget_action_invoked"] and not action_result:
            calls.extend(["unbind_widget_callback", "stop_skill_widget", "cmd_complete_wait"])
            params["stop_widget"] = True
            return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="skill_widget_action_failed")
        return _result(command, dispatched=True, blocks=True, wait_seconds=max_wait,
                       calls=calls, params=params, reason="waits_for_skill_movie")

    if command == "PreloadMovie":
        wait = bool(props["Wait"])
        max_wait = _f(props["MaxWaitSeconds"])
        calls = ["preload_cleanup", "game_instance_get", "script_find_func"]
        params = {
            "wait": wait,
            "max_wait_seconds": max_wait,
            "skip_flag": skip,
            "preload_ready": bool(ctx.get("preload_ready", False)),
            "player_valid": bool(ctx.get("player_valid", True)),
            "preload_started": False,
            "bind_handle_open_finished": False,
        }
        if not ctx.get("movie_resolved", True):
            calls.append("resolve_instanced_struct_asset")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_unresolved")
        calls.append("resolve_instanced_struct_asset")
        if not ctx.get("movie_class_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_class_invalid")
        calls.append("preload_start")
        status = int(ctx.get("preload_start_status", 1))
        params["preload_start_status"] = status
        started = status <= 1 and bool(ctx.get("has_moviemanager", True)) and \
            bool(ctx.get("preload_started", True))
        if status <= 1:
            calls.append("moviemanager_get")
            if bool(ctx.get("has_moviemanager", True)):
                calls.append("preload_entry_start")
        params["preload_started"] = started
        if not wait:
            return _result(command, dispatched=started, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="preload_no_wait")
        if not params["player_valid"]:
            return _result(command, dispatched=started, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="preload_no_wait_player_invalid")
        if params["preload_ready"]:
            return _result(command, dispatched=started, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="preload_already_ready_no_wait")
        calls.extend(["preload_bind_handle_open_finished", "wait_timer_start"])
        params["bind_handle_open_finished"] = True
        return _result(command, dispatched=started, blocks=True, wait_seconds=max_wait,
                       calls=calls, params=params,
                       reason="preload_wait_open_finished")

    if command == "PauseMovie":
        calls = ["game_instance_get", "video_comic_subsystem_get", "movie_widget_get"]
        params = {"has_widget": bool(ctx.get("has_widget", True)),
                  "has_player": bool(ctx.get("has_player", True)),
                  "media_playing": bool(ctx.get("media_playing", True)),
                  "paused": False, "skip_flag": skip}
        if not params["has_widget"] or not params["has_player"]:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_widget_missing")
        calls.append("media_is_playing")
        if params["media_playing"]:
            calls.append("vid_media_pause")
            params["paused"] = True
            reason = "pauses_movie"
        else:
            reason = "not_playing_nothing_paused"
        return _result(command, dispatched=params["paused"], blocks=False,
                       wait_seconds=None, calls=calls, params=params, reason=reason)

    if command == "StopMovie":
        calls = ["game_instance_get", "video_comic_subsystem_get", "movie_widget_get"]
        params = {"has_widget": bool(ctx.get("has_widget", True)), "skip_flag": skip}
        if not params["has_widget"]:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="movie_widget_missing")
        calls.append("movie_player_stop")
        return _result(command, dispatched=True, blocks=False, wait_seconds=None,
                       calls=calls, params=params, reason="stops_movie")

    if command == "HideFullscreenMovie":
        has_entry = bool(ctx.get("has_entry", True))
        active = bool(ctx.get("entry_active", True))
        hidden_flag = bool(ctx.get("entry_hidden", False))
        handle_id = ctx.get("entry_handle_id", 1)
        calls = ["world_fullscreen_map_lookup"]
        if not has_entry:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls,
                           params={"has_entry": False, "skip_flag": skip},
                           reason="no_fullscreen_entry")
        calls.append("fullscreen_entry_hide")
        params = {
            "has_entry": True, "entry_active_before": active,
            "entry_hidden_flag_before": hidden_flag,
            "entry_active_after": active,
            "hidden_broadcast": "Hidden" if active else None,
            "entry_stopped_visible": active or hidden_flag,
            "handle_id": handle_id,
            "wait_still_blocks": bool(active and handle_id),
            "skip_flag": skip,
        }
        if active:
            reason = "hides_active_fullscreen_movie"
        elif hidden_flag:
            reason = "stops_hidden_fullscreen_movie"
        else:
            reason = "hides_inactive_fullscreen_movie"
        return _result(command, dispatched=bool(active or hidden_flag), blocks=False,
                       wait_seconds=None, calls=calls, params=params, reason=reason)

    if command == "WaitFullscreenMovie":
        max_wait = _f(props["MaxWaitSeconds"])
        active = bool(ctx.get("entry_active", True))
        hidden = bool(ctx.get("entry_hidden", False))
        handle_id = int(ctx.get("entry_handle_id", 1))
        outcome = ctx.get("outcome", "pending")
        calls = ["waitfs_cleanup", "world_fullscreen_map_lookup"]
        params = {
            "max_wait_seconds": max_wait,
            "entry_active": active,
            "entry_hidden": hidden,
            "entry_handle_id": handle_id,
            "terminal": outcome if (active and handle_id) else "not_waiting",
            "terminal_stop_reason": None,
            "skip_flag": skip,
        }
        if not (active and handle_id):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="no_active_fullscreen_movie")
        calls.extend(["waitfs_bind_script"])
        if outcome == "timeout":
            calls.append("waitfs_timeout_stop")
            params["terminal_stop_reason"] = "Timeout"
        elif outcome == "abort":
            calls.append("waitfs_abort")
            params["terminal_stop_reason"] = "Abort"
        elif outcome == "finish":
            pass
        return _result(command, dispatched=True, blocks=True, wait_seconds=max_wait,
                       calls=calls, params=params, reason="waits_fullscreen_movie")

    if command == "WaitMovieTime":
        seconds = _f(props["Seconds"])
        max_wait = _f(props["MaxWaitSeconds"])
        calls = ["waitmt_cleanup", "cmd_complete_wait"]
        params = {
            "seconds": seconds,
            "max_wait_seconds": max_wait,
            "skip_flag": skip,
            "media_playing": bool(ctx.get("media_playing", True)),
            "media_paused": bool(ctx.get("media_paused", False)),
            "media_time_seconds": _f(ctx.get("media_time_seconds", 0.0)),
            "terminal": ctx.get("outcome", "pending"),
            "terminal_stop_reason": None,
        }
        if skip:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls + ["skip_flag_read"], params=params,
                           reason="skip_bypasses_wait_movie_time")
        calls.append("skip_flag_read")
        if not ctx.get("script_func_valid", True) or not ctx.get("player_valid", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls + ["script_find_func"], params=params,
                           reason="movie_player_missing")
        calls.extend(["script_find_func", "media_is_playing", "media_is_paused"])
        if not (params["media_playing"] or params["media_paused"]):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="media_not_playing_or_paused")
        calls.append("media_get_time_ticks")
        if params["media_time_seconds"] >= seconds:
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params,
                           reason="media_time_already_reached")
        calls.extend(["wait_timer_start", "register_tick_delegate"])
        if params["terminal"] == "timeout":
            params["terminal_stop_reason"] = "Timeout"
        elif params["terminal"] == "abort":
            params["terminal_stop_reason"] = "Abort"
        elif params["terminal"] == "reached":
            params["terminal_stop_reason"] = None
        return _result(command, dispatched=True, blocks=True, wait_seconds=max_wait,
                       calls=calls, params=params,
                       reason="waits_for_media_time")

    if command == "PlaySequence":
        hide_hud = bool(props["HideHud"])
        hide_player = bool(props["HidePlayer"])
        play_flags = ((((1 if hide_hud else 0) & 1) * 2 |
                       ((1 if hide_player else 0) & 1)) << 3)
        calls = ["playseq_cleanup", "playseq_stop_old"]
        params = {
            "hide_hud": hide_hud,
            "hide_player": hide_player,
            "play_flags": play_flags,
            "skip_flag": skip,
            "player_created": bool(ctx.get("created_player", True)),
        }
        if not ctx.get("has_game_instance", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="no_game_instance")
        if not ctx.get("sequence_resolved", True):
            calls.append("resolve_instanced_struct_asset")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="sequence_unresolved")
        calls.append("resolve_instanced_struct_asset")
        if not ctx.get("sequence_class_ok", True):
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="sequence_class_invalid")
        calls.extend(["sequence_play"])
        if not params["player_created"]:
            calls.append("playseq_cleanup")
            return _result(command, dispatched=False, blocks=False, wait_seconds=None,
                           calls=calls, params=params, reason="sequence_player_null")
        calls.extend(["wait_timer_start", "bind_handle_sequence_ended",
                      "sequence_start"])
        return _result(command, dispatched=True, blocks=True, wait_seconds=0.0,
                       calls=calls, params=params,
                       reason="plays_level_sequence_wait")

    raise AssertionError("unhandled command %s" % command)


def _vec(vid, command, properties=None, context=None):
    props = properties or {}
    ctx = context or {}
    return {
        "id": vid,
        "command": command,
        "properties": copy.deepcopy(props),
        "context": copy.deepcopy(ctx),
        "expected": evaluate(command, props, ctx),
    }


def build_vectors():
    """Return the deterministic p47 cue-rule vectors."""
    v = []
    add = v.append

    # ---------------- audio: PlayBGM ----------------
    add(_vec("playbgm_default_bound", "PlayBGM"))
    add(_vec("playbgm_keep_no_owner", "PlayBGM",
             {"bKeepAfterScriptEnd": True, "FadeInTime": 2.5, "FadeOutTime": 0.25},
             {"has_owner": False}))
    add(_vec("playbgm_skip_clamps_fades", "PlayBGM",
             {"FadeInTime": 3.0, "FadeOutTime": 2.0}, {"skip": True}))
    add(_vec("playbgm_negative_fade_clamped", "PlayBGM",
             {"FadeInTime": -1.0, "FadeOutTime": -2.0}))
    add(_vec("playbgm_no_owner_keep_false", "PlayBGM", {}, {"has_owner": False}))
    add(_vec("playbgm_no_director", "PlayBGM", {}, {"has_director": False}))
    add(_vec("playbgm_sound_unresolved", "PlayBGM", {}, {"sound_resolved": False}))

    # ---------------- audio: PlaySE ----------------
    add(_vec("playse_default_oneshot_bound", "PlaySE"))
    add(_vec("playse_skip_drops_simple", "PlaySE", {}, {"skip": True}))
    add(_vec("playse_skip_named_still_plays", "PlaySE",
             {"Name": "OverkillVoice"}, {"skip": True}))
    add(_vec("playse_named_positive_fade", "PlaySE",
             {"Name": "EndNoise", "FadeInTime": 0.4, "Volume": 0.75}))
    add(_vec("playse_loop_property_unused_in_simple_path", "PlaySE",
             {"Loop": True, "Name": ""}))
    add(_vec("playse_loop_cue_loop_forces_named", "PlaySE",
             {"Loop": True, "Name": "Painful"}, {"sound_cue_loop": True}))
    add(_vec("playse_keep_no_owner_named", "PlaySE",
             {"bKeepAfterScriptEnd": True, "Name": "WinJingle"},
             {"has_owner": False}))
    add(_vec("playse_play_result_zero_no_bind", "PlaySE", {}, {"play_result": 0}))
    add(_vec("playse_no_director", "PlaySE", {}, {"has_director": False}))

    # ---------------- audio: StopBGM / StopSE ----------------
    add(_vec("stopbgm_clamps_negative", "StopBGM", {"FadeOutTime": -0.5},
             {"skip": True}))
    add(_vec("stopbgm_no_director", "StopBGM", {}, {"has_director": False}))
    add(_vec("stopse_named_unclamped_fade", "StopSE",
             {"Name": "END02_Footstep", "FadeOutTime": -0.25},
             {"has_owner": False}))
    add(_vec("stopse_untagged_default", "StopSE"))
    add(_vec("stopse_no_director", "StopSE", {}, {"has_director": False}))

    # ---------------- audio: SetBGMVolume ----------------
    add(_vec("setbgmvolume_script_observed_nowait", "SetBGMVolume",
             {"Volume": 0.0, "Duration": 0.3}, {"skip": False}))
    add(_vec("setbgmvolume_wait_positive_duration", "SetBGMVolume",
             {"Volume": 0.3, "Duration": 0.7, "Wait": True}))
    add(_vec("setbgmvolume_wait_skip_clears_wait", "SetBGMVolume",
             {"Volume": 0.3, "Duration": 0.7, "Wait": True}, {"skip": True}))
    add(_vec("setbgmvolume_wait_zero_duration", "SetBGMVolume",
             {"Duration": 0.0, "Wait": True}))
    add(_vec("setbgmvolume_no_owner", "SetBGMVolume", {}, {"has_owner": False}))
    add(_vec("setbgmvolume_no_director", "SetBGMVolume", {},
             {"has_director": False}))

    # ---------------- audio: challenge / voice effect ----------------
    add(_vec("setchallenge_level_1", "SetChallengeBGMLevel", {"Level": 1}))
    add(_vec("setchallenge_no_subsystem", "SetChallengeBGMLevel", {"Level": 5},
             {"has_audio_subsystem": False}))
    add(_vec("setvoiceeffect_abyss", "SetVoiceEffect", {"Profile": "Abyss"},
             {"skip": True}))
    add(_vec("setvoiceeffect_empty_profile", "SetVoiceEffect", {"Profile": ""}))
    add(_vec("setvoiceeffect_one_char_profile", "SetVoiceEffect",
             {"Profile": "A", "Fade": 0.25}))
    add(_vec("setvoiceeffect_literal_none", "SetVoiceEffect", {"Profile": "None"}))
    add(_vec("setvoiceeffect_no_object", "SetVoiceEffect", {"Profile": "Abyss"},
             {"world_has_effect_object": False}))
    add(_vec("clearvoiceeffect_default", "ClearVoiceEffect"))
    add(_vec("clearvoiceeffect_skip_zero_fade", "ClearVoiceEffect",
             {"Fade": 2.0}, {"skip": True}))
    add(_vec("clearvoiceeffect_no_object", "ClearVoiceEffect", {},
             {"world_has_effect_object": False}))

    # ---------------- video: PlayMovie ----------------
    add(_vec("playmovie_wait_for_start_default", "PlayMovie"))
    add(_vec("playmovie_fire_and_forget", "PlayMovie", {"WaitForStart": False}))
    add(_vec("playmovie_synchronous_no_wait", "PlayMovie", {},
             {"proxy_wait_flag": False}))
    add(_vec("playmovie_no_subsystem", "PlayMovie", {}, {"has_subsystem": False}))
    add(_vec("playmovie_movie_unresolved", "PlayMovie", {}, {"movie_resolved": False}))
    add(_vec("playmovie_script_func_missing", "PlayMovie", {},
             {"script_func_valid": False}))

    # ---------------- video: PlayFullscreenMovie ----------------
    add(_vec("playfullscreen_wait_default_chroma", "PlayFullscreenMovie",
             {"Wait": True, "ChromaKey": True}))
    add(_vec("playfullscreen_script_observed_nowait_keep_chroma", "PlayFullscreenMovie",
             {"Wait": False, "KeepOnEnd": True, "ChromaKey": True},
             {"active_entry_id": 7}))
    add(_vec("playfullscreen_nowait_no_keep", "PlayFullscreenMovie",
             {"Wait": False, "KeepOnEnd": False}))
    add(_vec("playfullscreen_keep_waits_also_binds_owner", "PlayFullscreenMovie",
             {"Wait": True, "KeepOnEnd": True}, {"active_entry_id": 3}))
    add(_vec("playfullscreen_failed", "PlayFullscreenMovie", {},
             {"entry_play_ok": False}))
    add(_vec("playfullscreen_no_world_map", "PlayFullscreenMovie", {},
             {"has_world_map": False}))

    # ---------------- video: WaitFullscreenMovie / Hide ----------------
    add(_vec("waitfs_active_blocks", "WaitFullscreenMovie"))
    add(_vec("waitfs_hidden_still_blocks", "WaitFullscreenMovie", {},
             {"entry_hidden": True}))
    add(_vec("waitfs_no_active", "WaitFullscreenMovie", {},
             {"entry_active": False}))
    add(_vec("waitfs_zero_handle_no_wait", "WaitFullscreenMovie", {},
             {"entry_handle_id": 0}))
    add(_vec("waitfs_timeout_reason", "WaitFullscreenMovie", {}, {"outcome": "timeout"}))
    add(_vec("waitfs_abort_reason", "WaitFullscreenMovie", {}, {"outcome": "abort"}))
    add(_vec("hidefs_active_keeps_wait", "HideFullscreenMovie"))
    add(_vec("hidefs_inactive_cleanup", "HideFullscreenMovie",
             {}, {"entry_active": False, "entry_hidden": False}))
    add(_vec("hidefs_hidden_flag_stops", "HideFullscreenMovie",
             {}, {"entry_active": False, "entry_hidden": True}))
    add(_vec("hidefs_no_entry", "HideFullscreenMovie", {}, {"has_entry": False}))

    # ---------------- video: PauseMovie / StopMovie ----------------
    add(_vec("pausemovie_playing", "PauseMovie"))
    add(_vec("pausemovie_not_playing", "PauseMovie", {}, {"media_playing": False}))
    add(_vec("pausemovie_no_widget", "PauseMovie", {}, {"has_widget": False}))
    add(_vec("stopmovie_widget", "StopMovie"))
    add(_vec("stopmovie_no_widget", "StopMovie", {}, {"has_widget": False}))

    # ---------------- video: WaitMovieTime ----------------
    add(_vec("waitmovietime_script_observed_1_9", "WaitMovieTime",
             {"Seconds": 1.9}, {"media_playing": True, "media_time_seconds": 0.5}))
    add(_vec("waitmovietime_skip_bypasses", "WaitMovieTime",
             {"Seconds": 1.9}, {"skip": True, "media_time_seconds": 0.5}))
    add(_vec("waitmovietime_already_reached", "WaitMovieTime",
             {"Seconds": 1.9}, {"media_time_seconds": 2.0}))
    add(_vec("waitmovietime_paused_counts", "WaitMovieTime",
             {"Seconds": 1.9},
             {"media_playing": False, "media_paused": True, "media_time_seconds": 0.1}))
    add(_vec("waitmovietime_not_running", "WaitMovieTime",
             {"Seconds": 1.9}, {"media_playing": False, "media_paused": False}))
    add(_vec("waitmovietime_outcome_reached", "WaitMovieTime",
             {"Seconds": 1.9},
             {"media_time_seconds": 0.5, "outcome": "reached"}))
    add(_vec("waitmovietime_outcome_timeout", "WaitMovieTime",
             {"Seconds": 1.9},
             {"media_time_seconds": 0.5, "outcome": "timeout"}))

    # ---------------- video: PlaySkillMovie ----------------
    add(_vec("playskillmovie_movie_and_script", "PlaySkillMovie",
             {"Movie": "/Game/Bacchus/Movie/Player/T_PLAYER_PUKEYKISS_A",
              "Script": "/Game/Bacchus/EventScript/Trick/CS_Trick_PukeyKiss"}))
    add(_vec("playskillmovie_movie_only", "PlaySkillMovie",
             {"Movie": "/Game/Bacchus/Movie/Player/T_PLAYER_PRAY_SOUL_A"}))
    add(_vec("playskillmovie_timeout", "PlaySkillMovie", {}, {"timeout_flag": True}))
    add(_vec("playskillmovie_abort", "PlaySkillMovie", {}, {"abort_flag": True}))
    add(_vec("playskillmovie_action_failed", "PlaySkillMovie", {},
             {"widget_action_result": False}))
    add(_vec("playskillmovie_director_play_failed", "PlaySkillMovie", {},
             {"director_play_ok": False}))
    add(_vec("playskillmovie_no_widget", "PlaySkillMovie", {}, {"has_widget": False}))

    # ---------------- video: PreloadMovie ----------------
    add(_vec("preloadmovie_default_nowait", "PreloadMovie",
             {"Movie": "/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_EV010_090"}))
    add(_vec("preloadmovie_wait_not_ready", "PreloadMovie",
             {"Wait": True, "Movie": "x"}, {"preload_ready": False}))
    add(_vec("preloadmovie_wait_already_ready", "PreloadMovie",
             {"Wait": True, "Movie": "x"}, {"preload_ready": True}))
    add(_vec("preloadmovie_wait_player_invalid", "PreloadMovie",
             {"Wait": True, "Movie": "x"},
             {"preload_ready": False, "player_valid": False}))

    # ---------------- video: PlaySequence ----------------
    add(_vec("playsequence_default_flags", "PlaySequence",
             {"Sequence": "/Game/Bacchus/Art/LevelSequence/LS_PukePlayer"}))
    add(_vec("playsequence_hide_hud_and_player", "PlaySequence",
             {"Sequence": "LS_PukePlayer", "HideHud": True, "HidePlayer": True}))
    add(_vec("playsequence_hide_hud_only", "PlaySequence", {"HideHud": True}))
    add(_vec("playsequence_player_null", "PlaySequence", {},
             {"created_player": False}))
    add(_vec("playsequence_no_game_instance", "PlaySequence", {},
             {"has_game_instance": False}))

    # ---------------- dialogue family ----------------
    add(_vec("dialogue_auto_voice_convention", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"},
              "Auto": True}))
    add(_vec("dialogue_explicit_voice_texttype_soul", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Event",
                       "key": "EVENT_X_001"},
              "Voice": "/Game/Bacchus/Audio/SE/TextType_SOUL"}))
    add(_vec("dialogue_skip_skips_voice", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"}},
             {"skip": True}))
    add(_vec("dialogue_inactive_instance_skips_voice", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"}},
             {"active_instance_valid": False}))
    add(_vec("dialogue_missing_voice_key", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Event",
                       "key": "EVE_090_035"}},
             {"auto_voice_key_found": False}))
    add(_vec("dialogue_voice_asset_unresolved", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Event",
                       "key": "EVENT_Y_002"}},
             {"auto_voice_asset_resolved": False}))
    add(_vec("dialogue_no_text_no_voice", "Dialogue", {"Text": None}))
    add(_vec("dialogue_textspeed_zero_immediate", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"},
              "TextSpeed": 0.0}))
    add(_vec("dialogue_textspeed_clamped_high", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"},
              "TextSpeed": 20.0}))
    add(_vec("dialogue_textspeed_clamped_low", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"},
              "TextSpeed": 0.01}))
    add(_vec("dialogue_textspeed_negative_default_ui", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"},
              "TextSpeed": -1.0}))
    add(_vec("dialogue_maxwait_zero_no_timer", "Dialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_W-CA_000"},
              "MaxWaitSeconds": 0.0}))
    add(_vec("dialoguenovoice_text_only", "DialogueNoVoice",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Event",
                       "key": "EVE_200_110"}}))
    add(_vec("dialoguenovoice_suppresses_explicit_voice", "DialogueNoVoice",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Event",
                       "key": "EVE_200_110"},
              "Voice": "/Game/Bacchus/Audio/SE/TextType_SOUL"}))
    add(_vec("voicesyncdialogue_suppressed_voice_sync_flag", "VoiceSyncDialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_WIN_PHASE010_010"},
              "Auto": True}))
    add(_vec("voicesyncdialogue_textspeed_zero_sync", "VoiceSyncDialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_WIN_PHASE010_030"},
              "Auto": True, "TextSpeed": 0.0}))
    add(_vec("voicesyncdialogue_suppresses_explicit_voice", "VoiceSyncDialogue",
             {"Text": {"history_type": "StringTableEntry",
                       "table_id": "DA_LocalizeTextData_Battle",
                       "key": "BATTLE_TRICK_PUKEYKISS_000"},
              "Voice": "/Game/Bacchus/Audio/SE/TextType_SOUL"}))
    add(_vec("acceptdialogue_explicit_voice", "AcceptDialogue",
             {"Voice": "/Game/Bacchus/Audio/SE/TextType_SOUL"}))
    add(_vec("acceptdialogue_ui_unavailable", "AcceptDialogue",
             {"Voice": "/Game/Bacchus/Audio/SE/TextType_SOUL"},
             {"ui_available": False}))
    add(_vec("choicedialogue_explicit_voice", "ChoiceDialogue",
             {"Voice": "/Game/Bacchus/Audio/SE/TextType_SOUL"}))

    ids = [x["id"] for x in v]
    assert len(ids) == len(set(ids)), "duplicate vector id"
    return v


def build_vector_document():
    vectors = build_vectors()
    return {
        "schema": SCHEMA,
        "task": TASK,
        "generator": "tools/rev/av_cue_vectors.py",
        "generator_version": "1.0.0",
        "counts": {
            "vectors": len(vectors),
            "commands_covered": len({x["command"] for x in vectors}),
            "by_command": {c: sum(1 for x in vectors if x["command"] == c)
                           for c in S.COMMANDS},
        },
        "vectors": vectors,
    }


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Emit p47 deterministic cue vectors JSON")
    ap.add_argument("--out", default="-", help="output path or - for stdout")
    args = ap.parse_args(argv)
    doc = build_vector_document()
    text = json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if args.out == "-":
        sys.stdout.write(text)
    else:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
