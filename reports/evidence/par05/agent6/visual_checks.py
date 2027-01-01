import json
from pathlib import Path
from PIL import Image
import numpy as np
W = Path(r"C:\dgps4-a6\work\par05")
orig = W / "orig_fresh/run01/shots"
port = W / "port_frames_clean"

def region_stats(path, box, pred):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im, dtype=np.int16)
    x0, y0, x1, y1 = box
    reg = a[y0:y1, x0:x1]
    m = pred(reg)
    n = int(m.sum())
    if n == 0:
        return {"count": 0, "bbox": None, "mean_rgb": None, "top_color": None}
    ys, xs = np.where(m)
    vals = reg[m]
    cols, counts = np.unique(vals.reshape(-1, 3), axis=0, return_counts=True)
    top = cols[int(np.argmax(counts))]
    return {"count": n, "bbox": [int(xs.min())+x0, int(ys.min())+y0, int(xs.max())+x0, int(ys.max())+y0],
            "mean_rgb": [round(float(v), 2) for v in vals.mean(axis=0)],
            "top_color": "#%02X%02X%02X" % tuple(int(v) for v in top), "top_color_count": int(counts.max())}

def bright(th):
    return lambda r: r.max(axis=2) >= th
def pink(r):
    return (r[..., 0] >= 100) & ((r[..., 0] - r[..., 1]) >= 50) & ((r[..., 0] - r[..., 2]) >= 20)
def hot_pink(r):
    return (r[..., 0] >= 150) & ((r[..., 0] - r[..., 1]) >= 80) & ((r[..., 0] - r[..., 2]) >= 40)
def nearwhite(lo, spread):
    return lambda r: (r.min(axis=2) >= lo) & ((r.max(axis=2) - r.min(axis=2)) <= spread)

checks = {
  "notes": "Fresh original frames = C:/dgps4-a6/work/par05/orig_fresh/run01/shots; port frames = C:/dgps4-a6/work/par05/port_frames_clean (bit-identical to port_frames); RGB arrays, coordinates inclusive.",
  "M02_settings_overlay_and_focus": {
    "orig_007_hot_pink_region_(60,120)-(900,440)": region_stats(orig/"007_06_settings_general.png", (60,120,900,440), hot_pink),
    "port_settings_basic_hot_pink_region_(60,120)-(900,440)": region_stats(port/"settings_basic.png", (60,120,900,440), hot_pink),
    "orig_007_hot_pink_rows_only_(60,210)-(900,440)": region_stats(orig/"007_06_settings_general.png", (60,210,900,440), hot_pink),
    "port_settings_basic_hot_pink_rows_only_(60,210)-(900,440)": region_stats(port/"settings_basic.png", (60,210,900,440), hot_pink),
    "crops_dir": "C:/dgps4-a6/work/par05/crops",
    "visual_observations": [
      "orig_set_topleft.png vs port_set_topleft.png (box 60,70-250,125): original is blurred dark backdrop only; port shows faint DEMO text at ~x76-95,y78-87",
      "orig_set_topright.png vs port_set_topright.png (box 700,70-900,125): original is blurred backdrop only; port shows outline button Delete Save Data at ~x730-879,y85-114",
      "orig_set_botcenter.png vs port_set_botcenter.png (box 400,395-700,470): original shows Confirm button only; port shows faint red Quit Game behind Confirm",
      "orig_007 shows SETTINGS inner frame, active General Settings tab + row focus outline; port_settings_basic shows giant center WB_Common_Frame/DialogueBox_sub panel covering x~293-668,y~35-283 and pink Default button at right"
    ]
  },
  "M04_continue_label": {
    "orig_006_pink_label": region_stats(orig/"006_05_title.png", (390,340,570,375), pink),
    "port_title_default_pink_label": region_stats(port/"title_default.png", (390,340,570,375), pink),
    "orig_010_pink_label": region_stats(orig/"010_09_title_after_settings.png", (390,340,570,375), pink),
    "orig_006_bright_label": region_stats(orig/"006_05_title.png", (430,346,530,364), bright(100)),
    "port_title_default_bright_label": region_stats(port/"title_default.png", (430,346,530,364), bright(100)),
  },
  "M05_version_label": {
    "note": "Region (64,72)-(140,100); near-white predicate min>=180, channel spread<=25 excludes the orange candle flame behind the original Ver.1.0.2 text.",
    "orig_006_topleft_nearwhite": region_stats(orig/"006_05_title.png", (64,72,140,100), nearwhite(180, 25)),
    "port_title_default_topleft_nearwhite": region_stats(port/"title_default.png", (64,72,140,100), nearwhite(180, 25)),
  },
  "M06_legal_notice": {
    "orig_003_title_pink": region_stats(orig/"003_03_legal_notice.png", (100,80,960,200), pink),
    "port_boot_title_pink": region_stats(port/"boot.png", (100,80,960,200), pink),
    "note_body": "Body region (100,180)-(780,480) excludes the right-side pink mascot; near-white predicate min>=170, spread<=45 isolates white legal text.",
    "orig_003_body_nearwhite": region_stats(orig/"003_03_legal_notice.png", (100,180,780,480), nearwhite(170, 45)),
    "port_boot_body_nearwhite": region_stats(port/"boot.png", (100,180,780,480), nearwhite(170, 45)),
    "orig_003_bottom_right_bright": region_stats(orig/"003_03_legal_notice.png", (700,480,960,535), bright(120)),
    "port_boot_bottom_right_bright": region_stats(port/"boot.png", (700,480,960,535), bright(120)),
  },
  "M07_language_select_mascot": {
    "note": "Region (780,300)-(960,540) below the language buttons isolates the right-side mascot graphic.",
    "orig_001_right_mascot_region": region_stats(orig/"001_01_lang_select.png", (780,300,960,540), bright(25)),
    "port_language_select_right_region": region_stats(port/"language_select.png", (780,300,960,540), bright(25)),
  },
  "M09_comic": {
    "orig_012_center_panel_nonblack": region_stats(orig/"012_11_opening_quote.png", (260,195,700,400), bright(24)),
    "port_comic_center_panel_nonblack": region_stats(port/"comic.png", (260,195,700,400), bright(24)),
    "orig_012_quote_bright": region_stats(orig/"012_11_opening_quote.png", (330,85,530,135), bright(120)),
    "port_comic_quote_bright": region_stats(port/"comic.png", (330,85,530,135), bright(120)),
    "orig_012_skip_button_area_ge100": region_stats(orig/"012_11_opening_quote.png", (700,400,900,480), bright(100)),
    "port_comic_skip_area_ge100": region_stats(port/"comic.png", (700,400,900,480), bright(100)),
    "orig_012_skip_label_ge180": region_stats(orig/"012_11_opening_quote.png", (650,380,960,500), bright(180)),
    "port_comic_skip_glyphs_ge180": region_stats(port/"comic.png", (650,380,960,500), bright(180)),
  },
}
( W / "evidence_out" / "visual_checks.json").write_text(json.dumps(checks, indent=2, sort_keys=True) + "\n", encoding="utf-8")
for k, v in checks.items():
    if isinstance(v, dict) and k not in ("notes",):
        print("==", k)
        for kk, vv in v.items():
            if kk not in ("note", "crops_dir", "visual_observations"): print("  ", kk, vv)
