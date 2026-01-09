#!/bin/bash

install -m 644 files/nologo_1080x1920-ontariotech_desktop.jpg "${ROOTFS_DIR}/usr/share/rpd-wallpaper/RPiSystem.png"
install -m 644 files/desktop_1080x1920-ontariotech.jpg "${ROOTFS_DIR}/usr/share/rpd-wallpaper/fisherman.jpg"
install -b -m 644 files/pi-greeter.mo "${ROOTFS_DIR}/usr/share/locale/en_CA/LC_MESSAGES/pi-greeter.mo"
