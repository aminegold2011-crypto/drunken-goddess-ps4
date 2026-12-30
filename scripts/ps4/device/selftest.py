#!/usr/bin/env python3
"""Offline self-test for the PS4 device helper scripts.

Runs the real helper scripts as subprocesses against loopback mock servers
(FTP, raw TCP payload loader, HTTP payload loader, Klog stream, ps4debug).
No PS4 hardware, network access, or credentials are required.

Usage:
  python scripts/ps4/device/selftest.py
"""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import posixpath
import secrets
import socket
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = [
    "ps4_probe.py",
    "ps4_payload.py",
    "ps4_ftp.py",
    "ps4_log_capture.py",
    "ps4debug_probe.py",
    "evidence_manifest.py",
    "telemetry_check.py",
    "device_run.py",
    "probe_run.py",
]
RESULTS: list[tuple[str, bool, str]] = []


def run(script: str, *args: object, env: dict[str, str] | None = None, unset: tuple[str, ...] = (), timeout: float = 30.0):
    full_env = os.environ.copy()
    for key in ("PS4_FTP_USER", "PS4_FTP_PASS", *unset):
        full_env.pop(key, None)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(HERE / script), *[str(a) for a in args]],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=full_env,
    )


def check(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(condition), detail))
    if condition:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}: {detail}")


def wait_for(predicate, timeout: float = 3.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return bool(predicate())


def make_png(width: int = 2, height: int = 2) -> bytes:
    """Build a small structurally valid RGB PNG fixture (CRCs + zlib IDAT)."""
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x20\x40\x60" * width for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def make_jpeg() -> bytes:
    """Minimal structurally valid JPEG: SOI + APP0/ JFIF + SOF0 1x1 + SOS + EOI."""
    app0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof0 = b"\x08\x00\x01\x00\x01\x01\x01\x11\x00"
    sos = b"\x01\x01\x00\x00\x3f\x00"
    return (
        b"\xff\xd8"
        + app0
        + b"\xff\xc0" + struct.pack(">H", len(sof0) + 2) + sof0
        + b"\xff\xda" + struct.pack(">H", len(sos) + 2) + sos
        + b"\x12\x34\xff\xd9"
    )


def make_mp4() -> bytes:
    """Minimal ISO-BMFF fixture: ftyp + non-empty moov + non-empty mdat."""
    def box(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload) + 8) + tag + payload

    ftyp = box(b"ftyp", b"isom" + struct.pack(">I", 0x200) + b"isomiso2")
    moov = box(b"moov", box(b"free", b""))
    mdat = box(b"mdat", b"\x00" * 16)
    return ftyp + moov + mdat


def make_webm() -> bytes:
    """Minimal EBML WebM fixture: EBML header with DocType + Segment + Cluster."""
    doctype = b"\x42\x82\x84webm"
    header = b"\x1a\x45\xdf\xa3" + bytes([0x80 | len(doctype)]) + doctype
    cluster = b"\x1f\x43\xb6\x75\x80"
    segment = b"\x18\x53\x80\x67" + bytes([0x80 | len(cluster)]) + cluster
    return header + segment


def write_manifest(run_dir: Path, run_id: str) -> subprocess.CompletedProcess[str]:
    return run("evidence_manifest.py", run_dir, "--run-id", run_id)


