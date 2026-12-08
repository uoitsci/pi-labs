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
| Shared downloads | `/work/apt-cache` (.debs), `/work/cache` (pip, tool sources) |

Every build starts from an empty directory (mmdebstrap): there is no cached
base to go stale and no `clean-base`.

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
image/netboot/              "image" layout for netboot: dracut initramfs, NFS
                            kernel command line, rootfs tarball (no disk image)
layer/*.d/customize.overlay files each layer installs (applied by rpi-image-gen)
lib/conf.sh                 edit helpers for stock files with no drop-in point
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
  HDMI mode), `.../config.txt.d/50-otsci` (I2C, no rainbow splash),
  `layer/otsci-netboot.d/for/rpi-boot-firmware/config.txt.d/60-otsci-netboot`.
- **SD/USB image** finds its root by label (`/dev/disk/by-slot/system`), so one
  image boots from an SD card or a USB drive. ext4 has 16 KiB blocks (the Pi 5
  kernel's page size): **Pi 5 only**.
- **Netboot** has no disk image: `image/netboot` puts
  `root=nfs4:<server>:<path> ip=dhcp rootovl` on the kernel command line and
  packs the root filesystem into a tarball for the server.
- **Initramfs per image layout**, as in rpi-image-gen's own layouts. The
  SD/USB image uses `image-rpios` unchanged (initramfs-tools, finds its root
  by label). The netboot layout (`image/netboot`) uses dracut: its `nfs` and
  `network-manager` modules mount the root over NFSv4 (read-only) and its
  `overlay-root` module (`rootovl`) puts a RAM overlay on top. That replaces
  overlayroot and pi-gen's `zz-nfs4` initramfs hook. The layout installs
  dracut from a customize hook, like `image-rpios`'s own `customize05-pkgs`
  (the Raspberry Pi desktop's splash package needs initramfs-tools while it
  installs), and ships `image.d/device/dracut.conf.d/`; rpi-image-gen's
  `customize60-dracut` builds it (generic, Pi 5 kernel only). `systemd.volatile=overlay` was the first
  idea, but dracut mounts an NFS root from its network queue, which isn't
  ordered before systemd's volatile-root service; `rootovl` runs after the
  mount (pre-pivot) and is meant for exactly this.
  The NFS path defaults to `/srv/otsci/netboot` (`config/otsci-netboot.yaml`);
  the server's `/etc/exports` must match.
- **Chromium is the only browser** (pi-gen ships Firefox too, and makes it
  the default): better coverage of current web standards. Its profile and
  cache live in RAM like Firefox's did (`otsci-session`, which uses
  `../otsci/03-session`'s files without the Firefox wrapper and policy). The
  boot test's session (desktop, JupyterLab, Chromium) measured 573 MB PSS in
  nspawn, against ~1.1 GB with Firefox.
- **Default browser** is set system-wide (`x-www-browser`,
  `/etc/xdg/mimeapps.list`), so LDAP users get it too; raspi-config only
  set it for users that existed at build time.
- **SSH host keys** per boot come from rpi-image-gen's `openssh-server` layer,
  not our own unit.
- **Python packages** are installed with uv (shipped as `/usr/local/bin/uv` and
  `uvx`), from `layer/otsci-jupyter.d/requirements.txt`. keystone-engine (the
  ARM kernel's assembler) has no aarch64 wheel and tags the one it builds
  `manylinux1_aarch64`, which uv refuses; the layer builds it once with pip,
  retags it `linux_aarch64` and caches it.

## Build-host notes (Podman VM on the Mac)

- uv is a static musl binary; musl gets no DNS answers from the VM's forwarder
  (192.168.127.1), so container builds use `--dns 1.1.1.1`
  (`make CONTAINER_DNS=<server>` to change it).
- The container's hostname is the image's, and `otsci-system` maps it in
  `/etc/hosts` before packages install: otherwise nslcd's and sudo's lookups wait
  on DNS timeouts.
- dpkg runs with `force-unsafe-io` during the build (removed from the image;
  spec test `test_dpkg_safe_io`).

## Spike results (2026-12-08)

| | rpi-image-gen | pi-gen |
|---|---|---|
| Netboot root filesystem | 2.6 GB, 944 packages | 5.6 GB, 1659 packages |
| Netboot tarball (zstd) | 894 MB | — |
| SD/USB image | 4.3 GB raw (3.3 GB allocated); 2.6 GB rootfs, 936 packages | — |
| Initramfs | netboot 33 MB (dracut), SD 22 MB (initramfs-tools) | — |

Tests (shared `../otsci/tests`): spec SD 70 passed, 8 skipped (netboot-only,
Firefox-only); netboot 74 passed, 4 skipped; boot (nspawn, SD rootfs) 37
passed. The same spec tests still pass on pi-gen's trees (72/6, 76/2).

**Not tested on hardware.** Neither image has booted on a Pi. Netboot is
checked by the spec tests and by inspecting the initramfs (NFS,
NetworkManager, overlay present; Ethernet and NFSv4 are built into the Pi 5
kernel) and `cmdline.txt`. To check on a Pi:

- netboot: the root mounts, `findmnt /` shows the overlay, and the
  NetworkManager in the running system keeps the interface the root is on
  (the initramfs's NetworkManager hands it over);
- SD and USB: the initramfs finds the root by label;
- Chromium with a real lab notebook on a 2 GB Pi.

## Decisions

1. **One browser: Chromium.** Done.
2. **dracut** for netboot (`rootovl`, not `systemd.volatile`: see above). The
   SD/USB image keeps `image-rpios`'s initramfs-tools: each image layout picks
   its own, as in rpi-image-gen.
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
