#!/usr/bin/env python3
"""Reproducible builder for the p60 PS4 GNM 2D sample.

Builds a self-contained PS4 homebrew sample that renders real converted game
assets with OpenGNM + OpenOrbis (PSBC shaders, real BC7/BC3/R8 textures):

  1. Generate ``sample_glyphs.h`` from the committed font atlas manifest
     (``analysis/fonts/font_atlas_manifest.json``) + ``assets.lock.json``.
  2. Compile the GLSL shaders to SPIR-V (glslang) and PS4 ``.sb`` (opengnm-psbc)
     and validate them with ``scripts/ps4/opengnm/validate_sb.py``.
  3. Verify the pinned real assets against ``assets.lock.json`` and stage them
     under ``app0/assets`` (-> ``/app0/assets`` on console):
       * ``textures/base_button_normal_.bc7``  940x164 BC7 sRGB (ui.dgpack)
       * ``textures/help_icon.bc3``            500x500 BC3 sRGB (ui.dgpack)
       * ``fonts/font_atlas_039.r8``           1024x1024 R8 (oswald_medium)
     The font atlas page is either taken from ``--font-atlas-dir`` (pre-baked)
     or baked deterministically from fonts extracted out of the bundle
     (``--fonts-root`` or automatically from ``--bundle-dir``).
  4. Cross-compile ``src/main.cpp`` with clang++ (PS4 target), link with
     ld.lld against OpenOrbis + the Orbis OpenGNM static library.
  5. Inspect the ELF (ELF64/X86-64/DYN, DT_NEEDED, imports, embedded markers),
     wrap it with ``create-fself`` (``.oelf`` + ``eboot.bin``) and package an
     unsigned fake PKG (``DGOD00005``) with the real assets staged.
  6. Write ``build-info.txt``, ``run-manifest.json``, per-tool logs and
     ``SHA256SUMS.txt`` into ``--out-dir``.

The ELF is cross-compiled and package-verified only; executing it on PS4
hardware is the separate console runbook step (no console in CI/build env).

Exit codes: 0 success, 1 build/verification failure, 2 usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

SAMPLE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SAMPLE_DIR.parent.parent.parent

sys.path.insert(0, str(REPO_ROOT / "tools" / "assets"))
import dgpack  # noqa: E402  (repo tool, imported after sys.path tweak)

DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "fonts" / "font_atlas_manifest.json"
DEFAULT_FONT_MANIFEST = REPO_ROOT / "data" / "ui" / "font_manifest.json"
DEFAULT_FONT_CORPUS = REPO_ROOT / "analysis" / "fonts" / "font_atlas_corpus.json"
DEFAULT_ASSETS_LOCK = SAMPLE_DIR / "assets.lock.json"
GEN_GLYPH_HEADER = SAMPLE_DIR / "scripts" / "gen_glyph_header.py"
BAKE_FONT_ATLAS = REPO_ROOT / "tools" / "assets" / "bake_font_atlas.py"
VALIDATE_SB = REPO_ROOT / "scripts" / "ps4" / "opengnm" / "validate_sb.py"
BUILD_PKG = REPO_ROOT / "scripts" / "ps4" / "build_pkg.py"
MAKE_ICON = REPO_ROOT / "scripts" / "ps4" / "ci" / "make_ps4_icon.py"

TITLE_ID = "DGOD00005"
CONTENT_ID = "IV0000-DGOD00005_00-DRUNKENGODDESS00"
TITLE = "Drunken Goddess PS4 GNM 2D Sample"
APP_NAME = "gnm_2d_sample"

# (stem, glslang stage, psbc stage, sb filename expected in shaders/)
SHADERS = [
    ("clear.frag", "frag", "fragment", "clear.frag.sb"),
    ("sample_2d.vert", "vert", "vertex", "sample_2d.vert.sb"),
    ("sample_2d.frag", "frag", "fragment", "sample_2d.frag.sb"),
    ("sample_text.frag", "frag", "fragment", "sample_text.frag.sb"),
]

REQUIRED_IMPORTS = [
    "sceGnmSubmitAndFlipCommandBuffers",
    "sceGnmFlushGarlic",
    "sceGnmSubmitDone",
    "sceGnmDrawInitDefaultHardwareState350",
    "sceGnmSetEmbeddedVsShader",
    "sceGnmSetEmbeddedPsShader",
    "sceVideoOutOpen",
    "sceVideoOutSetBufferAttribute",
    "sceVideoOutRegisterBuffers",
    "sceVideoOutUnregisterBuffers",
    "sceVideoOutAddFlipEvent",
    "sceVideoOutSetFlipRate",
    "sceKernelCreateEqueue",
    "sceKernelWaitEqueue",
    "sceKernelUsleep",
]

REQUIRED_SONAMES = ["libkernel.so", "libSceGnmDriver.so", "libSceVideoOut.so"]

REQUIRED_ELF_MARKERS = [
    b"gnm-2d-sample: ",
    b"RESULT PASS",
    b"RESULT FAIL",
    b"clear.frag.sb",
    b"sample_2d.vert.sb",
    b"sample_2d.frag.sb",
    b"sample_text.frag.sb",
    b"base_button_normal_.bc7",
    b"help_icon.bc3",
    b"font_atlas_039.r8",
    b"oswald_medium",
]

EXPECTED_PKG_OK_CHECKS = 28
# OpenOrbis create-gp4 stamps <volume_ts> with wall-clock time. Pinning it
# makes the fake PKG (and therefore the whole artifact set) byte-reproducible.
GP4_VOLUME_TS = "2025-01-01 00:00:00"


class BuildError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fnv1a64(data: bytes) -> int:
    h = 0xCBF29CE484222325
    for byte in data:
        h ^= byte
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def which(name: str) -> str | None:
    return shutil.which(name)


def resolve_tool(explicit: str | None, env: str | None, names: list[str], label: str) -> str:
    candidate = explicit or (os.environ.get(env) if env else None)
    if candidate:
        resolved = candidate if os.path.isfile(candidate) else which(candidate)
        if not resolved:
            raise BuildError(f"{label} not found: {candidate}")
        return str(Path(resolved).resolve())
    for name in names:
        resolved = which(name)
        if resolved:
            return str(Path(resolved).resolve())
    raise BuildError(f"{label} not found; tried {', '.join(names)} (use --{label} or ${env or label})")


class Builder:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.out_dir: Path = args.out_dir.resolve()
        # Default scratch lives inside out_dir so logged command lines are
        # reproducible for repeated builds into the same --out-dir.
        self.scratch: Path = (
            args.scratch_dir.resolve() if args.scratch_dir else (self.out_dir / ".scratch")
        )
        self.lock = load_json(DEFAULT_ASSETS_LOCK)
        self.lines: list[str] = []
        self.commands: list[str] = []
        self.checks: list[dict] = []
        self.artifacts: dict[str, dict] = {}
        self.asset_results: list[dict] = []
        self.glyph_summary: dict = {}
        self.shader_manifest: dict = {}
        self.tool_versions: dict = {}

    # -- logging ---------------------------------------------------------
    def log(self, text: str) -> None:
        print(f"[gnm-2d-sample] {text}", flush=True)
        self.lines.append(text)

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise BuildError(f"verification failed: {name}" + (f" ({detail})" if detail else ""))
        self.log(f"CHECK OK {name}" + (f": {detail}" if detail else ""))

    def run(
        self,
        cmd: list[str],
        *,
        label: str,
        log_path: Path | None = None,
        env: dict[str, str] | None = None,
        cwd: Path | None = None,
        log_stdout: bool = False,
    ) -> subprocess.CompletedProcess:
        self.commands.append(" ".join(str(c) for c in cmd))
        full_env = os.environ.copy()
        if env:
            full_env.update(env)
        proc = subprocess.run(
            [str(c) for c in cmd],
            cwd=str(cwd) if cwd else None,
            env=full_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        output = ""
        if proc.stdout:
            output += proc.stdout
        if proc.stderr:
            output += ("\n" if output and not output.endswith("\n") else "") + proc.stderr
        if log_path is not None:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(f"$ {' '.join(str(c) for c in cmd)}\n")
                fh.write(output)
                if output and not output.endswith("\n"):
                    fh.write("\n")
                fh.write(f"[exit {proc.returncode}]\n\n")
        if proc.returncode != 0:
            tail = "\n".join(output.splitlines()[-25:])
            raise BuildError(f"{label} failed (exit {proc.returncode}):\n{tail}")
        if log_stdout and output.strip():
            for line in output.strip().splitlines():
                self.log(line)
        return proc

    def tool_line(self, cmd: list[str], label: str) -> str:
        try:
            proc = subprocess.run(
                [str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            text = (proc.stdout or proc.stderr or "").strip().splitlines()
            line = text[0] if text else "unknown"
        except OSError as exc:
            line = f"unavailable ({exc})"
        self.tool_versions[label] = line
        return line

    # -- steps -----------------------------------------------------------
    def prepare_dirs(self) -> None:
        if self.out_dir == Path(self.out_dir.anchor) or self.out_dir == REPO_ROOT:
            raise BuildError(f"refusing to use unsafe --out-dir {self.out_dir}")
        if self.out_dir.exists():
            shutil.rmtree(self.out_dir)
        self.out_dir.mkdir(parents=True)
        self.scratch.mkdir(parents=True, exist_ok=True)
        (self.out_dir / "app0" / "assets" / "shaders").mkdir(parents=True)
        (self.out_dir / "app0" / "assets" / "textures").mkdir(parents=True)
        (self.out_dir / "app0" / "assets" / "fonts").mkdir(parents=True)

    def resolve_tools(self) -> None:
        a = self.args
        self.openorbis = Path(a.openorbis).resolve() if a.openorbis else None
        if self.openorbis is None:
            env_root = os.environ.get("OO_PS4_TOOLCHAIN") or os.environ.get("OPENORBIS_ROOT")
            if not env_root:
                raise BuildError("--openorbis (or $OO_PS4_TOOLCHAIN / $OPENORBIS_ROOT) is required")
            self.openorbis = Path(env_root).resolve()
        self.check("openorbis_root", self.openorbis.is_dir(), str(self.openorbis))
        cdir = "windows" if os.name == "nt" else "linux"
        exe = ".exe" if os.name == "nt" else ""
        self.create_fself = a.create_fself or str(self.openorbis / "bin" / cdir / f"create-fself{exe}")
        self.readoelf = a.readoelf or str(self.openorbis / "bin" / cdir / f"readoelf{exe}")
        self.glslang = resolve_tool(a.glslang, "GLSLANG_VALIDATOR", ["glslang", "glslangValidator"], "glslang")
        self.psbc = resolve_tool(a.psbc, "PSBC", ["opengnm-psbc"], "psbc")
        self.clangxx = resolve_tool(
            a.clangxx, "PS4_CXX", ["clang++-18", "clang++", "clang++-20"], "clangxx"
        )
        self.ld = resolve_tool(a.ld, "PS4_LD", ["ld.lld-18", "ld.lld"], "ld")
        self.readelf = resolve_tool(a.readelf, "PS4_READELF", ["readelf"], "readelf")
        self.opengnm_include = Path(a.opengnm_include).resolve() if a.opengnm_include else None
        if self.opengnm_include is None:
            env_inc = os.environ.get("OPENGNM_INCLUDE")
            if env_inc:
                self.opengnm_include = Path(env_inc).resolve()
        if self.opengnm_include is None or not (self.opengnm_include / "gnm.h").is_file():
            raise BuildError("--opengnm-include must point at the OpenGNM include/ directory (gnm.h)")
        self.libopengnm = Path(a.libopengnm).resolve() if a.libopengnm else None
        if self.libopengnm is None:
            env_lib = os.environ.get("LIBOPENGNM")
            if env_lib:
                self.libopengnm = Path(env_lib).resolve()
        if self.libopengnm is None or not self.libopengnm.is_file():
            raise BuildError("--libopengnm must point at the Orbis libopengnm.a")

    def stage_0_tools(self) -> None:
        self.log(f"host: {platform.platform()} ({platform.machine()}) python {platform.python_version()}")
        self.log(f"OpenOrbis: {self.openorbis}")
        self.log(f"glslang: {self.glslang} ({self.tool_line([self.glslang, '--version'], 'glslang')})")
        self.log(f"psbc: {self.psbc} sha256={sha256_file(Path(self.psbc))}")
        self.log(
            f"clang++: {self.clangxx} ({self.tool_line([self.clangxx, '--version'], 'clangxx')})"
        )
        self.log(f"ld.lld: {self.ld} ({self.tool_line([self.ld, '--version'], 'ld')})")
        self.log(f"readelf: {self.readelf} ({self.tool_line([self.readelf, '--version'], 'readelf')})")
        self.log(f"libopengnm: {self.libopengnm} sha256={sha256_file(self.libopengnm)}")
        self.tool_versions["psbc_sha256"] = sha256_file(Path(self.psbc))
        self.tool_versions["libopengnm_sha256"] = sha256_file(self.libopengnm)

    def generate_glyph_header(self) -> None:
        header = self.scratch / "include" / "sample_glyphs.h"
        cmd = [
            sys.executable,
            str(GEN_GLYPH_HEADER),
            "--manifest",
            str(DEFAULT_MANIFEST),
            "--assets-lock",
            str(DEFAULT_ASSETS_LOCK),
            "--out",
            str(header),
            "--json",
        ]
        self.commands.append(" ".join(cmd))
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if proc.returncode != 0:
            raise BuildError(f"gen_glyph_header failed: {proc.stdout}\n{proc.stderr}")
        self.glyph_summary = json.loads(proc.stdout)
        (self.out_dir / "glyph-summary.json").write_text(
            json.dumps(self.glyph_summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        self.header_path = header
        self.log(
            f"glyph header: {self.glyph_summary['header_bytes']} bytes "
            f"sha256={self.glyph_summary['header_sha256']} records={self.glyph_summary['total_glyph_records']}"
        )

    def compile_shaders(self) -> None:
        target_flag = "-4" if self.args.shader_target == "base" else "-n"
        spv_dir = self.scratch / "shaders" / "spv"
        sb_dir = self.scratch / "shaders" / "sb"
        spv_dir.mkdir(parents=True, exist_ok=True)
        sb_dir.mkdir(parents=True, exist_ok=True)
        compile_log = self.out_dir / "shader-compile.log"
        if compile_log.exists():
            compile_log.unlink()
        for stem, glslang_stage, psbc_stage, sb_name in SHADERS:
            src = SAMPLE_DIR / "shaders" / f"{stem}.glsl"
            spv = spv_dir / f"{stem}.spv"
            sb = sb_dir / sb_name
            self.run(
                [self.glslang, "-V", "--quiet", "-S", glslang_stage, "-o", str(spv), str(src)],
                label=f"glslang {stem}",
                log_path=compile_log,
            )
            self.check(f"spirv_{stem}", spv.is_file() and spv.stat().st_size > 0, str(spv))
            self.run(
                [self.psbc, "-s", psbc_stage, "-f", str(spv), "-o", str(sb), target_flag],
                label=f"psbc {stem}",
                log_path=compile_log,
            )
            self.check(f"sb_{sb_name}", sb.is_file() and sb.stat().st_size > 0, str(sb))
            staged = self.out_dir / "app0" / "assets" / "shaders" / sb_name
            shutil.copyfile(sb, staged)
            self.log(f"shader {sb_name}: {sb.stat().st_size} bytes sha256={sha256_file(sb)}")
        manifest_path = self.out_dir / "shader-manifest.json"
        self.run(
            [
                sys.executable,
                str(VALIDATE_SB),
                "--sb-dir",
                str(sb_dir),
                "--allow-missing-required",
                "--target",
                self.args.shader_target,
                "--manifest",
                str(manifest_path),
            ],
            label="validate_sb",
            log_path=self.out_dir / "shader-validate.log",
            log_stdout=True,
        )
        self.shader_manifest = load_json(manifest_path)
        files = sorted(s["file"] for s in self.shader_manifest["shaders"])
        self.check(
            "shader_manifest_set",
            files == sorted(sb_name for *_, sb_name in SHADERS),
            ", ".join(files),
        )
        self.check("shader_target", all(s["gnm_type"] in (1, 2) for s in self.shader_manifest["shaders"]))

    # -- assets ----------------------------------------------------------
    def _verify_locked_bytes(self, entry: dict, data: bytes, origin: str) -> None:
        digest = sha256_bytes(data)
        fnv = fnv1a64(data)
        lock_sha = entry["sha256"]
        lock_fnv = int(entry["fnv1a64"], 16)
        if len(data) != entry["bytes"]:
            raise BuildError(
                f"asset {entry['rel_path']} from {origin}: bytes={len(data)} expected={entry['bytes']}"
            )
        if digest != lock_sha:
            raise BuildError(
                f"asset {entry['rel_path']} from {origin}: sha256={digest} expected={lock_sha}"
            )
        if fnv != lock_fnv:
            raise BuildError(
                f"asset {entry['rel_path']} from {origin}: fnv1a64=0x{fnv:016x} "
                f"expected=0x{lock_fnv:016x}"
            )

    def _load_bundle_pack(self, pack_id: str) -> bytes:
        bundle_dir = Path(self.args.bundle_dir).resolve()
        bundle_lock = {p["id"]: p for p in self.lock["bundle"]["packs"]}
        spec = bundle_lock[pack_id]
        path = bundle_dir / spec["asset"]
        if not path.is_file():
            raise BuildError(f"bundle pack missing: {path}")
        data = path.read_bytes()
        if len(data) != spec["bytes"] or sha256_bytes(data) != spec["sha256"]:
            raise BuildError(
                f"bundle pack {path.name} does not match assets.lock.json "
                f"(bytes={len(data)} sha256={sha256_bytes(data)})"
            )
        self.log(f"bundle pack {spec['asset']}: {len(data)} bytes sha256={spec['sha256']} OK")
        return data

    def _bundle_manifest(self) -> dict | None:
        if not self.args.bundle_dir:
            return None
        path = Path(self.args.bundle_dir).resolve() / "manifest.json"
        if not path.is_file():
            return None
        raw = path.read_bytes()
        lock_sha = self.lock["bundle"]["manifest_sha256"]
        if sha256_bytes(raw) != lock_sha:
            raise BuildError(
                f"bundle manifest.json sha256={sha256_bytes(raw)} expected={lock_sha}"
            )
        self.log(f"bundle manifest.json sha256={lock_sha} OK")
        return json.loads(raw.decode("utf-8"))

    def _staged_entry(self, rel_path: str) -> dict:
        for entry in self.lock["staged_assets"]:
            if entry["rel_path"] == rel_path:
                return entry
        raise BuildError(f"asset {rel_path} missing from assets.lock.json")

    def stage_textures(self) -> None:
        self._bundle_manifest()
        textures = [
            ("textures/base_button_normal_.bc7", "textures/ui/common/texture/base_button_normal_"),
            ("textures/help_icon.bc3", "textures/ui/common/texture/help_icon"),
        ]
        if self.args.ui_raw_dir:
            raw_dir = Path(self.args.ui_raw_dir).resolve()
            for rel_path, entry_path in textures:
                entry = self._staged_entry(rel_path)
                src = raw_dir / entry_path if (raw_dir / entry_path).is_file() else raw_dir / Path(entry_path).name
                if not src.is_file():
                    raise BuildError(f"UI texture missing under --ui-raw-dir: {entry_path}")
                data = src.read_bytes()
                self._verify_locked_bytes(entry, data, str(src))
                dest = self.out_dir / "app0" / "assets" / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                self._record_asset(entry, data, dest)
        else:
            if not self.args.bundle_dir:
                raise BuildError("either --bundle-dir or --ui-raw-dir is required for the UI textures")
            data = self._load_bundle_pack("ui")
            parsed = dgpack.parse_pack(data, check_payloads=False)
            entries = {e["path"]: e for e in parsed["entries"]}
            out_dir = self.scratch / "extracted_ui"
            for rel_path, entry_path in textures:
                entry = self._staged_entry(rel_path)
                if entry_path not in entries:
                    raise BuildError(f"ui.dgpack does not contain {entry_path}")
                dgpack.extract_pack(data, out_dir, paths=[entry_path])
                extracted = (out_dir / entry_path).read_bytes()
                self._verify_locked_bytes(entry, extracted, f"ui.dgpack:{entry_path}")
                dest = self.out_dir / "app0" / "assets" / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(extracted)
                pe = entries[entry_path]
                self._record_asset(
                    entry,
                    extracted,
                    dest,
                    detail=f"dgpack offset={pe['offset']} stored={pe['stored_size']} raw={pe['raw_size']}",
                )

    def _record_asset(self, entry: dict, data: bytes, staged: Path, detail: str = "") -> None:
        rec = {
            "rel_path": entry["rel_path"],
            "source": entry["source"],
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "fnv1a64": f"0x{fnv1a64(data):016x}",
            "gnm_format": entry["gnm_format"],
            "staged": str(staged.relative_to(self.out_dir)).replace("\\", "/"),
            "detail": detail,
        }
        self.asset_results.append(rec)
        self.log(
            f"asset {entry['rel_path']}: {len(data)} bytes sha256={rec['sha256']} "
            f"fnv1a64={rec['fnv1a64']} ({entry['gnm_format']}) OK"
        )

    def _extract_bundle_fonts(self) -> Path:
        bundle_dir = Path(self.args.bundle_dir).resolve()
        manifest = self._bundle_manifest()
        if manifest is None:
            raise BuildError("bundle manifest.json is required to extract fonts")
        entries = manifest.get("entries")
        if not isinstance(entries, list):
            raise BuildError("bundle manifest.json has no entries list")
        font_entries = {e["path"]: e for e in entries if e.get("type") == "font"}
        font_manifest = load_json(DEFAULT_FONT_MANIFEST)
        faces = font_manifest["faces"]
        fonts_root = self.scratch / "fonts_root"
        by_pack: dict[str, list[str]] = {}
        wanted_payloads: dict[str, dict] = {}
        for face in faces.values():
            asset_path = face["asset_path"]
            entry = font_entries.get(asset_path)
            if entry is None:
                raise BuildError(f"bundle manifest missing font entry {asset_path}")
            by_pack.setdefault(entry["pack"], []).append(asset_path)
            wanted_payloads[asset_path] = {"face": face, "entry": entry}
        extracted_root = self.scratch / "extracted_fonts"
        for pack_id, paths in sorted(by_pack.items()):
            data = self._load_bundle_pack(pack_id)
            parsed = dgpack.parse_pack(data, check_payloads=False)
            present = {e["path"] for e in parsed["entries"]}
            missing = [p for p in paths if p not in present]
            if missing:
                raise BuildError(f"{pack_id}.dgpack missing fonts: {', '.join(missing)}")
            dgpack.extract_pack(data, extracted_root, paths=paths)
        for asset_path, meta in wanted_payloads.items():
            face = meta["face"]
            payload = extracted_root / asset_path
            data = payload.read_bytes()
            digest = sha256_bytes(data)
            if digest != face["sha256"] or len(data) != face["bytes"]:
                raise BuildError(
                    f"font {asset_path} mismatch: sha256={digest} bytes={len(data)} "
                    f"expected sha256={face['sha256']} bytes={face['bytes']}"
                )
            dest = fonts_root / face["source_payload"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        self.log(f"extracted {len(wanted_payloads)} real TTF/OTF font payloads from bundle into fonts_root")
        return fonts_root

    def stage_font_atlas(self) -> None:
        entry = self._staged_entry("fonts/font_atlas_039.r8")
        atlas_lock = self.lock["font_atlas"]
        if self.args.font_atlas_dir:
            atlas_dir = Path(self.args.font_atlas_dir).resolve()
            page = atlas_dir / "font_atlas_039.r8"
            if not page.is_file():
                raise BuildError(f"font atlas page missing: {page}")
            data = page.read_bytes()
            origin = str(page)
            bake_source = "pre-baked --font-atlas-dir"
        else:
            if self.args.fonts_root:
                fonts_root = Path(self.args.fonts_root).resolve()
                bake_source = f"--fonts-root {fonts_root}"
            elif self.args.bundle_dir:
                fonts_root = self._extract_bundle_fonts()
                bake_source = "fonts extracted from --bundle-dir"
            else:
                raise BuildError(
                    "one of --font-atlas-dir, --fonts-root or --bundle-dir is required for the font atlas"
                )
            pages_dir = self.scratch / "font_atlas"
            bake_log = self.out_dir / "font-atlas-bake.log"
            proc = self.run(
                [
                    sys.executable,
                    str(BAKE_FONT_ATLAS),
                    "--fonts-root",
                    str(fonts_root),
                    "--manifest",
                    str(DEFAULT_FONT_MANIFEST),
                    "--corpus",
                    str(DEFAULT_FONT_CORPUS),
                    "--manifest-out",
                    str(self.scratch / "font_atlas_manifest.json"),
                    "--fragment-out",
                    str(self.scratch / "font_atlas_fragment.json"),
                    "--coverage-out",
                    str(self.scratch / "font_atlas_coverage.json"),
                    "--pages-dir",
                    str(pages_dir),
                    "--pixel-format",
                    "r8",
                    "--json",
                ],
                label="bake_font_atlas",
                log_path=bake_log,
            )
            bake_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            if bake_summary.get("manifest_sha256") != atlas_lock["manifest_sha256"]:
                raise BuildError(
                    "re-baked font atlas manifest does not match committed manifest: "
                    f"sha256={bake_summary.get('manifest_sha256')} expected={atlas_lock['manifest_sha256']}"
                )
            if bake_summary.get("page_bytes") != 47 * 1024 * 1024:
                raise BuildError(f"unexpected font atlas page bytes: {bake_summary.get('page_bytes')}")
            page = pages_dir / "font_atlas_039.r8"
            data = page.read_bytes()
            origin = str(page)
            self.log(
                f"font atlas baked: pages={bake_summary.get('pages')} glyphs={bake_summary.get('glyph_records')} "
                f"manifest_sha256={bake_summary.get('manifest_sha256')} (matches committed manifest)"
            )
        self._verify_locked_bytes(entry, data, origin)
        dest = self.out_dir / "app0" / "assets" / entry["rel_path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        self._record_asset(entry, data, dest, detail=f"atlas bake source: {bake_source}")

    def write_asset_log(self) -> None:
        lines = ["gnm-2d-sample asset verification (against assets.lock.json)"]
        for rec in self.asset_results:
            lines.append(
                f"{rec['rel_path']}: bytes={rec['bytes']} sha256={rec['sha256']} "
                f"fnv1a64={rec['fnv1a64']} format={rec['gnm_format']} {rec['detail']}".rstrip()
            )
        lines.append(f"verified_assets={len(self.asset_results)}")
        (self.out_dir / "asset-verify.log").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # -- build -----------------------------------------------------------
    def compile_link(self, elf: Path) -> None:
        obj = self.scratch / "main.o"
        self.run(
            [
                self.clangxx,
                "--target=x86_64-pc-freebsd12-elf",
                "-fPIC",
                "-funwind-tables",
                "-D_GNU_SOURCE",
                "-D__PS4__",
                "-D__ORBIS__",
                "-D__OPENORBIS__",
                f"-isysroot",
                str(self.openorbis),
                "-isystem",
                str(self.openorbis / "include" / "c++" / "v1"),
                "-isystem",
                str(self.openorbis / "include"),
                "-isystem",
                str(self.opengnm_include),
                "-I",
                str(self.scratch / "include"),
                "-O2",
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Wno-unused-parameter",
                "-c",
                str(SAMPLE_DIR / "src" / "main.cpp"),
                "-o",
                str(obj),
            ],
            label="clang++ main.cpp",
            log_path=self.out_dir / "compile.log",
        )
        self.check("object_built", obj.is_file() and obj.stat().st_size > 0, f"{obj.stat().st_size} bytes")
        self.run(
            [
                self.ld,
                str(obj),
                "-o",
                str(elf),
                "-m",
                "elf_x86_64",
                "-pie",
                f"--script={self.openorbis / 'link.x'}",
                "--eh-frame-hdr",
                f"-L{self.openorbis / 'lib'}",
                str(self.openorbis / "lib" / "crt1.o"),
                "-lc",
                "-lkernel",
                "-lc++",
                str(self.libopengnm),
                "-lSceGnmDriver",
                "-lSceVideoOut",
            ],
            label="ld.lld link",
            log_path=self.out_dir / "link.log",
        )
        self.check("elf_built", elf.is_file() and elf.stat().st_size > 0, f"{elf.stat().st_size} bytes")

    def verify_elf(self, elf: Path) -> None:
        magic = elf.read_bytes()[:4]
        self.check("elf_magic", magic == b"\x7fELF", magic.hex())
        header = self.run(
            [self.readelf, "-h", str(elf)],
            label="readelf -h",
            log_path=self.out_dir / "readelf-header.log",
        ).stdout
        (self.out_dir / f"{APP_NAME}.readelf-header.txt").write_text(header, encoding="utf-8")
        self.check("elf_class", "ELF64" in header, "ELF64")
        self.check("elf_machine", "X86-64" in header, "X86-64")
        self.check("elf_type", "DYN" in header, "DYN (PIE)")
        dynamic = self.run(
            [self.readelf, "-d", str(elf)],
            label="readelf -d",
            log_path=self.out_dir / "readelf-dynamic.log",
        ).stdout
        (self.out_dir / f"{APP_NAME}.readelf-dynamic.txt").write_text(dynamic, encoding="utf-8")
        for soname in REQUIRED_SONAMES:
            self.check(f"needed_{soname}", f"NEEDED" in dynamic and f"[{soname}]" in dynamic, soname)
        dynsyms = self.run(
            [self.readelf, "--dyn-syms", "-W", str(elf)],
            label="readelf --dyn-syms",
            log_path=self.out_dir / "readelf-dynsyms.log",
        ).stdout
        (self.out_dir / f"{APP_NAME}.readelf-dynsyms.txt").write_text(dynsyms, encoding="utf-8")
        imports = set()
        for line in dynsyms.splitlines():
            if " UND " not in line:
                continue
            parts = line.split()
            if not parts:
                continue
            name = parts[-1]
            if name != "UND":
                imports.add(name)
        sorted_imports = sorted(imports)
        (self.out_dir / f"{APP_NAME}.imports.txt").write_text(
            "\n".join(sorted_imports) + "\n", encoding="utf-8"
        )
        sce_imports = [s for s in sorted_imports if s.startswith("sce")]
        self.log(f"imports: {len(sorted_imports)} total, {len(sce_imports)} sce*")
        self.check("import_count", len(sce_imports) >= 30, f"{len(sce_imports)} sce* imports")
        missing = [sym for sym in REQUIRED_IMPORTS if sym not in imports]
        self.check("required_imports", not missing, ", ".join(REQUIRED_IMPORTS) if not missing else f"missing {missing}")
        data = elf.read_bytes()
        missing_markers = [m.decode() for m in REQUIRED_ELF_MARKERS if m not in data]
        self.check(
            "elf_markers",
            not missing_markers,
            f"{len(REQUIRED_ELF_MARKERS)} markers present" if not missing_markers else f"missing {missing_markers}",
        )

    def make_fself(self, elf: Path) -> tuple[Path, Path]:
        oelf = self.out_dir / f"{APP_NAME}.oelf"
        eboot = self.out_dir / f"{APP_NAME}.eboot.bin"
        env = {"OO_PS4_TOOLCHAIN": str(self.openorbis)}
        self.run(
            [
                self.create_fself,
                f"-in={elf}",
                f"-out={oelf}",
                f"-eboot={eboot}",
                "--paid",
                "0x3800000000000011",
            ],
            label="create-fself",
            log_path=self.out_dir / "create-fself.log",
            env=env,
        )
        self.check("oelf_magic", oelf.is_file() and oelf.read_bytes()[:4] == b"\x7fELF")
        self.check(
            "eboot_magic",
            eboot.is_file() and eboot.read_bytes()[:4] == bytes.fromhex("4f153d1d"),
            "4f153d1d",
        )
        ro = self.run(
            [self.readoelf, "-h", str(oelf)],
            label="readoelf -h",
            log_path=self.out_dir / "readoelf-header.log",
            env=env,
        ).stdout
        (self.out_dir / f"{APP_NAME}.oelf-header.txt").write_text(ro, encoding="utf-8")
        self.check("oelf_sce_executable", "SCE Executable" in ro)
        self.check("oelf_machine", "EM_X86_64" in ro)
        return oelf, eboot

    def verify_pkg(self) -> Path:
        content_id = CONTENT_ID
        pkg = self.out_dir / f"{content_id}.pkg"
        self.check("pkg_exists", pkg.is_file() and pkg.stat().st_size > 0, str(pkg))
        self.check("pkg_magic", pkg.read_bytes()[:4] == bytes.fromhex("7f434e54"), "7f434e54")
        log_path = self.out_dir / "pkg-build.txt"
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        ok_count = log_text.count("[OK]")
        self.check("pkg_validate_ok_checks", ok_count == EXPECTED_PKG_OK_CHECKS, f"{ok_count} [OK]")
        self.check("pkg_validate_no_fail", "[FAIL]" not in log_text)
        return pkg

    def package_fake_pkg(self, eboot: Path) -> None:
        stage = self.scratch / "pkg_stage"
        if stage.exists():
            shutil.rmtree(stage)
        (stage / "sce_sys" / "about").mkdir(parents=True, exist_ok=True)
        (stage / "sce_module").mkdir(parents=True, exist_ok=True)
        shutil.copytree(self.out_dir / "app0" / "assets", stage / "assets")
        shutil.copyfile(eboot, stage / "eboot.bin")
        shutil.copyfile(
            self.openorbis / "samples" / "hello_world" / "sce_sys" / "about" / "right.sprx",
            stage / "sce_sys" / "about" / "right.sprx",
        )
        shutil.copyfile(
            self.openorbis / "samples" / "hello_world" / "sce_module" / "libc.prx",
            stage / "sce_module" / "libc.prx",
        )
        shutil.copyfile(
            self.openorbis / "samples" / "hello_world" / "sce_module" / "libSceFios2.prx",
            stage / "sce_module" / "libSceFios2.prx",
        )
        # Deterministic package icon (procedural; never game artwork).
        log = self.out_dir / "pkg-build.txt"
        if log.exists():
            log.unlink()
        self.run(
            [sys.executable, str(MAKE_ICON), "--out", str(stage / "sce_sys" / "icon0.png")],
            label="make_ps4_icon",
            log_path=self.out_dir / "icon.log",
        )
        env = {
            "OO_PS4_TOOLCHAIN": str(self.openorbis),
            "DOTNET_ROLL_FORWARD": os.environ.get("DOTNET_ROLL_FORWARD", "Major"),
            "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": os.environ.get(
                "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1"
            ),
        }
        meta = [
            "--toolchain",
            str(self.openorbis),
            "--title-id",
            TITLE_ID,
            "--content-id",
            CONTENT_ID,
            "--title",
            TITLE,
            "--version",
            "1.00",
        ]
        gp4_path = stage / "pkg.gp4"
        # Use the repo packaging helpers for SFO + GP4 (they also patch the
        # OpenOrbis v0.5.4 create-gp4 <rootdir> bug for nested asset dirs),
        # pin the GP4 volume timestamp, then run PkgTool.Core directly so the
        # resulting fake PKG is byte-identical across rebuilds.
        self.run(
            [sys.executable, str(BUILD_PKG), "sfo", "--staging", str(stage), *meta],
            label="build_pkg.py sfo",
            log_path=log,
            env=env,
        )
        self.run(
            [
                sys.executable,
                str(BUILD_PKG),
                "gp4",
                "--staging",
                str(stage),
                "--gp4",
                str(gp4_path),
                *meta,
            ],
            label="build_pkg.py gp4",
            log_path=log,
            env=env,
        )
        text = gp4_path.read_text(encoding="utf-8")
        patched, count = re.subn(
            r"<volume_ts>[^<]*</volume_ts>",
            f"<volume_ts>{GP4_VOLUME_TS}</volume_ts>",
            text,
            count=1,
        )
        if count != 1:
            raise BuildError(f"cannot pin <volume_ts> in {gp4_path}")
        gp4_path.write_text(patched, encoding="utf-8", newline="\n")
        self.log(f"pinned GP4 volume_ts={GP4_VOLUME_TS}")
        cdir = "windows" if os.name == "nt" else "linux"
        pkgtool = self.openorbis / "bin" / cdir / ("PkgTool.Core.exe" if os.name == "nt" else "PkgTool.Core")
        self.run(
            [str(pkgtool), "pkg_build", str(gp4_path), str(self.out_dir)],
            label="PkgTool.Core pkg_build",
            log_path=log,
            env=env,
            cwd=stage,
        )
        pkg_path = self.out_dir / f"{CONTENT_ID}.pkg"
        self.run(
            [str(pkgtool), "pkg_validate", str(pkg_path)],
            label="PkgTool.Core pkg_validate",
            log_path=log,
            env=env,
            cwd=stage,
        )
        self.log("fake PKG built: " + CONTENT_ID)

    # -- outputs ---------------------------------------------------------
    def record_artifacts(self) -> None:
        for root, dirs, files in os.walk(self.out_dir):
            dirs[:] = sorted(d for d in dirs if d != ".scratch")
            for name in files:
                path = Path(root) / name
                rel = str(path.relative_to(self.out_dir)).replace("\\", "/")
                if rel in ("SHA256SUMS.txt", "run-manifest.json", "build-info.txt"):
                    continue
                self.artifacts[rel] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}

    def write_sums(self) -> None:
        files = []
        for root, dirs, names in os.walk(self.out_dir):
            dirs[:] = sorted(d for d in dirs if d != ".scratch")
            for name in names:
                path = Path(root) / name
                rel = str(path.relative_to(self.out_dir)).replace("\\", "/")
                if rel == "SHA256SUMS.txt":
                    continue
                files.append(rel)
        files.sort()
        lines = [f"{sha256_file(self.out_dir / rel)}  {rel}" for rel in files]
        (self.out_dir / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def write_build_info(self) -> None:
        g = self.glyph_summary
        files = {
            "elf": self.out_dir / f"{APP_NAME}.elf",
            "oelf": self.out_dir / f"{APP_NAME}.oelf",
            "eboot": self.out_dir / f"{APP_NAME}.eboot.bin",
            "pkg": self.out_dir / f"{CONTENT_ID}.pkg",
        }
        psbc_path = Path(self.psbc)
        imports_path = self.out_dir / f"{APP_NAME}.imports.txt"
        imports = imports_path.read_text(encoding="utf-8").splitlines() if imports_path.is_file() else []
        run_id = (
            os.environ.get("GITHUB_RUN_ID")
            or os.environ.get("BUILD_RUN_ID")
            or "local"
        )
        lines = [
            "status=ok",
            f"run_id={run_id}",
            "profile=p60-ps4-gnm-2d-sample",
            f"title_id={TITLE_ID}",
            f"content_id={CONTENT_ID}",
            "title=" + TITLE,
            f"host={platform.platform()} ({platform.machine()})",
            f"python={platform.python_version()}",
            f"compiler={self.tool_versions.get('clangxx', '')}",
            f"linker={self.tool_versions.get('ld', '')}",
            f"glslang={self.tool_versions.get('glslang', '')}",
            f"psbc_sha256={self.tool_versions.get('psbc_sha256', '')}",
            f"libopengnm_sha256={self.tool_versions.get('libopengnm_sha256', '')}",
            f"openorbis_root={self.openorbis}",
            f"shader_target={self.args.shader_target}",
            f"shaders={len(self.shader_manifest.get('shaders', []))}",
            "shader_manifest=shader-manifest.json",
            "shaders_console_path=/app0/assets/shaders",
        ]
        for entry in self.shader_manifest.get("shaders", []):
            key = "shader_" + entry["file"].replace(".", "_")
            lines.append(f"{key}_bytes={entry['size']}")
            lines.append(f"{key}_sha256={entry['sha256']}")
            lines.append(f"{key}_crc32={entry['crc32']}")
        for idx, rec in enumerate(self.asset_results):
            lines.append(f"asset_{idx}_path={rec['rel_path']}")
            lines.append(f"asset_{idx}_bytes={rec['bytes']}")
            lines.append(f"asset_{idx}_sha256={rec['sha256']}")
            lines.append(f"asset_{idx}_fnv1a64={rec['fnv1a64']}")
            lines.append(f"asset_{idx}_format={rec['gnm_format']}")
        lines.extend(
            [
                f"assets_verified={len(self.asset_results)}",
                "assets_console_path=/app0/assets",
                f"text_runs={len(g.get('text_runs', []))}",
                f"glyph_records={g.get('total_glyph_records', 0)}",
                f"glyph_header_sha256={g.get('header_sha256', '')}",
                f"font_atlas_manifest_sha256={g.get('manifest_sha256', '')}",
                f"assets_lock_sha256={g.get('assets_lock_sha256', '')}",
            ]
        )
        for key, path in files.items():
            if path.is_file():
                lines.append(f"{APP_NAME}_{key}_bytes={path.stat().st_size}")
                lines.append(f"{APP_NAME}_{key}_sha256={sha256_file(path)}")
            else:
                lines.append(f"{APP_NAME}_{key}_skipped=1")
        lines.extend(
            [
                f"{APP_NAME}_imports={len(imports)}",
                f"{APP_NAME}_sce_imports={sum(1 for s in imports if s.startswith('sce'))}",
                f"fake_pkg_validate_ok_checks={EXPECTED_PKG_OK_CHECKS if files['pkg'].is_file() else 0}",
                f"fake_pkg={CONTENT_ID}.pkg" if files["pkg"].is_file() else "fake_pkg_skipped=1",
                "console_run_pending=1",
                "console_run_status=pending (no PS4 hardware in build environment; run on console per docs/ps4/gnm_2d_spike.md)",
            ]
        )
        (self.out_dir / "build-info.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def write_run_manifest(self) -> None:
        info_path = self.out_dir / "build-info.txt"
        info: dict[str, str] = {}
        for line in info_path.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                info[k] = v
        run_id = (
            os.environ.get("GITHUB_RUN_ID") or os.environ.get("BUILD_RUN_ID") or "local"
        )
        manifest = {
            "schema": "dg.ps4-gnm-2d-sample-run/1",
            "run_id": run_id,
            "ci": {
                "github_run_id": os.environ.get("GITHUB_RUN_ID", ""),
                "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT", ""),
                "github_sha": os.environ.get("GITHUB_SHA", ""),
                "github_ref": os.environ.get("GITHUB_REF", ""),
                "workflow": os.environ.get("GITHUB_WORKFLOW", ""),
            },
            "title_id": TITLE_ID,
            "content_id": CONTENT_ID,
            "title": TITLE,
            "toolchain": self.tool_versions,
            "openorbis_root": str(self.openorbis),
            "shader_target": self.args.shader_target,
            "shaders": self.shader_manifest.get("shaders", []),
            "assets_lock_sha256": self.glyph_summary.get("assets_lock_sha256", ""),
            "staged_assets": self.asset_results,
            "font_atlas": {
                "manifest_sha256": self.glyph_summary.get("manifest_sha256", ""),
                "page_index": self.glyph_summary.get("atlas_page"),
                "page_file": self.glyph_summary.get("atlas_page_file"),
                "page_sha256": self.glyph_summary.get("atlas_page_sha256"),
            },
            "glyphs": self.glyph_summary,
            "artifacts": self.artifacts,
            "checks": self.checks,
            "console": {
                "status": "pending",
                "reason": "no PS4 hardware in build environment",
                "expected_marker": "gnm-2d-sample: RESULT PASS",
                "runbook": "docs/ps4/gnm_2d_spike.md",
                "package": f"{CONTENT_ID}.pkg",
            },
            "build_info": info,
        }
        (self.out_dir / "run-manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    # -- driver ----------------------------------------------------------
    def build_all(self) -> int:
        a = self.args
        self.prepare_dirs()
        self.resolve_tools()
        self.stage_0_tools()
        self.generate_glyph_header()
        self.compile_shaders()
        self.stage_textures()
        self.stage_font_atlas()
        self.write_asset_log()
        elf = self.out_dir / f"{APP_NAME}.elf"
        self.compile_link(elf)
        self.verify_elf(elf)
        self.make_fself(elf)
        if not a.skip_pkg:
            self.package_fake_pkg(self.out_dir / f"{APP_NAME}.eboot.bin")
            self.verify_pkg()
        self.write_build_info()
        self.record_artifacts()
        self.write_run_manifest()
        self.write_sums()
        if not a.keep_scratch:
            shutil.rmtree(self.scratch, ignore_errors=True)
        self.log(f"artifacts written to {self.out_dir}")
        self.log("PASS (cross-compiled + package-verified; console execution pending on PS4 hardware)")
        return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", type=Path, required=True, help="artifact output directory (recreated)")
    parser.add_argument("--scratch-dir", type=Path, default=None, help="scratch directory (default temp dir)")
    parser.add_argument("--openorbis", default=None, help="OpenOrbis toolchain root (or $OO_PS4_TOOLCHAIN)")
    parser.add_argument("--glslang", default=None, help="glslang CLI (or $GLSLANG_VALIDATOR)")
    parser.add_argument("--psbc", default=None, help="opengnm-psbc binary (or $PSBC)")
    parser.add_argument("--opengnm-include", default=None, help="OpenGNM include dir (or $OPENGNM_INCLUDE)")
    parser.add_argument("--libopengnm", default=None, help="Orbis libopengnm.a (or $LIBOPENGNM)")
    parser.add_argument("--clangxx", default=None, help="clang++ (or $PS4_CXX)")
    parser.add_argument("--ld", default=None, help="ld.lld (or $PS4_LD)")
    parser.add_argument("--readelf", default=None, help="readelf (or $PS4_READELF)")
    parser.add_argument("--create-fself", default=None, help="create-fself override")
    parser.add_argument("--readoelf", default=None, help="readoelf override")
    parser.add_argument("--bundle-dir", default=None, help="bundle-uniform720-v1 dir (manifest + dgpack files)")
    parser.add_argument("--ui-raw-dir", default=None, help="pre-extracted UI raw texture tree (instead of bundle)")
    parser.add_argument("--fonts-root", default=None, help="pre-extracted fonts root for bake_font_atlas.py")
    parser.add_argument("--font-atlas-dir", default=None, help="pre-baked font atlas pages dir (skips bake)")
    parser.add_argument("--shader-target", choices=("base", "neo"), default="base")
    parser.add_argument("--skip-pkg", action="store_true", help="skip fake PKG packaging (debug)")
    parser.add_argument("--keep-scratch", action="store_true", help="keep the scratch directory")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    builder = Builder(args)
    try:
        return builder.build_all()
    except (BuildError, OSError, KeyError, ValueError, dgpack.DgpackError) as exc:
        print(f"[gnm-2d-sample] BUILD FAILED: {exc}", file=sys.stderr, flush=True)
        try:
            if args.out_dir.exists():
                (args.out_dir / "build-info.txt").write_text(
                    f"status=failed\nerror={str(exc).splitlines()[0]}\nhost={platform.platform()}\n",
                    encoding="utf-8",
                )
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
