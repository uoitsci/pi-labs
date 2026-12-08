# OTSCI Image Test Suite Makefile

# Configuration - override with environment or make arguments
ROOTFS ?= $(shell echo $${OTSCI_ROOTFS_PATH:-../../pi-gen/work/otsci/otsci/rootfs})
TEST_PI_IP ?= $(shell echo $${TEST_PI_IP:-})
POE_SWITCH ?= $(shell echo $${POE_SWITCH:-})
POE_PORT ?= $(shell echo $${POE_PORT:-})
POE_COMMUNITY ?= private
UART_DEVICE ?= /dev/ttyACM0
HDMI_DEVICE ?= /dev/video0
HID_HOST ?= $(shell echo $${HID_HOST:-})
# PiKVM (replaces HDMI_DEVICE + HID_HOST)
PIKVM_HOST ?= $(shell echo $${PIKVM_HOST:-})
PIKVM_USER ?= admin
PIKVM_PASS ?= $(shell echo $${PIKVM_PASS:-admin})
# Credentials go to curl and pytest through the environment, never
# on a command line where other users could see them in ps (curl 8.3+ reads
# them with --variable).
export PIKVM_USER PIKVM_PASS
# PIKVM_CA=path/to/pikvm.crt verifies the PiKVM's self-signed certificate
PIKVM_CURL = curl -sS $(if $(PIKVM_CA),--cacert "$(PIKVM_CA)",-k) \
	--variable %PIKVM_USER --variable %PIKVM_PASS --expand-user '{{PIKVM_USER}}:{{PIKVM_PASS}}'

.PHONY: help setup spec functional full quick clean power-on power-off power-cycle

help:
	@echo "OTSCI Image Test Suite"
	@echo ""
	@echo "Usage:"
	@echo "  make setup          Install dependencies with uv"
	@echo "  make spec           Run spec tests (pre-boot, no hardware)"
	@echo "  make functional     Run functional tests (requires booted Pi)"
	@echo "  make full           Run full test suite with hardware"
	@echo "  make quick          Run quick tests only"
	@echo "  make power-on       Turn on PoE port"
	@echo "  make power-off      Turn off PoE port"
	@echo "  make power-cycle    Power cycle test Pi"
	@echo "  make pikvm-test     Test PiKVM connection"
	@echo "  make pikvm-screenshot  Capture screenshot via PiKVM"
	@echo "  make pikvm-type     Type text via PiKVM (TEXT=...)"
	@echo "  make clean          Remove cache files"
	@echo ""
	@echo "Configuration (set via environment or make VAR=value):"
	@echo "  ROOTFS=$(ROOTFS)"
	@echo "  TEST_PI_IP=$(TEST_PI_IP)"
	@echo "  PIKVM_HOST=$(PIKVM_HOST)"
	@echo "  POE_SWITCH=$(POE_SWITCH)"
	@echo "  POE_PORT=$(POE_PORT)"

setup:
	uv sync

# Tier 1: Spec tests (no hardware needed)
spec:
	@if [ ! -d "$(ROOTFS)" ]; then \
		echo "Error: ROOTFS not found: $(ROOTFS)"; \
		echo "Set ROOTFS=/path/to/rootfs or OTSCI_ROOTFS_PATH env var"; \
		exit 1; \
	fi
	uv run pytest spec --rootfs-path="$(ROOTFS)" -v

# Tier 2: Functional tests (requires booted Pi)
functional:
	@if [ -z "$(TEST_PI_IP)" ]; then \
		echo "Error: TEST_PI_IP not set"; \
		exit 1; \
	fi
	uv run pytest functional \
		--test-pi-ip="$(TEST_PI_IP)" \
		--uart-device="$(UART_DEVICE)" \
		--hdmi-device="$(HDMI_DEVICE)" \
		$(if $(HID_HOST),--hid-host="$(HID_HOST)") \
		-v