def write_passing_run(work: Path, name: str, run_id: str, telemetry: str) -> Path:
    """Create a synthetic fully-passing run directory (valid PNG captures, no manifest yet)."""
    run_dir = work / name
    run("device_run.py", "init-run", run_dir, "--run-id", run_id, "--host", "127.0.0.1")
    (run_dir / "logs" / "telemetry.log").write_text(telemetry, encoding="utf-8")
    (run_dir / "logs" / "firstlight.log").write_text(
        "\n".join(
            [
                "first-light: backend=ps4 1920x1080 frames=2",
                "first-light: frame 0 presented (frame_index=0 draw_calls=1 triangles=1 rejected=0)",
                "first-light: frame 1 presented (frame_index=1 draw_calls=1 triangles=1 rejected=0)",
                "first-light: RESULT PASS",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    png = make_png()
    (run_dir / "captures" / "gnm_firstlight.png").write_bytes(png)
    (run_dir / "captures" / "ui_2d.png").write_bytes(png)
    (run_dir / "captures" / "video.png").write_bytes(png)
    (run_dir / "logs" / "ui2d.log").write_text("ui_2d: RESULT PASS\n", encoding="utf-8")
    (run_dir / "logs" / "audio.log").write_text(
        "2026-12-29T12:00:00Z [INFO ] audio: ps4_audio open=true running=true sampleRate=48000 channels=2 deviceErrors=0\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "video.log").write_text("video: RESULT PASS 720p\n", encoding="utf-8")
    (run_dir / "logs" / "pad.log").write_text("pad: RESULT PASS Cross=Confirm Circle=Cancel\n", encoding="utf-8")
    (run_dir / "logs" / "saves.log").write_text("saves: RESULT PASS roundtrip ok\n", encoding="utf-8")
    (run_dir / "logs" / "fatal_injection.log").write_text(
        "2026-12-29T12:00:00Z [FATAL] crash: FATAL message=simulated fatal: demo crash path\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "console_commands.log").write_text("console_commands: RESULT PASS\n", encoding="utf-8")
    (run_dir / "logs" / "cleanup.log").write_text("cleanup: RESULT PASS\n", encoding="utf-8")
    return run_dir


# --------------------------------------------------------------------------- mocks
class MockTcpSink:
    """Accepts TCP connections; records bytes until EOF or sends fixed bytes then closes."""

    def __init__(self, send_bytes: bytes = b"") -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(16)
        self.port = self.sock.getsockname()[1]
        self.send_bytes = send_bytes
        self.received: list[bytes] = []
        self.lock = threading.Lock()
        self.stop = False
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        self.sock.settimeout(0.2)
        while not self.stop:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn: socket.socket) -> None:
        try:
            conn.settimeout(2.0)
            if self.send_bytes:
                try:
                    conn.sendall(self.send_bytes)
                except OSError:
                    pass
                return
            chunks: list[bytes] = []
            while True:
                try:
                    chunk = conn.recv(65536)
                except OSError:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
            with self.lock:
                self.received.append(b"".join(chunks))
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def wait_count(self, count: int, timeout: float = 3.0) -> list[bytes]:
        wait_for(lambda: len(self.received) >= count, timeout)
        with self.lock:
            return list(self.received)

    def close(self) -> None:
        self.stop = True
        try:
            self.sock.close()
        except OSError:
            pass


class MockPayloadHttp:
    def __init__(self) -> None:
        self.posts: list[bytes] = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0") or 0)
                body = self.rfile.read(length) if length else b""
                if self.path == "/status":
                    payload = json.dumps({"status": "ready"}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                elif self.path == "/":
                    outer.posts.append(body)
                    payload = b"ok"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, *_args) -> None:
                return

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


class MockPs4Debug:
    def __init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        self.notifies: list[tuple[int, bytes]] = []
        self.stop = False
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        self.sock.settimeout(0.2)
        while not self.stop:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    @staticmethod
    def _recv_exact(conn: socket.socket, count: int) -> bytes:
        buf = bytearray()
        while len(buf) < count:
            chunk = conn.recv(count - len(buf))
            if not chunk:
                raise EOFError
            buf.extend(chunk)
        return bytes(buf)

    def _handle(self, conn: socket.socket) -> None:
        try:
            conn.settimeout(3.0)
            while True:
                try:
                    header = self._recv_exact(conn, 12)
                except (EOFError, OSError):
                    break
                magic, cmd, datalen = struct.unpack("<III", header)
                if magic != 0xFFAABBCC:
                    break
                data = self._recv_exact(conn, datalen) if datalen else b""
                if cmd == 0xBD000001:  # CMD_VERSION
                    version = b"1.2"
                    conn.sendall(struct.pack("<I", len(version)) + version)
                elif cmd == 0xBDDD0004:  # CMD_CONSOLE_NOTIFY
                    msg_type, text_len = struct.unpack("<II", data[:8])
                    text = self._recv_exact(conn, text_len) if text_len else b""
                    self.notifies.append((msg_type, text))
                    conn.sendall(struct.pack("<I", 0x80000000))
                else:
                    conn.sendall(struct.pack("<I", 0xF0000001))
        except (OSError, EOFError, struct.error):
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def close(self) -> None:
        self.stop = True
        try:
            self.sock.close()
        except OSError:
            pass


class MockFtpState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.dirs: set[str] = {"/"}
        self.files: dict[str, bytes] = {}
        self.users: list[str] = []
        self.passwords: list[str] = []
        self.commands: list[str] = []
        self.support_mlsd = True

    def add_dir(self, path: str) -> None:
        current = ""
        for part in [p for p in path.split("/") if p]:
            current += "/" + part
            self.dirs.add(current)

    def add_file(self, path: str, data: bytes) -> None:
        path = posixpath.normpath(path)
        self.add_dir(posixpath.dirname(path))
        self.files[path] = data

    @staticmethod
    def resolve(cwd: str, path: str) -> str:
        if not path:
            resolved = cwd
        elif path.startswith("/"):
            resolved = path
        else:
            resolved = posixpath.join(cwd, path)
        resolved = posixpath.normpath(resolved)
        if not resolved.startswith("/"):
            resolved = "/" + resolved
        return resolved


class MockFtpServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, state: MockFtpState) -> None:
        self.state = state
        super().__init__(("127.0.0.1", 0), MockFtpHandler)
        self.port = self.server_address[1]


class MockFtpHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        try:
            self._handle()
        except (OSError, EOFError, ConnectionError):
            pass

    def _handle(self) -> None:
        state: MockFtpState = self.server.state  # type: ignore[attr-defined]
        conn: socket.socket = self.request
        cwd = "/"
        passive: socket.socket | None = None
        buf = b""

        def send(text: str) -> None:
            conn.sendall(text.encode("utf-8") + b"\r\n")

        def readline() -> str | None:
            nonlocal buf
            while b"\r\n" not in buf:
                chunk = conn.recv(4096)
                if not chunk:
                    return None
                buf += chunk
            line, buf = buf.split(b"\r\n", 1)
            return line.decode("utf-8", "replace")

        def open_pasv() -> int:
            nonlocal passive
            if passive is not None:
                passive.close()
            passive = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            passive.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            passive.bind(("127.0.0.1", 0))
            passive.listen(1)
            passive.settimeout(5.0)
            return passive.getsockname()[1]

        def send_data(payload: bytes) -> None:
            nonlocal passive
            assert passive is not None
            data_conn, _ = passive.accept()
            try:
                data_conn.sendall(payload)
            finally:
                data_conn.close()
                passive.close()
                passive = None

        def recv_data() -> bytes:
            nonlocal passive
            assert passive is not None
            data_conn, _ = passive.accept()
            chunks: list[bytes] = []
            try:
                while True:
                    chunk = data_conn.recv(65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
            finally:
                data_conn.close()
                passive.close()
                passive = None
            return b"".join(chunks)

        def listing_lines(directory: str, mlsd: bool) -> list[str]:
            lines: list[str] = []
            prefix = directory.rstrip("/") + "/"
            children_dirs = set()
            for entry in state.dirs:
                if entry != directory and entry.startswith(prefix):
                    rest = entry[len(prefix):]
                    if rest and "/" not in rest:
                        children_dirs.add(rest)
            children_files = {}
            for fpath, data in state.files.items():
                if posixpath.dirname(fpath) == directory:
                    children_files[posixpath.basename(fpath)] = data
            if mlsd:
                for name in sorted(children_dirs):
                    lines.append(f"type=dir;modify=20260101000000; {name}")
                for name in sorted(children_files):
                    lines.append(f"type=file;size={len(children_files[name])};modify=20260101000000; {name}")
            else:
                for name in sorted(children_dirs):
                    lines.append(f"drwxr-xr-x 1 ps4 ps4 0 Jan 01 00:00 {name}")
                for name in sorted(children_files):
                    lines.append(f"-rw-r--r-- 1 ps4 ps4 {len(children_files[name])} Jan 01 00:00 {name}")
            return lines

        send("220 mock PS4 FTP ready")
        while True:
            line = readline()
            if line is None:
                break
            parts = line.split(" ", 1)
            verb = parts[0].upper()
            arg = parts[1] if len(parts) > 1 else ""
            with state.lock:
                state.commands.append(verb)
            if verb == "USER":
                state.users.append(arg)
                send("331 Password required")
            elif verb == "PASS":
                state.passwords.append(arg)
                send("230 Logged in")
            elif verb == "TYPE":
                send("200 Type set")
            elif verb == "PWD":
                send(f'257 "{cwd}" is current directory')
            elif verb == "CWD":
                target = state.resolve(cwd, arg.strip())
                if target in state.dirs:
                    cwd = target
                    send("250 Directory changed")
                else:
                    send("550 No such directory")
            elif verb == "MKD":
                target = state.resolve(cwd, arg.strip())
                if target in state.dirs:
                    send("550 File exists")
                else:
                    state.add_dir(target)
                    send(f'257 "{target}" created')
            elif verb == "PASV":
                port = open_pasv()
                p1, p2 = divmod(port, 256)
                send(f"227 Entering Passive Mode (127,0,0,1,{p1},{p2})")
            elif verb == "MLSD":
                if not state.support_mlsd:
                    send("502 Command not implemented")
                    continue
                target = state.resolve(cwd, arg.strip())
                if target not in state.dirs:
                    send("550 No such directory")
                    continue
                lines = listing_lines(target, True)
                payload = ("\r\n".join(lines) + ("\r\n" if lines else "")).encode("utf-8")
                send("150 Opening data connection")
                send_data(payload)
                send("226 Transfer complete")
            elif verb == "LIST":
                target = state.resolve(cwd, arg.strip())
                if target in state.dirs:
                    lines = listing_lines(target, False)
                elif target in state.files:
                    data = state.files[target]
                    lines = [f"-rw-r--r-- 1 ps4 ps4 {len(data)} Jan 01 00:00 {posixpath.basename(target)}"]
                else:
                    send("550 No such file or directory")
                    continue
                payload = ("\r\n".join(lines) + ("\r\n" if lines else "")).encode("utf-8")
                send("150 Opening data connection")
                send_data(payload)
                send("226 Transfer complete")
            elif verb == "RETR":
                target = state.resolve(cwd, arg.strip())
                if target not in state.files:
                    send("550 No such file")
                    continue
                send("150 Opening data connection")
                send_data(state.files[target])
                send("226 Transfer complete")
            elif verb == "STOR":
                target = state.resolve(cwd, arg.strip())
                send("150 Ok to send data")
                data = recv_data()
                state.add_file(target, data)
                send("226 Transfer complete")
            elif verb == "DELE":
                target = state.resolve(cwd, arg.strip())
                if target not in state.files:
                    send("550 No such file")
                else:
                    del state.files[target]
                    send("250 File deleted")
            elif verb == "RMD":
                target = state.resolve(cwd, arg.strip())
                prefix = target.rstrip("/") + "/"
                if target not in state.dirs or target == "/":
                    send("550 No such directory")
                elif any(p.startswith(prefix) for p in state.files) or any(
                    d.startswith(prefix) for d in state.dirs
                ):
                    send("550 Directory not empty")
                else:
                    state.dirs.discard(target)
                    send("250 Directory removed")
            elif verb == "QUIT":
                send("221 Goodbye")
                break
            else:
                send("502 Command not implemented")


# --------------------------------------------------------------------------- tests
def main() -> int:
    ftp_state = MockFtpState()
    ftp_state.add_file("/user/av_contents/photo/GAME/CUSA00001/20260101_120000_aaaaaaaa.jpg", b"old-photo")
    ftp_state.add_file("/user/av_contents/photo/GAME/CUSA00001/20260202_130000_bbbbbbbb.jpg", b"new-photo")
    ftp_state.add_file("/user/av_contents/video/GAME/CUSA00001/20260115_090000_cccccccc.mp4", b"video-data")
    ftp_state.add_file("/user/av_contents/thumbnails/photo/GAME/CUSA00001/20260202_130000_bbbbbbbb.jpg", b"thumb")
    ftp_server = MockFtpServer(ftp_state)
    ftp_thread = threading.Thread(target=ftp_server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    ftp_thread.start()
    ftp_port = ftp_server.port

    bin_sink = MockTcpSink()
    http_sink = MockPayloadHttp()
    log_payload = b"klog line 1\nklog line 2\nklog line 3\nlast without newline"
    log_sink = MockTcpSink(send_bytes=log_payload)
    dbg_server = MockPs4Debug()

    # A port that was just bound then closed to obtain a refused connection.
    probe_tmp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe_tmp.bind(("127.0.0.1", 0))
    closed_port = probe_tmp.getsockname()[1]
    probe_tmp.close()

    try:
        with tempfile.TemporaryDirectory(prefix="dgps4-device-selftest-") as tmp:
            work = Path(tmp)

            # --help works for every helper
            for script in SCRIPTS:
                proc = run(script, "--help")
                check(f"help:{script}", proc.returncode == 0 and "usage" in proc.stdout.lower(), proc.stderr)

            # ps4_probe.py
            proc = run(
                "ps4_probe.py", "127.0.0.1", "--ports", f"{log_sink.port},{closed_port}",
                "--timeout", "0.5", "--json",
            )
            try:
                data = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                data = {}
            states = [entry["state"] for entry in data.get("ports", [])]
            check(
                "probe:mixed_ports",
                proc.returncode == 0 and len(states) == 2 and states[0] == "open" and states[1] != "open" and data.get("any_open") is True,
                f"rc={proc.returncode} states={states} stderr={proc.stderr}",
            )
            proc = run("ps4_probe.py", "127.0.0.1", "--ports", str(closed_port), "--timeout", "0.5")
            check("probe:no_open_exit2", proc.returncode == 2 and ("CLOSED" in proc.stdout or "TIMEOUT" in proc.stdout), f"rc={proc.returncode} out={proc.stdout!r}")

            # ps4_payload.py TCP + framing + HTTP + status
            payload = b"\x7fELF" + bytes(range(256)) * 4
            payload_path = work / "payload.bin"
            payload_path.write_bytes(payload)
            payload_sha = hashlib.sha256(payload).hexdigest()
            proc = run("ps4_payload.py", "127.0.0.1", payload_path, "--port", bin_sink.port, "--timeout", "2", "--json")
            got = bin_sink.wait_count(1)
            try:
                info = json.loads(proc.stdout)
            except json.JSONDecodeError:
                info = {}
            check(
                "payload:tcp_raw",
                proc.returncode == 0 and info.get("sent_bytes") == len(payload) and info.get("sha256") == payload_sha
                and len(got) >= 1 and got[0] == payload,
                f"rc={proc.returncode} info={info} stderr={proc.stderr}",
            )
            proc = run("ps4_payload.py", "127.0.0.1", payload_path, "--port", bin_sink.port, "--framing", "be32", "--timeout", "2")
            got = bin_sink.wait_count(2)
            check(
                "payload:tcp_be32",
                proc.returncode == 0 and len(got) >= 2 and got[1] == struct.pack(">I", len(payload)) + payload,
                f"rc={proc.returncode} stderr={proc.stderr}",
            )
            proc = run("ps4_payload.py", "127.0.0.1", payload_path, "--port", bin_sink.port, "--framing", "le32", "--timeout", "2")
            got = bin_sink.wait_count(3)
            check(
                "payload:tcp_le32",
                proc.returncode == 0 and len(got) >= 3 and got[2] == struct.pack("<I", len(payload)) + payload,
                f"rc={proc.returncode} stderr={proc.stderr}",
            )
            empty_path = work / "empty.bin"
            empty_path.write_bytes(b"")
            proc = run("ps4_payload.py", "127.0.0.1", empty_path, "--port", bin_sink.port)
            check("payload:empty_rejected", proc.returncode == 1, f"rc={proc.returncode}")

            proc = run("ps4_payload.py", "127.0.0.1", payload_path, "--port", http_sink.port, "--mode", "http", "--timeout", "3", "--json")
            wait_for(lambda: len(http_sink.posts) >= 1)
            check(
                "payload:http_upload",
                proc.returncode == 0 and len(http_sink.posts) >= 1 and http_sink.posts[0] == payload,
                f"rc={proc.returncode} stderr={proc.stderr} posts={len(http_sink.posts)}",
            )
            proc = run("ps4_payload.py", "127.0.0.1", "--port", http_sink.port, "--status", "--timeout", "3", "--json")
            try:
                status_info = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                status_info = {}
            check(
                "payload:http_status",
                proc.returncode == 0 and status_info.get("status") == "ready" and status_info.get("http_status") == 200,
                f"rc={proc.returncode} out={proc.stdout} stderr={proc.stderr}",
            )

            # ps4_ftp.py
            local_src = work / "upload.bin"
            src_bytes = b"dgps4 ftp selftest\n" * 20 + bytes(range(64))
            local_src.write_bytes(src_bytes)
            src_sha = hashlib.sha256(src_bytes).hexdigest()
            proc = run(
                "ps4_ftp.py", "put", "127.0.0.1", local_src, "/data/staging/run1/upload.bin",
                "--anonymous", "--port", ftp_port, "--makedirs", "--json",
            )
            try:
                put_info = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                put_info = {}
            check(
                "ftp:put_anonymous",
                proc.returncode == 0 and put_info.get("sha256") == src_sha
                and ftp_state.files.get("/data/staging/run1/upload.bin") == src_bytes
                and "anonymous" in ftp_state.users,
                f"rc={proc.returncode} info={put_info} stderr={proc.stderr}",
            )
            local_dst = work / "downloaded.bin"
            proc = run("ps4_ftp.py", "get", "127.0.0.1", "/data/staging/run1/upload.bin", local_dst, "--anonymous", "--port", ftp_port, "--json")
            try:
                get_info = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                get_info = {}
            check(
                "ftp:get",
                proc.returncode == 0 and local_dst.read_bytes() == src_bytes and get_info.get("sha256") == src_sha,
                f"rc={proc.returncode} info={get_info} stderr={proc.stderr}",
            )
            proc = run("ps4_ftp.py", "ls", "127.0.0.1", "/data/staging/run1", "--anonymous", "--port", ftp_port)
            check("ftp:ls_mlsd", proc.returncode == 0 and "upload.bin" in proc.stdout, f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}")
            ftp_state.support_mlsd = False
            proc = run("ps4_ftp.py", "ls", "127.0.0.1", "/data/staging/run1", "--anonymous", "--port", ftp_port)
            check("ftp:ls_list_fallback", proc.returncode == 0 and "upload.bin" in proc.stdout, f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}")
            ftp_state.support_mlsd = True
            proc = run("ps4_ftp.py", "mkdir", "127.0.0.1", "/data/newdir", "--anonymous", "--port", ftp_port, "--json")
            check("ftp:mkdir", proc.returncode == 0 and "/data/newdir" in ftp_state.dirs, f"rc={proc.returncode} err={proc.stderr!r}")
            ftp_state.add_file("/data/pkg/stage.pkg", b"staged-pkg")
            proc = run("ps4_ftp.py", "rmdir", "127.0.0.1", "/data/pkg", "--anonymous", "--port", ftp_port, "--json")
            check(
                "ftp:rmdir_nonempty_fails",
                proc.returncode == 2 and "/data/pkg" in ftp_state.dirs,
                f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}",
            )
            proc = run("ps4_ftp.py", "rm", "127.0.0.1", "/data/pkg/stage.pkg", "--anonymous", "--port", ftp_port, "--json")
            check(
                "ftp:rm",
                proc.returncode == 0 and "/data/pkg/stage.pkg" not in ftp_state.files,
                f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}",
            )
            proc = run("ps4_ftp.py", "rmdir", "127.0.0.1", "/data/pkg", "--anonymous", "--port", ftp_port, "--json")
            check(
                "ftp:rmdir_empty",
                proc.returncode == 0 and "/data/pkg" not in ftp_state.dirs,
                f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}",
            )

            # pull-latest: MLSD path
            cap_dir = work / "captures"
            proc = run("ps4_ftp.py", "pull-latest", "127.0.0.1", "--dest", cap_dir, "--kind", "photo", "--anonymous", "--port", ftp_port, "--json")
            try:
                cap_info = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                cap_info = {}
            downloaded = cap_dir / "20260202_130000_bbbbbbbb.jpg"
            check(
                "ftp:pull_latest_mlsd",
                proc.returncode == 0 and downloaded.is_file() and downloaded.read_bytes() == b"new-photo"
                and cap_info.get("candidates") == 2,
                f"rc={proc.returncode} info={cap_info} stderr={proc.stderr}",
            )
            # pull-latest: LIST fallback path + video kind
            ftp_state.support_mlsd = False
            cap_dir2 = work / "captures-video"
            proc = run("ps4_ftp.py", "pull-latest", "127.0.0.1", "--dest", cap_dir2, "--kind", "video", "--anonymous", "--port", ftp_port, "--json")
            ftp_state.support_mlsd = True
            try:
                cap_info2 = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                cap_info2 = {}
            vid = cap_dir2 / "20260115_090000_cccccccc.mp4"
            check(
                "ftp:pull_latest_list_fallback",
                proc.returncode == 0 and vid.is_file() and vid.read_bytes() == b"video-data" and cap_info2.get("kind") == "video",
                f"rc={proc.returncode} info={cap_info2} stderr={proc.stderr}",
            )
            cap_dir3 = work / "captures-any"
            proc = run("ps4_ftp.py", "pull-latest", "127.0.0.1", "--dest", cap_dir3, "--kind", "any", "--anonymous", "--port", ftp_port, "--json")
            try:
                cap_info3 = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                cap_info3 = {}
            check(
                "ftp:pull_latest_any",
                proc.returncode == 0 and cap_info3.get("name") == "20260202_130000_bbbbbbbb.jpg" and cap_info3.get("candidates") == 3,
                f"rc={proc.returncode} info={cap_info3} stderr={proc.stderr}",
            )

            # named-user auth via env; ephemeral test password generated at runtime
            ephemeral = secrets.token_urlsafe(12)
            proc = run(
                "ps4_ftp.py", "ls", "127.0.0.1", "/", "--user", "tester", "--password-env", "DGPS4_TEST_PW",
                "--port", ftp_port,
                env={"DGPS4_TEST_PW": ephemeral},
            )
            check(
                "ftp:user_env_auth_no_leak",
                proc.returncode == 0 and ftp_state.users[-1] == "tester" and ftp_state.passwords[-1] == ephemeral
                and ephemeral not in proc.stdout and ephemeral not in proc.stderr,
                f"rc={proc.returncode} err={proc.stderr!r}",
            )
            proc = run(
                "ps4_ftp.py", "ls", "127.0.0.1", "/", "--user", "tester", "--password-env", "DGPS4_TEST_PW",
                "--port", ftp_port, unset=("DGPS4_TEST_PW",),
            )
            check(
                "ftp:missing_password_fails_fast",
                proc.returncode == 1 and "DGPS4_TEST_PW" in proc.stderr,
                f"rc={proc.returncode} err={proc.stderr!r}",
            )

            # ps4_log_capture.py
            log_out = work / "klog.log"
            proc = run(
                "ps4_log_capture.py", "127.0.0.1", "--port", log_sink.port, "--out", log_out,
                "--seconds", "5", "--json",
            )
            try:
                log_info = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                log_info = {}
            check(
                "log_capture",
                proc.returncode == 0 and log_out.read_bytes() == log_payload
                and log_info.get("bytes") == len(log_payload) and log_info.get("sha256") == hashlib.sha256(log_payload).hexdigest()
                and log_info.get("newline_count") == log_payload.count(b"\n") and log_info.get("stop_reason") == "eof",
                f"rc={proc.returncode} info={log_info} stderr={proc.stderr}",
            )

            # ps4debug_probe.py
            proc = run("ps4debug_probe.py", "127.0.0.1", "--port", dbg_server.port, "--json")
            try:
                dbg_info = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                dbg_info = {}
            check("ps4debug:version", proc.returncode == 0 and dbg_info.get("version") == "1.2", f"rc={proc.returncode} info={dbg_info} stderr={proc.stderr}")
            proc = run("ps4debug_probe.py", "127.0.0.1", "--port", dbg_server.port, "--notify", "selftest marker", "--json")
            try:
                dbg_info2 = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                dbg_info2 = {}
            check(
                "ps4debug:notify",
                proc.returncode == 0 and dbg_info2.get("notify_ok") is True
                and dbg_info2.get("notify_status") == "0x80000000"
                and any(t == b"selftest marker" for _, t in dbg_server.notifies),
                f"rc={proc.returncode} info={dbg_info2} stderr={proc.stderr}",
            )

            # evidence_manifest.py
            ev_dir = work / "evidence"
            (ev_dir / "sub").mkdir(parents=True)
            (ev_dir / "a.txt").write_bytes(b"alpha\n")
            (ev_dir / "sub" / "b.log").write_bytes(b"beta\n" * 3)
            proc = run("evidence_manifest.py", ev_dir, "--run-id", "selftest-001", "--note", "local mock run")
            manifest_path = ev_dir / "evidence_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
            hashes = {f["path"]: f["sha256"] for f in manifest.get("files", [])}
            check(
                "evidence_manifest",
                proc.returncode == 0 and manifest.get("schema") == "dgps4.evidence.v1" and manifest.get("file_count") == 2
                and hashes.get("a.txt") == hashlib.sha256(b"alpha\n").hexdigest()
                and hashes.get("sub/b.log") == hashlib.sha256(b"beta\n" * 3).hexdigest()
                and manifest.get("run_id") == "selftest-001",
                f"rc={proc.returncode} manifest={manifest} stderr={proc.stderr}",
            )
            proc = run("evidence_manifest.py", ev_dir)
            manifest2 = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
            check(
                "evidence_manifest:excludes_self",
                proc.returncode == 0 and manifest2.get("file_count") == 2,
                f"rc={proc.returncode} count={manifest2.get('file_count')} stderr={proc.stderr}",
            )

            # ------------------------------------------------------------------ dry-run modes
            proc = run("ps4_probe.py", "10.255.255.1", "--dry-run", "--json")
            try:
                probe_dry = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                probe_dry = {}
            check(
                "dryrun:probe",
                proc.returncode == 0 and probe_dry.get("dry_run") is True
                and probe_dry.get("connect_attempted") is False
                and len(probe_dry.get("ports", [])) == 4
                and all(p.get("state") == "planned" for p in probe_dry.get("ports", [])),
                f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}",
            )
            proc = run("ps4_payload.py", "10.255.255.1", payload_path, "--dry-run", "--json")
            try:
                payload_dry = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                payload_dry = {}
            check(
                "dryrun:payload_file",
                proc.returncode == 0 and payload_dry.get("dry_run") is True
                and payload_dry.get("connect_attempted") is False
                and payload_dry.get("sha256") == payload_sha
                and payload_dry.get("bytes") == len(payload)
                and payload_dry.get("wire_bytes") == len(payload),
                f"rc={proc.returncode} info={payload_dry} err={proc.stderr!r}",
            )
            proc = run("ps4_payload.py", "10.255.255.1", payload_path, "--framing", "be32", "--dry-run", "--json")
            try:
                payload_dry_be = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                payload_dry_be = {}
            check(
                "dryrun:payload_be32",
                proc.returncode == 0 and payload_dry_be.get("wire_bytes") == len(payload) + 4
                and payload_dry_be.get("framing") == "be32",
                f"rc={proc.returncode} info={payload_dry_be}",
            )
            proc = run("ps4_payload.py", "10.255.255.1", "--status", "--dry-run", "--json")
            try:
                status_dry = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                status_dry = {}
            check(
                "dryrun:payload_status",
                proc.returncode == 0 and status_dry.get("mode") == "status"
                and status_dry.get("url") == "http://10.255.255.1:9090/status",
                f"rc={proc.returncode} info={status_dry}",
            )

            ftp_cmds_before = len(ftp_state.commands)
            proc = run("ps4_ftp.py", "ls", "10.255.255.1", "/", "--anonymous", "--dry-run", "--json")
            try:
                ftp_dry_ls = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                ftp_dry_ls = {}
            check(
                "dryrun:ftp_ls",
                proc.returncode == 0 and ftp_dry_ls.get("dry_run") is True
                and ftp_dry_ls.get("connect_attempted") is False
                and ftp_dry_ls.get("auth_plan", {}).get("mode") == "anonymous",
                f"rc={proc.returncode} info={ftp_dry_ls} err={proc.stderr!r}",
            )
            proc = run(
                "ps4_ftp.py", "put", "10.255.255.1", local_src, "/data/staging/upload.bin",
                "--anonymous", "--makedirs", "--dry-run", "--json",
            )
            try:
                ftp_dry_put = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                ftp_dry_put = {}
            check(
                "dryrun:ftp_put",
                proc.returncode == 0 and ftp_dry_put.get("sha256") == src_sha
                and ftp_dry_put.get("bytes") == len(src_bytes)
                and ftp_dry_put.get("makedirs") is True
                and ftp_dry_put.get("connect_attempted") is False,
                f"rc={proc.returncode} info={ftp_dry_put} err={proc.stderr!r}",
            )
            proc = run(
                "ps4_ftp.py", "pull-latest", "10.255.255.1", "--dest", work / "dry-captures",
                "--kind", "photo", "--anonymous", "--dry-run", "--json",
            )
            try:
                ftp_dry_pull = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                ftp_dry_pull = {}
            check(
                "dryrun:ftp_pull_latest",
                proc.returncode == 0 and ftp_dry_pull.get("command") == "pull-latest"
                and ftp_dry_pull.get("kind") == "photo"
                and not (work / "dry-captures").exists(),
                f"rc={proc.returncode} info={ftp_dry_pull}",
            )
            proc = run(
                "ps4_ftp.py", "put", "10.255.255.1", local_src, "/data/x.bin",
                "--user", "tester", "--password-env", "DGPS4_TEST_PW", "--dry-run", unset=("DGPS4_TEST_PW",),
            )
            check(
                "dryrun:ftp_missing_password_fails",
                proc.returncode == 1 and "DGPS4_TEST_PW" in proc.stderr,
                f"rc={proc.returncode} err={proc.stderr!r}",
            )
            check(
                "dryrun:ftp_no_server_contact",
                len(ftp_state.commands) == ftp_cmds_before,
                f"commands {ftp_cmds_before} -> {len(ftp_state.commands)}",
            )

            dry_log_out = work / "dry-klog.log"
            proc = run("ps4_log_capture.py", "10.255.255.1", "--port", "3232", "--out", dry_log_out, "--seconds", "5", "--dry-run", "--json")
            try:
                log_dry = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                log_dry = {}
            check(
                "dryrun:log_capture",
                proc.returncode == 0 and log_dry.get("dry_run") is True
                and log_dry.get("connect_attempted") is False
                and log_dry.get("out") == str(dry_log_out)
                and not dry_log_out.exists(),
                f"rc={proc.returncode} info={log_dry} err={proc.stderr!r}",
            )

            proc = run("ps4debug_probe.py", "10.255.255.1", "--notify", "selftest marker", "--dry-run", "--json")
            try:
                dbg_dry = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                dbg_dry = {}
            check(
                "dryrun:ps4debug",
                proc.returncode == 0 and dbg_dry.get("dry_run") is True
                and dbg_dry.get("connect_attempted") is False
                and dbg_dry.get("notify") is True
                and dbg_dry.get("notify_bytes") == len(b"selftest marker"),
                f"rc={proc.returncode} info={dbg_dry} err={proc.stderr!r}",
            )
            proc = run("ps4debug_probe.py", "http://bad-host", "--dry-run")
            check("dryrun:ps4debug_bad_host", proc.returncode != 0, f"rc={proc.returncode}")

            man_dry_dir = work / "manifest-dry"
            man_dry_dir.mkdir()
            (man_dry_dir / "one.txt").write_bytes(b"one\n")
            (man_dry_dir / "two.bin").write_bytes(b"two\n" * 4)
            proc = run("evidence_manifest.py", man_dry_dir, "--dry-run", "--json")
            try:
                man_dry = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                man_dry = {}
            check(
                "dryrun:evidence_manifest",
                proc.returncode == 0 and man_dry.get("dry_run") is True
                and man_dry.get("manifest_written") is False
                and man_dry.get("file_count") == 2
                and not (man_dry_dir / "evidence_manifest.json").exists(),
                f"rc={proc.returncode} info={man_dry} err={proc.stderr!r}",
            )

            # evidence_manifest.py --verify round-trip, extra/mismatch detection
            verify_dir = work / "manifest-verify"
            verify_dir.mkdir()
            (verify_dir / "x.txt").write_bytes(b"alpha\n")
            (verify_dir / "y.bin").write_bytes(b"beta\n" * 2)
            run("evidence_manifest.py", verify_dir, "--run-id", "verify-1")
            proc = run("evidence_manifest.py", verify_dir, "--verify", "--json")
            try:
                verify_ok = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                verify_ok = {}
            check(
                "manifest:verify_ok",
                proc.returncode == 0 and verify_ok.get("ok") is True and verify_ok.get("checked") == 2,
                f"rc={proc.returncode} info={verify_ok} err={proc.stderr!r}",
            )
            (verify_dir / "extra.txt").write_bytes(b"extra\n")
            proc = run("evidence_manifest.py", verify_dir, "--verify", "--json")
            try:
                verify_extra = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                verify_extra = {}
            check(
                "manifest:verify_extra_detected",
                proc.returncode == 2 and verify_extra.get("ok") is False and "extra.txt" in verify_extra.get("extra", []),
                f"rc={proc.returncode} info={verify_extra}",
            )
            (verify_dir / "extra.txt").unlink()
            (verify_dir / "x.txt").write_bytes(b"tampered\n")
            proc = run("evidence_manifest.py", verify_dir, "--verify", "--json")
            try:
                verify_bad = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                verify_bad = {}
            check(
                "manifest:verify_mismatch_detected",
                proc.returncode == 2 and verify_bad.get("ok") is False
                and any(m.get("path") == "x.txt" for m in verify_bad.get("mismatched", [])),
                f"rc={proc.returncode} info={verify_bad}",
            )
            (verify_dir / "x.txt").write_bytes(b"alpha\n")
            # control files at root must not break verification
            (verify_dir / "run_record.json").write_text("{}\n", encoding="utf-8")
            proc = run("evidence_manifest.py", verify_dir, "--verify", "--json")
            check("manifest:verify_ignores_control_files", proc.returncode == 0, f"rc={proc.returncode} out={proc.stdout!r}")

            # ------------------------------------------------------------------ telemetry_check.py
            telemetry_full = "\n".join(
                [
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=package_ready seq=3 t_ms=103 delta_ms=61 frames=0 mem_total_bytes=58720256 over_budget=0",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=title_ready seq=4 t_ms=615 delta_ms=512 frames=0 mem_total_bytes=192937984 over_budget=0",
                    "2026-12-29T12:00:00Z [WARN ] telemetry: FRAME_STATS frames=120 window=120 mean_ms=16.678 min_ms=16.000 p50_ms=16.667 p95_ms=16.667 p99_ms=16.667 max_ms=22.000 fps=59.96 over_budget=1 budget_ms=16.667",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=interactive_ready seq=5 t_ms=895 delta_ms=280 frames=120 mem_total_bytes=176160768 over_budget=0",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=6 t_ms=955 delta_ms=60 frames=120 mem_total_bytes=176160768 over_budget=0",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=176160768 peak_bytes=192937984",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=executable current_bytes=50331648 peak_bytes=50331648",
                ]
            ) + "\n"
            telemetry_full_path = work / "telemetry-full.log"
            telemetry_full_path.write_text(telemetry_full, encoding="utf-8")
            proc = run("telemetry_check.py", telemetry_full_path, "--full-startup", "--json")
            try:
                tfull = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                tfull = {}
            check(
                "telemetry:full_startup_pass",
                proc.returncode == 0 and tfull.get("ok") is True
                and tfull.get("missing_milestones") == []
                and tfull.get("fatal_count") == 0
                and tfull.get("frame_stats", {}).get("max_over_budget") == 1
                and tfull.get("memory", {}).get("total_peak_bytes") == 192937984
                and tfull.get("memory", {}).get("total_cap_bytes") == 2496 * 1024 * 1024,
                f"rc={proc.returncode} info={tfull} err={proc.stderr!r}",
            )
            proc = run("telemetry_check.py", telemetry_full_path, "--full-startup", "--strict-frames", "--json")
            try:
                tstrict = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                tstrict = {}
            check(
                "telemetry:strict_frames_fail",
                proc.returncode == 2 and tstrict.get("ok") is False
                and tstrict.get("frame_stats", {}).get("budget_violation") is True,
                f"rc={proc.returncode} info={tstrict}",
            )

            telemetry_skeleton = "\n".join(
                [
                    "klog noise line",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
                    "2026-12-29T12:00:00Z [INFO ] app: drunken_goddess 0.4.0 starting",
                    "2026-12-29T12:00:00Z [INFO ] app: startup complete",
                    "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=3 t_ms=95 delta_ms=53 frames=0 mem_total_bytes=56623104 over_budget=0",
                ]
            ) + "\n"
            telemetry_skeleton_path = work / "telemetry-skeleton.log"
            telemetry_skeleton_path.write_text(telemetry_skeleton, encoding="utf-8")
            proc = run("telemetry_check.py", telemetry_skeleton_path, "--json")
            try:
                tskel = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                tskel = {}
            check(
                "telemetry:skeleton_pass",
                proc.returncode == 0 and tskel.get("ok") is True and tskel.get("profile") == "skeleton"
                and tskel.get("sessions") == 1 and len(tskel.get("milestones", [])) == 3,
                f"rc={proc.returncode} info={tskel}",
            )
            proc = run("telemetry_check.py", telemetry_skeleton_path, "--full-startup", "--json")
            try:
                tskel_full = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                tskel_full = {}
            check(
                "telemetry:full_startup_missing_detected",
                proc.returncode == 2 and set(tskel_full.get("missing_milestones", [])) == {"package_ready", "title_ready", "interactive_ready"},
                f"rc={proc.returncode} info={tskel_full}",
            )

            telemetry_multi = "\n".join(
                [
                    "2026-12-29T11:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
                    "2026-12-29T11:00:00Z [FATAL] crash: FATAL message=previous run crash",
                    telemetry_skeleton.strip(),
                ]
            ) + "\n"
            telemetry_multi_path = work / "telemetry-multi.log"
            telemetry_multi_path.write_text(telemetry_multi, encoding="utf-8")
            proc = run("telemetry_check.py", telemetry_multi_path, "--json")
            try:
                tmulti = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                tmulti = {}
            check(
                "telemetry:last_session_only",
                proc.returncode == 0 and tmulti.get("ok") is True and tmulti.get("sessions") == 2
                and tmulti.get("fatal_count") == 0,
                f"rc={proc.returncode} info={tmulti}",
            )

            telemetry_fatal = telemetry_skeleton + "2026-12-29T12:00:01Z [FATAL] crash: FATAL message=simulated crash\n"
            telemetry_fatal_path = work / "telemetry-fatal.log"
            telemetry_fatal_path.write_text(telemetry_fatal, encoding="utf-8")
            proc = run("telemetry_check.py", telemetry_fatal_path, "--json")
            try:
                tfatal = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                tfatal = {}
            check(
                "telemetry:fatal_detected",
                proc.returncode == 2 and tfatal.get("ok") is False and tfatal.get("fatal_count") == 1,
                f"rc={proc.returncode} info={tfatal}",
            )

            telemetry_budget = telemetry_skeleton.replace(
                "name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
                "name=platform_ready seq=2 t_ms=500 delta_ms=500 frames=0 mem_total_bytes=56623104 over_budget=1",
            ).replace(
                "name=startup_complete seq=3 t_ms=95 delta_ms=53",
                "name=startup_complete seq=3 t_ms=553 delta_ms=53",
            )
            telemetry_budget_path = work / "telemetry-budget.log"
            telemetry_budget_path.write_text(telemetry_budget, encoding="utf-8")
            proc = run("telemetry_check.py", telemetry_budget_path, "--json")
            try:
                tbudget = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                tbudget = {}
            check(
                "telemetry:budget_violation_detected",
                proc.returncode == 2 and tbudget.get("ok") is False
                and len(tbudget.get("budget_violations", [])) >= 1,
                f"rc={proc.returncode} info={tbudget}",
            )

            telemetry_memory = telemetry_skeleton + "2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=3000000000 peak_bytes=3000000000\n"
            telemetry_memory_path = work / "telemetry-memory.log"
            telemetry_memory_path.write_text(telemetry_memory, encoding="utf-8")
            proc = run("telemetry_check.py", telemetry_memory_path, "--json")
            try:
                tmemory = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                tmemory = {}
            check(
                "telemetry:memory_violation_detected",
                proc.returncode == 2 and tmemory.get("ok") is False
                and len(tmemory.get("memory", {}).get("violations", [])) >= 1,
                f"rc={proc.returncode} info={tmemory}",
            )
            proc = run("telemetry_check.py", telemetry_full_path, "--memory-cap-mib", "3000", "--full-startup", "--json")
            check("telemetry:memory_cap_override", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")

            # ------------------------------------------------------------------ device_run.py
            proc1 = run("device_run.py", "plan", "192.168.1.50", "--run-id", "selftest", "--json")
            proc2 = run("device_run.py", "plan", "192.168.1.50", "--run-id", "selftest", "--json")
            try:
                plan_json = json.loads(proc1.stdout) if proc1.returncode == 0 else {}
            except json.JSONDecodeError:
                plan_json = {}
            check(
                "device_run:plan_deterministic",
                proc1.returncode == 0 and proc1.stdout == proc2.stdout
                and plan_json.get("schema") == "dgps4.device_plan.v1"
                and plan_json.get("dry_run") is True
                and plan_json.get("network_attempted") is False
                and len(plan_json.get("steps", [])) >= 24
                and any("ps4_probe.py" in " ".join(s["commands"]) for s in plan_json.get("steps", [])),
                f"rc={proc1.returncode} steps={len(plan_json.get('steps', []))} err={proc1.stderr!r}",
            )
            fake_pkg = work / "fake.pkg"
            fake_pkg.write_bytes(b"\x7fCNT" + b"\x00" * 64)
            fake_pkg_sha = hashlib.sha256(fake_pkg.read_bytes()).hexdigest()
            fake_elf = work / "fake.elf"
            fake_elf.write_bytes(b"\x7fELF" + b"\x00" * 64)
            plan_out = work / "plan.json"
            proc = run(
                "device_run.py", "plan", "192.168.1.50", "--run-id", "selftest", "--pkg", fake_pkg,
                "--elf", fake_elf, "--full-startup", "--out", plan_out, "--json",
            )
            try:
                plan_art = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                plan_art = {}
            check(
                "device_run:plan_artifacts",
                proc.returncode == 0 and plan_art.get("artifacts", {}).get("pkg", {}).get("sha256") == fake_pkg_sha
                and plan_art.get("artifacts", {}).get("elf", {}).get("magic_ok") is True
                and plan_art.get("full_startup") is True
                and plan_out.is_file() and json.loads(plan_out.read_text(encoding="utf-8")).get("run_id") == "selftest",
                f"rc={proc.returncode} info={plan_art} err={proc.stderr!r}",
            )
            bad_pkg = work / "bad.pkg"
            bad_pkg.write_bytes(b"not-a-pkg")
            proc = run("device_run.py", "plan", "192.168.1.50", "--pkg", bad_pkg)
            check("device_run:plan_bad_pkg_rejected", proc.returncode == 1 and "7f 43 4e 54" in proc.stderr, f"rc={proc.returncode} err={proc.stderr!r}")

            run1 = work / "run-pending"
            proc = run("device_run.py", "init-run", run1, "--run-id", "selftest-pending", "--host", "127.0.0.1", "--dry-run", "--json")
            try:
                init_dry = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                init_dry = {}
            check(
                "device_run:init_run_dry",
                proc.returncode == 0 and init_dry.get("dry_run") is True and init_dry.get("written") is False
                and not run1.exists(),
                f"rc={proc.returncode} info={init_dry} err={proc.stderr!r}",
            )
            proc = run("device_run.py", "init-run", run1, "--run-id", "selftest-pending", "--host", "127.0.0.1")
            record1 = json.loads((run1 / "run_record.json").read_text(encoding="utf-8")) if (run1 / "run_record.json").is_file() else {}
            checklist1 = (run1 / "checklist.md").read_text(encoding="utf-8") if (run1 / "checklist.md").is_file() else ""
            check(
                "device_run:init_run",
                proc.returncode == 0 and record1.get("schema") == "dgps4.device_run.v1"
                and record1.get("overall") == "pending"
                and len(record1.get("subsystems", {})) == 10
                and all(v.get("status") == "pending" for v in record1.get("subsystems", {}).values())
                and "gnm_firstlight" in checklist1 and "PENDING" in checklist1 and (run1 / "captures").is_dir(),
                f"rc={proc.returncode} record={record1} err={proc.stderr!r}",
            )
            proc = run("device_run.py", "init-run", run1, "--run-id", "dup")
            check("device_run:init_run_refuses_overwrite", proc.returncode == 1, f"rc={proc.returncode} err={proc.stderr!r}")
            proc = run("device_run.py", "evaluate", run1, "--json")
            try:
                eval_pending = json.loads(proc.stdout) if proc.returncode == 3 else {}
            except json.JSONDecodeError:
                eval_pending = {}
            check(
                "device_run:evaluate_pending_exit3",
                proc.returncode == 3 and eval_pending.get("overall") == "pending"
                and eval_pending.get("summary", {}).get("pending") == 10
                and eval_pending.get("summary", {}).get("fail") == 0
                and eval_pending.get("manifest", {}).get("status") == "missing",
                f"rc={proc.returncode} info={eval_pending} err={proc.stderr!r}",
            )
            proc = run("device_run.py", "signoff", run1, "--strict")
            check(
                "device_run:signoff_pending_strict_exit3",
                proc.returncode == 3 and "PENDING" in proc.stdout and "| `boot` | PENDING |" in proc.stdout,
                f"rc={proc.returncode} out={proc.stdout!r}",
            )

            # synthetic fully passing run
            run2 = work / "run-pass"
            run("device_run.py", "init-run", run2, "--run-id", "selftest-pass", "--host", "127.0.0.1")
            (run2 / "logs" / "telemetry.log").write_text(telemetry_skeleton, encoding="utf-8")
            (run2 / "logs" / "firstlight.log").write_text(
                "\n".join(
                    [
                        "first-light: backend=ps4 1920x1080 frames=2",
                        "first-light: frame 0 presented (frame_index=0 draw_calls=1 triangles=1 rejected=0)",
                        "first-light: frame 1 presented (frame_index=1 draw_calls=1 triangles=1 rejected=0)",
                        "first-light: RESULT PASS",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            png_fixture = make_png()
            (run2 / "captures" / "gnm_firstlight.png").write_bytes(png_fixture)
            (run2 / "captures" / "ui_2d.png").write_bytes(png_fixture)
            (run2 / "captures" / "video.png").write_bytes(png_fixture)
            (run2 / "logs" / "ui2d.log").write_text("ui_2d: RESULT PASS\n", encoding="utf-8")
            (run2 / "logs" / "audio.log").write_text(
                "2026-12-29T12:00:00Z [INFO ] audio: ps4_audio open=true running=true sampleRate=48000 channels=2 deviceErrors=0\n",
                encoding="utf-8",
            )
            (run2 / "logs" / "video.log").write_text("video: RESULT PASS 720p\n", encoding="utf-8")
            (run2 / "logs" / "pad.log").write_text("pad: RESULT PASS Cross=Confirm Circle=Cancel\n", encoding="utf-8")
            (run2 / "logs" / "saves.log").write_text("saves: RESULT PASS roundtrip ok\n", encoding="utf-8")
            (run2 / "logs" / "fatal_injection.log").write_text(
                "2026-12-29T12:00:00Z [FATAL] crash: FATAL message=simulated fatal: demo crash path\n",
                encoding="utf-8",
            )
            (run2 / "logs" / "console_commands.log").write_text("console_commands: RESULT PASS\n", encoding="utf-8")
            (run2 / "logs" / "cleanup.log").write_text("cleanup: RESULT PASS\n", encoding="utf-8")
            proc = run("evidence_manifest.py", run2, "--run-id", "selftest-pass")
            check("device_run:pass_manifest_created", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            proc = run("device_run.py", "evaluate", run2, "--json")
            try:
                eval_pass = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                eval_pass = {}
            statuses = {k: v.get("status") for k, v in eval_pass.get("subsystems", {}).items()} if eval_pass else {}
            check(
                "device_run:evaluate_pass_exit0",
                proc.returncode == 0 and eval_pass.get("overall") == "pass"
                and eval_pass.get("summary", {}).get("pass") == 10
                and eval_pass.get("summary", {}).get("fail") == 0
                and eval_pass.get("manifest", {}).get("status") == "ok"
                and all(statuses.get(name) == "pass" for name in statuses),
                f"rc={proc.returncode} statuses={statuses} err={proc.stderr!r} info={eval_pass}",
            )
            proc = run("device_run.py", "signoff", run2, "--out", run2 / "signoff.md", "--strict")
            sign_text = (run2 / "signoff.md").read_text(encoding="utf-8") if (run2 / "signoff.md").is_file() else ""
            check(
                "device_run:signoff_pass_strict_exit0",
                proc.returncode == 0 and "**PASS**" in sign_text and "| `boot` | PASS |" in sign_text
                and "| Evidence manifest | OK |" in sign_text,
                f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}",
            )
            proc = run("evidence_manifest.py", run2, "--verify", "--json")
            check("device_run:manifest_verify_after_evaluate_signoff", proc.returncode == 0, f"rc={proc.returncode} out={proc.stdout!r}")
            with (run2 / "logs" / "pad.log").open("a", encoding="utf-8") as handle:
                handle.write("tampered line\n")
            proc = run("device_run.py", "evaluate", run2, "--json")
            try:
                eval_tamper = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                eval_tamper = {}
            check(
                "device_run:evaluate_manifest_tamper_exit2",
                proc.returncode == 2 and eval_tamper.get("overall") == "fail"
                and eval_tamper.get("manifest", {}).get("status") == "failed"
                and eval_tamper.get("manifest", {}).get("mismatched", 0) >= 1,
                f"rc={proc.returncode} manifest={eval_tamper.get('manifest')}",
            )
            run("evidence_manifest.py", run2, "--run-id", "selftest-pass")
            proc = run("device_run.py", "evaluate", run2, "--full-startup", "--json")
            try:
                eval_full_missing = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                eval_full_missing = {}
            check(
                "device_run:full_startup_missing_fails_boot",
                proc.returncode == 2 and eval_full_missing.get("overall") == "fail"
                and eval_full_missing.get("subsystems", {}).get("boot", {}).get("status") == "fail",
                f"rc={proc.returncode} boot={eval_full_missing.get('subsystems', {}).get('boot')}",
            )

            # synthetic failing run: firstlight failure + audio wrong format
            run3 = work / "run-fail"
            run("device_run.py", "init-run", run3, "--run-id", "selftest-fail", "--host", "127.0.0.1")
            (run3 / "logs" / "firstlight.log").write_text(
                "first-light: Renderer::initialize(Ps4Gcm 1920x1080) failed: missing shader binary\n",
                encoding="utf-8",
            )
            (run3 / "logs" / "audio.log").write_text(
                "audio: open=true running=true sampleRate=44100 channels=1 deviceErrors=3\n",
                encoding="utf-8",
            )
            proc = run("device_run.py", "evaluate", run3, "--json")
            try:
                eval_fail = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                eval_fail = {}
            check(
                "device_run:evaluate_failure_exit2",
                proc.returncode == 2 and eval_fail.get("overall") == "fail"
                and eval_fail.get("subsystems", {}).get("gnm_firstlight", {}).get("status") == "fail"
                and eval_fail.get("subsystems", {}).get("audio", {}).get("status") == "fail"
                and eval_fail.get("subsystems", {}).get("boot", {}).get("status") == "pending"
                and eval_fail.get("summary", {}).get("fail") == 2
                and eval_fail.get("summary", {}).get("pending") == 8,
                f"rc={proc.returncode} summary={eval_fail.get('summary')} info={eval_fail}",
            )

            # ---------------------------------------------- p36 gate hardening regressions
            # HARDEN-1: signoff --strict must re-evaluate current evidence, not trust a stale record
            stale_run = write_passing_run(work, "run-hardening-signoff", "selftest-stale-signoff", telemetry_skeleton)
            proc = write_manifest(stale_run, "selftest-stale-signoff")
            check("hardening:signoff_fixture_manifest", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            proc = run("device_run.py", "evaluate", stale_run, "--json")
            check("hardening:signoff_fixture_evaluate_pass", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            proc = run("device_run.py", "signoff", stale_run, "--strict")
            check(
                "hardening:signoff_valid_strict_pass",
                proc.returncode == 0 and "**PASS**" in proc.stdout,
                f"rc={proc.returncode} out={proc.stdout[:200]!r}",
            )
            with (stale_run / "logs" / "cleanup.log").open("a", encoding="utf-8") as handle:
                handle.write("post-evaluate-tamper\n")
            proc = run("device_run.py", "signoff", stale_run, "--strict")
            check(
                "hardening:signoff_rejects_post_evaluate_tamper",
                proc.returncode == 2 and "**FAIL**" in proc.stdout
                and "signoff re-verification failed" in proc.stdout,
                f"rc={proc.returncode} out={proc.stdout[:300]!r}",
            )

            stale_sha_run = write_passing_run(work, "run-hardening-stale-sha", "selftest-stale-sha", telemetry_skeleton)
            write_manifest(stale_sha_run, "selftest-stale-sha")
            proc = run("device_run.py", "evaluate", stale_sha_run, "--json")
            check("hardening:stale_sha_fixture_evaluate_pass", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            with (stale_sha_run / "logs" / "pad.log").open("a", encoding="utf-8") as handle:
                handle.write("harmless appended line\n")
            write_manifest(stale_sha_run, "selftest-stale-sha")
            proc = run("device_run.py", "signoff", stale_sha_run, "--strict")
            check(
                "hardening:signoff_rejects_stale_manifest_sha",
                proc.returncode == 2 and "evidence_manifest.json changed since evaluate" in proc.stdout,
                f"rc={proc.returncode} out={proc.stdout[:300]!r}",
            )
            with (stale_sha_run / "logs" / "pad.log").open("a", encoding="utf-8") as handle:
                handle.write("pad: RESULT FAIL reason=post-evaluate\n")
            write_manifest(stale_sha_run, "selftest-stale-sha")
            proc = run("device_run.py", "signoff", stale_sha_run, "--strict")
            check(
                "hardening:signoff_rejects_rehashed_failure",
                proc.returncode == 2 and "**FAIL**" in proc.stdout
                and "run_record overall=pass but current evidence evaluates to fail" in proc.stdout,
                f"rc={proc.returncode} out={proc.stdout[:300]!r}",
            )

            # HARDEN-2: manifest verification rejects traversal, absolute, duplicate and malformed entries
            attack_dir = work / "manifest-hardening"
            attack_dir.mkdir()
            (attack_dir / "good.txt").write_bytes(b"good\n")
            proc = write_manifest(attack_dir, "selftest-manifest-hardening")
            check("hardening:manifest_attack_fixture", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            base_manifest = json.loads((attack_dir / "evidence_manifest.json").read_text(encoding="utf-8"))
            base_entries = list(base_manifest.get("files", []))
            outside = work / "outside-evidence.txt"
            outside.write_bytes(b"outside secret\n")
            out_bytes = outside.read_bytes()
            out_sha = hashlib.sha256(out_bytes).hexdigest()

            def verify_crafted(entries: list[dict], file_count: object = None) -> tuple[int, dict]:
                crafted = json.loads(json.dumps(base_manifest))
                crafted["files"] = entries
                crafted["file_count"] = len(entries) if file_count is None else file_count
                (attack_dir / "evidence_manifest.json").write_text(json.dumps(crafted, indent=2) + "\n", encoding="utf-8")
                proc = run("evidence_manifest.py", attack_dir, "--verify", "--json")
                try:
                    info = json.loads(proc.stdout)
                except json.JSONDecodeError:
                    info = {}
                return proc.returncode, info

            rc_tr, info_tr = verify_crafted(base_entries + [{"path": "../outside-evidence.txt", "bytes": len(out_bytes), "sha256": out_sha}])
            check(
                "hardening:manifest_traversal_rejected",
                rc_tr == 2 and info_tr.get("ok") is False
                and any("invalid manifest path" in e and ".." in e for e in info_tr.get("errors", [])),
                f"rc={rc_tr} info={info_tr}",
            )
            rc_abs, info_abs = verify_crafted(
                base_entries
                + [
                    {"path": outside.as_posix(), "bytes": len(out_bytes), "sha256": out_sha},
                    {"path": "/etc/passwd", "bytes": 1, "sha256": "0" * 64},
                ]
            )
            abs_errors = info_abs.get("errors", [])
            check(
                "hardening:manifest_absolute_paths_rejected",
                rc_abs == 2 and info_abs.get("ok") is False
                and any("drive-qualified" in e for e in abs_errors)
                and any("absolute or anchored" in e for e in abs_errors),
                f"rc={rc_abs} info={info_abs}",
            )
            rc_dup, info_dup = verify_crafted(base_entries + [dict(base_entries[0])])
            check(
                "hardening:manifest_duplicate_rejected",
                rc_dup == 2 and info_dup.get("ok") is False
                and any("duplicate manifest entry" in e for e in info_dup.get("errors", [])),
                f"rc={rc_dup} info={info_dup}",
            )
            rc_bad, info_bad = verify_crafted(base_entries + [{"path": "sub\\good.txt", "bytes": 5, "sha256": hashlib.sha256(b"good\n").hexdigest()}])
            check(
                "hardening:manifest_backslash_path_rejected",
                rc_bad == 2 and info_bad.get("ok") is False
                and any("backslash" in e for e in info_bad.get("errors", [])),
                f"rc={rc_bad} info={info_bad}",
            )
            rc_cnt, info_cnt = verify_crafted(base_entries, file_count=len(base_entries) + 1)
            check(
                "hardening:manifest_file_count_mismatch_rejected",
                rc_cnt == 2 and info_cnt.get("ok") is False
                and any("file_count mismatch" in e for e in info_cnt.get("errors", [])),
                f"rc={rc_cnt} info={info_cnt}",
            )

            trav_run = write_passing_run(work, "run-hardening-traversal", "selftest-traversal", telemetry_skeleton)
            write_manifest(trav_run, "selftest-traversal")
            proc = run("device_run.py", "evaluate", trav_run, "--json")
            check("hardening:traversal_fixture_pass", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            trav_manifest_path = trav_run / "evidence_manifest.json"
            trav_data = json.loads(trav_manifest_path.read_text(encoding="utf-8"))
            trav_data["files"].append({"path": "../outside-evidence.txt", "bytes": len(out_bytes), "sha256": out_sha})
            trav_data["file_count"] = len(trav_data["files"])
            trav_manifest_path.write_text(json.dumps(trav_data, indent=2) + "\n", encoding="utf-8")
            proc = run("device_run.py", "evaluate", trav_run, "--json")
            try:
                eval_trav = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                eval_trav = {}
            check(
                "hardening:evaluate_rejects_traversal_manifest",
                proc.returncode == 2 and eval_trav.get("overall") == "fail"
                and eval_trav.get("manifest", {}).get("status") == "failed"
                and any("invalid manifest path" in r for r in eval_trav.get("manifest", {}).get("reasons", [])),
                f"rc={proc.returncode} manifest={eval_trav.get('manifest')}",
            )

            # HARDEN-3: captures require structural validation, not magic bytes only
            cap_run = write_passing_run(work, "run-hardening-captures", "selftest-captures", telemetry_skeleton)
            write_manifest(cap_run, "selftest-captures")
            proc = run("device_run.py", "evaluate", cap_run, "--json")
            check("hardening:captures_fixture_pass", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            png_path = cap_run / "captures" / "gnm_firstlight.png"
            orig_png = png_path.read_bytes()

            def eval_capture_negative(name: str, payload: bytes, expected_substr: str = "") -> None:
                png_path.write_bytes(payload)
                write_manifest(cap_run, "selftest-captures")
                proc = run("device_run.py", "evaluate", cap_run, "--json")
                try:
                    ev = json.loads(proc.stdout) if proc.returncode == 2 else {}
                except json.JSONDecodeError:
                    ev = {}
                gnm = ev.get("subsystems", {}).get("gnm_firstlight", {})
                blob = " ".join(gnm.get("reasons", []))
                check(
                    name,
                    proc.returncode == 2 and ev.get("overall") == "fail"
                    and gnm.get("status") == "fail" and "invalid capture" in blob
                    and (not expected_substr or expected_substr in blob),
                    f"rc={proc.returncode} gnm={gnm}",
                )

            eval_capture_negative("hardening:truncated_9byte_png_rejected", b"\x89PNG\r\n\x1a\n\x00", "png")
            eval_capture_negative("hardening:magic_only_png_rejected", b"\x89PNG\r\n\x1a\n" + b"\x00" * 16, "png")
            corrupt_png = bytearray(orig_png)
            corrupt_png[-1] ^= 0xFF
            eval_capture_negative("hardening:png_crc_corruption_rejected", bytes(corrupt_png), "CRC")
            png_path.write_bytes(orig_png)
            write_manifest(cap_run, "selftest-captures")

            video_run = write_passing_run(work, "run-hardening-video", "selftest-video-formats", telemetry_skeleton)
            write_manifest(video_run, "selftest-video-formats")
            proc = run("device_run.py", "evaluate", video_run, "--json")
            check("hardening:video_fixture_pass", proc.returncode == 0, f"rc={proc.returncode} err={proc.stderr!r}")
            video_cap = video_run / "captures"

            def check_video_capture(name: str, payload: bytes, ext: str, expect_pass: bool) -> None:
                for existing in video_cap.glob("video.*"):
                    existing.unlink()
                target = video_cap / f"video{ext}"
                target.write_bytes(payload)
                write_manifest(video_run, "selftest-video-formats")
                proc = run("device_run.py", "evaluate", video_run, "--json")
                expected_rc = 0 if expect_pass else 2
                try:
                    ev = json.loads(proc.stdout) if proc.returncode == expected_rc else {}
                except json.JSONDecodeError:
                    ev = {}
                vid = ev.get("subsystems", {}).get("video", {})
                rel = f"captures/video{ext}"
                if expect_pass:
                    ok = (
                        proc.returncode == 0 and ev.get("overall") == "pass"
                        and vid.get("status") == "pass" and rel in vid.get("evidence", [])
                    )
                else:
                    ok = (
                        proc.returncode == 2 and ev.get("overall") == "fail"
                        and vid.get("status") == "fail"
                        and any("invalid capture" in r for r in vid.get("reasons", []))
                    )
                check(name, ok, f"rc={proc.returncode} video={vid}")
                target.unlink()

            check_video_capture("hardening:magic_only_jpeg_rejected", b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 16, ".jpg", False)
            check_video_capture("hardening:valid_jpeg_accepted", make_jpeg(), ".jpg", True)
            check_video_capture("hardening:magic_only_mp4_rejected", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 16, ".mp4", False)
            check_video_capture("hardening:valid_mp4_accepted", make_mp4(), ".mp4", True)
            check_video_capture("hardening:magic_only_webm_rejected", b"\x1a\x45\xdf\xa3" + b"\x00" * 16, ".webm", False)
            check_video_capture("hardening:valid_webm_accepted", make_webm(), ".webm", True)

            # ------------------------------------------------------------------ probe_run.py
            proc = run("probe_run.py", "selftest", "--json")
            try:
                probe_self = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                probe_self = {}
            check(
                "probe_run:selftest_pass",
                proc.returncode == 0
                and probe_self.get("ok") is True
                and probe_self.get("network_attempted") is False
                and probe_self.get("summary", {}).get("failed") == 0
                and probe_self.get("summary", {}).get("checks", 0) >= 18,
                f"rc={proc.returncode} summary={probe_self.get('summary')} err={proc.stderr!r}",
            )

            probe_elf = work / "dg_ps4_probe.elf"
            probe_elf.write_bytes(b"\x7fELF" + b"\x00" * 64)
            probe_elf_sha = hashlib.sha256(probe_elf.read_bytes()).hexdigest()
            p1 = run(
                "probe_run.py", "plan", "192.168.1.50", "--run-id", "selftest-probe",
                "--elf", probe_elf, "--json",
            )
            p2 = run(
                "probe_run.py", "plan", "192.168.1.50", "--run-id", "selftest-probe",
                "--elf", probe_elf, "--json",
            )
            try:
                probe_plan = json.loads(p1.stdout) if p1.returncode == 0 else {}
            except json.JSONDecodeError:
                probe_plan = {}
            check(
                "probe_run:plan_deterministic",
                p1.returncode == 0 and p1.stdout == p2.stdout
                and probe_plan.get("schema") == "dgps4.probe_plan.v1"
                and probe_plan.get("dry_run") is True
                and probe_plan.get("network_attempted") is False
                and probe_plan.get("hardware_executed") is False
                and probe_plan.get("status") == "PENDING_HARDWARE"
                and probe_plan.get("artifact", {}).get("sha256") == probe_elf_sha
                and probe_plan.get("artifact", {}).get("magic_ok") is True
                and len(probe_plan.get("steps", [])) >= 10
                and any("probe_run.py ingest" in " ".join(s["commands"]) for s in probe_plan.get("steps", []))
                and any("deviceErrors=0" in m for m in probe_plan.get("expected_evidence", {}).get("text_markers", [])),
                f"rc={p1.returncode} status={probe_plan.get('status')} err={p1.stderr!r}",
            )
            bad_probe_elf = work / "bad-probe.elf"
            bad_probe_elf.write_bytes(b"not-an-elf")
            proc = run("probe_run.py", "plan", "192.168.1.50", "--elf", bad_probe_elf)
            check(
                "probe_run:plan_bad_elf_rejected",
                proc.returncode == 1 and "ELF" in proc.stderr,
                f"rc={proc.returncode} err={proc.stderr!r}",
            )

            device_pass = work / "probe-device-pass.log"
            device_pass.write_text(
                "probe: schema=dgps4.probe.v1\n"
                "probe: mode=device platform=ps4-orbis device_backends=1 skip_video=0\n"
                "audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 "
                "callbacks=5 blocks_submitted=4 frames_rendered=5120 device_errors=0 media_frames=5120\n"
                "pad: RESULT PASS mapping=automated physical_mapping=manual polls=3 fresh_frames=3\n"
                "video: RESULT PASS width=1280 height=720 uploads=4 uploaded_frames=4 upload_failures=0\n"
                "cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1\n"
                "probe: RESULT PASS\n",
                encoding="utf-8",
            )
            proc = run("probe_run.py", "parse", device_pass, "--json")
            try:
                parse_pass = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                parse_pass = {}
            check(
                "probe_run:parse_device_pass",
                proc.returncode == 0
                and parse_pass.get("classification") == "hardware-pass"
                and parse_pass.get("hardware_evidence") is True
                and parse_pass.get("mode") == "device"
                and parse_pass.get("device_backends") is True
                and parse_pass.get("platform") == "ps4-orbis"
                and parse_pass.get("checks", {}).get("audio", {}).get("status") == "pass"
                and parse_pass.get("checks", {}).get("pad", {}).get("status") == "pass"
                and parse_pass.get("checks", {}).get("video", {}).get("status") == "pass"
                and parse_pass.get("checks", {}).get("cleanup", {}).get("status") == "pass",
                f"rc={proc.returncode} class={parse_pass.get('classification')} issues={parse_pass.get('issues')}",
            )

            device_pass_klog = work / "probe-device-pass-klog.log"
            device_pass_klog.write_text(
                "".join(
                    f"[Klog] 2026-12-29T12:00:00Z [INFO ] {line}\n"
                    for line in device_pass.read_text(encoding="utf-8").splitlines()
                ),
                encoding="utf-8",
            )
            proc = run("probe_run.py", "parse", device_pass_klog, "--json")
            try:
                parse_klog = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                parse_klog = {}
            check(
                "probe_run:parse_klog_prefixed",
                proc.returncode == 0
                and parse_klog.get("classification") == "hardware-pass"
                and len(parse_klog.get("canonical_lines", [])) == 7
                and all(line.startswith(("probe:", "audio:", "pad:", "video:", "cleanup:"))
                        for line in parse_klog.get("canonical_lines", [])),
                f"rc={proc.returncode} class={parse_klog.get('classification')} lines={len(parse_klog.get('canonical_lines', []))}",
            )

            device_fail = work / "probe-device-fail.log"
            device_fail.write_text(
                "probe: schema=dgps4.probe.v1\n"
                "probe: mode=device platform=ps4-orbis device_backends=1 skip_video=0\n"
                "audio: RESULT FAIL reason=device-errors callbacks=1\n"
                "pad: RESULT PASS mapping=automated physical_mapping=manual polls=3 fresh_frames=3\n"
                "video: RESULT PASS width=1280 height=720 uploads=4 uploaded_frames=4 upload_failures=0\n"
                "cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1\n"
                "probe: RESULT FAIL reason=checks-failed\n",
                encoding="utf-8",
            )
            proc = run("probe_run.py", "parse", device_fail, "--json")
            try:
                parse_fail = json.loads(proc.stdout) if proc.returncode == 2 else {}
            except json.JSONDecodeError:
                parse_fail = {}
            check(
                "probe_run:parse_device_fail",
                proc.returncode == 2
                and parse_fail.get("classification") == "hardware-fail"
                and parse_fail.get("hardware_evidence") is True
                and parse_fail.get("checks", {}).get("audio", {}).get("status") == "fail",
                f"rc={proc.returncode} class={parse_fail.get('classification')} issues={parse_fail.get('issues')}",
            )

            offline_log = work / "probe-host-offline.log"
            offline_log.write_text(
                "probe: schema=dgps4.probe.v1\n"
                "probe: mode=offline platform=windows-host device_backends=0 skip_video=0\n"
                "probe: offline audio PASS detail=host fake runtime rendered and submitted blocks\n"
                "probe: offline pad PASS detail=faked DS4 Cross/Circle mapped through integration\n"
                "probe: offline video PASS detail=faked VideoOut uploaded frames and completed flips\n"
                "probe: offline cleanup PASS detail=host fake resources released resources_held=0\n"
                "probe: RESULT PASS\n",
                encoding="utf-8",
            )
            proc = run("probe_run.py", "parse", offline_log, "--json")
            try:
                parse_offline = json.loads(proc.stdout) if proc.returncode == 3 else {}
            except json.JSONDecodeError:
                parse_offline = {}
            check(
                "probe_run:parse_offline_non_evidence",
                proc.returncode == 3
                and parse_offline.get("classification") == "offline-non-evidence"
                and parse_offline.get("hardware_evidence") is False
                and parse_offline.get("status") == "pending",
                f"rc={proc.returncode} class={parse_offline.get('classification')} issues={parse_offline.get('issues')}",
            )

            refusal_log = work / "probe-host-refusal.log"
            refusal_log.write_text(
                "probe: schema=dgps4.probe.v1\n"
                "probe: mode=device platform=windows-host device_backends=0\n"
                "probe: RESULT FAIL reason=device-backends-unavailable\n",
                encoding="utf-8",
            )
            proc = run("probe_run.py", "parse", refusal_log, "--json")
            try:
                parse_refusal = json.loads(proc.stdout) if proc.returncode == 3 else {}
            except json.JSONDecodeError:
                parse_refusal = {}
            check(
                "probe_run:parse_host_refusal_non_evidence",
                proc.returncode == 3
                and parse_refusal.get("classification") == "device-refused-non-evidence"
                and parse_refusal.get("hardware_evidence") is False,
                f"rc={proc.returncode} class={parse_refusal.get('classification')}",
            )

            probe_run_dir = work / "probe-run"
            run("device_run.py", "init-run", probe_run_dir, "--run-id", "selftest-probe", "--host", "127.0.0.1")
            proc = run("probe_run.py", "ingest", offline_log, "--run-dir", probe_run_dir, "--json")
            check(
                "probe_run:ingest_refuses_host_offline",
                proc.returncode == 3 and not (probe_run_dir / "logs" / "probe.log").exists(),
                f"rc={proc.returncode} err={proc.stderr!r}",
            )
            proc = run("probe_run.py", "ingest", device_pass, "--run-dir", probe_run_dir, "--json")
            probe_log = probe_run_dir / "logs" / "probe.log"
            try:
                ingest_json = json.loads(proc.stdout) if proc.returncode == 0 else {}
            except json.JSONDecodeError:
                ingest_json = {}
            probe_log_bytes = probe_log.read_bytes() if probe_log.is_file() else b""
            expected_probe_log = (
                device_pass.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
            )
            check(
                "probe_run:ingest_device_pass",
                proc.returncode == 0
                and ingest_json.get("classification") == "hardware-pass"
                and ingest_json.get("lines_written") == 7
                and probe_log_bytes == expected_probe_log
                and ingest_json.get("written_sha256") == hashlib.sha256(probe_log_bytes).hexdigest(),
                f"rc={proc.returncode} lines={ingest_json.get('lines_written')} err={proc.stderr!r}",
            )
            proc = run("probe_run.py", "ingest", device_pass, "--run-dir", probe_run_dir, "--json")
            check(
                "probe_run:ingest_refuses_overwrite_without_force",
                proc.returncode == 1 and "already exists" in proc.stderr,
                f"rc={proc.returncode} err={proc.stderr!r}",
            )
            capture_dir = probe_run_dir / "captures"
            capture_dir.mkdir(parents=True, exist_ok=True)
            (capture_dir / "video.png").write_bytes(make_png())
            proc = run("device_run.py", "evaluate", probe_run_dir, "--json")
            try:
                probe_eval = json.loads(proc.stdout) if proc.returncode in (0, 3) else {}
            except json.JSONDecodeError:
                probe_eval = {}
            check(
                "probe_run:ingested_evidence_evaluates",
                proc.returncode == 3
                and probe_eval.get("overall") == "pending"
                and probe_eval.get("summary", {}).get("pass") == 4
                and probe_eval.get("subsystems", {}).get("audio", {}).get("status") == "pass"
                and probe_eval.get("subsystems", {}).get("video", {}).get("status") == "pass"
                and probe_eval.get("subsystems", {}).get("pad", {}).get("status") == "pass"
                and probe_eval.get("subsystems", {}).get("cleanup", {}).get("status") == "pass",
                f"rc={proc.returncode} eval={ {k: probe_eval.get('subsystems', {}).get(k, {}).get('status') for k in ('audio', 'video', 'pad', 'cleanup')} }",
            )

            # static policy checks
            ascii_ok = True
            compile_ok = True
            banned_hits: list[str] = []
            banned = (
                "Dgps4" + "Fleet!",
                "BEGIN " + "PRIVATE" + " KEY",
                "gh" + "p_",
                "github_" + "pat_",
                "PROJECT_" + "TOKEN=",
            )
            for path in sorted(HERE.glob("*.py")):
                raw = path.read_bytes()
                try:
                    text = raw.decode("ascii")
                except UnicodeDecodeError:
                    ascii_ok = False
                    continue
                try:
                    compile(text, str(path), "exec")
                except SyntaxError:
                    compile_ok = False
                for needle in banned:
                    if needle in text:
                        banned_hits.append(f"{path.name}:{needle}")
            check("static:ascii_and_syntax", ascii_ok and compile_ok, f"ascii_ok={ascii_ok} compile_ok={compile_ok}")
            check("static:no_secret_literals", not banned_hits, ",".join(banned_hits))
    finally:
        for closer in (bin_sink.close, log_sink.close, http_sink.close, dbg_server.close):
            try:
                closer()
            except Exception:
                pass
        try:
            ftp_server.shutdown()
            ftp_server.server_close()
        except Exception:
            pass

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSELFTEST {len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILED: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
