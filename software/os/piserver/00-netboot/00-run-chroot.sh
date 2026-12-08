#!/bin/bash -e
# piserver: Transform otsci image into network-bootable read-only root system
#
# This stage combines:
# - NFS root boot configuration
# - Read-only root with overlayroot
# - LDAP authentication with SSHFS home directories
#
# Optimized for Trixie (Debian 13) base images - obsolete operations removed

#############################################
# SECTION 0: CAMPUS NETWORK CONFIGURATION
#############################################

# piserver DNS record (required for SSHFS home mounts)
echo "172.16.192.138            piserver" >> /etc/hosts

# Campus DNS servers
{
    echo "nameserver 205.211.180.196"
    echo "nameserver 205.211.181.196"
} > /etc/resolv.conf

#############################################
# SECTION 1: NFS BOOT CONFIGURATION
#############################################

# NFS server/path come from config-otsci-netboot
NFS_SERVER="${PISERVER_NFS_SERVER:?set in config-otsci-netboot}"
NFS_PATH="${PISERVER_NFS_PATH:?set in config-otsci-netboot}"

# Configure kernel cmdline for NFS root
# Note: Kernel param must be rw for NFS root to work properly
sed -i "s|ROOTDEV|/dev/nfs nfsroot=${NFS_SERVER}:${NFS_PATH},vers=4.2 rw ip=dhcp logo.nologo|" /boot/firmware/cmdline.txt

# Create NFSv4 initramfs hook
# Required because default nfsmount doesn't support NFSv4
# Trixie uses merged-usr, so nfsmount is at /usr/bin not /bin
cat <<'EOF' > /usr/share/initramfs-tools/hooks/zz-nfs4
#!/bin/sh
[ prereqs = "$1" ] && exit
. /usr/share/initramfs-tools/hook-functions
# Remove default nfsmount (doesn't support NFSv4)
rm -f ${DESTDIR}/bin/nfsmount ${DESTDIR}/usr/bin/nfsmount
# Install NFSv4-capable mount.nfs
copy_exec /usr/sbin/mount.nfs /usr/bin/nfsmount
EOF
chmod +x /usr/share/initramfs-tools/hooks/zz-nfs4

# Remove BOOTDEV and ROOTDEV from fstab (not applicable for NFS root)
sed -i '/^[B|R]OOTDEV/d' /etc/fstab

# Disable wifi and bluetooth (not needed for wired netboot clients)
{
    echo "dtoverlay=disable-wifi"
    echo "dtoverlay=disable-bt"
    echo "dtparam=sd_poll_once"
} >> /boot/firmware/config.txt

#############################################
# SECTION 2: READ-ONLY ROOT CONFIGURATION
#############################################

# Disable Chromium disk caching (incompatible with read-only root)
cat <<'EOF' > /etc/chromium.d/99-piserver-disable-cache
export CHROMIUM_FLAGS="$CHROMIUM_FLAGS --disk-cache-dir=/dev/null --disk-cache-size=1"
EOF

# Disable Firefox disk caching (incompatible with read-only root)
# Raspberry Pi OS ships 'firefox' (not firefox-esr), which reads /etc/firefox/policies
mkdir -p /etc/firefox/policies
cat <<'EOF' > /etc/firefox/policies/policies.json
{
  "policies": {
    "Preferences": {
      "browser.cache.disk.enable": {
        "Value": false,
        "Status": "locked"
      },
      "browser.cache.disk.capacity": {
        "Value": 0,
        "Status": "locked"
      }
    }
  }
}
EOF

# Fix mtab symlink for read-only root
ln -sf /proc/self/mounts /etc/mtab

# Clean up kernel cmdline (remove options not applicable to NFS root)
sed -i 's# init=\S\+##g; s# fsck.repair=yes##g; s# rootfstype=ext4##g' /boot/firmware/cmdline.txt

# Disable services incompatible with read-only root
systemctl disable systemd-random-seed.service || true
systemctl disable rpi-resize.service 2>/dev/null || true

# Remove tmpfiles configs that conflict with read-only root
rm -f /usr/lib/tmpfiles.d/dbus.conf /usr/lib/tmpfiles.d/debian.conf
[ -f /usr/lib/tmpfiles.d/legacy.conf ] && \
    sed -i 's@L /var/lock @#L /var/lock @g' /usr/lib/tmpfiles.d/legacy.conf

# machine-id: the build leaves a fixed ID that every client would share (DHCP
# client IDs, journald, D-Bus). An empty file makes systemd generate a fresh ID
# in RAM on each boot *without* treating it as a first boot.
: > /etc/machine-id
[ -d /var/lib/dbus ] && ln -sf /etc/machine-id /var/lib/dbus/machine-id