# Full test suite with hardware-in-the-loop
full:
	@if [ ! -d "$(ROOTFS)" ]; then \
		echo "Error: ROOTFS not found: $(ROOTFS)"; \
		exit 1; \
	fi
	@if [ -z "$(TEST_PI_IP)" ]; then \
		echo "Error: TEST_PI_IP not set"; \
		exit 1; \
	fi
	uv run ./run_full_test.py \
		--rootfs="$(ROOTFS)" \
		--test-pi-ip="$(TEST_PI_IP)" \
		$(if $(POE_SWITCH),--poe-switch="$(POE_SWITCH)") \
		$(if $(POE_PORT),--poe-port="$(POE_PORT)") \
		--poe-community="$(POE_COMMUNITY)" \
		--uart-device="$(UART_DEVICE)" \
		--hdmi-device="$(HDMI_DEVICE)" \
		$(if $(HID_HOST),--hid-host="$(HID_HOST)")

# Quick smoke tests
quick:
	@if [ ! -d "$(ROOTFS)" ]; then \
		echo "Error: ROOTFS not found: $(ROOTFS)"; \
		exit 1; \
	fi
	uv run pytest spec --rootfs-path="$(ROOTFS)" -v -m "not slow"
	@if [ -n "$(TEST_PI_IP)" ]; then \
		uv run pytest functional \
			--test-pi-ip="$(TEST_PI_IP)" \
			-v -m "not slow and not requires_hardware"; \
	fi

# PoE power control
power-on:
	@if [ -z "$(POE_SWITCH)" ] || [ -z "$(POE_PORT)" ]; then \
		echo "Error: POE_SWITCH and POE_PORT must be set"; \
		exit 1; \
	fi
	@PORT_OID=$$(echo "$(POE_PORT)" | tr '/' '.'); \
	snmpset -v2c -c "$(POE_COMMUNITY)" "$(POE_SWITCH)" \
		1.3.6.1.2.1.105.1.1.1.3.$$PORT_OID i 1
	@echo "PoE enabled on $(POE_PORT)"

power-off:
	@if [ -z "$(POE_SWITCH)" ] || [ -z "$(POE_PORT)" ]; then \
		echo "Error: POE_SWITCH and POE_PORT must be set"; \
		exit 1; \
	fi
	@PORT_OID=$$(echo "$(POE_PORT)" | tr '/' '.'); \
	snmpset -v2c -c "$(POE_COMMUNITY)" "$(POE_SWITCH)" \
		1.3.6.1.2.1.105.1.1.1.3.$$PORT_OID i 2
	@echo "PoE disabled on $(POE_PORT)"

power-cycle: power-off
	@echo "Waiting 5 seconds..."
	@sleep 5
	@$(MAKE) power-on

# Watch boot via UART
watch-boot:
	@if [ ! -c "$(UART_DEVICE)" ]; then \
		echo "Error: UART device not found: $(UART_DEVICE)"; \
		exit 1; \
	fi
	@echo "Watching $(UART_DEVICE) (Ctrl+C to exit)..."
	@screen $(UART_DEVICE) 115200 || picocom -b 115200 $(UART_DEVICE) || cat $(UART_DEVICE)

# Capture HDMI screenshot
screenshot:
	@if [ ! -c "$(HDMI_DEVICE)" ]; then \
		echo "Error: HDMI device not found: $(HDMI_DEVICE)"; \
		exit 1; \
	fi
	@OUTFILE="/tmp/otsci-screenshot-$$(date +%Y%m%d-%H%M%S).png"; \
	ffmpeg -f v4l2 -video_size 1920x1080 -i "$(HDMI_DEVICE)" -frames:v 1 -y "$$OUTFILE" 2>/dev/null; \
	echo "Screenshot saved: $$OUTFILE"

# SSH to test Pi
ssh:
	@if [ -z "$(TEST_PI_IP)" ]; then \
		echo "Error: TEST_PI_IP not set"; \
		exit 1; \
	fi
	ssh science@$(TEST_PI_IP)

