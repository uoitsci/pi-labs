"""PiKVM API client for HDMI capture, HID control, and power management.

PiKVM v4 provides IP-KVM functionality with a REST API for automation.
This replaces separate HDMI capture, USB HID, and simplifies the test rig.

API docs: https://docs.pikvm.org/api/
"""
import base64
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin

import requests
from requests.auth import HTTPBasicAuth


class PiKVM:
    """PiKVM API client for automated testing.

    Provides HDMI capture, keyboard/mouse input, and optional power control
    through a single network device.
    """

    def __init__(
        self,
        host: str,
        username: str = "admin",
        password: str = "admin",
        https: bool = True,
        verify_ssl: bool | str = False,
    ):
        """Initialize PiKVM client.

        Args:
            host: PiKVM hostname or IP
            username: API username (default: admin)
            password: API password (default: admin)
            https: Use HTTPS (default: True)
            verify_ssl: True, or the path of the PiKVM's certificate to pin it.
                PiKVM ships a self-signed certificate, so the default is False;
                set PIKVM_CA (see functional/conftest.py) to verify.
        """
        protocol = "https" if https else "http"
        self.base_url = f"{protocol}://{host}"
        self.auth = HTTPBasicAuth(username, password)
        self.verify_ssl = verify_ssl
        self.session = requests.Session()
        self.session.auth = self.auth
        self.session.verify = verify_ssl

    def _get(self, endpoint: str, **kwargs) -> requests.Response:
        """Make GET request to PiKVM API."""
        url = urljoin(self.base_url, endpoint)
        return self.session.get(url, **kwargs)

    def _post(self, endpoint: str, **kwargs) -> requests.Response:
        """Make POST request to PiKVM API."""
        url = urljoin(self.base_url, endpoint)
        return self.session.post(url, **kwargs)

    # ========== HID Keyboard ==========

    def type_text(self, text: str) -> bool:
        """Type text string via HID keyboard.

        Args:
            text: Text to type

        Returns:
            True if successful
        """
        response = self._post("/api/hid/print", params={"text": text})
        return response.status_code == 200

    def press_key(self, key: str) -> bool:
        """Press a single key.

        Args:
            key: Key name (Enter, Tab, Escape, F1-F12, etc.)

        Returns:
            True if successful
        """
        response = self._post("/api/hid/events/send_key", params={"key": key})
        return response.status_code == 200

    def press_keys(self, keys: list[str], delay: float = 0.1) -> bool:
        """Press key combination (e.g., Ctrl+Alt+T).

        Args:
            keys: List of keys to press together
            delay: Hold time before release

        Returns:
            True if successful
        """
        # Build key combo string like "ControlLeft+AltLeft+KeyT"
        key_map = {
            "ctrl": "ControlLeft",
            "alt": "AltLeft",
            "shift": "ShiftLeft",
            "super": "MetaLeft",
            "win": "MetaLeft",
            "gui": "MetaLeft",
            "enter": "Enter",
            "tab": "Tab",
            "escape": "Escape",
            "backspace": "Backspace",
            "delete": "Delete",
            "up": "ArrowUp",
            "down": "ArrowDown",
            "left": "ArrowLeft",
            "right": "ArrowRight",
        }

        mapped_keys = []
        for key in keys:
            key_lower = key.lower()
            if key_lower in key_map:
                mapped_keys.append(key_map[key_lower])
            elif len(key) == 1:
                # Single character - use Key + uppercase
                mapped_keys.append(f"Key{key.upper()}")
            else:
                # Try as-is (F1, F2, etc.)
                mapped_keys.append(key)

        combo = "+".join(mapped_keys)
        response = self._post("/api/hid/events/send_key", params={"key": combo})
        return response.status_code == 200

    def press_enter(self) -> bool:
        """Press Enter key."""
        return self.press_key("Enter")

    # ========== HID Mouse ==========

    def mouse_move(self, x: int, y: int, relative: bool = True) -> bool:
        """Move mouse.

        Args:
            x: X coordinate or delta
            y: Y coordinate or delta
            relative: If True, move relative to current position

        Returns:
            True if successful
        """
        if relative:
            response = self._post(
                "/api/hid/events/send_mouse_relative",
                params={"x": x, "y": y}
            )
        else:
            response = self._post(
                "/api/hid/events/send_mouse_absolute",
                params={"x": x, "y": y}
            )
        return response.status_code == 200

    def mouse_click(self, button: str = "left") -> bool:
        """Click mouse button.

        Args:
            button: Button name (left, right, middle)

        Returns:
            True if successful
        """
        response = self._post(
            "/api/hid/events/send_mouse_button",
            params={"button": button}
        )
        return response.status_code == 200

    # ========== Video/Screenshot ==========

    def capture_screenshot(self, output_path: Optional[str] = None) -> bytes:
        """Capture screenshot from HDMI input.

        Args:
            output_path: Optional path to save screenshot

        Returns:
            Screenshot as PNG bytes
        """
        response = self._get("/api/streamer/snapshot")
        response.raise_for_status()

        image_data = response.content

        if output_path:
            Path(output_path).write_bytes(image_data)

        return image_data

    def wait_for_stable_image(
        self,
        timeout: float = 30,
        stability_time: float = 2.0,
        check_interval: float = 0.5,
    ) -> bool:
        """Wait for HDMI image to stabilize (stop changing).

        Useful for waiting for desktop to fully load.

        Args:
            timeout: Maximum seconds to wait
            stability_time: Seconds of no change to consider stable
            check_interval: Seconds between checks

        Returns:
            True if image stabilized, False if timeout
        """
        import hashlib

        start = time.time()
        last_hash = None
        stable_since = None

        while time.time() - start < timeout:
            try:
                image = self.capture_screenshot()
                current_hash = hashlib.md5(image).hexdigest()

                if current_hash == last_hash:
                    if stable_since is None:
                        stable_since = time.time()
                    elif time.time() - stable_since >= stability_time:
                        return True
                else:
                    stable_since = None
                    last_hash = current_hash

            except Exception:
                stable_since = None

            time.sleep(check_interval)

        return False

    # ========== ATX Power Control ==========

    def atx_power_on(self) -> bool:
        """Press ATX power button (short press).

        Returns:
            True if successful
        """
        response = self._post("/api/atx/power", params={"action": "on"})
        return response.status_code == 200

    def atx_power_off(self) -> bool:
        """Force ATX power off (long press).

        Returns:
            True if successful
        """
        response = self._post("/api/atx/power", params={"action": "off_hard"})
        return response.status_code == 200

    def atx_power_cycle(self, delay: float = 5.0) -> bool:
        """Power cycle via ATX (off, wait, on).

        Args:
            delay: Seconds between off and on

        Returns:
            True if successful
        """
        response = self._post(
            "/api/atx/power",
            params={"action": "reset_hard", "wait": delay}
        )
        return response.status_code == 200

    def get_atx_state(self) -> dict:
        """Get ATX power state.

        Returns:
            Dict with power state info
        """
        response = self._get("/api/atx")
        response.raise_for_status()
        return response.json()

    # ========== GPIO (for custom power control) ==========

    def gpio_set(self, channel: int, state: bool) -> bool:
        """Set GPIO output state.

        Can be used to control relays for PoE or other power control.

        Args:
            channel: GPIO channel number
            state: True for high, False for low

        Returns:
            True if successful
        """
        response = self._post(
            "/api/gpio/set",
            params={"channel": channel, "state": int(state)}
        )
        return response.status_code == 200

    def gpio_pulse(self, channel: int, delay: float = 0.5) -> bool:
        """Pulse GPIO output (for momentary switches/relays).

        Args:
            channel: GPIO channel number
            delay: Pulse duration in seconds

        Returns:
            True if successful
        """
        response = self._post(
            "/api/gpio/pulse",
            params={"channel": channel, "delay": delay}
        )
        return response.status_code == 200

    # ========== System Info ==========

    def get_info(self) -> dict:
        """Get PiKVM system info.

        Returns:
            Dict with system information
        """
        response = self._get("/api/info")
        response.raise_for_status()
        return response.json()

    def is_connected(self) -> bool:
        """Check if PiKVM is reachable.

        Returns:
            True if connected
        """
        try:
            self.get_info()
            return True
        except Exception:
            return False


