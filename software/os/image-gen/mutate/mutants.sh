# Mutants for run.sh: each undoes one of our mods in a copy of image-gen.
#
#   mutant NAME IMAGES EXPECT "what the mod is for"
#   mut_NAME() { edits, run in the copy's top directory }
#
# IMAGES: which builds the mod affects (sd, netboot or both).
# EXPECT:
#   <test>       killed by this test: a substring of the failed test's id,
#                "IMG:path::[Class::]test", e.g. test_eeprom.py or
#                ::test_clock_12_hour (tests in a class have it in the id)
#   build        the build fails without it
#   build-fresh  the build fails without it, with an empty download cache
#                (the mod fills the cache, so a warm cache would hide it)
#   killed       some test or the build fails
#   survived     nothing notices: kept for a reason no test can see
#   ?            not known yet: the first run says
#
# Known test gaps (2026-12-09): the mutants marked survived. No test notices
# i2c-dev or the netboot-only mods (resolv.conf, no local user, lightdm, pam
# groups and mounts, Chromium cache, netboot config.txt, initramfs mode);
# netboot hasn't run on a Pi yet. A test for one turns it UNEXPECTED: then
# set its EXPECT to that test.
# Edit with drop FILE REGEX and subst FILE REGEX REPLACEMENT (run.sh; Python
# regexes, so | is alternation; .* stays on one line unless the regex starts
# with (?s)), or plain shell; each must change something. Check with -d.
# Don't empty a YAML list (the build then fails for the wrong reason): swap the
# item for a no-op instead.
#
# Not mutated: mods no test can judge (build speed: dpkg force-unsafe-io
# itself, the build host name in /etc/hosts), and content (package lists,
# branding images).

SYS=layer/otsci-system.d/hooks/customize10-otsci-system
DESK=layer/otsci-desktop.d/hooks/customize20-otsci-desktop
NET=layer/otsci-netboot.d/hooks/customize50-otsci-netboot

# ---- Kept after the first round (2026-12-09) ----------------------------------------
mutant image-sd-stock sd build "image/sd: image-rpios without initramfs-tools (with dracut)"
mut_image_sd_stock() {
    subst config/otsci-sd.yaml 'layer: otsci-image-sd' 'layer: image-rpios'
    subst config/otsci-sd.yaml '^  otsci_sd: otsci-sd$' '  otsci_sd: otsci-sd
  otsci_dracut: otsci-dracut'
}

mutant update-initramfs sd build "update-initramfs for trixie's dracut (plymouth calls it)"
mut_update_initramfs() { rm layer/otsci-dracut.d/essential.overlay/usr/sbin/update-initramfs; }

mutant dracut-omit sd test_dracut_leaves_out_unused_modules "dracut: no plymouth, crypt, dm modules"
mut_dracut_omit() { drop layer/otsci-dracut.d/device/dracut.conf.d/50-otsci.conf '^omit_dracutmodules'; }

mutant sudoers-mode sd test_sudoers_permissions "sudoers.d rule 0440 (mkuser leaves it 0644)"
mut_sudoers_mode() { drop $SYS 'chmod 0440'; }

mutant lg-wd sd test_lg_wd_in_environment "LG_WD=/tmp for lgpio in every session"
mut_lg_wd() { drop $SYS '^echo "LG_WD=/tmp"'; }

# ---- otsci-system ---------------------------------------------------------------------
mutant dpkg-safe-io sd test_dpkg_safe_io "force-unsafe-io taken out of the image"
mut_dpkg_safe_io() { subst layer/otsci-system.yaml "- sed -i '/\\^force-unsafe-io\\$/d'.*" '- "true"'; }

mutant locale sd test_default_locale "LANG=en_CA.UTF-8 (locale layer sets C.UTF-8)"
mut_locale() { drop $SYS 'update-locale'; }

mutant keyboard-pc104 sd test_console_keyboard "keyboard model pc104 preseeded"
mut_keyboard_pc104() {
    drop layer/otsci-system.yaml 'modelcode string pc104|^        \| chroot \$1 debconf-set-selections$'
}

mutant eeprom sd test_eeprom.py "bootloader update: boot order, HDMI at once"
mut_eeprom() { subst $SYS '(?s)\n# Pi 5 bootloader update.*' '\n'; }

mutant cmdline sd ::test_hdmi_configuration "kernel command line: no splash, HDMI forced on"
mut_cmdline() { rm layer/otsci-system.d/for/linux-base/cmdline.d/50-otsci; }

mutant config-txt sd ::test_i2c_enabled "config.txt: I2C, no rainbow splash"
mut_config_txt() { rm layer/otsci-system.d/for/rpi-boot-firmware/config.txt.d/50-otsci; }

mutant i2c-dev sd survived "i2c-dev loaded at boot (/dev/i2c-*)"
mut_i2c_dev() { rm layer/otsci-system.d/customize.overlay/etc/modules-load.d/otsci-i2c.conf; }

# ---- otsci-desktop --------------------------------------------------------------------
mutant wallpaper sd test_desktop_wallpaper_configured "Ontario Tech desktop wallpaper"
mut_wallpaper() { subst $DESK '(?s)for conf in "\$1"/etc/xdg/pcmanfm.*?\ndone\n' ''; }

mutant greeter sd test_login_wallpaper_configured "login screen wallpaper and user image"
mut_greeter() { drop $DESK 'pi-greeter.conf greeter'; }

mutant numlock sd test_labwc_numlock_on "NumLock on at login"
mut_numlock() { drop $DESK '^replace_line .*numlock'; }

mutant panel sd test_no_updater_widget "no updater widget (admin prompt), 12-hour clock"
mut_panel() { drop $DESK 'wf-panel-pi.ini'; }

