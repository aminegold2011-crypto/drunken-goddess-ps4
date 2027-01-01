#!/usr/bin/env python3
"""Deterministic audio/video cue-selection rules recovered for task p13.

These pure functions encode the *verified* decision logic from static
disassembly of the original Windows UE 5.8 shipping executable
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082).
Addresses, ctor defaults and property offsets are listed in
``analysis/gameplay/av_cues_recovered.json -> command_semantics``.

The module needs no game files and is imported by
``tests/gameplay/test_av_cues.py`` to verify cue selection deterministically.
Only rules that were actually recovered are modelled; commands whose Execute
control flow is still partial are intentionally absent rather than guessed.
``confidence`` in each result states whether a route is directly proven by
disassembly (``confirmed_exe``) or is a labelled hypothesis (auto voice).
"""
from __future__ import annotations

from typing import Optional

CONFIRMED_EXE = "confirmed_exe"
HYPOTHESIS_NAME_CONVENTION = "hypothesis_name_convention"


# ---------------------------------------------------------------------------
# BGM / SE / volume / voice-effect controls
# ---------------------------------------------------------------------------

def select_play_bgm(
    *,
    keep_after_script_end: bool = False,
    fade_in_time: float = 1.0,
    fade_out_time: float = 1.0,
    skip: bool = False,
    owner_present: bool = True,
) -> dict:
    """PlayBGM Execute 0x144d64890 (ctor 0x144d646d0 defaults 1.0/1.0/false).

    * owner lookup 0x1414f4400 returning null with bKeepAfterScriptEnd==0 aborts
      (no cue is played).
    * bKeepAfterScriptEnd==0 binds the BGM handle/weakptr to script lifetime;
      true skips the binding so the cue survives script end.
    * Skip/fast-forward flag 0x144d56750 forces both fades to 0; otherwise each
      fade is clamped with max(x, 0).
    * Always calls audio director 0x144d4f700 on channel 1 and returns false
      (the command result bool is false on every path).
    """
    if not keep_after_script_end and not owner_present:
        return {
            "outcome": "no_play",
            "reason": "missing_script_owner",
            "channel": 1,
            "fade_in_effective": None,
            "fade_out_effective": None,
            "lifetime_bound": False,
            "returns": False,
            "confidence": CONFIRMED_EXE,
        }
    if skip:
        fade_in, fade_out = 0.0, 0.0
    else:
        fade_in, fade_out = max(0.0, float(fade_in_time)), max(0.0, float(fade_out_time))
    return {
        "outcome": "play_bgm",
        "channel": 1,
        "fade_in_effective": fade_in,
        "fade_out_effective": fade_out,
        "lifetime_bound": not keep_after_script_end,
        "audio_director_call": "0x144d4f700",
        "returns": False,
        "confidence": CONFIRMED_EXE,
    }


def select_play_se(
    *,
    loop: bool = False,
    sound_cue_loop: bool = False,
    name: str = "",
    keep_after_script_end: bool = False,
    fade_in_time: float = 0.0,
    volume: float = 1.0,
    skip: bool = False,
    owner_present: bool = True,
) -> dict:
    """PlaySE Execute 0x144d64e40 (ctor 0x144d64c20).

    * ``sound_cue_loop`` is the bool returned by Sound vtable+0x300.
    * With skip/fast-forward (0x144d56750): if Loop==0 && sound_cue_loop==0 &&
      Name empty && bKeepAfterScriptEnd==0 the command exits without playing;
      otherwise FadeInTime is forced to 0 and playback continues.
    * Simple one-shot path 0x144d4ec80 iff Name empty && FadeInTime<=0 &&
      sound_cue_loop==0 && bKeepAfterScriptEnd==0; every other playable case
      uses extended path 0x144d4e820 with Name/fade/keep.
    * bKeepAfterScriptEnd==0 binds the resolved sound (+0x70) to script lifetime;
      if the script owner lookup 0x1414f4400 is null no cue plays.
    """
    if skip:
        if not loop and not sound_cue_loop and not name and not keep_after_script_end:
            return {
                "outcome": "no_play",
                "reason": "skip_plain_oneshot",
                "fade_in_effective": 0.0,
                "route": "skip_drop",
                "confidence": CONFIRMED_EXE,
            }
        fade_in = 0.0
        route = "skip_continue_forced_fade_zero"
    else:
        fade_in = float(fade_in_time)
        route = "normal"

    if not keep_after_script_end and not owner_present:
        return {
            "outcome": "no_play",
            "reason": "missing_script_owner",
            "fade_in_effective": None,
            "route": route,
            "confidence": CONFIRMED_EXE,
        }

    simple = (not name) and fade_in <= 0.0 and (not sound_cue_loop) and (not keep_after_script_end)
    return {
        "outcome": "simple_oneshot" if simple else "extended",
        "route": route,
        "play_api": "0x144d4ec80" if simple else "0x144d4e820",
        "fade_in_effective": fade_in,
        "volume": float(volume),
        "loop": bool(loop),
        "sound_cue_loop": bool(sound_cue_loop),
        "name": name,
        "keep_after_script_end": bool(keep_after_script_end),
        "lifetime_bound": not keep_after_script_end,
        "confidence": CONFIRMED_EXE,
    }


