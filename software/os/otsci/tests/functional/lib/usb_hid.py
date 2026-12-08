"""USB HID gadget control for keyboard/mouse emulation.

This module provides classes for sending HID reports via USB gadget
devices on a Raspberry Pi Zero W configured as a composite HID device.

For remote control, use RemoteHID to send commands to a Pi Zero over SSH.
"""
import struct
import subprocess
import time
from typing import Optional

# USB HID keyboard scancodes (US layout)
KEY_CODES = {
    "a": 0x04,
    "b": 0x05,
    "c": 0x06,
    "d": 0x07,
    "e": 0x08,
    "f": 0x09,
    "g": 0x0A,
    "h": 0x0B,
    "i": 0x0C,
    "j": 0x0D,
    "k": 0x0E,
    "l": 0x0F,
    "m": 0x10,
    "n": 0x11,
    "o": 0x12,
    "p": 0x13,
    "q": 0x14,
    "r": 0x15,
    "s": 0x16,
    "t": 0x17,
    "u": 0x18,
    "v": 0x19,
    "w": 0x1A,
    "x": 0x1B,
    "y": 0x1C,
    "z": 0x1D,
    "1": 0x1E,
    "2": 0x1F,
    "3": 0x20,
    "4": 0x21,
    "5": 0x22,
    "6": 0x23,
    "7": 0x24,
    "8": 0x25,
    "9": 0x26,
    "0": 0x27,
    "\n": 0x28,  # Enter
    "\r": 0x28,  # Enter
    "\x1b": 0x29,  # Escape
    "\b": 0x2A,  # Backspace
    "\t": 0x2B,  # Tab
    " ": 0x2C,  # Space
    "-": 0x2D,
    "=": 0x2E,
    "[": 0x2F,
    "]": 0x30,
    "\\": 0x31,
    ";": 0x33,
    "'": 0x34,
    "`": 0x35,
    ",": 0x36,
    ".": 0x37,
    "/": 0x38,
}

# Shifted characters (US layout)
SHIFT_CHARS = {
    "!": ("1", True),
    "@": ("2", True),
    "#": ("3", True),
    "$": ("4", True),
    "%": ("5", True),
    "^": ("6", True),
    "&": ("7", True),
    "*": ("8", True),
    "(": ("9", True),
    ")": ("0", True),
    "_": ("-", True),
    "+": ("=", True),
    "{": ("[", True),
    "}": ("]", True),
    "|": ("\\", True),
    ":": (";", True),
    '"': ("'", True),
    "~": ("`", True),
    "<": (",", True),
    ">": (".", True),
    "?": ("/", True),
}

# Modifier keys
MOD_NONE = 0x00
MOD_CTRL_LEFT = 0x01
MOD_SHIFT_LEFT = 0x02
MOD_ALT_LEFT = 0x04
MOD_GUI_LEFT = 0x08  # Windows/Command key
MOD_CTRL_RIGHT = 0x10
MOD_SHIFT_RIGHT = 0x20
MOD_ALT_RIGHT = 0x40
MOD_GUI_RIGHT = 0x80

# Special key codes
KEY_F1 = 0x3A
KEY_F2 = 0x3B
KEY_F3 = 0x3C
KEY_F4 = 0x3D
KEY_F5 = 0x3E
KEY_F6 = 0x3F
KEY_F7 = 0x40
KEY_F8 = 0x41
KEY_F9 = 0x42
KEY_F10 = 0x43
KEY_F11 = 0x44
KEY_F12 = 0x45
KEY_INSERT = 0x49
KEY_HOME = 0x4A
KEY_PAGE_UP = 0x4B
KEY_DELETE = 0x4C
KEY_END = 0x4D
KEY_PAGE_DOWN = 0x4E
KEY_RIGHT = 0x4F
KEY_LEFT = 0x50
KEY_DOWN = 0x51
KEY_UP = 0x52

SPECIAL_KEYS = {
    "f1": KEY_F1,
    "f2": KEY_F2,
    "f3": KEY_F3,
    "f4": KEY_F4,
    "f5": KEY_F5,
    "f6": KEY_F6,
    "f7": KEY_F7,
    "f8": KEY_F8,
    "f9": KEY_F9,
    "f10": KEY_F10,
    "f11": KEY_F11,
    "f12": KEY_F12,
    "insert": KEY_INSERT,
    "home": KEY_HOME,
    "pageup": KEY_PAGE_UP,
    "delete": KEY_DELETE,
    "end": KEY_END,
    "pagedown": KEY_PAGE_DOWN,
    "right": KEY_RIGHT,
    "left": KEY_LEFT,
    "down": KEY_DOWN,
    "up": KEY_UP,
    "enter": 0x28,
    "escape": 0x29,
    "backspace": 0x2A,
    "tab": 0x2B,
    "space": 0x2C,
}


