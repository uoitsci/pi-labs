# OTU Science image with rpi-image-gen (spike)

A second build of the lab image using Raspberry Pi's
[rpi-image-gen](https://github.com/raspberrypi/rpi-image-gen) (submodule
`../rpi-image-gen`, pinned) instead of pi-gen. The pi-gen build (`../Makefile`)
is unchanged and still the one in use.

## Build

On the Mac, in the existing rootful Podman machine (see `../docs/building.md`):

```sh
export CONTAINER_CONNECTION=pigen-root
make container-image          # once
make container-sd             # SD card / USB image
make container-netboot        # NFS root tarball
make container-spec           # ../otsci/tests/spec against both root filesystems
make container-boot-test      # boot the SD rootfs in systemd-nspawn, test it
```

Everything lives in the Podman volume `otsci-rig-work` (mounted at `/work`):

| Output | Path in the volume |
|---|---|
| SD/USB image | `/work/sd/image-otsci-<date>/otsci.img` |
| NFS root tarball | `/work/netboot/image-otsci-netboot-<date>/otsci-netboot.tar.zst` |
| Root filesystems (tests) | `/work/{sd,netboot}/chroot-<date>/filesystem` |
| Shared downloads | `/work/apt-cache` (.debs), `/work/cache` (uv, tool sources) |

Every build starts from an empty directory (mmdebstrap): there is no cached
base to go stale and no `clean-base`.

### Mutation tests

`make container-mutate` checks that every mod in our layers is still needed
and that a test notices when it is gone. Each mutant in `mutate/mutants.sh`
undoes one mod in a copy of `image-gen/`; the copy is built and the shared
tests run on it. *killed* means needed and tested; *survived* means not
needed, or untested. The report flags each result that differs from the
mutant's expectation, so after a submodule update it shows which workarounds
upstream made unnecessary.

```sh
make container-mutate MUTATE_OPTS=-c          # every mutant still applies (seconds)
make container-mutate MUTANTS="eeprom zram"   # some; no MUTANTS: all (1-2 h)
```

Mutants that name the test expected to catch them share one build; the rest
are grouped and only split when they fail. It needs the current `make sd`
and `make netboot` builds (their test results are the baseline) and 25 GB
free in the volume: one trial at a time, deleted afterwards. Adding a mod:
add its mutant.

## Layout

```
config/otsci-common.yaml    Pi 5, Canadian English, base layers + ours (both images)
config/otsci-sd.yaml        + local science account (TAs offline), SD/USB disk
config/otsci-netboot.yaml   + otsci-netboot layer, NFS server/path
layer/otsci-system.yaml     packages the labs need; boot settings as fragments
layer/otsci-desktop.yaml    Wayland desktop core, Chromium
layer/otsci-jupyter.yaml    JupyterLab etc. (uv)
layer/otsci-session.yaml    power-cut hardening
layer/otsci-netboot.yaml    LDAP users,
                            SSHFS homes, no local account
layer/otsci-dracut.yaml     dracut as the initramfs generator (both layouts)
layer/otsci-sd.yaml         SD/USB only: the root grows to fill the card
image/sd/                   "image" layout for SD/USB: image-rpios with dracut
image/netboot/              "image" layout for netboot: dracut NFS modules, NFS
                            kernel command line, rootfs tarball (no disk image)
layer/*.d/customize.overlay files each layer installs (applied by rpi-image-gen)
lib/conf.sh                 edit helpers for stock files with no drop-in point
mutate/                     mutation tests of the layers (run.sh, mutants.sh)
```

Both images build the same layer stack (`otsci-common`); the SD/USB image adds
only its disk layout and a local account, the netboot image adds the
`otsci-netboot` layer and its NFS layout. The SD image has no LDAP to switch
off; netboot only removes the device layer's default local user.

The layers follow rpi-image-gen's own conventions and don't reach outside
`image-gen/`: packages and short steps in the layer YAML, files in
`<layer>.d/customize.overlay/`, boot settings as `cmdline.d`/`config.txt.d`
fragments, hooks in `<layer>.d/hooks/` for what's left (edits to stock files
that have no drop-in point). The files started as copies of the pi-gen
stages' (`../otsci`, `../piserver`), which pi-gen still uses.

## Site settings

Layer variables, set in the config files (defaults in the layers' headers;
`../rpi-image-gen/rpi-image-gen layer -S . --describe <layer>` lists them):

