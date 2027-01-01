#!/usr/bin/env bash
# Reproducible ps4-kit host setup for Ubuntu 24.04 (WSL2 or GitHub Actions ubuntu-24.04).
#
# Installs:
#   - apt prerequisites (cmake, ninja, glslangValidator, python3-venv, pacman-package-manager, ...)
#   - clang/lld/llvm 21 from apt.llvm.org
#   - PacBrew OpenOrbis at /opt/pacbrew/ps4/openorbis (+ ps4-openorbis-zlib portlib)
#   - iHaiDeeZ/ps4-kit pinned at $PS4_KIT_COMMIT in $PS4_KIT_DIR (outside the project repo)
#   - sysroot: libc++ 21 + libc++abi 21 + libc overlay (toolchain/build-libcxx.sh) + libz.a
#   - optionally the PS4 RADV static libraries (gpu/build-mesa.sh)
#
# Usage: scripts/ps4/setup-ps4-kit.sh [--mesa] [--skip-system] [--ref <sha>]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=ps4-kit-env.sh
source "$HERE/ps4-kit-env.sh"

MESA=0
SKIP_SYSTEM=0
usage() {
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
    echo "Options: --mesa (also build RADV), --skip-system (skip apt/pacman), --ref <sha> (override pin)"
}

while [ $# -gt 0 ]; do
    case "$1" in
        --mesa) MESA=1; shift ;;
        --skip-system) SKIP_SYSTEM=1; shift ;;
        --ref) PS4_KIT_COMMIT="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done
export PS4_KIT_COMMIT

if [ "$(id -u)" -eq 0 ]; then SUDO=""; else SUDO="sudo"; fi
export DEBIAN_FRONTEND=noninteractive

log() { echo "== $*"; }

if [ "$SKIP_SYSTEM" != 1 ]; then
    log "[1/6] apt prerequisites"
    $SUDO apt-get update -qq
    $SUDO apt-get install -y -qq \
        build-essential git curl ca-certificates gnupg xz-utils unzip zip \
        python3 python3-venv python3-pip cmake ninja-build glslang-tools \
        pacman-package-manager libarchive-tools autoconf libtool nasm pkg-config \
        wget bison flex gettext file ccache

    log "[2/6] LLVM/Clang $CLANG_VER (apt.llvm.org)"
    if ! command -v "clang-$CLANG_VER" >/dev/null 2>&1; then
        # shellcheck disable=SC1091
        . /etc/os-release
        CODENAME="${LLVM_APT_CODENAME:-${VERSION_CODENAME:-noble}}"
        if ! [ -s /usr/share/keyrings/llvm.gpg ]; then
            curl -fsSL https://apt.llvm.org/llvm-snapshot.gpg.key -o /tmp/llvm-snapshot.gpg.key
            $SUDO sh -c 'gpg --dearmor < /tmp/llvm-snapshot.gpg.key > /usr/share/keyrings/llvm.gpg'
            rm -f /tmp/llvm-snapshot.gpg.key
        fi
        echo "deb [signed-by=/usr/share/keyrings/llvm.gpg] http://apt.llvm.org/${CODENAME}/ llvm-toolchain-${CODENAME}-${CLANG_VER} main" \
            | $SUDO tee "/etc/apt/sources.list.d/llvm${CLANG_VER}.list" >/dev/null
        $SUDO apt-get update -qq
        $SUDO apt-get install -y -qq "clang-${CLANG_VER}" "lld-${CLANG_VER}" "llvm-${CLANG_VER}"
    fi

    log "[3/6] PacBrew OpenOrbis at $OPENORBIS"
    if ! grep -q '^\[pacbrew\]' /etc/pacman.conf; then
        printf '\n[pacbrew]\nSigLevel = Optional TrustAll\nServer = https://pacman.mydedibox.fr/pacbrew/packages/\n' \
            | $SUDO tee -a /etc/pacman.conf >/dev/null
    fi
    $SUDO pacman -Sy --noconfirm >/dev/null
    if ! pacman -Qq ps4-openorbis-clang >/dev/null 2>&1; then
        $SUDO pacman -S --noconfirm --needed ps4-openorbis ps4-openorbis-zlib
    elif ! pacman -Qq ps4-openorbis-zlib >/dev/null 2>&1; then
        $SUDO pacman -S --noconfirm --needed ps4-openorbis-zlib
    fi
fi

# Verify required host tools (PacBrew's ld.lld needs libxml2.so.2; Ubuntu 24.04 ships it).
for t in "clang-$CLANG_VER" "clang++-$CLANG_VER" "ld.lld-$CLANG_VER" "llvm-ar-$CLANG_VER" \
         "llvm-ranlib-$CLANG_VER" "llvm-objcopy-$CLANG_VER" cmake ninja glslangValidator python3; do
    command -v "$t" >/dev/null 2>&1 || { echo "missing required host tool: $t" >&2; exit 1; }
done
[ -x "$OPENORBIS/bin/create-fself" ] || { echo "missing $OPENORBIS/bin/create-fself" >&2; exit 1; }
[ -x "$OPENORBIS/bin/ld.lld" ] || { echo "missing $OPENORBIS/bin/ld.lld" >&2; exit 1; }

log "[4/6] ps4-kit @ $PS4_KIT_COMMIT -> $PS4_KIT_DIR"
if [ ! -d "$PS4_KIT_DIR/.git" ]; then
    mkdir -p "$(dirname "$PS4_KIT_DIR")"
    git clone -q "$PS4_KIT_REPO" "$PS4_KIT_DIR"
