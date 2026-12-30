#!/usr/bin/env python3
"""Deterministic CLI verifier for the recovered BCS save/profile/settings
runtime integration (wave 5, task p19 helper slice by agent-52).

Drives the host runtime shell (dg_runtime.exe) against the p12/p73 fixture
vectors and cross-checks every on-disk artifact with the Python reference
codec (tools/gameplay/bcs_save_codec.py).  No game files are required: the
fixtures under src/save/tests/fixtures and tests/gameplay/save_vectors are
synthetic but format-identical GVAS/INI vectors derived from the shipping
build.

Scenarios covered:
  * clean_boot                     fresh save root: writes reference-exact
                                   SystemData.sav v3 + GameUserSettings.ini,
                                   never invents a GameData.sav profile
  * valid_profile_forward_props    valid GameData.sav (unknown forward
                                   properties) -> Title Continue enabled,
                                   profile bytes untouched by the runtime
  * corrupt_profile                garbage GameData.sav -> Title Continue
                                   disabled, bytes untouched, NewGame works
  * empty_profile                  zero-byte GameData.sav -> same refusal
  * newer_profile                  SaveDataVersion=4 GameData.sav -> Title
                                   Continue disabled, bytes untouched
  * corrupt_system_recovery        garbage SystemData.sav -> recovered v3
                                   rewrite (reference-exact), profile intact
  * newer_system_refused           SaveDataVersion=4 SystemData.sav ->
                                   refused_newer=1, bytes untouched
  * settings_full_untouched        valid INI + unknown keys -> left
                                   byte-identical, settings_written=0
  * settings_malformed_recovered   malformed INI -> defaults + rewritten
                                   reference-exact INI
  * settings_gvas_keys_preserved   GVAS-only INI keys -> left untouched
  * determinism                    reruns in fresh directories produce
                                   identical traces and artifact hashes

Exit code 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "gameplay"))
import bcs_save_codec as codec  # noqa: E402

TICKS = "140"
BOOT_SCRIPT = "idle 52\n" + "press confirm\n" * 22

FIXTURES = REPO_ROOT / "src" / "save" / "tests" / "fixtures"
VECTORS = REPO_ROOT / "tests" / "gameplay" / "save_vectors"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def expected_system_bytes(culture: str) -> bytes:
    tf = codec.new_typed_file(codec.CLASS_SYSTEM_SAVEGAME)
    tf.values["SaveDataVersion"] = 3
    tf.values["CultureName"] = culture
    return codec.save_typed(tf)


def expected_default_ini_bytes() -> bytes:
    doc = codec.IniDocument()
    values = {
        name: codec.clone_default(default)
        for name, _, default in codec.SCHEMA_SETTINGS.fields
    }
    codec.apply_settings_to_ini(doc, values)
    return doc.serialize()


def build_newer_system_bytes(version: int = 4, culture: str = "en") -> bytes:
    """Builds a GVAS BCS_SystemSaveGame with SaveDataVersion > 3.

    The strict typed codec refuses to *write* newer versions, so the future
    fixture is assembled with the generic GVAS AST (same wire format).
    """
    props = [
        codec.GvasProperty.make(
            "SaveDataVersion", codec.DESC_INT, 0, struct.pack("<i", version)
        )
    ]
    if culture:
        props.append(
            codec.GvasProperty.make(
                "CultureName",
                codec.DESC_STR,
                0,
                codec.FString.from_text(culture).encode(),
            )
        )
    doc = codec.GvasDocument(
        header=codec.default_header(codec.CLASS_SYSTEM_SAVEGAME),
        class_leading_byte=0,
        properties=props,
        trailer=b"\x00\x00\x00\x00",
    )
    return codec.serialize_gvas(doc)


def strip_config_lines(trace: str) -> str:
    return "".join(
        line for line in trace.splitlines(keepends=True)
        if not line.startswith("config ")
    )


def parse_kv(line: str) -> dict[str, str]:
    out: dict[str, str] = {}
    parts = line.split()
    for part in parts[1:]:
        if "=" in part:
            key, value = part.split("=", 1)
            out[key] = value
    return out


class Run:
    def __init__(self, save_dir: pathlib.Path, proc: subprocess.CompletedProcess,
                 trace: str) -> None:
        self.save_dir = save_dir
        self.proc = proc
        self.trace = trace
        self.summary = {}
        self.save = {}
        for line in trace.splitlines():
            if line.startswith("summary "):
                self.summary = parse_kv(line)
            elif line.startswith("summary_save "):
                self.save = parse_kv(line)

    def file(self, name: str) -> pathlib.Path:
        return self.save_dir / name

    def files(self) -> list[str]:
        return sorted(p.name for p in self.save_dir.iterdir())

    def title_ready_line(self) -> str:
        for line in self.trace.splitlines():
            if line.startswith("boot ") and "|title_ready|" in line:
                return line
        return ""


class Checks:
    def __init__(self) -> None:
        self.results: list[dict] = []

    def check(self, ok: bool, label: str, detail: str = "") -> bool:
        self.results.append({"check": label, "ok": bool(ok), "detail": detail})
        if ok:
            print(f"[  OK  ] {label}")
        else:
            suffix = f": {detail}" if detail else ""
            print(f"[ FAIL ] {label}{suffix}")
        return bool(ok)

    def eq(self, actual, expected, label: str) -> bool:
        return self.check(
            actual == expected, label,
            f"expected {expected!r}, got {actual!r}",
        )

    def failed(self) -> int:
        return sum(1 for r in self.results if not r["ok"])


class Context:
    def __init__(self, runtime: pathlib.Path, repo_root: pathlib.Path,
                 work_dir: pathlib.Path, checks: Checks) -> None:
        self.runtime = runtime
        self.repo_root = repo_root
        self.work_dir = work_dir
        self.checks = checks
        self.run_counter = 0

    def run(self, name: str, files: dict[str, bytes], ticks: str = TICKS) -> Run:
        case_dir = self.work_dir / name
        save_dir = case_dir / "save"
        save_dir.mkdir(parents=True, exist_ok=True)
        for filename, data in files.items():
            (save_dir / filename).write_bytes(data)
        script = case_dir / "boot.script"
        script.write_text(BOOT_SCRIPT, encoding="utf-8")
        trace_path = case_dir / "trace.txt"
        cmd = [
            str(self.runtime),
            "--ticks", ticks,
            "--script", str(script),
            "--save-dir", str(save_dir),
            "--trace", str(trace_path),
            "--backend", "software",
            "--width", "64",
            "--height", "36",
            "--data-root", str(self.repo_root),
            "--no-telemetry",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        trace = (
            trace_path.read_text(encoding="utf-8", errors="replace")
            if trace_path.exists()
            else ""
        )
        self.run_counter += 1
        return Run(save_dir, proc, trace)


def load_typed_kind(data: bytes, expected_schema: str, checks: Checks,
                    label: str):
    try:
        tf = codec.load_typed(data)
    except codec.CodecError as exc:
        checks.check(False, f"{label}: typed codec load", str(exc))
        return None
    checks.check(
        tf.schema_name == expected_schema,
        f"{label}: schema {expected_schema}",
        f"got {tf.schema_name}",
    )
    reencoded = codec.save_typed(tf)
    checks.check(
        reencoded == data,
        f"{label}: Python codec byte-exact round-trip",
        f"{len(data)} vs {len(reencoded)} bytes",
    )
    return tf


def prepare_fixtures() -> dict[str, bytes]:
    return {
        "system_culture": (FIXTURES / "bcs_system_culture.sav").read_bytes(),
        "system_default": (FIXTURES / "bcs_system_default.sav").read_bytes(),
        "profile_scalars": (FIXTURES / "bcs_savegame_scalars.sav").read_bytes(),
        "profile_forward": (VECTORS / "p12_savegame_forward_props.sav").read_bytes(),
        "profile_newer": (FIXTURES / "bcs_savegame_future_data_version.sav").read_bytes(),
        "ini_full": (VECTORS / "p12_settings_full.ini").read_bytes(),
        "ini_malformed": (VECTORS / "p12_settings_malformed.ini").read_bytes(),
        "ini_gvas_keys": (VECTORS / "p12_settings_gvas_keys.ini").read_bytes(),
    }


def scenario_clean_boot(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    run = ctx.run("clean_boot", {})
    c.eq(run.proc.returncode, 0, "clean_boot: exit code 0")
    c.eq(run.summary.get("final_state"), "gameplay", "clean_boot: reaches gameplay")
    c.eq(run.summary.get("entered_gameplay"), "1", "clean_boot: entered_gameplay=1")
    c.eq(run.summary.get("boot_active_language"), "en", "clean_boot: language=en")
    c.eq(run.save.get("kind"), "disk", "clean_boot: disk persistence")
    c.eq(run.save.get("loads"), "1", "clean_boot: one boot load")
    c.eq(run.save.get("system_present"), "1", "clean_boot: SystemData written")
    c.eq(run.save.get("system_version"), "3", "clean_boot: SystemData version=3")
    c.eq(run.save.get("refused_newer"), "0", "clean_boot: refused_newer=0")
    c.eq(run.save.get("settings_found"), "0", "clean_boot: settings missing on first boot")
    c.eq(run.save.get("settings_written"), "1", "clean_boot: settings written")
    c.check("continue=disabled" in run.title_ready_line(),
            "clean_boot: Title Continue disabled",
            run.title_ready_line())
    c.eq(run.files(), ["GameUserSettings.ini", "SystemData.sav"],
         "clean_boot: runtime invents no GameData.sav profile")

    culture = run.summary.get("boot_active_language", "en")
    system_bytes = run.file("SystemData.sav").read_bytes()
    c.check(system_bytes == expected_system_bytes(culture),
            "clean_boot: SystemData.sav byte-identical to Python codec reference",
            f"runtime sha {sha256_hex(system_bytes)[:12]}")
    tf = load_typed_kind(system_bytes, "BCS_SystemSaveGame", c, "clean_boot system")
    if tf is not None:
        c.eq(tf.values.get("SaveDataVersion"), 3, "clean_boot: typed SaveDataVersion=3")
        c.eq(tf.values.get("CultureName"), culture, "clean_boot: typed CultureName")
        c.eq(tf.unknown_paths(), [], "clean_boot: no unknown properties")

    ini_bytes = run.file("GameUserSettings.ini").read_bytes()
    c.check(ini_bytes == expected_default_ini_bytes(),
            "clean_boot: GameUserSettings.ini byte-identical to Python codec reference",
            f"runtime sha {sha256_hex(ini_bytes)[:12]}")
    doc = codec.IniDocument.parse(ini_bytes)
    values, unknown = codec.settings_from_ini(doc)
    c.eq(unknown, [], "clean_boot: recovered INI has no unknown keys")
    c.check(len(values) == len(codec.SCHEMA_SETTINGS.fields),
            "clean_boot: recovered INI carries all BCS settings keys")


def scenario_valid_profile(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    forward = fixtures["profile_forward"]
    run = ctx.run("valid_profile_forward", {
        "SystemData.sav": fixtures["system_culture"],
        "GameData.sav": forward,
    })
    c.eq(run.proc.returncode, 0, "valid_profile: exit code 0")
    c.check("continue=enabled" in run.title_ready_line(),
            "valid_profile: Title Continue enabled", run.title_ready_line())
    c.check("continue=disabled" not in run.title_ready_line(),
            "valid_profile: no disabled Continue marker")
    c.eq(run.summary.get("entered_gameplay"), "1", "valid_profile: gameplay reached")
    c.eq(run.save.get("system_version"), "3", "valid_profile: SystemData version=3")
    c.check(run.file("GameData.sav").read_bytes() == forward,
            "valid_profile: profile bytes untouched by runtime")
    tf = load_typed_kind(forward, "BCS_SaveGame", c, "valid_profile GameData")
    if tf is not None:
        c.eq(tf.values.get("SaveDataVersion"), 3, "valid_profile: GameData version=3")
        c.eq(tf.values.get("Coins"), 123, "valid_profile: GameData Coins=123")
        c.eq(len(tf.unknown_properties), 2, "valid_profile: 2 top-level forward props")
        c.eq(len(tf.unknown_paths()), 3, "valid_profile: 3 forward property paths")
    culture = run.summary.get("boot_active_language", "en")
    system_after = run.file("SystemData.sav").read_bytes()
    c.check(system_after == expected_system_bytes(culture),
            "valid_profile: SystemData rewritten reference-exact (boot language save)")


def scenario_corrupt_profile(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    corrupt = b"garbage GameData"
    run = ctx.run("corrupt_profile", {
        "SystemData.sav": fixtures["system_culture"],
        "GameData.sav": corrupt,
    })
    c.eq(run.proc.returncode, 0, "corrupt_profile: exit code 0")
    c.check("continue=disabled" in run.title_ready_line(),
            "corrupt_profile: Title Continue disabled", run.title_ready_line())
    c.check("continue=enabled" not in run.trace,
            "corrupt_profile: trace has no continue=enabled")
    c.eq(run.summary.get("entered_gameplay"), "1",
         "corrupt_profile: NewGame still reaches gameplay")
    c.check(run.file("GameData.sav").read_bytes() == corrupt,
            "corrupt_profile: damaged profile bytes never rewritten")
    try:
        codec.load_typed(corrupt)
        c.check(False, "corrupt_profile: fixture is rejected by codec")
    except codec.CodecError:
        c.check(True, "corrupt_profile: fixture is rejected by codec")


def scenario_empty_profile(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    run = ctx.run("empty_profile", {
        "SystemData.sav": fixtures["system_culture"],
        "GameData.sav": b"",
    })
    c.eq(run.proc.returncode, 0, "empty_profile: exit code 0")
    c.check("continue=disabled" in run.title_ready_line(),
            "empty_profile: Title Continue disabled", run.title_ready_line())
    c.eq(run.summary.get("entered_gameplay"), "1",
         "empty_profile: gameplay still reachable")
    c.eq(run.file("GameData.sav").read_bytes(), b"",
         "empty_profile: zero-byte profile left untouched")


def scenario_newer_profile(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    newer = fixtures["profile_newer"]
    try:
        codec.load_typed(newer)
        c.check(False, "newer_profile: fixture is refused by strict codec")
    except codec.CodecError as exc:
        c.check("UNSUPPORTED_VERSION" in str(exc),
                "newer_profile: fixture is refused by strict codec", str(exc))
    doc = codec.parse_gvas(newer)
    version_prop = next(p for p in doc.properties if p.name.text == "SaveDataVersion")
    c.eq(struct.unpack("<i", version_prop.payload)[0], 4,
         "newer_profile: generic GVAS SaveDataVersion=4")

    run = ctx.run("newer_profile", {
        "SystemData.sav": fixtures["system_culture"],
        "GameData.sav": newer,
    })
    c.eq(run.proc.returncode, 0, "newer_profile: exit code 0")
    c.check("continue=disabled" in run.title_ready_line(),
            "newer_profile: Title Continue disabled", run.title_ready_line())
    c.check("continue=enabled" not in run.trace,
            "newer_profile: trace has no continue=enabled")
    c.eq(run.summary.get("entered_gameplay"), "1",
         "newer_profile: gameplay reachable via NewGame")
    c.check(run.file("GameData.sav").read_bytes() == newer,
            "newer_profile: newer profile bytes preserved untouched")


def scenario_corrupt_system(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    forward = fixtures["profile_forward"]
    run = ctx.run("corrupt_system_recovery", {
        "SystemData.sav": b"not a gvas file",
        "GameData.sav": forward,
    })
    c.eq(run.proc.returncode, 0, "corrupt_system: exit code 0")
    c.check("recovered_corrupt:InvalidEnvelope" in run.trace,
            "corrupt_system: boot trace reports recovered_corrupt")
    c.eq(run.save.get("system_version"), "3",
         "corrupt_system: recovered SystemData version=3")
    c.eq(run.save.get("refused_newer"), "0", "corrupt_system: refused_newer=0")
    c.check(int(run.save.get("saves", "0")) >= 2,
            "corrupt_system: recovery save occurred",
            run.save.get("saves", ""))
    culture = run.summary.get("boot_active_language", "en")
    system_after = run.file("SystemData.sav").read_bytes()
    c.check(system_after == expected_system_bytes(culture),
            "corrupt_system: rewritten SystemData matches Python codec reference")
    c.check(run.file("GameData.sav").read_bytes() == forward,
            "corrupt_system: valid GameData.sav left untouched")
    c.eq(run.summary.get("entered_gameplay"), "1",
         "corrupt_system: gameplay reached after recovery")


def scenario_newer_system(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    newer = build_newer_system_bytes(4, "en")
    try:
        codec.load_typed(newer)
        c.check(False, "newer_system: fixture refused by strict Python codec")
    except codec.CodecError as exc:
        c.check("UNSUPPORTED_VERSION" in str(exc),
                "newer_system: fixture refused by strict Python codec", str(exc))

    run = ctx.run("newer_system_refused", {"SystemData.sav": newer})
    c.eq(run.proc.returncode, 0, "newer_system: exit code 0")
    c.eq(run.save.get("refused_newer"), "1",
         "newer_system: refused_newer=1 in runtime summary")
    c.eq(run.save.get("system_present"), "1", "newer_system: raw file present")
    c.eq(run.save.get("system_version"), "0", "newer_system: no version loaded")
    c.check("refusing to overwrite newer SystemData.sav" in run.trace,
            "newer_system: refusal surfaced in boot trace")
    c.check(int(run.save.get("loads", "0")) >= 2,
            "newer_system: BootFlow retry reloaded the store")
    c.check(run.file("SystemData.sav").read_bytes() == newer,
            "newer_system: newer SystemData.sav bytes preserved untouched")
    c.check("GameData.sav" not in run.files(),
            "newer_system: no profile invented")


def scenario_settings_full(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    ini = fixtures["ini_full"]
    run = ctx.run("settings_full_untouched", {
        "SystemData.sav": fixtures["system_culture"],
        "GameUserSettings.ini": ini,
    })
    c.eq(run.proc.returncode, 0, "settings_full: exit code 0")
    c.eq(run.save.get("settings_found"), "1", "settings_full: settings_found=1")
    c.eq(run.save.get("settings_parse_ok"), "1", "settings_full: parse_ok=1")
    c.eq(run.save.get("settings_recovered"), "0", "settings_full: recovered=0")
    c.eq(run.save.get("settings_written"), "0", "settings_full: written=0")
    c.eq(run.save.get("settings_unknown"), "3", "settings_full: 3 unknown keys kept")
    c.check(run.file("GameUserSettings.ini").read_bytes() == ini,
            "settings_full: valid INI left byte-identical")
    doc = codec.IniDocument.parse(ini)
    _, unknown = codec.settings_from_ini(doc)
    c.eq(len(unknown), 3, "settings_full: Python codec sees the same 3 unknown keys")


def scenario_settings_malformed(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    runtime_empty = ctx.run("settings_missing_baseline", {
        "SystemData.sav": fixtures["system_culture"],
    })
    baseline_ini = runtime_empty.file("GameUserSettings.ini").read_bytes()
    run = ctx.run("settings_malformed_recovered", {
        "SystemData.sav": fixtures["system_culture"],
        "GameUserSettings.ini": fixtures["ini_malformed"],
    })
    c.eq(run.proc.returncode, 0, "settings_malformed: exit code 0")
    c.eq(run.save.get("settings_found"), "1", "settings_malformed: found=1")
    c.eq(run.save.get("settings_parse_ok"), "0", "settings_malformed: parse_ok=0")
    c.eq(run.save.get("settings_recovered"), "1", "settings_malformed: recovered=1")
    c.eq(run.save.get("settings_written"), "1", "settings_malformed: written=1")
    after = run.file("GameUserSettings.ini").read_bytes()
    c.check(after == baseline_ini,
            "settings_malformed: recovered INI equals default bootstrap INI")
    c.check(after == expected_default_ini_bytes(),
            "settings_malformed: recovered INI matches Python codec reference")
    doc = codec.IniDocument.parse(after)
    values, unknown = codec.settings_from_ini(doc)
    c.eq(unknown, [], "settings_malformed: recovered INI parses with no unknowns")
    c.check(len(values) == len(codec.SCHEMA_SETTINGS.fields),
            "settings_malformed: all BCS settings present after recovery")


def scenario_settings_gvas_keys(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    ini = fixtures["ini_gvas_keys"]
    text = ini.decode("utf-8")
    present = [key for key in codec.INI_GVAS_ONLY_KEYS if f"{key}=" in text]
    c.eq(sorted(present), sorted(codec.INI_GVAS_ONLY_KEYS),
         "settings_gvas_keys: fixture carries both GVAS-only keys")
    run = ctx.run("settings_gvas_keys_preserved", {
        "SystemData.sav": fixtures["system_culture"],
        "GameUserSettings.ini": ini,
    })
    c.eq(run.proc.returncode, 0, "settings_gvas_keys: exit code 0")
    c.eq(run.save.get("settings_found"), "1", "settings_gvas_keys: found=1")
    c.eq(run.save.get("settings_parse_ok"), "1", "settings_gvas_keys: parse_ok=1")
    c.eq(run.save.get("settings_recovered"), "0", "settings_gvas_keys: recovered=0")
    c.eq(run.save.get("settings_written"), "0", "settings_gvas_keys: written=0")
    after = run.file("GameUserSettings.ini").read_bytes()
    c.check(after == ini, "settings_gvas_keys: INI left byte-identical")
    after_text = after.decode("utf-8")
    for key in codec.INI_GVAS_ONLY_KEYS:
        c.check(f"{key}=" in after_text,
                f"settings_gvas_keys: {key} preserved")


def scenario_determinism(ctx: Context, fixtures: dict[str, bytes]) -> None:
    c = ctx.checks
    cases = {
        "clean": {},
        "valid_profile": {
            "SystemData.sav": fixtures["system_culture"],
            "GameData.sav": fixtures["profile_forward"],
        },
        "corrupt_system": {
            "SystemData.sav": b"not a gvas file",
            "GameData.sav": fixtures["profile_forward"],
        },
        "settings_malformed": {
            "SystemData.sav": fixtures["system_culture"],
            "GameUserSettings.ini": fixtures["ini_malformed"],
        },
    }
    for name, files in cases.items():
        first = ctx.run(f"det_{name}_a", files)
        second = ctx.run(f"det_{name}_b", files)
        trace_a = strip_config_lines(first.trace)
        trace_b = strip_config_lines(second.trace)
        diff = [
            line for line in difflib.unified_diff(
                trace_a.splitlines(), trace_b.splitlines(), lineterm="")
            if (line.startswith("+") or line.startswith("-"))
            and not line.startswith("+++") and not line.startswith("---")
        ]
        c.check(trace_a == trace_b, f"determinism[{name}]: identical normalized traces",
                "; ".join(diff[:4]))
        c.check(first.proc.stdout == second.proc.stdout,
                f"determinism[{name}]: identical stdout")
        names_a = first.files()
        names_b = second.files()
        c.eq(names_a, names_b, f"determinism[{name}]: identical artifact file sets")
        for filename in names_a:
            if filename in names_b:
                a = first.file(filename).read_bytes()
                b = second.file(filename).read_bytes()
                c.eq(sha256_hex(a), sha256_hex(b),
                     f"determinism[{name}]: {filename} sha256 identical")


def resolve_runtime(explicit: str | None) -> pathlib.Path:
    if explicit:
        path = pathlib.Path(explicit)
        if path.is_file():
            return path.resolve()
        raise SystemExit(f"runtime executable not found: {path}")
    candidates = [
        REPO_ROOT.parent / "build" / "p19-helper" / "bin" / "dg_runtime.exe",
        REPO_ROOT.parent / "build" / "p19-helper" / "bin" / "dg_runtime",
        REPO_ROOT / "build" / "p19-helper" / "bin" / "dg_runtime.exe",
        REPO_ROOT / "build" / "p19-helper" / "bin" / "dg_runtime",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand.resolve()
    raise SystemExit(
        "dg_runtime executable not found; build the host tree and pass "
        "--runtime <path-to-dg_runtime>"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runtime", help="path to built dg_runtime executable")
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    parser.add_argument("--work-dir", help="directory for generated cases")
    parser.add_argument("--keep", action="store_true",
                        help="keep generated work directory")
    parser.add_argument("--json-out", help="write JSON result summary to path")
    parser.add_argument("--scenario", action="append",
                        help="run only the named scenario (repeatable)")
    args = parser.parse_args(argv)

    runtime = resolve_runtime(args.runtime)
    repo_root = pathlib.Path(args.repo_root).resolve()
    checks = Checks()

    created_tmp = False
    if args.work_dir:
        work_dir = pathlib.Path(args.work_dir).resolve()
        if work_dir.exists():
            shutil.rmtree(work_dir)
        work_dir.mkdir(parents=True)
    else:
        work_dir = pathlib.Path(tempfile.mkdtemp(prefix="p19a52_save_verify_"))
        created_tmp = True

    scenarios = [
        ("clean_boot", scenario_clean_boot),
        ("valid_profile", scenario_valid_profile),
        ("corrupt_profile", scenario_corrupt_profile),
        ("empty_profile", scenario_empty_profile),
        ("newer_profile", scenario_newer_profile),
        ("corrupt_system", scenario_corrupt_system),
        ("newer_system", scenario_newer_system),
        ("settings_full", scenario_settings_full),
        ("settings_malformed", scenario_settings_malformed),
        ("settings_gvas_keys", scenario_settings_gvas_keys),
        ("determinism", scenario_determinism),
    ]
    selected = set(args.scenario or [])
    unknown = selected - {name for name, _ in scenarios}
    if unknown:
        raise SystemExit(f"unknown scenario(s): {', '.join(sorted(unknown))}")

    try:
        ctx = Context(runtime, repo_root, work_dir, checks)
        fixtures = prepare_fixtures()
        print(f"runtime: {runtime}")
        print(f"repo_root: {repo_root}")
        for name, fn in scenarios:
            if selected and name not in selected:
                continue
            try:
                fn(ctx, fixtures)
            except Exception as exc:  # keep other scenarios running
                checks.check(False, f"{name}: scenario raised", repr(exc))
    finally:
        if created_tmp and not args.keep:
            shutil.rmtree(work_dir, ignore_errors=True)
        elif created_tmp:
            print(f"work_dir kept: {work_dir}")

    failed = checks.failed()
    total = len(checks.results)
    print(f"Summary: {total - failed}/{total} checks passed, {failed} failed")
    summary = {
        "runtime": str(runtime),
        "repo_root": str(repo_root),
        "total_checks": total,
        "failed_checks": failed,
        "passed": failed == 0,
        "checks": checks.results,
    }
    if args.json_out:
        out_path = pathlib.Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
