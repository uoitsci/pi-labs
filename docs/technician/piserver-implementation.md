# `PiServer` Implementation guide

This guide describes the `PiServer` implementation, which transforms Raspberry Pi boards into network-bootable workstations without local storage. The implementation uses `pi-gen` stages to create custom operating system images for educational lab environments.

> **Note:** This implementation supports both Debian 12 (Bookworm) and Debian 13 (Trixie). See the migration notes below for version-specific details.

## Overview

`PiServer` builds on the official Raspberry Pi operating system builder (`pi-gen`) to create images with:

- Network boot from a Network File System (NFS) root filesystem
- Read-only root filesystem with overlay support
- Lightweight Directory Access Protocol (LDAP) authentication with centralized user management
- SSH File System (SSHFS) mounted home directories
- Educational tools (Jupyter Lab, Integrated Development and Learning Environment (IDLE), General Purpose Input/Output (GPIO) libraries)

## Architecture

The build system extends the `pi-gen` stage-based pipeline:

```
software/os/
├── pi-gen/                  Upstream pi-gen (arm64 branch, git submodule)
├── patches/                 Patches applied to pi-gen by `make prepare`
├── config-otsci             Standalone SD image: stage0-4, otsci, standalone
├── config-otsci-netboot     Netboot root: stage0-4, otsci, piserver
├── standalone/              Exports the SD card image
├── lib/conf.sh              Checked edit helpers for stock config files
├── piserver/                Network boot, read-only root, LDAP and SSHFS
│   ├── prerun.sh            Stage initialization
│   └── 00-netboot/          files/ to install, 01-run.sh (host edits),
│                            02-run-chroot.sh (services, users, one initramfs rebuild)
└── otsci/                   Ontario Tech customizations
    ├── prerun.sh            Stage initialization
    ├── 00-system/           Packages, raspi-config, locale/keyboard, boot config, EEPROM
    ├── 01-desktop/          Branding, login screen, taskbar
    └── 02-jupyter/          JupyterLab, lab libraries, ARM kernel, launcher
```

Each sub-stage keeps files it ships under `files/`, laid out as they appear in
the image. Stock files with no override point are edited with the helpers in
`lib/conf.sh`, which fail the build if the setting they expect isn't there.

Each stage runs sequentially and builds on the earlier stage's output.

The `piserver/00-netboot` stage runs the steps in the following three sections in order, followed by a single `initramfs` rebuild.

## NFS root configuration

This stage configures the system to boot from a network filesystem instead of local storage.

### Configuration

**NFS server**: `172.16.64.171`

