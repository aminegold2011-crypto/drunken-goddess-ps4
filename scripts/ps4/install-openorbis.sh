#!/usr/bin/env bash
# install-openorbis.sh - reproducibly install the OpenOrbis PS4 toolchain.
#
# Defaults are pinned to OpenOrbis/OpenOrbis-PS4-Toolchain release v0.5.4
# (asset toolchain-llvm-18.tar.gz, SHA-256 verified) and install under
# /opt/pacbrew/ps4/openorbis. Override prefix/version/cache with flags or
# OPENORBIS_* environment variables (see --help).
set -euo pipefail

DEFAULT_PREFIX="/opt/pacbrew/ps4/openorbis"
DEFAULT_VERSION="v0.5.4"
DEFAULT_LLVM="18"
DEFAULT_REPO="OpenOrbis/OpenOrbis-PS4-Toolchain"
DEFAULT_CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/openorbis"

# Pinned release asset digests. GitHub release API digest for v0.5.4:
# sha256:3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526
PINNED_V0_5_4_LLVM_18="3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"

PREFIX="${OPENORBIS_PREFIX:-$DEFAULT_PREFIX}"
VERSION="${OPENORBIS_VERSION:-$DEFAULT_VERSION}"
LLVM="${OPENORBIS_LLVM:-$DEFAULT_LLVM}"
CACHE_DIR="${OPENORBIS_CACHE_DIR:-$DEFAULT_CACHE_DIR}"
REPO="${OPENORBIS_REPO:-$DEFAULT_REPO}"
ASSET_OVERRIDE="${OPENORBIS_ASSET:-}"
URL_OVERRIDE="${OPENORBIS_ASSET_URL:-}"
SHA256="${OPENORBIS_SHA256:-}"
FORCE="${OPENORBIS_FORCE:-0}"
INSTALL_DEPS=0
SKIP_TOOL_CHECK="${OPENORBIS_SKIP_TOOL_CHECK:-0}"

log() { printf '[openorbis-install] %s\n' "$*"; }
die() { printf '[openorbis-install] ERROR: %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Usage: install-openorbis.sh [options]

Reproducibly downloads, verifies, and installs the OpenOrbis PS4 toolchain.

Options:
  --prefix DIR       Install prefix (default: /opt/pacbrew/ps4/openorbis)
  --version TAG      OpenOrbis release tag (default: v0.5.4)
  --llvm N           Toolchain LLVM variant to fetch (default: 18)
  --cache-dir DIR    Archive download cache (default: ~/.cache/openorbis)
  --repo OWNER/REPO  GitHub repository (default: OpenOrbis/OpenOrbis-PS4-Toolchain)
  --asset NAME       Release asset name (default: toolchain-llvm-<N>.tar.gz)
  --url URL          Override full release asset URL
  --sha256 HEX       Expected archive SHA-256 (required for unpinned versions)
  --install-deps     Install host build dependencies (clang, lld, make) with apt-get
  --force            Reinstall even if the prefix already has the same version
  -h, --help         Show this help

Environment variables:
  OPENORBIS_PREFIX, OPENORBIS_VERSION, OPENORBIS_LLVM, OPENORBIS_CACHE_DIR,
  OPENORBIS_REPO, OPENORBIS_ASSET, OPENORBIS_ASSET_URL, OPENORBIS_SHA256,
  OPENORBIS_FORCE, OPENORBIS_SKIP_TOOL_CHECK

When run on GitHub Actions, the script appends OO_PS4_TOOLCHAIN,
OO_PS4_TOOLCHAIN_VERSION, OPENORBIS_PREFIX to $GITHUB_ENV and <prefix>/bin/linux
to $GITHUB_PATH. It never prints or stores credentials.
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --prefix) [ "$#" -ge 2 ] || die "--prefix needs a value"; PREFIX="$2"; shift 2 ;;
        --prefix=*) PREFIX="${1#*=}"; shift ;;
        --version) [ "$#" -ge 2 ] || die "--version needs a value"; VERSION="$2"; shift 2 ;;
        --version=*) VERSION="${1#*=}"; shift ;;
        --llvm) [ "$#" -ge 2 ] || die "--llvm needs a value"; LLVM="$2"; shift 2 ;;
        --llvm=*) LLVM="${1#*=}"; shift ;;
        --cache-dir) [ "$#" -ge 2 ] || die "--cache-dir needs a value"; CACHE_DIR="$2"; shift 2 ;;
        --cache-dir=*) CACHE_DIR="${1#*=}"; shift ;;
        --repo) [ "$#" -ge 2 ] || die "--repo needs a value"; REPO="$2"; shift 2 ;;
        --repo=*) REPO="${1#*=}"; shift ;;
        --asset) [ "$#" -ge 2 ] || die "--asset needs a value"; ASSET_OVERRIDE="$2"; shift 2 ;;
        --asset=*) ASSET_OVERRIDE="${1#*=}"; shift ;;
        --url) [ "$#" -ge 2 ] || die "--url needs a value"; URL_OVERRIDE="$2"; shift 2 ;;
        --url=*) URL_OVERRIDE="${1#*=}"; shift ;;
        --sha256) [ "$#" -ge 2 ] || die "--sha256 needs a value"; SHA256="$2"; shift 2 ;;
        --sha256=*) SHA256="${1#*=}"; shift ;;
        --install-deps) INSTALL_DEPS=1; shift ;;
        --force) FORCE=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "unknown argument: $1 (use --help)" ;;
    esac