class USBKeyboard:
    """Send keystrokes via USB HID gadget.

    This class writes HID reports directly to /dev/hidgX device.
    Must be run on the Pi Zero W configured as HID gadget.
    """

    def __init__(self, device: str = "/dev/hidg0"):
        """Initialize keyboard.

        Args:
            device: HID gadget device path
        """
        self.device = device

    def _send_report(self, modifier: int, keycode: int) -> None:
        """Send HID keyboard report.

        Args:
            modifier: Modifier byte (shift, ctrl, alt, etc.)
            keycode: Key scancode
        """
        # HID keyboard report: [modifier, reserved, key1, key2, key3, key4, key5, key6]
        report = struct.pack("BBBBBBBB", modifier, 0, keycode, 0, 0, 0, 0, 0)
        with open(self.device, "wb") as f:
            f.write(report)
            # Key release
            f.write(b"\x00" * 8)

    def _send_report_hold(self, modifier: int, keycode: int) -> None:
        """Send HID report without release (for key combinations).

        Args:
            modifier: Modifier byte
            keycode: Key scancode
        """
        report = struct.pack("BBBBBBBB", modifier, 0, keycode, 0, 0, 0, 0, 0)
        with open(self.device, "wb") as f:
            f.write(report)

    def _release_all(self) -> None:
        """Release all keys."""
        with open(self.device, "wb") as f:
            f.write(b"\x00" * 8)

    def press_key(self, char: str) -> None:
        """Press a single key.

        Args:
            char: Character to type or special key name
        """
        modifier = MOD_NONE
        keycode = 0

        # Check for shifted characters
        if char in SHIFT_CHARS:
            base_char, _ = SHIFT_CHARS[char]
            modifier = MOD_SHIFT_LEFT
            keycode = KEY_CODES.get(base_char, 0)
        elif char.isupper():
            modifier = MOD_SHIFT_LEFT
            keycode = KEY_CODES.get(char.lower(), 0)
        else:
            keycode = KEY_CODES.get(char, 0)

        if keycode:
            self._send_report(modifier, keycode)

    def type_string(self, text: str, delay: float = 0.05) -> None:
        """Type a string character by character.

        Args:
            text: String to type
            delay: Delay between keystrokes in seconds
        """
        for char in text:
            self.press_key(char)
            time.sleep(delay)

    def press_enter(self) -> None:
        """Press Enter key."""
        self._send_report(MOD_NONE, 0x28)

    def press_special(self, key_name: str) -> None:
        """Press a special key.

        Args:
            key_name: Special key name (f1, enter, escape, etc.)
        """
        keycode = SPECIAL_KEYS.get(key_name.lower(), 0)
        if keycode:
            self._send_report(MOD_NONE, keycode)

    def press_keys(self, keys: list[str], delay: float = 0.1) -> None:
        """Press a key combination (e.g., Ctrl+Alt+T).

        Args:
            keys: List of key names (e.g., ['ctrl', 'alt', 't'])
            delay: Hold time before release
        """
        modifier = MOD_NONE
        keycode = 0

        for key in keys:
            key_lower = key.lower()
            if key_lower == "ctrl":
                modifier |= MOD_CTRL_LEFT
            elif key_lower == "shift":
                modifier |= MOD_SHIFT_LEFT
            elif key_lower == "alt":
                modifier |= MOD_ALT_LEFT
            elif key_lower == "gui" or key_lower == "super" or key_lower == "win":
                modifier |= MOD_GUI_LEFT
            elif key_lower in SPECIAL_KEYS:
                keycode = SPECIAL_KEYS[key_lower]
            elif len(key_lower) == 1 and key_lower in KEY_CODES:
                keycode = KEY_CODES[key_lower]

        self._send_report_hold(modifier, keycode)
        time.sleep(delay)
        self._release_all()


