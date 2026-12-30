#!/usr/bin/env python3
"""Closed-loop input plan runner for agent-53 p49 (drives the p02 interactive ctl agent).

The original exe is launched under D3D11 WARP by the p02 interactive capture
agent (``dg_capture_interactive.py`` on branch ``agent-6/p02``, see
``p49_agent53_launch.ps1``). That agent exposes a file based control channel:

    <ctl>/command.json      {"id": <n>, "steps": [ <p02 op>, ... ]}
    <ctl>/result_<n>.json   {"id": <n>, "status": "ok"|"error"|"exit", ...}

This runner sends real p02 plan steps (click / key / hold / shot / window_info
/ exit) one at a time and adds closed-loop "drive until the screen matches a
p02 golden reference" operations on top. Golden matching uses a 32x18
block-mean luma signature and mean absolute difference (MAD, normalized by
255); the same classifier was used during the a53 live run (215 real 960x540
shots, 2026-12-30 10:36:36Z-12:07:16Z).

Plan file = JSON list of steps:

  {"op":"sleep","ms":1500}
  {"op":"click","x":480,"y":300,"button":"left","wait_ms":1200}
  {"op":"key","key":"ENTER","hold_ms":90,"wait_ms":800}
  {"op":"hold","key":"W","ms":1500}
  {"op":"shot","tag":"title","note":"..."}
  {"op":"hwnd"}
  {"op":"exit"}
  {"op":"waitref",    "ref":["006_video_05.png"],"thresh":0.03,"interval":1.5,"max":60,"tag":"title","shot_tag":"05_title"}
  {"op":"click_until","x":479,"y":322,"ref":["014_after_newgame_click.png"],"thresh":0.025,"interval":1.8,
                      "max":8,"wait_ms":1000,"tag":"diff","shot_tag":"10_difficulty"}
  {"op":"key_until",  "key":"ENTER","ref":["..."],"thresh":0.03,"interval":1.5,"max":10,"shot_tag":"..."}
  {"op":"hold_until", "key":"W","ms":900,"ref":["..."],"thresh":0.03,"interval":1.5,"max":10,"shot_tag":"..."}

``shot`` after the golden directory is loaded records the nearest 4 golden
references + mean luma + nonblack ratio in the JSONL log. Closed-loop ops
require ``--golden-dir`` pointing at the 32 p02 golden PNGs
(``origin/agent-6/p02:analysis/rev/captures/shots/``); plain ops work without
Pillow/numpy.

Usage:
  python tools/rev/capture/p49_agent53_plan.py --plan plan.json ^
      --ctl C:\\dgps4-a53\\work\\p49\\ctl --out C:\\dgps4-a53\\work\\p49\\out ^
      --golden-dir C:\\dgps4-a53\\work\\p49\\p02\\analysis\\rev\\captures\\shots
  python tools/rev/capture/p49_agent53_plan.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import zlib
import struct
import tempfile
from pathlib import Path

SIG_W, SIG_H = 32, 18
SIG_SCHEME = "32x18 block-mean luma, MAD/255"


def utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ---------------------------------------------------------------------------
# golden reference classifier (Pillow + numpy, imported lazily)
# ---------------------------------------------------------------------------
class GoldenUnavailable(RuntimeError):
    pass


class GoldenRefs:
    """32x18 block-mean luma signatures of p02 golden frames (32x18 BG)."""

    def __init__(self, golden_dir):
        self.dir = Path(golden_dir)
        if not self.dir.is_dir():
            raise GoldenUnavailable(f"golden dir not found: {self.dir}")
        try:
            import numpy as np  # noqa: F401
            from PIL import Image  # noqa: F401
        except Exception as exc:  # pragma: no cover - environment dependent
            raise GoldenUnavailable(f"Pillow+numpy required for golden matching: {exc}")
        self._np = np
        self._image = Image
        self.names = []
        sigs = []
        for f in sorted(self.dir.glob("*.png")):
            sig, _ = self._load_sig(f)
            self.names.append(f.name)
            sigs.append(sig)
        if not self.names:
            raise GoldenUnavailable(f"no golden PNGs in {self.dir}")
        self._sigs = np.stack(sigs)

    def _load_sig(self, path):
        np = self._np
        im = self._image.open(path).convert("L")
        a = np.asarray(im, dtype=np.float32)
        h, w = a.shape
        ys = np.linspace(0, h, SIG_H + 1).astype(int)
        xs = np.linspace(0, w, SIG_W + 1).astype(int)
        out = np.zeros((SIG_H, SIG_W), dtype=np.float32)
        for gy in range(SIG_H):
            for gx in range(SIG_W):
                out[gy, gx] = a[ys[gy]:ys[gy + 1], xs[gx]:xs[gx + 1]].mean()
        return out, a

    def classify(self, path, top=4):
        np = self._np
        s, a = self._load_sig(path)
        d = np.abs(self._sigs - s[None, :, :]).mean(axis=(1, 2)) / 255.0
        order = sorted(range(len(self.names)), key=lambda i: d[i])[:top]
        scored = [(float(d[i]), self.names[i]) for i in order]
        return scored, float(a.mean()), float((a > 12).mean())


# ---------------------------------------------------------------------------
# p02 interactive control channel client
# ---------------------------------------------------------------------------
class CtlClient:
    def __init__(self, ctl_dir, timeout=420.0):
        self.ctl = Path(ctl_dir)
        self.timeout = float(timeout)

    def next_id(self) -> int:
        state = self.ctl / "_id.txt"
        try:
            return int(state.read_text(encoding="utf-8").strip()) + 1
        except Exception:
            return 1

    def send(self, steps, timeout=None):
        timeout = self.timeout if timeout is None else float(timeout)
        cid = self.next_id()
        cmd = {"id": cid, "steps": steps}
        tmp = self.ctl / "command.json.tmp"
        tmp.write_text(json.dumps(cmd), encoding="utf-8")
        for _ in range(50):
            try:
                os.replace(tmp, self.ctl / "command.json")
                break
            except PermissionError:
                time.sleep(0.1)
        else:
            raise TimeoutError("could not atomically publish command.json")
        res = self.ctl / f"result_{cid}.json"
        t0 = time.time()
        while time.time() - t0 < timeout:
            if res.exists():
                try:
                    data = json.loads(res.read_text(encoding="utf-8"))
                except Exception:
                    time.sleep(0.05)
                    continue
                (self.ctl / "_id.txt").write_text(str(cid), encoding="utf-8")
                return data
            time.sleep(0.1)
        raise TimeoutError(f"ctl timeout after {timeout:.0f}s waiting for {res}")


def shot_key(p: Path):
    name = p.name
    head = name.split("_", 1)[0]
    try:
        return (0, int(head), name)
    except ValueError:
        return (1, 0, name)


class PlanRunner:
    def __init__(self, plan_path, ctl_dir, out_dir, golden_dir=None, log_path=None,
                 ctl_timeout=420.0, verbose=True):
        self.plan_path = Path(plan_path)
        self.ctl = CtlClient(ctl_dir, timeout=ctl_timeout)
        self.out = Path(out_dir)
        self.log_path = Path(log_path) if log_path else self.out.resolve().parent / "plan_log.jsonl"
        self.golden = GoldenRefs(golden_dir) if golden_dir else None
        self.verbose = verbose

    def print(self, *a):
        if self.verbose:
            print(*a, flush=True)

    def logrec(self, obj):
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")

    def append_plan(self, step, result, shot=None, refs=None):
        self.logrec({"ts": utc_now(), "step": step, "result": result, "shot": shot, "refs": refs})

    @staticmethod
    def refs_list(sc):
        return [{"ref": n, "mad": round(v, 5)} for v, n in sc] if sc is not None else None

    def shot_once(self, tag):
        shots_dir = self.out / "shots"
        before = {x.name for x in shots_dir.glob("*.png")} if shots_dir.is_dir() else set()
        d = self.ctl.send([{"op": "shot", "tag": tag}])
        if d.get("status") != "ok":
            return None, d
        files = sorted(shots_dir.glob("*.png"), key=shot_key) if shots_dir.is_dir() else []
        new = [f for f in files if f.name not in before]
        p = new[-1] if new else (files[-1] if files else None)
        return p, d

    def classify_path(self, p):
        if self.golden is None:
            raise GoldenUnavailable("golden matching requires --golden-dir (Pillow+numpy)")
        return self.golden.classify(p)

    @staticmethod
    def match_target(sc, targets, thresh):
        if not sc:
            return False, None
        m, name = sc[0]
        return (name in targets and m <= thresh), (name, m)

    def _run_closed_loop(self, idx, st, op):
        targets = st["ref"]
        if isinstance(targets, str):
            targets = [targets]
        if self.golden is None:
            self.print(f"[{idx}] {op} requires --golden-dir")
            self.append_plan(st, {"ok": False, "error": "golden_unavailable"})
            return False
        thresh = float(st.get("thresh", 0.03))
        interval = float(st.get("interval", 1.5))
        mx = int(st.get("max", 30))
        tag = st.get("tag", "poll")
        hit = False
        last = None
        for k in range(mx):
            if op != "waitref":
                if op == "click_until":
                    self.ctl.send([{"op": "click", "x": st["x"], "y": st["y"],
                                    "button": st.get("button", "left"),
                                    "wait_ms": st.get("wait_ms", 900)}])
                elif op == "key_until":
                    ks = {"op": "key", "key": st["key"]}
                    if "hold_ms" in st:
                        ks["hold_ms"] = st["hold_ms"]
                    if "wait_ms" in st:
                        ks["wait_ms"] = st["wait_ms"]
                    self.ctl.send([ks])
                elif op == "hold_until":
                    self.ctl.send([{"op": "hold", "key": st["key"], "ms": st["ms"],
                                    "sleep_ms": st.get("sleep_ms", 0)}])
            else:
                time.sleep(int(st.get("initial_wait_ms", 0)) / 1000.0)
            if interval:
                time.sleep(interval)
            p, d = self.shot_once(f"{tag}_{k:02d}")
            if p is None:
                self.print(f"[{idx}] {op} shot failed {d.get('error')}")
                break
            sc, ml, nb = self.classify_path(p)
            ok, _m = self.match_target(sc, targets, thresh)
            last = (p.name, sc, ml, nb)
            self.print(f"[{idx}] {op} try {k}: {p.name} luma={ml:.1f} nb={nb:.2f} " +
                       " ".join(f"{n}={v:.4f}" for v, n in sc))
            self.logrec({"ts": utc_now(), "poll": {"op": op, "try": k, "step_idx": idx},
                         "shot": p.name, "refs": self.refs_list(sc), "match": ok})
            if ok:
                hit = True
                break
        if not hit:
            self.print(f"[{idx}] {op} FAILED target={targets} thresh={thresh}")
            self.append_plan(st, {"ok": False, "error": "target_not_reached",
                                  "last": last[0] if last else None,
                                  "refs": self.refs_list(last[1]) if last else None})
            return False
        if st.get("shot_tag") and last:
            p2, d2 = self.shot_once(st["shot_tag"])
            if p2 is not None:
                sc2, ml2, _nb2 = self.classify_path(p2)
                self.print(f"[{idx}]   curated {p2.name} luma={ml2:.1f} " +
                           " ".join(f"{n}={v:.4f}" for v, n in sc2))
                self.append_plan(st, {"ok": True, "matched": last[0], "curated": p2.name},
                                 shot=p2.name, refs=self.refs_list(sc2))
            else:
                self.append_plan(st, {"ok": True, "matched": last[0]})
        else:
            self.append_plan(st, {"ok": True, "matched": last[0]})
        return True

    def run(self):
        plan = json.loads(self.plan_path.read_text(encoding="utf-8-sig"))
        rc = 0
        n_ok = 0
        for idx, st in enumerate(plan):
            op = st.get("op")
            if op == "sleep":
                time.sleep(st.get("ms", 500) / 1000.0)
                self.append_plan(st, {"ok": True})
                n_ok += 1
                continue
            if op == "exit":
                d = self.ctl.send([{"op": "exit"}])
                self.print(f"[{idx}] exit -> {d.get('status')}")
                self.append_plan(st, {"ok": d.get("status") == "exit"})
                n_ok += 1
                continue
            if op == "shot":
                p, d = self.shot_once(st["tag"])
                if p is None:
                    self.append_plan(st, {"ok": False, "error": d.get("error")})
                    rc = 1
                    break
                if self.golden is not None:
                    sc, ml, nb = self.classify_path(p)
                    self.print(f"[{idx}] SHOT {p.name} luma={ml:.1f} nb={nb:.2f} " +
                               " ".join(f"{n}={v:.4f}" for v, n in sc))
                    self.append_plan(st, {"ok": True, "shot": p.name, "luma": round(ml, 3),
                                          "nb": round(nb, 4), "elapsed_ms": d.get("elapsed_ms")},
                                     shot=p.name, refs=self.refs_list(sc))
                else:
                    self.print(f"[{idx}] SHOT {p.name}")
                    self.append_plan(st, {"ok": True, "shot": p.name,
                                          "elapsed_ms": d.get("elapsed_ms")}, shot=p.name)
                n_ok += 1
                continue
            if op == "click":
                step = {"op": "click", "x": st["x"], "y": st["y"],
                        "button": st.get("button", "left"), "wait_ms": st.get("wait_ms", 1200)}
                d = self.ctl.send([step])
                ok = d.get("status") == "ok"
                self.print(f"[{idx}] click ({st['x']},{st['y']}) -> {d.get('status')} {d.get('error') or ''}")
                self.append_plan(st, {"ok": ok})
                if not ok:
                    rc = 1
                    break
                n_ok += 1
                continue
            if op == "key":
                step = {"op": "key", "key": st["key"]}
                for k in ("hold_ms", "wait_ms"):
                    if k in st:
                        step[k] = st[k]
                d = self.ctl.send([step])
                ok = d.get("status") == "ok"
                self.print(f"[{idx}] key {st['key']} -> {d.get('status')} {d.get('error') or ''}")
                self.append_plan(st, {"ok": ok})
                if not ok:
                    rc = 1
                    break
                n_ok += 1
                continue
            if op == "hold":
                step = {"op": "hold", "key": st["key"], "ms": st["ms"]}
                if "sleep_ms" in st:
                    step["sleep_ms"] = st["sleep_ms"]
                d = self.ctl.send([step])
                ok = d.get("status") == "ok"
                self.print(f"[{idx}] hold {st['key']} {st['ms']}ms -> {d.get('status')} {d.get('error') or ''}")
                self.append_plan(st, {"ok": ok})
                if not ok:
                    rc = 1
                    break
                n_ok += 1
                continue
            if op in ("waitref", "click_until", "key_until", "hold_until"):
                if not self._run_closed_loop(idx, st, op):
                    rc = 2
                    break
                n_ok += 1
                continue
            if op == "hwnd":
                d = self.ctl.send([{"op": "window_info"}])
                self.print(json.dumps(d))
                self.append_plan(st, {"ok": d.get("status") == "ok", "window": d.get("window")})
                n_ok += 1
                continue
            self.print(f"[{idx}] UNKNOWN OP {op}")
            self.append_plan(st, {"ok": False, "error": f"unknown_op:{op}"})
            rc = 3
            break
        self.print(f"PLAN {self.plan_path.name}: rc={rc} steps_ok={n_ok}")
        return rc


# ---------------------------------------------------------------------------
# self-test: fake p02 ctl agent + synthetic golden frames
# ---------------------------------------------------------------------------
def _tiny_png(w, h, rgb):
    """Minimal stdlib RGB PNG writer (solid colour)."""
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(typ, data):
        return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


class _FakeAgent(threading.Thread):
    """In-process stand-in for dg_capture_interactive.py (subset of ops)."""

    def __init__(self, ctl, out):
        super().__init__(daemon=True)
        self.ctl = Path(ctl)
        self.out = Path(out)
        self.stop = False
        self.state = "A"
        self.seq = 0
        self.last_id = 0

    def _write(self, path, obj):
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(obj), encoding="utf-8")
        os.replace(tmp, path)

    def run(self):
        (self.out / "shots").mkdir(parents=True, exist_ok=True)
        self.ctl.mkdir(parents=True, exist_ok=True)
        while not self.stop:
            cmd = self.ctl / "command.json"
            if not cmd.exists():
                time.sleep(0.01)
                continue
            try:
                c = json.loads(cmd.read_text(encoding="utf-8"))
            except Exception:
                time.sleep(0.01)
                continue
            cid = int(c.get("id", 0))
            if cid <= self.last_id:
                time.sleep(0.01)
                continue
            self.last_id = cid
            status = "ok"
            err = None
            for st in c.get("steps", []):
                op = st.get("op")
                if op == "exit":
                    status = "exit"
                    self.stop = True
                    break
                if op == "shot":
                    self.seq += 1
                    name = f"{self.seq:03d}_{st.get('tag', 'shot')}.png"
                    rgb = (240, 240, 240) if self.state == "B" else (10, 10, 10)
                    (self.out / "shots" / name).write_bytes(_tiny_png(32, 18, rgb))
                elif op == "click":
                    if (st.get("x"), st.get("y")) == (100, 100):
                        self.state = "B"
                elif op == "key":
                    if st.get("key") == "F1":
                        self.state = "A"
                elif op in ("hold", "window_info"):
                    pass
                else:
                    status = "error"
                    err = f"unsupported op {op}"
                    break
            self._write(self.ctl / f"result_{cid}.json",
                        {"id": cid, "status": status, "error": err, "elapsed_ms": 1,
                         "shots": self.seq, "records": 0, "proc_alive": True})
        (self.ctl / "ready.json").write_text("{}", encoding="utf-8")


def self_test():
    with tempfile.TemporaryDirectory(prefix="p49a53_selftest_") as td:
        root = Path(td)
        ctl = root / "ctl"
        out = root / "out"
        golden = root / "golden"
        golden.mkdir()
        (golden / "A.png").write_bytes(_tiny_png(32, 18, (10, 10, 10)))
        (golden / "B.png").write_bytes(_tiny_png(32, 18, (240, 240, 240)))
        agent = _FakeAgent(ctl, out)
        agent.start()
        deadline = time.time() + 5
        while not (ctl / "ready.json").exists() and time.time() < deadline:
            time.sleep(0.01)
        has_imaging = True
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except Exception:
            has_imaging = False
        plan = [
            {"op": "hwnd"},
            {"op": "sleep", "ms": 5},
            {"op": "click", "x": 5, "y": 5, "wait_ms": 1},
            {"op": "key", "key": "ENTER", "hold_ms": 10, "wait_ms": 1},
            {"op": "hold", "key": "W", "ms": 5},
            {"op": "shot", "tag": "dark"},
        ]
        if has_imaging:
            plan += [
                {"op": "waitref", "ref": ["A.png"], "thresh": 0.01, "interval": 0.005, "max": 3,
                 "tag": "refA", "shot_tag": "01_ref_a"},
                {"op": "click_until", "x": 100, "y": 100, "ref": ["B.png"], "thresh": 0.01,
                 "interval": 0.005, "max": 3, "wait_ms": 1, "tag": "cuB", "shot_tag": "02_ref_b"},
                {"op": "key_until", "key": "F1", "ref": ["A.png"], "thresh": 0.01,
                 "interval": 0.005, "max": 3, "shot_tag": "03_back_a"},
                {"op": "hold_until", "key": "W", "ms": 5, "ref": ["A.png"], "thresh": 0.01,
                 "interval": 0.005, "max": 2},
            ]
        else:
            plan += [{"op": "click", "x": 100, "y": 100, "wait_ms": 1}, {"op": "shot", "tag": "bright"}]
        plan += [{"op": "exit"}]
        plan_path = root / "plan.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        log_path = root / "plan_log.jsonl"
        runner = PlanRunner(plan_path, ctl, out, golden_dir=golden if has_imaging else None,
                            log_path=log_path, ctl_timeout=10.0, verbose=False)
        rc = runner.run()
        agent.join(timeout=3)
        assert rc == 0, f"plan rc={rc}"
        shots = sorted((out / "shots").glob("*.png"))
        assert len(shots) >= (5 if has_imaging else 3), f"shots={[s.name for s in shots]}"
        recs = [json.loads(l) for l in log_path.read_text(encoding="utf-8").splitlines()]
        steps_logged = [r for r in recs if "step" in r]
        assert len(steps_logged) == len(plan), (len(steps_logged), len(plan))
        assert all(r["result"].get("ok") for r in steps_logged), steps_logged
        if has_imaging:
            names = [s.name for s in shots]
            assert any(n.endswith("02_ref_b.png") for n in names), names
            assert any(n.endswith("03_back_a.png") for n in names), names
            matched = [r for r in recs if r.get("step", {}).get("op") == "click_until"][0]
            assert matched["refs"][0]["ref"] == "B.png" and matched["refs"][0]["mad"] < 0.01, matched
        print(f"SELFTEST PASS p49_agent53_plan.py rc=0 shots={len(shots)} steps={len(plan)} imaging={has_imaging}")
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="p49 agent-53 closed-loop plan runner (drives p02 ctl agent)")
    ap.add_argument("--plan", help="JSON list of plan steps")
    ap.add_argument("--ctl", help="p02 interactive ctl directory (command.json / result_<id>.json)")
    ap.add_argument("--out", help="p02 capture out directory (shots/, trace.jsonl)")
    ap.add_argument("--golden-dir", help="dir with 32 p02 golden PNGs (for classification / closed-loop ops)")
    ap.add_argument("--log", help="plan log JSONL (default: <out>/../plan_log.jsonl)")
    ap.add_argument("--ctl-timeout", type=float, default=420.0)
    ap.add_argument("--self-test", action="store_true", help="run offline protocol/driver self-test and exit")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not (a.plan and a.ctl and a.out):
        ap.error("--plan, --ctl and --out are required (or use --self-test)")
    runner = PlanRunner(a.plan, a.ctl, a.out, golden_dir=a.golden_dir, log_path=a.log,
                        ctl_timeout=a.ctl_timeout)
    return runner.run()


if __name__ == "__main__":
    sys.exit(main())
