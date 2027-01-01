#!/usr/bin/env python3
"""Keep /var/jb/var/mobile/stats.txt fresh and log meaningful fleet changes.

Monitor-only: never dispatches or cancels agents. Stop with
`touch /var/jb/tmp/opencode/ps4-stats-daemon.stop`.
"""
import datetime
import pathlib
import os
import subprocess
import sys
import time

SCRIPTS = pathlib.Path("/var/jb/var/mobile/.local/share/opencode/files/scripts")
STATS_SCRIPT = SCRIPTS / "ps4-fleet-stats.py"
STATS = pathlib.Path("/var/jb/var/mobile/stats.txt")
OUT = pathlib.Path("/var/jb/tmp/opencode/stats-refresh.out")
ERR = pathlib.Path("/var/jb/tmp/opencode/stats-refresh.err")
LOG = pathlib.Path("/var/jb/tmp/opencode/ps4-stats-daemon.log")
STOP = pathlib.Path("/var/jb/tmp/opencode/ps4-stats-daemon.stop")
PIDFILE = pathlib.Path("/var/jb/tmp/opencode/ps4-stats-daemon.pid")
INTERVAL = 120


def now():
    return datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")


def log(msg):
    line = f"{now()} {msg}"
    print(line, flush=True)
    try:
        with LOG.open("a") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def body_without_timestamp(text):
    lines = text.rstrip("\n").splitlines()
    if lines and lines[0].startswith("Drunken Goddess PS4 fleet"):
        return "\n".join(lines[1:])
    return text.strip()


def main():
    if STOP.exists():
        log("stop file present; exiting")
        return 0
    try:
        if PIDFILE.exists():
            old_pid = int(PIDFILE.read_text().strip())
            os.kill(old_pid, 0)
            log(f"already running pid={old_pid}")
            return 0
    except (ValueError, OSError):
        pass
    PIDFILE.write_text(str(os.getpid()))
    prev_body = None
    last_heartbeat = 0.0
    log("monitor started")
    try:
        while True:
            if STOP.exists():
                log("stop file present; exiting")
                break
            try:
                with OUT.open("w") as out_fh, ERR.open("w") as err_fh:
                    p = subprocess.run(
                        [sys.executable, str(STATS_SCRIPT)],
                        stdout=out_fh,
                        stderr=err_fh,
                        timeout=170,
                    )
                if p.returncode == 0 and STATS.exists():
                    text = STATS.read_text()
                    body = body_without_timestamp(text)
                    if body != prev_body:
                        summary = " | ".join(text.splitlines()[1:4])
                        log("stats updated: " + summary)
                        prev_body = body
                    elif time.time() - last_heartbeat >= 600:
                        summary = " | ".join(text.splitlines()[1:4])
                        log("heartbeat: " + summary)
                        last_heartbeat = time.time()
                else:
                    err = ERR.read_text().strip().replace("\n", " ")[:300]
                    log(f"refresh failed rc={p.returncode} {err}")
            except subprocess.TimeoutExpired:
                log("refresh timeout")
            except Exception as exc:
                log(f"refresh error: {exc}")
            end = time.time() + INTERVAL
            while time.time() < end:
                if STOP.exists():
                    break
                time.sleep(5)
    finally:
        try:
            if PIDFILE.exists() and PIDFILE.read_text().strip() == str(os.getpid()):
                PIDFILE.unlink()
        except OSError:
            pass
    if STOP.exists():
        log("monitor stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