class USBMouse:
    """Send mouse movements and clicks via USB HID gadget.

    This class writes HID reports directly to /dev/hidgX device.
    Must be run on the Pi Zero W configured as HID gadget.
    """

    def __init__(self, device: str = "/dev/hidg1"):
        """Initialize mouse.

        Args:
            device: HID gadget device path (usually hidg1 if keyboard is hidg0)
        """
        self.device = device

    def move(self, x: int, y: int) -> None:
        """Move mouse by relative offset.

        Args:
            x: Horizontal movement (-127 to 127)
            y: Vertical movement (-127 to 127)
        """
        # Clamp values
        x = max(-127, min(127, x))
        y = max(-127, min(127, y))

        # HID mouse report: [buttons, x, y, wheel]
        report = struct.pack("bbbb", 0, x, y, 0)
        with open(self.device, "wb") as f:
            f.write(report)

    def click(self, button: int = 1) -> None:
        """Click mouse button.

        Args:
            button: Button number (1=left, 2=right, 4=middle)
        """
        with open(self.device, "wb") as f:
            # Press
            f.write(struct.pack("bbbb", button, 0, 0, 0))
            # Release
            f.write(struct.pack("bbbb", 0, 0, 0, 0))

    def left_click(self) -> None:
        """Click left mouse button."""
        self.click(1)

    def right_click(self) -> None:
        """Click right mouse button."""
        self.click(2)

    def middle_click(self) -> None:
        """Click middle mouse button."""
        self.click(4)

    def scroll(self, amount: int) -> None:
        """Scroll mouse wheel.

        Args:
            amount: Scroll amount (-127 to 127, positive = up)
        """
        amount = max(-127, min(127, amount))
        report = struct.pack("bbbb", 0, 0, 0, amount)
        with open(self.device, "wb") as f:
            f.write(report)


class RemoteHID:
    """Control USB HID gadget on a remote Pi Zero via SSH.

    This allows the test server to send keystrokes/mouse through
    a Pi Zero W connected to the test Pi's USB port.
    """

    def __init__(self, pi_zero_host: str, user: str = "pi", ssh_options: Optional[list[str]] = None):
        """Initialize remote HID controller.

        Args:
            pi_zero_host: Hostname/IP of the Pi Zero W
            user: SSH username
            ssh_options: Additional SSH options (e.g., ['-i', '/path/to/key'])
        """
        self.host = pi_zero_host
        self.user = user
        self.ssh_options = ssh_options or []

    def _ssh_cmd(self, remote_cmd: str) -> subprocess.CompletedProcess:
        """Execute command on Pi Zero via SSH.

        Args:
            remote_cmd: Command to execute

        Returns:
            CompletedProcess result
        """
        cmd = ["ssh"] + self.ssh_options + [f"{self.user}@{self.host}", remote_cmd]
        return subprocess.run(cmd, capture_output=True, text=True)

    def type_string(self, text: str, delay: float = 0.05) -> None:
        """Type a string on the remote HID.

        Args:
            text: String to type
            delay: Delay between keystrokes
        """
        # Escape for shell
        escaped = text.replace("\\", "\\\\").replace("'", "'\\''")
        python_cmd = (
            f"python3 -c \""
            f"from usb_hid import USBKeyboard; "
            f"USBKeyboard().type_string('{escaped}', {delay})"
            f"\""
        )
        self._ssh_cmd(python_cmd)

    def press_enter(self) -> None:
        """Press Enter on the remote HID."""
        python_cmd = 'python3 -c "from usb_hid import USBKeyboard; USBKeyboard().press_enter()"'
        self._ssh_cmd(python_cmd)

    def press_keys(self, keys: list[str]) -> None:
        """Press a key combination on the remote HID.

        Args:
            keys: List of key names (e.g., ['ctrl', 'alt', 't'])
        """
        keys_str = str(keys)
        python_cmd = f'python3 -c "from usb_hid import USBKeyboard; USBKeyboard().press_keys({keys_str})"'
        self._ssh_cmd(python_cmd)

    def mouse_move(self, x: int, y: int) -> None:
        """Move mouse on the remote HID.

        Args:
            x: Horizontal movement
            y: Vertical movement
        """
        python_cmd = f'python3 -c "from usb_hid import USBMouse; USBMouse().move({x}, {y})"'
        self._ssh_cmd(python_cmd)

    def mouse_click(self, button: int = 1) -> None:
        """Click mouse on the remote HID.

        Args:
            button: Button number (1=left, 2=right, 4=middle)
        """
        python_cmd = f'python3 -c "from usb_hid import USBMouse; USBMouse().click({button})"'
        self._ssh_cmd(python_cmd)
