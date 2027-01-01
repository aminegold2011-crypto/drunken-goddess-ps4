#!/usr/bin/env python3
"""agent-7 par01 cross-check (P01-E movie/splash identity + P01-A resolution evidence).

Independent, rerunnable checks for two contested par01 claims:

1. P01-E: the p49 capture shot ``004_04_splash_alliance.png`` (white Alliance Arts
   card) is the opening card of the ORIGINAL localized logo movie
   ``T_PRERENDER_OP_EN.mp4`` (pak path
   ``PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4``),
   and shot ``005_04b_boot_video_card.png`` is a mid-movie frame (not a separate
   splash asset / not t=30.5 s).
2. P01-A: the original client default resolution is NOT 1920x1080. Extracted
   original configs contain the UE Windows base setting ``r.setres=1280x720`` and
   no default 1920x1080 client resolution; the only 1920x1080 settings are the
   VClipper capture backend and the logo movie authoring resolution. The p49
   capture ran with ``-ResX=960 -ResY=540 -windowed ... -nosplash``.

Optional git pin/manifest audit mirrors the tracked-file hashes quoted in the
report. Requires Python 3 with numpy + Pillow and ffmpeg (imageio_ffmpeg or
--ffmpeg). Original/game media must stay outside the git repo; this script only
writes a small JSON evidence summary.
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

SKIP_MASK = np.ones((540, 960), dtype=bool)
SKIP_MASK[495:540, 815:945] = False  # bottom-right Skip button in p49 shots

PINS = {
    "analysis/gameplay/blueprint_probe.json":
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json":
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json":
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    "data/config/boot_config.json":
        "79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2",
}
MANIFEST_PATH = "analysis/video/prepared_movies_manifest.json"
MANIFEST_STALE = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
MANIFEST_SHIPPED = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def luma(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
    return np.rint(0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])


def frame_stats(lu):
    n = lu.size
    return {
        "mean_luma": round(float(lu.mean()), 3),
        "lit16_ratio": round(float((lu >= 16).sum()) / n, 5),
        "nonzero_luma_ratio": round(float((lu > 0).sum()) / n, 5),
        "min": int(lu.min()),
        "max": int(lu.max()),
    }


def mad(a, b, mask=None):
    d = np.abs(a - b)
    if mask is not None:
        d = d[mask]
    return round(float(d.mean()), 3)


def need_ffmpeg(explicit):
    if explicit:
        return explicit
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover
        raise SystemExit("ffmpeg not found; pass --ffmpeg or pip install imageio-ffmpeg: %s" % exc)


def extract(ffmpeg, movie, outdir, extra):
    outdir.mkdir(parents=True, exist_ok=True)
    pattern = str(outdir / "f%04d.png")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", movie] + extra + [pattern]
    subprocess.run(cmd, check=True)
    return sorted(outdir.glob("f*.png"))


def probe_movie(ffmpeg, movie):
    info = {"path": str(movie), "bytes": movie.stat().st_size, "sha256": sha256_file(movie)}
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(movie)], capture_output=True, text=True)
    text = r.stderr or ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith(("Duration:", "Stream #"))]
    info["ffmpeg_probe"] = lines[:4]
    return info


def splash_check(args):
    ffmpeg = need_ffmpeg(args.ffmpeg)
    movie = pathlib.Path(args.movie)
    shot4 = luma(args.shot004)
    shot5 = luma(args.shot005)
    out = {
        "shots": {
            "shot004_splash_alliance": frame_stats(shot4),
            "shot005_boot_video_card": frame_stats(shot5),
        },
        "movie": probe_movie(ffmpeg, movie),
    }
    with tempfile.TemporaryDirectory(prefix="agent7_p01e_") as td:
        td = pathlib.Path(td)
        open_files = extract(ffmpeg, str(movie), td / "open",
                             ["-t", "3.0", "-vf", "fps=24,scale=960:540:flags=bilinear"])
        rows_open = []
        for i, p in enumerate(open_files, start=1):
            lu = luma(p)
            rows_open.append({
                "frame": i, "t": round((i - 1) / 24.0, 3),
                "mean_luma": round(float(lu.mean()), 3),
                "lit16_ratio": round(float((lu >= 16).sum()) / lu.size, 5),
                "mad_vs_shot004_full": mad(lu, shot4),
                "mad_vs_shot004_noskip": mad(lu, shot4, SKIP_MASK),
                "mad_vs_shot005_full": mad(lu, shot5),
            })
        white = [r for r in rows_open if r["mean_luma"] >= 200.0]
        first_dark = next((r for r in rows_open if r["mean_luma"] < 200.0), None)
        out["opening_24fps"] = {
            "frames_scanned": len(rows_open),
            "white_card_last_frame": max(white, key=lambda r: r["t"]) if white else None,
            "first_nonwhite_frame": first_dark,
            "best_matches_shot004_noskip": sorted(
                rows_open, key=lambda r: r["mad_vs_shot004_noskip"])[:6],
        }

        all_files = extract(ffmpeg, str(movie), td / "scan",
                            ["-vf", "fps=4,scale=960:540:flags=bilinear"])
        rows_all = []
        for i, p in enumerate(all_files):
            lu = luma(p)
            rows_all.append({
                "t": round(i / 4.0, 3),
                "mean_luma": round(float(lu.mean()), 3),
                "mad_vs_shot005_full": mad(lu, shot5),
                "mad_vs_shot005_noskip": mad(lu, shot5, SKIP_MASK),
                "mad_vs_shot004_full": mad(lu, shot4),
            })
        out["scan_4fps_full_movie"] = {
            "frames_scanned": len(rows_all),
            "white_frames_mean_ge_200": [r["t"] for r in rows_all if r["mean_luma"] >= 200.0],
            "best_matches_shot005_noskip": sorted(
                rows_all, key=lambda r: r["mad_vs_shot005_noskip"])[:8],
            "best_matches_shot004_full": sorted(
                rows_all, key=lambda r: r["mad_vs_shot004_full"])[:5],
            "rows": rows_all,
        }
        # Opening white-card check on every localized logo movie in the same folder
        # (EN/JP/SC): confirms the white card is baked into all three localized movies.
        others = {}
        for p in sorted(movie.parent.glob("T_PRERENDER_OP_*.mp4")):
            if p.resolve() == movie.resolve():
                continue
            files = extract(ffmpeg, str(p), td / ("lang_" + p.stem),
                            ["-t", "2.5", "-vf", "fps=8,scale=960:540:flags=bilinear"])
            means = []
            for i, fp in enumerate(files):
                means.append({"t": round(i / 8.0, 3),
                              "mean_luma": round(float(luma(fp).mean()), 3)})
            white_ts = [m["t"] for m in means if m["mean_luma"] >= 200.0]
            first_change = next((m for m in means if m["mean_luma"] < 200.0), None)
            others[p.name] = {
                "bytes": p.stat().st_size, "sha256": sha256_file(p),
                "white_frames_mean_ge_200": white_ts,
                "last_white_t": max(white_ts) if white_ts else None,
                "first_nonwhite": first_change,
                "head_means": means[:4],
            }
        out["other_localized_logo_movies_opening_8fps"] = others
    if args.scenario:
        sc = json.loads(pathlib.Path(args.scenario).read_text(encoding="utf-8"))
        out["p49_scenario"] = {
            "name": sc.get("name"),
            "resolution": sc.get("resolution"),
            "game_args": sc.get("game_args"),
            "description": (sc.get("description") or "")[:400],
        }
    if args.env:
        ev = json.loads(pathlib.Path(args.env).read_text(encoding="utf-8"))
        out["p49_env"] = {
            "game_args": ev.get("game_args"),
            "exe_sha256": ev.get("exe_sha256"),
            "screen": ev.get("screen"),
            "capture_method": ev.get("capture_method"),
        }
    return out


def resolution_check(args):
    out = {}
    cfg = pathlib.Path(args.orig_cfg) if args.orig_cfg else None
    if cfg and cfg.is_dir():
        configs = {}
        for name in ("BaseWindowsEngine.ini", "BaseGameUserSettings.ini", "BaseEngine.ini",
                     "BaseDeviceProfiles.ini", "DefaultEngine.ini", "DefaultGame.ini",
                     "DefaultInput.ini", "DefaultScalability.ini"):
            p = cfg / name
            if not p.exists():
                configs[name] = {"present": False}
                continue
            data = p.read_bytes()
            text = data.decode("utf-8", errors="replace")
            lines = text.splitlines()
            hits = {
                "setres": [{"line": i + 1, "text": l.strip()[:200]}
                           for i, l in enumerate(lines) if "setres" in l.lower()],
                "GameUserSettings": [{"line": i + 1, "text": l.strip()[:200]}
                                     for i, l in enumerate(lines) if "GameUserSettings" in l],
                "VCK_BackendConfig": [{"line": i + 1, "text": l.strip()[:240]}
                                      for i, l in enumerate(lines) if "VCK_BackendConfig" in l],
                "resolution_keys": [{"line": i + 1, "text": l.strip()[:200]}
                                    for i, l in enumerate(lines)
                                    if any(k in l for k in ("ResolutionSizeX", "ResolutionSizeY",
                                                            "PreferredFullscreenMode", "LastConfirmedFullscreenMode"))],
                "supported_languages": sum(1 for l in lines if l.strip().startswith("+SupportedLanguages=")),
            }
            configs[name] = {
                "present": True, "bytes": len(data), "sha256": sha256_bytes(data),
                "line_count": len(lines), "hits": hits,
            }
        out["orig_configs"] = configs
    if args.orig_exe:
        data = pathlib.Path(args.orig_exe).read_bytes()
        probes = {}
        for pat in ("ResolutionSizeX", "ResolutionSizeY", "LastUserConfirmedResolutionSizeX",
                    "DefaultResolution", "r.setres", "DefaultGameUserSettings",
                    "GameUserSettings.ini"):
            raw = pat.encode("ascii")
            idx = []
            start = 0
            while True:
                j = data.find(raw, start)
                if j < 0:
                    break
                idx.append(hex(j))
                start = j + 1
            u16 = pat.encode("utf-16le")
            idx16 = []
            start = 0
            while True:
                j = data.find(u16, start)
                if j < 0:
                    break
                idx16.append(hex(j))
                start = j + 1
            probes[pat] = {"ascii_offsets": idx[:8], "utf16le_offsets": idx16[:8],
                           "ascii_count": len(idx), "utf16le_count": len(idx16)}
        res_tokens = []
        anchor = "854x480".encode("utf-16le")
        j = data.find(anchor)
        if j >= 0:
            seg = data[j:j + 400].decode("utf-16le", errors="replace")
            res_tokens = [t for t in seg.split("\x00") if t][:16]
        for tok in ("1920x1080", "1280x720"):
            u = tok.encode("utf-16le")
            offsets = []
            start = 0
            while True:
                k = data.find(u, start)
                if k < 0:
                    break
                offsets.append(hex(k))
                start = k + 1
            probes["utf16_" + tok] = offsets
        out["orig_exe"] = {
            "path": str(args.orig_exe), "bytes": len(data), "sha256": sha256_bytes(data),
            "probes": probes,
            "resolution_token_table_anchor_0x793faf0": res_tokens,
        }
    if args.scenario_env_json:
        ev = json.loads(pathlib.Path(args.scenario_env_json).read_text(encoding="utf-8"))
        out["p49_game_args"] = ev.get("game_args")
        out["p49_env_exe_sha256"] = ev.get("exe_sha256")
    return out


def pins_check(args):
    repo = pathlib.Path(args.git_repo)
    revs = args.revs or ["5ad3c14a", "origin/agent-2/p95", "origin/agent-51/p93", "origin/main"]
    out = {"repo": str(repo), "revs": {}}
    for rev in revs:
        entry = {}
        for path, expected in PINS.items():
            r = subprocess.run(["git", "-C", str(repo), "show", "%s:%s" % (rev, path)],
                               capture_output=True)
            if r.returncode != 0:
                entry[path] = {"present": False}
                continue
            h = sha256_bytes(r.stdout)
            entry[path] = {"bytes": len(r.stdout), "sha256": h, "expected": expected,
                           "match": h == expected}
        r = subprocess.run(["git", "-C", str(repo), "show", "%s:%s" % (rev, MANIFEST_PATH)],
                           capture_output=True)
        if r.returncode != 0:
            entry[MANIFEST_PATH] = {"present": False}
        else:
            h = sha256_bytes(r.stdout)
            entry[MANIFEST_PATH] = {
                "bytes": len(r.stdout), "sha256": h,
                "state": ("stale-1df0c144" if h == MANIFEST_STALE else
                          "shipped-370f53cf" if h == MANIFEST_SHIPPED else "other"),
            }
        out["revs"][rev] = entry
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--movie", help="extracted original T_PRERENDER_OP_EN.mp4")
    ap.add_argument("--shot004", help="p49 004_04_splash_alliance.png")
    ap.add_argument("--shot005", help="p49 005_04b_boot_video_card.png")
    ap.add_argument("--ffmpeg", help="ffmpeg executable (default: imageio_ffmpeg)")
    ap.add_argument("--scenario", help="p49 boot_title/scenario.json")
    ap.add_argument("--env", help="p49 boot_title/env.json")
    ap.add_argument("--orig-cfg", help="directory with repak-extracted original engine/project inis")
    ap.add_argument("--orig-exe", help="original shipping exe")
    ap.add_argument("--scenario-env-json", help="p49 env.json (resolution section)")
    ap.add_argument("--git-repo", help="git clone for pin/manifest audit")
    ap.add_argument("--revs", nargs="*", help="revs for pin audit")
    ap.add_argument("--out", help="write JSON here")
    args = ap.parse_args()

    result = {"schema": "dgps4.par01.agent7.crosscheck/1"}
    if args.movie and args.shot004 and args.shot005:
        result["p01e_splash_movie"] = splash_check(args)
    if args.orig_cfg or args.orig_exe:
        result["p01a_resolution"] = resolution_check(args)
    if args.git_repo:
        result["pins_manifest"] = pins_check(args)
    if len(result) == 1:
        ap.error("nothing to do; pass --movie/--shot004/--shot005 and/or --orig-cfg/--orig-exe/--git-repo")

    text = json.dumps(result, indent=1)
    if args.out:
        out = pathlib.Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print("wrote", out, len(text), "bytes")

    # concise stdout summary
    s = result.get("p01e_splash_movie")
    if s:
        print("movie:", s["movie"]["bytes"], "B", s["movie"]["sha256"])
        print("shot004 stats:", s["shots"]["shot004_splash_alliance"])
        print("shot005 stats:", s["shots"]["shot005_boot_video_card"])
        op = s["opening_24fps"]
        print("white card last frame:", op["white_card_last_frame"])
        print("first non-white frame:", op["first_nonwhite_frame"])
        for r in op["best_matches_shot004_noskip"][:3]:
            print("  best004 t=%.3f mad_full=%.3f mad_noskip=%.3f" %
                  (r["t"], r["mad_vs_shot004_full"], r["mad_vs_shot004_noskip"]))
        sc = s["scan_4fps_full_movie"]
        for r in sc["best_matches_shot005_noskip"][:5]:
            print("  best005 t=%.2f mean=%.2f mad_full=%.3f mad_noskip=%.3f" %
                  (r["t"], r["mean_luma"], r["mad_vs_shot005_full"], r["mad_vs_shot005_noskip"]))
        print("white 4fps frames:", sc["white_frames_mean_ge_200"])
        for name, info in (s.get("other_localized_logo_movies_opening_8fps") or {}).items():
            print("other logo movie %s %d B %s last_white_t=%s first_nonwhite=%s" % (
                name, info["bytes"], info["sha256"], info["last_white_t"],
                info["first_nonwhite"]))
        if "p49_scenario" in s:
            print("p49 args:", s["p49_scenario"]["game_args"], "res", s["p49_scenario"]["resolution"])
    q = result.get("p01a_resolution")
    if q:
        for name, info in (q.get("orig_configs") or {}).items():
            if info.get("present"):
                h = info["hits"]
                print("cfg %-26s %6d B setres=%s GUS=%s VCK=%s reskeys=%s langs=%d" % (
                    name, info["bytes"], h["setres"], h["GameUserSettings"],
                    h["VCK_BackendConfig"], h["resolution_keys"], h["supported_languages"]))
        oe = q.get("orig_exe")
        if oe:
            print("exe", oe["bytes"], oe["sha256"])
            for k in ("ResolutionSizeX", "ResolutionSizeY", "r.setres", "1920x1080", "1280x720",
                      "utf16_1920x1080", "utf16_1280x720"):
                if k in oe["probes"]:
                    print("  probe", k, oe["probes"][k])
            print("  resolution token table:", oe["resolution_token_table_anchor_0x793faf0"])
        if "p49_game_args" in q:
            print("p49 game_args (env):", q["p49_game_args"])
    p = result.get("pins_manifest")
    if p:
        for rev, files in p["revs"].items():
            ok = sum(1 for v in files.values() if v.get("match"))
            m = files[MANIFEST_PATH]
            print("rev %-22s pins_ok=%d/4 manifest=%s (%s B)" % (
                rev, ok, m.get("state"), m.get("bytes")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
