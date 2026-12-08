#!/bin/bash
# Unit tests for lib/conf.sh. Run: bash lib/tests/test-conf.sh (any Linux; no root needed)
set -u
. "$(dirname "$0")/../conf.sh"
ROOTFS_DIR="$(mktemp -d)"; mkdir -p "$ROOTFS_DIR/etc"
trap 'rm -rf "$ROOTFS_DIR"' EXIT
fails=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1"; echo "  expected: $(printf %q "$3")"; echo "  got:      $(printf %q "$2")"; fails=$((fails+1)); fi; }
mustfail() { if "$@" 2>/dev/null; then echo "FAIL (should have failed): $*"; fails=$((fails+1)); else echo "ok   refuses: ${*:1:4}"; fi; }

f=/etc/panel.ini
printf '[panel]\nwidgets_right=tray updater clock\n# key=commented\n\n[other]\nx=1\n' > "$ROOTFS_DIR$f"
ini_remove_word $f panel widgets_right updater
check rmword "$(sed -n 2p "$ROOTFS_DIR$f")" "widgets_right=tray clock"
mustfail ini_remove_word $f panel widgets_right updater
ini_add $f clock time_format '%-I:%M %p'
check "add new section" "$(tail -2 "$ROOTFS_DIR$f")" "$(printf '[clock]\ntime_format=%%-I:%%M %%p')"
ini_add $f panel newkey v
check "add into middle section" "$(awk '/^\[/{s=$0} /^newkey=/{print s}' "$ROOTFS_DIR$f")" "[panel]"
mustfail ini_add $f panel newkey again
ini_set $f other x 2
check "set" "$(grep '^x=' "$ROOTFS_DIR$f")" "x=2"
mustfail ini_set $f other missing 1
mustfail ini_set $f panel key 1          # only a commented-out key exists

f=/etc/desktop.conf
printf '[*]\nwallpaper_mode=crop\nwallpaper=/usr/share/a.jpg\n' > "$ROOTFS_DIR$f"
ini_set $f '*' wallpaper /usr/share/b.jpg
check "section with *" "$(grep wallpaper= "$ROOTFS_DIR$f")" "wallpaper=/usr/share/b.jpg"

f=/etc/environment.labwc
printf 'A=1\nXKB_DEFAULT_MODEL=pc105\n' > "$ROOTFS_DIR$f"
ini_set $f '' XKB_DEFAULT_MODEL pc104
check "sectionless set" "$(cat "$ROOTFS_DIR$f")" "$(printf 'A=1\nXKB_DEFAULT_MODEL=pc104')"

f=/etc/rc.xml
printf '<keyboard>\n  <numlock>off</numlock>\n</keyboard>\n' > "$ROOTFS_DIR$f"
replace_line $f '<numlock>off</numlock>' '<numlock>on</numlock>'
check replace_line "$(sed -n 2p "$ROOTFS_DIR$f")" "  <numlock>on</numlock>"
mustfail replace_line $f '<numlock>off</numlock>' x
f=/etc/cmdline
echo 'console=tty1 root=ROOTDEV rootfstype=ext4 quiet' > "$ROOTFS_DIR$f"
replace_line $f 'root=ROOTDEV' 'root=/dev/nfs nfsroot=1.2.3.4:/a/b,vers=4.2 rw'
replace_line $f ' quiet' ''
replace_line $f '$' ' video=HDMI-A-1:1920x1080@60D'
check "cmdline edits" "$(cat "$ROOTFS_DIR$f")" "console=tty1 root=/dev/nfs nfsroot=1.2.3.4:/a/b,vers=4.2 rw rootfstype=ext4 video=HDMI-A-1:1920x1080@60D"

f=/etc/pam
printf 'auth x\n@include common-auth\nsession y\n' > "$ROOTFS_DIR$f"
insert_after $f '^@include common-auth' 'auth optional pam_group.so'
insert_after $f '^@include common-auth' 'auth optional pam_group.so'
check "insert_after once" "$(cat "$ROOTFS_DIR$f")" "$(printf 'auth x\n@include common-auth\nauth optional pam_group.so\nsession y')"

f=/etc/group.conf
echo base > "$ROOTFS_DIR$f"
echo 'a;b' | append_once $f otsci-groups
echo 'a;b' | append_once $f otsci-groups
check "append_once" "$(grep -c 'a;b' "$ROOTFS_DIR$f")" "1"

f=/etc/fstab
printf 'proc /proc proc defaults 0 0\nBOOTDEV  /boot/firmware vfat defaults 0 2\nROOTDEV  / ext4 defaults 0 1\n' > "$ROOTFS_DIR$f"
delete_lines $f '^(BOOTDEV|ROOTDEV)[[:space:]]'
check delete_lines "$(cat "$ROOTFS_DIR$f")" "proc /proc proc defaults 0 0"
mustfail delete_lines $f '^ROOTDEV'

mustfail ini_set etc/relative s k v
mustfail ini_set /etc/../../escape s k v
( ROOTFS_DIR=/; mustfail ini_set /etc/x s k v )

src=$(mktemp -d); mkdir -p "$src/usr/bin" "$src/etc/x"; echo hi > "$src/etc/x/f"; printf '#!/bin/sh\n' > "$src/usr/bin/t"; chmod +x "$src/usr/bin/t"
if [ "$(id -u)" = 0 ]; then
  install_tree "$src"
  check "install_tree mode" "$(stat -c %a "$ROOTFS_DIR/usr/bin/t") $(stat -c %a "$ROOTFS_DIR/etc/x/f")" "755 644"
fi
rm -rf "$src"
echo; [ $fails = 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
