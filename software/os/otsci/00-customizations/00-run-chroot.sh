# otsci: Common customizations for OTU Science Raspberry Pi images
# This stage runs after stage4. Exports standalone SD image by default.
# Add piserver stage for netboot variant.

# Set raspi-config settings
/usr/bin/raspi-config nonint do_i2c 0 # Enable I2C
/usr/bin/raspi-config nonint do_browser firefox # Firefox
# Locale, timezone and keyboard come from pi-gen config (LOCALE_DEFAULT etc.)
/usr/bin/raspi-config nonint do_boot_behaviour B3 # Boot to GUI login

# Show all kernel messages immediately - remove splash and quiet
sed -i 's# quiet##g; s# splash##g' /boot/firmware/cmdline.txt

# Disable plymouth splash screen for immediate console output
systemctl mask plymouth-start.service plymouth-read-write.service plymouth-quit.service plymouth-quit-wait.service 2>/dev/null || true

apt-get remove -y -q lynx

# Install Python packages into /usr/local (persistent cache mounted by 00-run.sh).
# --ignore-installed: pip cannot uninstall Debian-owned packages (no RECORD file,
# e.g. typing_extensions), so newer versions go into /usr/local alongside them.
export PIP_CACHE_DIR=/var/cache/pip
pip3 install --break-system-packages --ignore-installed \
    --find-links /var/cache/wheels \
    adafruit-circuitpython-ht16k33 \
    adafruit-blinka \
    adafruit-platformdetect \
    jupyterlab \
    arm-jupyter-kernel \
    nbgitpuller

python3 -m arm_kernel.install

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
# in the monitor after power.
sed -i 's/$/ video=HDMI-A-1:1920x1080@60D/' /boot/firmware/cmdline.txt

# Allow passwordless sudo for first user
echo "${FIRST_USER_NAME} ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/010_${FIRST_USER_NAME}-nopasswd
chmod 0440 /etc/sudoers.d/010_${FIRST_USER_NAME}-nopasswd


# Keyboard: /etc/default/keyboard (layout from pi-gen KEYBOARD_KEYMAP) is the
# single source of truth. North American 104-key model instead of pc105.
sed -i 's/^XKBMODEL=.*/XKBMODEL="pc104"/' /etc/default/keyboard
. /etc/default/keyboard
# Wayland compositors don't read /etc/default/keyboard: labwc takes XKB_DEFAULT_*
# from its environment files. The login greeter has its own copy (ships as gb/pc105),
# and raspi-config wrote a per-user copy (pc105) during the base stages, which
# overrides the system one.
for env_file in /etc/xdg/labwc/environment /etc/xdg/labwc-greeter/environment \
                /home/*/.config/labwc/environment /etc/skel/.config/labwc/environment; do
    [ -f "$env_file" ] || continue
    sed -i '/^XKB_DEFAULT_\(MODEL\|LAYOUT\|VARIANT\|OPTIONS\)=/d' "$env_file"
    {
        echo "XKB_DEFAULT_MODEL=${XKBMODEL}"
        echo "XKB_DEFAULT_LAYOUT=${XKBLAYOUT}"
        [ -n "${XKBVARIANT}" ] && echo "XKB_DEFAULT_VARIANT=${XKBVARIANT}"
        [ -n "${XKBOPTIONS}" ] && echo "XKB_DEFAULT_OPTIONS=${XKBOPTIONS}"
        true
    } >> "$env_file"
done

# Canadian English spelling dictionaries (Firefox/LibreOffice/etc. use hunspell)
apt-get remove -y -q hunspell-en-gb wbritish
# /usr/share/dict/words follows the dictionaries-common debconf default, not alternatives
select-default-wordlist --set-default='^canadian'
readlink -f /usr/share/dict/words | grep -q canadian-english

# NumLock on at login (labwc ships <numlock>off</numlock>)
sed -i 's|<numlock>off</numlock>|<numlock>on</numlock>|' /etc/xdg/labwc/rc.xml
grep -q '<numlock>on</numlock>' /etc/xdg/labwc/rc.xml

# Ontario Tech wallpaper on the desktop (all monitors) and the login screen
sed -i 's|^wallpaper=.*|wallpaper=/usr/share/rpd-wallpaper/otsci-desktop.jpg|' \
    /etc/xdg/pcmanfm/default/desktop-items-*.conf
sed -i 's|^wallpaper=.*|wallpaper=/usr/share/rpd-wallpaper/otsci-login.jpg|' /etc/lightdm/pi-greeter.conf
grep -q 'otsci-desktop.jpg' /etc/xdg/pcmanfm/default/desktop-items-0.conf

# Taskbar: no software-updater widget (it asks lab users for an admin password
# at every login, and updates come from rebuilding the image), 12-hour clock
PANEL_INI=/etc/xdg/wf-panel-pi/wf-panel-pi.ini
sed -i '/^widgets_right=/ s/ updater / /' "$PANEL_INI"
if grep -q '^widgets_right=.*\bupdater\b' "$PANEL_INI"; then echo "updater still in panel" >&2; exit 1; fi
# Plugin defaults are read from a section named after the plugin
printf '\n[clock]\ntime_format=%%-I:%%M %%p\n' >> "$PANEL_INI"

# Required for LGPIO to function properly (https://github.com/joan2937/lg/issues/12)
# Set in both bash.bashrc (interactive shells) and /etc/environment (PAM sessions including Jupyter kernels)
echo "export LG_WD=/tmp" >> /etc/bash.bashrc
echo "LG_WD=/tmp" >> /etc/environment

cat <<EOF>/tmp/eeprom-config.txt
[all]
BOOT_ORDER=0xf721
HDMI_DELAY=0
DISABLE_HDMI=0
EOF

EEPROM_BIN=$(ls -t /lib/firmware/raspberrypi/bootloader-2712/latest/pieeprom-*.bin 2>/dev/null | head -1)
if [ -n "$EEPROM_BIN" ]; then
    rpi-eeprom-config --config /tmp/eeprom-config.txt --out /boot/firmware/pieeprom.upd "$EEPROM_BIN"
    rpi-eeprom-digest -i /boot/firmware/pieeprom.upd -o /boot/firmware/pieeprom.sig
else
    echo "Warning: No EEPROM firmware found in /lib/firmware/raspberrypi/bootloader-2712/latest/"
fi
