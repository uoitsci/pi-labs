"""PoE switch control via SNMP for Avaya ERS 5600."""
import time
from typing import Optional

try:
    from pysnmp.hlapi import (
        CommunityData,
        ContextData,
        Integer,
        ObjectIdentity,
        ObjectType,
        SnmpEngine,
        UdpTransportTarget,
        getCmd,
        setCmd,
    )

    PYSNMP_AVAILABLE = True
except ImportError:
    PYSNMP_AVAILABLE = False


class AvayaPoESNMP:
    """Control PoE via SNMP on Avaya ERS 5600.

    Uses POWER-ETHERNET-MIB (IEEE 802.3af standard):
    - OID: 1.3.6.1.2.1.105.1.1.1.3 (pethPsePortAdminEnable)
    - Values: 1 = enabled, 2 = disabled
    - Index: <group>.<port> (e.g., 1.12 for port 1/12)
    """

    # POWER-ETHERNET-MIB::pethPsePortAdminEnable
    POE_ADMIN_OID = "1.3.6.1.2.1.105.1.1.1.3"

    def __init__(self, host: str, port: str, community: str = "private"):
        """Initialize PoE controller.

        Args:
            host: Switch IP/hostname
            port: Port in "group/port" format (e.g., "1/12")
            community: SNMP write community string
        """
        if not PYSNMP_AVAILABLE:
            raise ImportError("pysnmp is required for PoE control. Install with: uv add pysnmp")

        self.host = host
        self.community = community
        # Convert "1/12" to "1.12" for OID index
        self.port_index = port.replace("/", ".")
        self.oid = f"{self.POE_ADMIN_OID}.{self.port_index}"

    def _snmp_set(self, value: int) -> None:
        """Set pethPsePortAdminEnable value.

        Args:
            value: 1 for enabled, 2 for disabled

        Raises:
            RuntimeError: If SNMP operation fails
        """
        error_indication, error_status, error_index, var_binds = next(
            setCmd(
                SnmpEngine(),
                CommunityData(self.community),
                UdpTransportTarget((self.host, 161)),
                ContextData(),
                ObjectType(ObjectIdentity(self.oid), Integer(value)),
            )
        )
        if error_indication:
            raise RuntimeError(f"SNMP error: {error_indication}")
        if error_status:
            raise RuntimeError(
                f"SNMP error: {error_status.prettyPrint()} at "
                f"{error_index and var_binds[int(error_index) - 1][0] or '?'}"
            )

    def _snmp_get(self) -> Optional[int]:
        """Get current pethPsePortAdminEnable value.

        Returns:
            Current value (1=enabled, 2=disabled) or None on error
        """
        error_indication, error_status, error_index, var_binds = next(
            getCmd(
                SnmpEngine(),
                CommunityData(self.community),
                UdpTransportTarget((self.host, 161)),
                ContextData(),
                ObjectType(ObjectIdentity(self.oid)),
            )
        )
        if error_indication or error_status:
            return None
        for var_bind in var_binds:
            return int(var_bind[1])
        return None

    def power_on(self) -> None:
        """Enable PoE on port."""
        self._snmp_set(1)

    def power_off(self) -> None:
        """Disable PoE on port."""
        self._snmp_set(2)

    def power_cycle(self, delay: float = 5.0) -> None:
        """Power off, wait, then power on.

        Args:
            delay: Seconds to wait between off and on
        """
        self.power_off()
        time.sleep(delay)
        self.power_on()

    def is_powered(self) -> bool:
        """Check if PoE is currently enabled.

        Returns:
            True if PoE is enabled, False otherwise
        """
        value = self._snmp_get()
        return value == 1
