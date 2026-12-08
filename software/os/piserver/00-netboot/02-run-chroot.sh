#!/bin/bash -e
# piserver (in the image): services, identity and users for a shared read-only
# NFS root, then the single initramfs rebuild (after the hooks from files/).

# Campus DNS (written in the chroot so it can never follow a symlink on the host)
printf 'nameserver 205.211.180.196\nnameserver 205.211.181.196\n' > /etc/resolv.conf

# --- Read-only root -------------------------------------------------------------
ln -sf /proc/self/mounts /etc/mtab
systemctl disable systemd-random-seed.service rpi-resize.service
# tmpfiles entries that conflict with a read-only root
rm -f /usr/lib/tmpfiles.d/dbus.conf /usr/lib/tmpfiles.d/debian.conf
sed -i 's@^L /var/lock @#L /var/lock @' /usr/lib/tmpfiles.d/legacy.conf
# No log rotation on a RAM overlay. Swap: zram only (files/etc/rpi/swap.conf.d),
# never a swap file, which would live in RAM too.
apt-get purge -y -q logrotate

# --- Per-client identity ------------------------------------------------------
# The build leaves a fixed machine-id that every client would share (DHCP client
# IDs, journald, D-Bus). Empty makes systemd generate one in RAM at each boot
# without treating it as a first boot.
: > /etc/machine-id
ln -sf /etc/machine-id /var/lib/dbus/machine-id
# SSH host keys: the stock keygen units only run on a first boot, which a netboot
# client never has. otsci-ssh-hostkeys.service (files/) generates per-client keys
# on every boot into the RAM overlay, rather than shipping a private key in the
# NFS-readable rootfs. Trade-off: a client's host key changes on each reboot.
rm -f /etc/ssh/ssh_host_*_key*
systemctl enable otsci-ssh-hostkeys.service

# --- Users come from LDAP -------------------------------------------------------
userdel -r "${FIRST_USER_NAME}"
rm -f "/etc/sudoers.d/010_${FIRST_USER_NAME}-nopasswd"

# --- One initramfs rebuild: NFSv4 hook + overlayroot ----------------------------
update-initramfs -c -k all