| Variable | Where | Default |
|---|---|---|
| `lab: server` | `otsci-netboot` | `172.16.192.138` (piserver: LDAP, SSHFS homes) |
| `lab: ldap_base` | `otsci-netboot` | `dc=raspberrypi,dc=local` |
| `lab: dns` | `otsci-netboot` | `205.211.180.196 205.211.181.196` |
| `image: nfs_server`, `nfs_path` | `image/netboot` | `172.16.64.171`, `/srv/otsci/netboot` |
| `otsci: eeprom_boot_order` | `otsci-system` | `0xf721` (network, SD, USB) |

## What differs from the pi-gen image

- **Base.** Minimal Debian Trixie with the Raspberry Pi archive, plus only what
  the labs use. No Recommends; man pages, docs and translations excluded. No
  cloud-init, CUPS, Geany, Lynx, rpi-connect, office/media/graphics/camera
  bundles: there is nothing to remove afterwards.
- **Desktop.** `rpd-wayland-core` (labwc, panel, file manager, greeter,
  terminal) with the Raspberry Pi theme and Chromium.
- **Boot settings** are fragments, not edits:
  `layer/otsci-system.d/for/linux-base/cmdline.d/50-otsci` (`-quiet -splash`,
  `plymouth.enable=0`, HDMI 0 forced on at 1080p60), `.../config.txt.d/50-otsci` (I2C, no rainbow splash),
  `layer/otsci-netboot.d/for/rpi-boot-firmware/config.txt.d/60-otsci-netboot`.
- **SD/USB image** finds its root and boot partitions by PARTUUID
  (`devid_scheme: partuuid`, as on Raspberry Pi OS), so one image boots from an
  SD card or a USB drive. The layout's default, by-slot, would not boot from
  USB: rpi-storage-binder's `rpi-bootdev-tag` only knows the SD/eMMC and NVMe
  boot modes, so nothing would name the root. ext4 has 16 KiB blocks (the Pi 5
  kernel's page size): **Pi 5 only**.
- **The SD/USB root fills the card** (`otsci-sd`): at boot,
  `otsci-growroot.service` runs `growpart` on the root partition (online,
  keeps the disk ID), then `systemd-growfs-root` grows the file system.
  rpi-image-gen's SD layout doesn't grow the root by itself.
- **No machine ID in either image** (mmdebstrap's own cleanup empties it and
  removes dbus's copy; spec test `test_boot_config`): each Pi makes its own at
  boot (an SD card keeps it, a netboot client makes one at every boot), so no
  two share one (NetworkManager derives the DHCP client ID from it). An empty
  file is not a first boot (machine-id(5)), so `ConditionFirstBoot` units
  don't run; nothing needs them (SSH host keys: `ssh-hostkeys-generate`, every
  boot).
- **HDMI 0 is forced on** (`video=HDMI-A-1:1920x1080@60D`), as on pi-gen:
  students plug the monitor in after power-on. A monitor on the second port
  sees only the greeter's background (its login window is on HDMI 0), so lab
  Pi 5s have that port covered, and Pi 500s must be tested on HDMI 0.
- **Netboot** has no disk image: `image/netboot` puts
  `root=nfs4:<server>:<path> ip=dhcp rootovl` on the kernel command line and
  packs the root filesystem into a tarball for the server.
- **dracut initramfs on both images** (`layer/otsci-dracut.yaml`, required by
  both layouts), installed with the other packages, so every layer's dracut
  files go in (rpi-storage-binder only adds its root-by-label module if dracut
  is there when its hook runs). rpi-image-gen's `customize60-dracut` builds it
  from each layer's `device/dracut.conf.d` (not host-only: one initramfs for
  every Pi 5 and boot medium). Two things stood in the way:
  - Debian's `plymouth-update-initrd`, which `plymouth-set-default-theme -R`
    runs from the desktop splash package's postinst (pulled in by
    `rpd-common`), calls initramfs-tools' `update-initramfs` unconditionally.
    Trixie's dracut (106) has none; Debian's dracut ships one from 107 (forky).
    `otsci-dracut` ships that one command before any package installs
    (`essential.overlay/usr/sbin/update-initramfs`): from a package script it
    defers to dracut's `update-initramfs` trigger, so the initramfs builds once.
    Delete it on a dracut with its own.
  - `image-rpios` lists `initramfs-tools` as a package, which conflicts with
    dracut and apt can't take back (an `initramfs-tools-` removal in the same
    package list loses to the explicit install, whatever the order). `image/sd` is a copy of `image-rpios` 2.5.0
    without that line and its initramfs-tools hook (its dracut module was
    already there): diff it against `../rpi-image-gen/image/mbr/simple_dual`
    when updating the submodule. Upstream could simply drop that line (the
    kernel's dependency still installs initramfs-tools unless a layer asks for
    dracut), which would make the copy unnecessary.
