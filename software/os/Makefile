# OTU Science Raspberry Pi OS image build (pi-gen, arm64)
#
#   make standalone      SD card image          -> pi-gen/deploy/image_*-otsci.img.xz
#   make netboot         NFS root for lab Pis   -> pi-gen/work/otsci-netboot/piserver/rootfs/
#   make all             both
#   make spec            static tests against the built rootfs trees
#   make boot-test       boot the standalone rootfs (systemd-nspawn) and test the
#                        running system: localization, desktop, JupyterLab, labs
#   make trace           list every file the booted image opens (after upstream updates)
#
# Stages 0-4 (upstream Raspberry Pi OS desktop) are a cached base: once
# pi-gen/work/otsci/stage4 exists, later builds skip them and only re-run our
# stages (otsci + standalone/piserver), which always start from a clean copy.
#   make prune           drop stage0-3 rootfs trees, keep stage4 (saves disk)
#   make clean-base      drop the base so the next build refreshes it from the archive
#   make clean           drop everything
#
# On macOS/arm64, run any target in a container (native arm64, ~15 min full build):
#   make container-image     once (needs a rootful Podman machine, see docs/building.md)
#   make container-all       / container-standalone / container-netboot / container-spec ...
#   make container-fetch     copy the image out of the deploy volume into ./deploy/
#
# pi-gen is upstream RPi-Distro/pi-gen (arm64 branch). patches/*.patch are
# applied to it before every build (idempotent).

SHELL := /bin/bash
OS_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
PI_GEN ?= $(OS_DIR)/pi-gen
SUDO ?= sudo

ifeq ($(wildcard $(PI_GEN)/build.sh),)
$(error PI_GEN=$(PI_GEN) is not a pi-gen checkout (git submodule update --init?))
endif

WORK := $(PI_GEN)/work
SA := $(WORK)/otsci
NB := $(WORK)/otsci-netboot
BASE_STAGES := stage0 stage1 stage2 stage3 stage4
PATCHES := $(sort $(wildcard $(OS_DIR)/patches/pi-gen-*.patch))

# build.sh records the pi-gen commit; git may be unavailable inside the container
GIT_HASH ?= $(shell git -C $(PI_GEN) rev-parse HEAD 2>/dev/null || echo unknown)
export GIT_HASH

# Run build.sh with stages 0-4 skipped iff $(1)/stage4 exists; always remove SKIP files after
define run_build
	@if [ -d "$(1)/stage4/rootfs" ]; then \
		echo "=== Reusing base stages 0-4 from $(1)"; \
		for s in $(BASE_STAGES); do touch "$(PI_GEN)/$$s/SKIP"; done; \
	fi; \
	cd "$(PI_GEN)" && $(if $(SUDO),$(SUDO) --preserve-env=GIT_HASH) ./build.sh -c "$(OS_DIR)/$(2)"; rc=$$?; \
	rm -f $(foreach s,$(BASE_STAGES),"$(PI_GEN)/$(s)/SKIP"); \
	exit $$rc
endef

.PHONY: help all standalone netboot spec boot-test trace prepare prune clean-base clean \
	container-image container-fetch

help:
	@sed -n '2,24p' $(MAKEFILE_LIST) | sed 's/^# \{0,1\}//'

all: standalone netboot

# Apply our pi-gen patches (skipping ones already applied); never export
# upstream's Lite/Desktop images, which we don't use.
prepare:
	@for p in $(PATCHES); do \
		if patch -d "$(PI_GEN)" -p1 -R -s -f --dry-run < "$$p" >/dev/null 2>&1; then \
			echo "  pi-gen patch already applied: $$(basename $$p)"; \
		else \
			echo "  applying pi-gen patch: $$(basename $$p)"; \
			patch -d "$(PI_GEN)" -p1 -N -s < "$$p" || exit 1; \
		fi; \
	done
	@touch "$(PI_GEN)/stage2/SKIP_IMAGES" "$(PI_GEN)/stage4/SKIP_IMAGES"

