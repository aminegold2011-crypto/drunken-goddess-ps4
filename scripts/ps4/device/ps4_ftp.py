#!/usr/bin/env python3
"""Minimal FTP helper for transferring files/evidence to and from a PS4.

Designed for GoldHEN's built-in FTP server (public default TCP 2121), but the
host and port are always command-line arguments and work with any compatible
server. No credentials are hardcoded:

  * --anonymous          explicitly request anonymous FTP login (ftplib default)
  * --user USER          use named login; password comes from the environment
                         variable named by --password-env (default PS4_FTP_PASS),
                         or from an interactive prompt when --prompt-password is
                         given. Passwords are never accepted on the command line,
                         never printed, and scripts never block on hidden prompts.

Subcommands:
  ls HOST [REMOTE]
  get HOST REMOTE LOCAL
  put HOST LOCAL REMOTE [--makedirs]
  mkdir HOST REMOTE
  rm HOST REMOTE
  rmdir HOST REMOTE
  pull-latest HOST --dest DIR [--kind photo|video|any] [--root /user/av_contents]

Every subcommand supports --dry-run: arguments, local files and auth settings
are validated, a plan is printed (with --json if requested), and no socket is
opened. rm/rmdir are explicit single-path cleanup operations; there is no
recursive delete.

Exit codes:
  0  success (or --dry-run plan printed)
  2  FTP/network error
  3  no matching capture found (pull-latest)
  1  usage/auth configuration error
"""
from __future__ import annotations

import argparse
import ftplib
import getpass
import hashlib
import json
import os
import posixpath
import re
import sys
from pathlib import Path

DEFAULT_PORT = 2121
DEFAULT_AV_ROOT = "/user/av_contents"
MEDIA_EXT = {
    "photo": (".jpg", ".jpeg", ".png"),
    "video": (".mp4", ".webm", ".mkv"),
}
_LIST_RE = re.compile(
    r"^([\-dl])\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s+(\w{3}\s+\d+\s+[\d:]+)\s+(.+)$"
)
_STAMP_RE = re.compile(r"(\d{8}_\d{6})")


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


def build_common_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"FTP port (default: {DEFAULT_PORT})")
    common.add_argument("--user", help="FTP username (or set PS4_FTP_USER); omit with --anonymous")
    common.add_argument(
        "--password-env",
        default="PS4_FTP_PASS",
        help="name of the environment variable holding the FTP password (default: PS4_FTP_PASS)",
    )
    common.add_argument(
        "--anonymous", action="store_true", help="use anonymous FTP login (no username/password)"
    )
    common.add_argument(
        "--prompt-password",
        action="store_true",
        help="prompt interactively for the named-user password when the env variable is not set",
    )
    common.add_argument("--timeout", type=float, default=10.0, help="socket timeout in seconds (default: 10)")
    common.add_argument(
        "--dry-run", action="store_true", help="validate arguments and print the plan; open no FTP connection"
    )
    common.add_argument("--json", action="store_true", help="emit machine-readable JSON summary")
    return common


def fail(message: str, code: int = 1) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return code


def resolve_credentials(args: argparse.Namespace, host: str) -> tuple[str | None, str | None]:
    env_user = os.environ.get("PS4_FTP_USER", "")
    user = args.user if args.user is not None else env_user
    if args.anonymous:
        if user:
            raise ValueError("use either --anonymous or --user/PS4_FTP_USER, not both")
        return None, None
    if not user:
        raise ValueError(
            "FTP auth not specified: pass --anonymous (common for GoldHEN's built-in FTP) "
            "or --user USER / set PS4_FTP_USER (password via PS4_FTP_PASS or prompt)."
        )
    if any(ch in user for ch in ("\r", "\n")):
        raise ValueError("invalid username")
    if args.password_env in os.environ:
        password = os.environ[args.password_env]
    elif args.prompt_password:
        password = getpass.getpass(f"FTP password for {user}@{host}: ")
    else:
        raise ValueError(
            f"FTP password not available: set environment variable {args.password_env}, "
            "pass --prompt-password, or use --anonymous if the server allows it."
        )
    if any(ch in password for ch in ("\r", "\n")):
        raise ValueError("invalid password characters")
    return user, password


