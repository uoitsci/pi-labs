"""Boot state machine for monitoring Pi boot progress."""
import socket
import time
from enum import Enum
from typing import Optional

from .uart_monitor import UARTMonitor


class BootState(Enum):
    """Boot progress states."""

    POWERED_OFF = "powered_off"
    BOOTLOADER = "bootloader"  # UART shows bootloader messages
    KERNEL_LOADING = "kernel_loading"  # "Starting kernel..."
    KERNEL_RUNNING = "kernel_running"  # Kernel messages flowing
    SYSTEMD_INIT = "systemd_init"  # systemd starting services
    LOGIN_PROMPT = "login_prompt"  # Console login available
    SSH_READY = "ssh_ready"  # SSH accepting connections
    DESKTOP_READY = "desktop_ready"  # Desktop environment loaded


class BootMonitor:
    """State machine for monitoring boot progress.

    Combines UART monitoring with network probing to track
    boot state of a Raspberry Pi.
    """

    # Patterns to detect boot states from UART
    STATE_PATTERNS = {
        BootState.BOOTLOADER: r"(start4|bootloader|BOOT)",
        BootState.KERNEL_LOADING: r"Starting kernel",
        BootState.KERNEL_RUNNING: r"\[\s*\d+\.\d+\]",  # Kernel timestamp
        BootState.SYSTEMD_INIT: r"systemd\[\d+\]:|Reached target|Started",
        BootState.LOGIN_PROMPT: r"login:|raspberry",
    }

    def __init__(self, uart: UARTMonitor, test_pi_ip: str, ssh_port: int = 22):
        """Initialize boot monitor.

        Args:
            uart: UART monitor instance
            test_pi_ip: IP address of the test Pi
            ssh_port: SSH port number
        """
        self.uart = uart
        self.ip = test_pi_ip
        self.ssh_port = ssh_port
        self.state = BootState.POWERED_OFF
        self._boot_start_time: Optional[float] = None
        self._boot_end_time: Optional[float] = None

    def reset(self) -> None:
        """Reset state for new boot cycle."""
        self.state = BootState.POWERED_OFF
        self._boot_start_time = None
        self._boot_end_time = None

    def mark_boot_start(self) -> None:
        """Mark the start of boot (call after power on)."""
        self._boot_start_time = time.time()
        self.state = BootState.BOOTLOADER

    @property
    def boot_duration(self) -> Optional[float]:
        """Get boot duration in seconds.

        Returns:
            Boot duration or None if not yet complete
        """
        if self._boot_start_time is None:
            return None
        end = self._boot_end_time or time.time()
        return end - self._boot_start_time

    def _check_ssh(self) -> bool:
        """Check if SSH port is accepting connections.

        Returns:
            True if SSH is ready
        """
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex((self.ip, self.ssh_port))
            sock.close()
            return result == 0
        except Exception:
            return False

    def _update_state_from_uart(self) -> None:
        """Update state based on UART patterns."""
        log_lines = self.uart.get_log_lines()

        # Check patterns in order of boot progression
        for state in [
            BootState.BOOTLOADER,
            BootState.KERNEL_LOADING,
            BootState.KERNEL_RUNNING,
            BootState.SYSTEMD_INIT,
            BootState.LOGIN_PROMPT,
        ]:
            if state.value <= self.state.value:
                continue  # Already past this state

            pattern = self.STATE_PATTERNS.get(state)
            if pattern:
                import re

                for line in log_lines:
                    if re.search(pattern, line, re.IGNORECASE):
                        self.state = state
                        break

    def wait_for_state(self, target_state: BootState, timeout: float = 180) -> bool:
        """Wait for boot to reach target state.

        Args:
            target_state: State to wait for
            timeout: Maximum seconds to wait

        Returns:
            True if target state reached, False if timeout
        """
        start = time.time()

        while time.time() - start < timeout:
            # Update state from UART
            self._update_state_from_uart()

            # Special handling for SSH_READY - check network
            if target_state == BootState.SSH_READY:
                if self._check_ssh():
                    self.state = BootState.SSH_READY
                    self._boot_end_time = time.time()
                    return True

            # Check if we've reached the target
            if self.state.value >= target_state.value:
                if target_state != BootState.SSH_READY:
                    self._boot_end_time = time.time()
                return True

            time.sleep(0.5)

        return False

    def is_ssh_ready(self) -> bool:
        """Check if SSH is accepting connections.

        Returns:
            True if SSH is ready
        """
        return self._check_ssh()

    def wait_for_ssh(self, timeout: float = 180) -> bool:
        """Wait for SSH to become available.

        Args:
            timeout: Maximum seconds to wait

        Returns:
            True if SSH became available, False if timeout
        """
        return self.wait_for_state(BootState.SSH_READY, timeout)

    def get_state_name(self) -> str:
        """Get current state name.

        Returns:
            Current state as string
        """
        return self.state.value
