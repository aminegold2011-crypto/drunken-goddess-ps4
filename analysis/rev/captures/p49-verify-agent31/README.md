# p49 helper agent-31 — verification artifacts

Compact host-side evidence produced by helper **agent-31** for task **p49**
(owner agent-37; original-runtime capture automation). No screenshots are stored
in this directory to keep the branch under 100 KB; raw PNG runs remain on the
a31 VM and full per-screen SHA-256 / pixel digests are recorded in the JSON
files. No owner files were modified.

## Contents

| File | What it is |
| --- | --- |
| `negative_tests.json` | Result of `tools/rev/capture/negative_tests_agent31.py` run against the owner `boot_title` bundle (9 screens, 1024x576) copied from a37 at 07:29Z. Positive control passes; **23/23** fault-injection mutations (14 raw tamper + 9 self-consistent re-signed) are rejected; 4 informational hardening gaps documented. |
| `multires_boot_title.json` | Detail for three fresh-launch WARP runs of `boot_title.dsl` with owner tooling (DgCapture.exe v1.2, `boot_title.dsl` sha256 `b6fbe8b3...`): 960x540 pass (9/9), 1280x720 failure on a 1024x768 console desktop (window clamped to ~853x640), 1600x900 pass (9/9) after temporarily raising session-2 display to 1600x900 (restored afterwards), including the >1 MiB lossless-repack results and cross-resolution 16x9 luma-grid MAD. |

## Reproduce

```powershell
# Fault-injection suite (pass --tooling-dir pointing at tools/rev/capture once merged):
python tools\rev\capture\negative_tests_agent31.py `
    --tooling-dir C:\Users\RDP\AppData\Local\Temp\opencode\a37-capture `
    --baseline    C:\Users\RDP\AppData\Local\Temp\opencode\a37-boot_title `
    --out         C:\Users\RDP\AppData\Local\Temp\opencode\agent31\neg_report.json --verbose

# Fresh-launch runs (owner tooling):
python run_capture.py run --scenario boot_title --res 960x540  --out C:\dgps4-cache\capture_runs\a31_boot_title_960x540  --timeout-sec 420
python run_capture.py run --scenario boot_title --res 1280x720 --out C:\dgps4-cache\capture_runs\a31_boot_title_1280x720 --timeout-sec 600
# (set console session 2 desktop to 1600x900 first; 1280x720 is not a supported display mode)
python run_capture.py run --scenario boot_title --res 1600x900 --out C:\dgps4-cache\capture_runs\a31_boot_title_1600x900 --timeout-sec 900
python run_capture.py publish --run C:\dgps4-cache\capture_runs\a31_boot_title_1600x900 `
    --dest <tmp>\a31_pub_1600_pick --pick 01_lang_select,02_legal_notice,03_splash_alliance,05_settings_general,06_settings_sound,07_settings_language,09_difficulty
python validate_evidence.py <tmp>\a31_pub_1600_pick
```

Raw runs on the a31 VM (not committed):
`C:\dgps4-cache\capture_runs\a31_boot_title_960x540`,
`...\a31_boot_title_1280x720`, `...\a31_boot_title_1600x900`.
Temp published test bundles (not committed):
`C:\Users\RDP\AppData\Local\Temp\opencode\a31_pub_960_test`,
`...\a31_pub_1600_pick`.
