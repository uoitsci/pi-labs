# OTSCI Image Test Suite

Two-tier testing for OTSCI Raspberry Pi images.

## Quick Start

```bash
# Install dependencies
cd otsci/tests
uv sync

# Run spec tests only (no hardware needed)
uv run pytest spec --rootfs-path=/path/to/rootfs -v

# Run functional tests (requires booted Pi)
uv run pytest functional --test-pi-ip=192.168.1.100 -v

# Full test suite with hardware
uv run ./run_full_test.py \
    --rootfs /path/to/rootfs \
    --test-pi-ip 192.168.1.100 \
    --poe-switch switch.local --poe-port 1/12 \
    --uart-device /dev/ttyACM0 \
    --hdmi-device /dev/video0 \
    --hid-host pizero.local
```

## Test Tiers

### Tier 1: Spec Tests (Pre-boot)

Fast file-based validation. No hardware required - just mount the rootfs.

- `test_boot_config.py` - cmdline.txt, config.txt, Plymouth
- `test_packages.py` - APT packages installed/removed
- `test_pip_packages.py` - Python packages
- `test_jupyterlab.py` - JupyterLab wrapper script
- `test_user_config.py` - sudoers, environment variables
- `test_keyboard.py` - Wayfire/labwc keyboard settings
- `test_desktop.py` - Wallpapers, greeter
- `test_eeprom.py` - EEPROM update files

### Tier 2: Functional Tests (Post-boot)

Hardware-in-the-loop testing. Requires booted Pi with SSH access.

- `test_boot_sequence.py` - Boot log analysis (UART)
- `test_i2c.py` - I2C bus functionality
- `test_jupyterlab.py` - JupyterLab starts correctly
- `test_python_imports.py` - Python packages import
- `test_desktop.py` - HDMI visual verification
- `test_keyboard.py` - Keyboard layout (HID + visual)

## Hardware Setup

For full testing capability:

| Component | Purpose |
|-----------|---------|
| Test Pi 5 | Device under test (network boot) |
| Avaya ERS 5600 | PoE power control via SNMP |
| Debug Probe | UART boot log capture |
| HDMI Capture | Visual verification |
| Pi Zero W | USB HID keyboard/mouse emulation |

### PoE Control

```bash
# Test SNMP power control
snmpset -v2c -c private switch-ip 1.3.6.1.2.1.105.1.1.1.3.1.12 i 2  # off
snmpset -v2c -c private switch-ip 1.3.6.1.2.1.105.1.1.1.3.1.12 i 1  # on
```

### Pi Zero HID Setup

Configure Pi Zero W as USB HID gadget - see `lib/usb_hid.py` docstring.

## Environment Variables

Alternative to command-line options:

```bash
export OTSCI_ROOTFS_PATH=/path/to/rootfs
export TEST_PI_IP=192.168.1.100
export POE_SWITCH=switch.local
export POE_PORT=1/12
export HID_HOST=pizero.local
```

## Claude Code Integration

Visual tests can use Claude Code for screenshot analysis:

```bash
# Requires Claude Code CLI
claude -p "Does this show Ontario Tech branding?" --files /tmp/desktop.png
```
