#!/bin/bash
# run-pigen-stage.sh ROOTFS STAGE_DIR: run one of our pi-gen stage directories
# (e.g. ../otsci/01-desktop) against an rpi-image-gen rootfs, the way pi-gen
# would, so both builds share the same scripts and files:
#   NN-run.sh         on the build host, from the stage dir, with ROOTFS_DIR set
#   NN-run-chroot.sh  inside the rootfs
# NN-packages files are not read: list those packages in the layer's YAML.
set -eu
ROOTFS=$1
STAGE=$(cd "$2" && pwd)
OS_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)

export ROOTFS_DIR=$ROOTFS OS_DIR
# pi-gen settings our stage scripts read
export FIRST_USER_NAME=${IGconf_device_user1:-science}

for nn in $(cd "$STAGE" && ls [0-9][0-9]-run*.sh | cut -c1-2 | sort -u); do
  for script in "$STAGE/$nn-run.sh" "$STAGE/$nn-run-chroot.sh"; do
    [ -f "$script" ] || continue
    echo "run-pigen-stage: ${STAGE##*/}/${script##*/}"
    case $script in
        *-run-chroot.sh)
            chroot "$ROOTFS" env FIRST_USER_NAME="$FIRST_USER_NAME" bash -e < "$script" ;;
        *)
            (cd "$STAGE" && bash -e "$script") ;;
    esac
  done
done