def select_stop_bgm(*, fade_out_time: float = 1.0, director_present: bool = True) -> dict:
    """StopBGM Execute 0x144d65790: no Name filter, fade clamped >=0."""
    if not director_present:
        return {"outcome": "noop", "reason": "missing_audio_director", "returns": False,
                "confidence": CONFIRMED_EXE}
    return {
        "outcome": "stop_bgm",
        "fade_out_effective": max(0.0, float(fade_out_time)),
        "target": "current_bgm_track",
        "audio_director_call": "0x144d4d070",
        "args": {"tag": 1, "immediate": False},
        "returns": False,
        "confidence": CONFIRMED_EXE,
    }


def select_stop_se(*, name: str = "", fade_out_time: float = 0.5) -> dict:
    """StopSE Execute 0x144d65810 -> 0x144d4fe20(director, Name, 0, fade, "StopSE")."""
    return {
        "outcome": "stop_se",
        "name": name or None,
        "targets_untagged_se": not bool(name),
        "fade_out_time": float(fade_out_time),
        "audio_director_call": "0x144d4fe20",
        "confidence": CONFIRMED_EXE,
    }


def select_set_bgm_volume(
    *,
    volume: float = 1.0,
    duration: float = 0.5,
    wait: bool = False,
    skip: bool = False,
) -> dict:
    """SetBGMVolume Execute 0x144d653e0 -> 0x144d4fae0(director, Volume, Duration).

    Skip forces Duration to 0. The command blocks only when Wait && Duration>0,
    using timer 0x144d563d0(Duration); abort cancels via 0x144d563a0.
    """
    eff = 0.0 if skip else float(duration)
    blocks = bool(wait and eff > 0.0)
    return {
        "outcome": "set_bgm_volume",
        "audio_director_call": "0x144d4fae0",
        "volume": float(volume),
        "duration_effective": eff,
        "blocks": blocks,
        "timer_seconds": eff if blocks else None,
        "abort_cancels_timer": blocks,
        "confidence": CONFIRMED_EXE,
    }


# ---------------------------------------------------------------------------
# Fullscreen movie / movie-time / preload controls
# ---------------------------------------------------------------------------

def select_play_fullscreen_movie(
    *,
    wait: bool = True,
    keep_on_end: bool = False,
    chroma_key: bool = False,
    max_wait_seconds: float = 15.0,
    another_movie_active: bool = False,
) -> dict:
    """PlayFullscreenMovie Execute 0x144d812a0 -> entry play 0x144d5a180.

    * An active previous movie is stopped with reason "Replaced".
    * ChromaKey selects widget material path 0x144e57020.
    * If Wait==0 || KeepOnEnd!=0 a delegate 0x144d80dc0 is bound to the owning
      script object+0x70; if Wait!=0 the command binds finish callback
      0x144d81550 on entry+0x38 and blocks on timer MaxWaitSeconds.
    * Timeout slot92 stops with reason "Timeout"; cancel slot85 with "Abort".
      HideFullscreenMovie emits "Hidden" without ending the media.
    """
    bind_script_delegate = (not wait) or bool(keep_on_end)
    return {
        "outcome": "play_fullscreen_movie",
        "replaces_active": bool(another_movie_active),
        "replaced_reason": "Replaced" if another_movie_active else None,
        "chroma_key": bool(chroma_key),
        "chroma_material_path": "chroma_key_material" if chroma_key else "non_chroma",
        "keep_on_end": bool(keep_on_end),
        "blocks": bool(wait),
        "bind_script_delegate": bind_script_delegate,
        "script_delegate": "0x144d80dc0" if bind_script_delegate else None,
        "finish_callback": "0x144d81550" if wait else None,
        "timer_seconds": float(max_wait_seconds) if wait else None,
        "timeout_reason": "Timeout" if wait else None,
        "abort_reason": "Abort",
        "hide_reason": "Hidden",
        "confidence": CONFIRMED_EXE,
    }