def describe_auth_plan(args: argparse.Namespace) -> dict:
    """Validate auth configuration for --dry-run without reading or printing secrets."""
    env_user = os.environ.get("PS4_FTP_USER", "")
    user = args.user if args.user is not None else env_user
    if args.anonymous:
        if user:
            raise ValueError("use either --anonymous or --user/PS4_FTP_USER, not both")
        return {"mode": "anonymous"}
    if not user:
        raise ValueError(
            "FTP auth not specified: pass --anonymous (common for GoldHEN's built-in FTP) "
            "or --user USER / set PS4_FTP_USER (password via PS4_FTP_PASS or prompt)."
        )
    if any(ch in user for ch in ("\r", "\n")):
        raise ValueError("invalid username")
    if args.password_env in os.environ:
        source = f"env:{args.password_env}"
    elif args.prompt_password:
        source = "interactive-prompt"
    else:
        raise ValueError(
            f"FTP password not available: set environment variable {args.password_env}, "
            "pass --prompt-password, or use --anonymous if the server allows it."
        )
    return {"mode": f"user:{user}", "password_source": source}


def ftp_login(ftp: ftplib.FTP, user: str | None, password: str | None) -> None:
    if user is None:
        ftp.login()  # library anonymous convention: USER anonymous / PASS anonymous@
        return
    resp = ftp.sendcmd("USER " + user)
    if resp.startswith("331"):
        resp = ftp.sendcmd("PASS " + (password or ""))
    if not resp.startswith(("230", "202")):
        raise ftplib.error_perm(resp)


def open_ftp(args: argparse.Namespace, host: str) -> tuple[ftplib.FTP, str]:
    user, password = resolve_credentials(args, host)
    ftp = ftplib.FTP()
    ftp.encoding = "utf-8"
    ftp.errors = "replace"
    ftp.connect(host, args.port, timeout=args.timeout)
    try:
        ftp_login(ftp, user, password)
    except Exception:
        try:
            ftp.close()
        except Exception:
            pass
        raise
    return ftp, ("anonymous" if user is None else f"user:{user}")


def close_ftp(ftp: ftplib.FTP) -> None:
    try:
        ftp.quit()
    except Exception:
        pass
    try:
        ftp.close()
    except Exception:
        pass


def parse_list_line(line: str) -> dict | None:
    match = _LIST_RE.match(line.strip())
    if not match:
        return None
    kind, size, date, name = match.groups()
    if name in (".", ".."):
        return None
    return {
        "name": name,
        "type": "dir" if kind == "d" else "file",
        "size": int(size),
        "mtime": date,
    }


def list_entries(ftp: ftplib.FTP, path: str, allow_mlsd: bool = True) -> list[dict]:
    if allow_mlsd:
        try:
            entries: list[dict] = []
            for name, facts in ftp.mlsd(path):
                if name in (".", ".."):
                    continue
                raw_type = facts.get("type", "")
                etype = "dir" if raw_type in ("dir", "cdir", "pdir") else "file"
                size_text = str(facts.get("size", ""))
                entries.append(
                    {
                        "name": name,
                        "type": etype,
                        "size": int(size_text) if size_text.isdigit() else None,
                        "mtime": facts.get("modify"),
                    }
                )
            return entries
        except (ftplib.error_perm, ftplib.error_proto):
            pass
    ftp.cwd(path)
    lines: list[str] = []
    ftp.retrlines("LIST", lines.append)
    entries = []
    for line in lines:
        parsed = parse_list_line(line)
        if parsed:
            entries.append(parsed)
        elif line.strip() and not line.strip().lower().startswith("total "):
            entries.append({"name": line.strip(), "type": "unknown", "size": None, "mtime": None, "raw": line})
    return entries


