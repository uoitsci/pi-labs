"""Pytest configuration and fixtures for OTSCI functional tests."""
import os
import subprocess
from pathlib import Path
from typing import Optional

import pytest

from lib.boot_monitor import BootMonitor
from lib.hdmi_capture import HDMICapture
from lib.poe_control import AvayaPoESNMP
from lib.uart_monitor import UARTMonitor
from lib.usb_hid import RemoteHID
from lib.pikvm import PiKVM, PiKVMPowerController


def pytest_addoption(parser):
    """Add command-line options for functional tests."""
    parser.addoption("--test-pi-ip", action="store", help="IP address of the test Pi")
    parser.addoption("--test-pi-user", action="store", default="science", help="SSH username")
    parser.addoption("--boot-log", action="store", help="Path to pre-captured boot log file")
    parser.addoption("--uart-device", action="store", default="/dev/ttyACM0", help="UART device")
    parser.addoption("--hdmi-device", action="store", default="/dev/video0", help="HDMI capture device")
    parser.addoption("--poe-switch", action="store", help="PoE switch hostname")
    parser.addoption("--poe-port", action="store", help="PoE switch port (e.g., 1/12)")
    parser.addoption("--poe-community", action="store", default="private", help="SNMP community")
    parser.addoption("--hid-host", action="store", help="Pi Zero HID gadget hostname")
    parser.addoption("--hid-user", action="store", default="pi", help="Pi Zero SSH username")
    # PiKVM options (replaces hdmi-device + hid-host)
    parser.addoption("--pikvm-host", action="store", help="PiKVM hostname/IP")
    parser.addoption("--pikvm-user", action="store", default="admin", help="PiKVM username")
    parser.addoption("--pikvm-pass", action="store", default=None,
                     help="PiKVM password (prefer the PIKVM_PASS environment variable)")


@pytest.fixture(scope="session")
def test_pi_ip(request) -> str:
    """Get test Pi IP address."""
    ip = request.config.getoption("--test-pi-ip") or os.environ.get("TEST_PI_IP")
    if not ip:
        pytest.skip("No test Pi IP provided. Use --test-pi-ip or TEST_PI_IP")
    return ip


@pytest.fixture(scope="session")
def test_pi_user(request) -> str:
    """Get test Pi SSH username."""
    return request.config.getoption("--test-pi-user")


@pytest.fixture(scope="session")
def boot_log_path(request) -> Optional[Path]:
    """Get path to boot log file if provided."""
    path = request.config.getoption("--boot-log")
    if path:
        return Path(path)
    return None


@pytest.fixture(scope="session")
def boot_log(boot_log_path) -> Optional[str]:
    """Get boot log contents if available."""
    if boot_log_path and boot_log_path.exists():
        return boot_log_path.read_text()
    return None


@pytest.fixture(scope="session")
def uart_device(request) -> str:
    """Get UART device path."""
    return request.config.getoption("--uart-device")


@pytest.fixture(scope="session")
def hdmi_device(request) -> str:
    """Get HDMI capture device path."""
    return request.config.getoption("--hdmi-device")


@pytest.fixture(scope="session")
def uart_monitor(uart_device) -> Optional[UARTMonitor]:
    """Get UART monitor if device exists."""
    if Path(uart_device).exists():
        return UARTMonitor(uart_device)
    return None


@pytest.fixture(scope="session")
def hdmi_capture(hdmi_device) -> Optional[HDMICapture]:
    """Get HDMI capture if device exists."""
    if Path(hdmi_device).exists():
        return HDMICapture(hdmi_device)
    return None


@pytest.fixture(scope="session")
def poe_controller(request) -> Optional[AvayaPoESNMP]:
    """Get PoE controller if configured."""
    switch = request.config.getoption("--poe-switch") or os.environ.get("POE_SWITCH")
    port = request.config.getoption("--poe-port") or os.environ.get("POE_PORT")
    community = request.config.getoption("--poe-community")

    if switch and port:
        return AvayaPoESNMP(switch, port, community)
    return None


@pytest.fixture(scope="session")
def boot_monitor(uart_monitor, test_pi_ip) -> Optional[BootMonitor]:
    """Get boot monitor if UART available."""
    if uart_monitor:
        return BootMonitor(uart_monitor, test_pi_ip)
    return None


@pytest.fixture(scope="session")
def remote_hid(request) -> Optional[RemoteHID]:
    """Get remote HID controller if configured."""
    host = request.config.getoption("--hid-host") or os.environ.get("HID_HOST")
    user = request.config.getoption("--hid-user")

    if host:
        return RemoteHID(host, user)
    return None


class SSHRunner:
    """Run commands on test Pi via SSH."""

    def __init__(self, host: str, user: str):
        self.host = host
        self.user = user

    def run(self, command: str, timeout: int = 30) -> subprocess.CompletedProcess:
        """Run command via SSH.

        Args:
            command: Command to execute
            timeout: Timeout in seconds

        Returns:
            CompletedProcess with stdout, stderr, returncode
        """
        cmd = [
            "ssh",
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            "-o",
            f"ConnectTimeout={timeout}",
            f"{self.user}@{self.host}",
            command,
        ]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


@pytest.fixture(scope="session")
def ssh(test_pi_ip, test_pi_user) -> SSHRunner:
    """Get SSH runner for test Pi."""
    return SSHRunner(test_pi_ip, test_pi_user)


@pytest.fixture(scope="session")
def pikvm(request) -> Optional[PiKVM]:
    """Get PiKVM client if configured.

    PiKVM provides HDMI capture + HID in one device.
    """
    host = request.config.getoption("--pikvm-host") or os.environ.get("PIKVM_HOST")
    if not host:
        return None

    user = request.config.getoption("--pikvm-user")
    password = request.config.getoption("--pikvm-pass") or os.environ.get("PIKVM_PASS", "admin")

    # PIKVM_CA: path of the PiKVM's certificate; without it TLS isn't verified
    return PiKVM(host, user, password, verify_ssl=os.environ.get("PIKVM_CA") or False)


@pytest.fixture(scope="session")
def pikvm_power(pikvm, poe_controller) -> Optional[PiKVMPowerController]:
    """Get PiKVM power controller.

    Uses PoE SNMP as fallback if configured.
    """
    if not pikvm:
        return None

    snmp_fallback = None
    if poe_controller:
        snmp_fallback = (poe_controller.host, poe_controller.port_index, poe_controller.community)

    return PiKVMPowerController(pikvm, snmp_fallback=snmp_fallback)
