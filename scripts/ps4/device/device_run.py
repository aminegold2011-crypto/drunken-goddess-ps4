#!/usr/bin/env python3
"""PS4 device-test run workflow: plan, run record, evidence evaluation, sign-off.

Subcommands:
  plan       Build a deterministic, network-free bring-up step plan for a
             console host and optional PKG/ELF artifacts (validates headers
             and prints SHA-256). Never opens a socket.
  init-run   Create an evidence run directory with run_record.json (all
             subsystems pending) and a generated checklist.md.
  evaluate   Evaluate the evidence collected in a run directory (telemetry or
             Klog logs, captures, test markers, evidence manifest), update
             run_record.json and report per-subsystem pass/fail/pending.
  signoff    Render a markdown release sign-off table from run_record.json.

Subsystem status semantics:
  pass     required evidence/markers are present and valid
  fail     relevant evidence is present but a criterion or marker failed
  pending  no evidence has been recorded yet (hardware step not executed)

No command in this script touches the network or the console. All hardware
operations are performed by the separate device helpers referenced by `plan`.

Exit codes:
  plan:       0 ok, 1 validation/usage error
  init-run:   0 created (or dry-run), 1 error
  evaluate:   0 overall pass, 3 pending (no failures), 2 any failure, 1 error
  signoff:    0 table rendered (with --strict: 0 pass, 3 pending, 2 fail), 1 error
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent


def write_text_lf(path: Path, text: str) -> None:
    """Write UTF-8 text with LF newlines (works on Python 3.9: no Path.write_text newline=)."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import evidence_manifest  # noqa: E402
import telemetry_check  # noqa: E402

RUN_SCHEMA = "dgps4.device_run.v1"
PLAN_SCHEMA = "dgps4.device_plan.v1"
DEFAULT_TITLE_ID = "DGOD00001"
DEFAULT_CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
DEFAULT_PKG_NAME = DEFAULT_CONTENT_ID + ".pkg"

SUBSYSTEM_ORDER = [
    "boot",
    "gnm_firstlight",
    "ui_2d",
    "audio",
    "video",
    "pad",
    "saves",
    "telemetry_fatal",
    "console_commands",
    "cleanup",
]

CRITERIA = {
    "boot": {
        "title": "Boot / startup milestones",
        "criteria": (
            "telemetry.log (or klog.log fallback) parses; required milestones present in order "
            "(skeleton: process_start, platform_ready, startup_complete; --full-startup also "
            "requires package_ready, title_ready, interactive_ready); seq/delta_ms consistent; "
            "no FATAL; no milestone budget violation."
        ),
        "evidence": "logs/telemetry.log or logs/klog.log",
    },
    "gnm_firstlight": {
        "title": "GNM first-light frame",
        "criteria": (
            "Klog/test log contains 'first-light: RESULT PASS' and at least one "
            "'first-light: frame N presented ... rejected=0' line; no 'first-light: ... failed' "
            "or 'stats check failed'; captures/gnm_firstlight.png|jpg is a valid image."
        ),
        "evidence": "logs/firstlight.log + captures/gnm_firstlight.png",
    },
    "ui_2d": {
        "title": "2D UI first render",
        "criteria": (
            "Log contains 'ui_2d: RESULT PASS' (evidence contract for the device UI harness) and "
            "captures/ui_2d.png|jpg is a valid image; no 'ui_2d: RESULT FAIL'."
        ),
        "evidence": "logs/*.log + captures/ui_2d.png",
    },
    "audio": {
        "title": "AudioOut 48 kHz stereo output",
        "criteria": (
            "Log/telemetry contains open=true, running=true, sampleRate=48000, channels=2, "
            "deviceErrors=0 and no non-zero deviceErrors or 'audio: RESULT FAIL'."
        ),
        "evidence": "logs/*.log",
    },
    "video": {
        "title": "Video playback (720p H.264/AAC + VideoOut)",
        "criteria": (
            "Log contains 'video: RESULT PASS' and a valid video capture "
            "(captures/video*.png|jpg|mp4|webm|mkv); no 'video: RESULT FAIL'."
        ),
        "evidence": "logs/*.log + captures/video*",
    },
    "pad": {
        "title": "DualShock 4 input mapping",
        "criteria": (
            "Log contains 'pad: RESULT PASS' after physical mapping checks "
            "(Cross=Confirm, Circle=Cancel, D-pad, L1/R1, OPTIONS, sticks); no 'pad: RESULT FAIL'."
        ),
        "evidence": "logs/*.log",
    },
    "saves": {
        "title": "Save/load round-trip and recovery",
        "criteria": (
            "Log contains 'saves: RESULT PASS' (or 'save: RESULT PASS'); no "
            "'saves: RESULT FAIL' / 'save: ... failed'."
        ),
        "evidence": "logs/*.log",
    },
    "telemetry_fatal": {
        "title": "Telemetry integrity and fatal path",
        "criteria": (
            "Telemetry log parses, zero FATAL records, no milestone/frame budget violations, "
            "MEMORY_TOTAL peak <= 2496 MiB and category peaks within caps; if fatal_injection.log "
            "is present it must contain '[FATAL] crash: FATAL message='."
        ),
        "evidence": "logs/telemetry.log + optional logs/fatal_injection.log",
    },
    "console_commands": {
        "title": "On-console CLI commands",
        "criteria": (
            "Log contains 'console_commands: RESULT PASS' after running --version, --help, "
            "--self-test, --telemetry-file PATH, --no-telemetry and --log-file PATH on the console; "
            "no 'console_commands: RESULT FAIL'."
        ),
        "evidence": "logs/console_commands.log",
    },
    "cleanup": {
        "title": "Console and workstation cleanup",
        "criteria": (
            "Log contains 'cleanup: RESULT PASS' after removing /data/pkg/<pkg>, staging files, "
            "closing captures and leaving the console at XMB with no background upload; no "
            "'cleanup: RESULT FAIL'."
        ),
        "evidence": "logs/cleanup.log",
    },
}

CAPTURE_EXTS = {".png", ".jpg", ".jpeg", ".mp4", ".webm", ".mkv", ".mov"}
TEXT_EXTS = {".log", ".txt"}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_host(host: str) -> str:
    host = host.strip()
    if (
        not host
        or any(ch.isspace() for ch in host)
        or "://" in host
        or "/" in host
        or "\\" in host
    ):
        raise ValueError("host must be a bare IP address or hostname (no scheme, spaces, or path)")
    return host


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_MAX_DIM = 16384
_PNG_MAX_IMAGE_BYTES = 128 * 1024 * 1024
_PNG_MAX_DECODED_BYTES = 256 * 1024 * 1024
_PNG_BIT_DEPTHS = {
    0: (1, 2, 4, 8, 16),
    2: (8, 16),
    3: (1, 2, 4, 8),
    4: (8, 16),
    6: (8, 16),
}
_PNG_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
_JPEG_SOF_MARKERS = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)