def ensure_remote_dir(ftp: ftplib.FTP, remote_dir: str) -> None:
    parts = [part for part in remote_dir.split("/") if part]
    current = ""
    for part in parts:
        current += "/" + part
        try:
            ftp.mkd(current)
        except ftplib.error_perm:
            # Directory may already exist; verify by changing into it.
            try:
                ftp.cwd(current)
            except ftplib.error_perm as exc:
                raise ftplib.error_perm(f"cannot create or enter remote directory {current}: {exc}") from exc


def download_remote(ftp: ftplib.FTP, remote: str, local: Path) -> dict:
    local.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    total = 0
    tmp = local.with_name(local.name + ".part")
    try:
        with tmp.open("wb") as handle:
            def _sink(chunk: bytes) -> None:
                nonlocal total
                handle.write(chunk)
                digest.update(chunk)
                total += len(chunk)

            ftp.retrbinary("RETR " + remote, _sink)
        os.replace(tmp, local)
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    return {"remote": remote, "local": str(local), "bytes": total, "sha256": digest.hexdigest()}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cmd_ls(args: argparse.Namespace) -> int:
    remote = args.remote or "/"
    ftp, auth = open_ftp(args, args.host)
    try:
        entries = list_entries(ftp, remote)
    finally:
        close_ftp(ftp)
    if args.json:
        print(json.dumps({"host": args.host, "port": args.port, "remote": remote, "auth": auth, "entries": entries}, indent=2))
    else:
        print(f"LIST {args.host}:{args.port}{remote}")
        for entry in entries:
            if "raw" in entry:
                print(entry["raw"])
            else:
                kind = "DIR " if entry["type"] == "dir" else "FILE"
                size = "" if entry["size"] is None else str(entry["size"])
                print(f"{kind} {size:>10} {entry['name']}")
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    ftp, auth = open_ftp(args, args.host)
    try:
        result = download_remote(ftp, args.remote, Path(args.local))
    finally:
        close_ftp(ftp)
    result.update({"host": args.host, "port": args.port, "auth": auth})
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"GET {result['remote']} -> {result['local']} ({result['bytes']} bytes, sha256={result['sha256']})")
    return 0


def cmd_put(args: argparse.Namespace) -> int:
    local = Path(args.local)
    if not local.is_file():
        return fail(f"local file not found: {local}", 1)
    size = local.stat().st_size
    if size == 0:
        return fail(f"refusing to upload empty file: {local}", 1)
    digest = sha256_file(local)
    ftp, auth = open_ftp(args, args.host)
    try:
        if args.makedirs:
            parent = posixpath.dirname(args.remote.rstrip("/"))
            if parent and parent != "/":
                ensure_remote_dir(ftp, parent)
        with local.open("rb") as handle:
            ftp.storbinary("STOR " + args.remote, handle, blocksize=65536)
    finally:
        close_ftp(ftp)
    result = {
        "host": args.host,
        "port": args.port,
        "auth": auth,
        "local": str(local),
        "remote": args.remote,
        "bytes": size,
        "sha256": digest,
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"PUT {local} -> {args.remote} ({size} bytes, sha256={digest})")
    return 0


def cmd_mkdir(args: argparse.Namespace) -> int:
    ftp, _ = open_ftp(args, args.host)
    try:
        ftp.mkd(args.remote)
    finally:
        close_ftp(ftp)
    if args.json:
        print(json.dumps({"host": args.host, "port": args.port, "mkdir": args.remote, "ok": True}, indent=2))
    else:
        print(f"MKD {args.remote}")
    return 0


def cmd_rm(args: argparse.Namespace) -> int:
    ftp, auth = open_ftp(args, args.host)
    try:
        ftp.delete(args.remote)
    finally:
        close_ftp(ftp)
    if args.json:
        print(
            json.dumps(
                {"host": args.host, "port": args.port, "auth": auth, "remote": args.remote, "deleted": True},
                indent=2,
            )
        )
    else:
        print(f"RM {args.remote}")
    return 0