done

# Validate and normalize inputs.
[[ "$LLVM" =~ ^[0-9]+$ ]] || die "--llvm must be numeric (got '$LLVM')"
[[ "$VERSION" =~ ^[A-Za-z0-9._-]+$ ]] || die "invalid --version '$VERSION'"
[[ "$REPO" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]] || die "invalid --repo '$REPO'"

[ -n "$PREFIX" ] || die "prefix must not be empty"
[[ "$PREFIX" == /* ]] || die "prefix must be an absolute path (got '$PREFIX')"
while [ "${PREFIX%/}" != "$PREFIX" ] && [ "$PREFIX" != "/" ]; do PREFIX="${PREFIX%/}"; done
[[ "$PREFIX" =~ ^/[A-Za-z0-9._/-]+$ ]] || die "prefix contains unsupported characters: '$PREFIX'"
case "$PREFIX" in
    /|/bin|/boot|/dev|/etc|/home|/lib|/lib64|/opt|/proc|/root|/run|/sbin|/sys|/tmp|/usr|/var|"${HOME:-/nonexistent}")
        die "refusing to use unsafe prefix '$PREFIX'" ;;
esac

ASSET="${ASSET_OVERRIDE:-toolchain-llvm-${LLVM}.tar.gz}"
ASSET_URL="${URL_OVERRIDE:-https://github.com/${REPO}/releases/download/${VERSION}/${ASSET}}"

if [ -z "$SHA256" ]; then
    case "${VERSION}:${LLVM}" in
        "v0.5.4:18") SHA256="$PINNED_V0_5_4_LLVM_18" ;;
        *) die "no pinned SHA-256 for ${VERSION} llvm-${LLVM}; pass --sha256 or set OPENORBIS_SHA256" ;;
    esac
fi
SHA256="$(printf '%s' "$SHA256" | tr 'A-F' 'a-f')"
[[ "$SHA256" =~ ^[0-9a-f]{64}$ ]] || die "invalid SHA-256 '$SHA256'"

if [ "${CACHE_DIR#/}" = "$CACHE_DIR" ] && [ "${CACHE_DIR#\~}" = "$CACHE_DIR" ] && [ "${CACHE_DIR#\$HOME}" = "$CACHE_DIR" ]; then
    CACHE_DIR="${PWD}/${CACHE_DIR}"
fi
case "$CACHE_DIR" in
    "~/"*) CACHE_DIR="${HOME}/${CACHE_DIR#\~/}" ;;
    '$HOME/'*) CACHE_DIR="${HOME}/${CACHE_DIR#\$HOME/}" ;;
esac
for cmd in curl tar sha256sum awk od; do
    command -v "$cmd" >/dev/null 2>&1 || die "required command not found: $cmd"
done

IS_ROOT=0
[ "$(id -u)" -eq 0 ] && IS_ROOT=1
SUDO=""
if [ "$IS_ROOT" -eq 0 ] && command -v sudo >/dev/null 2>&1; then
    SUDO="sudo"
fi
as_root() {
    if [ "$IS_ROOT" -eq 1 ]; then
        "$@"
    elif [ -n "$SUDO" ]; then
        "$SUDO" "$@"
    else
        die "root privileges required for '$*' (install sudo or run as root)"
    fi
}

nearest_existing_dir() {
    local d="$1"
    while [ ! -e "$d" ]; do d="$(dirname "$d")"; done
    printf '%s\n' "$d"
}

NEED_ROOT=0
PARENT="$(dirname "$PREFIX")"
EXISTING_PARENT="$(nearest_existing_dir "$PARENT")"
if [ "$IS_ROOT" -eq 0 ] && [ ! -w "$EXISTING_PARENT" ]; then
    NEED_ROOT=1
fi

if [ "$INSTALL_DEPS" = "1" ]; then
    command -v apt-get >/dev/null 2>&1 || die "--install-deps requires apt-get (Ubuntu/Debian)"
    log "Installing host build dependencies (clang, lld, make, ca-certificates) via apt-get"
    as_root env DEBIAN_FRONTEND=noninteractive apt-get update -qq
    as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        clang lld make ca-certificates
fi

check_host_tools() {
    local missing=0 tool
    local cc cxx ld
    cc="$(command -v "clang" 2>/dev/null || command -v "clang-${LLVM}" 2>/dev/null || true)"
    cxx="$(command -v "clang++" 2>/dev/null || command -v "clang++-${LLVM}" 2>/dev/null || true)"
    ld="$(command -v "ld.lld" 2>/dev/null || command -v "ld.lld-${LLVM}" 2>/dev/null || true)"
    for tool in "$cc" "$cxx" "$ld" "$(command -v make 2>/dev/null || true)"; do
        if [ -z "$tool" ]; then missing=1; fi
    done
    if [ "$missing" -eq 1 ]; then
        die "missing host build tools (need clang, clang++, ld.lld, make); re-run with --install-deps or install them manually"
    fi
    log "Host compiler/linker versions:"
    "$cc" --version 2>/dev/null | sed -n '1p' | sed 's/^/  /' || true
    "$cxx" --version 2>/dev/null | sed -n '1p' | sed 's/^/  /' || true
    "$ld" --version 2>/dev/null | sed -n '1p' | sed 's/^/  /' || true
    make --version 2>/dev/null | sed -n '1p' | sed 's/^/  /' || true
}

required_rel_paths=(
    bin/linux/create-fself
    bin/linux/create-gp4
    bin/linux/readoelf
    bin/linux/PkgTool.Core
    include/orbis/libkernel.h
    include/stdio.h
    lib/libc.a
    lib/crt1.o
    lib/libc++.a
    link.x
    samples/hello_world/Makefile
    samples/hello_world/hello_world/main.cpp
    samples/_common/log.h
)

check_prefix_complete() {
    local rel
    [ -f "$PREFIX/INSTALL_INFO" ] || return 1
    grep -qxF "version=$VERSION" "$PREFIX/INSTALL_INFO" || return 1
    grep -qxF "sha256=$SHA256" "$PREFIX/INSTALL_INFO" || return 1
    for rel in "${required_rel_paths[@]}"; do
        [ -e "$PREFIX/$rel" ] || return 1
    done
    for rel in bin/linux/create-fself bin/linux/create-gp4 bin/linux/readoelf bin/linux/PkgTool.Core; do
        [ -x "$PREFIX/$rel" ] || return 1
    done
    return 0
}

emit_github_env() {
    if [ -n "${GITHUB_ENV:-}" ] && [ -w "$GITHUB_ENV" ] && [ -f "$GITHUB_ENV" ]; then
        if ! grep -qxF "OO_PS4_TOOLCHAIN=$PREFIX" "$GITHUB_ENV" 2>/dev/null; then
            {
                printf 'OO_PS4_TOOLCHAIN=%s\n' "$PREFIX"
                printf 'OO_PS4_TOOLCHAIN_VERSION=%s\n' "$VERSION"
                printf 'OPENORBIS_PREFIX=%s\n' "$PREFIX"
            } >> "$GITHUB_ENV"
        fi
    fi
    if [ -n "${GITHUB_PATH:-}" ] && [ -w "$GITHUB_PATH" ] && [ -f "$GITHUB_PATH" ]; then
        if ! grep -qxF "$PREFIX/bin/linux" "$GITHUB_PATH" 2>/dev/null; then
            printf '%s\n' "$PREFIX/bin/linux" >> "$GITHUB_PATH"
        fi
    fi
}

print_summary() {
    log "Installed OpenOrbis toolchain"
    printf '  version:      %s\n' "$VERSION"
    printf '  llvm variant: %s\n' "$LLVM"
    printf '  prefix:       %s\n' "$PREFIX"
    printf '  archive:      %s\n' "$ASSET"
    printf '  archive sha:  %s\n' "$SHA256"
    printf '  source:       %s\n' "$ASSET_URL"
    printf '  env file:     %s/env.sh\n' "$PREFIX"
    if [ -f "$PREFIX/TOOL_SHA256SUMS" ]; then
        log "Installed tool hashes:"
        sed 's/^/  /' "$PREFIX/TOOL_SHA256SUMS"
    fi
    log "Use: source \"$PREFIX/env.sh\""
}

emit_github_env

if [ "$FORCE" != "1" ] && check_prefix_complete; then
    log "Toolchain $VERSION already installed at $PREFIX (use --force to reinstall)"
    print_summary
    [ "$SKIP_TOOL_CHECK" = "1" ] || check_host_tools
    exit 0
fi

# Download to the cache and verify SHA-256 before extracting.
mkdir -p "$CACHE_DIR"
TARBALL="${CACHE_DIR}/${ASSET}"
STAGE="${CACHE_DIR}/.staging.$$"
TMP_DOWNLOAD="${TARBALL}.part.$$"
cleanup() {
    rm -rf -- "$STAGE" 2>/dev/null || true
    rm -f -- "$TMP_DOWNLOAD" 2>/dev/null || true
}
trap cleanup EXIT

sha256_of() {
    sha256sum "$1" | awk '{print $1}'
}

if [ -f "$TARBALL" ] && [ "$(sha256_of "$TARBALL")" = "$SHA256" ]; then
    log "Using verified cached archive: $TARBALL"
else
    log "Downloading $ASSET_URL"
    rm -f -- "$TMP_DOWNLOAD"
    curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 20 -o "$TMP_DOWNLOAD" "$ASSET_URL" \
        || die "failed to download $ASSET_URL"
    ACTUAL_SHA="$(sha256_of "$TMP_DOWNLOAD")"
    if [ "$ACTUAL_SHA" != "$SHA256" ]; then
        die "SHA-256 mismatch for $ASSET: expected $SHA256, got $ACTUAL_SHA"
    fi
    mv -f -- "$TMP_DOWNLOAD" "$TARBALL"
    log "Downloaded and verified $ASSET ($(wc -c < "$TARBALL" | tr -d ' ') bytes)"
fi

rm -rf -- "$STAGE"
mkdir -p "$STAGE"
log "Extracting into staging directory"
tar -xzf "$TARBALL" --strip-components=2 -C "$STAGE" \
    || die "failed to extract $ASSET (expected OpenOrbis/PS4Toolchain/... layout)"

for rel in "${required_rel_paths[@]}"; do
    [ -e "$STAGE/$rel" ] || die "unexpected archive layout: missing $rel after extraction"
done
chmod +x "$STAGE/bin/linux/create-fself" "$STAGE/bin/linux/create-gp4" \
    "$STAGE/bin/linux/readoelf" "$STAGE/bin/linux/PkgTool.Core"

check_elf_magic() {
    local file="$1" magic
    magic="$(od -An -tx1 -N4 "$file" | tr -d ' \n')"
    [ "$magic" = "7f454c46" ] || die "not an ELF binary: $file (magic=$magic)"
}
for tool in create-fself create-gp4 readoelf PkgTool.Core; do
    check_elf_magic "$STAGE/bin/linux/$tool"
done

cat > "$STAGE/env.sh" <<EOF
# Generated by scripts/ps4/install-openorbis.sh. Source this file to use OpenOrbis.
export OO_PS4_TOOLCHAIN="$PREFIX"
export OO_PS4_TOOLCHAIN_VERSION="$VERSION"
export OPENORBIS_PREFIX="$PREFIX"
case ":\$PATH:" in
  *":\$OO_PS4_TOOLCHAIN/bin/linux:"*) ;;
  *) export PATH="\$OO_PS4_TOOLCHAIN/bin/linux:\$PATH" ;;
esac
EOF
chmod 0644 "$STAGE/env.sh"

INSTALLED_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
cat > "$STAGE/INSTALL_INFO" <<EOF
name=openorbis-ps4-toolchain
version=$VERSION
llvm=$LLVM
repo=$REPO
asset=$ASSET
url=$ASSET_URL
sha256=$SHA256
installed_at_utc=$INSTALLED_UTC
installer=scripts/ps4/install-openorbis.sh
EOF

(
    cd "$STAGE"
    sha256sum bin/linux/create-fself bin/linux/create-gp4 bin/linux/readoelf \
        bin/linux/PkgTool.Core link.x > TOOL_SHA256SUMS
)

if [ "$NEED_ROOT" -eq 1 ]; then
    log "Installing to $PREFIX (using sudo for $PARENT)"
    as_root mkdir -p "$PARENT"
    as_root rm -rf -- "$PREFIX"
    as_root mv -- "$STAGE" "$PREFIX"
    as_root chmod -R a+rX "$PREFIX"
else
    log "Installing to $PREFIX"
    mkdir -p "$PARENT"
    rm -rf -- "$PREFIX"
    mv -- "$STAGE" "$PREFIX"
    chmod -R a+rX "$PREFIX"
fi

check_prefix_complete || die "installation verification failed for $PREFIX"
emit_github_env
print_summary
[ "$SKIP_TOOL_CHECK" = "1" ] || check_host_tools
log "Done"
