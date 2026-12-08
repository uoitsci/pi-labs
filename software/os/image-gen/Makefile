# OTU Science image built with rpi-image-gen (spike; pi-gen build is ../Makefile)
#
#   make sd              SD card / USB image   -> $(WORK)/sd/image-otsci-*/otsci.img
#   make netboot         NFS root tarball      -> $(WORK)/netboot/image-otsci-netboot-*/
#   make all             both
#   make spec            spec tests (../otsci/tests) against both root filesystems
#   make boot-test       boot the SD rootfs (systemd-nspawn) and test the running system
#   make smoke           stock rpi-image-gen minbase image (toolchain check)
#
# Each build starts from scratch (mmdebstrap); downloads are shared by all builds:
# .debs in $(WORK)/apt-cache, pip and tool sources in $(WORK)/cache.
#
# On macOS/arm64 run targets in the container (rootful Podman machine, see
# ../docs/building.md):
#   make container-image     once
#   make container-<target>  e.g. container-smoke

SHELL := /bin/bash
HERE := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
OS_DIR := $(abspath $(HERE)/..)
RIG := $(OS_DIR)/rpi-image-gen
WORK ?= /work

ifeq ($(wildcard $(RIG)/rpi-image-gen),)
$(error $(RIG) is not an rpi-image-gen checkout (git submodule update --init?))
endif

APT_CACHE := $(WORK)/apt-cache

# $(1): config name, $(2): build dir under $(WORK)
# TMPDIR on the work filesystem: genimage copies the whole rootfs there, which
# is a near-free reflink on the same XFS/Btrfs volume.
define rig_build
	mkdir -p "$(WORK)/$(2)" "$(APT_CACHE)" "$(WORK)/tmp"
	cd "$(RIG)" && TMPDIR="$(WORK)/tmp" ./rpi-image-gen build -S "$(HERE)" -c "$(HERE)/config/$(1).yaml" \
		-B "$(WORK)/$(2)" -- IGconf_sys_apt_cachedir="$(APT_CACHE)" IGconf_sys_cachedir="$(WORK)/cache"
endef

.PHONY: help all sd netboot spec boot-test smoke container-image

help:
	@sed -n '2,16p' $(MAKEFILE_LIST) | sed 's/^# \{0,1\}//'

all: sd netboot

sd:
	$(call rig_build,otsci-sd,sd)

netboot:
	$(call rig_build,otsci-netboot,netboot)

spec:
	@bash "$(OS_DIR)/lib/tests/test-conf.sh" | tail -1
	@for b in sd netboot; do \
		r=$$(ls -d $(WORK)/$$b/chroot-*/filesystem 2>/dev/null | head -1); \
		[ -n "$$r" ] || continue; echo "=== spec tests: $$b ($$r)"; \
		(cd "$(OS_DIR)/otsci/tests" && python3 -m pytest spec --rootfs-path="$$r" -p no:cacheprovider -q) || rc=1; \
	done; exit $${rc:-0}

# Boot the SD image's rootfs (systemd-nspawn) and test the running system
boot-test:
	r=$$(ls -d $(WORK)/sd/chroot-*/filesystem | head -1) && \
	cd "$(OS_DIR)/otsci/tests" && python3 -m pytest boot -p no:cacheprovider -q -rfEs \
		--boot-rootfs="$$r" --artifacts="$(OS_DIR)/otsci/tests/artifacts"

smoke:
	mkdir -p $(WORK)/smoke
	cd $(RIG) && ./rpi-image-gen build -c config/trixie-minbase.yaml -B $(WORK)/smoke

# ---- Container (Podman) ---------------------------------------------------------
CONTAINER ?= podman
CONTAINER_IMAGE ?= otsci-rig
VOL ?= otsci-rig-work
# --hostname: the image's own (its /etc/hosts maps it), so package scripts that look
# up the build host's name inside the chroot don't wait on DNS timeouts
# --dns: uv is a static musl binary, and musl's resolver gets no answers from the
# Podman VM's DNS forwarder (192.168.127.1); override if public DNS is blocked.
CONTAINER_DNS ?= 1.1.1.1
CONTAINER_RUN = $(CONTAINER) run --rm --privileged --hostname otsci --dns $(CONTAINER_DNS) \
	-v "$(OS_DIR)":/os \
	-v $(VOL):/work \
	$(CONTAINER_IMAGE)

container-image:
	$(CONTAINER) build -t $(CONTAINER_IMAGE) "$(HERE)/container"

container-%:
	$(CONTAINER_RUN) make -C /os/image-gen $*
