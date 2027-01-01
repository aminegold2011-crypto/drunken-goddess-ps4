#!/usr/bin/env bash
# Fetch or verify the pinned Cisco OpenH264 v2.6.0 source tree used by CI to
# build the PS4/Orbis software decoder subset (p25,
# scripts/ps4/ci/build_openh264.py --variant orbis).
#
# Defaults match .github/workflows/build-ps4.yml:
#   OpenH264 v2.6.0 (commit 652bdb7719f30b52b08e506645a7322ff1b2cc6f)
#   archive sha256 7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85
#   install root /opt/pacbrew/ps4/openh264-2.6.0
#
# Environment overrides:
#   OPENH264_VERSION  release tag (default v2.6.0)
#   OPENH264_COMMIT   pinned commit (default 652bdb77...)
#   OPENH264_SHA256   expected SHA-256 of the archive
#   OPENH264_URL      archive URL
#   OPENH264_TARBALL  optional local archive (skips network; still verified)
#   OPENH264_SRC      install directory (default /opt/pacbrew/ps4/openh264-2.6.0)
#
# The script is idempotent: a tree with a matching marker and codec_api.h is
# reused; otherwise a checksum-verified archive is extracted into a sibling
# staging directory and moved into place.
set -euo pipefail

OPENH264_VERSION="${OPENH264_VERSION:-v2.6.0}"
OPENH264_COMMIT="${OPENH264_COMMIT:-652bdb7719f30b52b08e506645a7322ff1b2cc6f}"
OPENH264_SHA256="${OPENH264_SHA256:-7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85}"
OPENH264_SRC="${OPENH264_SRC:-/opt/pacbrew/ps4/openh264-2.6.0}"
OPENH264_URL="${OPENH264_URL:-https://github.com/cisco/openh264/archive/${OPENH264_COMMIT}.tar.gz}"
OPENH264_TARBALL="${OPENH264_TARBALL:-}"
MARKER_NAME=".dgps4-openh264-ci"

log() { printf '[openh264-ci] %s\n' "$*"; }
die() {
    printf '[openh264-ci] ERROR: %s\n' "$*" >&2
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
    printf 'openh264_version=%s\nopenh264_commit=%s\nopenh264_sha256=%s\nopenh264_source=%s\n' \
        "$OPENH264_VERSION" "$OPENH264_COMMIT" "$OPENH264_SHA256" "$OPENH264_URL"
}

validate_tree() {
    local root
    root="$1"
    [[ -f "$root/codec/api/wels/codec_api.h" ]] || return 1
    [[ -f "$root/codec/decoder/core/src/decoder.cpp" ]] || return 1
    return 0
}

OPENH264_SRC="${OPENH264_SRC%/}"
[[ -n "$OPENH264_SRC" && "$OPENH264_SRC" != "/" ]] \
    || die "OPENH264_SRC must be a non-root directory (got '$OPENH264_SRC')"
[[ "$OPENH264_SHA256" =~ ^[0-9a-f]{64}$ ]] \
    || die "OPENH264_SHA256 must be 64 lowercase hex characters"

if [[ -f "$OPENH264_SRC/$MARKER_NAME" ]] \
    && [[ "$(cat "$OPENH264_SRC/$MARKER_NAME")" == "$(marker_text)" ]] \
    && validate_tree "$OPENH264_SRC"; then
    log "reusing verified OpenH264 $OPENH264_VERSION at $OPENH264_SRC (sha256 $OPENH264_SHA256)"
    exit 0
fi

parent_dir="$(dirname "$OPENH264_SRC")"
mkdir -p "$parent_dir" 2>/dev/null \
    || die "cannot create $parent_dir (choose a writable OPENH264_SRC or create it first)"
staging_dir="$(mktemp -d "$parent_dir/.openh264-stage.XXXXXX")"
cleanup() { rm -rf "$staging_dir"; }
trap cleanup EXIT

archive="$staging_dir/openh264.tar.gz"
if [[ -n "$OPENH264_TARBALL" ]]; then
    [[ -f "$OPENH264_TARBALL" ]] || die "OPENH264_TARBALL does not exist: $OPENH264_TARBALL"
    log "using local tarball $OPENH264_TARBALL"
    cp "$OPENH264_TARBALL" "$archive"
else
    command -v curl >/dev/null 2>&1 \
        || die "curl is required to download OpenH264 (install curl or set OPENH264_TARBALL)"
    log "downloading $OPENH264_URL"
    curl -fsSL --retry 3 --retry-delay 2 -o "$archive" "$OPENH264_URL" \
        || die "failed to download $OPENH264_URL"
fi

actual_sha="$(sha256_of "$archive")"
if [[ "$actual_sha" != "$OPENH264_SHA256" ]]; then
    die "OpenH264 archive SHA-256 mismatch: expected $OPENH264_SHA256, got $actual_sha"
fi
log "archive sha256 verified: $actual_sha"

stage_root="$staging_dir/extract"
mkdir -p "$stage_root"
tar -xzf "$archive" -C "$stage_root" --strip-components=1 \
    || die "failed to extract OpenH264 archive"
validate_tree "$stage_root" \
    || die "extracted OpenH264 tree is missing expected decoder sources"
printf '%s' "$(marker_text)" > "$stage_root/$MARKER_NAME"

rm -rf "$OPENH264_SRC"
mv "$stage_root" "$OPENH264_SRC"
log "installed OpenH264 $OPENH264_VERSION at $OPENH264_SRC"
