#!/bin/bash -e

# Persistent pip cache shared by all builds (avoids recompiling e.g. keystone-engine).
# Lives in pi-gen/work/ (ignored by git, survives 'make clean').
# pi-gen unmounts everything under the stage work dir when the stage ends.
PIP_CACHE_HOST="$(dirname "${WORK_DIR}")/pip-cache"
PIP_CACHE_CHROOT="${ROOTFS_DIR}/var/cache/pip"
mkdir -p "${PIP_CACHE_HOST}" "${PIP_CACHE_CHROOT}"
mountpoint -q "${PIP_CACHE_CHROOT}" || mount --bind "${PIP_CACHE_HOST}" "${PIP_CACHE_CHROOT}"

# Optional pre-built wheels (${OS_DIR}/wheels), offered to pip via --find-links
WHEELS_HOST="${OS_DIR}/wheels"
WHEELS_CHROOT="${ROOTFS_DIR}/var/cache/wheels"
mkdir -p "${WHEELS_CHROOT}"
if [ -d "${WHEELS_HOST}" ]; then
    mountpoint -q "${WHEELS_CHROOT}" || mount --bind "${WHEELS_HOST}" "${WHEELS_CHROOT}"
fi

# Branding: our own file names (pointed to by the configs in 00-run-chroot.sh)
# rather than overwriting stock wallpapers, whose default changes between releases
install -m 644 files/desktop_1080x1920-ontariotech.jpg "${ROOTFS_DIR}/usr/share/rpd-wallpaper/otsci-desktop.jpg"
install -m 644 files/nologo_1080x1920-ontariotech_desktop.jpg "${ROOTFS_DIR}/usr/share/rpd-wallpaper/otsci-login.jpg"
install -b -m 644 files/pi-greeter.mo "${ROOTFS_DIR}/usr/share/locale/en_CA/LC_MESSAGES/pi-greeter.mo"

# Default user profile picture for login screen
install -m 644 files/science.png "${ROOTFS_DIR}/usr/share/pixmaps/default-user.png"
sed -i 's|^default-user-image=.*|default-user-image=/usr/share/pixmaps/default-user.png|' "${ROOTFS_DIR}/etc/lightdm/pi-greeter.conf"