def _png_status(data: bytes) -> tuple[bool, str]:
    if not data.startswith(_PNG_SIGNATURE):
        return False, "png magic"
    pos = 8
    width = height = 0
    color_type = 0
    bit_depth = 0
    interlace = 0
    seen_ihdr = seen_idat = seen_iend = False
    idat_parts: list[bytes] = []
    total = len(data)
    while pos < total:
        if total - pos < 12:
            return False, "png truncated chunk header"
        length = int.from_bytes(data[pos : pos + 4], "big")
        ctype = data[pos + 4 : pos + 8]
        if length > 0x7FFFFFFF or pos + 12 + length > total:
            return False, "png truncated chunk data"
        payload = data[pos + 8 : pos + 8 + length]
        expected_crc = int.from_bytes(data[pos + 8 + length : pos + 12 + length], "big")
        actual_crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            return False, f"png chunk {ctype.decode('latin-1')} CRC mismatch"
        if not seen_ihdr:
            if ctype != b"IHDR" or length != 13:
                return False, "png missing IHDR first chunk"
            width = int.from_bytes(payload[0:4], "big")
            height = int.from_bytes(payload[4:8], "big")
            bit_depth = payload[8]
            color_type = payload[9]
            compression = payload[10]
            filter_method = payload[11]
            interlace = payload[12]
            if width == 0 or height == 0 or width > _PNG_MAX_DIM or height > _PNG_MAX_DIM:
                return False, f"png invalid dimensions {width}x{height}"
            if color_type not in _PNG_BIT_DEPTHS or bit_depth not in _PNG_BIT_DEPTHS[color_type]:
                return False, f"png invalid color type/bit depth {color_type}/{bit_depth}"
            if compression != 0 or filter_method != 0 or interlace not in (0, 1):
                return False, "png invalid IHDR fields"
            seen_ihdr = True
        elif ctype == b"IHDR":
            return False, "png duplicate IHDR chunk"
        elif ctype == b"IDAT":
            seen_idat = True
            idat_parts.append(payload)
        elif ctype == b"IEND":
            if length != 0:
                return False, "png IEND chunk not empty"
            seen_iend = True
            pos += 12 + length
            break
        pos += 12 + length
    if not seen_ihdr:
        return False, "png missing IHDR chunk"
    if not seen_idat:
        return False, "png missing IDAT chunk"
    if not seen_iend:
        return False, "png missing IEND chunk"
    if pos != total:
        return False, "png trailing bytes after IEND"
    decomp = zlib.decompressobj()
    try:
        raw = decomp.decompress(b"".join(idat_parts), _PNG_MAX_DECODED_BYTES + 1)
        if len(raw) > _PNG_MAX_DECODED_BYTES or decomp.unconsumed_tail:
            return False, "png decoded image exceeds size cap"
        raw += decomp.flush()
        if len(raw) > _PNG_MAX_DECODED_BYTES:
            return False, "png decoded image exceeds size cap"
    except zlib.error as exc:
        return False, f"png IDAT zlib error: {exc}"
    if not decomp.eof:
        return False, "png IDAT zlib stream truncated"
    if decomp.unused_data or decomp.unconsumed_tail:
        return False, "png trailing compressed data after IDAT stream"
    if not raw:
        return False, "png decoded image is empty"
    if interlace == 0:
        row_bits = width * _PNG_CHANNELS[color_type] * bit_depth
        row_bytes = (row_bits + 7) // 8
        expected_raw = height * (1 + row_bytes)
        if len(raw) != expected_raw:
            return False, f"png decoded size {len(raw)} != expected {expected_raw}"
    return True, f"valid png {width}x{height}"


def _jpeg_status(data: bytes) -> tuple[bool, str]:
    if len(data) < 4 or not data.startswith(b"\xff\xd8"):
        return False, "jpeg magic"
    total = len(data)
    pos = 2
    dims: tuple[int, int] | None = None
    seen_sos = False
    seen_eoi = False
    while pos < total:
        if data[pos] != 0xFF:
            return False, f"jpeg expected marker at offset {pos}"
        while pos < total and data[pos] == 0xFF:
            pos += 1
        if pos >= total:
            return False, "jpeg truncated marker"
        marker = data[pos]
        pos += 1
        if marker == 0xD9:
            seen_eoi = True
            break
        if marker in (0x00, 0xD8):
            return False, "jpeg invalid marker"
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            continue
        if pos + 2 > total:
            return False, "jpeg truncated segment length"
        seglen = int.from_bytes(data[pos : pos + 2], "big")
        if seglen < 2 or pos + seglen > total:
            return False, "jpeg invalid segment length"
        seg = data[pos + 2 : pos + seglen]
        if marker in _JPEG_SOF_MARKERS:
            if len(seg) < 6:
                return False, "jpeg SOF segment too short"
            precision = seg[0]
            height = int.from_bytes(seg[1:3], "big")
            width = int.from_bytes(seg[3:5], "big")
            ncomp = seg[5]
            if precision not in (8, 12, 16):
                return False, f"jpeg invalid SOF precision {precision}"
            if width == 0 or height == 0 or width > _PNG_MAX_DIM or height > _PNG_MAX_DIM:
                return False, f"jpeg invalid dimensions {width}x{height}"
            if ncomp == 0 or len(seg) < 6 + 3 * ncomp:
                return False, "jpeg invalid SOF component table"
            dims = (width, height)
        if marker == 0xDA:
            if dims is None:
                return False, "jpeg SOS before SOF"
            if len(seg) < 1 or len(seg) < 4 + 2 * seg[0]:
                return False, "jpeg invalid SOS segment"
            seen_sos = True
            pos += seglen
            while pos < total:
                idx = data.find(b"\xff", pos)
                if idx < 0 or idx + 1 >= total:
                    return False, "jpeg missing EOI"
                nxt = data[idx + 1]
                if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                    pos = idx + 2
                    continue
                if nxt == 0xFF:
                    pos = idx + 1
                    continue
                if nxt == 0xD9:
                    seen_eoi = True
                    pos = idx + 2
                    break
                pos = idx
                break
            if seen_eoi:
                break
            continue
        pos += seglen
    if dims is None:
        return False, "jpeg missing SOF"
    if not seen_sos:
        return False, "jpeg missing SOS"
    if not seen_eoi:
        return False, "jpeg missing EOI"
    return True, f"valid jpeg {dims[0]}x{dims[1]}"


def _iso_bmff_status(path: Path, size: int, *, require_ftyp_first: bool) -> tuple[bool, str]:
    boxes: list[tuple[bytes, int]] = []
    pos = 0
    with path.open("rb") as handle:
        while pos < size:
            remaining = size - pos
            if remaining < 8:
                return False, "iso-bmff truncated box header"
            handle.seek(pos)
            head = handle.read(16)
            if len(head) < 8:
                return False, "iso-bmff truncated box header"
            box_size = int.from_bytes(head[0:4], "big")
            box_type = head[4:8]
            header_len = 8
            if box_size == 1:
                if len(head) < 16:
                    return False, "iso-bmff truncated largesize box"
                box_size = int.from_bytes(head[8:16], "big")
                header_len = 16
            elif box_size == 0:
                box_size = remaining
            if box_size < header_len or box_size > remaining:
                return False, f"iso-bmff invalid box size at offset {pos}"
            if not all(0x20 <= b <= 0x7E for b in box_type):
                return False, f"iso-bmff invalid box type at offset {pos}"
            boxes.append((box_type, box_size))
            pos += box_size
    if not boxes:
        return False, "iso-bmff no boxes"
    first_type = boxes[0][0]
    if require_ftyp_first:
        if first_type != b"ftyp":
            return False, "iso-bmff missing leading ftyp box"
    elif first_type not in (b"ftyp", b"moov", b"mdat", b"wide"):
        return False, "quicktime missing leading ftyp/moov/mdat/wide box"
    types = {box_type for box_type, _ in boxes}
    if b"moov" not in types:
        return False, "iso-bmff missing moov box"
    if b"mdat" not in types:
        return False, "iso-bmff missing mdat box"
    moov_size = next(box_size for box_type, box_size in boxes if box_type == b"moov")
    mdat_sizes = [box_size for box_type, box_size in boxes if box_type == b"mdat"]
    if moov_size <= 8:
        return False, "iso-bmff moov box has no payload"
    if all(box_size <= 8 for box_size in mdat_sizes):
        return False, "iso-bmff mdat box has no media payload"
    kind = "mp4" if require_ftyp_first else "mov"
    return True, f"valid {kind} ({len(boxes)} boxes)"


def _ebml_read_id(data: bytes, pos: int) -> tuple[int, int] | None:
    if pos >= len(data) or data[pos] == 0:
        return None
    first = data[pos]
    length = 1
    mask = 0x80
    while length <= 4 and not (first & mask):
        mask >>= 1
        length += 1
    if length > 4 or pos + length > len(data):
        return None
    value = 0
    for i in range(length):
        value = (value << 8) | data[pos + i]
    return value, length


def _ebml_read_size(data: bytes, pos: int) -> tuple[int, int, bool] | None:
    if pos >= len(data) or data[pos] == 0:
        return None
    first = data[pos]
    length = 1
    mask = 0x80
    while length <= 8 and not (first & mask):
        mask >>= 1
        length += 1
    if length > 8 or pos + length > len(data):
        return None
    value = first & (mask - 1)
    for i in range(1, length):
        value = (value << 8) | data[pos + i]
    unknown = value == (1 << (7 * length)) - 1
    return value, length, unknown


