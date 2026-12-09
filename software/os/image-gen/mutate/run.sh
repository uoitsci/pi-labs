#!/bin/bash
# Mutation tests for our rpi-image-gen layers: is each mod still needed, and
# does a test notice when it is gone?
#
#   run.sh [-l] [-e] [-n] [MUTANT...]     (in the build container: make container-mutate)
#     -l  list the mutants and stop
#     -c  check every mutant still applies and changes something (no build)
#     -d  show the diff each mutant makes (no build)
#     -e  every mutant in a build of its own (no grouping)
#     -n  no boot test (spec tests only; boot-only kills then show as survived)
#
# A mutant (mutants.sh) undoes one mod in a copy of image-gen. The copy is built
# (only the images the mutant touches) and the shared tests run against it;
# tests that also fail on the current builds (baseline) don't count.
#   killed    the build or a test failed: the mod is needed and tested
#   survived  nothing failed: the mod is not needed, or no test covers it
# The report flags every result that differs from the mutant's expectation:
# a mod upstream made unnecessary, or a test gap. Exit status 1 if any.
#
# Shortcuts (results the same as one build per mutant):
#   - mutants expected to be killed by a named test share one build; each is
#     confirmed by its own test failing, else tried again alone;
#   - mutants expected to survive share one build, split in halves only if
#     it fails;
#   - one image's spec failure ends a lone trial (no boot test, no 2nd image).
# Disk: one trial at a time under $WORK/mutate, deleted after each; the SD disk
# image is deleted as soon as it is built (the tests read the rootfs). No build
# starts with less than MIN_FREE_GB free.
set -euo pipefail

HERE=$(cd "$(dirname "$0")/.." && pwd)            # image-gen
OS_DIR=$(cd "$HERE/.." && pwd)
RIG=$OS_DIR/rpi-image-gen
TESTS=$OS_DIR/otsci/tests
WORK=${WORK:-/work}
M=$WORK/mutate
MIN_FREE_GB=${MIN_FREE_GB:-25}
export PYTHONDONTWRITEBYTECODE=1

EACH=n BOOT=y LIST=n CHECK=n DIFF=n
while getopts lcden opt; do
    case $opt in l) LIST=y ;; c) CHECK=y ;; d) DIFF=y CHECK=y ;; e) EACH=y ;; n) BOOT=n ;; *) sed -n '5,11p' "$0"; exit 2 ;; esac
done
shift $((OPTIND - 1))

# ---- Mutant catalogue -----------------------------------------------------------
declare -a ALL=()
declare -A IMAGES EXPECT DESC
mutant() { ALL+=("$1"); IMAGES[$1]=$2; EXPECT[$1]=$3; DESC[$1]=$4; }
fn() { echo "mut_${1//-/_}"; }

# Helpers for mutants (run in the copy's top directory). Each fails if it
# changes nothing, so a stale mutant can't pass for a survivor.
drop() {   # drop FILE REGEX: delete the lines matching REGEX (Python re)
    python3 - "$@" <<'PY'
import re, sys
path, rx = sys.argv[1], re.compile(sys.argv[2])
lines = open(path).read().splitlines(keepends=True)
keep = [l for l in lines if not rx.search(l)]
if len(keep) == len(lines): sys.exit(f"mutant: no /{sys.argv[2]}/ in {path}")
open(path, "w").write("".join(keep))
PY
}
subst() {  # subst FILE REGEX REPLACEMENT: re.sub (^ $ per line; . spans lines
           # only after (?s)); \n in REPLACEMENT is a newline, nothing else is special
    python3 - "$@" <<'PY'
import re, sys
path, rx, rep = sys.argv[1:4]
rep = rep.replace("\\n", "\n")
text = open(path).read()
new, n = re.subn(rx, lambda m: rep, text, flags=re.M)
if not n: sys.exit(f"mutant: no /{rx}/ in {path}")
open(path, "w").write(new)
PY
}

. "$HERE/mutate/mutants.sh"

if [ "$LIST" = y ]; then
    for n in "${ALL[@]}"; do printf '%-24s %-12s %-28s %s\n' "$n" "${IMAGES[$n]}" "${EXPECT[$n]}" "${DESC[$n]}"; done
    exit 0
