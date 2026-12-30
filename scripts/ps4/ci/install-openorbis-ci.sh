#!/usr/bin/env bash
# Install or verify the pinned OpenOrbis PS4 toolchain used by CI.
#
# Defaults match .github/workflows/build-ps4.yml:
#   OpenOrbis/OpenOrbis-PS4-Toolchain v0.5.4, asset toolchain-llvm-18.tar.gz
#   SHA-256 3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526
#   install root /opt/pacbrew/ps4/openorbis (same default as ps4-kit's OPENORBIS)
#
# Environment overrides:
#   OPENORBIS_ROOT     install directory (default /opt/pacbrew/ps4/openorbis)
#   OPENORBIS_VERSION  release tag (default v0.5.4)
#   OPENORBIS_SHA256   expected SHA-256 of the tarball
#   OPENORBIS_URL      tarball URL
#   OPENORBIS_TARBALL  optional local tarball (skips network; still checksum-verified)
#
# GitHub Actions outputs (when GITHUB_OUTPUT is set):
#   reused=true|false, root=<install dir>
#
# The script is idempotent: a tree with a matching marker and all expected files
# is reused; otherwise a fresh tree is checksum-verified, extracted into a
# sibling staging directory and moved into place.
set -euo pipefail

OPENORBIS_VERSION="${OPENORBIS_VERSION:-v0.5.4}"
OPENORBIS_SHA256="${OPENORBIS_SHA256:-3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526}"
OPENORBIS_ROOT="${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}"
OPENORBIS_URL="${OPENORBIS_URL:-https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/releases/download/${OPENORBIS_VERSION}/toolchain-llvm-18.tar.gz}"
OPENORBIS_TARBALL="${OPENORBIS_TARBALL:-}"
MARKER_NAME=".dgps4-openorbis-ci"

log() { printf '[openorbis-ci] %s\n' "$*"; }
die() {
    printf '[openorbis-ci] ERROR: %s\n' "$*" >&2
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
    printf 'openorbis_version=%s\nopenorbis_sha256=%s\nopenorbis_source=%s\n' \
        "$OPENORBIS_VERSION" "$OPENORBIS_SHA256" "$OPENORBIS_URL"
}

validate_toolchain_tree() {
    local root
    root="$1"
    local rel
    for rel in \
        "link.x" \
        "bin/linux/create-fself" \
        "bin/linux/create-gp4" \
        "bin/linux/readoelf" \
        "include/orbis/libkernel.h" \
        "lib/crt1.o" \
        "lib/libc.a" \
        "lib/libc++.a" \
        "lib/libkernel.so" \
        "lib/libSceVideoOut.so" \
        "samples/_common/log.h" \
        "samples/_common/graphics.cpp" \
        "samples/hello_world/Makefile" \
        "samples/graphics/Makefile"; do
        [[ -s "$root/$rel" ]] || return 1
    done
    return 0
}

write_outputs() {
    local reused
    reused="$1"
    if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
        {
            printf 'reused=%s\n' "$reused"
            printf 'root=%s\n' "$OPENORBIS_ROOT"
        } >> "$GITHUB_OUTPUT"
    fi
}

OPENORBIS_ROOT="${OPENORBIS_ROOT%/}"
[[ -n "$OPENORBIS_ROOT" && "$OPENORBIS_ROOT" != "/" ]] \
    || die "OPENORBIS_ROOT must be a non-root directory (got '$OPENORBIS_ROOT')"
[[ "$OPENORBIS_SHA256" =~ ^[0-9a-f]{64}$ ]] \
    || die "OPENORBIS_SHA256 must be 64 lowercase hex characters"

if [[ -f "$OPENORBIS_ROOT/$MARKER_NAME" ]] \
    && [[ "$(cat "$OPENORBIS_ROOT/$MARKER_NAME")" == "$(marker_text)" ]] \
    && validate_toolchain_tree "$OPENORBIS_ROOT"; then
    log "reusing verified OpenOrbis $OPENORBIS_VERSION at $OPENORBIS_ROOT (sha256 $OPENORBIS_SHA256)"
    write_outputs "true"
    exit 0
fi

parent_dir="$(dirname "$OPENORBIS_ROOT")"
mkdir -p "$parent_dir" 2>/dev/null \
    || die "cannot create $parent_dir (in CI chown $parent_dir to the runner user, or choose a writable OPENORBIS_ROOT)"

staging_dir="$(mktemp -d "$parent_dir/.openorbis-stage.XXXXXX")"
cleanup() { rm -rf "$staging_dir"; }
trap cleanup EXIT

archive="$staging_dir/toolchain.tar.gz"
if [[ -n "$OPENORBIS_TARBALL" ]]; then
    [[ -f "$OPENORBIS_TARBALL" ]] \
        || die "OPENORBIS_TARBALL does not exist: $OPENORBIS_TARBALL"
    log "using local tarball $OPENORBIS_TARBALL"
    cp "$OPENORBIS_TARBALL" "$archive"
else
    command -v curl >/dev/null 2>&1 \
        || die "curl is required to download the toolchain (install curl or set OPENORBIS_TARBALL)"
    log "downloading $OPENORBIS_URL"
    if ! curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 20 --max-time 300 \
        -o "$archive" "$OPENORBIS_URL"; then
        die "download failed for $OPENORBIS_URL. Setup steps: allow outbound access to github.com, verify the release tag/asset name, or pre-seed $OPENORBIS_ROOT with a verified toolchain and re-run."
    fi
fi

actual_sha256="$(sha256_of "$archive")"
if [[ "$actual_sha256" != "$OPENORBIS_SHA256" ]]; then
    die "SHA-256 mismatch for OpenOrbis $OPENORBIS_VERSION: expected $OPENORBIS_SHA256, got $actual_sha256. Refusing to install an unverified toolchain. If upstream republished the asset intentionally, update OPENORBIS_VERSION/OPENORBIS_SHA256 in .github/workflows/build-ps4.yml and this script together and bump OPENORBIS_CACHE_KEY."
fi
log "verified SHA-256 $actual_sha256"

mkdir -p "$staging_dir/extract"
tar -xzf "$archive" -C "$staging_dir/extract" \
    || die "failed to extract $archive (expected the gzip tarball from OpenOrbis $OPENORBIS_VERSION)"

extracted_root="$staging_dir/extract/OpenOrbis/PS4Toolchain"
[[ -d "$extracted_root" ]] \
    || die "unexpected archive layout: missing OpenOrbis/PS4Toolchain inside $OPENORBIS_URL (update the layout expectation for the new release)"
validate_toolchain_tree "$extracted_root" \
    || die "extracted OpenOrbis toolchain is incomplete: expected files are missing under $extracted_root"

chmod +x \
    "$extracted_root/bin/linux/create-fself" \
    "$extracted_root/bin/linux/create-gp4" \
    "$extracted_root/bin/linux/readoelf" \
    "$extracted_root/bin/linux/PkgTool.Core"
marker_text > "$extracted_root/$MARKER_NAME"

rm -rf "$OPENORBIS_ROOT"
mv "$extracted_root" "$OPENORBIS_ROOT"
rm -rf "$staging_dir"
trap - EXIT

validate_toolchain_tree "$OPENORBIS_ROOT" \
    || die "post-install verification failed for $OPENORBIS_ROOT"
log "installed OpenOrbis $OPENORBIS_VERSION to $OPENORBIS_ROOT"
write_outputs "false"