def _ebml_status(path: Path, size: int) -> tuple[bool, str]:
    with path.open("rb") as handle:
        head = handle.read(64 * 1024)
        if not head.startswith(b"\x1a\x45\xdf\xa3"):
            return False, "ebml magic"
        parsed_size = _ebml_read_size(head, 4)
        if parsed_size is None:
            return False, "ebml invalid header size"
        hdr_size, hdr_len, hdr_unknown = parsed_size
        if hdr_unknown:
            return False, "ebml unknown header size"
        header_end = 4 + hdr_len + hdr_size
        if header_end > size:
            return False, "ebml truncated header"
        if header_end > len(head):
            handle.seek(0)
            head = handle.read(header_end)
        hpos = 4 + hdr_len
        doctype: bytes | None = None
        while hpos < header_end:
            id_parsed = _ebml_read_id(head, hpos)
            if id_parsed is None:
                return False, "ebml invalid header element id"
            elem_id, id_len = id_parsed
            size_parsed = _ebml_read_size(head, hpos + id_len)
            if size_parsed is None:
                return False, "ebml invalid header element size"
            elem_size, sz_len, elem_unknown = size_parsed
            data_start = hpos + id_len + sz_len
            if elem_unknown or data_start + elem_size > header_end:
                return False, "ebml truncated header element"
            if elem_id == 0x4282:
                doctype = head[data_start : data_start + elem_size]
            hpos = data_start + elem_size
        if doctype not in (b"webm", b"matroska"):
            return False, f"ebml missing or unsupported DocType {doctype!r}"
        pos = header_end
        segment_data_start = 0
        segment_unknown = False
        segment_size = 0
        segment_seen = False
        while pos < size:
            handle.seek(pos)
            elem_head = handle.read(12)
            id_parsed = _ebml_read_id(elem_head, 0)
            if id_parsed is None:
                return False, "ebml invalid top-level element id"
            elem_id, id_len = id_parsed
            size_parsed = _ebml_read_size(elem_head, id_len)
            if size_parsed is None:
                return False, "ebml invalid top-level element size"
            elem_size, sz_len, elem_unknown = size_parsed
            if elem_id == 0x18538067:
                segment_seen = True
                segment_unknown = elem_unknown
                segment_size = elem_size
                segment_data_start = pos + id_len + sz_len
                if not elem_unknown:
                    if elem_size == 0 or segment_data_start + elem_size > size:
                        return False, "ebml invalid Segment size"
                break
            if elem_id in (0xEC, 0xBF):
                if elem_unknown:
                    return False, "ebml invalid Void/CRC size"
                pos += id_len + sz_len + elem_size
                continue
            return False, "ebml missing Segment element"
        if not segment_seen:
            return False, "ebml missing Segment element"
        scan_end = size if segment_unknown else segment_data_start + segment_size
        pos = segment_data_start
        while pos < scan_end:
            handle.seek(pos)
            elem_head = handle.read(12)
            if not elem_head:
                return False, "ebml truncated Segment child"
            id_parsed = _ebml_read_id(elem_head, 0)
            if id_parsed is None:
                return False, "ebml invalid Segment child id"
            elem_id, id_len = id_parsed
            if elem_id == 0x1F43B675:
                return True, "valid ebml webm/mkv"
            size_parsed = _ebml_read_size(elem_head, id_len)
            if size_parsed is None:
                return False, "ebml invalid Segment child size"
            elem_size, sz_len, elem_unknown = size_parsed
            if elem_unknown:
                return False, "ebml unknown-size Segment child before Cluster"
            pos += id_len + sz_len + elem_size
            if pos > scan_end:
                return False, "ebml Segment child exceeds Segment bounds"
        return False, "ebml missing Cluster element"


def capture_magic_status(path: Path) -> tuple[bool, str]:
    """Validate capture structure (not only leading magic bytes)."""
    try:
        if not path.is_file():
            return False, "not a file"
        size = path.stat().st_size
        if size == 0:
            return False, "empty file"
    except OSError as exc:
        return False, f"unreadable: {exc}"
    suffix = path.suffix.lower()
    try:
        if suffix == ".png":
            if size > _PNG_MAX_IMAGE_BYTES:
                return False, "png file exceeds size cap"
            with path.open("rb") as handle:
                data = handle.read()
            return _png_status(data)
        if suffix in (".jpg", ".jpeg"):
            if size > _PNG_MAX_IMAGE_BYTES:
                return False, "jpeg file exceeds size cap"
            with path.open("rb") as handle:
                data = handle.read()
            return _jpeg_status(data)
        if suffix == ".mp4":
            return _iso_bmff_status(path, size, require_ftyp_first=True)
        if suffix == ".mov":
            return _iso_bmff_status(path, size, require_ftyp_first=False)
        if suffix in (".webm", ".mkv"):
            return _ebml_status(path, size)
    except OSError as exc:
        return False, f"unreadable: {exc}"
    return False, f"unsupported extension {suffix}"