class PiKVMPowerController:
    """Power controller using PiKVM GPIO to trigger PoE switch or relay.

    This can be used to integrate PiKVM with your existing PoE switch
    by wiring a PiKVM GPIO to trigger an SNMP command or relay.
    """

    def __init__(
        self,
        pikvm: PiKVM,
        gpio_channel: Optional[int] = None,
        snmp_fallback: Optional[tuple] = None,  # (switch, port, community)
    ):
        """Initialize power controller.

        Args:
            pikvm: PiKVM client instance
            gpio_channel: GPIO channel for relay control (optional)
            snmp_fallback: Tuple of (switch, port, community) for SNMP PoE
        """
        self.pikvm = pikvm
        self.gpio_channel = gpio_channel
        self.snmp_fallback = snmp_fallback

    def power_off(self) -> bool:
        """Turn off power to test device."""
        if self.gpio_channel is not None:
            # Use GPIO relay
            return self.pikvm.gpio_set(self.gpio_channel, False)
        elif self.snmp_fallback:
            # Fall back to SNMP
            from .poe_control import AvayaPoESNMP
            switch, port, community = self.snmp_fallback
            poe = AvayaPoESNMP(switch, port, community)
            poe.power_off()
            return True
        else:
            # Try ATX
            return self.pikvm.atx_power_off()

    def power_on(self) -> bool:
        """Turn on power to test device."""
        if self.gpio_channel is not None:
            return self.pikvm.gpio_set(self.gpio_channel, True)
        elif self.snmp_fallback:
            from .poe_control import AvayaPoESNMP
            switch, port, community = self.snmp_fallback
            poe = AvayaPoESNMP(switch, port, community)
            poe.power_on()
            return True
        else:
            return self.pikvm.atx_power_on()

    def power_cycle(self, delay: float = 5.0) -> bool:
        """Power cycle test device."""
        self.power_off()
        time.sleep(delay)
        return self.power_on()
