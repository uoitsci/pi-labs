# Helpers for stage NN-run.sh scripts (run on the build host, as root).
#
# Prefer, in order: our own files installed from files/ (install_tree), drop-in
# directories the program really reads, package mechanisms (debconf,
# raspi-config nonint). Use the edit helpers below only for stock files that
# have no override point. Every edit fails the build if what it expects to find
# isn't there, so an upstream rename can't turn it into a silent no-op.
#
# All paths are paths inside the image (e.g. /etc/foo), resolved under
# ${ROOTFS_DIR}; anything else is refused.

_rootfs_path() {
    case "$1" in
        /*) ;;
        *) echo "conf.sh: not an absolute image path: $1" >&2; return 1 ;;
    esac
    case "$1" in
        */../*|*/..) echo "conf.sh: refusing path with ..: $1" >&2; return 1 ;;
    esac
    if [ -z "${ROOTFS_DIR}" ] || [ "${ROOTFS_DIR}" = / ] || [ ! -d "${ROOTFS_DIR}/etc" ]; then
        echo "conf.sh: ROOTFS_DIR is not a rootfs: '${ROOTFS_DIR}'" >&2; return 1
    fi
    printf '%s%s' "${ROOTFS_DIR}" "$1"
}

_require_file() {
    [ -f "$1" ] || { echo "conf.sh: missing file: $1" >&2; return 1; }
}

# install_tree DIR: copy DIR/<path> to <path> in the image, owned by root.
# Executable files get 0755, everything else 0644 (set other modes afterwards).
install_tree() {
    local src="$1" rel dest
    [ -d "$src" ] || { echo "conf.sh: no such directory: $src" >&2; return 1; }
    (cd "$src" && find . -type f | sort) | while read -r rel; do
        rel="${rel#.}"
        dest="$(_rootfs_path "$rel")" || return 1
        if [ -x "$src$rel" ]; then mode=0755; else mode=0644; fi
        install -D -o root -g root -m "$mode" "$src$rel" "$dest" || return 1
    done
}

# ini_set FILE SECTION KEY VALUE: replace an existing KEY in [SECTION].
# SECTION "" means keys before the first section header (e.g. environment files).
# Fails if the key is not already there (use ini_add for new keys).
ini_set() { _ini_edit set "$@"; }

# ini_add FILE SECTION KEY VALUE: add a KEY that must not exist yet; creates
# [SECTION] at the end of the file if needed.
ini_add() { _ini_edit add "$@"; }

# ini_remove_word FILE SECTION KEY WORD: remove WORD from a space-separated value.
# Fails if WORD isn't in the value.
ini_remove_word() { _ini_edit rmword "$@"; }

_ini_edit() {
    local op="$1" file sect="$3" key="$4" value="$5" path tmp
    path="$(_rootfs_path "$2")" && _require_file "$path" || return 1
    tmp="$(mktemp)"
    if ! awk -v op="$op" -v sect="$sect" -v key="$key" -v value="$value" '
        function header(line) { return line ~ /^[ \t]*\[.*\][ \t]*$/ }
        function name(line) { sub(/^[ \t]*\[/, "", line); sub(/\][ \t]*$/, "", line); return line }
        BEGIN { cur = ""; found = 0; seen_sect = (sect == "") }
        {
            if (header($0)) {
                if (op == "add" && cur == sect && !found) { print key "=" value; found = 1 }
                cur = name($0); if (cur == sect) seen_sect = 1
                print; next
            }
            if (cur == sect && $0 !~ /^[ \t]*[#;]/ && index($0, "=")) {
                k = substr($0, 1, index($0, "=") - 1); gsub(/^[ \t]+|[ \t]+$/, "", k)
                if (k == key) {
                    if (op == "add") { exit 3 }
                    if (op == "set") { print key "=" value; found = 1; next }
                    if (op == "rmword") {
                        v = substr($0, index($0, "=") + 1); n = split(v, w, /[ \t]+/); out = ""
                        for (i = 1; i <= n; i++) {
                            if (w[i] == value) { found = 1; continue }
                            if (w[i] != "") out = out (out == "" ? "" : " ") w[i]
                        }
                        print key "=" out; next
                    }
                }
            }
            print
        }
        END {
            if (op == "add" && !found) {
                if (!seen_sect) { print ""; print "[" sect "]" }
                print key "=" value
                found = 1
            }
            if (!found) exit 2
        }' "$path" > "$tmp"; then
        rm -f "$tmp"
        echo "conf.sh: ini $op failed: $2 [$sect] $key ${value:+($value)}" >&2
        return 1
    fi
    cat "$tmp" > "$path" && rm -f "$tmp"
}

# replace_line FILE REGEX REPLACEMENT: replace the first match of REGEX (ERE) on
# each line with REPLACEMENT (literal text); fails if nothing matched.
# For non-ini formats (XML, cmdline.txt).
replace_line() {
    local path
    path="$(_rootfs_path "$1")" && _require_file "$path" || return 1
    grep -qE -- "$2" "$path" || { echo "conf.sh: no match for /$2/ in $1" >&2; return 1; }
    RE="$2" REP="$3" awk '
        BEGIN { re = ENVIRON["RE"]; rep = ENVIRON["REP"] }
        match($0, re) { $0 = substr($0, 1, RSTART - 1) rep substr($0, RSTART + RLENGTH) }
        { print }' "$path" > "$path.new" && cat "$path.new" > "$path" && rm -f "$path.new"
}

# insert_after FILE REGEX LINE: insert LINE after the first line matching REGEX,
# unless LINE is already present. Fails if REGEX doesn't match.
insert_after() {
    local path
    path="$(_rootfs_path "$1")" && _require_file "$path" || return 1
    grep -qxF -- "$3" "$path" && return 0
    grep -qE -- "$2" "$path" || { echo "conf.sh: no match for /$2/ in $1" >&2; return 1; }
    awk -v re="$2" -v line="$3" '{ print } !done && $0 ~ re { print line; done = 1 }' "$path" > "$path.new" \
        && cat "$path.new" > "$path" && rm -f "$path.new"
}

# append_once FILE MARKER < TEXT: append stdin to FILE once, tagged with MARKER.
append_once() {
    local path text
    path="$(_rootfs_path "$1")" || return 1
    [ -e "$path" ] || : > "$path"
    grep -qF -- "# >>> $2" "$path" && return 0
    text="$(cat)"
    printf '\n# >>> %s\n%s\n# <<< %s\n' "$2" "$text" "$2" >> "$path"
}

# delete_lines FILE REGEX: delete lines matching REGEX (ERE); fails if none match.
delete_lines() {
    local path
    path="$(_rootfs_path "$1")" && _require_file "$path" || return 1
    grep -qE -- "$2" "$path" || { echo "conf.sh: no match for /$2/ in $1" >&2; return 1; }
    RE="$2" awk '$0 !~ ENVIRON["RE"]' "$path" > "$path.new" && cat "$path.new" > "$path" && rm -f "$path.new"
}