# --------------------------------------------------------------------------- plan
def build_plan(host: str, run_id: str, pkg: dict | None, elf: dict | None, full_startup: bool) -> dict:
    run_dir = f"runs/{run_id}"
    profile_flag = " --full-startup" if full_startup else ""
    steps = [
        {
            "phase": "0-preflight",
            "id": "0.1",
            "title": "Record console facts and network address (firmware, GoldHEN, loader ports, LAN IP)",
            "hardware": True,
            "commands": [],
            "expected_evidence": "docs/ps4/device_run_checklist.md filled in",
        },
        {
            "phase": "0-preflight",
            "id": "0.2",
            "title": "TCP reachability probe (FTP 2121, PayLoader 9090, Klog 3232, ps4debug 744)",
            "hardware": True,
            "commands": [f"python scripts/ps4/device/ps4_probe.py {host} --ports 2121,9090,3232,744 --json"],
            "expected_evidence": "probe JSON recorded in run notes",
        },
        {
            "phase": "0-preflight",
            "id": "0.3",
            "title": "Query PayLoader/BinLoader HTTP status endpoint",
            "hardware": True,
            "commands": [f"python scripts/ps4/device/ps4_payload.py {host} --port 9090 --status --json"],
            "expected_evidence": "loader status JSON",
        },
        {
            "phase": "0-preflight",
            "id": "0.4",
            "title": "ps4debug version query and test notification marker",
            "hardware": True,
            "commands": [
                f'python scripts/ps4/device/ps4debug_probe.py {host} --port 744 --notify "dgps4 {run_id} start" --json'
            ],
            "expected_evidence": "ps4debug version + notification on console screen",
        },
        {
            "phase": "1-artifacts",
            "id": "1.1",
            "title": "Verify CI artifacts (SHA256SUMS.txt / build-info.txt) and artifact hashes",
            "hardware": False,
            "commands": ["sha256sum -c SHA256SUMS.txt  (Linux CI)  |  Get-FileHash <artifact> -Algorithm SHA256  (Windows)"],
            "expected_evidence": "artifact hashes match build-info.txt",
        },
        {
            "phase": "1-artifacts",
            "id": "1.2",
            "title": (
                "Confirm fake PKG metadata: TITLE_ID="
                f"{DEFAULT_TITLE_ID}, CONTENT_ID={DEFAULT_CONTENT_ID}, file={DEFAULT_PKG_NAME}, "
                "magic 7f 43 4e 54"
            ),
            "hardware": False,
            "commands": [],
            "expected_evidence": "PKG magic/first 4 bytes 7f434e54 and matching SHA-256",
        },
        {
            "phase": "2-deploy",
            "id": "2.1",
            "title": "Create run evidence directory and pending run_record.json",
            "hardware": False,
            "commands": [
                f"python scripts/ps4/device/device_run.py init-run {run_dir} --run-id {run_id} --host {host}{profile_flag}"
            ],
            "expected_evidence": f"{run_dir}/run_record.json, {run_dir}/checklist.md",
        },
        {
            "phase": "2-deploy",
            "id": "2.2",
            "title": "Stop any running instance, upload fake PKG to /data/pkg over FTP and install via Debug Settings Package Installer",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py put {host} {DEFAULT_PKG_NAME} /data/pkg/{DEFAULT_PKG_NAME} --anonymous --makedirs --json",
                "On console: Settings > Debug Settings > Package Installer > install /data/pkg/" + DEFAULT_PKG_NAME,
            ],
            "expected_evidence": "PKG listed in Package Installer; app icon/title visible on XMB",
        },
        {
            "phase": "2-deploy",
            "id": "2.3",
            "title": "Optional payload path: send a separate payload (e.g. ps4debug or dg_ps4_firstlight) over TCP/HTTP",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_payload.py {host} <payload.bin> --port 9090 --mode tcp --framing raw --json"
            ],
            "expected_evidence": "payload sender exit 0 + console screen/Klog reaction",
        },
        {
            "phase": "3-capture",
            "id": "3.1",
            "title": "Start Klog capture in a second terminal before launching the app",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_log_capture.py {host} --port 3232 --out {run_dir}/logs/klog.log --seconds 120 --json"
            ],
            "expected_evidence": f"{run_dir}/logs/klog.log (raw bytes + sha256 summary)",
        },
        {
            "phase": "3-capture",
            "id": "3.2",
            "title": "Send ps4debug launch marker, launch installed app from XMB, capture screenshot",
            "hardware": True,
            "commands": [
                f'python scripts/ps4/device/ps4debug_probe.py {host} --port 744 --notify "dgps4 {run_id} launch" --json',
                "On console: launch Drunken Goddess Reflux from XMB; capture screenshot with Share button / Remote Play",
            ],
            "expected_evidence": "app starts or exits with code 0; capture timestamp correlates with telemetry UTC lines",
        },
        {
            "phase": "3-capture",
            "id": "3.3",
            "title": "Pull newest screenshot/video capture over FTP and rename to canonical capture name",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py pull-latest {host} --dest {run_dir}/captures --kind photo --anonymous --json",
                f"rename downloaded file to {run_dir}/captures/boot_title.png (or gnm_firstlight.png / ui_2d.png / video.png)",
            ],
            "expected_evidence": f"{run_dir}/captures/*.png|jpg",
        },
        {
            "phase": "3-capture",
            "id": "3.4",
            "title": "Pull telemetry.log over FTP if the console logDir path is confirmed (else Klog capture is the fallback)",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py get {host} <logDir>/telemetry.log {run_dir}/logs/telemetry.log --anonymous --json"
            ],
            "expected_evidence": f"{run_dir}/logs/telemetry.log (or telemetry lines inside klog.log)",
        },
        {
            "phase": "4-verify",
            "id": "4.1",
            "title": "Validate boot/startup telemetry milestones and budgets offline",
            "hardware": False,
            "commands": [
                f"python scripts/ps4/device/telemetry_check.py {run_dir}/logs/telemetry.log --json"
                + (" --full-startup" if full_startup else ""),
                f"python scripts/ps4/device/device_run.py evaluate {run_dir}{profile_flag} --json",
            ],
            "expected_evidence": "boot and telemetry_fatal pass in run_record.json",
        },
        {
            "phase": "5-firstlight",
            "id": "5.1",
            "title": "Run dg_ps4_firstlight (PSBC shader binaries + OpenGNM/VideoOut) with Klog capture",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_log_capture.py {host} --port 3232 --out {run_dir}/logs/firstlight.log --seconds 30 --json",
                "Launch dg_ps4_firstlight payload/package; expect exit code 0 and 'first-light: RESULT PASS' in Klog",
            ],
            "expected_evidence": f"{run_dir}/logs/firstlight.log + {run_dir}/captures/gnm_firstlight.png",
        },
        {
            "phase": "5-firstlight",
            "id": "5.2",
            "title": "Capture GNM first-light frame (dark blue clear 16,32,64 + RGB triangle) and pull it",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py pull-latest {host} --dest {run_dir}/captures --kind photo --anonymous --json"
            ],
            "expected_evidence": f"{run_dir}/captures/gnm_firstlight.png",
        },
        {
            "phase": "6-subsystems",
            "id": "6.1",
            "title": "Run 2D UI first render check; record 'ui_2d: RESULT PASS' and captures/ui_2d.png",
            "hardware": True,
            "commands": [],
            "expected_evidence": f"logs marker 'ui_2d: RESULT PASS' + {run_dir}/captures/ui_2d.png",
        },
        {
            "phase": "6-subsystems",
            "id": "6.2",
            "title": "Run 48 kHz stereo tone / pause-resume-seek audio checks; record audio telemetry keys",
            "hardware": True,
            "commands": [],
            "expected_evidence": "open=true running=true sampleRate=48000 channels=2 deviceErrors=0 in logs",
        },
        {
            "phase": "6-subsystems",
            "id": "6.3",
            "title": "Run 720p H.264/AAC video playback check; record 'video: RESULT PASS' and capture",
            "hardware": True,
            "commands": [],
            "expected_evidence": f"logs marker 'video: RESULT PASS' + {run_dir}/captures/video*.png|mp4",
        },
        {
            "phase": "6-subsystems",
            "id": "6.4",
            "title": "Run DS4 mapping check; record 'pad: RESULT PASS'",
            "hardware": True,
            "commands": [],
            "expected_evidence": "logs marker 'pad: RESULT PASS'",
        },
        {
            "phase": "6-subsystems",
            "id": "6.5",
            "title": "Run save/load round-trip + corrupt-save recovery; record 'saves: RESULT PASS'",
            "hardware": True,
            "commands": [],
            "expected_evidence": "logs marker 'saves: RESULT PASS'",
        },
        {
            "phase": "7-fatal-cli-cleanup",
            "id": "7.1",
            "title": "Fatal path check: PS4 ELF drunken_goddess --simulate-fatal --telemetry-file <dedicated file> (host dg_telemetry_demo --fatal is not console evidence); save logs/fatal_injection.log",
            "hardware": True,
            "commands": [],
            "expected_evidence": f"{run_dir}/logs/fatal_injection.log containing '[FATAL] crash: FATAL message=' (from the ELF fatal handler, never mixed into normal telemetry.log)",
        },
        {
            "phase": "7-fatal-cli-cleanup",
            "id": "7.2",
            "title": "Run console CLI commands via drunken_goddess --console-commands-check --log-file <path> (checks --version, --help, --self-test, --telemetry-file, --no-telemetry, --log-file before services); record 'console_commands: RESULT PASS'",
            "hardware": True,
            "commands": [],
            "expected_evidence": f"{run_dir}/logs/console_commands.log containing the canonical 'console_commands: RESULT PASS' line",
        },
        {
            "phase": "7-fatal-cli-cleanup",
            "id": "7.3",
            "title": "Cleanup console/workstation: remove /data/pkg/<pkg> and staging files, close captures; runtime shutdownTitle emits 'cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1 renderer_closed=1' (or record operator cleanup evidence)",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py rm {host} /data/pkg/{DEFAULT_PKG_NAME} --anonymous --json",
                f"python scripts/ps4/device/ps4_ftp.py rmdir {host} /data/pkg --anonymous --json",
            ],
            "expected_evidence": f"{run_dir}/logs/cleanup.log marker 'cleanup: RESULT PASS'",
        },
        {
            "phase": "8-evidence",
            "id": "8.1",
            "title": "Hash evidence directory into evidence_manifest.json",
            "hardware": False,
            "commands": [
                f'python scripts/ps4/device/evidence_manifest.py {run_dir} --run-id {run_id} --note "device run {run_id}"'
            ],
            "expected_evidence": f"{run_dir}/evidence_manifest.json",
        },
        {
            "phase": "8-evidence",
            "id": "8.2",
            "title": "Evaluate evidence and render release sign-off table",
            "hardware": False,
            "commands": [
                f"python scripts/ps4/device/device_run.py evaluate {run_dir}{profile_flag} --json",
                f"python scripts/ps4/device/device_run.py signoff {run_dir} --out {run_dir}/signoff.md --strict",
                f"python scripts/ps4/device/evidence_manifest.py {run_dir} --verify --json",
            ],
            "expected_evidence": f"{run_dir}/run_record.json + {run_dir}/signoff.md + verified manifest",
        },
    ]
    return {
        "schema": PLAN_SCHEMA,
        "dry_run": True,
        "network_attempted": False,
        "host": host,
        "run_id": run_id,
        "full_startup": full_startup,
        "metadata": {
            "title_id": DEFAULT_TITLE_ID,
            "content_id": DEFAULT_CONTENT_ID,
            "pkg_name": DEFAULT_PKG_NAME,
        },
        "artifacts": {"pkg": pkg, "elf": elf},
        "steps": steps,
    }


def inspect_artifact(path_text: str, kind: str) -> dict:
    path = Path(path_text)
    if not path.is_file():
        raise ValueError(f"{kind} not found: {path}")
    size = path.stat().st_size
    if size == 0:
        raise ValueError(f"{kind} is empty: {path}")
    with path.open("rb") as handle:
        head = handle.read(8)
    if kind == "pkg":
        if head[:4] != b"\x7fCNT":
            raise ValueError(f"not a fake PKG (expected magic 7f 43 4e 54): {path}")
    elif kind == "elf":
        if head[:4] != b"\x7fELF":
            raise ValueError(f"not an ELF (expected magic 7f 45 4c 46): {path}")
    return {
        "path": str(path),
        "bytes": size,
        "sha256": sha256_file(path),
        "magic_ok": True,
    }