def select_wait_fullscreen_movie(
    *,
    active: bool,
    handle_id: int,
    max_wait_seconds: float = 15.0,
) -> dict:
    """WaitFullscreenMovie Execute 0x144d8e6a0: wait only if active && handle!=0."""
    if not (active and handle_id != 0):
        return {
            "outcome": "immediate_return_false",
            "blocks": False,
            "reason": "no_active_fullscreen_movie",
            "confidence": CONFIRMED_EXE,
        }
    return {
        "outcome": "wait_fullscreen_movie",
        "blocks": True,
        "returns": True,
        "timer_seconds": float(max_wait_seconds),
        "timeout_reason": "Timeout",
        "timeout_stop_api": "0x144d5a840",
        "finish_callback": "0x144d8e800",
        "confidence": CONFIRMED_EXE,
    }


def select_hide_fullscreen_movie(*, active: bool, hidden: bool) -> dict:
    """HideFullscreenMovie Execute 0x144d7f430 -> 0x144d5a0c0.

    Hide only hides the widget; it does not stop playback or clear the active
    handle, so WaitFullscreenMovie still waits for the real end/timeout.
    """
    if active:
        return {
            "outcome": "hide_active_movie",
            "emit_reason": "Hidden",
            "cleanup": False,
            "keeps_active_handle": True,
            "confidence": CONFIRMED_EXE,
        }
    if hidden:
        return {
            "outcome": "hide_already_hidden_movie",
            "emit_reason": None,
            "cleanup": False,
            "keeps_active_handle": True,
            "confidence": CONFIRMED_EXE,
        }
    return {
        "outcome": "cleanup_no_active_movie",
        "emit_reason": None,
        "cleanup": True,
        "cleanup_api": "0x144d5a750",
        "keeps_active_handle": False,
        "confidence": CONFIRMED_EXE,
    }


def select_preload_movie(
    *,
    wait: bool = False,
    already_open_finished: bool = False,
    max_wait_seconds: float = 10.0,
) -> dict:
    """PreloadMovie Execute 0x144d83600 -> preload function 0x144d55af0.

    Wait=false (the ctor default, used by both script exports) starts the
    preload and returns false immediately. Wait=true returns false if the media
    open already finished/valid; otherwise blocks on HandleOpenFinished with a
    MaxWaitSeconds timer, returning true.
    """
    if not wait:
        return {
            "outcome": "preload_started_fire_and_forget",
            "preload_call": "0x144d55af0",
            "blocks": False,
            "returns": False,
            "confidence": CONFIRMED_EXE,
        }
    if already_open_finished:
        return {
            "outcome": "preload_already_finished",
            "preload_call": "0x144d55af0",
            "blocks": False,
            "returns": False,
            "confidence": CONFIRMED_EXE,
        }
    return {
        "outcome": "wait_for_open_finished",
        "preload_call": "0x144d55af0",
        "blocks": True,
        "returns": True,
        "bind_delegates": ["HandleOpenFinished"],
        "timer_seconds": float(max_wait_seconds),
        "timeout_cancels_and_finishes": True,
        "confidence": CONFIRMED_EXE,
    }


def movie_time_seconds(ticks_100ns: int) -> float:
    """Media time conversion from 0x143c2cbd0: 100-ns ticks * 1e-7."""
    return float(ticks_100ns) * 1e-7


def select_wait_movie_time(
    *,
    skip: bool = False,
    playing: bool = False,
    paused: bool = False,
    current_seconds: float = 0.0,
    seconds: float = 0.0,
    max_wait_seconds: float = 10.0,
) -> dict:
    """WaitMovieTime Execute 0x144d8e9c0: relative media-time sync, not a sleep."""
    if skip:
        return {"outcome": "immediate_return_false", "blocks": False,
                "reason": "skip_flag", "confidence": CONFIRMED_EXE}
    if not (playing or paused):
        return {"outcome": "immediate_return_false", "blocks": False,
                "reason": "player_not_playing_or_paused", "confidence": CONFIRMED_EXE}
    if current_seconds >= seconds:
        return {"outcome": "immediate_return_false", "blocks": False,
                "reason": "target_time_already_reached", "confidence": CONFIRMED_EXE}
    return {
        "outcome": "wait_media_time",
        "blocks": True,
        "returns": True,
        "timer_seconds": float(max_wait_seconds),
        "tick_callback": "0x144d8ec40",
        "target_seconds": float(seconds),
        "current_seconds": float(current_seconds),
        "confidence": CONFIRMED_EXE,
    }