clean:
	rm -rf __pycache__ .pytest_cache
	rm -rf spec/__pycache__ spec/.pytest_cache
	rm -rf functional/__pycache__ functional/.pytest_cache
	rm -rf functional/lib/__pycache__
	rm -rf spec/helpers/__pycache__
	rm -f /tmp/otsci-*.log /tmp/otsci-*.png

# Generate test report
report:
	@if [ ! -d "$(ROOTFS)" ]; then \
		echo "Error: ROOTFS not found: $(ROOTFS)"; \
		exit 1; \
	fi
	uv run pytest spec --rootfs-path="$(ROOTFS)" \
		--html=test-report.html --self-contained-html \
		-v || true
	@echo "Report saved: test-report.html"

# ========== PiKVM Commands ==========

pikvm-test:
	@if [ -z "$(PIKVM_HOST)" ]; then \
		echo "Error: PIKVM_HOST not set"; \
		exit 1; \
	fi
	@$(PIKVM_CURL) "https://$(PIKVM_HOST)/api/info" | python3 -m json.tool && echo "PiKVM OK"

pikvm-screenshot:
	@if [ -z "$(PIKVM_HOST)" ]; then \
		echo "Error: PIKVM_HOST not set"; \
		exit 1; \
	fi
	@OUTFILE="/tmp/otsci-pikvm-$$(date +%Y%m%d-%H%M%S).png"; \
	$(PIKVM_CURL) "https://$(PIKVM_HOST)/api/streamer/snapshot" -o "$$OUTFILE"; \
	echo "Screenshot saved: $$OUTFILE"

pikvm-type:
	@if [ -z "$(PIKVM_HOST)" ]; then \
		echo "Error: PIKVM_HOST not set"; \
		exit 1; \
	fi
	@if [ -z "$(TEXT)" ]; then \
		echo "Usage: make pikvm-type TEXT='hello world'"; \
		exit 1; \
	fi
	@$(PIKVM_CURL) -X POST -G --data-urlencode "text=$(TEXT)" "https://$(PIKVM_HOST)/api/hid/print"
	@echo "Typed: $(TEXT)"

pikvm-key:
	@if [ -z "$(PIKVM_HOST)" ]; then \
		echo "Error: PIKVM_HOST not set"; \
		exit 1; \
	fi
	@if [ -z "$(KEY)" ]; then \
		echo "Usage: make pikvm-key KEY=Enter"; \
		exit 1; \
	fi
	@$(PIKVM_CURL) -X POST -G --data-urlencode "key=$(KEY)" "https://$(PIKVM_HOST)/api/hid/events/send_key"
	@echo "Pressed: $(KEY)"

pikvm-power-cycle:
	@if [ -z "$(PIKVM_HOST)" ]; then \
		echo "Error: PIKVM_HOST not set"; \
		exit 1; \
	fi
	@echo "Power cycling via PiKVM ATX..."
	@$(PIKVM_CURL) -X POST "https://$(PIKVM_HOST)/api/atx/power?action=reset_hard"

# Full test with PiKVM
pikvm-full:
	@if [ ! -d "$(ROOTFS)" ]; then \
		echo "Error: ROOTFS not found: $(ROOTFS)"; \
		exit 1; \
	fi
	@if [ -z "$(TEST_PI_IP)" ]; then \
		echo "Error: TEST_PI_IP not set"; \
		exit 1; \
	fi
	@if [ -z "$(PIKVM_HOST)" ]; then \
		echo "Error: PIKVM_HOST not set"; \
		exit 1; \
	fi
	uv run pytest functional \
		--test-pi-ip="$(TEST_PI_IP)" \
		--pikvm-host="$(PIKVM_HOST)" \
		--pikvm-user="$(PIKVM_USER)" \
		$(if $(POE_SWITCH),--poe-switch="$(POE_SWITCH)") \
		$(if $(POE_PORT),--poe-port="$(POE_PORT)") \
		-v
