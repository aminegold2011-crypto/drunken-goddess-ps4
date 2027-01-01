#!/usr/bin/env python3
"""fix12a helper agent-41: independent check of IsFamOverkill player-busted gating.

This tool is a second, independent implementation (helper agent-41) of the
original-exe / model / source checks for the find reported by helper agent-16:
``IsFamOverkill 0x144df26b0`` reads the live Player status byte ``[+0x120]``
(set to 1 by the drink-apply bust path) and returns false when it is nonzero.
``CalcVictoryCoinReward 0x144ded2b0`` calls it at ``0x144ded350`` to decide
whether to add ``max(0, rule.overkill_coin_per_alcohol) * excess``.

It does NOT import or reuse ``fix12a_agent16_overkill_busted_audit.py``:
  * raw PE section parsing maps each VA to file bytes and checks the exact
    instruction encodings + relative call/jcc targets;
  * optional Capstone disassembly re-reads the same windows;
  * the recovered Python model ``p07_scoring_model.py`` is evaluated against
    the 11 ``is_fam_overkill`` bar-rule vectors and a synthetic grid derived
    from the disassembled control flow;
  * source checks confirm the port threads ``player_busted`` into the reward
    calculation at every call site reached from the session/runtime.

Usage:
  python tools/gameplay/fix12a_agent41_overkill_busted_verify.py \
      [--repo .] [--exe <shipping exe>] [--json out.json]
Exit 0 iff all checks pass.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import struct
import sys

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# (name, va, expected_bytes) - raw encodings read straight from the shipping PE.
BYTE_CHECKS = [
    ("isfamoverkill_fam_from_subsys_b8", 0x144DF26BF, "488b99b8000000"),
    ("isfamoverkill_player_from_subsys_b0", 0x144DF2724, "488b8fb0000000"),
    ("isfamoverkill_cmp_player_status_0x120", 0x144DF273C, "80ba2001000000"),
    ("isfamoverkill_je_status_zero", 0x144DF2743, "7404"),
    ("isfamoverkill_set_busted_flag", 0x144DF2745, "b201"),
    ("isfamoverkill_clear_busted_flag", 0x144DF2749, "32d2"),
    ("isfamoverkill_test_busted_flag", 0x144DF2763, "84d2"),
    ("isfamoverkill_jne_reject", 0x144DF2765, "7512"),
    ("isfamoverkill_return_true", 0x144DF2767, "b001"),
    ("isfamoverkill_return_false", 0x144DF277E, "32c0"),
    ("calcreward_call_isfamoverkill", 0x144DED350, "e85b530000"),
    ("calcreward_test_al", 0x144DED355, "84c0"),
    ("calcreward_je_skip_overkill", 0x144DED357, "7448"),
    ("drink_apply_bust_sets_player_0x120", 0x144DAA3A2, "c6862001000001"),
]

# (name, va, byte_len, expected_mnemonic, op_str fragment)
DISASM_CHECKS = [
    ("dis_isfamoverkill_cmp_0x120", 0x144DF273C, 7, "cmp", "[rdx + 0x120], 0"),
    ("dis_isfamoverkill_mov_dl1", 0x144DF2745, 2, "mov", "dl, 1"),
    ("dis_isfamoverkill_xor_dl", 0x144DF2749, 2, "xor", "dl, dl"),
    ("dis_isfamoverkill_test_dl", 0x144DF2763, 2, "test", "dl, dl"),
    ("dis_isfamoverkill_jne", 0x144DF2765, 2, "jne", "0x144df2779"),
    ("dis_isfamoverkill_return_false", 0x144DF277E, 2, "xor", "al, al"),
    ("dis_calcreward_call", 0x144DED350, 5, "call", "0x144df26b0"),
    ("dis_calcreward_test_al", 0x144DED355, 2, "test", "al, al"),
    ("dis_calcreward_je", 0x144DED357, 2, "je", "0x144ded3a1"),
    ("dis_drinkapply_mov_0x120", 0x144DAA3A2, 7, "mov", "byte ptr [rsi + 0x120], 1"),
]

# (name, va, byte_len, rel32 at offset, expected target)
REL_TARGET_CHECKS = [
    ("rel_calcreward_call_isfamoverkill", 0x144DED350, 5, 1, 0x144DF26B0),
    ("rel_calcreward_je_skip", 0x144DED357, 2, 1, 0x144DED3A1),
    ("rel_isfamoverkill_jne_reject", 0x144DF2765, 2, 1, 0x144DF2779),
]


class PeImage:
    def __init__(self, path: str):
        with open(path, "rb") as fh:
            self.data = fh.read()
        if self.data[:2] != b"MZ":
            raise ValueError("not an MZ image")
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe : pe + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = pe + 4
        machine, nsec, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", self.data, coff)
        self.machine = machine
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise ValueError("expected PE32+ optional header")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        self.sections = []
        sec = opt + opt_size
        for i in range(nsec):
            off = sec + i * 40
            name = self.data[off : off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", self.data, off + 8)
            self.sections.append((name, vaddr, max(vsize, rsize), rptr, rsize))

    def offset(self, va: int) -> int:
        rva = va - self.image_base
        if rva < 0 or rva >= self.size_of_image:
            raise ValueError(f"VA {va:#x} outside image")
        for _, vaddr, span, rptr, rsize in self.sections:
            if vaddr <= rva < vaddr + span:
                delta = rva - vaddr
                if delta >= rsize:
                    raise ValueError(f"VA {va:#x} in uninitialized tail of section")
                return rptr + delta
        raise ValueError(f"VA {va:#x} not in any section")

    def read(self, va: int, n: int) -> bytes:
        off = self.offset(va)
        return self.data[off : off + n]


def load_model(repo: str):
    path = os.path.join(repo, "tools", "gameplay", "p07_scoring_model.py")
    spec = importlib.util.spec_from_file_location("p07_scoring_model_a41", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)
    checks = []

    def add(name: str, ok: bool, detail: str):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ---- 1. exe identity + raw bytes ----
    img = None
    try:
        img = PeImage(args.exe)
        sha = hashlib.sha256(img.data).hexdigest()
        add("exe_sha256", sha == EXPECTED_SHA256, f"sha256={sha}")
        add(
            "exe_image_base",
            img.image_base == IMAGE_BASE,
            f"image_base={img.image_base:#x} size_of_image={img.size_of_image:#x}",
        )
        for name, va, hexbytes in BYTE_CHECKS:
            want = bytes.fromhex(hexbytes)
            got = img.read(va, len(want))
            add(name, got == want, f"va={va:#x} got={got.hex()} want={hexbytes}")
        for name, va, length, rel_off, target in REL_TARGET_CHECKS:
            raw = img.read(va, length)
            if length == 5 and rel_off == 1:
                disp = struct.unpack_from("<i", raw, 1)[0]
                computed = va + 5 + disp
            else:
                disp = struct.unpack_from("<b", raw, 1)[0]
                computed = va + 2 + disp
            add(
                name,
                computed == target,
                f"va={va:#x} bytes={raw.hex()} computed_target={computed:#x} want={target:#x}",
            )
    except Exception as exc:  # noqa: BLE001
        add("exe_parse", False, f"{type(exc).__name__}: {exc}")

    # ---- 2. Capstone re-disassembly (optional dependency) ----
    try:
        import capstone  # type: ignore

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        add("capstone_version", True, capstone.__version__)
        for name, va, length, mnemonic, frag in DISASM_CHECKS:
            code = img.read(va, length)
            insns = list(md.disasm(code, va))
            text = "; ".join(f"{i.mnemonic} {i.op_str}".strip() for i in insns)
            first_ok = bool(insns) and insns[0].mnemonic == mnemonic and frag in insns[0].op_str
            size_ok = len(insns) == 1 and insns[0].size == length
            add(name, first_ok and size_ok, f"{va:#x}: {text}")
    except ImportError:
        add("capstone_version", True, "capstone not installed; disasm checks skipped")

    # ---- 3. Recovered Python model vs bar-rule vectors and disassembled logic ----
    try:
        model = load_model(repo)
        with open(
            os.path.join(repo, "analysis", "gameplay", "bar_rule_vectors.json"),
            encoding="utf-8",
        ) as fh:
            vectors = json.load(fh)
        ok_cases = 0
        total_cases = 0
        failures = []
        for case in vectors["cases"]:
            if case.get("fn") != "is_fam_overkill":
                continue
            total_cases += 1
            excess, fam_present, subsys_b0, status_present, busted, rule_present, margin = case[
                "args"
            ]
            fam = {"alcohol": excess, "alcohol_max": 0} if fam_present else None
            status = (
                {"byte_0x120": 1 if busted else 0}
                if (subsys_b0 and status_present)
                else None
            )
            rule = model.Rule({0xEC: margin}) if rule_present else None
            got = model.is_fam_overkill(fam, status, rule)
            if bool(got) == bool(case["expect"]):
                ok_cases += 1
            else:
                failures.append(f"{case['id']}: got={got} expect={case['expect']}")
        add(
            "model_is_fam_overkill_vectors",
            total_cases == 11 and ok_cases == total_cases,
            f"{ok_cases}/{total_cases} match; failures={failures[:4]}",
        )

        # Synthetic grid: formula read directly from the disassembly:
        #   rbx=[subsys+0xb8]->+0x340 (fam), excess=GetExcessAlcohol(fam)
        #   rcx=[subsys+0xb0] and [rcx+0x340] (player status) must be nonzero
        #   margin = rule ? max(1, [rule+0xec]) : 10
        #   dl = ([playerStatus+0x120] != 0)
        #   return fam && rcx && status && excess >= margin && dl == 0
        grid_bad = 0
        grid_total = 0
        for excess in range(-2, 21):
            for busted in (False, True):
                for margin in (None, -5, 0, 1, 5, 10):
                    grid_total += 1
                    asm_expect = (
                        excess >= (max(1, margin) if margin is not None else 10)
                        and not busted
                    )
                    fam = {"alcohol": max(0, excess), "alcohol_max": 0}
                    status = {"byte_0x120": 1 if busted else 0}
                    rule = model.Rule({0xEC: margin}) if margin is not None else None
                    got = bool(model.is_fam_overkill(fam, status, rule))
                    if got != asm_expect:
                        grid_bad += 1
        add(
            "model_matches_disassembled_formula_grid",
            grid_bad == 0,
            f"{grid_total - grid_bad}/{grid_total} grid points match",
        )
    except Exception as exc:  # noqa: BLE001
        add("model_checks", False, f"{type(exc).__name__}: {exc}")

    # ---- 4. Source wiring checks (current port tree) ----
    def read_src(rel: str) -> str:
        with open(os.path.join(repo, rel), encoding="utf-8") as fh:
            return fh.read()

    try:
        scoring = read_src("src/gameplay/scoring.cpp")
        scoring_h = read_src("src/gameplay/scoring.h")
        session = read_src("src/gameplay/main_game_session.cpp")
        providers = read_src("src/event_runtime/src/condition_providers.cpp")
        providers_h = read_src("src/event_runtime/include/dg/event_runtime/condition_providers.hpp")
        router = read_src("src/event_runtime/src/event_router.cpp")
        router_h = read_src("src/event_runtime/include/dg/event_runtime/event_router.hpp")
        engine = read_src("src/ps4_app/runtime_engine.cpp")
        sui = read_src("src/scoring_ui/scoring_ui.cpp")
        sui_h = read_src("src/scoring_ui/scoring_ui.h")

        status_sites = [
            i
            for i, line in enumerate(scoring.splitlines())
            if 'status_obj["byte_0x120"]' in line
        ]
        all_dynamic = len(status_sites) == 2 and all(
            "player_busted ? 1.0 : 0.0"
            in "\n".join(scoring.splitlines()[i : i + 2])
            for i in status_sites
        )
        add(
            "scoring_status_byte_uses_player_busted",
            all_dynamic,
            f"status_obj sites at lines {[i + 1 for i in status_sites]}",
        )
        add(
            "scoring_header_player_busted",
            "bool player_busted = false;" in scoring_h
            and "bool player_busted = false);" in scoring_h,
            "VictoryCoinInput::player_busted and evaluate_overkill(player_busted) present",
        )

        lines = session.splitlines()

        def find_line(pred, start=0):
            for idx in range(start, len(lines)):
                if pred(lines[idx]):
                    return idx
            return -1

        cheer = find_line(lambda ln: "class CheerState" in ln)
        pb_line = find_line(
            lambda ln: "const bool player_busted = is_bust_outcome(player_app.outcome);" in ln,
            cheer,
        )
        pub_line = find_line(lambda ln: "ctx.last_player_busted = player_busted;" in ln, cheer)
        ok_line = find_line(lambda ln: "scoring::evaluate_overkill(" in ln, cheer)
        call_block = "\n".join(lines[ok_line : ok_line + 4]) if ok_line >= 0 else ""
        add(
            "session_bust_flag_ordered_before_overkill",
            cheer >= 0
            and 0 <= pb_line < ok_line
            and 0 <= pub_line < ok_line
            and "player_busted" in call_block,
            f"CheerState line={cheer + 1} player_busted={pb_line + 1} "
            f"publish={pub_line + 1} evaluate_overkill={ok_line + 1}",
        )
        add(
            "session_victory_coin_input_gets_player_busted",
            "input.player_busted = ctx.last_player_busted;" in session,
            "evaluate_session_victory_coin sets input.player_busted",
        )
        add(
            "session_story_bridge_passes_player_busted",
            "ctx.fam_alcohol_max, ctx.scoring_hooks,\n                    ctx.last_player_busted);"
            in session,
            "run_full_round_scenario apply_fam_overkill(..., ctx.last_player_busted)",
        )
        add(
            "event_runtime_apply_fam_overkill_signature",
            "bool player_busted = false);" in providers_h
            and "evaluate_overkill(fam_intoxication, fam_alcohol_max," in providers
            and "hooks, player_busted);" in providers,
            "condition_providers forwards player_busted",
        )
        add(
            "event_runtime_apply_battle_overkill_signature",
            "bool player_busted = false);" in router_h
            and "apply_fam_overkill(state_, fam_intoxication, fam_alcohol_max, hooks,"
            in router
            and "player_busted);" in router,
            "RuntimeGameplayService::apply_battle_overkill forwards player_busted",
        )
        add(
            "runtime_engine_overkill_observer_passes_flag",
            "ctx.fam_alcohol_max, ctx.scoring_hooks," in engine
            and "ctx.last_player_busted);" in engine,
            "RuntimeEngine on_overkill_evaluated forwards ctx.last_player_busted",
        )
        add(
            "scoring_ui_bind_overkill_uses_flag",
            "bool player_busted = false);" in sui_h
            and "predicate.player_status_byte_0x120 = player_busted ? 1 : 0;" in sui,
            "bind_overkill maps player_busted to byte 0x120",
        )
    except Exception as exc:  # noqa: BLE001
        add("source_checks", False, f"{type(exc).__name__}: {exc}")

    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    print(f"exe={args.exe}")
    print(f"checks={len(checks)} passed={passed} failed={len(failed)}")
    for c in checks:
        print(f"  [{'PASS' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
    print(f"VERDICT: {'PASS' if not failed else 'FAIL'}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "schema": "fix12a-agent41-overkill-busted-verify-v1",
                    "exe": args.exe,
                    "checks": checks,
                    "passed": passed,
                    "failed": len(failed),
                    "verdict": "PASS" if not failed else "FAIL",
                },
                fh,
                indent=2,
            )
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
