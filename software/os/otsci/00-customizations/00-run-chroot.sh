# Current setup expects piserver DNS record
echo "172.16.192.138            piserver" >> /etc/hosts

# Campus DNS servers
{
    echo "nameserver 205.211.180.196"
    echo "nameserver 205.211.181.196"
} > /etc/resolv.conf

# Set raspi-config settings
/usr/bin/raspi-config nonint do_i2c 0 # Enable I2C
/usr/bin/raspi-config nonint do_browser firefox # Firefox
# TEST: Commented out - now handled by pi-gen config (commit 3b77da7, f6a540d)
# Remove after verifying keyboard/locale work correctly
#/usr/bin/raspi-config nonint do_change_timezone America/Toronto
#/usr/bin/raspi-config nonint do_change_locale en_CA.UTF-8
#/usr/bin/raspi-config nonint do_configure_keyboard us
/usr/bin/raspi-config nonint do_boot_behaviour B3 # Boot to GUI login

# Show all kernel messages
sed -i 's# quiet##g' /boot/firmware/cmdline.txt

# Addressed in pigen commit 674c30e
# RPi.GPIO is no longer supported on RPi 5
#apt remove -y python3-rpi.gpio

# Also remove Lynx
apt remove -y lynx

# Install required Python module(s)
pip3 install --break-system-packages \
    adafruit-circuitpython-ht16k33 \
    adafruit-blinka \
    adafruit-platformdetect \
    jupyterlab \
    arm-jupyter-kernel \
    nbgitpuller || {
        echo "Warning: Some pip packages failed to install"
        echo "Retrying with --ignore-installed..."
        pip3 install --break-system-packages --ignore-installed \
            adafruit-circuitpython-ht16k33 \
            adafruit-blinka \
            adafruit-platformdetect \
            jupyterlab \
            arm-jupyter-kernel \
            nbgitpuller
    }

python3 -m arm_kernel.install || echo "Warning: ARM kernel installation failed"

# Install custom jupyter-lab wrapper for nbgitpuller integration
# Must be after pip install to avoid being overwritten
cat <<'JUPYTER_WRAPPER' > /usr/local/bin/jupyter-lab
#!/usr/bin/python3
# -*- coding: utf-8 -*-
import re
import subprocess
import sys
from jupyterlab.labapp import main


def pull_git_repo(repo_url, branch, destination):
    command = [
        "gitpuller",
        repo_url,
        branch,
        destination
    ]
    try:
        result = subprocess.run(
            command,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        print("Repository pulled successfully:")
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print(f"Failed to pull repository: {e}")
        print("Error Output:", e.stderr)


pull_git_repo(
    "https://github.com/uoitsci/pi-notebooks",
    "main",
    "pi-notebooks"
)

if __name__ == '__main__':
    sys.argv[0] = re.sub(r'(-script\.pyw|\.exe)?$', '', sys.argv[0])
    sys.exit(main())
JUPYTER_WRAPPER
chmod 755 /usr/local/bin/jupyter-lab

# Remove CUPS and printing support
apt-get remove -y -q cups-\* system-config-printer\* geany

echo "disable_splash=1" >> /boot/firmware/config.txt

# Set HDMI output on port 0 to 1080p@60 Hz since students frequently plug
# in the monitor after power.  Also defaults keyboard to function mode
# so students can use F5 to run programs in IDLE.
sed -i 's/$/ video=HDMI-A-1:1920x1080@60D hid_apple.fnmode=2/' /boot/firmware/cmdline.txt

# Allow passwordless sudo for science user
echo "science ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/010_science-nopasswd

# Add a local admin account
#userdel slocal || true
#adduser --disabled-password --shell /bin/bash --gecos "Local Science Account" slocal
#usermod -aG sudo slocal
#echo -n "slocal:slocal" | chpasswd

# Fix Wayfire keyboard settings (if present)
for ini_file in /etc/wayfire/*.ini; do
    [ -f "$ini_file" ] || continue
    sed -i "s/pc105/pc104/" "$ini_file"
    sed -i "s/uk/us/" "$ini_file"
done

# Fix labwc and default keyboard settings
for config_file in /etc/xdg/labwc/environment /etc/default/keyboard; do
    [ -f "$config_file" ] || continue
    sed -i "s/pc105/pc104/" "$config_file"
    sed -i "s/gb/us/" "$config_file"
done

# And numlock
sed -i "s/<numlock>off<\/numlock>/<numlock>on<\/numlock>/" /etc/xdg/labwc/rc.xml

# Required for LGPIO to function properly (https://github.com/joan2937/lg/issues/12)
# Set in both bash.bashrc (interactive shells) and /etc/environment (PAM sessions including Jupyter kernels)
echo "export LG_WD=/tmp" >> /etc/bash.bashrc
echo "LG_WD=/tmp" >> /etc/environment

cat <<EOF>/tmp/eeprom-config.txt
[all]
BOOT_ORDER=0xf721
HDMI_DELAY=0
DISABLE_HDMI=1
EOF

EEPROM_BIN=$(ls -t /lib/firmware/raspberrypi/bootloader-2712/latest/pieeprom-*.bin 2>/dev/null | head -1)
if [ -n "$EEPROM_BIN" ]; then
    rpi-eeprom-config --config /tmp/eeprom-config.txt --out /boot/firmware/pieeprom.upd "$EEPROM_BIN"
    rpi-eeprom-digest -i /boot/firmware/pieeprom.upd -o /boot/firmware/pieeprom.sig
else
    echo "Warning: No EEPROM firmware found in /lib/firmware/raspberrypi/bootloader-2712/latest/"
fi