def wait_movie_time_tick_done(
    *,
    active: bool,
    skip: bool,
    current_seconds: float,
    seconds: float,
    playing: bool,
    paused: bool,
) -> bool:
    """Tick callback 0x144d8ec40 completion condition."""
    if not active:
        return False
    return bool(skip or current_seconds >= seconds or not (playing or paused))


def select_pause_movie(*, playing: bool) -> dict:
    """PauseMovie Execute 0x144d800b0: pauses only when IsPlaying (0x143c2dd20)."""
    if playing:
        return {
            "outcome": "pause",
            "call": "0x143c2ef70",
            "has_resume_command": False,
            "confidence": CONFIRMED_EXE,
        }
    return {
        "outcome": "noop",
        "reason": "not_playing",
        "has_resume_command": False,
        "confidence": CONFIRMED_EXE,
    }


# ---------------------------------------------------------------------------
# Ending / death-call dismissal controls
# ---------------------------------------------------------------------------

def select_hide_death_call(
    *,
    world_present: bool = True,
    entry_found: bool = True,
    handle_present: bool = True,
    skip: bool = False,
    fade_seconds: float = 1.0,
    wait: bool = True,
) -> dict:
    """HideDeathCall Execute 0x144d7ee70 (ctor 0x144d7ee30 defaults 1.0/true).

    * Resolves world via vtable+0x170, validates the death-call weak handle
      through 0x144ce5640 and looks the entry up in [world+0x9e8] via
      0x142f072e0; missing world/handle/entry/+0x38 returns false without fade.
    * Skip flag 0x144d56750 forces effective fade to 0.0, else FadeSeconds.
      Calls 0x144d57dc0(entry, effective_fade).
    * Blocks (returns true) only when Wait && effective_fade > 0, using timer
      0x144d563d0(effective_fade); abort slot85 is base cancel 0x144d563a0.
    """
    if not world_present or not handle_present:
        return {
            "outcome": "noop",
            "reason": "missing_world_or_death_call_handle",
            "apply_fade": False,
            "blocks": False,
            "returns": False,
            "confidence": CONFIRMED_EXE,
        }
    if not entry_found:
        return {
            "outcome": "noop",
            "reason": "death_call_entry_not_found",
            "apply_fade": False,
            "blocks": False,
            "returns": False,
            "confidence": CONFIRMED_EXE,
        }
    fade = 0.0 if skip else float(fade_seconds)
    blocks = bool(wait and fade > 0.0)
    return {
        "outcome": "dismiss_and_wait" if blocks else "dismiss_immediately",
        "entry_lookup": "0x142f072e0",
        "apply_fade": True,
        "apply_fade_call": "0x144d57dc0",
        "fade_effective": fade,
        "blocks": blocks,
        "returns": blocks,
        "timer_seconds": fade if blocks else None,
        "abort_call": "0x144d563a0",
        "confidence": CONFIRMED_EXE,
    }


def select_hide_ending(
    *,
    target_found: bool = True,
    object_found: bool = True,
    wait: bool = True,
    already_hiding: bool = False,
    fade_seconds: float = 0.0,
    keep_back_seconds: float = 0.0,
) -> dict:
    """HideEnding Execute 0x144d7f010 (ctor 0x144d7ef80 defaults 0.0/0.0/true).

    * Unbinds any prior delegate at [+0xa8]+0x380 (handle +0xb0), resolves the
      target via 0x144cee190/0x144d61f60(...,"HideEnding") and world object via
      0x144d61d40(world, ...,"HideEnding"); lookup/validation failure returns
      false without applying.
    * Calls 0x144d99770(obj, FadeSeconds, KeepBackSeconds).
    * Blocks (returns true) only when Wait && obj+0x3b4 == 0: stores obj at
      +0xa8, arms timer 0x144d563d0(this, 0.0), binds callback 0x144d7f1f0 at
      obj+0x380 (handle +0xb0); callback clears state and jumps to base finish
      0x144d56700. Otherwise returns false immediately after applying.
    * Abort slot85 0x144d7efc0 unbinds/clears and jumps to base cancel
      0x144d563a0.
    """
    if not target_found:
        return {
            "outcome": "noop",
            "reason": "hide_ending_target_not_found",
            "apply_hide": False,
            "blocks": False,
            "returns": False,
            "confidence": CONFIRMED_EXE,
        }
    if not object_found:
        return {
            "outcome": "noop",
            "reason": "hide_ending_world_object_not_found",
            "apply_hide": False,
            "blocks": False,
            "returns": False,
            "confidence": CONFIRMED_EXE,
        }
    blocks = bool(wait and not already_hiding)
    reason = None
    if not blocks:
        reason = "wait_false" if not wait else "ending_already_hiding_obj_flag_0x3b4"
    return {
        "outcome": "apply_hide_and_wait" if blocks else "apply_hide_and_return_false",
        "reason": reason,
        "apply_hide": True,
        "apply_hide_call": "0x144d99770",
        "fade_seconds": float(fade_seconds),
        "keep_back_seconds": float(keep_back_seconds),
        "blocks": blocks,
        "returns": blocks,
        "timer_seconds": 0.0 if blocks else None,
        "finish_callback": "0x144d7f1f0" if blocks else None,
        "finish_jump": "0x144d56700",
        "abort_call": "0x144d7efc0",
        "base_cancel_call": "0x144d563a0",
        "confidence": CONFIRMED_EXE,
    }


