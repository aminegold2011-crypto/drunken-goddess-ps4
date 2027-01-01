#!/usr/bin/env python3
"""p95 helper agent-11: static audio playback wiring audit (fail-closed).

Checks whether the PS4 runtime (src/ps4_app + the shipped PS4 ELF) actually
connects the recovered cue manifest / audio packs to an audible output path:

  * clips/streams are supplied to the cue asset provider
  * the CueController's rendered PCM is consumed (renderFloat/renderInt16)
  * cue events are consumed (not discarded)
  * the Ps4AudioRuntime mixer receives voices (addOneShot/addStreaming)
  * the final ELF links the real audio service / asset-registry provider
    (dg::audio::AudioService, AssetRegistryCueAssetProvider, WavCueAssetProvider,
     dg::app::AppAudio) and references audio pack / asset-id strings
  * (artifact sanity) ELF has no host C:/ or Program Files path tokens and has
    the single clean /app0/assets/shaders default; cue manifest path is present

Exit 0 iff every playback wiring assertion holds (fully wired).  Exit 1 means a
static audio wiring gap exists and prints the failing checks.  Read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()


def _find_repo_root() -> Path:
    for cand in [_HERE.parent, *_HERE.parents]:
        if (cand / "src" / "ps4_app" / "runtime_engine.cpp").is_file():
            return cand
    return _HERE.parents[3] if len(_HERE.parents) > 3 else _HERE.parent


CHECKS: list[dict[str, Any]] = []


def check(group: str, name: str, ok: bool, detail: Any = "") -> bool:
    CHECKS.append({"group": group, "name": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def source_files(ps4_app: Path) -> list[Path]:
    out: list[Path] = []
    for ext in ("*.cpp", "*.hpp", "*.h", "*.cc"):
        for p in sorted(ps4_app.rglob(ext)):
            if "tests" in p.parts:
                continue
            out.append(p)
    return out


def scan_files(files: list[Path], root: Path, pattern: re.Pattern[str]) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                hits.append({"file": str(p.relative_to(root)).replace("\\", "/"), "line": i, "text": line.strip()[:200]})
    return hits


def run_nm(elf: Path, nm: str | None) -> list[str]:
    exe = nm
    if not exe:
        for cand in (
            r"C:\Program Files\LLVM\bin\llvm-nm.exe",
            "llvm-nm",
            "nm",
        ):
            try:
                subprocess.run([cand, "--version"], capture_output=True, timeout=15, check=True)
                exe = cand
                break
            except Exception:  # noqa: BLE001
                continue
    if not exe:
        return []
    proc = subprocess.run([exe, "--defined-only", "--demangle", str(elf)], capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        return []
    return proc.stdout.splitlines()


def count_syms(lines: list[str], needle: str) -> int:
    return sum(1 for ln in lines if needle in ln)


def count_bytes(data: bytes, needle: bytes) -> int:
    return data.count(needle)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit PS4 audio playback wiring (source + ELF).")
    ap.add_argument("--repo", default=str(_find_repo_root()))
    ap.add_argument("--elf", required=True)
    ap.add_argument("--nm", help="llvm-nm executable path (auto-detected when omitted)")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    ps4_app = repo / "src" / "ps4_app"
    elf = Path(args.elf)
    ev: dict[str, Any] = {"repo": str(repo), "elf": {"path": str(elf)}}

    # ------------------------------------------------------------ source scan
    files = source_files(ps4_app)
    ev["source_files_scanned"] = len(files)

    provider_hits = scan_files(
        files, repo,
        re.compile(r"putClip|putStreamClip|putStreamFactory|AssetRegistryCueAssetProvider|WavCueAssetProvider"),
    )
    render_hits = scan_files(files, repo, re.compile(r"cue_controller\.(renderFloat|renderInt16)\b"))
    voice_hits = scan_files(
        files, repo, re.compile(r"(?:impl_->mixer|mixer)[.>]*add(?:OneShot|Streaming)\b|addOneShot\(|addStreaming\("),
    )
    take_hits = scan_files(files, repo, re.compile(r"takeEvents\(\)"))
    discard_hits = scan_files(files, repo, re.compile(r"\(void\)\s*cue_events\b"))
    discard_only = discard_hits

    internal_provider = scan_files(files, repo, re.compile(r"MemoryCueAssetProvider"))
    manifest_hits = scan_files(files, repo, re.compile(r"audio_cue_manifest\.json"))
    audio_init_hits = scan_files(files, repo, re.compile(r"cue_controller\.init\("))

    ev["source"] = {
        "provider_supply_hits": provider_hits[:10],
        "cue_render_hits": render_hits[:10],
        "take_events_hits": take_hits[:10],
        "discarded_cue_events_hits": discard_only[:10],
        "ps4_mixer_voice_hits": voice_hits[:10],
        "memory_provider_hits": internal_provider[:10],
        "cue_manifest_path_hits": manifest_hits[:10],
        "cue_controller_init_hits": audio_init_hits[:10],
    }

    check("source", "ps4_app_supplies_clips_or_uses_real_provider", bool(provider_hits),
          provider_hits[:3] or "no putClip/putStreamClip/putStreamFactory/AssetRegistryCueAssetProvider/WavCueAssetProvider use in src/ps4_app")
    check("source", "ps4_app_renders_cue_controller", bool(render_hits),
          render_hits[:3] or "CueController::renderFloat/renderInt16 never called in src/ps4_app")
    check("source", "ps4_app_consumes_cue_events", bool(take_hits) and not discard_only,
          {"takeEvents": take_hits[:3], "discarded": discard_only[:3]})
    check("source", "ps4_mixer_receives_voices", bool(voice_hits),
          voice_hits[:3] or "no addOneShot/addStreaming in src/ps4_app")
    check("source", "cue_controller_initialized_with_empty_memory_provider",
          bool(audio_init_hits) and bool(internal_provider),
          {"init": audio_init_hits[:2], "provider": internal_provider[:2]})
    check("source", "cue_manifest_path_present", bool(manifest_hits), manifest_hits[:2])

    # --------------------------------------------------------------- ELF scan
    if not elf.is_file():
        check("elf", "elf_exists", False, str(elf))
    else:
        data = elf.read_bytes()
        ev["elf"].update({
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "strings": {},
            "symbols": {},
        })
        strings = {
            "host_c_slash": b"C:/",
            "host_c_backslash": b"C:\\",
            "program_files": b"Program Files",
            "app0_shader_dir": b"/app0/assets/shaders",
            "audio_pack_dir": b"assets/packs/audio",
            "bgm_asset_id": b"audio/bgm",
            "cue_manifest_path": b"data/audio/audio_cue_manifest.json",
            "asset_manifest": b"assets/manifest",
        }
        for k, needle in strings.items():
            ev["elf"]["strings"][k] = count_bytes(data, needle)

        nm_lines = run_nm(elf, args.nm)
        ev["elf"]["symbol_lines"] = len(nm_lines)
        sym_names = {
            "dg_audio_AudioService": "dg::audio::AudioService",
            "AssetRegistryCueAssetProvider": "AssetRegistryCueAssetProvider",
            "WavCueAssetProvider": "WavCueAssetProvider",
            "dg_app_AppAudio": "dg::app::AppAudio",
            "MemoryCueAssetProvider_putClip": "MemoryCueAssetProvider::putClip",
            "Ps4AudioRuntime": "Ps4AudioRuntime",
            "CueController": "CueController",
            "RuntimeEngine": "RuntimeEngine",
        }
        for k, needle in sym_names.items():
            ev["elf"]["symbols"][k] = count_syms(nm_lines, needle)

        s = ev["elf"]["strings"]
        y = ev["elf"]["symbols"]
        check("elf", "elf_no_host_c_paths", s["host_c_slash"] == 0 and s["host_c_backslash"] == 0,
              {"c_slash": s["host_c_slash"], "c_backslash": s["host_c_backslash"]})
        check("elf", "elf_no_program_files_token", s["program_files"] == 0, s["program_files"])
        check("elf", "elf_single_app0_shader_dir", s["app0_shader_dir"] == 1, s["app0_shader_dir"])
        check("elf", "elf_cue_manifest_path_present", s["cue_manifest_path"] >= 1, s["cue_manifest_path"])
        check("elf", "elf_links_real_audio_service", y["dg_audio_AudioService"] > 0, y["dg_audio_AudioService"])
        check("elf", "elf_links_asset_registry_audio_provider", y["AssetRegistryCueAssetProvider"] > 0, y["AssetRegistryCueAssetProvider"])
        check("elf", "elf_links_wav_provider", y["WavCueAssetProvider"] > 0, y["WavCueAssetProvider"])
        check("elf", "elf_links_app_audio", y["dg_app_AppAudio"] > 0, y["dg_app_AppAudio"])
        check("elf", "elf_references_audio_pack_dir", s["audio_pack_dir"] > 0, s["audio_pack_dir"])
        check("elf", "elf_references_bgm_asset_ids", s["bgm_asset_id"] > 0, s["bgm_asset_id"])

    failed = [c for c in CHECKS if not c["ok"]]
    wiring_failures = [c for c in failed if c["group"] in ("source", "elf") and not c["name"].startswith("elf_no_host")
                       and c["name"] not in ("elf_no_program_files_token", "elf_single_app0_shader_dir")]
    sane_failures = [c for c in failed if c not in wiring_failures]
    wired = not failed
    result = {
        "schema": "dg.p95.agent11.audio-wiring-audit/1",
        "verdict": "WIRED" if wired else "AUDIO_WIRING_GAP",
        "wired": wired,
        "checks_total": len(CHECKS),
        "checks_passed": len(CHECKS) - len(failed),
        "checks_failed": len(failed),
        "wiring_gap_checks": len(wiring_failures),
        "artifact_sanity_checks": len(sane_failures),
        "failures": failed,
        "checks": CHECKS,
        "evidence": ev,
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"RESULT: {'PASS' if wired else 'GAP'} verdict={result['verdict']} checks={result['checks_total']} "
          f"passed={result['checks_passed']} failed={result['checks_failed']} "
          f"elf={ev.get('elf', {}).get('sha256', '?')[:12]}")
    for c in failed:
        print(f"  FAIL [{c['group']}] {c['name']}: {c['detail']}")
    return 0 if wired else 1


if __name__ == "__main__":
    raise SystemExit(main())
