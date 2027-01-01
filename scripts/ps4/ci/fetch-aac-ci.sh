#!/usr/bin/env bash
# Fetch or verify the pinned FDK-AAC v2.0.3 source tree used by CI to build
# the PS4/Orbis AAC-LC decoder subset (fix05, scripts/ps4/ci/build_aac.py
# --variant orbis).
#
# Pinned upstream:
#   FDK-AAC v2.0.3 (mstorsjo/fdk-aac, tag v2.0.3)
#   archive sha256 e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78
#   install root /opt/pacbrew/ps4/fdk-aac-2.0.3
#
# Environment overrides:
#   AAC_VERSION       release tag (default v2.0.3)
#   AAC_SHA256        expected SHA-256 of the archive
#   AAC_URL           archive URL
#   AAC_TARBALL       optional local archive (skips network; still verified)
#   AAC_SRC           install directory (default /opt/pacbrew/ps4/fdk-aac-2.0.3)
#
# The script is idempotent: a tree with a matching marker and decoder sources
# is reused; otherwise a checksum-verified archive is extracted into a sibling
# staging directory and moved into place.
set -euo pipefail

AAC_VERSION="${AAC_VERSION:-v2.0.3}"
AAC_SHA256="${AAC_SHA256:-e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78}"
AAC_SRC="${AAC_SRC:-/opt/pacbrew/ps4/fdk-aac-2.0.3}"
AAC_URL="${AAC_URL:-https://github.com/mstorsjo/fdk-aac/archive/refs/tags/${AAC_VERSION}.tar.gz}"
AAC_TARBALL="${AAC_TARBALL:-}"
MARKER_NAME=".dgps4-fdk-aac-ci"

log() { printf '[aac-ci] %s\n' "$*"; }
die() {
    printf '[aac-ci] ERROR: %s\n' "$*" >&2
    exit 1
}

sha256_of() {
    local file
    file="$1"
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$file" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$file" | awk '{print $1}'
    else
        die "neither sha256sum nor shasum is available"
    fi
}

marker_text() {
    printf 'fdk_aac_version=%s\nfdk_aac_sha256=%s\nfdk_aac_source=%s\n' \
        "$AAC_VERSION" "$AAC_SHA256" "$AAC_URL"
}

validate_tree() {
    local root
    root="$1"
    [[ -f "$root/libAACdec/include/aacdecoder_lib.h" ]] || return 1
    [[ -f "$root/libAACdec/src/aacdecoder.cpp" ]] || return 1
    [[ -f "$root/CMakeLists.txt" ]] || return 1
    return 0
}

AAC_SRC="${AAC_SRC%/}"
[[ -n "$AAC_SRC" && "$AAC_SRC" != "/" ]] \
    || die "AAC_SRC must be a non-root directory (got '$AAC_SRC')"
[[ "$AAC_SHA256" =~ ^[0-9a-f]{64}$ ]] \
    || die "AAC_SHA256 must be 64 lowercase hex characters"

if [[ -f "$AAC_SRC/$MARKER_NAME" ]] \
    && [[ "$(cat "$AAC_SRC/$MARKER_NAME")" == "$(marker_text)" ]] \
    && validate_tree "$AAC_SRC"; then
    log "reusing verified FDK-AAC $AAC_VERSION at $AAC_SRC (sha256 $AAC_SHA256)"
    exit 0
fi

parent_dir="$(dirname "$AAC_SRC")"
mkdir -p "$parent_dir" 2>/dev/null \
    || die "cannot create $parent_dir (choose a writable AAC_SRC or create it first)"
staging_dir="$(mktemp -d "$parent_dir/.fdk-aac-stage.XXXXXX")"
cleanup() { rm -rf "$staging_dir"; }
trap cleanup EXIT

archive="$staging_dir/fdk-aac.tar.gz"
if [[ -n "$AAC_TARBALL" ]]; then
    [[ -f "$AAC_TARBALL" ]] || die "AAC_TARBALL does not exist: $AAC_TARBALL"
    log "using local tarball $AAC_TARBALL"
    cp "$AAC_TARBALL" "$archive"
else
    command -v curl >/dev/null 2>&1 \
        || die "curl is required to download FDK-AAC (install curl or set AAC_TARBALL)"
    log "downloading $AAC_URL"
    curl -fsSL --retry 3 --retry-delay 2 -o "$archive" "$AAC_URL" \
        || die "failed to download $AAC_URL"
fi

actual_sha="$(sha256_of "$archive")"
if [[ "$actual_sha" != "$AAC_SHA256" ]]; then
    die "FDK-AAC archive SHA-256 mismatch: expected $AAC_SHA256, got $actual_sha"
fi
log "archive sha256 verified: $actual_sha"

stage_root="$staging_dir/extract"
mkdir -p "$stage_root"
# MSYS/Git-Bash tar (GNU tar) treats "C:/..." as a remote host; convert to a
# POSIX path when cygpath is available (no-op on Linux/macOS CI).
to_tar_path() {
    if command -v cygpath >/dev/null 2>&1; then
        cygpath -u "$1"
    else
        printf '%s\n' "$1"
    fi
}
tar -xzf "$(to_tar_path "$archive")" -C "$(to_tar_path "$stage_root")" --strip-components=1 \
    || die "failed to extract FDK-AAC archive"
validate_tree "$stage_root" \
    || die "extracted FDK-AAC tree is missing expected decoder sources"
printf '%s' "$(marker_text)" > "$stage_root/$MARKER_NAME"

rm -rf "$AAC_SRC"
mv "$stage_root" "$AAC_SRC"
log "installed FDK-AAC $AAC_VERSION at $AAC_SRC"
