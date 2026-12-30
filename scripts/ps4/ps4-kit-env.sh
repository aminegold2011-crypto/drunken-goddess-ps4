# Shared defaults for the ps4-kit setup/build helpers. Source this file; do not execute it.
#
# Evaluated by agent-10 (task c01) against iHaiDeeZ/ps4-kit:
#   commit a59130492a134443ba7ce747e56968127fe11142 (2026-12-26, main)
# The clone is deliberately kept outside the project repository (default ~/ps4-kit, in the Linux FS).

PS4_KIT_REPO="${PS4_KIT_REPO:-https://github.com/iHaiDeeZ/ps4-kit.git}"
PS4_KIT_COMMIT="${PS4_KIT_COMMIT:-a59130492a134443ba7ce747e56968127fe11142}"
PS4_KIT_DIR="${PS4_KIT_DIR:-$HOME/ps4-kit}"
PSB="${PSB:-$HOME/ps4kit-build}"
OPENORBIS="${OPENORBIS:-/opt/pacbrew/ps4/openorbis}"
CLANG_VER="${CLANG_VER:-21}"
PS4_SYSROOT="${PS4_SYSROOT:-$PSB/sysroot}"
JOBS="${JOBS:-$(nproc)}"

export PS4_KIT_REPO PS4_KIT_COMMIT PS4_KIT_DIR PSB OPENORBIS CLANG_VER PS4_SYSROOT JOBS
