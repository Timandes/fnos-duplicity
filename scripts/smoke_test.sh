#!/bin/sh
# Runs offline against the real packaged command, including on a read-only root.
set -eu
DUPLICITY=$(readlink -f -- "${1:?Usage: smoke_test.sh /path/to/duplicity}")
APP_ROOT=$(CDPATH= cd -P -- "$(dirname -- "$DUPLICITY")/.." && pwd)
printf 'Runtime smoke test: uid=%s, command=%s\n' "$(id -u)" "$DUPLICITY"
WORK=$(mktemp -d /tmp/duplicity-smoke.XXXXXX)
export HOME="$WORK/home"
export GNUPGHOME="$HOME/.gnupg"
export TMPDIR="$WORK/tmp"
export RCLONE_CONFIG="$WORK/rclone.conf"
touch "$RCLONE_CONFIG"
export LC_ALL=C.UTF-8
mkdir -p "$GNUPGHOME" "$TMPDIR" "$WORK/source/sub directory" "$WORK/repository" "$WORK/encrypted"
chmod 700 "$GNUPGHOME"
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"  # Confine relative paths used by external backend commands as well.

"$DUPLICITY" --version | tee "$WORK/version"
grep -F 'duplicity 3.2.2' "$WORK/version"
mkdir "$WORK/untrusted-cwd"
printf 'raise RuntimeError("untrusted CWD module was executed")\n' > "$WORK/untrusted-cwd/duplicity.py"
(cd "$WORK/untrusted-cwd" && "$DUPLICITY" --version) > "$WORK/cwd-version"
grep -F 'duplicity 3.2.2' "$WORK/cwd-version"
printf 'first revision\n' > "$WORK/source/sub directory/中文 file.txt"
printf 'deleted after full\n' > "$WORK/source/delete-me"
ln -s 'sub directory/中文 file.txt' "$WORK/source/a-link"
"$DUPLICITY" full --no-encryption --archive-dir "$WORK/cache" "$WORK/source" "file://$WORK/repository"
sleep 2
printf 'second revision\n' > "$WORK/source/sub directory/中文 file.txt"
rm "$WORK/source/delete-me"
printf 'incremental addition\n' > "$WORK/source/new-file"
"$DUPLICITY" incremental --no-encryption --archive-dir "$WORK/cache" "$WORK/source" "file://$WORK/repository"
# Restore with a fresh cache to exercise repository metadata and librsync deltas.
"$DUPLICITY" restore --no-encryption --archive-dir "$WORK/restore-cache" "file://$WORK/repository" "$WORK/restored"
cmp "$WORK/source/sub directory/中文 file.txt" "$WORK/restored/sub directory/中文 file.txt"
cmp "$WORK/source/new-file" "$WORK/restored/new-file"
test ! -e "$WORK/restored/delete-me"
test "$(readlink "$WORK/restored/a-link")" = 'sub directory/中文 file.txt'
"$DUPLICITY" verify --compare-data --no-encryption --archive-dir "$WORK/verify-cache" "file://$WORK/repository" "$WORK/source"

export PASSPHRASE='isolated-smoke-test-only'
"$DUPLICITY" full --archive-dir "$WORK/encrypted-cache" "$WORK/source" "file://$WORK/encrypted"
"$DUPLICITY" restore --archive-dir "$WORK/encrypted-restore-cache" "file://$WORK/encrypted" "$WORK/decrypted"
cmp "$WORK/source/sub directory/中文 file.txt" "$WORK/decrypted/sub directory/中文 file.txt"
unset PASSPHRASE

# Base functionality above must work with no rclone installed at all.
if command -v rclone >/dev/null 2>&1; then
    echo 'rclone is externally available; checking its backend with a local remote.'
    mkdir -p "$WORK/rclone-repository"
    export RCLONE_CONFIG_SMOKE_TYPE=local
    "$DUPLICITY" full --no-encryption --archive-dir "$WORK/rclone-cache" "$WORK/source" "rclone://smoke:$WORK/rclone-repository"
    "$DUPLICITY" restore --no-encryption --archive-dir "$WORK/rclone-restore-cache" "rclone://smoke:$WORK/rclone-repository" "$WORK/rclone-restored"
    cmp "$WORK/source/new-file" "$WORK/rclone-restored/new-file"
else
    if "$DUPLICITY" collection-status --num-retries 0 --archive-dir "$WORK/missing-cache" \
        'rclone://missing:/unused' > "$WORK/missing-rclone.log" 2>&1; then
        echo 'Expected the optional rclone backend to fail without rclone.' >&2
        exit 1
    fi
    grep -i 'rclone' "$WORK/missing-rclone.log"
fi
echo 'PASS: version, full, incremental, deletion, Unicode, symlink, restore, verify, encryption, optional rclone'