- **Netboot root**: `image/netboot` adds dracut's `nfs` and
  `network-manager` modules, which mount the root over NFSv4 (read-only), and
  `overlay-root` (`rootovl`), which puts a RAM overlay on top. That replaces
  overlayroot and pi-gen's `zz-nfs4` initramfs hook. `systemd.volatile=overlay` was the first
  idea, but dracut mounts an NFS root from its network queue, which isn't
  ordered before systemd's volatile-root service; `rootovl` runs after the
  mount (pre-pivot) and is meant for exactly this.
  The NFS path defaults to `/srv/otsci/netboot` (`config/otsci-netboot.yaml`);
  the server's `/etc/exports` must match.
- **Chromium is the only browser** (pi-gen ships Firefox too, and makes it
  the default): better coverage of current web standards. Its profile and
  cache live in RAM like Firefox's did (`otsci-session`). The boot test's
  session (desktop, JupyterLab, browser) measured 573 MB PSS in nspawn with
  Chromium, against 998 MB for pi-gen's with Firefox.
- **Default browser** needs no setting: Chromium is the only `x-www-browser`
  and `text/html` handler, so every user, LDAP users included, gets it.
- **SSH host keys** per boot come from rpi-image-gen's `openssh-server` layer,
  not our own unit.
- **Python packages** are installed with uv (shipped as `/usr/local/bin/uv` and
  `uvx`; the glibc build, pinned in `layer/otsci-jupyter.d/uv.fetch` and
  fetched with rpi-image-gen's `vfetch`), from `layer/otsci-jupyter.d/requirements.txt`. keystone-engine (the
  ARM kernel's assembler) has no aarch64 wheel and tags the one it builds
  `manylinux1_aarch64`, which uv refuses; the layer builds it once with pip,
  retags it `linux_aarch64` and caches it.

## Build-host notes (Podman VM on the Mac)

- rpi-image-gen's supported host is native Debian arm64 as a regular user (it
  uses `podman unshare`); in a container it needs `--privileged` (its README),
  and as root it runs its commands directly (`bin/ns`). The Mac has no native
  Debian, so builds run as root in a privileged container.
- The container's hostname is the image's, and `otsci-system` maps it in
  `/etc/hosts` before packages install: otherwise nslcd's and sudo's lookups wait
  on DNS timeouts (an unknown name takes 16 s to fail through the VM's DNS).
- dpkg runs with `force-unsafe-io` during the build (mmdebstrap `dpkgopts`;
  removed from the image, spec test `test_dpkg_safe_io`).

## Workarounds for rpi-image-gen and packages

Each was checked against the upstream sources (2026-12-08); all are small and
commented where they are. The desktop edits (pcmanfm, pi-greeter, panel,
labwc `rc.xml`) were carried over from the first spike session, not re-checked.

| Workaround | Why | Upstream fix |
|---|---|---|
| `image/sd` copy of `image-rpios` (BSD-3-Clause: its `LICENSE` copied with it) | hardcodes initramfs-tools | drop that line: the kernel's `initramfs-tools \| linux-initramfs-tool` dependency still picks it by default |
| `update-initramfs` for dracut (`otsci-dracut`) | plymouth calls it unconditionally; trixie's dracut has none | dracut 107+ (forky) |
| sudoers.d `chmod 0440` (`otsci-system`) | `bin/mkuser` writes it with the default umask | `chmod 0440` in mkuser |
| `user1passhash` for `science` | the password policy rejects the shared password | none needed (supported variable) |
| `update-locale` (`otsci-system`) | `locale-base` sets `LANG=C.UTF-8` by design | none (deliberate) |
| `userdel` of user1 on netboot | `device-user-admin` always creates user1 | option for no local user |
| sudo purge fails on netboot (ignored) | `device-user-admin` purges sudo when user1 has none, raspinfo needs it | none needed (it ignores the failure) |
| keystone-engine built with pip, retagged | no aarch64 wheel; its `manylinux1_aarch64` tag is invalid | none (unmaintained since 2020) |
| unicorn 2.1 over the ARM kernel's pin (`layer/otsci-jupyter.d/overrides.txt`) | arm-jupyter-kernel pins unicorn 2.0.1, which imports distutils (Python 3.12+: only with setuptools) | none (the kernel's last release is April 2023); fork it (GPLv3) if it ever needs code changes |
| our netboot tarball (postimage) | an mmdebstrap tarball target is packed before `cmdline.txt`/`config.txt` exist | — |
| initramfs `chmod 0644` (netboot tarball) | dracut writes it 0600; the server's TFTP must read it | — |
| `lightdm.conf` edit on netboot (hide users: the greeter would list every LDAP account) | `lightdm.conf` is read after every `lightdm.conf.d` drop-in, so a drop-in can't override it | — |
| static `resolv.conf` on netboot | fallback until NetworkManager writes DHCP's (check on a Pi) | — |