mutant labwc-keyboard sd test_labwc_keyboard "US keyboard in labwc session and greeter"
mut_labwc_keyboard() { subst $DESK '(?s)\nfor env_file in .*?\ndone\n' '\n'; }

# ---- otsci-jupyter --------------------------------------------------------------------
mutant unicorn-override sd build "unicorn 2.1 over the ARM kernel's pin (2.0.1 imports distutils)"
mut_unicorn_override() { drop layer/otsci-jupyter.d/overrides.txt '^unicorn'; }

mutant keystone sd build-fresh "keystone-engine wheel built and retagged"
mut_keystone() {   # and no --find-links: uv goes to PyPI as without the mod
    subst layer/otsci-jupyter.d/hooks/customize30-otsci-jupyter '(?s)\nif ! ls .*?\nfi\n' '\n'
    subst layer/otsci-jupyter.d/hooks/customize30-otsci-jupyter ' --find-links "\$wheels"' ''
}

mutant jupyter-menu sd test_one_jupyterlab_menu_entry "the jupyterlab wheel's own menu entry removed"
mut_jupyter_menu() { drop layer/otsci-jupyter.d/hooks/customize30-otsci-jupyter 'share/applications/jupyterlab.desktop'; }

# ---- otsci-session --------------------------------------------------------------------
mutant cache-in-ram sd test_cache_in_ram "XDG_CACHE_HOME in /run/user (RAM)"
mut_cache_in_ram() { subst layer/otsci-session.d/hooks/customize40-otsci-session '(?s)\nappend_once .*?\nENV\n' '\n'; }

mutant chromium-profile sd test_chromium_profile_in_ram "Chromium profile in RAM"
mut_chromium_profile() { rm layer/otsci-session.d/customize.overlay/etc/chromium.d/50-otsci-profile-in-ram; }

mutant runtime-dir sd test_runtime_dir_size "room in /run/user for profile and cache"
mut_runtime_dir() { rm layer/otsci-session.d/customize.overlay/etc/systemd/logind.conf.d/otsci-runtime-dir.conf; }

mutant power-reason sd test_power_reason_logged_at_boot "PMIC power-off reason in the journal"
mut_power_reason() {
    rm layer/otsci-session.d/customize.overlay/etc/systemd/system/otsci-power-reason.service
    subst layer/otsci-session.yaml '- \$BDEBSTRAP_HOOKS/enable-units "\$1" otsci-power-reason' '- "true"'
}

# ---- otsci-sd ---------------------------------------------------------------------------
mutant growroot sd test_root_grows_to_fill_disk "root partition grows to fill the card"
mut_growroot() {
    rm layer/otsci-sd.d/customize.overlay/etc/systemd/system/otsci-growroot.service
    subst layer/otsci-sd.yaml '- \$BDEBSTRAP_HOOKS/enable-units "\$1" otsci-growroot' '- "true"'
}

# ---- otsci-netboot ----------------------------------------------------------------------
mutant piserver-host netboot test_hosts_has_piserver "piserver in /etc/hosts"
mut_piserver_host() { drop $NET 'append_once /etc/hosts piserver'; }

mutant resolv netboot survived "static resolv.conf with the campus DNS"
mut_resolv() { drop $NET 'resolv.conf'; }

mutant no-local-user netboot survived "device layer's user1 removed (LDAP users only)"
mut_no_local_user() { drop $NET 'userdel'; }

mutant lightdm-ldap netboot survived "greeter hides the LDAP users"
mut_lightdm_ldap() { drop $NET 'lightdm.conf'; }

mutant pam-group netboot survived "LDAP users get the hardware groups (gpio, i2c...)"
mut_pam_group() {
    drop $NET 'pam_group.so'
    subst $NET '(?s)\nappend_once /etc/security/group.conf .*?\nEOF\n' '\n'
}

mutant pam-mount netboot survived "SSHFS home mounted at login"
mut_pam_mount() { rm layer/otsci-netboot.d/customize.overlay/etc/security/pam_mount.conf.xml; }

mutant zram netboot test_zram_swap "zram swap only (no swap file on NFS)"
mut_zram() { rm layer/otsci-netboot.d/customize.overlay/etc/rpi/swap.conf.d/otsci-netboot.conf; }

mutant netboot-no-disk-cache netboot survived "Chromium disk cache off"
mut_netboot_no_disk_cache() { rm layer/otsci-netboot.d/customize.overlay/etc/chromium.d/99-piserver-disable-cache; }

mutant netboot-config-txt netboot survived "netboot config.txt fragment"
mut_netboot_config_txt() { rm layer/otsci-netboot.d/for/rpi-boot-firmware/config.txt.d/60-otsci-netboot; }

mutant initramfs-readable netboot survived "initramfs 0644 for the server's TFTP"
mut_initramfs_readable() { drop image/netboot/image.d/hooks/postimage10-tarball 'chmod 0644|dracut writes the initramfs 0600'; }

mutant nfs-root netboot test_nfs_root_path "kernel command line: NFS root, RAM overlay"
mut_nfs_root() { rm image/netboot/image.d/hooks/preimage10-nfsroot; }

# ---- Requirement probes: is the reason for a hack real? -------------------------------
# SD with stock image-rpios and initramfs-tools: drops dracut from SD and with
# it the image/sd copy. Dracut on SD was chosen for one layer stack (72b63c0),
# not for a function; survived = no test needs dracut on SD (2026-12-09:
# survived, 37/37 boot tests; README decision 2).
mutant sd-initramfs-tools sd survived "dracut on SD (needs the image/sd copy)"
mut_sd_initramfs_tools() { subst config/otsci-sd.yaml 'layer: otsci-image-sd' 'layer: image-rpios'; }
