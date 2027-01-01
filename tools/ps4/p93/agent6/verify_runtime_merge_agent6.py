#!/usr/bin/env python3
"""agent-6 p93 helper: fail-closed runtime merge provenance + staging verifier.

Slice (P93-07): independent source<->package provenance audit for the merged
PS4 runtime and for the p86 scoring / p91 RuntimeEngine `/app0` staging.

Three independent modes (stdlib only, deterministic output):

``source``
    Audit a merged source tree (work dir via ``--source-dir`` or git tree via
    ``--git-repo`` + ``--git-ref``) against byte-exact SHA-256 pins:
      * p28/p91 RuntimeEngine modules (runtime_engine, runtime_state_telemetry,
        replay_runtime_input, runtime_facade, device_markers, runtime_entry_flow;
        identical in ef7b95f4 and p95 tip a900566a).
      * p28 GNM renderer blobs (ps4_gnm_backend, ps4_gnm_device*).
      * FINAL p86 scoring/main_game_session/scoring_ui (p86 owner 3249452b +
        p20 48388701 merge = p95 tip a900566a) -- explicitly FAILS the stale
        ef7b95f4 scoring/session/UI blobs, and FAILS any session source that
        still installs the synthetic constant ``victory_coin_reward`` host
        hook that p86 3249452b removed.
      * entry wiring must be one of the two known input-driven RuntimeEngine
        variants (ef7b95f4 p93 integration, or p95 tip a900566a presenter
        overlay); the rejected p91 6d4211a6 auto-flow entry is refused.
      * GNM default shader dir source must be ``/app0/assets/shaders`` (no
        ``C:/Program Files/Git`` host path in the source/CMake default).

``elf``
    Audit a PS4 ELF payload directly: size/sha256, ELF magic, compile-time
    shader default (``/app0/assets/shaders`` present, ZERO
    ``C:/Program Files/Git`` / host drive paths -- catches the be81fbd2 MSYS
    mangling P0), required runtime markers (RuntimeEngine, runtime_entry_flow,
    runtime_state_telemetry, scoring_recovered, dispatchEntryFlowInput,
    prepared_movies_manifest, clear.frag.sb, DG_PS4_SHADER_DIR), and the
    known-bad ELF denylist (be81fbd2, d6942f9a, 796913c1, 931aa31a, abc48516).

``artifact``
    Audit a package stage root or extracted ``uroot`` directory:
      1. 3 hard-required ``/app0`` boot files (pins: blueprint_probe.json
         f65d1295/119926, event_scripts/title.json f393fbe3/8457,
         video_inventory.json a706f8b9/491557).
      2. 3 identical prepared_movies_manifest.json copies
         (assets/, analysis/video/, movies/): default pin = agent-12 canonical
         292017 B sha256 370f53cf...; stale action-policy 1df0c144 and
         unpinned regenerated 125bc9d/4525faa9 fail unless explicitly listed
         in --allow-manifest-sha (still semantically validated). Semantic
         invariants are checked independently: uniform720, 85/85 transcode
         1280x720 High@L4.0, output_bytes 118386369, pack_digest a670e088,
         source_manifest 5a3c8e2b.
      3. 85 movie payloads under movies/movie_XX.mp4 match manifest bytes+sha.
      4. 7 GNM .sb shaders exact bytes+sha256 + shaders/manifest.json ==
         8cfd506e... (exactly 8 files in assets/shaders).
      5. 21 p86 scoring/result/session data inputs read out of
         assets/manifest.json + assets/packs (zlib inflate), 19 byte-pinned
         (source-backed) + 2 generated aggregates manifest-verified; scoring
         anchor gameplay/scoring = pack data @ offset 2836320 size 951 ->
         4235 B sha256 5a9e1baa... with schema/counts/rows semantics.
      6. stage/extract file counts: stage (has sce_sys/param.sfo) = 423 files
         excluding pkg.gp4 (analysis 184, movies 86, data 43, assets 104,
         sce_sys 3, sce_module 2, eboot 1); extract (has sce_sys/keystone) =
         422 files.
      7. eboot.bin: fSELF magic 4f153d1d, string hygiene (``/app0/assets/
         shaders`` present, zero ``C:/Program Files/Git``, runtime markers),
         and with --build-info: eboot sha256/bytes anchor, elf_sha256 anchor
         (FAILS known bad ELF anchors), render_ps4_gnm=ON, split_release=0.
      8. optional --elf: runs the elf audit and cross-checks build-info.

Exit codes: 0 all checks passed; 2 blocking failure; 1 usage/IO error.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Any, Callable, Iterable

SCHEMA = "dgps4.p93.agent6.runtime-merge-audit/1"

# ---------------------------------------------------------------------------
# Pinned identities
# ---------------------------------------------------------------------------
RUNTIME_PINS: dict[str, tuple[int, str]] = {
    "src/ps4_app/runtime_engine.cpp": (37888, "fa426480a5fa03e60aab9fb99cf73d04aa38ed74088a472c8126e6b2fe0b5b37"),
    "src/ps4_app/runtime_engine.h": (10205, "2723233202051927393fcca95cb58bdb98b37b25dcb810ed6d249e05d8357f29"),
    "src/ps4_app/runtime_state_telemetry.cpp": (8184, "8cc49e783d7e9fbb2bcc99439666e66c2702ad4f65f249b56c4509f27bc84ab9"),
    "src/ps4_app/runtime_state_telemetry.h": (6459, "b8ed635c83f5f7e50e4cb75f661a238fa0ce403f4a61d6cff7f6ff15da19a824"),
    "src/ps4_app/replay_runtime_input.cpp": (7000, "7bb5f6832abe95229682aaf4c60ce19cde9a004c841afe1f3127f2889871834f"),
    "src/ps4_app/replay_runtime_input.hpp": (3411, "5834c25c3ee7272d0e58520c9ef62915f51541c566c1d579a47ef6ec849b00ed"),
    "src/ps4_app/runtime_facade.cpp": (3753, "2b905fb1e47038ef79da8e2a406a4c208cfd67546a036a9319df70f8aa5d361b"),
    "src/ps4_app/runtime_facade.h": (4803, "7cff599ca277c738af4be18ed25ee33dee74a14d5665c676dc0e8abf5f0c5b6c"),
    "src/ps4_app/device_markers.cpp": (24368, "6aa92f0871bf1ee92d71637f6488917284637ed557f2ca4fa1c498aebc6017c1"),
    "src/ps4_app/device_markers.h": (8398, "6eb5a0b579dc7f6c6aca18a72a22b64544b7cf7309c92da3f16cb9f40d85faa9"),
    "src/ps4_app/runtime_entry_flow.cpp": (3667, "044a12ec41329139d976e779af20610de2d1e44dc80e24f74e985b30146e7b6d"),
    "src/ps4_app/runtime_entry_flow.h": (1660, "381e828ed064bf68f46dcf951c2926114fbe4bd600efc25ece2791546538caa1"),
}

# FINAL p86/p20/p90 gameplay+UI state (p86 3249452b scoring, p20 48388701
# session merge, p86/p16 recovered scoring_ui). These blobs are identical in
# origin/agent-2/p95 a900566a and the p87-merged origin/agent-1/help-p95
# 5ad3c14a; main_game_session diff is the p87 rule-0002 x3 gauge wiring.
FINAL_GAMEPLAY_BASE_PINS: dict[str, tuple[int, str]] = {
    "src/gameplay/scoring.cpp": (112331, "80140c59a9625863c6152668cedc1838a8c2301e26d73ff5ccb14a59e9ed1dfd"),
    "src/gameplay/scoring.h": (37127, "c1fb02afaf4d9d809358aa7731bd739f7fed9e99e529487f87a0c303ba46721e"),
    "src/scoring_ui/scoring_ui.cpp": (30738, "c25bc12b61564f0298692102d847dce092ebf58cc10100aea648d7e24e7d1d97"),
    "src/scoring_ui/scoring_ui.h": (13728, "a9cff3e5bbd9c3b5b3733aa73d536a997c2414452f14ef7a6a88ff6d8f43ab05"),
    "src/scoring_ui/recovered_result_composition.cpp": (22673, "2aad77da942c44e46054c126447b0bd9ed91043a2745f423afd06d94cd7c7002"),
    "src/scoring_ui/recovered_result_composition.h": (14796, "52d9e9283f8051d0d4ad3b617717d5d3cdacefdc577b490e9154e5194a7cf43f"),
}
# Two accepted final session states: p95 tip a900566a (without p87) or the
# p87-merged helper 5ad3c14a. ef7b95f4's older session is explicitly rejected.
FINAL_SESSION_VARIANTS: dict[str, dict[str, tuple[int, str]]] = {
    "p95_a900566a": {
        "src/gameplay/main_game_session.cpp": (145981, "78f879967010d75c148fe5f956e2e90e17f196d5436eae0a9cb67b233e61e87f"),
        "src/gameplay/main_game_session.h": (32592, "39841838ab5f4abf89897e04414ed3f3e0a8b8add36f0e3488b4a6c064ab546a"),
    },
    "p95_p87_5ad3c14a": {
        "src/gameplay/main_game_session.cpp": (150847, "86fca4147274bab1a113fc7e9d02a585eeebf7a0b3038aa4680af6bc2e053d8f"),
        "src/gameplay/main_game_session.h": (34519, "cbeb9294fbc7f218f194d611f24d91345a84b40ea853983a22a8fc801d31c024"),
    },
}
# Extra source pins that must accompany the p87 merge (5ad3c14a).
P87_EXTRA_PINS: dict[str, tuple[int, str]] = {
    "src/gameplay/bar_rules.cpp": (150645, "4268960442c66b0528882c2b1c1b1fdf1ebc2ecc0ed0cb0179247b4c9111140d"),
    "src/gameplay/bar_rules.h": (50311, "692fdc83e27cf64f803a93e8e33d74f44c34349d95f3a4da40cdb91a8cc93058"),
    "src/gameplay/fam_skill_runtime.cpp": (28275, "7250f83098609a5bb3d7a7050c66dbadef8b63c9b3e2a6b6441ff5e9bc6b2f3b"),
    "src/gameplay/p16_agent37_fam_session.cpp": (5408, "e0ff323a9bc6c6a099d664cf686e0bb6ce6bdeaf505bee6b6bfe84bc034b3097"),
    "src/gameplay/p16_agent37_fam_session.h": (7178, "2169e79f19d749f2c1ca57b32c63b7a6fe9eb915c74bd82a83a8b18ee5e772ee"),
    "src/gameplay/p87_agent43_fam_level_state.cpp": (19463, "e46df6a04c39438cff26ee54f142f749c7a0e437835833b2591c0387989191c7"),
    "src/gameplay/p87_agent43_fam_level_state.h": (14867, "19b9cac0db382f5b3769b5860c34d14260fd570f13294a288c6eeec40f24376f"),
    "src/gameplay/CMakeLists.txt": (7810, "6c77e7524b29a3f998cb58cf0eb34862c2a3f8cbe5c81a777a4743f1d488a018"),
    "src/gameplay/fam_skill_runtime_data.inc": (23692, "5adf18c1fe84c0558a1f17005d7f5ff4cb8d4a11235dfeca871c1e4fc0879e65"),
    "src/gameplay/p16_agent12_fam_levels_data.inc": (6981, "86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816"),
}

# Stale source identities explicitly diagnosed (fail with an explanation).
STALE_SOURCE_LABELS: dict[str, str] = {
    "4be5debbdea4e0e46cdd051af33b7b6deec5e8c9f4a41caae2464c8de99db5a5": (
        "ef7b95f4 pre-3249452b scoring.cpp (old evidence_table/unresolved list; "
        "p86 owner 3249452b is authoritative)"
    ),
    "e261737f30477ec9ea8016faec4faf6c925dbb6afd62f3cb8e7aed9b305d6100": (
        "ef7b95f4 scoring.h (pre-3249452b)"
    ),
    "716351f080b9523a9a54319a327a48792d49be017a466d4949113887390e43b1": (
        "ef7b95f4 main_game_session.cpp (pre-p20 merge, pre-3249452b: still "
        "installs synthetic victory_coin_reward = 100 host hook)"
    ),
    "e1f92301ddccb7af3523c9cb26a3b181b31208c5f283fb288cd719d0027a9b40": (
        "ef7b95f4 main_game_session.h (pre-p20 merge)"
    ),
    "74b0f7d42990ae32c51153563ce2651928e2e168ea0b2f0f443a8d4861e05a3d": (
        "ef7b95f4 scoring_ui.cpp (pre-p90 cleanup; English resolve_key fallbacks)"
    ),
    "76293fac490bbd63040081d5d760d520051fcaf857b342594323b920207f247e": (
        "ef7b95f4 scoring_ui.h (pre-p90 cleanup)"
    ),
}

GNM_PINS: dict[str, tuple[int, str]] = {
    "src/render/ps4/ps4_gnm_backend.cpp": (20996, "8f802d96fc6bf4b272c1fcfcfc8cd28b41c96a2f3a901be89464cf281bed5e99"),
    "src/render/ps4/ps4_gnm_backend.h": (1084, "b3fc882a6dce9a5e9c671e89205f2efa4f718d13d723da4531e6623c51f62749"),
    "src/render/ps4/ps4_gnm_device.h": (14422, "29ebea005bff289cdfbfe34ba2f876d2b114270cead790c7b689e883b223b2d5"),
    "src/render/ps4/ps4_gnm_device_ps4.cpp": (38925, "961d984c2531cf9f0f80d7aec746f40eacf0206c3e6868bba2c128e572116e99"),
    "src/render/ps4/ps4_gnm_device_ps4.h": (392, "6ca2d033e5387240c5c63eb16705cfb28983df28c8e15d484bf9e28dc60377b9"),
}

# Two accepted input-driven RuntimeEngine entry-wiring variants.
ENTRY_VARIANTS: dict[str, dict[str, tuple[int, str]]] = {
    "ef7b95f4_p93_integration": {
        "src/ps4_app/ps4_entry.cpp": (20352, "11e2f27b2295f319bc2d259c04182680d118d22ada689150c619a97abeee0032"),
        "src/ps4_app/ps4_runtime_ports.cpp": (34250, "808a9a4fd3da18b403dac2645713e2cec0dbc02885ef6ab954296b694aa1547b"),
        "src/ps4_app/ps4_runtime_ports.h": (7783, "27d9d51e06f4fc297390ab8559d4bc9249c2a15785e066194e0ac80671cea72e"),
        "src/ps4_app/CMakeLists.txt": (2255, "ee397a1eac09c73628b8163d4087066b82c1b7da2ed5f50af268a02d7aa8ee10"),
        "src/render/ps4/CMakeLists.txt": (1373, "987e2d1ce6fb2005acd5a080277840e6baeaa7e06edf97aa0f824b8b0a2d395f"),
    },
    "p95_tip_presenter_overlay": {
        "src/ps4_app/ps4_entry.cpp": (21405, "a715ed79f6fa07115efd932d25793fe0d7994572796bc5757b3c0c0687ea86e8"),
        "src/ps4_app/ps4_runtime_ports.cpp": (33150, "0f8cbf69a1df8c9e482b141dded78af2b28443fead7d2576d1d12d322d980143"),
        "src/ps4_app/ps4_runtime_ports.h": (7964, "c7f6e3cba92ece5c91ad24c6b022981fa5247cc34bd63deb469bf4a86c98c0dd"),
        "src/ps4_app/CMakeLists.txt": (2255, "91f6bdbccb7dfe4a386237b3e28c4b138241ed702ba3ca719d9fa0656778519b"),
        "src/render/ps4/CMakeLists.txt": (1356, "39d5f900313c15dda4a5027f32cfd447224d5dd62b76932b710839e1785b4c3b"),
    },
}
REJECTED_ENTRY_SHA256: dict[str, str] = {
    "13911fba020929341ecf9d16056761f6f63fe12c4008b34c8d99c7548372d5c1": (
        "p91 6d4211a6 auto-flow ps4_entry.cpp (rejected: auto-advance, no input edges)"
    ),
}

# ELF / eboot identities
MIN_ELF_BYTES = 1_000_000
# Canonical clean-shader ELFs: preferred = p95+p87 5ad3c14a (a1b86d9f);
# alternate = p95 a900566a without p87 (950c7ed0). Both include p86 3249452b
# scoring + p20 48388701 session + p90 cleanup and no synthetic coin hook.
CANONICAL_ELF_CANDIDATES: dict[str, tuple[int, str]] = {
    "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7": (
        8561560,
        "p95+p87 5ad3c14a clean-shader ELF (agent-44 preferred: p86 3249452b + p20 48388701 + p90 + p87)",
    ),
    "950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8": (
        8539832,
        "p95 tip a900566a clean-shader ELF (agent-44, p86 3249452b + p20 48388701 + p90; p87 not merged)",
    ),
}
# Shader-clean but built from the stale ef7b95f4 tree (missing p86 3249452b
# scoring/session fixes, p20 48388701, p90 cleanup, p87): NOT final-source.
STALE_SOURCE_ELFS: dict[str, tuple[int, str]] = {
    "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208": (
        8424520,
        "ef7b95f4 fixed-shader ELF: shader-clean but stale source (installs synthetic "
        "victory_coin_reward=100 host hook; lacks p86 3249452b/p20 48388701/p90 cleanup/p87)",
    ),
}
BAD_ELFS: dict[str, str] = {
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8": (
        "be81fbd2 host-mangled shader default 'C:/Program Files/Git/app0/assets/shaders' "
        "(MSYS argv conversion); GNM renderer init fails on PS4"
    ),
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35": "interim TEST-ONLY d6942f9a ELF (host-mangled shader default)",
    "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c": "v2.0 p21 GNM-ON ELF (superseded)",
    "931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db": "rejected p91 auto-flow ELF",
    "abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d": "p28 rehearsal baseline ELF",
}
BAD_EBOOT_PREFIXES: dict[str, str] = {
    "b4efa12f": "v2.0 eboot",
    "7922a2a2": "interim TEST-ONLY eboot",
    "d79edd0e": "rejected auto-flow 931aa31a eboot",
}
FSELF_MAGIC = bytes.fromhex("4f153d1d")
ELF_MAGIC = b"\x7fELF"
HOST_PATH_RE = re.compile(rb"[A-Za-z]:[/\\](?:Program Files|Users|dgps4|Windows|Git)")
# fSelf containers legitimately record the build-host input path (create-fself
# embeds it), so eboot hygiene rejects system/toolchain paths, not C:/dgps4-*.
EBOOT_HOST_PATH_RE = re.compile(rb"[A-Za-z]:[/\\](?:Program Files|Users|Windows|Git)")
ELF_REQUIRED_MARKERS: tuple[bytes, ...] = (
    b"RuntimeEngine",
    b"runtime_entry_flow",
    b"runtime_state_telemetry",
    b"scoring_recovered",
    b"dispatchEntryFlowInput",
    b"prepared_movies_manifest",
    b"clear.frag.sb",
    b"DG_PS4_SHADER_DIR",
)
ELF_FORBIDDEN_MARKERS: tuple[bytes, ...] = (
    b"C:/Program Files/Git",
    b"C:\\Program Files\\Git",
)
EBOOT_REQUIRED_MARKERS: tuple[bytes, ...] = (
    b"RuntimeEngine",
    b"prepared_movies_manifest",
    b"clear.frag.sb",
)

# Boot files (hard-required /app0 inputs; host boot slice fails with
# AssetMissing: Boot.umap until all three exist).
BOOT_FILES: dict[str, tuple[int, str]] = {
    "analysis/gameplay/blueprint_probe.json": (
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    "analysis/video/video_inventory.json": (
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
}

# Movie manifest pins
MANIFEST_COPIES = (
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
)
MANIFEST_PIN_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_PIN_BYTES = 292017
MANIFEST_KNOWN_SEMANTIC_SHA256 = {
    "1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9": (
        "agent-30 regenerated uniform720 manifest (semantically identical to 370f53cf, "
        "differs only generated_utc/summary.wall_seconds)"
    ),
    "4525faa9": "a48 original uniform720 manifest (byte non-reproducible: generated_utc/wall_seconds)",
}
STALE_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
MOVIE_COUNT = 85
MOVIE_TOTAL_BYTES = 118386369
UNIFORM720_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
SOURCE_MANIFEST_SHA256 = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"

# Shaders (p92 final 7 .sb + manifest)
SHADER_MANIFEST_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SHADERS: dict[str, tuple[int, str]] = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}

# p86 scoring/result/session data inputs (21) with independent extracted
# sha256/bytes pins (19 source-backed; 2 generated aggregates checked against
# the extracted manifest payload hash only).
P86_INPUTS: dict[str, tuple[int, str] | None] = {
    "gameplay/scoring": (4235, "5a9e1baaf6411134c04f265ea8d65d65920c10f5c03cc9c9211d5ab4ec9340ea"),
    "gameplay/config": (8675, "6e3e8cdd3e1d62ce2f79d9c229f50eaa1f0985d52f7968623a808b4eac521019"),
    "gameplay/levels": (31352, "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c"),
    "gameplay/drinks": (9456, "597694c3f56fd0c8ee02516890844204175fb85cfc4a7db3614a7f7418baf821"),
    "gameplay/fam_rules": (30122, "8f66b12ccbd21f9230068e0db96036a62b0cdab409545e7088b668d44911e8a9"),
    "gameplay/skill_items": (55156, "d50503484e060094f6188b1bed39f99c510de87b328f9321218a6af2e42d78b2"),
    "gameplay/souls": (72380, "4f308eaf0b5e4bb79f86c37ae8895904c4897029e5272cdec61d5de090a75ed6"),
    "gameplay/bar_rules": (5404, "d2aca2308614e02492b70e1f1d53db882273270802b92a0df1170df90355061e"),
    "gameplay/search_mode": (13958, "ead5c46df23b6f9ff9e9a4ef10887ec0450b598f65bf117b93b20f608e7449bd"),
    "gameplay/decks": (1624, "606a3be3e3055ca57e69fb6a9e1d865fdae2fd7d5d8bcba1ee66a96af439e30b"),
    "gameplay/text": (1500726, "10ef04679e05efc51d7cfcd814fd539b1264a37bc20f264367833fcb8cbdbd5f"),
    "gameplay/curves": (4320, "7e9109bc5a215ce52e22dcac87064a85ca24f82c22f9cc3b22f83689ac86abf3"),
    "gameplay/localization_keys": (101397, "b08ac7f84d97e58056e6687636737f65c7e57269b30902742f3fecdb5b003714"),
    "gameplay/asset_census": (450339, "d6cd968f5fc1ce3d3158471839102b168967577a2a1a1f6697e2fada2f8bdae5"),
    "data/config/boot_config": (43321, "79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2"),
    "data/config/save_schema": (49914, "8b48817ed3b462fcf8281f791d86784580ce01d0220c468b50c8778d67a157b7"),
    "data/config/input_map": (255568, "7325183073d51c4aff0d45801d813f870d674fa25d15689745eb897036f18f3b"),
    "data/config/audio_cues": (416091, "ae35f9d0b7a079b95b5d59064d9eaa158209938b4bf5273310e4dcf28905a730"),
    "data/config/replay_version": (13496, "68c9660a3aa3d7363501da804d0f2fc787583a5f4fc07c2731d889ad22fcc358"),
    "data/ui/font_atlas": None,
    "data/ui/layouts": None,
}
P86_SOURCE_BY_ENTRY: dict[str, str] = {
    "gameplay/scoring": "data/gameplay/scoring.json",
    "gameplay/config": "data/gameplay/config.json",
    "gameplay/levels": "data/gameplay/levels.json",
    "gameplay/drinks": "data/gameplay/drinks.json",
    "gameplay/fam_rules": "data/gameplay/fam_rules.json",
    "gameplay/skill_items": "data/gameplay/skill_items.json",
    "gameplay/souls": "data/gameplay/souls.json",
    "gameplay/bar_rules": "data/gameplay/bar_rules.json",
    "gameplay/search_mode": "data/gameplay/search_mode.json",
    "gameplay/decks": "data/gameplay/decks.json",
    "gameplay/text": "data/gameplay/text.json",
    "gameplay/curves": "data/gameplay/curves.json",
    "gameplay/localization_keys": "data/gameplay/localization_keys.json",
    "gameplay/asset_census": "data/gameplay/asset_census.json",
    "data/config/boot_config": "data/config/boot_config.json",
    "data/config/save_schema": "data/config/save_schema.json",
    "data/config/input_map": "data/config/input_map.json",
    "data/config/audio_cues": "data/config/audio_cues.json",
    "data/config/replay_version": "data/config/replay_version.json",
}
SCORING_PACK = "data"
SCORING_OFFSET = 2836320
SCORING_SIZE = 951
SCORING_RAW_BYTES = 4235
SCORING_SHA256 = "5a9e1baaf6411134c04f265ea8d65d65920c10f5c03cc9c9211d5ab4ec9340ea"

EXTRA_FILE_COUNT = 321
BUNDLE_MANIFEST_ENTRIES = 2681
P86_AGGREGATE_COUNT = 2
STAGE_COUNTS = {"analysis": 184, "movies": 86, "data": 43, "assets": 104, "sce_sys": 3, "sce_module": 2}
STAGE_TOTAL_FILES = 423
EXTRACT_TOTAL_FILES = 422
SYNTHETIC_COIN_HOOK_RE = re.compile(
    r"victory_coin_reward\s*=\s*\[[^\]]*\]\s*\([^)]*\)\s*"
    r"(?:->\s*[^{;]+)?\{[^{}]*?\breturn\s+(?:\d+|true|false)\b",
    re.S,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.observations: list[str] = []

    def add(self, group: str, name: str, ok: bool, detail: Any = "") -> bool:
        ok = bool(ok)
        self.checks.append(
            {"group": group, "name": name, "ok": ok, "detail": detail}
        )
        return ok

    def info(self, msg: str) -> None:
        self.observations.append(msg)

    def failures(self) -> list[dict[str, Any]]:
        return [c for c in self.checks if not c["ok"]]

    def summary(self) -> dict[str, int]:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c["ok"])
        return {"total": total, "passed": passed, "failed": total - passed}


def extract_entry(assets_root: Path, manifest: dict, entry: dict) -> bytes:
    """Inflate a bundle manifest entry (zlib) from the pack files."""
    pack = next(p for p in manifest["packs"] if p["id"] == entry["pack"])
    fpath = assets_root / pack["path"]
    with fpath.open("rb") as fh:
        if "blocks" in entry:
            parts = []
            for blk in entry["blocks"]:
                fh.seek(blk["offset"])
                parts.append(zlib.decompress(fh.read(blk["size"])))
            return b"".join(parts)
        fh.seek(entry["offset"])
        data = fh.read(entry["size"])
        return zlib.decompress(data) if entry.get("codec") == "zlib" else data


def has_synthetic_coin_hook(text: str) -> bool:
    """True when source installs a constant-return victory_coin_reward hook."""
    return bool(SYNTHETIC_COIN_HOOK_RE.search(text))


def host_path_hits(data: bytes, regex: re.Pattern[bytes] = HOST_PATH_RE) -> list[str]:
    return sorted({m.group(0).decode("latin-1") for m in regex.finditer(data)})


# ---------------------------------------------------------------------------
# Source audit
# ---------------------------------------------------------------------------
def audit_source(
    a: Audit,
    getter: Callable[[str], bytes | None],
    label: str,
    source_root: Path | None = None,
) -> dict[str, Any]:
    evidence: dict[str, Any] = {"label": label, "files": {}}

    def pin_group(group: str, pins: dict[str, tuple[int, str]]) -> None:
        for rel, (want_bytes, want_sha) in pins.items():
            data = getter(rel)
            if data is None:
                a.add(group, f"source.{rel}", False, "missing")
                evidence["files"][rel] = {"exists": False}
                continue
            got_sha = sha256_bytes(data)
            ok = len(data) == want_bytes and got_sha == want_sha
            detail = {"bytes": len(data), "sha256": got_sha}
            if not ok:
                detail["expected"] = {"bytes": want_bytes, "sha256": want_sha}
                if got_sha in STALE_SOURCE_LABELS:
                    detail["diagnosis"] = STALE_SOURCE_LABELS[got_sha]
            a.add(group, f"source.{rel}", ok, detail)
            evidence["files"][rel] = detail

    pin_group("runtime", RUNTIME_PINS)
    pin_group("gnm", GNM_PINS)
    pin_group("final_gameplay", FINAL_GAMEPLAY_BASE_PINS)

    # Final session blob: must be exactly p95 a900566a or p95+p87 5ad3c14a.
    session_variant = None
    session_detail: dict[str, Any] = {}
    for variant, pins in FINAL_SESSION_VARIANTS.items():
        ok = True
        vdet: dict[str, Any] = {}
        for rel, (want_bytes, want_sha) in pins.items():
            data = getter(rel)
            got_sha = sha256_bytes(data) if data is not None else None
            matched = bool(data is not None and len(data) == want_bytes and got_sha == want_sha)
            row: dict[str, Any] = {
                "bytes": None if data is None else len(data),
                "sha256": got_sha,
                "match": matched,
            }
            if not matched:
                row["expected"] = {"bytes": want_bytes, "sha256": want_sha}
                if got_sha in STALE_SOURCE_LABELS:
                    row["diagnosis"] = STALE_SOURCE_LABELS[got_sha]
            vdet[rel] = row
            ok = ok and matched
            if data is not None:
                evidence["files"].setdefault(rel, row)
        session_detail[variant] = vdet
        if ok and session_variant is None:
            session_variant = variant
    a.add(
        "final_gameplay",
        "source.main_game_session.pin_final_variant",
        session_variant is not None,
        {"variant": session_variant, "detail": session_detail},
    )
    evidence["session_variant"] = session_variant
    if session_variant == "p95_p87_5ad3c14a":
        pin_group("p87", P87_EXTRA_PINS)
    elif session_variant == "p95_a900566a":
        a.info(
            "source matches p95 tip a900566a WITHOUT the p87 merge (5ad3c14a); "
            "p87 recovered level/cost/rule-0002 wiring is absent"
        )

    # Entry wiring: must be one of the two accepted input-driven variants.
    entry_ok = False
    matched_variant = None
    entry_details: dict[str, Any] = {}
    for variant, pins in ENTRY_VARIANTS.items():
        all_ok = True
        for rel, (want_bytes, want_sha) in pins.items():
            data = getter(rel)
            got_sha = sha256_bytes(data) if data is not None else None
            entry_details.setdefault(rel, {})[variant] = {
                "bytes": None if data is None else len(data),
                "sha256": got_sha,
                "match": bool(data is not None and len(data) == want_bytes and got_sha == want_sha),
            }
            if not entry_details[rel][variant]["match"]:
                all_ok = False
        if all_ok:
            entry_ok = True
            matched_variant = variant
            break
    # explicit rejection of p91 6d4211a6 auto-flow entry
    ps4_entry = getter("src/ps4_app/ps4_entry.cpp")
    rejected = None
    if ps4_entry is not None:
        h = sha256_bytes(ps4_entry)
        if h in REJECTED_ENTRY_SHA256:
            rejected = REJECTED_ENTRY_SHA256[h]
    a.add(
        "entry",
        "source.entry_wiring",
        entry_ok and rejected is None,
        {
            "variant": matched_variant,
            "rejected": rejected,
            "detail": entry_details,
        },
    )
    evidence["entry_variant"] = matched_variant
    if matched_variant:
        for rel in ENTRY_VARIANTS[matched_variant]:
            d = getter(rel)
            if d is not None:
                evidence["files"][rel] = {"bytes": len(d), "sha256": sha256_bytes(d)}

    # Structural: ps4_entry wires the RuntimeEngine input flow.
    if ps4_entry is not None:
        text = ps4_entry.decode("utf-8", "replace")
        ok = ("dispatchEntryFlowInput" in text) and ("RuntimeEngine" in text) and ("runtime_entry_flow.h" in text)
        a.add(
            "entry",
            "source.ps4_entry.runtime_engine_wiring",
            ok,
            "dispatchEntryFlowInput+RuntimeEngine+runtime_entry_flow.h required",
        )
    # Synthetic coin hook: rejected even if a tree re-pins main_game_session.
    mgs = getter("src/gameplay/main_game_session.cpp")
    if mgs is not None:
        hook = has_synthetic_coin_hook(mgs.decode("utf-8", "replace"))
        a.add(
            "final_gameplay",
            "source.main_game_session.no_synthetic_victory_coin_hook",
            not hook,
            "p86 3249452b removed the constant victory_coin_reward=100 host hook"
            if hook
            else "no constant victory_coin_reward hook",
        )
    # GNM default shader dir source semantics.
    backend = getter("src/render/ps4/ps4_gnm_backend.cpp")
    if backend is not None:
        bt = backend.decode("utf-8", "replace")
        ok = (
            "DG_PS4_DEFAULT_SHADER_DIR" in bt
            and "default_ps4_shader_dir" in bt
            and "C:/Program Files/Git" not in bt
        )
        a.add(
            "gnm",
            "source.gnm_backend.shader_dir_default_macro",
            ok,
            "default_ps4_shader_dir() must read DG_PS4_DEFAULT_SHADER_DIR with no host path",
        )
    rc = getter("src/render/CMakeLists.txt")
    if rc is not None:
        ct = rc.decode("utf-8", "replace")
        ok = ('set(DG_PS4_SHADER_DIR "/app0/assets/shaders"' in ct) and ("C:/Program Files/Git" not in ct)
        a.add(
            "gnm",
            "source.render_cmake.shader_dir_default",
            ok,
            'CMake default must be set(DG_PS4_SHADER_DIR "/app0/assets/shaders" ...)',
        )
    return evidence


def source_from_dir(root: Path) -> Callable[[str], bytes | None]:
    def get(rel: str) -> bytes | None:
        p = root / rel
        return p.read_bytes() if p.is_file() else None

    return get


def source_from_git(repo: Path, ref: str) -> Callable[[str], bytes | None]:
    def get(rel: str) -> bytes | None:
        p = subprocess.run(
            ["git", "show", f"{ref}:{rel}"],
            cwd=str(repo),
            capture_output=True,
        )
        return p.stdout if p.returncode == 0 else None

    return get


# ---------------------------------------------------------------------------
# ELF / eboot audit
# ---------------------------------------------------------------------------
def audit_elf(a: Audit, data: bytes, label: str = "elf", expect_sha: str | None = None) -> dict[str, Any]:
    sha = sha256_bytes(data)
    ev: dict[str, Any] = {"label": label, "bytes": len(data), "sha256": sha}
    a.add("elf", "elf.magic", data[:4] == ELF_MAGIC, data[:4].hex())
    a.add("elf", "elf.class64", len(data) > 5 and data[4] == 2, f"ei_class={data[4] if len(data) > 5 else None}")
    bad_reason = BAD_ELFS.get(sha)
    a.add("elf", "elf.not_known_bad_sha256", bad_reason is None, bad_reason or "not in denylist")
    stale = STALE_SOURCE_ELFS.get(sha)
    a.add(
        "elf",
        "elf.not_known_stale_source_sha256",
        stale is None,
        stale[1] if stale else "not a stale-source ELF",
    )
    canonical = CANONICAL_ELF_CANDIDATES.get(sha)
    if canonical:
        a.info(f"ELF is canonical candidate {sha[:8]}: {canonical[1]}")
    elif stale is None and bad_reason is None:
        a.info(
            f"ELF sha {sha[:8]} is unclassified: structural hygiene checked; "
            "audit its source tree with the source mode"
        )
    a.add(
        "elf",
        "elf.shader_dir.clean_default_present",
        data.count(b"/app0/assets/shaders") >= 1,
        f"count(/app0/assets/shaders)={data.count(b'/app0/assets/shaders')}",
    )
    bad_host = {m.decode("latin-1"): data.count(m) for m in ELF_FORBIDDEN_MARKERS if data.count(m)}
    a.add(
        "elf",
        "elf.shader_dir.no_host_mangled_path",
        not bad_host,
        bad_host or "no C:/Program Files/Git in ELF",
    )
    hits = host_path_hits(data)
    a.add("elf", "elf.no_host_drive_paths", not hits, hits or "none")
    marker_counts = {m.decode(): data.count(m) for m in ELF_REQUIRED_MARKERS}
    missing = [m.decode() for m in ELF_REQUIRED_MARKERS if data.count(m) == 0]
    a.add("elf", "elf.runtime_markers", not missing, {"counts": marker_counts, "missing": missing})
    if expect_sha:
        a.add("elf", "elf.expected_sha256", sha == expect_sha.lower(), {"got": sha, "want": expect_sha.lower()})
    a.add("elf", "elf.minimum_payload_size", len(data) >= MIN_ELF_BYTES, {"bytes": len(data), "minimum": MIN_ELF_BYTES})
    if canonical or stale:
        want_bytes = (canonical or stale)[0]
        a.add("elf", "elf.known_identity_bytes", len(data) == want_bytes, {"bytes": len(data), "expected": want_bytes})
    ev["host_path_hits"] = hits
    ev["marker_counts"] = marker_counts
    ev["canonical_label"] = canonical[1] if canonical else None
    ev["stale_source"] = stale[1] if stale else None
    return ev


def audit_eboot_bytes(a: Audit, data: bytes, label: str = "eboot") -> dict[str, Any]:
    sha = sha256_bytes(data)
    ev: dict[str, Any] = {"label": label, "bytes": len(data), "sha256": sha}
    a.add("eboot", "eboot.fself_magic", data[:4] == FSELF_MAGIC, data[:4].hex())
    bad_prefix = next((p for p in BAD_EBOOT_PREFIXES if sha.startswith(p)), None)
    a.add(
        "eboot",
        "eboot.not_known_bad_sha256",
        bad_prefix is None,
        BAD_EBOOT_PREFIXES.get(bad_prefix or "", "not in forbidden prefix list"),
    )
    a.add(
        "eboot",
        "eboot.shader_dir.clean_default_present",
        data.count(b"/app0/assets/shaders") >= 1,
        f"count(/app0/assets/shaders)={data.count(b'/app0/assets/shaders')}",
    )
    bad_host = {m.decode("latin-1"): data.count(m) for m in ELF_FORBIDDEN_MARKERS if data.count(m)}
    a.add(
        "eboot",
        "eboot.shader_dir.no_host_mangled_path",
        not bad_host,
        bad_host or "no C:/Program Files/Git in eboot",
    )
    hits = host_path_hits(data, EBOOT_HOST_PATH_RE)
    a.add("eboot", "eboot.no_host_drive_paths", not hits, hits or "none (build-host C:/dgps4-* metadata ignored)")
    marker_counts = {m.decode(): data.count(m) for m in EBOOT_REQUIRED_MARKERS}
    missing = [m.decode() for m in EBOOT_REQUIRED_MARKERS if data.count(m) == 0]
    a.add("eboot", "eboot.runtime_markers", not missing, {"counts": marker_counts, "missing": missing})
    ev["host_path_hits"] = hits
    ev["marker_counts"] = marker_counts
    return ev


# ---------------------------------------------------------------------------
# Artifact (stage / extract) audit
# ---------------------------------------------------------------------------
def audit_artifact(
    a: Audit,
    root: Path,
    *,
    allow_manifest_shas: Iterable[str] = (),
    source_root: Path | None = None,
    build_info: Path | None = None,
    elf_path: Path | None = None,
) -> dict[str, Any]:
    evidence: dict[str, Any] = {"root": str(root)}
    allow_manifest = {s.lower() for s in allow_manifest_shas if s}

    # 1. boot files
    boot_ev = {}
    for rel, (want_bytes, want_sha) in BOOT_FILES.items():
        p = root / rel
        if not p.is_file():
            a.add("boot", f"boot.{rel}", False, "missing")
            boot_ev[rel] = {"exists": False}
            continue
        b = p.read_bytes()
        got = sha256_bytes(b)
        ok = len(b) == want_bytes and got == want_sha
        a.add("boot", f"boot.{rel}", ok, {"bytes": len(b), "sha256": got})
        boot_ev[rel] = {"exists": True, "bytes": len(b), "sha256": got, "ok": ok}
    evidence["boot_files"] = boot_ev

    # 2. movie manifest copies + semantic invariants
    man_ev: dict[str, Any] = {"copies": {}}
    manifest_obj: dict | None = None
    accepted_ok = {MANIFEST_PIN_SHA256} | allow_manifest
    for rel in MANIFEST_COPIES:
        p = root / rel
        if not p.is_file():
            a.add("manifest", f"manifest.{rel}.exists", False, "missing")
            man_ev["copies"][rel] = {"exists": False}
            continue
        b = p.read_bytes()
        sha = sha256_bytes(b)
        pin_ok = sha in accepted_ok and len(b) == MANIFEST_PIN_BYTES
        detail: dict[str, Any] = {"bytes": len(b), "sha256": sha, "pinned": pin_ok}
        if sha == STALE_MANIFEST_SHA256:
            detail["diagnosis"] = "stale action-policy manifest 1df0c144 (165744 B, 376766973 B payloads)"
        elif not pin_ok and sha in MANIFEST_KNOWN_SEMANTIC_SHA256:
            detail["diagnosis"] = MANIFEST_KNOWN_SEMANTIC_SHA256[sha] + (
                "; pass --allow-manifest-sha to accept explicitly (NOT default: pin is 370f53cf)"
            )
        a.add("manifest", f"manifest.{rel}.pinned_sha256", pin_ok, detail)
        if sha == MANIFEST_PIN_SHA256 and len(b) == MANIFEST_PIN_BYTES:
            pass
        elif sha in accepted_ok:
            pass
        man_ev["copies"][rel] = {"exists": True, "bytes": len(b), "sha256": sha, "pinned": pin_ok}
        if manifest_obj is None:
            try:
                obj = json.loads(b.decode("utf-8"))
                manifest_obj = obj
            except Exception as exc:  # noqa: BLE001
                a.add("manifest", f"manifest.{rel}.json_parse", False, repr(exc))
                continue
        else:
            # all copies must be byte-identical to the first
            first_rel = MANIFEST_COPIES[0]
            fp = root / first_rel
            if fp.is_file():
                a.add(
                    "manifest",
                    f"manifest.{rel}.identical_to_first_copy",
                    b == fp.read_bytes(),
                    "copies must be byte-identical",
                )

    if manifest_obj is not None:
        try:
            videos = manifest_obj.get("videos") or []
            summary = manifest_obj.get("summary") or {}
            source_manifest = manifest_obj.get("source_manifest") or {}
            sem_ok = (
                manifest_obj.get("schema") == "dgps4.prepared-movies.v1"
                and manifest_obj.get("policy") == "uniform720"
                and source_manifest.get("sha256") == SOURCE_MANIFEST_SHA256
                and source_manifest.get("videos") == MOVIE_COUNT
                and len(videos) == MOVIE_COUNT
                and summary.get("outputs") == MOVIE_COUNT
                and summary.get("failed") == 0
                and summary.get("escalated") == 0
                and summary.get("output_bytes") == MOVIE_TOTAL_BYTES
                and (summary.get("output_resolutions") or {}).get("1280x720") == MOVIE_COUNT
                and (summary.get("output_video_profiles") or {}).get("High@L4.0") == MOVIE_COUNT
                and (summary.get("pack_digest_sha256") or summary.get("pack_digest")) == UNIFORM720_PACK_DIGEST
                and all(
                    isinstance(v, dict)
                    and v.get("ok") is True
                    and v.get("action") == "transcode"
                    and int(v.get("index", -1)) == i
                    and v.get("output_relpath") == f"movies/movie_{i:02d}.mp4"
                    and (v.get("output") or {}).get("width") == 1280
                    and (v.get("output") or {}).get("height") == 720
                    and (v.get("output") or {}).get("profile") == "High"
                    and (v.get("output") or {}).get("level") == 40
                    for i, v in enumerate(videos)
                )
            )
            a.add(
                "manifest",
                "manifest.semantics_uniform720",
                sem_ok,
                {
                    "schema": manifest_obj.get("schema"),
                    "policy": manifest_obj.get("policy"),
                    "videos": len(videos),
                    "output_bytes": summary.get("output_bytes"),
                    "pack_digest": summary.get("pack_digest_sha256") or summary.get("pack_digest"),
                },
            )
            # 3. movie payloads
            bad_movies: list[dict[str, Any]] = []
            total_bytes = 0
            for v in videos:
                if not isinstance(v, dict):
                    continue
                rel = v.get("output_relpath") or ""
                out = v.get("output") or {}
                p = root / rel
                if not p.is_file():
                    bad_movies.append({"path": rel, "error": "missing"})
                    continue
                got_bytes = p.stat().st_size
                got_sha = sha256_file(p)
                total_bytes += got_bytes
                if got_bytes != out.get("bytes") or got_sha != out.get("sha256"):
                    bad_movies.append(
                        {
                            "path": rel,
                            "bytes": got_bytes,
                            "sha256": got_sha,
                            "expected_bytes": out.get("bytes"),
                            "expected_sha256": out.get("sha256"),
                        }
                    )
            a.add(
                "movies",
                "movies.payloads_match_manifest",
                not bad_movies and len(videos) == MOVIE_COUNT and total_bytes == MOVIE_TOTAL_BYTES,
                {
                    "checked": len(videos),
                    "total_bytes": total_bytes,
                    "expected_total_bytes": MOVIE_TOTAL_BYTES,
                    "bad": bad_movies[:5],
                    "bad_count": len(bad_movies),
                },
            )
            man_ev["semantics_ok"] = sem_ok
            man_ev["videos"] = len(videos)
            man_ev["output_bytes"] = summary.get("output_bytes")
        except Exception as exc:  # noqa: BLE001
            a.add("manifest", "manifest.semantics_uniform720", False, f"parse failed: {exc!r}")
    evidence["movie_manifest"] = man_ev

    # 4. shaders
    sh_dir = root / "assets/shaders"
    sh_ev: dict[str, Any] = {}
    if sh_dir.is_dir():
        # /app0/assets/shaders contains exactly the 7 .sb blobs; the p92
        # shader manifest (8cfd506e) is an anchor recorded in build-info /
        # package reports, not a staged file.
        names = sorted(p.name for p in sh_dir.iterdir() if p.is_file())
        expected_names = sorted(SHADERS.keys())
        a.add("shaders", "shaders.exact_file_set", names == expected_names, {"got": names, "want": expected_names})
        bad_sh: dict[str, Any] = {}
        for fn, (want_bytes, want_sha) in SHADERS.items():
            p = sh_dir / fn
            if not p.is_file():
                bad_sh[fn] = "missing"
                continue
            b = p.read_bytes()
            if len(b) != want_bytes or sha256_bytes(b) != want_sha:
                bad_sh[fn] = {"bytes": len(b), "sha256": sha256_bytes(b)}
        a.add("shaders", "shaders.sb_hashes", not bad_sh, bad_sh or f"{len(SHADERS)} shader blobs match pins")
        # shader_dir is recorded in build-info by the fixed build script
        # (check anchor there when build_info is supplied).
        sh_ev["shader_dir"] = str(sh_dir)
    else:
        a.add("shaders", "shaders.dir_exists", False, f"{sh_dir} missing")
    evidence["shaders"] = sh_ev

    # 5. p86 inputs from assets/manifest.json + packs
    p86_ev: dict[str, Any] = {"inputs": {}, "scoring": {}}
    assets_root = root / "assets"
    mpath = assets_root / "manifest.json"
    if mpath.is_file():
        try:
            xmanifest = json.loads(mpath.read_text(encoding="utf-8"))
            entries = xmanifest.get("entries") or []
            xby = {e.get("path"): e for e in entries if isinstance(e, dict)}
            a.add("p86", "p86.bundle_manifest_entries", len(entries) == BUNDLE_MANIFEST_ENTRIES, f"entries={len(entries)}")
            bad: list[dict[str, Any]] = []
            agg: list[str] = []
            for pth, pin in P86_INPUTS.items():
                e = xby.get(pth)
                if e is None:
                    bad.append({"path": pth, "error": "not in assets/manifest.json"})
                    p86_ev["inputs"][pth] = {"error": "missing"}
                    continue
                try:
                    raw = extract_entry(assets_root, xmanifest, e)
                except Exception as exc:  # noqa: BLE001
                    bad.append({"path": pth, "error": f"extract failed: {exc!r}"})
                    p86_ev["inputs"][pth] = {"error": repr(exc)}
                    continue
                sha = sha256_bytes(raw)
                manifest_match = sha == e.get("sha256") and (
                    len(raw) == e.get("raw_size", len(raw))
                )
                row: dict[str, Any] = {
                    "pack": e.get("pack"),
                    "offset": e.get("offset"),
                    "size": e.get("size"),
                    "raw_size": e.get("raw_size"),
                    "codec": e.get("codec"),
                    "extracted_bytes": len(raw),
                    "extracted_sha256": sha,
                    "manifest_match": manifest_match,
                }
                if pin is None:
                    agg.append(pth)
                else:
                    want_bytes, want_sha = pin
                    if len(raw) != want_bytes or sha != want_sha:
                        row["pin_error"] = {"want_bytes": want_bytes, "want_sha256": want_sha}
                        bad.append({"path": pth, **row})
                if not manifest_match:
                    bad.append({"path": pth, "error": "manifest sha/size mismatch", **row})
                p86_ev["inputs"][pth] = row
            a.add(
                "p86",
                "p86.inputs_21",
                not bad and len(p86_ev["inputs"]) == len(P86_INPUTS) and len(agg) == P86_AGGREGATE_COUNT,
                {
                    "expected": len(P86_INPUTS),
                    "found": len(p86_ev["inputs"]),
                    "source_pinned_19": len([p for p, v in P86_INPUTS.items() if v is not None]),
                    "generated_aggregates_deferred": agg,
                    "bad": bad[:5],
                    "bad_count": len(bad),
                },
            )
            if source_root is not None:
                src_bad: list[str] = []
                for pth, rel in P86_SOURCE_BY_ENTRY.items():
                    e = xby.get(pth)
                    f = source_root / rel
                    if e is None or not f.is_file():
                        src_bad.append(f"{pth}:missing")
                        continue
                    raw = extract_entry(assets_root, xmanifest, e)
                    if raw != f.read_bytes():
                        src_bad.append(f"{pth}!= {rel}")
                a.add("p86", "p86.inputs_byte_equal_source_root", not src_bad, src_bad[:5] or "19/19 byte-equal")
            sc = xby.get("gameplay/scoring")
            if sc is not None:
                try:
                    raw = extract_entry(assets_root, xmanifest, sc)
                    sj = json.loads(raw.decode("utf-8"))
                    plt = (sj.get("data") or {}).get("playerLevelTable") or {}
                    sem = {
                        "schema": sj.get("schema"),
                        "counts": sj.get("counts"),
                        "rows": len(plt.get("rows") or []),
                        "rowCount": plt.get("rowCount"),
                        "asset": plt.get("asset"),
                    }
                    anchor_ok = (
                        sha256_bytes(raw) == SCORING_SHA256
                        and len(raw) == SCORING_RAW_BYTES
                        and sc.get("pack") == SCORING_PACK
                        and sc.get("offset") == SCORING_OFFSET
                        and sc.get("size") == SCORING_SIZE
                    )
                    sem_ok = (
                        sem["schema"] == "dgps4.gameplay.scoring/1"
                        and sem["counts"]
                        == {
                            "characters": 2,
                            "maxLevel": 20,
                            "minLevel": 1,
                            "playerLevelRows": 20,
                            "totalXpToLevelHard": 1934,
                            "totalXpToLevelNormal": 1372,
                        }
                        and sem["rows"] == 20
                        and sem["rowCount"] == 20
                    )
                    a.add("p86", "p86.scoring_anchor", anchor_ok, {"pack": sc.get("pack"), "offset": sc.get("offset"), "size": sc.get("size"), "extracted_bytes": len(raw), "extracted_sha256": sha256_bytes(raw)})
                    a.add("p86", "p86.scoring_semantics", sem_ok, sem)
                    p86_ev["scoring"] = {"anchor_ok": anchor_ok, "semantics": sem}
                except Exception as exc:  # noqa: BLE001
                    a.add("p86", "p86.scoring_anchor", False, f"parse failed: {exc!r}")
        except Exception as exc:  # noqa: BLE001
            a.add("p86", "p86.bundle_manifest_parse", False, repr(exc))
    else:
        a.add("p86", "p86.bundle_manifest_present", False, f"{mpath} missing")
    evidence["p86"] = p86_ev

    # 6. file counts (stage vs extract)
    files: list[str] = []
    for dp, _dn, fns in os.walk(root):
        for fn in fns:
            rel = (Path(dp) / fn).relative_to(root).as_posix()
            files.append(rel)
    file_set = set(files)
    counts: dict[str, int] = {}
    for rel in files:
        top = rel.split("/", 1)[0]
        counts[top] = counts.get(top, 0) + 1
    is_stage = "sce_sys/param.sfo" in file_set
    is_extract = (not is_stage) and ("sce_sys/keystone" in file_set)
    filtered = [r for r in files if r != "pkg.gp4"]
    if is_stage:
        sub = {k: counts.get(k, 0) for k in STAGE_COUNTS}
        ok = len(filtered) == STAGE_TOTAL_FILES and sub == STAGE_COUNTS and counts.get("eboot.bin") == 1
        a.add(
            "shape",
            "shape.stage_file_counts",
            ok,
            {"mode": "stage", "files_excl_pkg_gp4": len(filtered), "expected": STAGE_TOTAL_FILES, "subdirs": sub, "expected_subdirs": STAGE_COUNTS, "top_level_files": counts.get("eboot.bin")},
        )
        evidence["shape"] = {"mode": "stage", "total_excl_pkg_gp4": len(filtered), "subdirs": sub}
    elif is_extract:
        a.add(
            "shape",
            "shape.extract_file_count",
            len(files) == EXTRACT_TOTAL_FILES,
            {"mode": "extract", "files": len(files), "expected": EXTRACT_TOTAL_FILES, "subdirs": counts},
        )
        evidence["shape"] = {"mode": "extract", "files": len(files), "subdirs": counts}
    else:
        a.add(
            "shape",
            "shape.stage_or_extract_detected",
            False,
            {"mode": "unknown", "has_param_sfo": "sce_sys/param.sfo" in file_set, "has_keystone": "sce_sys/keystone" in file_set, "files": len(files)},
        )

    # 7. eboot
    eboot_path = root / "eboot.bin"
    eboot_ev: dict[str, Any] = {}
    if eboot_path.is_file():
        eboot_ev = audit_eboot_bytes(a, eboot_path.read_bytes(), "eboot.bin")
    else:
        a.add("eboot", "eboot.exists", False, f"{eboot_path} missing")
    evidence["eboot"] = eboot_ev

    # 8. build-info + optional ELF cross-check
    if build_info is not None:
        if not build_info.is_file():
            a.add("build_info", "build_info.exists", False, str(build_info))
        else:
            kv: dict[str, str] = {}
            for line in build_info.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    kv[k.strip()] = v.strip()
            a.add("build_info", "build_info.render_ps4_gnm", kv.get("render_ps4_gnm") == "ON", kv.get("render_ps4_gnm"))
            a.add("build_info", "build_info.split_release_0", kv.get("split_release") == "0", kv.get("split_release"))
            a.add("build_info", "build_info.packaging_ok", kv.get("packaging") == "ok", kv.get("packaging"))
            a.add(
                "build_info",
                "build_info.extra_file_count",
                kv.get("extra_file_count") == str(EXTRA_FILE_COUNT),
                {"extra_file_count": kv.get("extra_file_count"), "expected": EXTRA_FILE_COUNT},
            )
            bi_man = (kv.get("prepared_movies_manifest_sha256") or "").lower()
            a.add(
                "build_info",
                "build_info.prepared_movies_manifest_pin",
                bi_man == MANIFEST_PIN_SHA256,
                {"prepared_movies_manifest_sha256": bi_man, "expected": MANIFEST_PIN_SHA256},
            )
            if eboot_ev.get("sha256"):
                a.add(
                    "build_info",
                    "build_info.eboot_anchor_matches",
                    kv.get("eboot_sha256") == eboot_ev["sha256"] and str(eboot_ev["bytes"]) == kv.get("eboot_bytes"),
                    {"build_info": {"eboot_sha256": kv.get("eboot_sha256"), "eboot_bytes": kv.get("eboot_bytes")}, "computed": {"eboot_sha256": eboot_ev["sha256"], "eboot_bytes": eboot_ev["bytes"]}},
                )
            bi_elf = (kv.get("elf_sha256") or "").lower()
            a.add(
                "build_info",
                "build_info.elf_sha_not_known_bad",
                bool(bi_elf) and bi_elf not in BAD_ELFS,
                {"elf_sha256": bi_elf, "diagnosis": BAD_ELFS.get(bi_elf)},
            )
            stale_bi = STALE_SOURCE_ELFS.get(bi_elf)
            a.add(
                "build_info",
                "build_info.elf_sha_not_stale_source",
                stale_bi is None,
                {"elf_sha256": bi_elf, "diagnosis": stale_bi[1] if stale_bi else "not a known stale-source ELF"},
            )
            canon_bi = CANONICAL_ELF_CANDIDATES.get(bi_elf)
            if canon_bi:
                a.info(f"build-info ELF is canonical candidate {bi_elf[:8]}: {canon_bi[1]}")
            elif bi_elf not in BAD_ELFS and bi_elf not in STALE_SOURCE_ELFS:
                a.info(f"build-info ELF sha {bi_elf[:8]} is unclassified; audit its source tree separately")
            try:
                bi_elf_bytes = int(kv.get("elf_bytes") or "0")
            except ValueError:
                bi_elf_bytes = 0
            a.add(
                "build_info",
                "build_info.elf_bytes_sane",
                bi_elf_bytes >= MIN_ELF_BYTES,
                {"elf_bytes": kv.get("elf_bytes")},
            )
            sh_anchor = (kv.get("shader_manifest_sha256") or "").lower()
            if sh_anchor:
                a.add(
                    "build_info",
                    "build_info.shader_manifest_anchor",
                    sh_anchor == SHADER_MANIFEST_SHA256,
                    {"shader_manifest_sha256": sh_anchor, "expected": SHADER_MANIFEST_SHA256},
                )
            else:
                a.info(
                    "build-info.txt has no shader_manifest_sha256 line; 7 shader blobs are "
                    "verified by pinned per-file sha256/bytes"
                )
            evidence["build_info"] = {
                k: kv.get(k)
                for k in (
                    "elf_sha256",
                    "elf_bytes",
                    "eboot_sha256",
                    "eboot_bytes",
                    "render_ps4_gnm",
                    "split_release",
                    "packaging",
                    "extra_file_count",
                    "prepared_movies_manifest_sha256",
                )
            }
            if elf_path is not None and elf_path.is_file():
                esha = sha256_file(elf_path)
                a.add(
                    "build_info",
                    "build_info.elf_file_matches_anchor",
                    esha == bi_elf,
                    {"elf_file_sha256": esha, "build_info_elf_sha256": bi_elf},
                )
    if elf_path is not None:
        if not elf_path.is_file():
            a.add("elf", "elf.exists", False, str(elf_path))
        else:
            evidence["elf"] = audit_elf(a, elf_path.read_bytes(), str(elf_path))
    return evidence


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def emit(a: Audit, evidence: dict[str, Any], json_path: str | None, quiet: bool) -> int:
    failures = a.failures()
    verdict = "PASS" if not failures else "FAIL"
    summary = a.summary()
    if not quiet:
        for c in a.checks:
            detail = c["detail"]
            if not isinstance(detail, str):
                detail = json.dumps(detail, sort_keys=True, ensure_ascii=False)
            if len(detail) > 400:
                detail = detail[:400] + "..."
            print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['group']}.{c['name']}: {detail}")
        for obs in a.observations:
            print(f"[INFO] {obs}")
    print(
        f"VERDICT {verdict}: {summary['passed']}/{summary['total']} checks passed, "
        f"{summary['failed']} failed"
    )
    for c in failures[:20]:
        detail = c["detail"] if isinstance(c["detail"], str) else json.dumps(c["detail"], sort_keys=True, ensure_ascii=False)
        if len(detail) > 240:
            detail = detail[:240] + "..."
        print(f"  FAILED {c['group']}.{c['name']}: {detail}")
    if json_path:
        out = {
            "schema": SCHEMA,
            "generated_utc": utc_now(),
            "verdict": verdict,
            "summary": summary,
            "checks": a.checks,
            "observations": a.observations,
            "evidence": evidence,
        }
        Path(json_path).write_text(json.dumps(out, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return 0 if not failures else 2


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="mode", required=True)

    sp = sub.add_parser("source", help="audit merged source tree against byte-exact pins")
    sp.add_argument("--source-dir", default="", help="path to a source work tree")
    sp.add_argument("--git-repo", default="", help="git repo path (with --git-ref)")
    sp.add_argument("--git-ref", default="", help="git ref/commit to audit")
    sp.add_argument("--json", default="")
    sp.add_argument("--quiet", action="store_true")

    ep = sub.add_parser("elf", help="audit a PS4 ELF payload")
    ep.add_argument("--elf", required=True)
    ep.add_argument("--expect-elf-sha", default="")
    ep.add_argument("--json", default="")
    ep.add_argument("--quiet", action="store_true")

    ap_ = sub.add_parser("artifact", help="audit a package stage or extract root")
    ap_.add_argument("--root", required=True)
    ap_.add_argument("--elf", default="", help="optional payload ELF to audit/cross-check")
    ap_.add_argument("--build-info", default="", help="optional build-info.txt")
    ap_.add_argument("--source-root", default="", help="optional source tree for byte-equal p86 inputs")
    ap_.add_argument("--allow-manifest-sha", action="append", default=[], help="extra accepted manifest raw sha256 (explicit override)")
    ap_.add_argument("--json", default="")
    ap_.add_argument("--quiet", action="store_true")

    args = ap.parse_args(argv)
    a = Audit()
    evidence: dict[str, Any] = {"mode": args.mode}

    if args.mode == "source":
        if args.source_dir and (args.git_repo or args.git_ref):
            print("error: use either --source-dir or --git-repo/--git-ref", file=sys.stderr)
            return 1
        if args.source_dir:
            root = Path(args.source_dir).resolve()
            if not root.is_dir():
                print(f"error: --source-dir not a directory: {root}", file=sys.stderr)
                return 1
            getter = source_from_dir(root)
            evidence["source"] = {"kind": "dir", "root": str(root)}
        elif args.git_repo and args.git_ref:
            repo = Path(args.git_repo).resolve()
            getter = source_from_git(repo, args.git_ref)
            evidence["source"] = {"kind": "git", "repo": str(repo), "ref": args.git_ref}
        else:
            print("error: source requires --source-dir or both --git-repo and --git-ref", file=sys.stderr)
            return 1
        src_ev = audit_source(
            a, getter, evidence["source"].get("root") or evidence["source"].get("ref", "")
        )
        evidence["source"].update(src_ev)
    elif args.mode == "elf":
        p = Path(args.elf)
        if not p.is_file():
            print(f"error: ELF not found: {p}", file=sys.stderr)
            return 1
        evidence["elf"] = audit_elf(a, p.read_bytes(), str(p), args.expect_elf_sha or None)
    elif args.mode == "artifact":
        root = Path(args.root).resolve()
        if not root.is_dir():
            print(f"error: root not a directory: {root}", file=sys.stderr)
            return 1
        evidence = audit_artifact(
            a,
            root,
            allow_manifest_shas=args.allow_manifest_sha,
            source_root=Path(args.source_root).resolve() if args.source_root else None,
            build_info=Path(args.build_info).resolve() if args.build_info else None,
            elf_path=Path(args.elf).resolve() if args.elf else None,
        )
        evidence["mode"] = "artifact"
    else:  # pragma: no cover
        return 1
    return emit(a, evidence, args.json or None, getattr(args, "quiet", False))


if __name__ == "__main__":
    raise SystemExit(main())
