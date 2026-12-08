# Building the OTSCI images

Two outputs, both built with upstream [pi-gen](https://github.com/RPi-Distro/pi-gen)
(`arm64` branch, git submodule at `pi-gen/`) plus our stages:

| Output | Config | Stages | Result |
|--------|--------|--------|--------|
| SD card image | `config-otsci` | stage0-4, `otsci`, `standalone` | `pi-gen/deploy/image_<date>-otsci.img.xz` |
| Netboot root | `config-otsci-netboot` | stage0-4, `otsci`, `piserver` | `pi-gen/work/otsci-netboot/piserver/rootfs/` |

Everything goes through `make` in `software/os`:

```bash
make all          # standalone, then netboot (reuses the standalone base)
make standalone
make netboot
make spec         # spec tests against whichever rootfs trees exist
```

## How builds are cached

- **Stages 0-4** are upstream Raspberry Pi OS Desktop. They are built once and
  then reused: when `pi-gen/work/otsci/stage4` exists, `make` marks stages 0-4
  `SKIP`. Run `make clean-base` to rebuild them, for example to pick up archive
  updates.
- **`otsci`, `standalone` and `piserver`** always start from a fresh copy of
  stage4. They append to config files, so running them twice on the same rootfs
  would duplicate entries.
- **Netboot** copies the standalone build's stage4 instead of rebuilding it.
- **`make prune`** deletes stage0-3, which nothing reads once stage4 exists.
- **pip downloads and wheels** are cached in `pi-gen/work/pip-cache`.
  Pre-built wheels in `software/os/wheels/` are offered to pip if present.

### Disk usage: the reflink patch

pi-gen copies the previous stage's whole rootfs into each new stage with
`rsync`, so six stages hold about six full copies of a 4-5 GB system.
`patches/pi-gen-reflink-copy.patch` switches that copy to
`cp -ax --reflink=auto`. On a copy-on-write filesystem (XFS with `reflink=1`,
or Btrfs) the copy shares the data blocks with its source, and only files a
stage changes take new space. In testing, copying stage4 (4.4 GB) used 80 MB.
On ext4 the copy falls back to a plain copy and saves nothing.

Check the build host with `stat -f -c %T pi-gen/work`, which should print
`xfs` or `btrfs`. On XFS, `xfs_info <mountpoint> | grep reflink` should show
`reflink=1`.

`make prepare` applies every `patches/pi-gen-*.patch` and skips any patch that
is already applied. It runs before every build. It also creates `SKIP_IMAGES`
in stage2 and stage4, so upstream's Lite and Desktop images are not exported.
Patches in `patches/retired/` are kept for reference only and are not applied.

## Building on macOS (Apple Silicon) in a container

On an arm64 host pi-gen's chroot steps run natively, with no QEMU emulation.
A full build takes about 15 minutes, compared with about 95 on the x86 build
host.

```bash
# One-time: a rootful Podman VM. Its disk is XFS with reflink.
podman machine init --cpus 10 --memory 12288 --disk-size 120 --rootful pigen
podman machine start pigen
export CONTAINER_CONNECTION=pigen-root

make container-image          # Debian Trixie + pi-gen dependencies + make/pytest
make container-all            # any target works: container-standalone, container-spec, ...
make container-fetch          # copy the .img.xz from the deploy volume into ./deploy/
```

The repository is bind-mounted at `/os`. `pi-gen/work` and `pi-gen/deploy` are
Podman volumes (`otsci-pigen-work`, `otsci-pigen-deploy`), so builds run on a
Linux filesystem. To remove everything, run `podman machine rm -f pigen`.

Known issue: if `losetup` fails with `invalid minor device number '/dev/loop0 (lost)'`,
a loop device was created after the container started. Upstream's
`ensure_next_loopdev` does not handle that. Re-run the target in a fresh container.

## Updating pi-gen

```bash
git -C pi-gen fetch origin
git -C pi-gen checkout -- .          # drop the applied patch first
git -C pi-gen merge --ff-only origin/arm64
make prepare                         # check our patch still applies
make clean-base all spec
git add pi-gen                       # record the new submodule commit
```
