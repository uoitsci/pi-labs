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
layer/otsci-desktop.yaml    Wayland desktop core, Firefox, Chromium
layer/otsci-jupyter.yaml    JupyterLab etc. (pip)
layer/otsci-session.yaml    power-cut hardening
layer/otsci-netboot.yaml    NFS root, overlayroot, LDAP, SSHFS homes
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
  terminal) with the Raspberry Pi theme, Firefox and Chromium.
- **Boot settings** are fragments, not edits:
  `layer/otsci-system.d/for/linux-base/cmdline.d/50-otsci` (`-quiet -splash`,
  HDMI mode), `.../config.txt.d/50-otsci` (I2C, no rainbow splash),
  `layer/otsci-netboot.d/for/rpi-boot-firmware/config.txt.d/60-otsci-netboot`.
- **SD/USB image** finds its root by label (`/dev/disk/by-slot/system`), so one
  image boots from an SD card or a USB drive. ext4 has 16 KiB blocks (the Pi 5
  kernel's page size): **Pi 5 only**.
- **Netboot** has no disk image: `image/netboot` puts
  `root=/dev/nfs nfsroot=<server>:<path>,vers=4.2 rw ip=dhcp` on the kernel
  command line and packs the root filesystem into a tarball for the server.
  The NFS path defaults to `/srv/otsci/netboot` (`config/otsci-netboot.yaml`);
  the server's `/etc/exports` must match.
- **Default browser** is set system-wide (`x-www-browser`,
  `/etc/xdg/mimeapps.list`), so LDAP users get Firefox too; raspi-config only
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
