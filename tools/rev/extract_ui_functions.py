#!/usr/bin/env python3
"""Extract native UI/UINav functions, strings and call edges for task p44.

Reads the shipping executable
(``PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe``) and
``analysis/gameplay/classes.json`` and emits the deterministic manifest
``analysis/rev/ui_functions.json``:

* native UI classes (``ui``-tagged ``BCS_*`` widgets/view-models + UI-related
  subsystems/libraries/commands and every ``/Script/UINav`` plugin class);
* each class's UClass registration VA, native-function init callback VA,
  ``FNativeFunctionLookup`` table VA and reflected UFUNCTION entries;
* per UFUNCTION: exec-thunk VA/size, resolved implementation VA/size, named
  call edges (to other reflected functions/registrations), referenced string
  literals, non-stack field offsets, vtable call sites and immediate stores;
* curated full annotated disassembly for the screen-flow/focus/navigation/
  settings/tips/comic/difficulty widgets that back ``docs/rev/ui_dossier.md``.

UFUNCTION table and reflection techniques follow the same shipping-binary
evidence used by ``tools/gameplay/extract_classes.py`` and the p41 native
function-table/vtable tools (registration thunk -> init callback -> 16-byte
``{const char* name; void* exec_thunk;}`` table); implementation is
self-contained here except for the shared PE/reflection helpers.

Usage (from the repo root)::

    python tools/rev/extract_ui_functions.py

Only derived metadata (names, addresses, mnemonics/strings) is written; no
original game bytes are copied.  Deterministic: sorted keys, indent=2,
ensure_ascii=false, LF, single trailing newline, no timestamps or absolute
host paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

from capstone import CS_ARCH_X86, CS_MODE_64, Cs
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RBP, X86_REG_RIP, X86_REG_RSP

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools/gameplay"))
from extract_classes import (  # noqa: E402
    PEImage,
    extract_metadata,
    parse_function_sizes,
    runtime_name,
    scan_reflection_registrations,
)

SCHEMA = "dgps4.rev.ui_functions/1"
TOOL = "tools/rev/extract_ui_functions.py"
TOOL_VERSION = "1.0.0"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_CLASSES = str(REPO_ROOT / "analysis/gameplay/classes.json")
DEFAULT_OUT = str(REPO_ROOT / "analysis/rev/ui_functions.json")
DEFAULT_VTABLES = r"C:\dgps4-cache\work\native_vtables.json"
DEFAULT_VTABLES_FALLBACKS = (
    r"C:\Users\RDP\AppData\Local\Temp\opencode\p41\native_vtables.json",
)

# Non-``ui``-tagged native classes that direct UI screen flow or provide UI data.
EXTRA_CLASSES = [
    "BCS_LocalizedTextSubsystem",
    "BCS_ChobiComicSkipSubsystem",
    "BCS_UserSettingsSubsystem",
    "BCS_GameUserSettings",
    "BCS_HelpDialogLibrary",
    "BCS_ButtonGuideLibrary",
    "BCS_UINavTravelCleanupSubsystem",
    "BCS_ChobiWidgetInterface",
    "BCS_ChobiCommand_ShowTipsList",
    "BCS_ChobiCommand_ShowEnding",
    "BCS_ChobiCommand_ShowOverkillBonus",
    "BCS_ChobiCommand_ShowGrowthScreen",
    "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
    "BCS_ChobiCommand_DisableGameMenu",
    "BCS_ChobiCommand_EnableGameMenu",
    "BCS_ChobiCommand_StartComic",
    "BCS_ChobiCommand_StartComicNoSkip",
    "BCS_ChobiCommand_EndComic",
    "BCS_ChobiCommand_WaitChoice",
    "BCS_ChobiCommand_WaitChoiceWithHelp",
    "BCS_ChobiCommand_AcceptDialogue",
    "BCS_ChobiCommand_ChoiceDialogue",
    "BCS_DialogueSubsystem",
    "BCS_SearchModeSubsystem",
]
VTABLE_CLASS_NAMES = (
    "BCS_MenuRootWidget",
    "BCS_SettingMenuWidget",
    "BCS_SettingConfirmDialog",
    "BCS_DifficultySelectDialog",
    "BCS_DifficultyCard",
    "BCS_ChoiceListWidget",
    "BCS_GameMenuWidget",
    "BCS_TipsListWidget",
    "BCS_TipsEntryButton",
    "BCS_ComicEventWidget",
    "BCS_EndingWidget",
    "BCS_OverkillBonusWidget",
    "BCS_GrowthScreenWidget",
    "UINavWidget",
)

# Curated full disassembly list: (class, [function names]) -> dossier evidence.
CURATED = {
    "BCS_MenuRootWidget": [
        "OpenConfirmDialog", "OpenChoiceDialog", "OpenDifficultySelect",
        "OpenCreditsDialog", "HandleChoiceDialogResult", "IsMenuInputLocked",
        "SetMenuInputLocked", "HandleInputTypeChanged",
    ],
    "BCS_SettingMenuWidget": [
        "Decide", "RequestClose", "OpenControllerConfig",
        "ResetCurrentTabToDefaults", "GetCurrentTab", "HandlePendingChanged",
        "HandleTabClicked", "GetSettingViewModel",
    ],
    "BCS_SettingConfirmDialog": ["SetMessage", "SubmitAnswer"],
    "BCS_SettingTabButton": [
        "HandleSectionHovered", "HandleSectionUnhovered", "SetTabSelected",
    ],
    "BCS_SettingVolumeRow": [
        "HandleLeftArrowClicked", "HandleRightArrowClicked", "HandleValueChanged",
    ],
    "BCS_ViewModel_Setting": [
        "Commit", "Discard", "Initialize", "OnApplySettings",
        "ResetTabToDefaults", "SetSelectedIndex", "StepSelectedIndex",
    ],
    "BCS_GameMenuWidget": ["OpenTrickList", "HandleOutAnimationFinished"],
    "BCS_GameMenuOpenButton": ["HandleOpenButtonClicked"],
    "BCS_GameMenuSoulButton": [
        "HandleSoulHovered", "HandleSoulUnhovered", "GetSoul", "SetSoul",
    ],
    "BCS_DifficultySelectDialog": ["GetSelectedDifficulty", "SelectDifficulty"],
    "BCS_DifficultyCard": ["SetCardSelected", "IsCardSelected"],
    "BCS_TipsListWidget": ["OnReadClosed"],
    "BCS_TipsEntryButton": ["GetTipID", "IsAcquired", "IsNew", "SetEntry", "SetNew"],
    "BCS_LocalizedTextSubsystem": ["GetLocalizedText"],
    "BCS_UserSettingsSubsystem": [
        "AddGameMenuBlock", "CanOpenGameMenu", "DeleteSavedLanguage",
        "GetCurrentLanguageIndex", "GetDefaultCulture", "NeedsFirstLanguageSelect",
        "OpenGameMenu", "OpenSettingMenu", "RunGameMenuScript",
        "RunSettingMenuScript", "SaveCurrentLanguageIfNotSaved",
        "SetLanguageByIndex",
    ],
    "BCS_GrowthScreenWidget": [
        "GetRetryOpenLevelOptions", "ResolveRetryButtonText",
        "SetupChallengeGameOver", "IsLevelUpOnly", "NotifyGrowthFinished",
    ],
    "BCS_ChobiComicSkipSubsystem": [
        "CanSkip", "RequestSkip", "NotifyComicEnded", "NotifyComicStarted",
        "IsSkipping",
    ],
    "BCS_SkipButton": [
        "RequestSkip", "SetSkipAvailable", "ResetSkip", "HandleButtonClicked",
        "IsSkipAvailable", "IsSkipPressed",
    ],
    "BCS_ChobiCommand_ShowTipsList": ["HandleCloseRequested"],
    "UINavWidget": [
        "ConfigureUINavPC", "GetInitialFocusComponent", "GetMostOuterUINavWidget",
        "GetScrollBoxToFocus", "GoToBuiltWidget", "GoToNextSection",
        "GoToPreviousSection", "GoToPromptWidget", "GoToSection", "GoToWidget",
        "IsRebindingInput", "IsSelectorValid", "IsSelectorVisible",
        "OnChangedSection", "OnChildReturn", "OnGainedNavigation", "OnInputChanged",
        "OnLostNavigation", "OnNavigate", "OnReturn", "OnSelect", "OnNext",
        "OnPrevious", "OnStartSelect", "OnStopSelect", "PreSetup", "ReturnToParent",
        "SetSelectorScale", "SetSelectorVisible", "UpdateSelectorLocation",
    ],
    "UINavPCComponent": [
        "NavigateInDirection", "InputKey", "SimulateReturn", "SimulateSelect",
        "SimulateStartReturn", "SimulateStopReturn", "IsUsingGamepad",
        "IsUsingKeyboard", "IsUsingMouse", "GetCurrentInputType", "GetInputMode",
        "SetActiveWidget", "GetActiveWidget", "SetAllowDirectionalInput",
        "SetAllowReturnInput", "SetAllowSelectInput", "AllowsDirectionalInput",
        "AllowsReturnInput", "AllowsSelectInput", "GetActiveSubWidget",
        "IsWidgetActive", "IsWidgetChild", "GoToWidget", "GoToPromptWidget",
        "GoToBuiltWidget", "NotifyNavigatedTo", "RefreshNavigationKeys",
        "IsWaitingForInputCooldown", "IsMovingThumbstick", "HidingMouseCursor",
    ],
    "UINavComponent": [
        "CanBeNavigated", "IsBeingNavigated", "OnNavigatedTo", "OnNavigatedFrom",
        "OnButtonClicked", "OnButtonHovered", "OnButtonPressed", "OnButtonReleased",
        "OnButtonUnhovered", "SwitchButtonStyle", "SwitchTextColorTo",
        "SwitchTextColorToDefault", "SwitchTextColorToNavigated", "SetText",
    ],
    "UINavHorizontalComponent": [
        "GetMaxOptionIndex", "NavigateLeft", "NavigateRight", "OnNavigateLeft",
        "OnNavigateRight", "OnUpdated", "SetOptionIndex", "Update",
    ],
    "UINavPromptWidget": [
        "ExecuteCallback", "IsAcceptComponent", "ProcessPromptWidgetSelected",
        "SetCallback",
    ],
    "BCS_ChoiceListWidget": ["GetChoiceCount", "HandleHelpClosed", "SetChoices"],
    "BCS_DifficultyCard": ["IsCardSelected", "SetCardSelected"],
    "BCS_CreditsDialog": [
        "HandleBackClicked", "HandleUpClicked", "HandleDownClicked",
        "HandleSliderChanged",
    ],
    "BCS_GameMenuOpenButton": ["HandleOpenButtonClicked", "OpenGameMenu"],
    "BCS_GameMenuSoulButton": [
        "HandleSoulHovered", "HandleSoulUnhovered", "GetSoul", "SetSoul",
    ],
}

MAX_IMPL_BYTES = 1700
MAX_IMPL_INSNS = 420
MAX_CURATED_BYTES = 2800
MAX_CURATED_INSNS = 560
MIN_STRING_LENGTH = 4
MAX_STRINGS = 20
MAX_NAMED_CALLS = 40
MAX_FIELD_OFFSETS = 16
MAX_VTABLE_CALLS = 10
MAX_IMM_STORES = 12
MAX_DIRECT_CALLS_RECORDED = 30


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def rel32_target(insn_va: int, insn_len: int, disp: int) -> int:
    return insn_va + insn_len + disp


# --------------------------------------------------------------------------
# Modified reflection helper layout: we need the raw table decode for classes
# from both /Script/Bacchus and /Script/UINav.
# --------------------------------------------------------------------------
def extract_init_callback(pe: PEImage, reg_va: int, func_sizes: dict[int, int]):
    """Return (status, init_va, helper_va) for a UClass registration thunk.

    The helper call is only accepted when its rel32 target is a real
    RUNTIME_FUNCTION begin in ``func_sizes`` (avoids matching 0xE8 bytes that
    occur inside instruction immediates).
    """
    off = pe.va_to_offset(reg_va)
    if off is None:
        return "unreadable_registration", None, None
    code = pe.data[off : off + 512]
    pos = code.find(b"\x4c\x8d\x0d")  # lea r9,[rip+disp32]
    call_at = None
    helper = None
    limit = min(len(code) - 5, 0x160)
    for k in range(0, limit):
        if code[k] == 0xE8:
            target = rel32_target(reg_va + k, 5, struct.unpack_from("<i", code, k + 1)[0])
            if target in func_sizes:
                call_at = k
                helper = target
                break
    if pos < 0 or (call_at is not None and pos > call_at):
        return "no_init_callback", None, helper
    init_va = rel32_target(reg_va + pos, 7, struct.unpack_from("<i", code, pos + 3)[0])
    if pe.va_to_offset(init_va) is None:
        return "init_callback_outside_text", None, helper
    return "ok", init_va, helper


def extract_table(pe: PEImage, init_va: int):
    """Decode ``mov dword [rsp+0x28],count ; lea rcx,[rip+disp]`` in init code."""
    off = pe.va_to_offset(init_va)
    if off is None:
        return "unreadable_init", None, None
    code = pe.data[off : off + 768]
    pat = b"\xc7\x44\x24\x28"
    pos = code.find(pat)
    if pos < 0:
        return "no_function_binder_call", None, None
    count = struct.unpack_from("<I", code, pos + 4)[0]
    lea_pos = code.find(b"\x48\x8d\x0d", pos + 8, min(len(code), pos + 8 + 0x40))
    if lea_pos < 0:
        return "no_table_lea", None, count
    table_va = rel32_target(init_va + lea_pos, 7, struct.unpack_from("<i", code, lea_pos + 3)[0])
    if pe.va_to_offset(table_va) is None:
        return "table_outside_rdata", None, count
    return "ok", table_va, count


def decode_table(pe: PEImage, table_va: int, count: int, sizes: dict[int, int]):
    entries = []
    errors = []
    for k in range(count):
        off = pe.va_to_offset(table_va + k * 16)
        if off is None:
            errors.append(f"entry {k}: unreadable")
            break
        raw = pe.data[off : off + 16]
        if len(raw) != 16:
            errors.append(f"entry {k}: unreadable")
            break
        name_va, func_va = struct.unpack("<QQ", raw)
        name_off = pe.va_to_offset(name_va)
        name = None
        if name_off is not None:
            end = pe.data.find(b"\0", name_off, name_off + 128)
            if end > name_off:
                try:
                    name = pe.data[name_off:end].decode("ascii")
                except UnicodeDecodeError:
                    name = None
        if not name or not name.replace("_", "a").isalnum() or len(name) > 127 or not name[0].isalpha():
            errors.append(f"entry {k}: bad name at {name_va:#x} ({name!r})")
            break
        if pe.va_to_offset(func_va) is None:
            errors.append(f"entry {k}: func {func_va:#x} outside .text")
            break
        entries.append(
            {
                "name": name,
                "exec_thunk_va": func_va,
                "exec_thunk_size": sizes.get(func_va, 0),
            }
        )
    return entries, errors


# --------------------------------------------------------------------------
# Instruction annotation helpers
# --------------------------------------------------------------------------
class Annotator:
    def __init__(self, pe: PEImage, name_map: dict[int, str]):
        self.pe = pe
        self.data = pe.data
        self.name_map = name_map
        self.rdata = pe.sections[".rdata"]
        self.data_sec = pe.sections[".data"]
        ib = pe.image_base
        self.str_ranges = [
            (ib + self.rdata["va"], ib + self.rdata["va"] + self.rdata["raw_size"]),
            (ib + self.data_sec["va"], ib + self.data_sec["va"] + self.data_sec["raw_size"]),
        ]
        self._str_cache: dict[int, tuple[str | None, str | None]] = {}

    def read_string(self, va: int):
        """Return (encoding, text) if va begins a plausible ASCII/UTF-16 string."""
        if va in self._str_cache:
            return self._str_cache[va]
        result = (None, None)
        if not any(lo <= va < hi for lo, hi in self.str_ranges):
            self._str_cache[va] = result
            return result
        off = self.pe.va_to_offset(va)
        if off is None:
            self._str_cache[va] = result
            return result
        # ASCII / UTF-8 C string.
        chunk = self.data[off : off + 200]
        end = chunk.find(b"\0")
        if end > 0:
            raw = chunk[:end]
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = None
            if text and len(text) >= MIN_STRING_LENGTH and all(ch in "\t\n\r" or ord(ch) >= 0x20 for ch in text):
                if sum(1 for ch in text if 0x20 <= ord(ch) < 0x7F) >= max(1, int(len(text) * 0.7)):
                    result = ("ascii", text)
                    self._str_cache[va] = result
                    return result
        # UTF-16LE C string.
        wide = self.pe.read_utf16z_va(va, 160)
        if wide and len(wide) >= MIN_STRING_LENGTH:
            if all(ch in "\t\n\r" or ord(ch) >= 0x20 for ch in wide) and any(0x20 <= ord(ch) < 0x7F for ch in wide[:4]):
                result = ("utf16", wide)
        self._str_cache[va] = result
        return result

    def annotate(self, insn):
        notes = []
        for op in insn.operands:
            if op.type == X86_OP_IMM:
                target = op.imm & 0xFFFFFFFFFFFFFFFF
                if target in self.name_map:
                    notes.append(f"-> {self.name_map[target]}")
            elif op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                target = insn.address + insn.size + op.mem.disp
                enc, text = self.read_string(target)
                if text is not None:
                    safe = text.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
                    if len(safe) > 120:
                        safe = safe[:117] + "..."
                    tag = "ascii" if enc == "ascii" else "u16"
                    notes.append(f'[{tag} @{target:x}="{safe}"]')
                elif target in self.name_map:
                    notes.append(f"-> {self.name_map[target]}")
                elif 0x140000000 <= target < 0x150000000:
                    notes.append(f"[ptr @{target:x}]")
        return "; ".join(notes)


def disassemble(md: Cs, code: bytes, va: int, limit: int, max_insns: int, stop_at_padding: bool = False):
    """Linear Capstone disassembly, optionally stopping at int3 padding."""
    out = []
    if not code:
        return out
    for insn in md.disasm(code[:limit], va):
        if stop_at_padding and out and insn.mnemonic == "int3":
            break
        out.append(insn)
        if len(out) >= max_insns:
            break
    return out


def function_extent(va: int, sizes: dict[int, int], sorted_starts: list[int], default: int = 256) -> int:
    size = sizes.get(va, 0)
    if size:
        return size
    # .pdata may split one logical function into chunks; fall back to the next
    # RUNTIME_FUNCTION begin so we never run into the next function.
    import bisect

    i = bisect.bisect_right(sorted_starts, va)
    if i < len(sorted_starts):
        nxt = sorted_starts[i] - va
        if 0 < nxt < 0x2000:
            return nxt
    return default


def _follow_jmp_stubs(md: Cs, data: bytes, pe: PEImage, cur: int, exec_va: int):
    seen = {exec_va}
    for _ in range(6):
        if cur in seen:
            break
        seen.add(cur)
        off2 = pe.va_to_offset(cur)
        if off2 is None:
            break
        ins2 = disassemble(md, data[off2 : off2 + 32], cur, 32, 6, stop_at_padding=True)
        if ins2 and ins2[0].mnemonic == "jmp" and ins2[0].operands and ins2[0].operands[0].type == X86_OP_IMM:
            nxt = ins2[0].operands[0].imm & 0xFFFFFFFFFFFFFFFF
            if nxt >= 0x142000000 and pe.va_to_offset(nxt) is not None and nxt != cur:
                cur = nxt
                continue
        break
    return cur


def resolve_impl(md: Cs, data: bytes, pe: PEImage, exec_va: int, exec_size: int):
    """Resolve the C++ implementation invoked by a UFUNCTION exec thunk.

    UE 5.8 uses two UHT thunk shapes:

    * small thunks finish with ``jmp <impl>`` after copying object/return
      pointer registers (tail jump), or
    * argument-marshalling thunks read parameters from the FFrame, then issue
      a direct ``call <impl>`` before copying the result into the return
      storage and returning.  The ``__security_check_cookie`` call at the end
      of such thunks is recognised by its preceding ``xor rcx, rsp`` and
      excluded.

    Returns ``(impl_va, kind)`` with kind ``"tail_jmp"``, ``"thunk_call"`` or
    ``(None, None)`` when the thunk itself is the full implementation (tiny
    inline getters/setters) or no target can be resolved.  Chained ``jmp``
    stubs are followed up to 6 hops.  Only direct targets at VA >=
    0x142000000 outside the thunk's own range and inside readable code count.
    """
    off = pe.va_to_offset(exec_va)
    if off is None:
        return None, None
    limit = min(max(exec_size, 0) + 256, 1024)
    insns = disassemble(md, data[off : off + limit], exec_va, limit, 260, stop_at_padding=True)
    lo, hi = exec_va, exec_va + max(exec_size, 16)

    jmp_targets = []
    for insn in insns:
        if insn.mnemonic == "jmp" and insn.operands and insn.operands[0].type == X86_OP_IMM:
            t = insn.operands[0].imm & 0xFFFFFFFFFFFFFFFF
            if not (lo <= t < hi) and t >= 0x142000000 and pe.va_to_offset(t) is not None:
                jmp_targets.append(t)
    if jmp_targets:
        return _follow_jmp_stubs(md, data, pe, jmp_targets[-1], exec_va), "tail_jmp"

    prev = None
    for insn in insns:
        if insn.mnemonic == "call" and insn.operands and insn.operands[0].type == X86_OP_IMM:
            t = insn.operands[0].imm & 0xFFFFFFFFFFFFFFFF
            is_cookie = (
                prev is not None
                and prev.mnemonic == "xor"
                and prev.op_str.replace(" ", "") == "rcx,rsp"
            )
            if (
                not is_cookie
                and not (lo <= t < hi)
                and t >= 0x142000000
                and pe.va_to_offset(t) is not None
            ):
                return _follow_jmp_stubs(md, data, pe, t, exec_va), "thunk_call"
        prev = insn
    return None, None


def analyze_body(
    md: Cs,
    annotator: Annotator,
    pe: PEImage,
    va: int,
    limit_bytes: int = MAX_IMPL_BYTES,
    max_insns: int = MAX_IMPL_INSNS,
    curated: bool = False,
):
    off = pe.va_to_offset(va)
    if off is None:
        return {"error": "unreadable_va"}
    code = pe.data[off : off + limit_bytes]
    insns = disassemble(md, code, va, len(code), max_insns, stop_at_padding=True)
    span = (insns[-1].address + insns[-1].size - va) if insns else 0
    last_mn = insns[-1].mnemonic if insns else None
    truncated = len(insns) >= max_insns or (bool(insns) and span >= limit_bytes and last_mn not in ("ret", "jmp"))
    strings: list[str] = []
    string_enc: dict[str, str] = {}
    named_calls: list[str] = []
    direct_calls: list[str] = []
    field_offsets: list[str] = []
    vtable_calls: list[str] = []
    imm_stores: list[dict] = []
    text_lines: list[str] = []

    for insn in insns:
        mnemonic = insn.mnemonic
        notes = annotator.annotate(insn)
        if curated:
            line = f"{insn.address:#x}: {mnemonic:<8} {insn.op_str}"
            if notes:
                line += f"  ; {notes}"
            text_lines.append(line)
        # Direct calls.
        if mnemonic == "call" and insn.operands:
            op0 = insn.operands[0]
            if op0.type == X86_OP_IMM:
                target = op0.imm & 0xFFFFFFFFFFFFFFFF
                if target in annotator.name_map:
                    label = annotator.name_map[target]
                    if label not in named_calls and len(named_calls) < MAX_NAMED_CALLS:
                        named_calls.append(label)
                elif len(direct_calls) < MAX_DIRECT_CALLS_RECORDED:
                    h = hex(target)
                    if h not in direct_calls:
                        direct_calls.append(h)
            elif op0.type == X86_OP_MEM:
                disp = op0.mem.disp
                if disp and len(vtable_calls) < MAX_VTABLE_CALLS:
                    entry = f"[{insn.reg_name(op0.mem.base)}+0x{disp & 0xFFFFFFFFFFFFFFFF:x}]"
                    if entry not in vtable_calls:
                        vtable_calls.append(entry)
        # RIP-relative strings.
        for op in insn.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                target = insn.address + insn.size + op.mem.disp
                enc, text = annotator.read_string(target)
                if text is not None:
                    safe = text.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
                    if len(safe) > 140:
                        safe = safe[:137] + "..."
                    if safe not in strings and len(strings) < MAX_STRINGS:
                        strings.append(safe)
                        string_enc[safe] = enc
        # Non-stack memory operands -> field offsets; immediate stores.
        for op in insn.operands:
            if op.type != X86_OP_MEM:
                continue
            base = op.mem.base
            if base in (0, X86_REG_RIP) or base in (X86_REG_RSP, X86_REG_RBP):
                continue
            disp = op.mem.disp
            if disp and 0 < disp <= 0x2000:
                entry = f"+0x{disp:x}"
                if entry not in field_offsets and len(field_offsets) < MAX_FIELD_OFFSETS:
                    field_offsets.append(entry)
                if mnemonic.startswith("mov") and insn.operands[0].type == X86_OP_MEM:
                    src = insn.operands[1]
                    if src.type == X86_OP_IMM:
                        size_bytes = op.size or 0
                        store = {
                            "offset": entry,
                            "size": size_bytes,
                            "value": src.imm & ((1 << (size_bytes * 8)) - 1) if size_bytes else src.imm,
                        }
                        if store not in imm_stores and len(imm_stores) < MAX_IMM_STORES:
                            imm_stores.append(store)

    out = {
        "instruction_count": len(insns),
        "span_bytes": span,
        "truncated": bool(truncated),
        "named_calls": named_calls,
        "direct_call_targets": direct_calls,
        "strings": strings,
        "string_encodings": {s: string_enc[s] for s in strings},
        "field_offsets": field_offsets,
        "vtable_calls": vtable_calls,
        "immediate_stores": imm_stores,
    }
    if curated:
        out["instructions"] = text_lines
    return out


def load_vtables(path_args):
    candidates = [Path(p) for p in path_args if p]
    candidates += [Path(p) for p in DEFAULT_VTABLES_FALLBACKS]
    for p in candidates:
        if p.exists():
            raw = p.read_bytes()
            try:
                doc = json.loads(raw.decode("utf-8"))
            except Exception:
                continue
            classes = doc.get("classes")
            if not isinstance(classes, dict):
                continue
            summary = {}
            for n in VTABLE_CLASS_NAMES:
                e = classes.get(n)
                if not isinstance(e, dict):
                    continue
                summary[n] = {
                    "vtable_va": e.get("vtable_va"),
                    "constructor_va": e.get("constructor_va"),
                    "constructor_wrapper_va": e.get("constructor_wrapper_va"),
                    "constructor_shape": e.get("constructor_shape"),
                    "vtable_store_va": e.get("vtable_store_va"),
                    "vtable_slots": e.get("vtable_slots"),
                    "slots_with_code_size": sum(
                        1 for s in (e.get("entries") or []) if (s.get("size") or 0) > 0
                    ),
                    "overridden_slots_vs_parent": e.get("overridden_slots_vs_parent"),
                    "added_slots_vs_parent": e.get("added_slots_vs_parent"),
                    "registration_func_va": e.get("registration_func_va"),
                    "parent": e.get("parent"),
                    "module": e.get("module"),
                    "kind": e.get("kind"),
                }
            return (
                {
                    "present": True,
                    "path": "$DGPS4_CACHE/work/native_vtables.json",
                    "source_note": "Optional cross-reference to the p41 native_vtables.json artifact (same schema dgps4.rev.native_vtables/1).",
                    "size": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "classes": summary,
                }
            )
    return {"present": False, "classes": {}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--classes", default=DEFAULT_CLASSES)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--vtables", action="append", default=[DEFAULT_VTABLES])
    args = ap.parse_args()

    exe_path = Path(args.exe)
    data = exe_path.read_bytes()
    pe = PEImage(data)
    func_sizes, pdata_entries = parse_function_sizes(pe)
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    classes_doc = json.loads(Path(args.classes).read_text(encoding="utf-8"))
    native_entries = {e["name"]: e for e in classes_doc["native_classes"]["classes"]}
    native_entries.update({e["name"]: e for e in classes_doc["chobiscript_classes"]["classes"]})

    records = scan_reflection_registrations(pe)
    meta = extract_metadata(pe, records, func_sizes)
    runtime_names = {n: runtime_name(n) for n in records}

    selected: dict[str, dict] = {}
    for name, entry in native_entries.items():
        tags = entry.get("tags") or []
        if "ui" in tags or name in EXTRA_CLASSES:
            selected[name] = {
                "source": "analysis/gameplay/classes.json",
                "record_name": entry.get("record_name"),
                "module": entry.get("module"),
                "parent": entry.get("parent"),
                "parent_origin": entry.get("parent_origin"),
                "inheritance_chain": entry.get("inheritance_chain") or [],
                "category": entry.get("category"),
                "tags": tags,
                "related_blueprints": entry.get("related_blueprints") or [],
                "related_data_assets": entry.get("related_data_assets") or [],
                "registration_func_va": int(entry["reflection"]["registration_func_va"], 16)
                if entry.get("reflection", {}).get("registration_func_va")
                else None,
            }
    # /Script/UINavigation plugin classes are not in classes.json; discover via reflection.
    for rec_name, rec in records.items():
        m = meta[rec_name]
        if m.get("module") != "/Script/UINavigation":
            continue
        if not rec_name.startswith("U"):
            continue
        rt = runtime_names[rec_name]
        if rt in selected:
            continue
        thunk_refs = [
            {"record_name": t["record_name"], "runtime_name": t["runtime_name"], "thunk_va": t["thunk_va"]}
            for t in m.get("thunks", [])
        ]
        parent_guess = None
        for t in thunk_refs:
            if t["runtime_name"] != rt:
                parent_guess = t["runtime_name"]
        selected[rt] = {
            "source": "reflection_scan:/Script/UINavigation",
            "record_name": rec_name,
            "module": "/Script/UINavigation",
            "parent": parent_guess,
            "parent_origin": "uinav_or_engine",
            "parent_source": "last non-self registration thunk reference (UClass superclass thunk)",
            "inheritance_chain": [],
            "category": "ui_navigation_plugin",
            "tags": ["ui", "ui_navigation", "uinav"],
            "related_blueprints": [],
            "related_data_assets": [],
            "registration_func_va": rec["func_va"],
            "registration_thunk_refs": thunk_refs,
        }

    # Build per-class function tables.
    tables: dict[str, dict] = {}
    problems: list[dict] = []
    no_table: list[dict] = []
    helper_targets: Counter = Counter()
    name_map: dict[int, str] = {}
    class_vas: dict[str, dict] = {}

    for name in sorted(selected):
        info = selected[name]
        reg_va = info.get("registration_func_va")
        if not reg_va:
            no_table.append({"name": name, "reason": "no_registration_va"})
            continue
        name_map[reg_va] = f"{name}::__Register"
        st, init_va, helper = extract_init_callback(pe, reg_va, func_sizes)
        if helper is not None:
            helper_targets[hex(helper)] += 1
        if st != "ok":
            no_table.append({"name": name, "reason": st, "registration_func_va": hex(reg_va)})
            class_vas[name] = {"registration_func_va": hex(reg_va)}
            continue
        name_map[init_va] = f"{name}::__Init"
        st2, table_va, count = extract_table(pe, init_va)
        if st2 != "ok" or not count:
            reason = st2 if st2 != "ok" else "zero_count"
            no_table.append(
                {
                    "name": name,
                    "reason": reason,
                    "registration_func_va": hex(reg_va),
                    "init_func_va": hex(init_va),
                }
            )
            class_vas[name] = {"registration_func_va": hex(reg_va), "init_func_va": hex(init_va)}
            continue
        funcs, errs = decode_table(pe, table_va, count, func_sizes)
        if errs:
            problems.append({"name": name, "table_va": hex(table_va), "errors": errs})
            continue
        tables[name] = {
            "registration_func_va": reg_va,
            "init_func_va": init_va,
            "table_va": table_va,
            "functions": funcs,
        }
        for fn in funcs:
            if fn["exec_thunk_va"] not in name_map:
                name_map[fn["exec_thunk_va"]] = f"{name}::{fn['name']}"
        class_vas[name] = {
            "registration_func_va": hex(reg_va),
            "init_func_va": hex(init_va),
            "table_va": hex(table_va),
            "table_count": count,
        }

    # Note: shared exec thunks (rare) keep the first symbol; collisions recorded.
    names_by_va: dict[int, list[str]] = defaultdict(list)
    for name, t in tables.items():
        for fn in t["functions"]:
            names_by_va[fn["exec_thunk_va"]].append(f"{name}::{fn['name']}")
    for va, fns in names_by_va.items():
        if len(fns) > 1:
            name_map[va] = fns[0] + f" (+{len(fns)-1} shared)"

    sorted_starts = sorted(func_sizes)

    # Pass 1: resolve exec thunk -> impl tail-jump targets, then register the
    # impl VAs in the symbol map so call annotations inside bodies are named.
    resolved_targets: dict[tuple[str, str, int], tuple[int, int | None, str | None]] = {}
    impl_names: dict[int, list[str]] = defaultdict(list)
    for name in sorted(tables):
        for fn in tables[name]["functions"]:
            exec_va = fn["exec_thunk_va"]
            exec_size = fn["exec_thunk_size"] or function_extent(exec_va, func_sizes, sorted_starts, 96)
            impl_va, impl_kind = resolve_impl(md, data, pe, exec_va, exec_size)
            resolved_targets[(name, fn["name"], exec_va)] = (exec_size, impl_va, impl_kind)
            if impl_va is not None:
                impl_names[impl_va].append(f"{name}::{fn['name']}")
    for va, fns in impl_names.items():
        if va not in name_map:
            name_map[va] = fns[0] + (f" (+{len(fns) - 1} shared)" if len(fns) > 1 else "")

    annotator = Annotator(pe, name_map)

    classes_out: dict[str, dict] = {}
    impl_cache: dict[tuple[int, bool], dict] = {}
    total_functions = 0
    resolved_impls = 0
    unresolved = 0
    curated_count = 0
    function_vas = set()

    for name in sorted(selected):
        info = selected[name]
        t = tables.get(name)
        fn_out = []
        if t:
            for fn in sorted(t["functions"], key=lambda f: (f["name"], f["exec_thunk_va"])):
                exec_va = fn["exec_thunk_va"]
                exec_size, impl_va, impl_kind = resolved_targets[(name, fn["name"], exec_va)]
                body_va = impl_va if impl_va is not None else exec_va
                is_curated = fn["name"] in CURATED.get(name, [])
                if is_curated:
                    curated_count += 1
                cache_key = (body_va, is_curated)
                if cache_key not in impl_cache:
                    impl_cache[cache_key] = analyze_body(
                        md,
                        annotator,
                        pe,
                        body_va,
                        limit_bytes=MAX_CURATED_BYTES if is_curated else MAX_IMPL_BYTES,
                        max_insns=MAX_CURATED_INSNS if is_curated else MAX_IMPL_INSNS,
                        curated=is_curated,
                    )
                summary = impl_cache[cache_key]
                rec = {
                    "name": fn["name"],
                    "exec_thunk_va": f"0x{exec_va:x}",
                    "exec_thunk_pdata_size": func_sizes.get(exec_va),
                    "impl_va": f"0x{impl_va:x}" if impl_va is not None else None,
                    "impl_resolved": impl_va is not None,
                    "impl_resolution": impl_kind,
                    "analyzed_va": f"0x{body_va:x}",
                    "analyzed_via": "resolved_impl" if impl_va is not None else "exec_thunk_body",
                    "analyzed_size": summary.get("span_bytes", 0),
                    "curated_disassembly": is_curated,
                    "summary": summary,
                }
                fn_out.append(rec)
                total_functions += 1
                function_vas.add(exec_va)
                if impl_va is not None:
                    resolved_impls += 1
                    function_vas.add(impl_va)
                else:
                    unresolved += 1
        classes_out[name] = {
            "source": info["source"],
            "record_name": info["record_name"],
            "module": info["module"],
            "parent": info["parent"],
            "parent_origin": info["parent_origin"],
            "parent_source": info.get("parent_source", "classes.json"),
            "inheritance_chain": info["inheritance_chain"],
            "category": info["category"],
            "tags": info["tags"],
            "related_blueprints": info["related_blueprints"],
            "related_data_assets": info["related_data_assets"],
            "native_class": class_vas.get(name, {}),
            "function_count": len(fn_out),
            "functions": fn_out,
        }
        if info.get("registration_thunk_refs") is not None:
            classes_out[name]["registration_thunk_refs"] = info["registration_thunk_refs"]

    vtables = load_vtables(args.vtables)
    vtable_classes = set((vtables.get("classes") or {}).keys())
    for name in sorted(vtable_classes):
        if name in classes_out:
            classes_out[name]["vtable_summary"] = vtables["classes"][name]

    class_file_entries = []
    for name in sorted(selected):
        s = selected[name]
        c = classes_out[name]
        class_file_entries.append(
            {
                "name": name,
                "module": s["module"],
                "parent": s["parent"],
                "category": s["category"],
                "function_count": c["function_count"],
                "has_function_table": name in tables,
                "related_blueprints": s["related_blueprints"],
                "has_vtable_summary": name in vtable_classes,
            }
        )

    out = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "inputs": {
            "shipping_exe": {
                "size": len(data),
                "sha256": sha256_file(exe_path),
                "image_base": hex(pe.image_base),
            },
            "classes_json": {
                "path": "analysis/gameplay/classes.json",
                "size": Path(args.classes).stat().st_size,
                "sha256": sha256_file(Path(args.classes)),
                "schema": classes_doc.get("schema"),
            },
            "vtables_cross_reference": {
                "present": vtables.get("present", False),
                "path": vtables.get("path"),
                "size": vtables.get("size"),
                "sha256": vtables.get("sha256"),
                "note": vtables.get("source_note"),
            },
        },
        "evidence_method": {
            "class_selection": (
                "All native classes in analysis/gameplay/classes.json tagged 'ui' "
                "(58 ui_widget + ui_support + view_model classes), plus UI-driving "
                "subsystems/libraries/Chobi commands listed in EXTRA_CLASSES, plus "
                "every reflected /Script/UINavigation plugin class starting with U."
            ),
            "function_table": (
                "UClass registration thunk (classes.json reflection.registration_func_va "
                "or reflection scan for UINav) -> lea r9,[rip+disp] init callback -> "
                "mov dword [rsp+0x28],count ; lea rcx,[rip+disp] FNativeFunctionLookup "
                "table of 16-byte {const char* Name; void* exec_thunk;} entries."
            ),
            "impl_resolution": (
                "Disassemble the exec thunk up to its first int3 padding. "
                "(1) If the thunk has a direct tail jmp outside its own .pdata range "
                "to a target at VA >= 0x142000000, that target is the implementation "
                "(impl_resolution=tail_jmp). "
                "(2) Otherwise, if the thunk reads arguments from the FFrame and "
                "issues a direct call to a target at VA >= 0x142000000 outside its "
                "own range, that call target is the implementation "
                "(impl_resolution=thunk_call); the __security_check_cookie call "
                "(preceded by xor rcx, rsp) is excluded. "
                "(3) Thunks with neither pattern are tiny inline getters/setters and "
                "are analyzed as the UFUNCTION body (analyzed_via=exec_thunk_body). "
                "Chained jmp stubs are followed up to 6 hops."
            ),
            "body_analysis": (
                "Capstone x86-64 linear disassembly from the analyzed entry to the "
                "first int3 padding byte, capped at 1700 bytes / 420 instructions for "
                "summaries and 2800 bytes / 560 instructions for curated functions. "
                "UE splits logical functions into multiple .pdata RUNTIME_FUNCTION "
                "fragments, so .pdata sizes are recorded separately "
                "(exec_thunk_pdata_size) and not used as the disassembly stop bound. "
                "RIP-relative operands decoded as ASCII/UTF-16LE string literals "
                "(minimum 4 chars); direct calls resolved through known "
                "registration/init/exec-thunk/impl VAs; non-stack memory displacements "
                "recorded as field offsets; indirect calls recorded as vtable call "
                "sites; immediate memory stores recorded."
            ),
            "vtable_cross_reference": (
                "Optional p41 native_vtables.json summary (dgps4.rev.native_vtables/1, "
                "sha256-cross-referenced in inputs) for selected native-rooted root "
                "widgets; not required for function extraction."
            ),
        },
        "counts": {
            "reflected_records_scanned": len(records),
            "selected_classes": len(selected),
            "selected_from_classes_json": sum(1 for s in selected.values() if s["source"] == "analysis/gameplay/classes.json"),
            "selected_from_uinav_reflection": sum(1 for s in selected.values() if s["source"] == "reflection_scan:/Script/UINavigation"),
            "classes_with_function_tables": len(tables),
            "classes_without_function_tables": len(no_table),
            "functions_total": total_functions,
            "functions_with_resolved_impl": resolved_impls,
            "functions_without_resolved_impl": unresolved,
            "curated_disassemblies": curated_count,
            "distinct_code_vas_analyzed": len(function_vas),
            "pdata_runtime_functions": pdata_entries,
            "decode_problems": len(problems),
        },
        "validation": {
            "problems": problems,
            "no_table_reasons": dict(sorted(Counter(x["reason"] for x in no_table).items())),
            "registration_helper_targets": dict(sorted(helper_targets.items())),
            "classes_without_tables": sorted(no_table, key=lambda x: (x["name"], x["reason"])),
            "table_classes_with_no_functions": [],
        },
        "class_index": class_file_entries,
        "classes": classes_out,
        "vtables_cross_reference": vtables,
        "conventions": {
            "json_encoding": "UTF-8, ensure_ascii=false, indent=2, sorted keys, LF newlines, single trailing newline; no timestamps or absolute host paths",
            "addresses": "Absolute virtual addresses (image base 0x140000000), lowercase hex strings.",
            "calls": "named_calls are resolved to Class::Function / Class::__Register / Class::__Init; direct_call_targets are unlabelled direct call VAs.",
            "field_offsets": "Positive non-stack memory displacements <= 0x2000 observed in instructions; offsets are not field names unless corroborated in docs/rev/ui_dossier.md.",
            "string_encodings": "ascii = UTF-8 C string; utf16 = UTF-16LE C string; truncated with '...' when longer than 140 escaped chars.",
            "curated_disassembly": "Only functions selected in CURATED include the full annotated instruction list; other functions keep compact summaries.",
            "confidence": (
                "Addresses, table entries, strings and call edges are direct observations "
                "of the shipping executable. Field/vtable semantics in the dossier are "
                "labelled inferred unless directly demonstrated."
            ),
        },
        "reproduction": [
            "python tools/rev/extract_ui_functions.py --out analysis/rev/ui_functions.json",
            "Cross-check (optional, p41 tool): python tools/rev/extract_native_vtables.py --out C:/dgps4-cache/work/native_vtables.json",
        ],
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(canonical_json(out).encode("utf-8"))
    print(
        f"[ui-functions] classes={len(selected)} with_tables={len(tables)} "
        f"functions={total_functions} impl_resolved={resolved_impls} "
        f"curated={curated_count} problems={len(problems)} -> {out_path} "
        f"({out_path.stat().st_size} bytes, sha256={sha256_file(out_path)})"
    )
    print("no-table reasons:", out["validation"]["no_table_reasons"])
    print("registration helper targets:", out["validation"]["registration_helper_targets"])
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
