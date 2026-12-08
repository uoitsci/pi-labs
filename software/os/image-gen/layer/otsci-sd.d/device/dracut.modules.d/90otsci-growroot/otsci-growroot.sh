#!/bin/sh
# Grow the root partition to the end of its disk: the image is smaller than
# the card or drive. As Raspberry Pi OS's initramfs-tools resize_early: only
# partition 2 (the image layout's root), with parted, before it is mounted.
# Nothing to do once it reaches the end; a failure only warns (the root still
# mounts at its old size). The filesystem grows on the first boot
# (rpi-resize.service). Sourced by dracut: return, not exit.
type getarg >/dev/null 2>&1 || . /lib/dracut-lib.sh

root=$(getarg root=)
case "$root" in
    PARTUUID=*) dev=/dev/disk/by-partuuid/${root#PARTUUID=} ;;
    /dev/*) dev=$root ;;
    *) return 0 ;;
esac
dev=$(readlink -f "$dev")
[ -b "$dev" ] || return 0
part=$(lsblk -dno KNAME "$dev")
disk=$(lsblk -dno PKNAME "$dev")
[ -n "$disk" ] && [ "$(cat "/sys/block/$disk/$part/partition")" = 2 ] || return 0

end=$(( $(cat "/sys/block/$disk/size") - 1 ))
[ "$end" -gt 4294967295 ] && end=4294967295   # MBR: 2 TiB
[ $(( $(cat "/sys/block/$disk/$part/start") + $(cat "/sys/block/$disk/$part/size") - 1 )) -lt "$end" ] || return 0

info "otsci-growroot: growing $dev to the end of /dev/$disk"
if parted -s -m "/dev/$disk" unit s resizepart 2 "$end"; then
    partx -u "/dev/$disk" || :
else
    warn "otsci-growroot: could not grow $dev"
fi
