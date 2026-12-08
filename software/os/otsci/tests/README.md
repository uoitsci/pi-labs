# OTSCI Image Test Suite

Three tiers. The first two run on any build host with no hardware; run them
from `software/os`:

```bash
make spec        # Tier 1: unit tests + static checks on the built rootfs trees
make boot-test   # Tier 2: boot the standalone rootfs with systemd-nspawn
make trace       # which files the booted system actually opens
```

(`make container-spec` etc. on macOS; see `software/os/docs/building.md`.)

## Tier 1: Spec Tests (`spec/`)

Fast file-based validation of a rootfs: boot config, packages, pip packages,
JupyterLab launcher, sudoers/environment, keyboard, localization (including a
scan of every config file for UK defaults), desktop, EEPROM, netboot.

## Tier 2: Boot Tests (`boot/`)

Boot the standalone rootfs in a container and test the running system: login
environment and locale, timezone, Canadian dictionary, the labwc desktop
session (with a screenshot in `artifacts/`), greeter keyboard, JupyterLab with
both kernels, and Labs 01 and 10 executed end to end.
`test_power_cut.py` pulls the plug mid-session (SIGKILL of the whole guest),
boots the same disk again and checks the student gets back in: JupyterLab
reopens, notebooks intact or repaired, browser and cache in RAM despite stale
locks left on the home.

## Tier 3: Hardware Tests (`functional/`, `run_full_test.py`) - UNFINISHED

**Incomplete and never run against real hardware.** Kept as a starting point
for hardware-in-the-loop testing (PiKVM, PoE power control, UART, HDMI
capture). Expect to debug it before trusting a result. Most of what it checks
is now covered by the boot tests above.

### Planned checks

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