def cmd_rmdir(args: argparse.Namespace) -> int:
    ftp, auth = open_ftp(args, args.host)
    try:
        ftp.rmd(args.remote)
    finally:
        close_ftp(ftp)
    if args.json:
        print(
            json.dumps(
                {"host": args.host, "port": args.port, "auth": auth, "remote": args.remote, "removed": True},
                indent=2,
            )
        )
    else:
        print(f"RMD {args.remote}")
    return 0


def media_sort_key(entry: dict) -> tuple[str, str]:
    stamp = _STAMP_RE.search(entry["name"])
    return (stamp.group(1) if stamp else "", entry.get("mtime") or entry["name"])


def cmd_pull_latest(args: argparse.Namespace) -> int:
    if args.kind == "any":
        kinds = ("photo", "video")
    else:
        kinds = (args.kind,)
    base_root = args.root.rstrip("/") or "/"
    ftp, auth = open_ftp(args, args.host)
    found: list[dict] = []
    scanned = 0
    try:
        for kind in kinds:
            stack: list[tuple[str, int]] = [(f"{base_root}/{kind}", 0)]
            while stack and scanned < args.max_entries:
                path, depth = stack.pop()
                try:
                    entries = list_entries(ftp, path)
                except ftplib.error_perm:
                    continue
                for entry in entries:
                    scanned += 1
                    full = path.rstrip("/") + "/" + entry["name"]
                    if entry["type"] == "dir":
                        if depth < args.max_depth:
                            stack.append((full, depth + 1))
                    elif entry["type"] == "file" and entry["name"].lower().endswith(MEDIA_EXT[kind]):
                        found.append(
                            {
                                "kind": kind,
                                "path": full,
                                "name": entry["name"],
                                "size": entry["size"],
                                "mtime": entry.get("mtime"),
                            }
                        )
        if not found:
            return fail(f"no matching photo/video files under {base_root} (scanned {scanned} entries)", 3)
        found.sort(key=media_sort_key, reverse=True)
        chosen = found[0]
        dest_dir = Path(args.dest)
        result = download_remote(ftp, chosen["path"], dest_dir / chosen["name"])
    finally:
        close_ftp(ftp)
    result.update(
        {
            "host": args.host,
            "port": args.port,
            "auth": auth,
            "kind": chosen["kind"],
            "name": chosen["name"],
            "candidates": len(found),
        }
    )
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"CAPTURE {chosen['kind']} {result['remote']} -> {result['local']} "
            f"({result['bytes']} bytes, sha256={result['sha256']}, candidates={len(found)})"
        )
    return 0