def cmd_plan(args: argparse.Namespace) -> int:
    if args.timeout is not None and args.timeout <= 0:
        return fail("--timeout must be positive", 1)
    try:
        host = validate_host(args.host)
        pkg = inspect_artifact(args.pkg, "pkg") if args.pkg else None
        elf = inspect_artifact(args.elf, "elf") if args.elf else None
    except ValueError as exc:
        return fail(str(exc), 1)
    plan = build_plan(host, args.run_id, pkg, elf, args.full_startup)
    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            write_text_lf(out_path, json.dumps(plan, indent=2) + "\n")
        except OSError as exc:
            return fail(f"cannot write plan {out_path}: {exc}", 1)
    if args.json:
        print(json.dumps(plan, indent=2))
    else:
        print(
            f"DRY-RUN PLAN host={host} run_id={args.run_id} steps={len(plan['steps'])} "
            f"profile={'full-startup' if args.full_startup else 'skeleton'}; no network operations"
        )
        for artifact_name in ("pkg", "elf"):
            item = plan["artifacts"][artifact_name]
            if item:
                print(
                    f"ARTIFACT {artifact_name} {item['path']} bytes={item['bytes']} "
                    f"sha256={item['sha256']} magic_ok={item['magic_ok']}"
                )
        for step in plan["steps"]:
            print(f"[{step['id']}] {step['title']} (hardware={step['hardware']})")
            for command in step["commands"]:
                print(f"    $ {command}")
            print(f"    evidence: {step['expected_evidence']}")
        if args.out:
            print(f"PLAN WRITTEN {args.out}")
    return 0


# --------------------------------------------------------------------------- render helpers
def render_checklist(record: dict) -> str:
    lines = [
        f"# PS4 device test checklist - run `{record.get('run_id', '')}`",
        "",
        f"- Host: `{record.get('host', '') or '(not set)'}`",
        f"- Created (UTC): {record.get('created_at', '')}",
        f"- Startup profile: {'full-startup' if record.get('full_startup') else 'skeleton'}",
        f"- Overall status: `{record.get('overall', 'pending').upper()}`",
        "",
        "## Subsystem criteria and status",
        "",
        "| Subsystem | Status | Pass criteria | Required evidence |",
        "| --- | --- | --- | --- |",
    ]
    subsystems = record.get("subsystems", {})
    for name in SUBSYSTEM_ORDER:
        entry = subsystems.get(name, {})
        status = str(entry.get("status", "pending")).upper()
        meta = CRITERIA[name]
        lines.append(
            f"| `{name}` ({meta['title']}) | {status} | {meta['criteria']} | `{meta['evidence']}` |"
        )
    lines.extend(
        [
            "",
            "## Execution checklist",
            "",
            "- [ ] Console facts recorded (firmware, GoldHEN version, exploit, LAN IP, ports, logDir).",
            "- [ ] `ps4_probe.py` port reachability and loader status captured.",
            "- [ ] Artifact hashes (PKG/ELF/build-info) match CI output.",
            "- [ ] Fake PKG installed and launched; Klog capture and ps4debug launch marker correlated.",
            "- [ ] Screenshot captured and pulled via `ps4_ftp.py pull-latest`.",
            "- [ ] `telemetry_check.py` passes for the selected startup profile; measured `MEMORY` snapshots present (startup + every 300 frames).",
            "- [ ] GNM first-light run produces `first-light: RESULT PASS` and a valid capture.",
            "- [ ] Canonical markers recorded: `ui_2d: RESULT PASS` + `captures/ui_2d.png`; "
            "audio keys `open=true running=true sampleRate=48000 channels=2 deviceErrors=0`; "
            "`video: RESULT PASS` + `captures/video*`; `pad: RESULT PASS`; "
            "`saves: RESULT PASS` (or `save: RESULT PASS`); `cleanup: RESULT PASS`.",
            "- [ ] Fatal injection via ELF `--simulate-fatal` (dedicated `--telemetry-file`), console CLI `--console-commands-check` and cleanup recorded.",
            "- [ ] `evidence_manifest.py` created and `--verify` passes.",
            "- [ ] `device_run.py evaluate` reports pass and `signoff` rendered.",
            "",
            "All console/hardware steps remain PENDING until executed on a real PS4 test kit.",
            "",
        ]
    )
    return "\n".join(lines)


def new_record(run_id: str, host: str, full_startup: bool) -> dict:
    return {
        "schema": RUN_SCHEMA,
        "run_id": run_id,
        "host": host,
        "created_at": utc_now(),
        "evaluated_at": "",
        "full_startup": bool(full_startup),
        "strict_frames": False,
        "memory_cap_mib": telemetry_check.DEFAULT_MEMORY_CAP_MIB,
        "require_manifest": False,
        "overall": "pending",
        "manifest": {"status": "missing", "checked": 0, "missing": 0, "mismatched": 0, "extra": 0},
        "summary": {"pass": 0, "fail": 0, "pending": len(SUBSYSTEM_ORDER), "total": len(SUBSYSTEM_ORDER)},
        "subsystems": {
            name: {"status": "pending", "reasons": ["hardware run not evaluated yet"], "evidence": []}
            for name in SUBSYSTEM_ORDER
        },
        "notes": "",
    }


def cmd_init_run(args: argparse.Namespace) -> int:
    run_dir = Path(args.dir)
    host = ""
    if args.host:
        try:
            host = validate_host(args.host)
        except ValueError as exc:
            return fail(str(exc), 1)
    run_id = args.run_id or datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
    record_path = run_dir / "run_record.json"
    checklist_path = run_dir / "checklist.md"
    captures_dir = run_dir / "captures"
    logs_dir = run_dir / "logs"
    if record_path.exists() and not args.force:
        return fail(f"run record already exists (use --force to overwrite): {record_path}", 1)
    if args.dry_run:
        info = {
            "dry_run": True,
            "written": False,
            "run_dir": str(run_dir),
            "would_create": [str(record_path), str(checklist_path), str(captures_dir), str(logs_dir)],
            "run_id": run_id,
            "host": host,
        }
        if args.json:
            print(json.dumps(info, indent=2))
        else:
            print(
                f"DRY-RUN: would create {record_path}, {checklist_path} and directories "
                f"{captures_dir}/, {logs_dir}/ for run_id={run_id} host={host}; nothing written"
            )
        return 0
    try:
        captures_dir.mkdir(parents=True, exist_ok=True)
        logs_dir.mkdir(parents=True, exist_ok=True)
        record = new_record(run_id, host, args.full_startup)
        write_text_lf(record_path, json.dumps(record, indent=2) + "\n")
        write_text_lf(checklist_path, render_checklist(record))
    except OSError as exc:
        return fail(f"cannot create run directory {run_dir}: {exc}", 1)
    if args.json:
        print(json.dumps({"run_dir": str(run_dir), "run_record": str(record_path), "checklist": str(checklist_path), "run_id": run_id}, indent=2))
    else:
        print(f"INIT-RUN {run_dir} run_id={run_id} host={host or '(unset)'} record={record_path} checklist={checklist_path}")
    return 0


# --------------------------------------------------------------------------- evaluate
def _find_files(run_dir: Path) -> list[Path]:
    return sorted(p for p in run_dir.rglob("*") if p.is_file())


def _rel(run_dir: Path, path: Path) -> str:
    return path.relative_to(run_dir).as_posix()


def _read_text(paths: list[Path]) -> str:
    chunks: list[str] = []
    for path in paths:
        try:
            chunks.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n".join(chunks)


def _has(regex: str, text: str) -> bool:
    return re.search(regex, text, re.MULTILINE) is not None


def _matches_capture(rel: str, patterns: list[str]) -> bool:
    lower = rel.lower()
    base = lower.rsplit("/", 1)[-1]
    for pattern in patterns:
        pat = pattern.lower()
        pat_base = pat.rsplit("/", 1)[-1]
        if fnmatch.fnmatch(lower, pat) or fnmatch.fnmatch(base, pat_base):
            return True
    return False