# SSH host keys: the stock keygen units only run on a first boot, which a netboot
# client never has. Generate per-client keys on every boot into the RAM overlay
# instead of shipping a private key in the (NFS-readable) shared rootfs.
# Trade-off: a client's host key changes on each reboot.
rm -f /etc/ssh/ssh_host_*_key*
cat <<'EOF' > /etc/systemd/system/otsci-ssh-hostkeys.service
[Unit]
Description=Generate per-boot SSH host keys (netboot client)
Before=ssh.service ssh.socket
ConditionPathExists=!/etc/ssh/ssh_host_ed25519_key

[Service]
Type=oneshot
ExecStart=/usr/bin/ssh-keygen -A

[Install]
WantedBy=ssh.service ssh.socket
EOF
systemctl enable otsci-ssh-hostkeys.service

# Remove packages incompatible with read-only root
apt-get purge -y -q rpi-swap logrotate 2>/dev/null || \
    apt-get purge -y -q dphys-swapfile logrotate 2>/dev/null || true

# Configure overlayroot directly (skip raspi-config to avoid extra initramfs rebuild)
# Using recurse=0 to prevent additional partitions from becoming read-only
# See: https://github.com/RPi-Distro/raspi-config/issues/288
echo 'overlayroot="tmpfs:recurse=0"' > /etc/overlayroot.local.conf

#############################################
# SECTION 3: AUTHENTICATION CONFIGURATION
#############################################

# Remove local user created by pi-gen (LDAP provides authentication)
if [ -n "${FIRST_USER_NAME}" ] && id -u "${FIRST_USER_NAME}" >/dev/null 2>&1; then
    userdel -r "${FIRST_USER_NAME}" 2>/dev/null || userdel "${FIRST_USER_NAME}"
    rm -f /etc/sudoers.d/010_*-nopasswd
    echo "piserver: Removed local user '${FIRST_USER_NAME}' (LDAP will provide authentication)"
fi

# Configure display managers for multi-user environment
# LightDM (X11 fallback)
if [ -f /etc/lightdm/lightdm.conf ]; then
    # Store X authority in tmpfs (not home dir, which is remote)
    sed -i "s/#user-authority-in-system-dir=false/user-authority-in-system-dir=true/" /etc/lightdm/lightdm.conf
    # Hide user list (LDAP users, not enumerable locally)
    sed -i "s/greeter-hide-users=false/greeter-hide-users=true/" /etc/lightdm/lightdm.conf
fi

# Configure PAM group assignment for display managers
# This grants hardware access (GPIO, I2C, SPI, etc.) to logged-in users
for pam_file in /etc/pam.d/lightdm /etc/pam.d/greetd; do
    [ -f "$pam_file" ] || continue
    grep -q pam_group.so "$pam_file" || \
        sed -i '/@include common-auth/a auth       optional   pam_group.so' "$pam_file"
done

# Grant device access to logged-in users via PAM groups
cat <<'EOF' >> /etc/security/group.conf

# Added for Piserver - grant hardware access to display manager sessions
lightdm;*;*;Al0000-2400;dialout, audio, video, spi, i2c, gpio, plugdev, input
greetd;*;*;Al0000-2400;dialout, audio, video, spi, i2c, gpio, plugdev, input
EOF

# Configure pam_mount for SSHFS home directories
cat <<'EOF' > /etc/security/pam_mount.conf.xml
<?xml version="1.0" encoding="utf-8" ?>
<!DOCTYPE pam_mount SYSTEM "pam_mount.conf.xml.dtd">
<pam_mount>
        <debug enable="0" />
        <volume user="*" fstype="fuse" path="%(USER)@piserver:" mountpoint="/home/%(USER)"
                options="port=1022,password_stdin,UserKnownHostsFile=/dev/null,StrictHostKeyChecking=no,IdentitiesOnly=yes,IdentityFile=/dev/null,ssh_command=ssh -F /dev/null" />

        <mntoptions require="nosuid,nodev" />
        <logout wait="0" hup="0" term="0" kill="0" />
        <mkmountpoint enable="1" remove="true" />
        <fusemount>sshfs %(VOLUME) %(MNTPT) -o %(OPTIONS)</fusemount>
</pam_mount>
EOF

#############################################
# SECTION 4: INITRAMFS REBUILD (SINGLE)
#############################################

# Configure initramfs to update all kernels
sed -i 's/^update_initramfs=.*/update_initramfs=all/' /etc/initramfs-tools/update-initramfs.conf

# Single initramfs rebuild - includes:
# - NFSv4 support (zz-nfs4 hook)
# - overlayroot support (from overlayroot package hooks)
update-initramfs -c -k all

echo "piserver: Network boot + read-only root + LDAP auth configured"
