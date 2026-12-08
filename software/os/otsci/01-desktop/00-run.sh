#!/bin/bash -e
# otsci/01-desktop (on the build host): branding, login screen, taskbar.
#
# Our assets are installed from files/ under their own names. The settings
# below edit stock files that have no override point (pcmanfm, pi-greeter and
# the panel read only these paths; labwc's rc.xml has no drop-in directory).
. "${OS_DIR}/lib/conf.sh"

install_tree files

# Ontario Tech wallpaper on every monitor's desktop and on the login screen
for conf in "${ROOTFS_DIR}"/etc/xdg/pcmanfm/default/desktop-items-*.conf; do
    ini_set "${conf#"${ROOTFS_DIR}"}" '*' wallpaper /usr/share/rpd-wallpaper/otsci-desktop.jpg
done
ini_set /etc/lightdm/pi-greeter.conf greeter wallpaper /usr/share/rpd-wallpaper/otsci-login.jpg
ini_set /etc/lightdm/pi-greeter.conf greeter default-user-image /usr/share/pixmaps/default-user.png

# NumLock on at login
replace_line /etc/xdg/labwc/rc.xml '<numlock>off</numlock>' '<numlock>on</numlock>'

# Taskbar: no software-updater widget (it asks lab users for an admin password
# at every login; images are updated by rebuilding), 12-hour clock.
# System defaults for a panel plugin go in a section named after the plugin.
ini_remove_word /etc/xdg/wf-panel-pi/wf-panel-pi.ini panel widgets_right updater
ini_add /etc/xdg/wf-panel-pi/wf-panel-pi.ini clock time_format '%-I:%M %p'
