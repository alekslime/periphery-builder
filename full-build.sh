#!/usr/bin/env bash
# Builds the Periphery ISO from the base made by rootfs/build-rootfs.sh.
#
# The base is never changed: everything happens in a layer on top of it. Each
# run works in a new folder, build/run-<date>, and nothing is ever deleted, so
# remove old runs yourself when you need the space.
#
#   sudo ./full-build.sh             quick build, larger ISO
#   sudo ./full-build.sh --release   slow build, smaller ISO
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD="${BUILD:-$HERE/build}"
BASE="${BASE:-$BUILD/rootfs}"
RUN="$BUILD/run-$(date +%Y%m%d-%H%M%S)"
export ROOTFS="$RUN/root" ISO_STAGING="$RUN/iso" OUTPUT_ISO="$RUN/periphery-os.iso"
COMP=(-comp zstd -Xcompression-level 3)
if [ "${1:-}" = "--release" ]; then COMP=(-comp xz -b 1M); fi
[ "$(id -u)" = 0 ] || { echo "Run this with sudo." >&2; exit 1; }
[ -d "$BASE/usr" ] || { echo "No base system at $BASE. Run rootfs/build-rootfs.sh first." >&2; exit 1; }

unmount_all() {
    for m in dev/pts dev sys proc; do
        if mountpoint -q "$ROOTFS/$m"; then umount "$ROOTFS/$m"; fi
    done
}
trap 'unmount_all; if mountpoint -q "$ROOTFS"; then umount "$ROOTFS"; fi' EXIT
mkdir -p "$RUN"/{root,changes,work} "$ISO_STAGING/casper"
mount -t overlay periphery -o "lowerdir=$BASE,upperdir=$RUN/changes,workdir=$RUN/work" "$ROOTFS"
inside() { chroot "$ROOTFS" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LC_ALL=C.UTF-8 "$@"; }

echo "==> Overlay"
"$HERE/apply-overlay.sh"
inside glib-compile-schemas /usr/share/glib-2.0/schemas
inside gtk-update-icon-cache -qf /usr/share/icons/hicolor
inside update-desktop-database -q
bash "$ROOTFS/usr/bin/periphery-focus" --root "$ROOTFS" on --quiet

echo "==> Boot splash and menu fonts"
mount -t proc proc "$ROOTFS/proc"
mount -t sysfs sys "$ROOTFS/sys"
mount --bind /dev "$ROOTFS/dev"
mount --bind /dev/pts "$ROOTFS/dev/pts"
for size in 16 18; do
    inside grub-mkfont -s "$size" -n Adwaita -o "/usr/share/grub/themes/periphery/adwaita-$size.pf2" \
        /usr/share/fonts/truetype/adwaita/AdwaitaSans-Regular.ttf
done
T=/usr/share/plymouth/themes
inside update-alternatives --install $T/default.plymouth default.plymouth $T/periphery/periphery.plymouth 200
inside update-alternatives --set default.plymouth $T/periphery/periphery.plymouth
inside update-initramfs -u -k all
unmount_all

echo "==> System image"
cp "$ROOTFS"/boot/vmlinuz-* "$ISO_STAGING/casper/vmlinuz"
cp "$ROOTFS"/boot/initrd.img-* "$ISO_STAGING/casper/initrd"
mksquashfs "$ROOTFS" "$ISO_STAGING/casper/filesystem.squashfs" "${COMP[@]}" -noappend -no-progress -quiet -wildcards \
    -e 'tmp/*' 'run/*' 'proc/*' 'sys/*' 'dev/*' 'var/cache/apt/archives/*.deb'
du -sx --block-size=1 "$ROOTFS" | cut -f1 > "$ISO_STAGING/casper/filesystem.size"

"$HERE/build.sh"
