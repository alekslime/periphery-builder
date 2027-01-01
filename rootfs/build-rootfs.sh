#!/usr/bin/env bash
#
# Periphery OS: builds the base system (rootfs) from nothing.
#
# Usage: sudo ./rootfs/build-rootfs.sh [DIR]      (default: ./build/rootfs)
#
# Needs an Ubuntu 26.04 host with: mmdebstrap curl python3
# Next step: ./full-build.sh, which adds overlay/ and makes the ISO.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOTFS="$(realpath -m "${1:-$HERE/../build/rootfs}")"
SUITE=resolute
MIRROR="${MIRROR:-http://archive.ubuntu.com/ubuntu}"

[ "$(id -u)" -eq 0 ] || { echo "ERROR: run with sudo." >&2; exit 1; }
if [ -e "$ROOTFS" ]; then
    echo "ERROR: $ROOTFS already exists. Move or delete it first." >&2
    exit 1
fi
mkdir -p "$(dirname "$ROOTFS")"

in_root() { chroot "$ROOTFS" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LANG=C.UTF-8 DEBIAN_FRONTEND=noninteractive "$@"; }
unmount_all() {
    for m in run dev/pts dev sys proc; do
        if mountpoint -q "$ROOTFS/$m"; then umount -l "$ROOTFS/$m"; fi
    done
}
trap unmount_all EXIT

echo "==> Base system ($SUITE)"
mmdebstrap --variant=important --components=main,restricted,universe,multiverse \
    --include=ca-certificates,systemd-resolved "$SUITE" "$ROOTFS" \
    "deb $MIRROR $SUITE main restricted universe multiverse" \
    "deb $MIRROR $SUITE-updates main restricted universe multiverse" \
    "deb http://security.ubuntu.com/ubuntu $SUITE-security main restricted universe multiverse"

mount -t proc proc "$ROOTFS/proc"
mount -t sysfs sys "$ROOTFS/sys"
mount --bind /dev "$ROOTFS/dev"
mount --bind /dev/pts "$ROOTFS/dev/pts"
mount -t tmpfs tmpfs "$ROOTFS/run"
rm -f "$ROOTFS/etc/resolv.conf"
cp -L /etc/resolv.conf "$ROOTFS/etc/resolv.conf"
# No services may start while packages install.
printf '#!/bin/sh\nexit 101\n' >"$ROOTFS/usr/sbin/policy-rc.d"
chmod 755 "$ROOTFS/usr/sbin/policy-rc.d"

echo "==> Package sources"
rm -f "$ROOTFS/etc/apt/sources.list" "$ROOTFS"/etc/apt/sources.list.d/*.list
cat >"$ROOTFS/etc/apt/sources.list.d/ubuntu.sources" <<SRC
Types: deb
URIs: http://archive.ubuntu.com/ubuntu/
Suites: $SUITE $SUITE-updates $SUITE-backports
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: http://security.ubuntu.com/ubuntu/
Suites: $SUITE-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
SRC
install -d "$ROOTFS/etc/apt/keyrings"
curl -fsSL --retry 3 https://packages.mozilla.org/apt/repo-signing-key.gpg -o "$ROOTFS/etc/apt/keyrings/packages.mozilla.org.asc"
# Fingerprint published at support.mozilla.org/kb/install-firefox-linux
fpr="$(GNUPGHOME="$(mktemp -d)" gpg --show-keys --with-colons "$ROOTFS/etc/apt/keyrings/packages.mozilla.org.asc" 2>/dev/null | awk -F: '/^fpr/{print $10; exit}')"
if [ "$fpr" != 35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3 ]; then
    echo "ERROR: unexpected Mozilla signing key: $fpr" >&2
    exit 1
fi
cat >"$ROOTFS/etc/apt/sources.list.d/mozilla.sources" <<'SRC'
Types: deb
URIs: https://packages.mozilla.org/apt
Suites: mozilla
Components: main
Signed-By: /etc/apt/keyrings/packages.mozilla.org.asc
SRC
cat >"$ROOTFS/etc/apt/preferences.d/mozilla" <<'PIN'
Package: *
Pin: origin packages.mozilla.org
Pin-Priority: 1000
PIN

echo "==> Packages (this is the long part)"
mapfile -t packages < <(sed 's/#.*//; s/[[:space:]]//g; /^$/d' "$HERE/packages.txt")
in_root apt-get update -q
in_root apt-get install -y -q firefox "${packages[@]}"

echo "==> GNOME extensions"
"$HERE/get-extensions.sh" "$ROOTFS"

echo "==> Cleaning up"
in_root apt-get clean
rm -f "$ROOTFS/usr/sbin/policy-rc.d" "$ROOTFS"/etc/ssh/ssh_host_* "$ROOTFS/etc/hostname"
rm -rf "$ROOTFS"/var/lib/apt/lists/* "$ROOTFS"/tmp/* "$ROOTFS"/var/tmp/*
: >"$ROOTFS/etc/machine-id"
rm -f "$ROOTFS/var/lib/dbus/machine-id"
echo periphery >"$ROOTFS/etc/hostname"
printf '127.0.0.1\tlocalhost\n127.0.1.1\tperiphery\n::1\t\tlocalhost ip6-localhost ip6-loopback\n' >"$ROOTFS/etc/hosts"
ln -sf ../run/systemd/resolve/stub-resolv.conf "$ROOTFS/etc/resolv.conf"
# NetworkManager manages every connection, as on a normal Ubuntu desktop.
mkdir -p "$ROOTFS/etc/netplan"
printf 'network:\n  version: 2\n  renderer: NetworkManager\n' >"$ROOTFS/etc/netplan/01-network-manager-all.yaml"
chmod 600 "$ROOTFS/etc/netplan/01-network-manager-all.yaml"

echo "==> Done: $ROOTFS ($(du -sh "$ROOTFS" | cut -f1))"
