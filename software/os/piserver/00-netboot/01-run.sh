#!/bin/bash -e
# piserver (on the build host): turn the otsci image into a netboot client with
# an NFS root, a read-only root (overlayroot) and LDAP users with SSHFS homes.
# Shipped config files are in files/; edits to stock files are below; things
# that must run inside the image are in 02-run-chroot.sh.
. "${OS_DIR}/lib/conf.sh"

NFS_SERVER="${PISERVER_NFS_SERVER:?set in config-otsci-netboot}"
NFS_PATH="${PISERVER_NFS_PATH:?set in config-otsci-netboot}"

# files/: NFSv4 initramfs hook, overlayroot config, Chromium cache flags, zram swap,
# cloud-init off (nothing for it to do; its state would be lost each boot),
# pam_mount (SSHFS homes), per-boot SSH host key unit
install_tree files

# --- Campus network -----------------------------------------------------------
# piserver hosts the SSHFS home directories and LDAP
echo "172.16.192.138            piserver" | append_once /etc/hosts piserver

# --- NFS root boot ------------------------------------------------------------
# The kernel parameter must be rw for an NFS root; overlayroot makes it read-only.
replace_line /boot/firmware/cmdline.txt 'root=ROOTDEV' \
    "root=/dev/nfs nfsroot=${NFS_SERVER}:${NFS_PATH},vers=4.2 rw ip=dhcp logo.nologo"
replace_line /boot/firmware/cmdline.txt ' rootfstype=ext4' ''
replace_line /boot/firmware/cmdline.txt ' fsck.repair=yes' ''
# No local boot/root devices
delete_lines /etc/fstab '^(BOOTDEV|ROOTDEV)[[:space:]]'
# Wired-only clients; don't poll for an SD card
printf 'dtoverlay=disable-wifi\ndtoverlay=disable-bt\ndtparam=sd_poll_once\n' \
    | append_once /boot/firmware/config.txt piserver
# Include the overlayroot and NFS hooks in every kernel's initramfs
ini_set /etc/initramfs-tools/update-initramfs.conf '' update_initramfs all

# --- Login: LDAP users --------------------------------------------------------
# LightDM reads lightdm.conf after its .conf.d drop-ins, and the stock file sets
# greeter-hide-users explicitly, so these must be edited in place.
ini_add /etc/lightdm/lightdm.conf LightDM user-authority-in-system-dir true  # X authority not in the SSHFS home
ini_set /etc/lightdm/lightdm.conf 'Seat:*' greeter-hide-users true          # LDAP users can't be listed

# Hardware access (GPIO, I2C, SPI, ...) for anyone logged in at the console
insert_after /etc/pam.d/lightdm '^@include common-auth' 'auth       optional   pam_group.so'
append_once /etc/security/group.conf piserver-hardware-groups <<'EOF'
lightdm;*;*;Al0000-2400;dialout, audio, video, spi, i2c, gpio, plugdev, input
EOF