fi
if [ "$(git -C "$PS4_KIT_DIR" rev-parse HEAD 2>/dev/null || true)" != "$PS4_KIT_COMMIT" ]; then
    git -C "$PS4_KIT_DIR" fetch -q origin "$PS4_KIT_COMMIT" 2>/dev/null \
        || git -C "$PS4_KIT_DIR" fetch -q --tags origin
    git -C "$PS4_KIT_DIR" checkout -q "$PS4_KIT_COMMIT"
fi
ACTUAL="$(git -C "$PS4_KIT_DIR" rev-parse HEAD)"
[ "$ACTUAL" = "$PS4_KIT_COMMIT" ] || { echo "ps4-kit HEAD $ACTUAL != pinned $PS4_KIT_COMMIT" >&2; exit 1; }

# Upstream stores every file as 100644, so scripts that exec sibling scripts fail ("Permission denied").
chmod +x "$PS4_KIT_DIR"/toolchain/*.sh "$PS4_KIT_DIR"/scripts/*.sh "$PS4_KIT_DIR"/gpu/*.sh \
    "$PS4_KIT_DIR"/samples/*/build.sh "$PS4_KIT_DIR"/toolchain/bin/ps4-cc "$PS4_KIT_DIR"/toolchain/bin/ps4-c++ 2>/dev/null || true

# Local working-tree fix (see reports/tasks/c01.md): ps4_kit_app wraps getaddrinfo/statvfs/fstatvfs but
# only passes --undefined for another subset. On a clean sysroot with PS4_KIT_NETFS=OFF no linked lib
# defines them, so create-fself rejects eboot.bin ("missing module for symbol").
python3 - "$PS4_KIT_DIR/ps4-kit.cmake" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
old = ("foreach (fn openat fstatat unlinkat fchdir fchmodat getcwd realpath utimensat "
       "malloc_usable_size)")
new = ("foreach (fn openat fstatat unlinkat fchdir fchmodat getcwd realpath utimensat "
       "malloc_usable_size getaddrinfo statvfs fstatvfs)")
if new in s:
    print("ps4-kit.cmake: --undefined patch already present")
elif old in s:
    open(p, "w").write(s.replace(old, new, 1))
    print("ps4-kit.cmake: patched --undefined list (+getaddrinfo statvfs fstatvfs)")
else:
    sys.exit("ps4-kit.cmake: --undefined foreach moved; re-check the local patch")
PY

export PS4_KIT="$PS4_KIT_DIR"
mkdir -p "$PSB"/{src,build,out,logs,oelf,host-tools/bin,host-compat,mesa-pkgconfig} \
    "$PS4_SYSROOT"/{lib,include}
if [ ! -e "$HOME/ps4-kit" ] && [ ! -L "$HOME/ps4-kit" ]; then
    ln -s "$PS4_KIT_DIR" "$HOME/ps4-kit"
fi

log "[5/6] sysroot: libc++ $CLANG_VER + libc overlay + zlib"
export PSB OPENORBIS CLANG_VER PS4_SYSROOT
if [ ! -f "$PS4_SYSROOT/lib/libc++.a" ] || [ ! -f "$PS4_SYSROOT/lib/libc++abi.a" ]; then
    if ! bash "$PS4_KIT_DIR/toolchain/build-libcxx.sh" > "$PSB/logs/libcxx-build.log" 2>&1; then
        tail -30 "$PSB/logs/libcxx-build.log" >&2
        exit 1
    fi
elif [ ! -d "$PS4_SYSROOT/libc-overlay" ]; then
    # prepare-sysroot.sh rewrites the overlay headers every time it runs, and newer mtimes make
    # Ninja recompile every Mesa object that includes them (~8 min). Only (re)generate it when the
    # overlay is absent; run the upstream script by hand to refresh it after a ps4-kit update.
    if ! bash "$PS4_KIT_DIR/toolchain/prepare-sysroot.sh" > "$PSB/logs/prepare-sysroot.log" 2>&1; then
        tail -20 "$PSB/logs/prepare-sysroot.log" >&2
        exit 1
    fi
fi
# ps4_kit_link_mesa links $PS4_SYSROOT/lib/libz.a for Mesa's shader cache; Mesa also finds zlib.h in
# $OPENORBIS/usr/include from ps4-openorbis-zlib. Stage both into the kit sysroot without touching
# identical files (keeps Ninja from relinking on repeat runs).
stage_file() { cmp -s "$1" "$2" || cp -f "$1" "$2"; }
stage_file "$OPENORBIS/usr/lib/libz.a" "$PS4_SYSROOT/lib/libz.a"
stage_file "$OPENORBIS/usr/include/zlib.h" "$PS4_SYSROOT/include/zlib.h"
stage_file "$OPENORBIS/usr/include/zconf.h" "$PS4_SYSROOT/include/zconf.h"

log "[6/6] Mesa RADV static libraries"
if [ "$MESA" = 1 ]; then
    if ! bash "$PS4_KIT_DIR/gpu/build-mesa.sh" > "$PSB/logs/mesa-build.log" 2>&1; then
        tail -40 "$PSB/logs/mesa-build.log" >&2
        exit 1
    fi
    while IFS= read -r line; do log "mesa: $line"; done < <(tail -1 "$PSB/logs/mesa-build.log")
fi

log "setup complete"
echo "  ps4-kit : $PS4_KIT_DIR $(git -C "$PS4_KIT_DIR" rev-parse HEAD)"
echo "  sysroot : $PS4_SYSROOT"
echo "  OpenOrbis: $OPENORBIS"
echo "  clang   : $(clang-"$CLANG_VER" --version | head -1)"
echo "  next    : scripts/ps4/build-ps4-kit-sample.sh kit-test --mesa"
