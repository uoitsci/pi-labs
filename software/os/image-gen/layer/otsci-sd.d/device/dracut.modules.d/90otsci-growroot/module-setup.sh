#!/bin/bash
# otsci-growroot: grow the root partition to the end of its disk (otsci-sd)
check() { require_binaries parted lsblk partx || return 1; return 255; }
depends() { return 0; }
install() {
    inst_multiple parted lsblk partx
    inst_hook pre-mount 50 "$moddir/otsci-growroot.sh"
}
