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
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = [
    "ps4_probe.py",
    "ps4_payload.py",
    "ps4_ftp.py",
    "ps4_log_capture.py",
    "ps4debug_probe.py",
    "evidence_manifest.py",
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
