#!/usr/bin/env python3
"""Live behavioral probe of the original shipping game's config serialization (p45 helper agent-12).

Runs the original Windows UE 5.8 shipping executable headless (`-nullrhi
-nosound -windowed -ResX=640 -ResY=360 -unattended`) for a small matrix of
crafted `GameUserSettings.ini` / `UINavigation.ini` inputs, captures what the
original build actually loads and writes back to disk, and emits:

  * analysis/rev/p45_agent12_live_matrix.json   (machine summary)
  * analysis/rev/p45_agent12_capture/GameUserSettings.ini + UINavigation.ini
    (the untouched fresh-profile capture, byte-identical to the shipping exe)
  * tests/rev/p45_agent12_live/<case>.in.* / <case>.out.* (pinned vectors)

Only derived text files are produced; the original exe stays in
C:\\dgps4-cache\\original.  The script uses the real %LOCALAPPDATA% game folder
(the shipping exe resolves it through the Windows shell, not the environment
variable) and wipes/restores it around every case.

Usage:
  python tools/rev/p45_agent12_live_probe.py run \
      --exe "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
      --root "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK"

  python tools/rev/p45_agent12_live_probe.py list
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

EXE_NAME = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
GAME_DIR_NAME = "PUKEY_GODDESS_SHOT_TRICK"
SETTINGS_REL = Path("Saved/Config/Windows/GameUserSettings.ini")
UINAV_REL = Path("Saved/Config/Windows/UINavigation.ini")
DEFAULT_ARGS = ["-nullrhi", "-nosound", "-windowed", "-ResX=640", "-ResY=360", "-unattended"]
UINAV_ARGS = ["-nullrhi", "-nosound", "-windowed", "-ResX=640", "-ResY=360", "-unattended"]

BCS_SECTION = "[/Script/Bacchus.BCS_GameUserSettings]"
ENGINE_SECTION = "[/Script/Engine.GameUserSettings]"
UINAV_SECTION = "[/Script/UINavigation.UINavDefaultInputSettings]"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def local_appdata() -> Path:
    v = os.environ.get("LOCALAPPDATA")
    if not v:
        raise SystemExit("LOCALAPPDATA is not set")
    return Path(v)


def kill_game_processes() -> None:
    subprocess.run(
        ["taskkill", "/F", "/T", "/IM", EXE_NAME],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    time.sleep(0.2)


class IniText:
    """Minimal CRLF/LF-preserving line editor used only to build probe inputs."""

    def __init__(self, text: str):
        self.eol = "\r\n" if "\r\n" in text else "\n"
        # keep the original trailing-EOL state
        self.trailing = text.endswith("\n") or text.endswith("\r")
        body = text.replace("\r\n", "\n").replace("\r", "\n")
        if body.endswith("\n"):
            body = body[:-1]
        self.lines = body.split("\n") if body != "" else []

    def text(self) -> str:
        out = "\n".join(self.lines)
        if self.trailing:
            out += "\n"
        return out.replace("\n", self.eol)

    def bytes(self) -> bytes:
        return self.text().encode("utf-8")

    def section_range(self, section: str) -> tuple[int, int] | None:
        start = None
        for i, line in enumerate(self.lines):
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                if start is not None:
                    return start, i
                if s == section:
                    start = i
        if start is None:
            return None
        return start, len(self.lines)

    def set_key(self, section: str, key: str, value: str) -> None:
        rng = self.section_range(section)
        if rng is None:
            raise KeyError(f"section {section} absent")
        start, end = rng
        for i in range(start + 1, end):
            line = self.lines[i]
            if "=" in line and line.split("=", 1)[0].strip() == key:
                self.lines[i] = f"{key}={value}"
                return
        self.lines.insert(end, f"{key}={value}")

    def remove_key(self, section: str, key: str) -> None:
        rng = self.section_range(section)
        if rng is None:
            return
        start, end = rng
        self.lines = [
            line
            for i, line in enumerate(self.lines)
            if not (start < i < end and "=" in line and line.split("=", 1)[0].strip() == key)
        ]

    def insert_after_header(self, section: str, new_lines: list[str]) -> None:
        rng = self.section_range(section)
        if rng is None:
            raise KeyError(f"section {section} absent")
        start, _ = rng
        self.lines[start + 1 : start + 1] = new_lines

    def remove_section(self, section: str) -> None:
        rng = self.section_range(section)
        if rng is None:
            return
        start, end = rng
        del self.lines[start:end]


NON_DEFAULT_BCS = {
    "TextSpeedType": "EBCS_TextSpeedType_Fast",
    "SoundVolumeMaster": "42",
    "SoundVolumeBGM": "43",
    "SoundVolumeSE": "44",
    "SoundVolumeVoice": "45",
    "LookSensitivityMouse": "7",
    "LookSensitivityGamepad": "8",
    "bSpecialScreenEffect": "False",
    "SearchFieldOfView": "85",
    "SearchMoveSpeedPercent": "110",
    "bInvertLookYMouse": "True",
    "bInvertLookYGamepad": "True",
    "MoveKeyPreset": "ArrowKeys",
    "BorderlessRenderResolution": "(X=11,Y=22)",
}


def build_cases(baseline: bytes, uinav_baseline: bytes) -> list[dict]:
    """Return all probe case definitions.  Each mutation callable gets IniText."""
    base_text = baseline.decode("utf-8")

    def mut(fn: Callable[[IniText], None] | None) -> Callable[[IniText], None] | None:
        return fn

    def set_bcs(key: str, value: str) -> Callable[[IniText], None]:
        def f(t: IniText) -> None:
            t.set_key(BCS_SECTION, key, value)
        return f

    def set_many(values: dict[str, str]) -> Callable[[IniText], None]:
        def f(t: IniText) -> None:
            for k, v in values.items():
                t.set_key(BCS_SECTION, k, v)
        return f

    def chain(*fns: Callable[[IniText], None]) -> Callable[[IniText], None]:
        def f(t: IniText) -> None:
            for fn in fns:
                fn(t)
        return f

    cases: list[dict] = []

    def add(
        name: str,
        description: str,
        *,
        settings: bytes | str | None = None,
        uinav: bytes | str | None = None,
        args: list[str] | None = None,
        watch_uinav: bool = False,
        watch_settings: bool = True,
        timeout: float = 12.0,
        expect: str = "",
    ) -> None:
        if isinstance(settings, str):
            settings = settings.encode("utf-8")
        if isinstance(uinav, str):
            uinav = uinav.encode("utf-8")
        cases.append(
            {
                "name": name,
                "description": description,
                "settings": settings,
                "uinav": uinav,
                "args": args or DEFAULT_ARGS,
                "watch_uinav": watch_uinav,
                "watch_settings": watch_settings,
                "timeout": timeout,
                "expect": expect,
            }
        )

    # -- fresh-profile captures -------------------------------------------
    add("fresh_default_640x360", "No INI present; fresh default capture at 640x360",
        expect="original writes GameUserSettings.ini + UINavigation.ini from class defaults")
    add("fresh_1280x720", "No INI present; launched with -ResX=1280 -ResY=720",
        args=["-nullrhi", "-nosound", "-windowed", "-ResX=1280", "-ResY=720", "-unattended"],
        expect="command-line resolution effect on written settings")
    add("fresh_fullscreen_1280x720", "No INI present; -fullscreen -ResX=1280 -ResY=720",
        args=["-nullrhi", "-nosound", "-fullscreen", "-ResX=1280", "-ResY=720", "-unattended"],
        expect="FullscreenMode and resolution keys written by original")
    add("fresh_ultrawide_1920x1080", "No INI present; -ResX=1920 -ResY=1080 (sg.ResolutionQuality formula probe)",
        args=["-nullrhi", "-nosound", "-windowed", "-ResX=1920", "-ResY=1080", "-unattended"],
        expect="sg.ResolutionQuality vs resolution")

    # -- round-trip / baseline control -----------------------------------
    add("control_rewrite_baseline", "Existing baseline INI unchanged with args 640x360",
        settings=baseline, expect="does the exe rewrite an already-canonical file?")
    add("control_rewrite_canary", "Baseline + sg.ResolutionQuality=50 canary (forces SaveConfig rewrite)",
        settings=baseline.replace(b"sg.ResolutionQuality=100", b"sg.ResolutionQuality=50"),
        expect="exe recomputes sg.ResolutionQuality and rewrites canonical INI = fresh baseline")
    add("nondefault_bcs_all", "All 14 non-default BCS scalar/struct keys + inherited engine keys + canary",
        settings=baseline, uinav=None,
        expect="original reads and preserves non-default BCS values")
    # fill in nondefault input below (needs IniText) -- handled in helper

    # helper to create mutated baseline inputs right here.  Every mutated input
    # carries an sg.ResolutionQuality=50 canary that the exe always recomputes
    # to its canonical value, forcing a SaveConfig rewrite so the output shows
    # exactly which input values the original loaded.
    def mutated(fn: Callable[[IniText], None], *, eol: str | None = None, canary: bool = True) -> bytes:
        t = IniText(base_text)
        fn(t)
        b = t.bytes()
        if canary:
            if b"sg.ResolutionQuality=100" not in b:
                raise RuntimeError("canary location missing")
            b = b.replace(b"sg.ResolutionQuality=100", b"sg.ResolutionQuality=50", 1)
        if eol == "lf":
            b = b.replace(b"\r\n", b"\n")
        return b

    def nondefault_fn(t: IniText) -> None:
        for k, v in NON_DEFAULT_BCS.items():
            t.set_key(BCS_SECTION, k, v)
        # inherited engine keys live in the same BCS section
        for k, v in {
            "bUseVSync": "True",
            "ResolutionSizeX": "1024",
            "ResolutionSizeY": "576",
            "LastUserConfirmedResolutionSizeX": "1024",
            "LastUserConfirmedResolutionSizeY": "576",
            "FullscreenMode": "2",
            "LastConfirmedFullscreenMode": "2",
            "PreferredFullscreenMode": "2",
            "FrameRateLimit": "60.000000",
            "bUseDynamicResolution": "True",
        }.items():
            t.set_key(BCS_SECTION, k, v)

    cases[-1]["settings"] = mutated(nondefault_fn)

    add("bacchus_defaults_applied_false", "bBacchusDefaultsApplied=False + SoundVolumeMaster=42",
        settings=mutated(chain(set_bcs("bBacchusDefaultsApplied", "False"), set_bcs("SoundVolumeMaster", "42"))),
        expect="BCS defaults-applied migration branch")
    add("move_key_preset_initialized_false", "bMoveKeyPresetInitialized=False + MoveKeyPreset=ArrowKeys",
        settings=mutated(chain(set_bcs("bMoveKeyPresetInitialized", "False"), set_bcs("MoveKeyPreset", "ArrowKeys"))),
        expect="move-key preset migration branch")

    # -- Version gate ----------------------------------------------------
    add("version_4", "Version=4 in BCS section + SoundVolumeMaster=42, TextSpeedType=Fast",
        settings=mutated(chain(set_bcs("Version", "4"), set_bcs("SoundVolumeMaster", "42"),
                               set_bcs("TextSpeedType", "EBCS_TextSpeedType_Fast"))),
        expect="UGameUserSettings::LoadSettings Version==5 gate")
    add("version_6", "Version=6 in BCS section + SoundVolumeMaster=42, TextSpeedType=Fast",
        settings=mutated(chain(set_bcs("Version", "6"), set_bcs("SoundVolumeMaster", "42"),
                               set_bcs("TextSpeedType", "EBCS_TextSpeedType_Fast"))),
        expect="Version==5 gate (newer)")
    add("version_missing", "Version key removed + SoundVolumeMaster=42, TextSpeedType=Fast",
        settings=mutated(chain(lambda t: t.remove_key(BCS_SECTION, "Version"),
                               set_bcs("SoundVolumeMaster", "42"),
                               set_bcs("TextSpeedType", "EBCS_TextSpeedType_Fast"))),
        expect="missing Version default (0 != 5) skips reads")
    add("version_empty", "Version= (empty value) + SoundVolumeMaster=42",
        settings=mutated(chain(set_bcs("Version", ""), set_bcs("SoundVolumeMaster", "42"))),
        expect="empty Version parse")

    # -- enum parsing ----------------------------------------------------
    add("enum_colon_prefix", "TextSpeedType=EBCS_TextSpeedType::Fast",
        settings=mutated(set_bcs("TextSpeedType", "EBCS_TextSpeedType::Fast")))
    add("enum_bare_member", "TextSpeedType=Fast",
        settings=mutated(set_bcs("TextSpeedType", "Fast")))
    add("enum_invalid_member", "TextSpeedType=EBCS_TextSpeedType_Bogus",
        settings=mutated(set_bcs("TextSpeedType", "EBCS_TextSpeedType_Bogus")))
    add("enum_sentinel_max", "TextSpeedType=EBCS_TextSpeedType_EBCS_MAX",
        settings=mutated(set_bcs("TextSpeedType", "EBCS_TextSpeedType_EBCS_MAX")))
    add("enum_lowercase", "TextSpeedType=ebcs_textspeedtype_fast",
        settings=mutated(set_bcs("TextSpeedType", "ebcs_textspeedtype_fast")))
    add("enum_spaces", "TextSpeedType= EBCS_TextSpeedType_Fast (leading/trailing spaces)",
        settings=mutated(set_bcs("TextSpeedType", " EBCS_TextSpeedType_Fast ")))

    # -- bool parsing ----------------------------------------------------
    add("bool_numeric_1_0", "bInvertLookYMouse=1, bSpecialScreenEffect=0",
        settings=mutated(chain(set_bcs("bInvertLookYMouse", "1"), set_bcs("bSpecialScreenEffect", "0"))))
    add("bool_lowercase", "bInvertLookYMouse=true",
        settings=mutated(set_bcs("bInvertLookYMouse", "true")))
    add("bool_bad_word", "bInvertLookYMouse=yes",
        settings=mutated(set_bcs("bInvertLookYMouse", "yes")))
    add("bool_empty", "bInvertLookYMouse=",
        settings=mutated(set_bcs("bInvertLookYMouse", "")))

    # -- int parsing -----------------------------------------------------
    add("int_bad_alpha", "SoundVolumeMaster=abc",
        settings=mutated(set_bcs("SoundVolumeMaster", "abc")))
    add("int_out_of_range", "SoundVolumeMaster=99999999999",
        settings=mutated(set_bcs("SoundVolumeMaster", "99999999999")))
    add("int_negative", "SoundVolumeMaster=-5 (does LoadConfig clamp?)",
        settings=mutated(set_bcs("SoundVolumeMaster", "-5")))
    add("int_plus_sign", "SoundVolumeMaster=+37",
        settings=mutated(set_bcs("SoundVolumeMaster", "+37")))

    # -- IntPoint parsing ------------------------------------------------
    add("intpoint_spaces", "BorderlessRenderResolution=(X = 11, Y = 22)",
        settings=mutated(set_bcs("BorderlessRenderResolution", "(X = 11, Y = 22)")))
    add("intpoint_lowercase", "BorderlessRenderResolution=(x=11,y=22)",
        settings=mutated(set_bcs("BorderlessRenderResolution", "(x=11,y=22)")))
    add("intpoint_bare_tuple", "BorderlessRenderResolution=(11,22)",
        settings=mutated(set_bcs("BorderlessRenderResolution", "(11,22)")))
    add("intpoint_negative", "BorderlessRenderResolution=(X=-11,Y=-22)",
        settings=mutated(set_bcs("BorderlessRenderResolution", "(X=-11,Y=-22)")))

    # -- GVAS-only keys present in INI -----------------------------------
    add("gvas_only_keys_present", "Add DialogueTextSpeedScale=2.5 + bDialogueIgnoreUserTextSpeed=True to BCS section",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, [
            "DialogueTextSpeedScale=2.5", "bDialogueIgnoreUserTextSpeed=True"])))
    add("gvas_only_float_nan", "Add DialogueTextSpeedScale=nan",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["DialogueTextSpeedScale=nan"])))
    add("gvas_only_float_garbage", "Add DialogueTextSpeedScale=abc",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["DialogueTextSpeedScale=abc"])))

    # -- encoding / structural edge cases --------------------------------
    add("bom_utf8_nondefault", "UTF-8 BOM + SoundVolumeMaster=42 + canary",
        settings=b"\xef\xbb\xbf" + mutated(set_bcs("SoundVolumeMaster", "42")))
    inv = mutated(set_bcs("SoundVolumeMaster", "42"))
    inv = inv.replace(b"[/Script/Bacchus.BCS_GameUserSettings]\r\n",
                      b"[/Script/Bacchus.BCS_GameUserSettings]\r\n; bad byte \xff comment\r\n")
    add("invalid_utf8_comment", "Invalid UTF-8 byte 0xFF inside a comment line + SoundVolumeMaster=42 + canary",
        settings=inv)

    add("duplicate_key_textspeed", "TextSpeedType=Fast appears twice (Fast then Slow)",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["TextSpeedType=EBCS_TextSpeedType_Slow"])))
    add("unknown_key_in_bcs", "Insert UnknownConfigKey=foo into BCS section",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["UnknownConfigKey=foo"])))
    add("missing_keys_volume_and_preset", "Remove SoundVolumeMaster + MoveKeyPreset lines",
        settings=mutated(chain(lambda t: t.remove_key(BCS_SECTION, "SoundVolumeMaster"),
                               lambda t: t.remove_key(BCS_SECTION, "MoveKeyPreset"))))
    add("missing_section_bcs", "Remove the whole [BCS] section (other sections remain)",
        settings=mutated(lambda t: t.remove_section(BCS_SECTION)))
    add("missing_section_engine", "Remove [/Script/Engine.GameUserSettings] section",
        settings=mutated(lambda t: t.remove_section(ENGINE_SECTION)))
    add("garbage_line_in_bcs", "Insert a line without '=' inside BCS section",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["this line has no equals sign"])))
    add("garbage_line_top", "Insert a line without '=' before first section",
        settings=mutated(lambda t: t.lines.insert(0, "garbage line without equals")))
    add("reordered_keys", "Move TextSpeedType to the end of BCS section",
        settings=mutated(lambda t: (
            t.remove_key(BCS_SECTION, "TextSpeedType"),
            t.set_key(BCS_SECTION, "TextSpeedType", "EBCS_TextSpeedType_Fast"),
        )))
    add("lf_only_line_endings", "Baseline converted to LF-only + SoundVolumeMaster=42",
        settings=mutated(set_bcs("SoundVolumeMaster", "42"), eol="lf"))
    add("no_trailing_newline", "Baseline with final CRLF stripped + SoundVolumeMaster=42 + canary",
        settings=(lambda t: (t.set_key(BCS_SECTION, "SoundVolumeMaster", "42"),
                             setattr(t, "trailing", False),
                             t.bytes().replace(b"sg.ResolutionQuality=100", b"sg.ResolutionQuality=50", 1))[-1])(IniText(base_text)))
    add("empty_existing_file", "Existing zero-byte GameUserSettings.ini", settings=b"")
    add("garbage_only_file", "Existing INI containing only random garbage", settings=b"not an ini at all\n")
    add("crlf_comment_hash", "Add # comment and blank line inside BCS section",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["# hash comment", ""])))
    add("section_name_trailing_space", "Section header with trailing space '[BCS ]' ignored? (duplicate empty section)",
        settings=mutated(lambda t: t.lines.insert(0, f"[{BCS_SECTION[1:-1]} ]")))
    add("key_spaces_around_equals", "SoundVolumeMaster = 42 (spaces around =)",
        settings=mutated(lambda t: t.lines.insert(0, "")).replace(
            b"SoundVolumeMaster=100", b"SoundVolumeMaster = 42"))
    add("readonly_file", "Existing baseline marked read-only + SoundVolumeMaster=42 + canary",
        settings=mutated(set_bcs("SoundVolumeMaster", "42")), timeout=10.0,
        expect="read-only attribute handling (set by runner)")
    add("extra_unknown_section", "Append [ExtraUnknownSection] Foo=Bar + canary",
        settings=mutated(lambda t: t.lines.extend(["[ExtraUnknownSection]", "Foo=Bar"])))
    add("scalability_other_changed", "sg.ShadowQuality=3 + canary",
        settings=mutated(lambda t: t.set_key("[ScalabilityGroups]", "sg.ShadowQuality", "3")))
    add("engine_section_bUseDesiredScreenHeight_true", "Change bUseDesiredScreenHeight=True + canary",
        settings=mutated(lambda t: t.set_key(ENGINE_SECTION, "bUseDesiredScreenHeight", "True")))

    # -- follow-up: bool token matrix (both keys = token -> (True,True)=true,
    #    (False,False)=false, (True,False)=invalid/left default) -----------
    for slug, tok in (
        ("no", "no"), ("off", "off"), ("on", "on"), ("2", "2"), ("neg1", "-1"),
        ("random", "random"), ("FALSE", "FALSE"), ("TRUE", "TRUE"),
        ("false_trailing_space", "False "), ("0", "0"), ("1", "1"),
    ):
        add(f"bool_tok_{slug}",
            f"bSpecialScreenEffect={tok!r} and bInvertLookYMouse={tok!r} + canary",
            settings=mutated(chain(set_bcs("bSpecialScreenEffect", tok),
                                   set_bcs("bInvertLookYMouse", tok))))

    add("bool_empty_default_true", "bSpecialScreenEffect= (empty; class default True)",
        settings=mutated(set_bcs("bSpecialScreenEffect", "")))

    # -- follow-up: int parser edge cases --------------------------------
    for key, val in (
        ("SoundVolumeMaster", "3.5"),
        ("SoundVolumeMaster", ""),
        ("SoundVolumeMaster", "0x10"),
        ("SoundVolumeMaster", " 42 "),
        ("SoundVolumeMaster", "-99999999999"),
        ("SoundVolumeMaster", "007"),
        ("SoundVolumeMaster", "42abc"),
    ):
        slug = (val.strip() or "empty").replace(" ", "_").replace(".", "p").replace("-", "neg").replace("+", "pos")
        if slug in ("abc",):
            slug = "alpha_dup"
        add(f"int_tok_{slug}", f"SoundVolumeMaster={val!r} + canary",
            settings=mutated(set_bcs(key, val)))
    add("int_bad_alpha_sens", "LookSensitivityMouse=abc (default 3) + canary",
        settings=mutated(set_bcs("LookSensitivityMouse", "abc")))
    add("int_empty_sens", "LookSensitivityMouse= (default 3) + canary",
        settings=mutated(set_bcs("LookSensitivityMouse", "")))

    # -- follow-up: Version gate scope -----------------------------------
    def version_engine_fn(version: str) -> Callable[[IniText], None]:
        def f(t: IniText) -> None:
            for k, v in NON_DEFAULT_BCS.items():
                t.set_key(BCS_SECTION, k, v)
            for k, v in {
                "bUseVSync": "True",
                "ResolutionSizeX": "1024",
                "ResolutionSizeY": "576",
                "LastUserConfirmedResolutionSizeX": "1024",
                "LastUserConfirmedResolutionSizeY": "576",
                "FullscreenMode": "2",
                "LastConfirmedFullscreenMode": "2",
                "PreferredFullscreenMode": "2",
                "FrameRateLimit": "60.000000",
                "DesiredScreenWidth": "1000",
                "DesiredScreenHeight": "600",
                "HDRDisplayOutputNits": "500",
                "bUseDynamicResolution": "True",
                "bUseHDRDisplayOutput": "True",
            }.items():
                t.set_key(BCS_SECTION, k, v)
            t.set_key(BCS_SECTION, "Version", version)
        return f

    add("version_4_with_engine", "Version=4 + all non-default BCS and UGameUserSettings keys",
        settings=mutated(version_engine_fn("4")),
        expect="which properties are gated by Version==5?")
    add("version_5_all_control", "Version=5 + all non-default BCS and UGameUserSettings keys",
        settings=mutated(version_engine_fn("5")),
        expect="control: Version=5 loads everything")
    add("version_bad_word", "Version=abc + SoundVolumeMaster=42 + TextSpeedType=Fast",
        settings=mutated(chain(set_bcs("Version", "abc"), set_bcs("SoundVolumeMaster", "42"),
                               set_bcs("TextSpeedType", "EBCS_TextSpeedType_Fast"))))
    # FrameRateLimit=60 with bUseVSync=False was observed (ad hoc) to flip
    # bUseVSync to True only at exactly 60 fps; attribute it with pinned cases.
    for slug, fps, vsync in (
        ("fps60_vsync_false", "60.000000", "False"),
        ("fps144_vsync_false", "144.000000", "False"),
        ("fps0_vsync_false", "0.000000", "False"),
        ("fps60_vsync_true", "60.000000", "True"),
    ):
        add(f"frame_limit_{slug}",
            f"Version=5, FrameRateLimit={fps}, bUseVSync={vsync}",
            settings=mutated(chain(set_bcs("FrameRateLimit", fps),
                                   set_bcs("bUseVSync", vsync))),
            expect="probe FrameRateLimit/bUseVSync interaction")
    add("version_only_in_engine_section", "Move Version=5 line from BCS section to Engine section",
        settings=mutated(chain(set_bcs("SoundVolumeMaster", "42"),
                               set_bcs("TextSpeedType", "EBCS_TextSpeedType_Fast"),
                               lambda t: t.remove_key(BCS_SECTION, "Version"),
                               lambda t: t.set_key(ENGINE_SECTION, "Version", "5"))))

    # -- follow-up: Version gate section precedence ----------------------
    def engine_version_fn(bcs_version: str | None, engine_version: str | None) -> Callable[[IniText], None]:
        def f(t: IniText) -> None:
            t.set_key(BCS_SECTION, "FrameRateLimit", "60.000000")
            if bcs_version is None:
                t.remove_key(BCS_SECTION, "Version")
            else:
                t.set_key(BCS_SECTION, "Version", bcs_version)
            if engine_version is not None:
                t.set_key(ENGINE_SECTION, "Version", engine_version)
        return f

    add("version_engine_4_only", "No BCS Version; Engine section Version=4; FrameRateLimit=60",
        settings=mutated(engine_version_fn(None, "4")))
    add("version_engine_bad_only", "No BCS Version; Engine section Version=abc; FrameRateLimit=60",
        settings=mutated(engine_version_fn(None, "abc")))
    add("version_engine_5_only", "No BCS Version; Engine section Version=5; FrameRateLimit=60",
        settings=mutated(engine_version_fn(None, "5")))
    add("version_bcs5_engine4", "BCS Version=5 + Engine Version=4; FrameRateLimit=60",
        settings=mutated(engine_version_fn("5", "4")))
    add("version_bcs4_engine5", "BCS Version=4 + Engine Version=5; FrameRateLimit=60",
        settings=mutated(engine_version_fn("4", "5")))
    add("version_bcs_bad_engine5", "BCS Version=abc + Engine Version=5; FrameRateLimit=60",
        settings=mutated(engine_version_fn("abc", "5")))
    add("version_bcs5_engine_bad", "BCS Version=5 + Engine Version=abc; FrameRateLimit=60",
        settings=mutated(engine_version_fn("5", "abc")))
    add("version_both_5", "BCS Version=5 + Engine Version=5; FrameRateLimit=60",
        settings=mutated(engine_version_fn("5", "5")))

    # -- follow-up: migration branches with full non-default values -------
    def nondefault_plus(extra: dict[str, str]) -> Callable[[IniText], None]:
        def f(t: IniText) -> None:
            nondefault_fn(t)
            for k, v in extra.items():
                t.set_key(BCS_SECTION, k, v)
        return f

    add("bacchus_migration_full",
        "All 14 non-default BCS keys + bBacchusDefaultsApplied=False",
        settings=mutated(nondefault_plus({"bBacchusDefaultsApplied": "False"})))
    add("move_key_migration_full",
        "All 14 non-default BCS keys + bMoveKeyPresetInitialized=False",
        settings=mutated(nondefault_plus({"bMoveKeyPresetInitialized": "False"})))
    add("version_4_bacchus_false",
        "Version=4 + bBacchusDefaultsApplied=False + SoundVolumeMaster=42 + TextSpeedType=Fast",
        settings=mutated(chain(set_bcs("Version", "4"),
                               set_bcs("bBacchusDefaultsApplied", "False"),
                               set_bcs("SoundVolumeMaster", "42"),
                               set_bcs("TextSpeedType", "EBCS_TextSpeedType_Fast"))))
    add("version_4_movekey_false",
        "Version=4 + bMoveKeyPresetInitialized=False + MoveKeyPreset=ArrowKeys",
        settings=mutated(chain(set_bcs("Version", "4"),
                               set_bcs("bMoveKeyPresetInitialized", "False"),
                               set_bcs("MoveKeyPreset", "ArrowKeys"))))
    add("bacchus_defaults_key_missing",
        "bBacchusDefaultsApplied line removed + SoundVolumeMaster=42",
        settings=mutated(chain(lambda t: t.remove_key(BCS_SECTION, "bBacchusDefaultsApplied"),
                               set_bcs("SoundVolumeMaster", "42"))))
    add("move_key_preset_initialized_missing",
        "bMoveKeyPresetInitialized line removed + MoveKeyPreset=ArrowKeys",
        settings=mutated(chain(lambda t: t.remove_key(BCS_SECTION, "bMoveKeyPresetInitialized"),
                               set_bcs("MoveKeyPreset", "ArrowKeys"))))

    # -- follow-up: duplicate keys ---------------------------------------
    def dup_case(name: str, first: str, second: str) -> None:
        def f(t: IniText) -> None:
            # set existing line to `second`, then insert `first` before it
            t.set_key(BCS_SECTION, "TextSpeedType", second)
            rng = t.section_range(BCS_SECTION)
            assert rng is not None
            t.lines.insert(rng[0] + 1, f"TextSpeedType={first}")
        add(name, f"Duplicate TextSpeedType: first {first!r}, second {second!r}", settings=mutated(f))

    dup_case("dup_invalid_then_fast", "EBCS_TextSpeedType_Bogus", "EBCS_TextSpeedType_Fast")
    dup_case("dup_slow_then_fast", "EBCS_TextSpeedType_Slow", "EBCS_TextSpeedType_Fast")
    dup_case("dup_fast_then_slow", "EBCS_TextSpeedType_Fast", "EBCS_TextSpeedType_Slow")
    dup_case("dup_fast_then_bogus", "EBCS_TextSpeedType_Fast", "EBCS_TextSpeedType_Bogus")
    dup_case("dup_bogus_then_slow", "EBCS_TextSpeedType_Bogus", "EBCS_TextSpeedType_Slow")

    # -- follow-up: comments / blank lines -------------------------------
    add("comment_semicolon_in_bcs", "Insert '; plain semicolon comment' inside BCS section + canary",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["; plain semicolon comment"])))
    add("comment_semicolon_top", "Insert '; top semicolon comment' after METADATA line + canary",
        settings=mutated(lambda t: t.lines.insert(1, "; top semicolon comment")))
    add("blank_line_in_bcs", "Insert blank line inside BCS section + canary",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, [""])))

    # -- follow-up: GVAS-only key formatting ------------------------------
    add("gvas_only_float_scientific", "Add DialogueTextSpeedScale=1e2",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["DialogueTextSpeedScale=1e2"])))
    add("gvas_only_float_space", "Add 'DialogueTextSpeedScale= 2.5 '",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["DialogueTextSpeedScale= 2.5 "])))
    add("gvas_only_ignore_lower", "Add bDialogueIgnoreUserTextSpeed=true",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["bDialogueIgnoreUserTextSpeed=true"])))
    add("gvas_only_float_2p500000", "Add DialogueTextSpeedScale=2.500000",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["DialogueTextSpeedScale=2.500000"])))
    add("gvas_only_float_0p5", "Add DialogueTextSpeedScale=0.5",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["DialogueTextSpeedScale=0.5"])))
    add("unknown_key_spaces", "Add 'UnknownConfigKey=  hello  ' inside BCS section + canary",
        settings=mutated(lambda t: t.insert_after_header(BCS_SECTION, ["UnknownConfigKey=  hello  "])))
    add("key_case_lowercase_soundvolume",
        "Rewrite SoundVolumeMaster=100 key as lowercase 'soundvolumemaster=42' + canary",
        settings=mutated(lambda t: None).replace(b"SoundVolumeMaster=100", b"soundvolumemaster=42", 1))
    add("fullscreen_mode_0", "FullscreenMode=0 + canary",
        settings=mutated(set_bcs("FullscreenMode", "0")))
    add("fullscreen_mode_3", "FullscreenMode=3 + canary",
        settings=mutated(set_bcs("FullscreenMode", "3")))

    # -- follow-up: IntPoint edge ----------------------------------------
    add("intpoint_trailing_junk", "BorderlessRenderResolution=(X=11,Y=22)junk",
        settings=mutated(set_bcs("BorderlessRenderResolution", "(X=11,Y=22)junk")))
    add("intpoint_overflow", "BorderlessRenderResolution=(X=99999999999,Y=1)",
        settings=mutated(set_bcs("BorderlessRenderResolution", "(X=99999999999,Y=1)")))

    # -- UINavigation.ini -------------------------------------------------
    ui_text = uinav_baseline.decode("utf-8")
    add("uinav_control_rewrite", "Existing UINavigation.ini baseline; watch only UINavigation",
        settings=baseline, uinav=uinav_baseline, watch_uinav=True, watch_settings=False,
        expect="is an already-canonical UINavigation.ini rewritten?")
    ui_mod = IniText(ui_text)
    ui_mod.set_key(UINAV_SECTION, "DefaultInputVersion", "7")
    ui_mod.lines.insert(2, "CustomUnknownKey=hello")
    add("uinav_nondefault", "UINavigation.ini with DefaultInputVersion=7 + CustomUnknownKey=hello",
        settings=baseline, uinav=ui_mod.bytes(), watch_uinav=True, watch_settings=False,
        expect="does the plugin preserve config overrides/unknown keys?")
    add("uinav_garbage", "UINavigation.ini containing garbage bytes",
        settings=baseline, uinav=b"this is not an ini\n", watch_uinav=True, watch_settings=False,
        timeout=10.0, expect="corrupt UINavigation.ini recovery/overwrite")

    return cases


def parse_ini_lines(data: bytes) -> dict:
    """Independent minimal INI reader used to describe exe outputs."""
    text = data.decode("utf-8", errors="replace")
    sections: dict[str, list[tuple[str, str]]] = {}
    order: list[str] = []
    cur = ""
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = line[1:-1]
            if cur not in sections:
                sections[cur] = []
                order.append(cur)
            continue
        if "=" in raw:
            k, v = raw.split("=", 1)
            sections.setdefault(cur, []).append((k.strip(), v))
    return {"section_order": order, "sections": sections}


def values_of(parsed: dict, section: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in parsed["sections"].get(section, []):
        out.setdefault(k, v)
    return out


def duplicate_keys_of(parsed: dict, section: str) -> list[str]:
    seen: set[str] = set()
    dups: list[str] = []
    for k, _ in parsed["sections"].get(section, []):
        if k in seen:
            dups.append(k)
        seen.add(k)
    return dups


def run_case(
    case: dict,
    exe: Path,
    root: Path,
    game_dir: Path,
    vectors_dir: Path,
    *,
    settle_s: float = 0.7,
    grace_s: float = 6.0,
    verbose: bool = True,
) -> dict:
    name = case["name"]
    settings_path = game_dir / SETTINGS_REL
    uinav_path = game_dir / UINAV_REL
    kill_game_processes()
    # fresh profile dir
    if game_dir.exists():
        shutil.rmtree(game_dir)
    # recreate inputs if requested
    inputs: dict[str, bytes | None] = {
        "settings": case.get("settings"),
        "uinav": case.get("uinav"),
    }
    if inputs["settings"] is not None:
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_bytes(inputs["settings"])
    if inputs["uinav"] is not None:
        uinav_path.parent.mkdir(parents=True, exist_ok=True)
        uinav_path.write_bytes(inputs["uinav"])
    if name == "readonly_file":
        import stat
        os.chmod(settings_path, stat.S_IREAD)

    # snapshot pre-state
    pre: dict[str, tuple[bytes | None, int | None]] = {}
    for key, path in (("settings", settings_path), ("uinav", uinav_path)):
        if path.exists():
            st = path.stat()
            pre[key] = (path.read_bytes(), st.st_mtime_ns)
        else:
            pre[key] = (None, None)

    start_ns = time.time_ns()
    popen = subprocess.Popen(
        [str(exe)] + case["args"],
        cwd=str(root),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # Start the clock after CreateProcess returns and keep a generous grace
    # window: a 6 s window avoids classifying a slow-starting launch (e.g.
    # under concurrent VM load) as "no rewrite" before UE has touched the INI.
    t0 = time.monotonic()
    watch = (["settings"] if case.get("watch_settings", True) else []) + (
        ["uinav"] if case.get("watch_uinav") else []
    )
    updated_stable: dict[str, float] = {}
    last_sig: dict[str, tuple | None] = {k: None for k in watch}
    timed_out = False
    exited_early = False
    no_rewrite = False
    while True:
        elapsed = time.monotonic() - t0
        if popen.poll() is not None:
            exited_early = True
            # give the files a short moment to settle after exit
            if elapsed > 0.5:
                break
        for key, path in (("settings", settings_path), ("uinav", uinav_path)):
            if key not in watch:
                continue
            if path.exists():
                try:
                    st = path.stat()
                    data = path.read_bytes()
                except OSError:
                    # UE may briefly hold the config file while rewriting it.
                    continue
                changed = pre[key][0] != data or (pre[key][1] is not None and st.st_mtime_ns != pre[key][1]) \
                    or pre[key][0] is None
                sig = (len(data), sha256(data))
                if changed and sig != last_sig[key]:
                    last_sig[key] = sig
                    updated_stable[key] = time.monotonic()
        now = time.monotonic()
        if all(k in updated_stable and (now - updated_stable[k]) >= settle_s for k in watch):
            break
        if not updated_stable and elapsed >= grace_s:
            no_rewrite = True
            break
        if elapsed >= case.get("timeout", 12.0):
            timed_out = True
            break
        time.sleep(0.15)

    # kill process tree if alive
    if popen.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(popen.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        try:
            popen.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    kill_game_processes()
    elapsed = round(time.monotonic() - t0, 3)
    time.sleep(0.15)

    out: dict[str, bytes | None] = {}
    for key, path in (("settings", settings_path), ("uinav", uinav_path)):
        for _ in range(30):
            try:
                out[key] = path.read_bytes() if path.exists() else None
                break
            except OSError:
                time.sleep(0.1)
        else:
            out[key] = None

    # restore readonly
    if name == "readonly_file" and settings_path.exists():
        import stat
        os.chmod(settings_path, stat.S_IWRITE | stat.S_IREAD)

    # collect crash report dirs / other files produced
    produced = sorted(
        str(p.relative_to(game_dir)).replace("\\", "/")
        for p in game_dir.rglob("*") if p.is_file()
    ) if game_dir.exists() else []

    parsed = {}
    for key in ("settings", "uinav"):
        if out[key] is not None:
            parsed[key] = parse_ini_lines(out[key])

    rec = {
        "name": name,
        "description": case["description"],
        "expect": case.get("expect", ""),
        "args": case["args"],
        "elapsed_s": elapsed,
        "killed": popen.poll() is None or not exited_early,
        "exited_early": exited_early,
        "exit_code": popen.returncode if exited_early else None,
        "timed_out": timed_out,
        "no_rewrite_observed": no_rewrite,
        "rewritten": bool(updated_stable),
        "input": {
            k: (None if inputs[k] is None else {"bytes": len(inputs[k]), "sha256": sha256(inputs[k])})
            for k in ("settings", "uinav")
        },
        "output": {
            k: (None if out[k] is None else {"bytes": len(out[k]), "sha256": sha256(out[k])})
            for k in ("settings", "uinav")
        },
        "outputs_identical_to_input": {
            k: (inputs[k] is not None and out[k] == inputs[k]) for k in ("settings", "uinav")
        },
        "produced_files": produced,
    }
    if "settings" in parsed:
        rec["settings_bcs_values"] = values_of(parsed["settings"], BCS_SECTION[1:-1])
        rec["settings_engine_values"] = values_of(parsed["settings"], "ScalabilityGroups")
        rec["settings_other_sections"] = [s for s in parsed["settings"]["section_order"]]
        rec["settings_duplicate_keys_bcs"] = duplicate_keys_of(parsed["settings"], BCS_SECTION[1:-1])
    if "uinav" in parsed:
        rec["uinav_sections"] = parsed["uinav"]["section_order"]
        rec["uinav_values"] = values_of(parsed["uinav"], UINAV_SECTION[1:-1])

    if verbose:
        print(f"[{name}] elapsed={elapsed}s exited_early={exited_early} timed_out={timed_out} "
              f"out={rec['output']['settings'] and rec['output']['settings']['sha256'][:12]}")

    # persist vectors
    vectors_dir.mkdir(parents=True, exist_ok=True)
    for kind, data in (("in", inputs), ("out", out)):
        s = data["settings"]
        if s is not None:
            (vectors_dir / f"{name}.{kind}.GameUserSettings.ini").write_bytes(s)
        u = data["uinav"]
        save_u = u is not None and (kind == "in" or case.get("watch_uinav") or name.startswith("fresh"))
        if save_u:
            (vectors_dir / f"{name}.{kind}.UINavigation.ini").write_bytes(u)
    return rec


def cmd_list(args: argparse.Namespace) -> int:
    print("live probe cases are generated from the fresh baseline capture; run `run` first.")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    exe = Path(args.exe)
    root = Path(args.root)
    if not exe.is_file():
        raise SystemExit(f"exe not found: {exe}")
    repo_root = Path(__file__).resolve().parents[2]
    out_root = Path(args.out_dir) if args.out_dir else repo_root / "analysis" / "rev"
    vectors_dir = Path(args.vectors_dir) if args.vectors_dir else repo_root / "tests" / "rev" / "p45_agent12_live"
    capture_dir = out_root / "p45_agent12_capture"
    summary_path = out_root / "p45_agent12_live_matrix.json"
    out_root.mkdir(parents=True, exist_ok=True)
    vectors_dir.mkdir(parents=True, exist_ok=True)
    capture_dir.mkdir(parents=True, exist_ok=True)
    game_dir = local_appdata() / GAME_DIR_NAME

    # 1. fresh baseline capture
    baseline_case = {
        "name": "fresh_default_640x360",
        "description": "Fresh profile capture at 640x360",
        "expect": "writes deterministic GameUserSettings.ini + UINavigation.ini",
        "settings": None,
        "uinav": None,
        "args": DEFAULT_ARGS,
        "watch_uinav": True,
        "watch_settings": True,
        "timeout": 14.0,
    }
    base_rec = run_case(baseline_case, exe, root, game_dir, vectors_dir)
    if base_rec["output"]["settings"] is None:
        raise SystemExit("fresh baseline did not produce GameUserSettings.ini")
    baseline = (vectors_dir / "fresh_default_640x360.out.GameUserSettings.ini").read_bytes()
    uinav_path = vectors_dir / "fresh_default_640x360.out.UINavigation.ini"
    uinav_baseline = uinav_path.read_bytes() if uinav_path.exists() else b""
    # save canonical captures
    (capture_dir / "GameUserSettings.ini").write_bytes(baseline)
    if uinav_baseline:
        (capture_dir / "UINavigation.ini").write_bytes(uinav_baseline)
    base_rec["capture_sha256"] = {"GameUserSettings.ini": sha256(baseline),
                                  "UINavigation.ini": sha256(uinav_baseline) if uinav_baseline else None}
    results = [base_rec]

    # 2. build remaining cases from baseline
    all_cases = build_cases(baseline, uinav_baseline)
    only = set(args.only.split(",")) if args.only else None
    for case in all_cases:
        if case["name"] == "fresh_default_640x360":
            continue  # already ran with uinav watch
        if only and case["name"] not in only:
            continue
        results.append(run_case(case, exe, root, game_dir, vectors_dir))

    # 3. summarize changes vs baseline / input
    for rec in results:
        rec["delta_vs_baseline"] = {}
        out_sha = rec["output"]["settings"]
        if out_sha is not None:
            out_bytes = (vectors_dir / f"{rec['name']}.out.GameUserSettings.ini").read_bytes()
            out_vals = values_of(parse_ini_lines(out_bytes), BCS_SECTION[1:-1])
            base_vals = values_of(parse_ini_lines(baseline), BCS_SECTION[1:-1])
            rec["delta_vs_baseline"] = {
                k: {"baseline": base_vals.get(k), "output": out_vals.get(k)}
                for k in sorted(set(base_vals) | set(out_vals))
                if base_vals.get(k) != out_vals.get(k)
            }

    summary = {
        "task": "p45",
        "agent": 12,
        "kind": "live_original_exe_behavioral_matrix",
        "exe_name": exe.name,
        "exe_bytes": exe.stat().st_size,
        "exe_sha256": sha256(exe.read_bytes()) if not args.skip_exe_hash else None,
        "args_baseline": DEFAULT_ARGS,
        "capture": {
            "GameUserSettings.ini": {"bytes": len(baseline), "sha256": sha256(baseline)},
            "UINavigation.ini": {"bytes": len(uinav_baseline), "sha256": sha256(uinav_baseline)}
            if uinav_baseline else None,
        },
        "cases": results,
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {summary_path} ({len(results)} cases)")

    # 4. restore clean profile dir so the VM is not left dirty
    if not args.keep_profile:
        kill_game_processes()
        if game_dir.exists():
            shutil.rmtree(game_dir, ignore_errors=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="run live probe matrix")
    p_run.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    p_run.add_argument("--root", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK")
    p_run.add_argument("--out-dir", default="")
    p_run.add_argument("--vectors-dir", default="")
    p_run.add_argument("--only", default="", help="comma-separated case names (baseline always runs)")
    p_run.add_argument("--keep-profile", action="store_true")
    p_run.add_argument("--skip-exe-hash", action="store_true")
    p_run.set_defaults(func=cmd_run)
    p_list = sub.add_parser("list", help="describe cases")
    p_list.set_defaults(func=cmd_list)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
