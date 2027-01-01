#!/usr/bin/env bash
# Packs a new staging folder (holding only casper/{vmlinuz,initrd,filesystem.squashfs})
# into an ISO that starts from a DVD or a USB stick, on BIOS and on UEFI with Secure Boot.
# Usage: sudo ROOTFS=... ISO_STAGING=... OUTPUT_ISO=... ./build.sh
set -euo pipefail
ROOTFS="${ROOTFS:?}" ISO_STAGING="${ISO_STAGING:?}" OUTPUT_ISO="${OUTPUT_ISO:?}"
VOLID="${VOLID:-PERIPHERYOS}"
GRUB="$ROOTFS/usr/lib/grub"
WORK="$ISO_STAGING.work"
for f in vmlinuz initrd filesystem.squashfs; do
    [ -s "$ISO_STAGING/casper/$f" ] || { echo "ERROR: missing $ISO_STAGING/casper/$f" >&2; exit 1; }
done
# This script deletes nothing, so it refuses a folder that was used before.
if [ -e "$ISO_STAGING/boot" ] || [ -e "$WORK" ]; then
    echo "ERROR: $ISO_STAGING was already used. Start with a new folder." >&2
    exit 1
fi

echo "==> Start menu"
mkdir -p "$WORK" "$ISO_STAGING"/{boot/grub/themes,EFI/boot,.disk}
cp -r "$GRUB/x86_64-efi" "$GRUB/i386-pc" "$ISO_STAGING/boot/grub/"
cp "$ROOTFS/usr/share/grub/unicode.pf2" "$ISO_STAGING/boot/grub/"
cp -r "$ROOTFS/usr/share/grub/themes/periphery" "$ISO_STAGING/boot/grub/themes/"
echo "Periphery OS - $(date +%Y%m%d)" > "$ISO_STAGING/.disk/info"
cat > "$ISO_STAGING/boot/grub/grub.cfg" <<'CFG'
set default=0
set timeout=8
set theme_dir=/boot/grub/themes/periphery
loadfont $theme_dir/adwaita-16.pf2
loadfont $theme_dir/adwaita-18.pf2
loadfont /boot/grub/unicode.pf2
# The text console needs a narrow font, or graphics mode refuses to start.
set gfxterm_font="Unifont Regular 16"
set gfxmode=auto
insmod all_video
insmod gfxterm
insmod png
terminal_output gfxterm
set theme=$theme_dir/theme.txt
export theme

menuentry "Try or Install Periphery" {
    set gfxpayload=keep
    linux /casper/vmlinuz boot=casper quiet splash ---
    initrd /casper/initrd
}
menuentry "Try or Install Periphery (safe graphics)" {
    set gfxpayload=keep
    linux /casper/vmlinuz boot=casper nomodeset quiet splash ---
    initrd /casper/initrd
}
CFG

echo "==> Boot images"
# Ubuntu's signed shim and GRUB, so Secure Boot can stay on.
cp -L "$ROOTFS/usr/lib/shim/shimx64.efi.signed.latest" "$ISO_STAGING/EFI/boot/bootx64.efi"
cp "$ROOTFS/usr/lib/shim/mmx64.efi" "$ISO_STAGING/EFI/boot/mmx64.efi"
cp "$GRUB/x86_64-efi-signed/gcdx64.efi.signed" "$ISO_STAGING/EFI/boot/grubx64.efi"
mformat -C -i "$WORK/efi.img" -T 20480 -h 2 -s 32 -v EFI ::
mcopy -s -i "$WORK/efi.img" "$ISO_STAGING/EFI" ::
grub-mkimage -d "$GRUB/i386-pc" -O i386-pc -p /boot/grub -o "$WORK/core.img" \
    biosdisk iso9660 part_msdos part_gpt normal search
cat "$GRUB/i386-pc/cdboot.img" "$WORK/core.img" > "$ISO_STAGING/boot/grub/i386-pc/eltorito.img"

(cd "$ISO_STAGING" && find . -type f ! -name md5sum.txt ! -name eltorito.img -print0 \
    | xargs -0 -n50 md5sum > "$WORK/md5sum.txt" && cp "$WORK/md5sum.txt" md5sum.txt)

echo "==> ISO"
xorriso -as mkisofs -quiet -r -V "$VOLID" -J -joliet-long -iso-level 3 -o "$OUTPUT_ISO" \
    --grub2-mbr "$GRUB/i386-pc/boot_hybrid.img" --protective-msdos-label -partition_offset 16 --mbr-force-bootable \
    -append_partition 2 0xef "$WORK/efi.img" -appended_part_as_gpt \
    -c /boot/boot.cat -b /boot/grub/i386-pc/eltorito.img \
    -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
    -eltorito-alt-boot -e '--interval:appended_partition_2:::' -no-emul-boot "$ISO_STAGING"
ls -lh "$OUTPUT_ISO"