**NFS path**: `/home/science/pi-gen/work/otsci-netboot/piserver/rootfs` (set by `PISERVER_NFS_PATH` in `software/os/config-otsci-netboot`; must match the server's `/etc/exports`)

**Protocol**: NFSv4.2

### Implementation details

The stage modifies `/boot/firmware/cmdline.txt` to specify the NFS root:

- Sets `root=/dev/nfs` with NFS mount options
- Uses Dynamic Host Configuration Protocol (DHCP) for IP configuration
- Removes boot logo display

A custom `initramfs` script (`/usr/share/initramfs-tools/hooks/zz-nfs4`) replaces the default NFS mount binary with one that supports NFSv4.

The stage also:

- Removes local boot device entries from `/etc/fstab`
- Turns off Wi-Fi and Bluetooth to reduce boot complexity
- Turns off SD card polling for faster boot

### Files modified

| File | Change |
|------|--------|
| `/boot/firmware/cmdline.txt` | NFS root parameters |
| `/boot/firmware/config.txt` | Disable Wi-Fi, Bluetooth, SD polling |
| `/etc/fstab` | Remove `BOOTDEV` and `ROOTDEV` entries |
| `/usr/share/initramfs-tools/hooks/zz-nfs4` | NFSv4 support script |

## Read-only root filesystem

This stage converts the filesystem to read-only mode with a writable overlay in RAM.

### Purpose

A read-only root filesystem:

- Prevents accidental or malicious system modifications
- Allows recovery by rebooting
- Reduces wear on storage media
- Ensures consistent state across all network-booted clients

### Implementation details

The stage enables `overlayroot`, which mounts the root filesystem as read-only with a writable overlay stored in RAM. Changes made during a session disappear on reboot.

Key changes:

- Turns off Chromium disk caching by redirecting to `/dev/null`
- Removes init scripts for filesystem resizing
- Turns off random seed service, which provides no benefit on read-only systems
- Turns off SSH host key regeneration service
- Removes `tmpfiles` configurations that require write access
- Purges swap file and log rotation packages

### Packages installed

- `overlayroot`

### Files modified

| File | Change |
|------|--------|
| `/etc/chromium.d/99-piserver-disable-cache` | Disable disk cache |
| `/etc/cloud/cloud-init.disabled` | Turn off cloud-init (no seed to apply; its state would be lost each boot) |
| `/etc/mtab` | Symlink to `/proc/self/mounts` |
| `/boot/firmware/cmdline.txt` | Remove init, fsck, and rootfstype parameters |

### Services turned off

- `systemd-random-seed.service`
- `regenerate_ssh_host_keys.service`
- `sshswitch.service`

## LDAP authentication

This stage configures centralized user management through LDAP with SSHFS home directory mounting.

### LDAP settings

**Server**: `ldap://piserver`

**Base DN**: `dc=raspberrypi,dc=local`

**Name Service Switch (NSS) databases**: `group`, `passwd`, `shadow`

### Home directory mounting

The system mounts user home directories through SSHFS on login by using `pam_mount`. The configuration:

- Mounts `user@piserver:/home/user` to `/home/user`
- Uses SSH port 1022
- Turns off host key checking for lab environment
- Removes the mount on logout

### Group assignments

Users authenticated through `LightDM` receive membership in these groups:

- `dialout`
- `audio`
- `video`
- `spi`
- `i2c`
- `gpio`
- `plugdev`
- `input`

### Implementation details

The stage:

- Removes the default `pi` user
- Configures `LightDM` to store X authority in system directory instead of home
- Hides the user list on the login screen
- Adds Pluggable Authentication Module (PAM) configuration for group assignment on login

### Packages installed

- `libnss-ldapd`
- `libpam-ldapd`
- `sshfs`
- `libpam-mount`

### Files modified

| File | Change |
|------|--------|
| `/etc/lightdm/lightdm.conf` | X authority location, hide user list |
| `/etc/pam.d/lightdm` | Add `pam_group.so` |
| `/etc/security/group.conf` | Group assignments for LightDM sessions |
| `/etc/security/pam_mount.conf.xml` | SSHFS home directory configuration |

## Ontario Tech customizations (`otsci`)

The `otsci` stage adds educational tools and Ontario Tech-specific configuration.

### Network configuration

**Server hostname**: `piserver` resolves to `172.16.192.138`

**Domain Name System (DNS) servers**:

- `205.211.180.196`
- `205.211.181.196`

### System defaults

| Setting | Value |
|---------|-------|
| Time zone | America/Toronto |
| Locale | `en_CA.UTF-8` |
| Keyboard | US layout (pc104) |
| Boot mode | GUI login (`LightDM`) |
| Display server | Wayland |
| Default browser | Mozilla Firefox |
| Inter-Integrated Circuit (I2C) | Enabled |

### High-definition multimedia interface (HDMI) configuration

The stage sets HDMI output to 1920×1080 at 60 Hz. This ensures display output works even when the display connects after the board powers on.

### Python packages installed

- `adafruit-circuitpython-ht16k33`: LED display driver
- `adafruit-blinka`: CircuitPython compatibility
- `adafruit-platformdetect`: Board detection
- `jupyterlab`: Interactive Python environment
- `arm-jupyter-kernel`: ARM assembly kernel for Jupyter
- `nbgitpuller`: Git repository integration for notebooks

### System packages installed

- `idle`: Python IDE
- `vim`: Text editor
- `cmake`: Build tool
- `firefox`, `chromium`: Web browsers (Raspberry Pi OS no longer installs a browser by default)

### Packages removed

- `lynx`: Text browser
- `cups-*`: Printing support
- `system-config-printer*`: Printer configuration
- `geany`: Text editor

### User configuration

The system creates a `science` user with passwordless sudo access for classroom convenience.

### EEPROM boot order

The EEPROM uses boot order `0xf721`:

1. Network boot (primary)
2. USB boot (fallback)
3. SD card boot (fallback)

### Jupyter Lab launcher

The custom Jupyter Lab launcher (`/usr/local/bin/jupyter-lab`) automatically pulls notebooks from the course repository before starting:

**Repository**: `uoitsci/pi-notebooks` on GitHub

**Branch**: `main`

**Destination**: `~/pi-notebooks`

### LGPIO configuration

LGPIO requires a writable working directory. The implementation sets `LG_WD=/tmp` in `/etc/bash.bashrc` and creates per-process directories in the launcher scripts.

### Keyboard configuration

- Function keys default to F1-F12 mode instead of media keys
- Numlock enabled by default
- Keyboard model set to pc104 (US standard)

### Files installed

| Source | Destination | Purpose |
|--------|-------------|---------|
| `nologo_1080x1920-ontariotech_desktop.jpg` | `/usr/share/rpd-wallpaper/RPiSystem.png` | Desktop wallpaper |
| `desktop_1080x1920-ontariotech.jpg` | `/usr/share/rpd-wallpaper/fisherman.jpg` | Alternate wallpaper |
| `jupyter-lab` | `/usr/local/bin/jupyter-lab` | Jupyter launcher |
| `pi-greeter.mo` | `/usr/share/locale/en_CA/LC_MESSAGES/pi-greeter.mo` | Login screen text |

## Building images

Run `make` in `software/os`. See [`software/os/docs/building.md`](../../software/os/docs/building.md) for targets, container builds on macOS, and the cached base stages.

### Build order

Stages run in this order:

1. `pi-gen` stage0 through stage4 (Raspberry Pi OS desktop, cached between builds)
2. `otsci/00-system`, `otsci/01-desktop`, `otsci/02-jupyter`
3. `standalone` (SD card image export) or `piserver/00-netboot` (netboot root)

## Data flow

```
┌─────────────────────────────────────────┐
│         Raspberry Pi 5 board            │
│         (network boot enabled)          │
└────────────────────┬────────────────────┘
                     │ DHCP + TFTP + NFS
                     ▼
┌─────────────────────────────────────────┐
│              NFS server                 │
│         172.16.64.171:/rootfs           │
└────────────────────┬────────────────────┘
                     │ Read-only root
                     ▼
┌─────────────────────────────────────────┐
│           Overlay filesystem            │
│      Writable layer in RAM (/run)       │
└────────────────────┬────────────────────┘
                     │ User login
                     ▼
┌─────────────────────────────────────────┐
│            LDAP server                  │
│     ldap://piserver (authentication)    │
└────────────────────┬────────────────────┘
                     │ Credentials valid
                     ▼
┌─────────────────────────────────────────┐
│           SSHFS mount                   │
│    user@piserver:1022 → /home/user      │
└─────────────────────────────────────────┘
```

## Configuration reference

### Boot parameters

Located in `/boot/firmware/cmdline.txt`:

```
root=/dev/nfs nfsroot=172.16.64.171:/path/to/rootfs,vers=4.2 rw ip=dhcp video=HDMI-A-1:1920x1080@60D hid_apple.fnmode=2
```

### `config.txt` settings

Located in `/boot/firmware/config.txt`:

```
dtoverlay=disable-wifi
dtoverlay=disable-bt
dtparam=sd_poll_once
disable_splash=1
```

### `pam_mount` configuration

Located in `/etc/security/pam_mount.conf.xml`:

```xml
<volume user="*" fstype="fuse" path="%(USER)@piserver:" mountpoint="/home/%(USER)"
    options="port=1022,password_stdin,UserKnownHostsFile=/dev/null,StrictHostKeyChecking=no,IdentitiesOnly=yes,IdentityFile=/dev/null,ssh_command=ssh -F /dev/null" />
```

## Debian 13 (Trixie) migration notes

The following changes were made for Trixie compatibility:

### Package changes

| Bookworm | Trixie | Notes |
|----------|--------|-------|
| `dphys-swapfile` | `rpi-swap` | Swap management |
| `nfs-common` (in stage2) | `nfs-common` (in piserver) | Moved to custom stage |
| `resize2fs_once` | `rpi-resize` | Filesystem resize service |

### Service changes

| Service | Bookworm | Trixie |
|---------|----------|--------|
| `regenerate_ssh_host_keys` | Enabled by default | Removed (SSH handles internally) |
| `rpi-resize` | N/A | New service (disabled for read-only root) |

### Display manager

Trixie defaults to labwc with greetd instead of LightDM. The implementation supports both:

- LightDM: PAM configuration in `/etc/pam.d/lightdm`
- greetd: PAM configuration in `/etc/pam.d/greetd`

## Troubleshooting

### Board does not boot from network

- Verify the EEPROM boot order. See the provisioning guide for details.
- Check that the NFS server responds on the network.
- Confirm the DHCP server provides the correct boot parameters.

### User cannot log in

- Verify the LDAP server responds at `ldap://piserver`.
- Check that the user exists in the LDAP directory.
- Confirm the `nslcd` service runs.

### Home directory does not mount

- Verify the SSHFS server responds on port 1022.
- Check that the user's home directory exists on the server.
- Review `pam_mount` logs in `/var/log/auth.log`.

### GPIO access denied

- Confirm the user belongs to the `gpio` group.
- Verify I2C with `raspi-config nonint get_i2c`.
- Check that the `LG_WD` environment variable exists.

### Display not detected

- The system configures HDMI output for 1920×1080 at 60 Hz.
- Try connecting the display before powering on the board.
- Check HDMI cable and port connections.

### Jupyter Lab does not start

- Verify network connectivity for git pull operation.
- Check that the `pi-notebooks` repository responds.
- Review Jupyter logs for Python package errors.