def _marker_evaluate(
    text: str,
    captures: list[Path],
    run_dir: Path,
    *,
    pass_patterns: list[str],
    fail_patterns: list[str],
    capture_patterns: list[str] | None,
    trigger_patterns: list[str] | None = None,
    pending_reason: str,
) -> dict:
    fail_hits = [p for p in fail_patterns if _has(p, text)]
    pass_hits = [p for p in pass_patterns if _has(p, text)]
    pass_ok = len(pass_hits) == len(pass_patterns)
    matched_captures = []
    capture_ok = True
    capture_problem = ""
    if capture_patterns:
        for path in captures:
            rel = _rel(run_dir, path)
            if _matches_capture(rel, capture_patterns):
                valid, detail = capture_magic_status(path)
                if valid:
                    matched_captures.append(rel)
                elif not capture_problem:
                    capture_problem = f"{rel}: {detail}"
        capture_ok = bool(matched_captures)
    trigger_hits = fail_hits or pass_hits
    if trigger_patterns:
        trigger_hits = trigger_hits or [p for p in trigger_patterns if _has(p, text)]
    if not trigger_hits and not matched_captures and not capture_problem:
        return {"status": "pending", "reasons": [pending_reason], "evidence": []}
    reasons: list[str] = []
    evidence: list[str] = list(matched_captures)
    if fail_hits:
        reasons.append("failure marker matched: " + ", ".join(fail_hits))
    for pattern in pass_patterns:
        if not _has(pattern, text):
            reasons.append(f"missing required marker: {pattern}")
    if capture_patterns:
        if capture_problem and not matched_captures:
            reasons.append(f"invalid capture: {capture_problem}")
        elif not capture_ok:
            reasons.append("missing valid capture matching: " + " or ".join(capture_patterns))
    if reasons:
        return {"status": "fail", "reasons": reasons, "evidence": evidence}
    return {"status": "pass", "reasons": [], "evidence": evidence}


def evaluate_run(
    run_dir: Path,
    *,
    full_startup: bool = False,
    strict_frames: bool = False,
    memory_cap_mib: float = telemetry_check.DEFAULT_MEMORY_CAP_MIB,
    require_manifest: bool = False,
    manifest_path: Path | None = None,
) -> dict:
    files = _find_files(run_dir)
    text_files = [p for p in files if p.suffix.lower() in TEXT_EXTS]
    captures = [p for p in files if p.suffix.lower() in CAPTURE_EXTS]
    text = _read_text(text_files)

    # Telemetry file: prefer telemetry.log, then klog.log/klog.txt.
    telemetry_file: Path | None = None
    for wanted in ("telemetry.log", "klog.log", "klog.txt"):
        candidates = sorted(
            (p for p in files if p.name.lower() == wanted),
            key=lambda p: (len(_rel(run_dir, p).split("/")), _rel(run_dir, p)),
        )
        if candidates:
            telemetry_file = candidates[0]
            break

    subsystems: dict[str, dict] = {}

    # ---- boot / telemetry_fatal
    telemetry_result: dict | None = None
    if telemetry_file is not None:
        try:
            telemetry_result = telemetry_check.analyze_file(
                telemetry_file,
                full_startup=full_startup,
                strict_frames=strict_frames,
                memory_cap_mib=memory_cap_mib,
            )
            telemetry_result["file"] = _rel(run_dir, telemetry_file)
        except OSError as exc:
            telemetry_result = None
            telemetry_error = str(exc)
        else:
            telemetry_error = ""
    else:
        telemetry_error = ""

    if telemetry_result is None:
        reason = telemetry_error or "no telemetry.log or klog.log evidence yet"
        subsystems["boot"] = {"status": "pending", "reasons": [reason], "evidence": []}
        subsystems["telemetry_fatal"] = {"status": "pending", "reasons": [reason], "evidence": []}
    else:
        telemetry_rel = telemetry_result["file"]
        boot_reasons: list[str] = []
        if not telemetry_result["telemetry_records"]:
            boot_reasons.append(f"{telemetry_rel}: no telemetry records parsed")
        if telemetry_result["missing_milestones"]:
            boot_reasons.append("missing milestones: " + ", ".join(telemetry_result["missing_milestones"]))
        if not telemetry_result["order_ok"]:
            boot_reasons.append("milestone order invalid")
        if not telemetry_result["seq_ok"]:
            boot_reasons.append("milestone seq invalid")
        if not telemetry_result["delta_consistent"]:
            boot_reasons.append("milestone delta_ms/t_ms inconsistent")
        if telemetry_result["fatal_count"]:
            boot_reasons.append(f"{telemetry_result['fatal_count']} FATAL record(s)")
        for item in telemetry_result["budget_violations"]:
            boot_reasons.append("budget: " + item)
        for item in telemetry_result["errors"]:
            boot_reasons.append("error: " + item)
        subsystems["boot"] = {
            "status": "fail" if boot_reasons else "pass",
            "reasons": boot_reasons,
            "evidence": [telemetry_rel],
        }

        telemetry_reasons: list[str] = []
        if telemetry_result["fatal_count"]:
            telemetry_reasons.append(f"{telemetry_result['fatal_count']} FATAL record(s)")
        for item in telemetry_result["budget_violations"]:
            telemetry_reasons.append("budget: " + item)
        for item in telemetry_result["memory"]["violations"]:
            telemetry_reasons.append("memory: " + item)
        for item in telemetry_result["errors"]:
            telemetry_reasons.append("error: " + item)
        inj_candidates = [p for p in files if p.name.lower() == "fatal_injection.log"]
        if inj_candidates:
            inj = sorted(inj_candidates)[0]
            inj_text = _read_text([inj])
            if _has(r"\[FATAL\]\s+crash:\s+FATAL message=", inj_text):
                telemetry_reasons = telemetry_reasons  # injection evidence confirmed
            else:
                telemetry_reasons.append(f"{_rel(run_dir, inj)}: missing '[FATAL] crash: FATAL message=' record")
        subsystems["telemetry_fatal"] = {
            "status": "fail" if telemetry_reasons else "pass",
            "reasons": telemetry_reasons,
            "evidence": [telemetry_rel] + [_rel(run_dir, p) for p in sorted(inj_candidates)],
        }

    # ---- gnm_firstlight
    subsystems["gnm_firstlight"] = _marker_evaluate(
        text,
        captures,
        run_dir,
        pass_patterns=[r"first-light:\s*RESULT PASS", r"first-light:\s*frame \d+ presented .*rejected=0"],
        fail_patterns=[
            r"first-light:\s*RESULT FAIL",
            r"first-light:.*failed",
            r"first-light:\s*stats check failed",
        ],
        capture_patterns=["captures/gnm_firstlight.png", "captures/gnm_firstlight.jpg", "captures/gnm_firstlight.jpeg"],
        trigger_patterns=[r"first-light:"],
        pending_reason="no first-light log marker or capture yet (PSBC shaders + on-console run pending)",
    )

    # ---- ui_2d
    subsystems["ui_2d"] = _marker_evaluate(
        text,
        captures,
        run_dir,
        pass_patterns=[r"ui_2d:\s*RESULT PASS"],
        fail_patterns=[r"ui_2d:\s*RESULT FAIL", r"ui_2d:.*failed"],
        capture_patterns=["captures/ui_2d.png", "captures/ui_2d.jpg", "captures/ui_2d.jpeg"],
        trigger_patterns=[r"ui_2d:"],
        pending_reason="no UI 2D device evidence yet (dg_ps4_ui2d on-console run pending)",
    )

    # ---- audio (native telemetry key contract)
    required_tokens = ["open=true", "running=true", "sampleRate=48000", "channels=2", "deviceErrors=0"]
    audio_fail = _has(r"audio:\s*RESULT FAIL", text) or _has(r"deviceErrors=(?!0(?![0-9]))\d+", text)
    audio_trigger = _has(r"open=|running=|sampleRate=|deviceErrors=|audio:\s*RESULT", text)
    if not audio_trigger:
        subsystems["audio"] = {
            "status": "pending",
            "reasons": ["no audio telemetry keys yet (device audio harness pending)"],
            "evidence": [],
        }
    else:
        audio_reasons = []
        if audio_fail:
            audio_reasons.append("audio failure marker or non-zero deviceErrors observed")
        for token in required_tokens:
            pattern = r"(?<![A-Za-z0-9_])" + re.escape(token) + r"(?![A-Za-z0-9_])"
            if not _has(pattern, text):
                audio_reasons.append(f"missing audio telemetry key: {token}")
        subsystems["audio"] = {
            "status": "fail" if audio_reasons else "pass",
            "reasons": audio_reasons,
            "evidence": [p for p in required_tokens if _has(r"(?<![A-Za-z0-9_])" + re.escape(p) + r"(?![A-Za-z0-9_])", text)],
        }

    # ---- video
    subsystems["video"] = _marker_evaluate(
        text,
        captures,
        run_dir,
        pass_patterns=[r"video:\s*RESULT PASS"],
        fail_patterns=[r"video:\s*RESULT FAIL", r"video:.*failed"],
        capture_patterns=[
            "captures/video*.png",
            "captures/video*.jpg",
            "captures/video*.jpeg",
            "captures/video*.mp4",
            "captures/video*.webm",
            "captures/video*.mkv",
        ],
        trigger_patterns=[r"video:"],
        pending_reason="no video device evidence yet (on-device decoder/VideoOut check pending)",
    )

    # ---- pad
    subsystems["pad"] = _marker_evaluate(
        text,
        captures,
        run_dir,
        pass_patterns=[r"pad:\s*RESULT PASS"],
        fail_patterns=[r"pad:\s*RESULT FAIL", r"pad:.*failed"],
        capture_patterns=None,
        trigger_patterns=[r"pad:\s*RESULT|pad:.*failed"],
        pending_reason="no DS4 mapping evidence yet (input wiring/on-console check pending)",
    )

    # ---- saves
    subsystems["saves"] = _marker_evaluate(
        text,
        captures,
        run_dir,
        pass_patterns=[r"saves?:\s*RESULT PASS"],
        fail_patterns=[r"saves?:\s*RESULT FAIL", r"saves?:.*failed"],
        capture_patterns=None,
        trigger_patterns=[r"saves?:\s*RESULT|saves?:.*failed"],
        pending_reason="no save/load evidence yet (PS4 save path check pending)",
    )

    # ---- console commands
    subsystems["console_commands"] = _marker_evaluate(
        text,
        captures,
        run_dir,
        pass_patterns=[r"console_commands:\s*RESULT PASS"],
        fail_patterns=[r"console_commands:\s*RESULT FAIL", r"console_commands:.*failed"],
        capture_patterns=None,
        trigger_patterns=[r"console_commands:\s*RESULT|console_commands:.*failed"],
        pending_reason="no on-console CLI evidence yet (console run pending)",
    )

    # ---- cleanup
    subsystems["cleanup"] = _marker_evaluate(
        text,
        captures,
        run_dir,
        pass_patterns=[r"cleanup:\s*RESULT PASS"],
        fail_patterns=[r"cleanup:\s*RESULT FAIL", r"cleanup:.*failed"],
        capture_patterns=None,
        trigger_patterns=[r"cleanup:\s*RESULT|cleanup:.*failed"],
        pending_reason="no cleanup record yet (run not executed on hardware)",
    )

    # ---- manifest
    manifest_file = manifest_path if manifest_path is not None else run_dir / "evidence_manifest.json"
    if not manifest_file.is_file():
        manifest = {"status": "missing", "checked": 0, "missing": 0, "mismatched": 0, "extra": 0}
        manifest["reasons"] = [f"evidence manifest missing: {manifest_file.name}"]
    else:
        verify = evidence_manifest.verify_manifest(run_dir, manifest_file)
        manifest = {
            "status": "ok" if verify["ok"] else "failed",
            "checked": verify["checked"],
            "missing": len(verify["missing"]),
            "mismatched": len(verify["mismatched"]),
            "extra": len(verify["extra"]),
            "reasons": list(verify["errors"]),
        }
        if verify["missing"]:
            manifest["reasons"].append("missing: " + ", ".join(verify["missing"]))
        if verify["mismatched"]:
            manifest["reasons"].append("mismatched: " + ", ".join(m["path"] for m in verify["mismatched"]))
        if verify["extra"]:
            manifest["reasons"].append("extra: " + ", ".join(verify["extra"]))
        try:
            manifest["sha256"] = evidence_manifest.sha256_file(manifest_file)
        except OSError:
            pass

    summary = {"pass": 0, "fail": 0, "pending": 0, "total": len(SUBSYSTEM_ORDER)}
    for name in SUBSYSTEM_ORDER:
        status = subsystems[name]["status"]
        summary[status] += 1
    if summary["fail"] > 0 or manifest["status"] == "failed":
        overall = "fail"
    elif summary["pending"] > 0 or manifest["status"] == "missing":
        overall = "fail" if (require_manifest and manifest["status"] == "missing") else "pending"
    else:
        overall = "pass"
    return {
        "schema": RUN_SCHEMA,
        "run_dir": str(run_dir),
        "evaluated_at": utc_now(),
        "full_startup": bool(full_startup),
        "strict_frames": bool(strict_frames),
        "memory_cap_mib": memory_cap_mib,
        "require_manifest": bool(require_manifest),
        "telemetry_file": _rel(run_dir, telemetry_file) if telemetry_file is not None else "",
        "manifest": manifest,
        "subsystems": subsystems,
        "summary": summary,
        "overall": overall,
    }


