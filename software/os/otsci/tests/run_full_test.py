#!/usr/bin/env python3
"""Full test orchestrator for OTSCI image testing.

This script coordinates both tiers of testing:
1. Spec tests (pre-boot) - validate rootfs file contents
2. Functional tests (post-boot) - boot hardware and verify functionality

Usage:
    ./run_full_test.py --rootfs /path/to/rootfs --test-pi-ip 192.168.1.100

For full hardware-in-the-loop testing:
    ./run_full_test.py \\
        --rootfs /path/to/rootfs \\
        --test-pi-ip 192.168.1.100 \\
        --poe-switch switch.local --poe-port 1/12 \\
        --uart-device /dev/ttyACM0 \\
        --hdmi-device /dev/video0 \\
        --hid-host pizero.local
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def run_spec_tests(rootfs_path: str, verbose: bool = True) -> bool:
    """Run Tier 1 spec tests.

    Args:
        rootfs_path: Path to the pi-gen rootfs
        verbose: Enable verbose output

    Returns:
        True if all tests passed
    """
    print("\n" + "=" * 60)
    print("TIER 1: SPEC TESTS (Pre-boot file validation)")
    print("=" * 60 + "\n")

    cmd = [
        "pytest",
        "spec",
        f"--rootfs-path={rootfs_path}",
        "--tb=short",
    ]
    if verbose:
        cmd.append("-v")

    result = subprocess.run(cmd, cwd=Path(__file__).parent)
    return result.returncode == 0


def power_cycle_pi(switch: str, port: str, community: str, delay: float = 5.0) -> bool:
    """Power cycle the test Pi via PoE SNMP.

    Args:
        switch: Switch hostname/IP
        port: Port in format "1/12"
        community: SNMP community string
        delay: Seconds between off and on

    Returns:
        True if successful
    """
    print(f"\nPower cycling test Pi (port {port})...")

    try:
        from functional.lib.poe_control import AvayaPoESNMP

        poe = AvayaPoESNMP(switch, port, community)
        poe.power_cycle(delay)
        print("Power cycle complete.")
        return True
    except Exception as e:
        print(f"Power cycle failed: {e}")
        return False


def wait_for_boot(
    uart_device: str, test_pi_ip: str, timeout: float = 180
) -> tuple[bool, str]:
    """Wait for Pi to boot and capture boot log.

    Args:
        uart_device: UART device path
        test_pi_ip: Test Pi IP address
        timeout: Maximum seconds to wait

    Returns:
        Tuple of (success, boot_log)
    """
    print(f"\nWaiting for boot (timeout: {timeout}s)...")

    boot_log = ""

    try:
        from functional.lib.boot_monitor import BootMonitor, BootState
        from functional.lib.uart_monitor import UARTMonitor

        uart = UARTMonitor(uart_device)
        monitor = BootMonitor(uart, test_pi_ip)

        uart.start_capture()
        monitor.mark_boot_start()

        if monitor.wait_for_state(BootState.SSH_READY, timeout):
            boot_log = uart.get_boot_log()
            duration = monitor.boot_duration
            print(f"Boot complete in {duration:.1f}s")
            uart.close()
            return True, boot_log
        else:
            boot_log = uart.get_boot_log()
            print("Boot timed out!")
            uart.close()
            return False, boot_log

    except Exception as e:
        print(f"Boot monitoring failed: {e}")
        # Fall back to simple SSH polling
        print("Falling back to SSH polling...")
        import socket

        start = time.time()
        while time.time() - start < timeout:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2)
                result = sock.connect_ex((test_pi_ip, 22))
                sock.close()
                if result == 0:
                    print(f"SSH available after {time.time() - start:.1f}s")
                    return True, boot_log
            except Exception:
                pass
            time.sleep(2)

        print("Boot timed out (SSH polling)!")
        return False, boot_log


def run_functional_tests(
    test_pi_ip: str,
    boot_log_path: str | None = None,
    uart_device: str = "/dev/ttyACM0",
    hdmi_device: str = "/dev/video0",
    hid_host: str | None = None,
    verbose: bool = True,
) -> bool:
    """Run Tier 2 functional tests.

    Args:
        test_pi_ip: Test Pi IP address
        boot_log_path: Path to saved boot log
        uart_device: UART device path
        hdmi_device: HDMI capture device
        hid_host: Pi Zero HID hostname
        verbose: Enable verbose output

    Returns:
        True if all tests passed
    """
    print("\n" + "=" * 60)
    print("TIER 2: FUNCTIONAL TESTS (Post-boot verification)")
    print("=" * 60 + "\n")

    cmd = [
        "pytest",
        "functional",
        f"--test-pi-ip={test_pi_ip}",
        f"--uart-device={uart_device}",
        f"--hdmi-device={hdmi_device}",
        "--tb=short",
    ]

    if boot_log_path:
        cmd.append(f"--boot-log={boot_log_path}")
    if hid_host:
        cmd.append(f"--hid-host={hid_host}")
    if verbose:
        cmd.append("-v")

    result = subprocess.run(cmd, cwd=Path(__file__).parent)
    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser(
        description="OTSCI Image Test Suite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # Required arguments
    parser.add_argument(
        "--rootfs",
        required=True,
        help="Path to pi-gen rootfs directory",
    )
    parser.add_argument(
        "--test-pi-ip",
        required=True,
        help="IP address of the test Pi",
    )

    # PoE switch control
    parser.add_argument(
        "--poe-switch",
        help="PoE switch hostname/IP for power control",
    )
    parser.add_argument(
        "--poe-port",
        help="PoE switch port (e.g., 1/12)",
    )
    parser.add_argument(
        "--poe-community",
        default="private",
        help="SNMP community string",
    )

    # Hardware devices
    parser.add_argument(
        "--uart-device",
        default="/dev/ttyACM0",
        help="UART device for boot monitoring",
    )
    parser.add_argument(
        "--hdmi-device",
        default="/dev/video0",
        help="HDMI capture device",
    )
    parser.add_argument(
        "--hid-host",
        help="Pi Zero HID gadget hostname",
    )

    # Test control
    parser.add_argument(
        "--skip-spec",
        action="store_true",
        help="Skip Tier 1 spec tests",
    )
    parser.add_argument(
        "--skip-functional",
        action="store_true",
        help="Skip Tier 2 functional tests",
    )
    parser.add_argument(
        "--skip-power-cycle",
        action="store_true",
        help="Skip power cycling (Pi already booted)",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Less verbose output",
    )

    args = parser.parse_args()

    print("=" * 60)
    print("OTSCI IMAGE TEST SUITE")
    print("=" * 60)
    print(f"Rootfs: {args.rootfs}")
    print(f"Test Pi: {args.test_pi_ip}")

    results = {"spec": None, "functional": None}

    # Tier 1: Spec tests
    if not args.skip_spec:
        results["spec"] = run_spec_tests(args.rootfs, verbose=not args.quiet)

        if not results["spec"]:
            print("\n" + "!" * 60)
            print("SPEC TESTS FAILED - Skipping functional tests")
            print("!" * 60)
            sys.exit(1)
    else:
        print("\nSkipping Tier 1 spec tests")

    # Power cycle if configured
    boot_log = ""
    boot_log_path = None

    if not args.skip_functional:
        if args.poe_switch and args.poe_port and not args.skip_power_cycle:
            if not power_cycle_pi(args.poe_switch, args.poe_port, args.poe_community):
                print("Warning: Power cycle failed, continuing anyway...")

            # Wait for boot
            success, boot_log = wait_for_boot(
                args.uart_device, args.test_pi_ip, timeout=180
            )

            if boot_log:
                fd, name = tempfile.mkstemp(prefix="otsci-boot-", suffix=".log")
                with os.fdopen(fd, "w") as f:
                    f.write(boot_log)
                boot_log_path = Path(name)
                print(f"Boot log saved to: {boot_log_path}")

            if not success:
                print("\n" + "!" * 60)
                print("BOOT FAILED - Cannot run functional tests")
                print("!" * 60)
                sys.exit(2)

        # Tier 2: Functional tests
        results["functional"] = run_functional_tests(
            test_pi_ip=args.test_pi_ip,
            boot_log_path=str(boot_log_path) if boot_log_path else None,
            uart_device=args.uart_device,
            hdmi_device=args.hdmi_device,
            hid_host=args.hid_host,
            verbose=not args.quiet,
        )
    else:
        print("\nSkipping Tier 2 functional tests")

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    exit_code = 0

    if results["spec"] is not None:
        status = "PASS" if results["spec"] else "FAIL"
        print(f"Tier 1 (Spec):       {status}")
        if not results["spec"]:
            exit_code = 1

    if results["functional"] is not None:
        status = "PASS" if results["functional"] else "FAIL"
        print(f"Tier 2 (Functional): {status}")
        if not results["functional"]:
            exit_code = 1

    print("=" * 60)

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
