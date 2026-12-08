#!/bin/bash -e
# otsci/00-system (in the image): platform settings, package removals,
# locale/keyboard, EEPROM. File edits that don't need the chroot are in 02-run.sh.

# --- raspi-config: the platform's own interface for these ------------------
raspi-config nonint do_i2c 0               # enable I2C
raspi-config nonint do_browser firefox     # default browser
raspi-config nonint do_boot_behaviour B3   # boot to the graphical login
# PASSWORDLESS_SUDO (config) writes this with the default umask; sudoers.d is 0440
chmod 0440 "/etc/sudoers.d/010_${FIRST_USER_NAME}-nopasswd"

# Show kernel messages instead of the Plymouth splash
systemctl mask plymouth-start.service plymouth-read-write.service \
    plymouth-quit.service plymouth-quit-wait.service

# --- Packages we don't want -------------------------------------------------
apt-get remove -y -q lynx geany 'cups-*' 'system-config-printer*' hunspell-en-gb wbritish

# --- Canadian English ---------------------------------------------------------
# Locale and timezone come from pi-gen (LOCALE_DEFAULT, TIMEZONE_DEFAULT).
# /usr/share/dict/words follows the dictionaries-common debconf default.
select-default-wordlist --set-default='^canadian'
readlink -f /usr/share/dict/words | grep -q canadian-english

# Keyboard: /etc/default/keyboard is the source of truth (layout from pi-gen's
# KEYBOARD_KEYMAP); use the North American 104-key model, not pc105.
sed -i 's/^XKBMODEL=.*/XKBMODEL="pc104"/' /etc/default/keyboard
. /etc/default/keyboard
# labwc doesn't read /etc/default/keyboard: it takes XKB_DEFAULT_* from its
# environment files, and Raspberry Pi OS ships UK values in each copy: the
# session default, the login greeter, and the per-user file raspi-config wrote
# during the base stages (which overrides the system one). raspi-config's own
# update_labwc_keyboard skips the session default, which LDAP users get.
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

# --- Pi 5 bootloader: network boot first, HDMI ready immediately -----------
cat > /tmp/eeprom-config.txt <<'EOF'
[all]
BOOT_ORDER=0xf721
HDMI_DELAY=0
DISABLE_HDMI=0
EOF
# Newest stable release: by the date in the name (the package gives every file
# the same mtime); "default" is the channel rpi-eeprom-update compares against
EEPROM_BIN=$(ls /lib/firmware/raspberrypi/bootloader-2712/default/pieeprom-*.bin | sort | tail -1)
rpi-eeprom-config --config /tmp/eeprom-config.txt --out /boot/firmware/pieeprom.upd "$EEPROM_BIN"
rpi-eeprom-digest -i /boot/firmware/pieeprom.upd -o /boot/firmware/pieeprom.sig
rm -f /tmp/eeprom-config.txt
