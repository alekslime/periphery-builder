#!/usr/bin/env bash
# Copies overlay/ into a root filesystem, owned by root, keeping each file's mode.
# Usage: sudo ROOTFS=/path/to/rootfs ./apply-overlay.sh
set -euo pipefail
OVERLAY="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/overlay"
ROOTFS="${ROOTFS:?Set ROOTFS to the root filesystem to change}"
[ -e "$ROOTFS/etc/debian_version" ] || { echo "ERROR: $ROOTFS is not a root filesystem" >&2; exit 1; }
rsync -rlpt --chown=root:root --chmod=Dgo-w,Fgo-w --exclude=__pycache__ --omit-dir-times "$OVERLAY/" "$ROOTFS/"
echo "==> Applied $(find "$OVERLAY" -type f | wc -l) files"
