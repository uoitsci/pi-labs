#!/bin/bash
# Verify PiServer Trixie migration
# Run this inside the built rootfs or on a booted Pi

set -e

echo "=== PiServer Trixie Migration Verification ==="
echo

errors=0

# Check NFS support
echo -n "Checking nfs-common... "
if dpkg -l nfs-common 2>/dev/null | grep -q "^ii"; then
    echo "OK"
else
    echo "MISSING"
    errors=$((errors + 1))
fi

# Check overlayroot
echo -n "Checking overlayroot... "
if dpkg -l overlayroot 2>/dev/null | grep -q "^ii"; then
    echo "OK"
else
    echo "MISSING"
    errors=$((errors + 1))
fi

# Check LDAP packages
echo -n "Checking libnss-ldapd... "
if dpkg -l libnss-ldapd 2>/dev/null | grep -q "^ii"; then
    echo "OK"
else
    echo "MISSING"
    errors=$((errors + 1))
fi

# Check swap is removed
echo -n "Checking swap packages removed... "
if dpkg -l rpi-swap 2>/dev/null | grep -q "^ii" || \
   dpkg -l dphys-swapfile 2>/dev/null | grep -q "^ii"; then
    echo "PRESENT (should be removed)"
    errors=$((errors + 1))
else
    echo "OK (not installed)"
fi

# Check initramfs has NFS hook
echo -n "Checking NFS initramfs hook... "
if [ -x /usr/share/initramfs-tools/hooks/zz-nfs4 ]; then
    echo "OK"
else
    echo "MISSING"
    errors=$((errors + 1))
fi

# Check cmdline.txt has NFS root
echo -n "Checking cmdline.txt for NFS root... "
if grep -q "root=/dev/nfs" /boot/firmware/cmdline.txt 2>/dev/null; then
    echo "OK"
else
    echo "MISSING"
    errors=$((errors + 1))
fi

# Check pam_mount config
echo -n "Checking pam_mount.conf.xml... "
if [ -f /etc/security/pam_mount.conf.xml ] && \
   grep -q "piserver" /etc/security/pam_mount.conf.xml; then
    echo "OK"
else
    echo "MISSING or incomplete"
    errors=$((errors + 1))
fi

# Check EEPROM config
echo -n "Checking EEPROM update files... "
if [ -f /boot/firmware/pieeprom.upd ] && [ -f /boot/firmware/pieeprom.sig ]; then
    echo "OK"
else
    echo "MISSING"
    errors=$((errors + 1))
fi

# Check Jupyter
echo -n "Checking JupyterLab... "
if python3 -c "import jupyterlab" 2>/dev/null; then
    echo "OK"
else
    echo "MISSING"
    errors=$((errors + 1))
fi

echo
if [ "$errors" -eq 0 ]; then
    echo "=== All checks passed ==="
    exit 0
else
    echo "=== $errors check(s) failed ==="
    exit 1
fi
