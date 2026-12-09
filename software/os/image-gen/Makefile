# OTU Science image built with rpi-image-gen (spike; pi-gen build is ../Makefile)
#
#   make sd              SD card / USB image   -> $(WORK)/sd/image-otsci-*/otsci.img
#   make netboot         NFS root tarball      -> $(WORK)/netboot/image-otsci-netboot-*/
#   make all             both
#   make spec            spec tests (../otsci/tests) against both root filesystems
#   make boot-test       boot the SD rootfs (systemd-nspawn) and test the running system
#   make smoke           stock rpi-image-gen minbase image (toolchain check)
#   make mutate          mutation tests: is each layer mod still needed and tested?
#                        MUTANTS="a b" for some, MUTATE_OPTS=-l to list (mutate/run.sh)
#   make prune           delete all but the newest build in each build dir
#
# Each build starts from scratch (mmdebstrap); downloads are shared by all builds:
# .debs in $(WORK)/apt-cache, uv and tool sources in $(WORK)/cache. A build
# deletes the older dated outputs next to it (an SD build is ~16 GB).
#
# On macOS/arm64 run targets in the container (rootful Podman machine, see
# ../docs/building.md):
#   make container-image     once
#   make container-<target>  e.g. container-smoke; then trims the VM's disk so
#                            the Mac gets back what the build deleted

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
	$(call prune_dir,$(2))
endef

# $(1): build dir under $(WORK): keep only the newest of each dated output
define prune_dir
	cd "$(WORK)/$(1)" && for p in chroot- deploy- image-; do \
		ls -d $$p* 2>/dev/null | sort | head -n -1 | xargs -r rm -rf; done
endef

.PHONY: help all sd netboot spec boot-test smoke mutate prune container-image vm-trim

help:
	@sed -n '2,22p' $(MAKEFILE_LIST) | sed 's/^# \{0,1\}//'

all: sd netboot

sd:
	$(call rig_build,otsci-sd,sd)

netboot:
	$(call rig_build,otsci-netboot,netboot)

spec:
	@bash "$(OS_DIR)/lib/tests/test-conf.sh" | tail -1
	@for b in sd netboot; do \
		r=$$(ls -d $(WORK)/$$b/chroot-*/filesystem 2>/dev/null | tail -1); \
		[ -n "$$r" ] || continue; echo "=== spec tests: $$b ($$r)"; \
		(cd "$(OS_DIR)/otsci/tests" && python3 -m pytest spec --rootfs-path="$$r" -p no:cacheprovider -q) || rc=1; \
	done; exit $${rc:-0}

# Boot the SD image's rootfs (systemd-nspawn) and test the running system
# (the newest build: chroot-<date> sorts by date)
boot-test:
	r=$$(ls -d $(WORK)/sd/chroot-*/filesystem | tail -1) && \
	cd "$(OS_DIR)/otsci/tests" && python3 -m pytest boot -p no:cacheprovider -q -rfEs \
		--boot-rootfs="$$r" --artifacts="$(OS_DIR)/otsci/tests/artifacts"

smoke:
	mkdir -p $(WORK)/smoke
	cd $(RIG) && ./rpi-image-gen build -c config/trixie-minbase.yaml -B $(WORK)/smoke
	$(call prune_dir,smoke)

mutate:
	bash "$(HERE)/mutate/run.sh" $(MUTATE_OPTS) $(MUTANTS)

prune:
	for d in sd netboot smoke; do [ -d "$(WORK)/$$d" ] && ( $(call prune_dir,$$d) ); done; true
	df -h "$(WORK)" | tail -1

# ---- Container (Podman) ---------------------------------------------------------
CONTAINER ?= podman
CONTAINER_IMAGE ?= otsci-rig
VOL ?= otsci-rig-work
# --hostname: the image's own (its /etc/hosts maps it), so package scripts that look
# up the build host's name inside the chroot don't wait on DNS timeouts
CONTAINER_RUN = $(CONTAINER) run --rm --privileged --hostname otsci \
	-v "$(OS_DIR)":/os \
	-v $(VOL):/work \
	$(CONTAINER_IMAGE)

container-image:
	$(CONTAINER) build -t $(CONTAINER_IMAGE) "$(HERE)/container"

# The Podman machine's disk is a sparse file on the Mac: deleted files only go
# back to the Mac once the VM trims them
MACHINE ?= pigen

container-%:
	$(CONTAINER_RUN) make -C /os/image-gen $* MUTANTS="$(MUTANTS)" MUTATE_OPTS="$(MUTATE_OPTS)"; \
		rc=$$?; $(MAKE) -s vm-trim; exit $$rc

vm-trim:
	-@$(CONTAINER) machine ssh $(MACHINE) sudo fstrim /var 2>/dev/null