## Spike results (2026-12-08)

| | rpi-image-gen | pi-gen |
|---|---|---|
| Netboot root filesystem | 2.6 GB, 939 packages | 5.6 GB, 1659 packages |
| Netboot tarball (zstd) | 892 MB | — |
| SD/USB image | 4.5 GB raw (3.3 GB allocated; 866 MB zstd); 2.5 GB rootfs, 932 packages | — |
| Initramfs (dracut) | netboot 33 MB, SD 20 MB (22 MB with initramfs-tools) | — |

Tests (shared `../otsci/tests`, 2026-12-09): spec SD 78 passed, 9 skipped
(netboot-only, Firefox-only, other root forms); netboot 80 passed, 7 skipped;
boot (nspawn, SD rootfs) 37 passed. pi-gen's trees passed the earlier spec tests (70/10,
74/6); not rebuilt since the one-JupyterLab-menu-entry and desktop-utilities
tests were added. The SD image's command line, fstab and MBR disk signature agree
on the PARTUUIDs.
`spec/test_initramfs.py` reads the built initramfs itself (nspawn never uses
it): udev's by-partuuid rules on SD, NetworkManager, NFS and the overlay hook
on netboot. Neither initramfs has run yet. SD, USB and NVMe drivers and ext4 are
built into the Pi 5 kernel, so the SD image's initramfs needs no modules for a
USB root.

**On hardware (2026-12-08): the SD image boots on a Pi 500** (8 GB, 32 GB
card, monitor on HDMI 0). The dracut initramfs mounts the root by PARTUUID,
the first boot grows it to fill the card (29 GB), each card gets its own
machine ID, the bootloader update installs (current stable, boot order
`0xf721`), Plymouth stays off, the login window shows, and JupyterLab starts
at login with the labs pulled; 17 s to the desktop, no failed units.

Still to check on a Pi:

- netboot: the root mounts, `findmnt /` shows the overlay, and the
  NetworkManager in the running system keeps the interface the root is on
  (the initramfs's NetworkManager hands it over);
- netboot: `/etc/resolv.conf` has the campus DNS servers after boot;
- USB: the same image boots from a USB drive;
- Chromium with a real lab notebook on a 2 GB Pi.
- netboot: X11 programs (IDLE, through Xwayland): Xwayland's `.Xauthority`
  is in the SSHFS home (`xwayland-xauth` hard-codes it). pi-gen's LightDM
  `user-authority-in-system-dir` is gone: it only applies to X sessions, and
  the session is Wayland.

## Decisions

1. **One browser: Chromium.** Done.
2. **dracut on both images** (netboot with `rootovl`, not `systemd.volatile`;
   SD/USB through our copy of `image-rpios`: see above).
   On SD it is a choice (one generator for both), not a need: with stock
   `image-rpios` and initramfs-tools the SD image passes every spec and boot
   test (mutant `sd-initramfs-tools`, 2026-12-09); that would drop the
   `image/sd` copy, at the cost of a boot test on hardware.
3. **One layer stack** for both images: the SD image is the common stack
   plus its disk layout and local account; netboot adds one layer
   (`otsci-netboot`). Still two full builds, not one root filesystem: building
   both from one chroot (`rpi-image-gen build -f`, then `-i` per image) would
   need netboot's packages (LDAP, SSHFS) in the SD image too. The two builds
   share the download caches.
4. **Local account** only on the SD/USB image (TAs offline): `science`, its
   password as a hash in `config/otsci-sd.yaml` (rpi-image-gen's policy rejects
   the plain text). Netboot users, `science` included, come from LDAP.
5. **NFS export path** `/srv/otsci/netboot` (`nfs_path`); adjust when needed.
6. **Pi 5 only** (16 KiB ext4 blocks, Pi 5 kernel and initramfs only).
7. **Desktop is `rpd-wayland-core`** plus the screenshot tool; add what
   students miss to `layer/otsci-desktop.yaml` after testing.
8. **LDAP/SSHFS homes**: alternatives to look at in a later session.
