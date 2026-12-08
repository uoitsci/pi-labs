"""UART/serial monitor for boot log capture via debug probe."""
import re
import threading
import time
from typing import Optional

try:
    import serial

    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False


class UARTMonitor:
    """Monitor boot process via UART serial connection.

    Captures boot messages from a Raspberry Pi Debug Probe or
    USB-to-serial adapter connected to GPIO 14/15.
    """

    def __init__(self, device: str = "/dev/ttyACM0", baud: int = 115200):
        """Initialize UART monitor.

        Args:
            device: Serial device path (e.g., /dev/ttyACM0 for debug probe)
            baud: Baud rate (Pi default is 115200)
        """
        if not SERIAL_AVAILABLE:
            raise ImportError("pyserial is required. Install with: uv add pyserial")

        self.device = device
        self.baud = baud
        self._serial: Optional[serial.Serial] = None
        self._log: list[str] = []
        self._capture_thread: Optional[threading.Thread] = None
        self._stop_capture = threading.Event()
        self._lock = threading.Lock()

    def open(self) -> None:
        """Open the serial connection."""
        if self._serial is None or not self._serial.is_open:
            self._serial = serial.Serial(self.device, self.baud, timeout=1)

    def close(self) -> None:
        """Close the serial connection."""
        self.stop_capture()
        if self._serial and self._serial.is_open:
            self._serial.close()
            self._serial = None

    def start_capture(self) -> None:
        """Start background thread capturing UART output."""
        self.open()
        self._stop_capture.clear()
        with self._lock:
            self._log = []

        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()

    def stop_capture(self) -> None:
        """Stop the capture thread."""
        self._stop_capture.set()
        if self._capture_thread and self._capture_thread.is_alive():
            self._capture_thread.join(timeout=2)
        self._capture_thread = None

    def _capture_loop(self) -> None:
        """Background loop reading serial data."""
        while not self._stop_capture.is_set():
            try:
                if self._serial and self._serial.in_waiting:
                    line = self._serial.readline().decode("utf-8", errors="replace").rstrip()
                    if line:
                        with self._lock:
                            self._log.append(line)
                else:
                    time.sleep(0.01)
            except Exception:
                time.sleep(0.1)

    def wait_for_pattern(self, pattern: str, timeout: float = 120) -> bool:
        """Wait for a regex pattern to appear in boot output.

        Args:
            pattern: Regular expression to match
            timeout: Maximum seconds to wait

        Returns:
            True if pattern found, False if timeout
        """
        regex = re.compile(pattern)
        start = time.time()
        last_checked = 0

        while time.time() - start < timeout:
            with self._lock:
                # Only check new lines
                for line in self._log[last_checked:]:
                    if regex.search(line):
                        return True
                last_checked = len(self._log)
            time.sleep(0.1)

        return False

    def get_boot_log(self) -> str:
        """Return captured boot log as string.

        Returns:
            Full boot log with newlines
        """
        with self._lock:
            return "\n".join(self._log)

    def get_log_lines(self) -> list[str]:
        """Return captured boot log as list of lines.

        Returns:
            List of log lines
        """
        with self._lock:
            return self._log.copy()

    def check_for_errors(self) -> list[str]:
        """Scan log for kernel panics, failed services, etc.

        Returns:
            List of lines containing errors
        """
        error_patterns = [
            r"Kernel panic",
            r"Unable to mount root",
            r"Failed to start",
            r"\[FAILED\]",
            r"Out of memory",
            r"Segmentation fault",
            r"kernel BUG",
            r"RIP:",  # Kernel oops
        ]

        errors = []
        with self._lock:
            for line in self._log:
                for pattern in error_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        errors.append(line)
                        break

        return errors

    def __enter__(self):
        """Context manager entry."""
        self.start_capture()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
