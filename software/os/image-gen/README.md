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
config/otsci-common.yaml    Pi 5, Canadian English, base layers + ours
config/otsci-sd.yaml        + local science user, SD/USB disk image
config/otsci-netboot.yaml   + otsci-netboot layer, NFS server/path
layer/otsci-system.yaml     packages the labs need; boot settings as fragments
layer/otsci-desktop.yaml    Wayland desktop core, Chromium
layer/otsci-jupyter.yaml    JupyterLab etc. (pip)
layer/otsci-session.yaml    power-cut hardening
layer/otsci-netboot.yaml    dracut (NFS root, RAM overlay), LDAP, SSHFS homes
image/netboot/              "image" layout for netboot: NFS kernel command
                            line + rootfs tarball instead of a disk image
lib/run-pigen-stage.sh      runs one of our pi-gen stage directories
```

The desktop and session layers run the pi-gen stage scripts
(`../otsci/01-desktop`, `../otsci/03-session`) unchanged, and the Jupyter and
netboot layers install the pi-gen stages' `files/` trees, so both builds share
one copy of them during the spike. The system, Jupyter and netboot steps are
rewritten: the Jupyter one to use uv, the others because rpi-image-gen
generates `cmdline.txt` and `config.txt` from per-layer fragments
(`layer/*.d/for/linux-base/cmdline.d/`, `.../config.txt.d/`) instead of
shipping files to edit.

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
- **dracut** builds the initramfs, not initramfs-tools: its `nfs` and
  `network-manager` modules mount the root over NFSv4 (read-only) and its
  `overlay-root` module (`rootovl`) puts a RAM overlay on top. That replaces
  overlayroot and pi-gen's `zz-nfs4` initramfs hook. rpi-image-gen builds the
  initramfs (`customize60-dracut`, generic, Pi 5 kernel only); we only add
  `/etc/dracut.conf.d/50-otsci.conf`. `systemd.volatile=overlay` was the first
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
| Netboot root filesystem | 2.8 GB, 945 packages | 5.6 GB, 1659 packages |
| Netboot tarball (zstd) | 1.0 GB | — |
| SD/USB image | 4.7 GB raw (3.6 GB allocated); 2.8 GB rootfs, 938 packages | — |

Tests (shared `../otsci/tests`): spec SD 72 passed, 6 skipped (netboot-only), netboot 76 passed, 2 skipped; boot
(nspawn, SD rootfs) 37 passed. Netboot is checked by the spec tests and by
inspecting the initramfs (NFS, NetworkManager and overlay present) and
`cmdline.txt`; it has **not** been booted on a Pi yet.

## Open decisions

Simplifications the spike suggests, not made yet:

1. ~~**One browser.**~~ Done: Chromium only.
2. ~~**dracut instead of initramfs-tools + overlayroot.**~~ Done (netboot).
3. **One root filesystem for SD and netboot.** They differ only in the kernel
   command line and where users come from (local `science` vs LDAP); a single
   build with both could serve both.
4. **The `science` password** fails rpi-image-gen's password policy, so the SD
   config carries its hash (`config/otsci-sd.yaml`). Fine for a lab kiosk
   account, but it is a choice.
5. **NFS export path** is now `/srv/otsci/netboot`; the server's exports would
   need to match (or set `nfs_path`).
6. **Pi 5 only** (16 KiB ext4 blocks on the SD image); fine while the labs are
   all Pi 5s.
7. **Desktop is `rpd-wayland-core`** plus the screenshot tool: no
   rpd-applications/developer/utilities/graphics bundles. Anything students
   miss gets added to `layer/otsci-desktop.yaml`.