# ---------------------------------------------------------------------------
# Fam animation / dialogue voice routing
# ---------------------------------------------------------------------------

def fam_anim_wait_timer_seconds(
    *,
    wait: bool = True,
    max_wait_seconds: float = 30.0,
    hold_first_frame: float = 0.0,
) -> float:
    """Timer formula in PlayFamAnim Execute 0x144d6a3b0.

    If MaxWaitSeconds>0 && Wait: max(0, HoldFirstFrame) + MaxWaitSeconds;
    otherwise MaxWaitSeconds.
    """
    if wait and max_wait_seconds > 0.0:
        return max(0.0, float(hold_first_frame)) + float(max_wait_seconds)
    return float(max_wait_seconds)


def select_play_fam_anim(
    *,
    has_anim_data: bool = True,
    tag_instanced_struct: bool = False,
    wait: bool = True,
    max_wait_seconds: float = 30.0,
    hold_first_frame: float = 0.0,
    handle_created: bool = True,
) -> dict:
    """PlayFamAnim Execute 0x144d6a3b0 selection/timer rules.

    * Data InstancedStruct class 0x14447cc20 -> play by GameplayTag via
      0x144daf560 (runtime chooser selects the concrete asset).
    * Otherwise resolves the asset via 0x144484390 and calls 0x144daf620.
    * Null handle -> false. Success sets active +0xc0=1, waiting +0xc1=Wait,
      binds "HandlePlayed"/"HandleFinished", starts timer with the formula in
      ``fam_anim_wait_timer_seconds``.
    """
    if not has_anim_data:
        return {"outcome": "no_play", "reason": "missing_anim_instanced_struct",
                "returns": False, "confidence": CONFIRMED_EXE}
    if not handle_created:
        return {"outcome": "no_handle", "returns": False, "confidence": CONFIRMED_EXE}
    timer = fam_anim_wait_timer_seconds(
        wait=wait, max_wait_seconds=max_wait_seconds, hold_first_frame=hold_first_frame
    )
    return {
        "outcome": "play_by_tag" if tag_instanced_struct else "play_by_asset",
        "play_call": "0x144daf560" if tag_instanced_struct else "0x144daf620",
        "selector": "runtime_tag_chooser" if tag_instanced_struct else "direct_asset",
        "returns": True,
        "active": True,
        "waiting": bool(wait),
        "timer_seconds": timer,
        "callbacks": ["HandlePlayed", "HandleFinished"],
        "confidence": CONFIRMED_EXE,
    }


def select_dialogue_voice(
    *,
    no_voice_flag: bool = False,
    outer_skip: bool = False,
    active_instance_valid: bool = True,
    explicit_voice: bool = False,
    text_key: Optional[str] = None,
) -> dict:
    """Dialogue voice branch routing (Execute 0x144d7c790).

    DialogueNoVoice sets +0xc0=1 (suppress voice). Accept/Choice/Dialogue use
    explicit Voice InstancedStruct when serialized. Other text keys route to
    /Game/Bacchus/Audio/Voice/<key> only as a name-convention hypothesis; this
    is explicitly *not* instruction-proven.
    """
    if no_voice_flag:
        return {"voice_route": "suppressed_no_voice", "voice_asset": None,
                "confidence": CONFIRMED_EXE}
    if not active_instance_valid or outer_skip:
        return {"voice_route": "skipped_voice_branch", "voice_asset": None,
                "confidence": CONFIRMED_EXE}
    if explicit_voice:
        return {"voice_route": "explicit_voice_instanced_struct", "voice_asset": True,
                "confidence": CONFIRMED_EXE}
    if text_key:
        return {
            "voice_route": "auto_voice_by_text_key_hypothesis",
            "voice_asset": f"/Game/Bacchus/Audio/Voice/{text_key}",
            "confidence": HYPOTHESIS_NAME_CONVENTION,
        }
    return {"voice_route": "none", "voice_asset": None, "confidence": CONFIRMED_EXE}