standalone: prepare
	@echo "=== Standalone SD card image"
	$(SUDO) rm -rf "$(SA)/otsci" "$(SA)/standalone" "$(SA)/export-image"
	$(call run_build,$(SA),config-otsci)
	@ls -t "$(PI_GEN)"/deploy/*-otsci.img.xz | head -1

# Reuse the standalone build's stage4 (reflink copy: near-free on XFS/Btrfs)
netboot: prepare
	@echo "=== Netboot NFS root"
	@if [ -d "$(SA)/stage4/rootfs" ] && [ ! "$(NB)/.stage4-copied" -nt "$(SA)/stage4/rootfs" ]; then \
		echo "  copying base stage4 from standalone build"; \
		$(SUDO) mkdir -p "$(NB)" && $(SUDO) rm -rf "$(NB)/stage4" && \
		$(SUDO) cp -a --reflink=auto "$(SA)/stage4" "$(NB)/stage4" && \
		$(SUDO) touch "$(NB)/.stage4-copied"; \
	fi
	$(SUDO) rm -rf "$(NB)/otsci" "$(NB)/piserver"
	$(call run_build,$(NB),config-otsci-netboot)
	@echo "NFS root: $(NB)/piserver/rootfs"

spec:
	@bash "$(OS_DIR)/lib/tests/test-conf.sh" | tail -1
	@cd "$(OS_DIR)/otsci/tests" && python3 -m pytest unit -p no:cacheprovider -q
	@for r in "$(SA)/standalone/rootfs" "$(NB)/piserver/rootfs"; do \
		[ -d "$$r" ] || continue; echo "=== spec tests: $$r"; \
		(cd "$(OS_DIR)/otsci/tests" && python3 -m pytest spec --rootfs-path="$$r" -p no:cacheprovider -q) || rc=1; \
	done; exit $${rc:-0}

# Needs root, systemd-nspawn and an arm64 host (or qemu-user binfmt).
# Screenshots and the guest journal go to otsci/tests/artifacts/.
boot-test:
	cd "$(OS_DIR)/otsci/tests" && $(SUDO) python3 -m pytest boot -p no:cacheprovider -q -rfEs \
		--boot-rootfs="$(SA)/standalone/rootfs" --artifacts="$(OS_DIR)/otsci/tests/artifacts"

# Every file the image opens during boot, login, desktop and JupyterLab
trace:
	mkdir -p "$(OS_DIR)/otsci/tests/artifacts"
	cd "$(OS_DIR)/otsci/tests" && $(SUDO) python3 -m boot.trace_files \
		"$(SA)/standalone/rootfs" "$(OS_DIR)/otsci/tests/artifacts/opened-files.txt"

prune:
	@[ -d "$(SA)/stage4/rootfs" ] || [ -d "$(NB)/stage4/rootfs" ] || { echo "no stage4 to keep"; exit 1; }
	$(SUDO) rm -rf $(foreach s,stage0 stage1 stage2 stage3,"$(SA)/$(s)" "$(NB)/$(s)")

clean-base:
	$(SUDO) rm -rf $(foreach s,$(BASE_STAGES),"$(SA)/$(s)" "$(NB)/$(s)")

clean:
	$(SUDO) rm -rf "$(SA)" "$(NB)"

# ---- Container builds (Podman; set CONTAINER=docker to try Docker) ----------
CONTAINER ?= podman
CONTAINER_IMAGE ?= otsci-pigen
VOL_PREFIX ?= otsci-pigen
CONTAINER_RUN = $(CONTAINER) run --rm --privileged \
	-v "$(OS_DIR)":/os \
	-v $(VOL_PREFIX)-work:/os/pi-gen/work \
	-v $(VOL_PREFIX)-deploy:/os/pi-gen/deploy \
	$(CONTAINER_IMAGE)

container-image:
	$(CONTAINER) build -t $(CONTAINER_IMAGE) "$(OS_DIR)/container"

container-%:
	$(CONTAINER_RUN) make -C /os SUDO= GIT_HASH=$(GIT_HASH) $*

container-fetch:
	mkdir -p "$(OS_DIR)/deploy"
	$(CONTAINER_RUN) sh -c 'cp -v pi-gen/deploy/*.img.xz /os/deploy/'