def cmd_evaluate(args: argparse.Namespace) -> int:
    run_dir = Path(args.dir)
    if not run_dir.is_dir():
        return fail(f"run directory not found: {run_dir}", 1)
    if args.memory_cap_mib <= 0:
        return fail("--memory-cap-mib must be positive", 1)
    host_override = ""
    if args.host:
        try:
            host_override = validate_host(args.host)
        except ValueError as exc:
            return fail(str(exc), 1)
    manifest_path = Path(args.manifest) if args.manifest else None
    evaluation = evaluate_run(
        run_dir,
        full_startup=args.full_startup,
        strict_frames=args.strict_frames,
        memory_cap_mib=args.memory_cap_mib,
        require_manifest=args.require_manifest,
        manifest_path=manifest_path,
    )
    record_path = run_dir / "run_record.json"
    existing: dict = {}
    if record_path.is_file():
        try:
            existing = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}
    record = {
        "schema": RUN_SCHEMA,
        "run_id": args.run_id or existing.get("run_id") or run_dir.name,
        "host": host_override or existing.get("host", ""),
        "created_at": existing.get("created_at") or utc_now(),
        "evaluated_at": evaluation["evaluated_at"],
        "full_startup": evaluation["full_startup"],
        "strict_frames": evaluation["strict_frames"],
        "memory_cap_mib": evaluation["memory_cap_mib"],
        "require_manifest": evaluation["require_manifest"],
        "overall": evaluation["overall"],
        "summary": evaluation["summary"],
        "manifest": evaluation["manifest"],
        "telemetry_file": evaluation["telemetry_file"],
        "subsystems": evaluation["subsystems"],
        "notes": existing.get("notes", ""),
    }
    if not args.no_write:
        try:
            write_text_lf(record_path, json.dumps(record, indent=2) + "\n")
        except OSError as exc:
            return fail(f"cannot write run record {record_path}: {exc}", 1)
    if args.json:
        print(json.dumps(record, indent=2))
    else:
        print(
            f"EVALUATE {run_dir} run_id={record['run_id']} overall={record['overall'].upper()} "
            f"pass={record['summary']['pass']} fail={record['summary']['fail']} "
            f"pending={record['summary']['pending']} manifest={record['manifest']['status']}"
        )
        for name in SUBSYSTEM_ORDER:
            entry = record["subsystems"][name]
            detail = "; ".join(entry["reasons"]) if entry["reasons"] else ", ".join(entry["evidence"])
            print(f"  {name:18s} {entry['status'].upper():7s} {detail}")
    if record["overall"] == "fail":
        return 2
    if record["overall"] == "pending":
        return 3
    return 0


# --------------------------------------------------------------------------- signoff
def render_signoff(record: dict) -> str:
    lines = [
        f"# PS4 device test release sign-off - run `{record.get('run_id', '')}`",
        "",
        f"- Host: `{record.get('host', '') or '(not set)'}`",
        f"- Created: {record.get('created_at', '')}",
        f"- Evaluated: {record.get('evaluated_at', '') or '(not evaluated)'}",
        f"- Startup profile: {'full-startup' if record.get('full_startup') else 'skeleton'}",
        f"- Overall: **{str(record.get('overall', 'pending')).upper()}**",
        "",
        "| Item | Status | Evidence / notes |",
        "| --- | --- | --- |",
    ]
    subsystems = record.get("subsystems", {})
    for name in SUBSYSTEM_ORDER:
        entry = subsystems.get(name, {})
        status = str(entry.get("status", "pending")).upper()
        notes = "; ".join(entry.get("reasons") or []) or ", ".join(entry.get("evidence") or []) or "-"
        lines.append(f"| `{name}` | {status} | {notes} |")
    manifest = record.get("manifest", {})
    m_status = str(manifest.get("status", "missing")).upper()
    m_notes = "; ".join(manifest.get("reasons") or []) or (
        f"checked={manifest.get('checked', 0)} sha256={manifest.get('sha256', '-')}"
    )
    lines.append(f"| Evidence manifest | {m_status} | {m_notes} |")
    summary = record.get("summary", {})
    lines.extend(
        [
            "",
            f"Summary: pass={summary.get('pass', 0)} fail={summary.get('fail', 0)} "
            f"pending={summary.get('pending', 0)} total={summary.get('total', len(SUBSYSTEM_ORDER))}.",
            "",
            "Status is PASS only for subsystems with verified on-console evidence; PENDING items are not signed off.",
            "Hardware items must be executed on a real PS4 test kit before release approval.",
            "",
        ]
    )
    return "\n".join(lines)