fi
SEL=("$@"); [ ${#SEL[@]} -gt 0 ] || SEL=("${ALL[@]}")
for n in "${SEL[@]}"; do [ -n "${EXPECT[$n]:-}" ] || { echo "no mutant '$n' (-l lists them)" >&2; exit 2; }; done

mkdir -p "$M/log"
rm -f "$M"/log/*
# rmtree DIR...: unmount what a failed build left mounted below, then delete
rmtree() {
    local d
    for d in "$@"; do
        [ -e "$d" ] || continue
        findmnt -rn -o TARGET | grep -F "$d/" | sort -r | xargs -r -n1 umount -l || true
        rm -rf "$d"
    done
}
cleanup() { rmtree "$M/src" "$M/sd" "$M/netboot" "$M/tmp" "$M/cache" "$M/artifacts"; }
trap cleanup EXIT
log() { printf '%s %s\n' "$(date +%H:%M)" "$*" >&2; }

# ---- Source copy with mutants applied ---------------------------------------------
make_src() {   # make_src DIR MUTANT...
    local dir=$1; shift
    rm -rf "$dir"
    mkdir -p "$dir"
    tar -C "$HERE" --exclude=__pycache__ --exclude=./mutate -cf - . | tar -C "$dir" -xf -
    local n
    for n in "$@"; do
        (cd "$dir" && "$(fn "$n")") >"$M/log/apply-$n.log" 2>&1 \
            || { cat "$M/log/apply-$n.log" >&2; return 1; }
    done
    yaml_ok "$dir"
    local h
    for h in "$dir"/layer/*.d/hooks/* "$dir"/image/*/image.d/hooks/*; do
        bash -n "$h" || { echo "shell syntax: $h" >&2; return 1; }
    done
}

# bdebstrap fails on an empty list (e.g. a hooks key whose items were all
# dropped): refuse the copy, so the build can't fail for the wrong reason
yaml_ok() {
    python3 - "$1" <<'PY2'
import pathlib, sys, yaml
bad = []
for f in pathlib.Path(sys.argv[1]).rglob("*.yaml"):
    for doc in yaml.safe_load_all(f.read_text()):
        if isinstance(doc, dict) and isinstance(doc.get("mmdebstrap"), dict):
            bad += [f"{f}: mmdebstrap.{k}" for k, v in doc["mmdebstrap"].items() if v is None]
        elif isinstance(doc, dict) and "mmdebstrap" in doc and doc["mmdebstrap"] is None:
            bad.append(f"{f}: mmdebstrap")
if bad: sys.exit("empty YAML (swap the item for a no-op instead): " + ", ".join(bad))
PY2
}

# Every selected mutant must apply on its own and change something
for n in "${SEL[@]}"; do
    make_src "$M/src" "$n" || { echo "mutant $n does not apply" >&2; exit 2; }
    if diff -rq --exclude=__pycache__ --exclude=mutate "$HERE" "$M/src" >/dev/null; then
        echo "mutant $n changes nothing" >&2; exit 2
    fi
    if [ "$DIFF" = y ]; then
        echo "=== $n: ${DESC[$n]}"
        (cd "$M" && diff -ruN --exclude=__pycache__ --exclude=mutate "$HERE" src) \
            | grep -E '^[-+]|^diff' | grep -vE '^(\+\+\+|---) ' | sed "s#$HERE/##" || true
    fi
done
# ---- Plan: which mutants share a build --------------------------------------------------
named=() loose=() alone=()
for n in "${SEL[@]}"; do
    case ${EXPECT[$n]} in
        survived|'?') loose+=("$n") ;;
        build|build-fresh|killed) alone+=("$n") ;;
        *) named+=("$n") ;;   # killed by the named test
    esac
done
if [ "$EACH" = y ]; then alone+=("${named[@]}" "${loose[@]}"); named=() loose=(); fi
# The groups must apply together as they will be built
for g in named loose; do
    eval "grp=(\"\${$g[@]}\")"
    [ ${#grp[@]} -gt 1 ] || continue
    make_src "$M/src" "${grp[@]}" || { echo "the $g group doesn't apply together: ${grp[*]}" >&2; exit 2; }
done
if [ "$CHECK" = y ]; then echo "${#SEL[@]} mutants apply, alone and in their groups"; exit 0; fi

# ---- Build and test -------------------------------------------------------------------
free_gb() { df --output=avail -BG "$WORK" | tail -1 | tr -dc 0-9; }

build() {  # build IMG LABEL [fresh-cache]: -> $M/IMG/chroot-*/filesystem
    local img=$1 label=$2 cache=$WORK/cache
    [ "$(free_gb)" -ge "$MIN_FREE_GB" ] \
        || { echo "only $(free_gb) GB free in $WORK (need $MIN_FREE_GB): make prune, or free space" >&2; exit 3; }
    if [ "${3:-}" = fresh-cache ]; then cache=$M/cache; rmtree "$cache"; fi
    rmtree "${M:?}/$img" "$M/tmp"
    mkdir -p "$M/$img" "$M/tmp" "$WORK/apt-cache"
    (cd "$RIG" && TMPDIR=$M/tmp ./rpi-image-gen build -S "$M/src" -c "$M/src/config/otsci-$img.yaml" \
        -B "$M/$img" -- IGconf_sys_apt_cachedir="$WORK/apt-cache" IGconf_sys_cachedir="$cache") \
        >"$M/log/$label-$img-build.log" 2>&1
    local rc=$?
    rmtree "$M/$img"/image-* "$M/$img"/deploy-* "$M/tmp"
    return $rc
}

# suite KIND ROOTFS LOG: run spec or boot tests; print the failed test ids
suite() {
    local kind=$1 root=$2 out=$3
    (cd "$TESTS" && if [ "$kind" = spec ]; then
        python3 -m pytest spec --rootfs-path="$root" -p no:cacheprovider -q -rfE
    else
        python3 -m pytest boot --boot-rootfs="$root" --artifacts="$M/artifacts" -p no:cacheprovider -q -rfE
    fi) >"$out" 2>&1 || true
    sed -nE 's/^(FAILED|ERROR) ([^ ]+).*/\2/p' "$out" | sort -u
}

# Baseline: the tests' failures on the current builds, cached per build in
# $M/baseline-IMG-KIND (first line: which build)
baseline() {   # baseline IMG KIND
    local img=$1 kind=$2 root stamp f=$M/baseline-$1-$2
    root=$(ls -d "$WORK/$img"/chroot-*/filesystem 2>/dev/null | tail -1)
    [ -n "$root" ] || { echo "no $img build in $WORK/$img: make $img first" >&2; exit 3; }
    # which build, and which tests (a test change invalidates it)
    stamp="$root $(stat -c %Y "$root") $(cd "$TESTS" && find spec boot -name '*.py' | sort | xargs cat | md5sum | cut -c1-12)"
    if [ ! -f "$f" ] || [ "$(head -1 "$f")" != "$stamp" ]; then
        log "baseline: $kind tests on $root"
        { echo "$stamp"; suite "$kind" "$root" "$M/log/baseline-$img-$kind.log"; } >"$f.new"
        mv "$f.new" "$f"
    fi
}

kinds() { if [ "$1" = sd ] && [ "$BOOT" = y ]; then echo spec boot; else echo spec; fi; }

# trial LABEL STOP MUTANT...: build the images they touch, run the tests.
# Sets FAILS: new failures "IMG:test-id", or "build(IMG)", one per line.
# STOP=y ends at the first failure.
trial() {
    local label=$1 stop=$2; shift 2
    local imgs="" n img kind root new fresh=""
    for n in "$@"; do imgs+=" ${IMAGES[$n]} "; done
    for n in "$@"; do
        if [ "${EXPECT[$n]}" = build-fresh ]; then fresh=fresh-cache; fi
    done
    log "trial $label: $*"
    make_src "$M/src" "$@"
    FAILS=""
    for img in sd netboot; do
        [[ $imgs == *" $img "* ]] || continue
        if ! build "$img" "$label" $fresh; then
            FAILS+="build($img)"$'\n'
            if [ "$stop" = y ]; then break; fi
            continue
        fi
        root=$(ls -d "$M/$img"/chroot-*/filesystem | tail -1)
        for kind in $(kinds "$img"); do
            new=$(comm -23 <(suite "$kind" "$root" "$M/log/$label-$img-$kind.log") \
                           <(tail -n +2 "$M/baseline-$img-$kind") | sed "s/^/$img:/")
            if [ -n "$new" ]; then FAILS+="$new"$'\n'; fi
            if [ "$stop" = y ] && [ -n "$FAILS" ]; then break 2; fi
        done
        rmtree "${M:?}/$img"
    done
    rmtree "$M/sd" "$M/netboot"
    FAILS=$(printf '%s' "$FAILS" | sed '/^$/d')
    log "  -> ${FAILS:-nothing failed}"
}

declare -A RESULT DETAIL
T=0
single() {   # single MUTANT
    T=$((T + 1)); trial "t$T" y "$1"
    if [ -n "$FAILS" ]; then RESULT[$1]=killed; DETAIL[$1]=$(echo "$FAILS" | head -3 | tr '\n' ' ')
    else RESULT[$1]=survived; DETAIL[$1]=""; fi
}
bisect() {   # bisect MUTANT...: all survive if together they do
    [ $# -eq 1 ] && { single "$1"; return; }
    T=$((T + 1)); trial "t$T" y "$@"
    if [ -z "$FAILS" ]; then
        local n; for n in "$@"; do RESULT[$n]=survived; DETAIL[$n]="(in a group of $#)"; done
        return
    fi
    local h=$(($# / 2)); bisect "${@:1:h}"; bisect "${@:h+1}"
}

# Baselines first, so a missing build stops the run before any trial
for img in sd netboot; do
    for n in "${SEL[@]}"; do
        if [[ " ${IMAGES[$n]} " == *" $img "* ]]; then
            for kind in $(kinds "$img"); do baseline "$img" "$kind"; done
            break
        fi
    done
done


# Tests named by a mutant: matched as a substring of "IMG:path::test"
if [ ${#named[@]} -gt 1 ]; then
    T=$((T + 1)); trial "t$T" n "${named[@]}"
    group_fails=$FAILS
    for n in "${named[@]}"; do
        if grep -qF -- "${EXPECT[$n]}" <<<"$group_fails"; then
            RESULT[$n]=killed; DETAIL[$n]="${EXPECT[$n]} (in a group of ${#named[@]})"
        else
            alone+=("$n")      # its test didn't fail together with the others: alone
        fi
    done
else
    alone+=("${named[@]}")
fi
[ ${#loose[@]} -eq 0 ] || bisect "${loose[@]}"
for n in "${alone[@]}"; do single "$n"; done

# ---- Report ---------------------------------------------------------------------------
unexpected=0
report() {
    printf '%-24s %-10s %-26s %s\n' MUTANT RESULT EXPECTED DETAIL
    for n in "${SEL[@]}"; do
        e=${EXPECT[$n]} r=${RESULT[$n]} flag=""
        case $e in
            '?') flag="new" ;;
            survived) [ "$r" = survived ] || flag="UNEXPECTED" ;;
            build|build-fresh) [ "$r" = killed ] && grep -q 'build(' <<<"${DETAIL[$n]}" || flag="UNEXPECTED" ;;
            killed) [ "$r" = killed ] || flag="UNEXPECTED" ;;
            *) [ "$r" = killed ] && grep -qF -- "$e" <<<"${DETAIL[$n]}" || flag="UNEXPECTED" ;;
        esac
        if [ "$flag" = UNEXPECTED ]; then unexpected=$((unexpected + 1)); fi
        printf '%-24s %-10s %-26s %s %s\n' "$n" "$r" "$e" "${flag:+[$flag]}" "${DETAIL[$n]}"
    done
    echo
    echo "$T builds. survived = not needed, or no test covers it. Logs: $M/log"
    [ $unexpected -eq 0 ] || echo "$unexpected UNEXPECTED: a mod upstream made unnecessary, or a test gap"
}
report >"$M/report.txt"     # not in a pipe: it counts in this shell
cat "$M/report.txt"
[ $unexpected -eq 0 ]