def dry_run_command(args: argparse.Namespace) -> int:
    host = args.host
    record: dict = {
        "dry_run": True,
        "connect_attempted": False,
        "command": args.command,
        "host": host,
        "port": args.port,
        "auth_plan": describe_auth_plan(args),
        "timeout": args.timeout,
    }
    human = ""
    if args.command == "ls":
        remote = args.remote or "/"
        record["remote"] = remote
        human = f"DRY-RUN: would list {host}:{args.port}{remote}"
    elif args.command == "get":
        record.update({"remote": args.remote, "local": args.local})
        human = f"DRY-RUN: would GET {args.remote} -> {args.local}"
    elif args.command == "put":
        local = Path(args.local)
        if not local.is_file():
            return fail(f"local file not found: {local}", 1)
        size = local.stat().st_size
        if size == 0:
            return fail(f"refusing to upload empty file: {local}", 1)
        record.update(
            {
                "local": str(local),
                "remote": args.remote,
                "bytes": size,
                "sha256": sha256_file(local),
                "makedirs": bool(args.makedirs),
            }
        )
        human = f"DRY-RUN: would PUT {local} ({size} bytes, sha256={record['sha256']}) -> {args.remote}"
    elif args.command == "mkdir":
        record["remote"] = args.remote
        human = f"DRY-RUN: would MKD {args.remote}"
    elif args.command == "rm":
        record["remote"] = args.remote
        human = f"DRY-RUN: would RM {args.remote}"
    elif args.command == "rmdir":
        record["remote"] = args.remote
        human = f"DRY-RUN: would RMD {args.remote}"
    elif args.command == "pull-latest":
        record.update(
            {
                "dest": args.dest,
                "kind": args.kind,
                "root": args.root,
                "max_depth": args.max_depth,
                "max_entries": args.max_entries,
            }
        )
        human = (
            f"DRY-RUN: would pull newest {args.kind} capture under {args.root} -> {args.dest} "
            f"(max_depth={args.max_depth}, max_entries={args.max_entries})"
        )
    else:  # pragma: no cover - argparse restricts subcommands
        return fail(f"unknown command: {args.command}", 1)
    if args.json:
        print(json.dumps(record, indent=2))
    else:
        print(f"{human}; no connection attempted")
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = build_common_parser()
    parser = argparse.ArgumentParser(description="Minimal FTP helper for PS4 device testing (no hardcoded credentials).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ls = sub.add_parser("ls", parents=[common], help="list a remote directory")
    p_ls.add_argument("host", help="console IP address or hostname")
    p_ls.add_argument("remote", nargs="?", default="/", help="remote directory (default: /)")
    p_ls.set_defaults(func=cmd_ls)

    p_get = sub.add_parser("get", parents=[common], help="download one remote file")
    p_get.add_argument("host", help="console IP address or hostname")
    p_get.add_argument("remote", help="remote file path")
    p_get.add_argument("local", help="local destination file")
    p_get.set_defaults(func=cmd_get)

    p_put = sub.add_parser("put", parents=[common], help="upload one local file")
    p_put.add_argument("host", help="console IP address or hostname")
    p_put.add_argument("local", help="local source file")
    p_put.add_argument("remote", help="remote destination file path")
    p_put.add_argument("--makedirs", action="store_true", help="create missing remote parent directories")
    p_put.set_defaults(func=cmd_put)

    p_mkdir = sub.add_parser("mkdir", parents=[common], help="create a remote directory")
    p_mkdir.add_argument("host", help="console IP address or hostname")
    p_mkdir.add_argument("remote", help="remote directory path")
    p_mkdir.set_defaults(func=cmd_mkdir)

    p_rm = sub.add_parser("rm", parents=[common], help="delete one remote file (cleanup)")
    p_rm.add_argument("host", help="console IP address or hostname")
    p_rm.add_argument("remote", help="remote file path to delete")
    p_rm.set_defaults(func=cmd_rm)

    p_rmdir = sub.add_parser("rmdir", parents=[common], help="remove one empty remote directory (cleanup)")
    p_rmdir.add_argument("host", help="console IP address or hostname")
    p_rmdir.add_argument("remote", help="remote empty directory path")
    p_rmdir.set_defaults(func=cmd_rmdir)

    p_pull = sub.add_parser("pull-latest", parents=[common], help="download the newest photo/video capture")
    p_pull.add_argument("host", help="console IP address or hostname")
    p_pull.add_argument("--dest", required=True, help="local destination directory")
    p_pull.add_argument("--kind", choices=("photo", "video", "any"), default="any", help="capture kind (default: any)")
    p_pull.add_argument("--root", default=DEFAULT_AV_ROOT, help=f"remote capture root (default: {DEFAULT_AV_ROOT})")
    p_pull.add_argument("--max-depth", type=int, default=4, help="max directory depth below each kind root (default: 4)")
    p_pull.add_argument("--max-entries", type=int, default=5000, help="safety cap on scanned entries (default: 5000)")
    p_pull.set_defaults(func=cmd_pull_latest)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        args.host = validate_host(args.host)
    except ValueError as exc:
        parser.error(str(exc))
    if args.command == "pull-latest":
        if args.max_depth < 0:
            parser.error("--max-depth must be >= 0")
        if args.max_entries <= 0:
            parser.error("--max-entries must be > 0")
    try:
        if args.dry_run:
            return dry_run_command(args)
        return args.func(args)
    except ValueError as exc:
        return fail(str(exc), 1)
    except (ftplib.Error, OSError) as exc:
        return fail(f"FTP error: {exc}", 2)


if __name__ == "__main__":
    sys.exit(main())
