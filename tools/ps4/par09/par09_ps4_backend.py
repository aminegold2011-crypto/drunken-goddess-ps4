#!/usr/bin/env python3
"""par09 P09-C support: PS4 decode backend audit of canonical vs successor builds.

The candidate availability function in src/video/ps4_decode_hook.cpp embeds BOTH
the ON and OFF descriptive strings regardless of compile flags, so those strings
are NOT evidence of a compiled decoder.  Compile-time presence is proven by the
decoder's own hook/library symbols which only exist when the hook is built:
  OpenH264 ON-only: ps4-openh264-software-decode, CWelsDecoder, WelsRequestMem,
                    WelsDecodeMbCavlcBSlice, "OpenH264 decode hook: decoder produced only"
  FFmpeg  ON-only: ps4-ffmpeg-software-decode, avcodec_open2, avcodec_send_packet
This script hashes the PKG/ELF/eboot artifacts and counts those signatures.

Verdict semantics:
  PASS      all artifact/finding checks confirmed (canonical OpenH264 OFF,
            successor OpenH264 ON, FFmpeg hook OFF on both); PS4 console runtime
            playback itself remains PENDING (no PS4 hardware).
  MISMATCH  an expected artifact is missing or its pin does not match, so the
            audit could not confirm the expected build facts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ON_ONLY_OPENH264 = ["ps4-openh264-software-decode", "CWelsDecoder", "WelsRequestMem",
                    "WelsDecodeMbCavlcBSlice", "OpenH264 decode hook: decoder produced only"]
ON_ONLY_FFMPEG = ["ps4-ffmpeg-software-decode", "avcodec_open2", "avcodec_send_packet"]
UNCONDITIONAL_DIAGNOSTIC = ["OpenH264 v2.6.0 software decode hook",
                            "DG_VIDEO_ENABLE_OPENH264=OFF",
                            "FFmpeg software decode hook compiled in",
                            "ps4-decode-hook-unresolved"]
OTHER = ["prepared_movies_manifest.json", "a670e088"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def count_ascii(blob: bytes, pat: str) -> int:
    return blob.count(pat.encode("ascii"))


def stat_with_retry(path: Path, tries: int = 60, delay: float = 0.35):
    """Windows on this host intermittently returns ENOENT for stat on the multi-GB
    PKG hardlinks (observed flapping with PowerShell/Python); retry for ~20 s."""
    last = None
    for _ in range(tries):
        try:
            return path.stat()
        except OSError as exc:
            last = exc
            time.sleep(delay)
    raise last


def scan(path: Path) -> dict:
    try:
        st = stat_with_retry(path)
    except OSError as exc:
        return {"path": str(path), "exists": False, "stat_error": f"{type(exc).__name__}: {exc}"}
    patterns = ON_ONLY_OPENH264 + ON_ONLY_FFMPEG + UNCONDITIONAL_DIAGNOSTIC + OTHER
    pb = [(p, p.encode("ascii")) for p in patterns]
    maxlen = max(len(b) for _, b in pb)
    counts = {p: 0 for p, _ in pb}
    h = hashlib.sha256()
    size = 0
    head = b""
    tail = b""
    with path.open("rb") as f:
        while True:
            chunk = f.read(8 << 20)
            if not chunk:
                break
            if len(head) < 20:
                head = (head + chunk)[:20]
            h.update(chunk)
            size += len(chunk)
            window = tail + chunk
            for p, b in pb:
                counts[p] += window.count(b)
            tail = window[-(maxlen - 1):]
    digest = h.hexdigest()
    openh264_on = any(counts[p] > 0 for p in ON_ONLY_OPENH264)
    ffmpeg_on = any(counts[p] > 0 for p in ON_ONLY_FFMPEG)
    elf_magic = head[:4] == b"\x7fELF"
    e_machine = int.from_bytes(head[18:20], "little") if elf_magic and len(head) >= 20 else None
    return {
        "path": str(path), "exists": True, "bytes": size, "sha256": digest,
        "sha256_16": digest[:16], "stat_size": st.st_size,
        "elf_magic": elf_magic, "elf_machine": e_machine,
        "signature_counts": counts,
        "openh264_on_only_present": openh264_on,
        "ffmpeg_on_only_present": ffmpeg_on,
        "software_decoder_compiled": ("openh264" if openh264_on else None) or ("ffmpeg" if ffmpeg_on else None),
    }


def parse_sha256sums(path: Path) -> dict:
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split(" *", 1)
        if len(parts) == 2:
            out[parts[1].strip()] = parts[0].strip()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--canon-pkg", default=r"C:\dgps4-a4\work\p93_a4\canon\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    ap.add_argument("--canon-elf", default=r"C:\dgps4-a4\work\p93_a4\canon\drunken_goddess.elf")
    ap.add_argument("--canon-eboot", default=r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot\eboot.bin")
    ap.add_argument("--cand961-pkg", default=r"C:\dgps4-a4\work\p93_a4\cand961\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    ap.add_argument("--cand961-elf", default=r"C:\dgps4-a4\work\p93_a4\cand961\drunken_goddess.elf")
    ap.add_argument("--cand961-eboot", default=r"C:\dgps4-a4\work\p93_a4\cand961_extract\uroot\eboot.bin")
    ap.add_argument("--cand961-sums", default=r"C:\dgps4-a4\work\p93_a4\cand961\SHA256SUMS.txt")
    ap.add_argument("--out", default=r"C:\dgps4-a4\repo\reports\evidence\par09\par09_ps4_backend.json")
    args = ap.parse_args()

    artifacts = {}
    for label, p in (("canonical_pkg", args.canon_pkg), ("canonical_elf", args.canon_elf),
                     ("canonical_eboot", args.canon_eboot), ("cand961_pkg", args.cand961_pkg),
                     ("cand961_elf", args.cand961_elf), ("cand961_eboot", args.cand961_eboot)):
        artifacts[label] = scan(Path(p))

    checks = []

    def check(name: str, ok: bool, detail: str = "") -> bool:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    canon_pkg = artifacts["canonical_pkg"]
    cand_pkg = artifacts["cand961_pkg"]
    canon_eboot = artifacts["canonical_eboot"]
    canon_elf = artifacts["canonical_elf"]
    cand_elf = artifacts["cand961_elf"]
    cand_eboot = artifacts["cand961_eboot"]

    check("backend.canonical_pkg_sha256_pin_c1d9a22a",
          canon_pkg.get("exists") and canon_pkg.get("sha256", "").startswith("c1d9a22a29b881b2")
          and canon_pkg.get("bytes") == 2784952320,
          f"exists={canon_pkg.get('exists')} bytes={canon_pkg.get('bytes')} sha256={canon_pkg.get('sha256')}")
    check("backend.canonical_elf_and_eboot_pins",
          canon_elf.get("exists") and canon_eboot.get("exists")
          and canon_elf.get("sha256", "").startswith("a1b86d9f9535428e")
          and canon_eboot.get("sha256", "").startswith("38ff5b9ef7352b13"),
          f"elf={canon_elf.get('sha256_16')} eboot={canon_eboot.get('sha256_16')}")
    check("backend.canonical_has_no_compiled_software_decoder",
          canon_eboot.get("exists") and canon_elf.get("exists")
          and canon_eboot.get("software_decoder_compiled") is None
          and canon_elf.get("software_decoder_compiled") is None
          and canon_eboot.get("signature_counts", {}).get("CWelsDecoder", 0) == 0
          and not canon_elf.get("openh264_on_only_present") and not canon_eboot.get("openh264_on_only_present"),
          f"eboot_decoder={canon_eboot.get('software_decoder_compiled')} "
          f"elf_decoder={canon_elf.get('software_decoder_compiled')} "
          f"Wels=0? canonical eboot CWelsDecoder={canon_eboot.get('signature_counts', {}).get('CWelsDecoder')}")
    check("backend.cand961_has_openh264_compiled",
          cand_elf.get("software_decoder_compiled") == "openh264"
          and cand_eboot.get("software_decoder_compiled") == "openh264"
          and cand_elf.get("signature_counts", {}).get("CWelsDecoder", 0) > 0
          and cand_eboot.get("signature_counts", {}).get("CWelsDecoder", 0) > 0,
          f"elf decoder={cand_elf.get('software_decoder_compiled')} "
          f"CWelsDecoder={cand_elf.get('signature_counts', {}).get('CWelsDecoder')} "
          f"eboot decoder={cand_eboot.get('software_decoder_compiled')} "
          f"CWelsDecoder={cand_eboot.get('signature_counts', {}).get('CWelsDecoder')} "
          f"backendName={cand_elf.get('signature_counts', {}).get('ps4-openh264-software-decode')}")
    check("backend.both_builds_ffmpeg_hook_off",
          not canon_eboot.get("ffmpeg_on_only_present") and not canon_elf.get("ffmpeg_on_only_present")
          and not cand_elf.get("ffmpeg_on_only_present") and not cand_eboot.get("ffmpeg_on_only_present"),
          f"canon_ffmpeg={canon_eboot.get('signature_counts', {}).get('ps4-ffmpeg-software-decode')} "
          f"cand_ffmpeg={cand_elf.get('signature_counts', {}).get('ps4-ffmpeg-software-decode')}")
    cand_sums = parse_sha256sums(Path(args.cand961_sums))
    sums_pin = cand_sums.get("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    if cand_pkg.get("exists"):
        check("backend.cand961_pkg_sha256_961a4c82_present",
              cand_pkg.get("sha256", "").startswith("961a4c8220372669") and cand_pkg.get("bytes") == 2785411072,
              f"bytes={cand_pkg.get('bytes')} sha256={cand_pkg.get('sha256')}")
    else:
        check("backend.cand961_pkg_pin_from_sha256sums_metadata",
              sums_pin == "961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb",
              "cand961 PKG binary not staged on this RDP; SHA256SUMS.txt metadata pin "
              f"{sums_pin} (ELF/eboot binaries verified directly; PKG binary hash not recomputed here)")

    failed = [c for c in checks if not c["ok"]]
    verdict = "PASS" if not failed else "MISMATCH"
    console_status = {
        "canonical_release": (
            "PS4 video decode BLOCKED on canonical package c1d9a22a: canonical eboot 38ff5b9e / ELF a1b86d9f contain "
            "no compiled software decoder (OpenH264 OFF: 0 Wels symbols/backend; FFmpeg OFF: no hook symbols) and the "
            "hardware sceVideodec2/sceAvPlayer paths are disabled in this tree; host_av playback evidence does not "
            "transfer to this ELF. PS4 console runtime playback remains PENDING (no PS4 hardware)."
            if canon_elf.get("software_decoder_compiled") is None else
            "canonical ELF/eboot include a compiled software decoder; console playback still PENDING (no PS4 hardware)."),
        "cand961_successor": (
            "Successor extract cand961 (ELF 881542f9 / eboot 18424a6a) includes the OpenH264 v2.6.0 software decode "
            "hook (Wels symbols + ps4-openh264-software-decode present) so a software decode backend exists in the "
            "binary; PS4 console playback/decode remains PENDING (no PS4 hardware), host-engine playback is verified "
            "host-side only. Its PKG binary 961a4c82 is not staged locally; only its SHA256SUMS metadata pin was checked."
            if cand_elf.get("software_decoder_compiled") == "openh264" else
            "cand961 ELF/eboot do not show the OpenH264 backend symbols."),
    }
    out = {
        "row": "P09-C (PS4 decode backend sub-audit)",
        "verdict": verdict,
        "checks": checks,
        "summary": {"total": len(checks), "passed": len(checks) - len(failed), "failed": len(failed),
                    "failed_checks": failed},
        "artifact_roles": {
            "canonical_pkg": "canonical release PKG c1d9a22a (2,784,952,320 B) - hash verified locally by P09-D",
            "canonical_elf": "built PS4 ELF a1b86d9f staged beside canonical PKG",
            "canonical_eboot": "extracted /app0-equivalent uroot eboot.bin from canonical PKG (P09-D extract)",
            "cand961_pkg": "successor candidate PKG 961a4c82 (2,785,411,072 B) - binary not staged on agent-4 RDP",
            "cand961_elf": "built PS4 ELF 881542f9 beside cand961 PKG",
            "cand961_eboot": "extracted uroot eboot.bin from cand961 PKG",
        },
        "signature_policy": (
            "UNCONDITIONAL_DIAGNOSTIC strings are compiled into ps4_decode_hook.cpp for both ON and OFF builds and "
            "are NOT counted as decoder evidence; only ON-only decoder symbols (OpenH264 hook/Wels symbols, FFmpeg "
            "hook/avcodec symbols) prove a compiled decoder."),
        "console_status": console_status,
        "artifacts": artifacts,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"PS4 backend verdict={verdict} checks={len(checks) - len(failed)}/{len(checks)}")
    for label, a in artifacts.items():
        if not a.get("exists"):
            print(f"  {label}: MISSING {a.get('path')}")
            continue
        sc = a.get("signature_counts", {})
        print(f"  {label}: {a.get('bytes')} B sha256={a.get('sha256')} "
              f"decoder={a.get('software_decoder_compiled')} "
              f"Wels={sc.get('CWelsDecoder', 0)} "
              f"oh264Name={sc.get('ps4-openh264-software-decode', 0)} "
              f"ffmpegName={sc.get('ps4-ffmpeg-software-decode', 0)} "
              f"manifestRef={sc.get('prepared_movies_manifest.json', 0)}")
    for c in failed:
        print(f"  FAIL {c['check']}: {c['detail']}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