def _verify_signoff_fresh(run_dir: Path, record: dict) -> tuple[dict, list[str]]:
    """Re-evaluate current evidence and report any drift from run_record.json."""
    problems: list[str] = []
    raw_cap = record.get("memory_cap_mib", telemetry_check.DEFAULT_MEMORY_CAP_MIB)
    try:
        memory_cap_mib = float(raw_cap)
    except (TypeError, ValueError):
        memory_cap_mib = telemetry_check.DEFAULT_MEMORY_CAP_MIB
        problems.append("run_record.json has invalid memory_cap_mib")
    if memory_cap_mib <= 0:
        memory_cap_mib = telemetry_check.DEFAULT_MEMORY_CAP_MIB
        problems.append("run_record.json has non-positive memory_cap_mib")
    try:
        fresh = evaluate_run(
            run_dir,
            full_startup=bool(record.get("full_startup", False)),
            strict_frames=bool(record.get("strict_frames", False)),
            memory_cap_mib=memory_cap_mib,
            require_manifest=bool(record.get("require_manifest", False)),
        )
    except Exception as exc:  # noqa: BLE001 - fail closed on any evaluation error
        return {}, [f"cannot re-evaluate evidence during signoff: {exc}"]
    recorded_overall = str(record.get("overall", "pending")).lower()
    if fresh.get("overall") != recorded_overall:
        problems.append(
            f"run_record overall={recorded_overall} but current evidence evaluates to {fresh.get('overall')}"
        )
    recorded_subsystems = record.get("subsystems")
    fresh_subsystems = fresh.get("subsystems", {})
    if not isinstance(recorded_subsystems, dict):
        problems.append("run_record.json subsystems field is invalid")
    else:
        for name in SUBSYSTEM_ORDER:
            rec_status = str((recorded_subsystems.get(name) or {}).get("status", "missing"))
            fresh_status = str((fresh_subsystems.get(name) or {}).get("status", "missing"))
            if rec_status != fresh_status:
                problems.append(
                    f"run_record subsystem {name}={rec_status} but current evidence evaluates to {fresh_status}"
                )
        extra = sorted(set(recorded_subsystems) - set(SUBSYSTEM_ORDER))
        if extra:
            problems.append("run_record has unknown subsystems: " + ", ".join(extra))
    if record.get("summary") != fresh.get("summary"):
        problems.append("run_record summary does not match current evidence evaluation")
    recorded_manifest = record.get("manifest") if isinstance(record.get("manifest"), dict) else {}
    fresh_manifest = fresh.get("manifest", {})
    if recorded_overall == "pass" or str(recorded_manifest.get("status", "")).lower() == "ok":
        if fresh_manifest.get("status") != "ok":
            detail = "; ".join(fresh_manifest.get("reasons") or ["evidence manifest failed verification"])
            problems.append("evidence manifest no longer verifies: " + detail)
        else:
            recorded_sha = recorded_manifest.get("sha256")
            fresh_sha = fresh_manifest.get("sha256")
            if not recorded_sha:
                problems.append("run_record.json has no manifest sha256 binding; re-run evaluate")
            elif recorded_sha != fresh_sha:
                problems.append("evidence_manifest.json changed since evaluate (sha256 mismatch); re-run evaluate")
    return fresh, problems


def cmd_signoff(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if target.is_dir():
        run_dir = target
        record_path = target / "run_record.json"
    else:
        record_path = target
        run_dir = target.parent
    if not record_path.is_file():
        return fail(f"run record not found: {record_path}", 1)
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return fail(f"cannot read run record {record_path}: {exc}", 1)
    if not isinstance(record, dict) or record.get("schema") != RUN_SCHEMA:
        return fail(f"unexpected run record schema in {record_path}", 1)
    rendered = dict(record)
    fresh, problems = _verify_signoff_fresh(run_dir, record)
    if problems:
        rendered["overall"] = "fail"
        if fresh:
            rendered["subsystems"] = fresh.get("subsystems", record.get("subsystems", {}))
            rendered["summary"] = fresh.get("summary", record.get("summary", {}))
            manifest = dict(fresh.get("manifest", {}))
            reasons = list(manifest.get("reasons") or [])
            manifest["status"] = "failed"
            manifest["reasons"] = ["signoff re-verification failed: " + p for p in problems] + reasons
            rendered["manifest"] = manifest
        else:
            manifest = dict(record.get("manifest") or {})
            manifest["status"] = "failed"
            manifest["reasons"] = ["signoff re-verification failed: " + p for p in problems]
            rendered["manifest"] = manifest
    elif fresh:
        rendered["manifest"] = fresh.get("manifest", record.get("manifest", {}))
        rendered["subsystems"] = fresh.get("subsystems", record.get("subsystems", {}))
        rendered["summary"] = fresh.get("summary", record.get("summary", {}))
    text = render_signoff(rendered)
    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            write_text_lf(out_path, text)
        except OSError as exc:
            return fail(f"cannot write signoff {out_path}: {exc}", 1)
    else:
        print(text, end="")
    overall = str(rendered.get("overall", "pending")).lower()
    if args.out:
        print(f"SIGNOFF {args.out} overall={overall.upper()}")
    if args.strict:
        if overall == "fail":
            return 2
        if overall == "pending":
            return 3
    return 0


# --------------------------------------------------------------------------- cli
def fail(message: str, code: int) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PS4 device-test run workflow (plan/init-run/evaluate/signoff).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="build a deterministic dry-run bring-up step plan")
    p_plan.add_argument("host", help="console IP address or hostname")
    p_plan.add_argument("--run-id", default="run1", help="run identifier (default: run1)")
    p_plan.add_argument("--pkg", help="optional fake PKG to validate (magic 7fCNT + SHA-256)")
    p_plan.add_argument("--elf", help="optional ELF to validate (magic 7fELF + SHA-256)")
    p_plan.add_argument("--full-startup", action="store_true", help="plan/evaluate full six-milestone startup")
    p_plan.add_argument("--out", help="also write the JSON plan to this file")
    p_plan.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_plan.add_argument("--timeout", type=float, default=None, help="accepted for symmetry; must be positive")
    p_plan.add_argument("--dry-run", action="store_true", help="explicit no-op flag; plan never opens a socket")
    p_plan.set_defaults(func=cmd_plan)

    p_init = sub.add_parser("init-run", help="create run directory, run_record.json and checklist.md")
    p_init.add_argument("dir", help="run directory to create (e.g. runs/run1)")
    p_init.add_argument("--run-id", help="run identifier (default: run-<UTC timestamp>)")
    p_init.add_argument("--host", help="console IP address or hostname")
    p_init.add_argument("--full-startup", action="store_true", help="mark the run as full-startup profile")
    p_init.add_argument("--force", action="store_true", help="overwrite an existing run_record.json")
    p_init.add_argument("--dry-run", action="store_true", help="print planned files; write nothing")
    p_init.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_init.set_defaults(func=cmd_init_run)

    p_eval = sub.add_parser("evaluate", help="evaluate run evidence and update run_record.json")
    p_eval.add_argument("dir", help="run directory containing logs/captures")
    p_eval.add_argument("--run-id", help="override run_id stored in run_record.json")
    p_eval.add_argument("--host", help="override/record console host")
    p_eval.add_argument("--full-startup", action="store_true", help="require all six startup milestones")
    p_eval.add_argument("--strict-frames", action="store_true", help="fail on FRAME_STATS over_budget > 0")
    p_eval.add_argument(
        "--memory-cap-mib",
        type=float,
        default=telemetry_check.DEFAULT_MEMORY_CAP_MIB,
        help=f"MEMORY_TOTAL peak hard cap in MiB (default: {telemetry_check.DEFAULT_MEMORY_CAP_MIB})",
    )
    p_eval.add_argument("--require-manifest", action="store_true", help="treat a missing evidence manifest as failure")
    p_eval.add_argument("--manifest", help="path to evidence_manifest.json (default: DIR/evidence_manifest.json)")
    p_eval.add_argument("--no-write", action="store_true", help="do not write run_record.json")
    p_eval.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_eval.set_defaults(func=cmd_evaluate)

    p_sign = sub.add_parser("signoff", help="render a markdown release sign-off table")
    p_sign.add_argument("path", help="run directory or run_record.json")
    p_sign.add_argument("--out", help="write markdown table to this file")
    p_sign.add_argument("--strict", action="store_true", help="exit 2 on fail / 3 on pending")
    p_sign.set_defaults(func=cmd_signoff)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
