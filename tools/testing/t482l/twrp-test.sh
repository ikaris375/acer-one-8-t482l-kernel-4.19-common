#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0
# Run on the Linux PC with only the 2/32 tablet attached in TWRP.
set -euo pipefail
umask 077
mode=${1:?use flash or logs}
n=${2:?supply test number}
[[ $n =~ ^[0-9]+$ && ( $mode == flash || $mode == logs ) ]]
img=t482l-2gb-test$n-boot.img
boot=/dev/block/by-name/boot
exp=/dev/block/by-name/expdb
adb devices | grep -q "[[:space:]]recovery$"
adb shell 'test -n "$(getprop ro.twrp.version)" && test "$(id -u)" = 0 && grep -q " /sys/fs/pstore pstore " /proc/mounts && test -b /dev/block/by-name/expdb && test -b /dev/block/by-name/boot'
size_of() { adb shell "blockdev --getsize64 $1" | tr -d '\r'; }
[[ $(size_of "$exp") == 20971520 && $(size_of "$boot") == 33554432 ]]
d=$(mktemp -d "$mode-test$n-XXXXXXXX")
echo "Saving to $d"
adb pull /sys/fs/pstore/ "$d/pstore"
adb exec-out cat "$exp" > "$d/expdb.bin"
[[ $(stat -c%s "$d/expdb.bin") == 20971520 ]]
if [[ $mode == logs ]]; then
    if [[ -n "${T482L_LOG_DEST:-}" ]]; then
        scp -Cr "$d" "$T482L_LOG_DEST"
    else
        echo "Logs saved locally. Set T482L_LOG_DEST for automatic upload."
    fi
    exit 0
fi
[[ $(awk 'NR==1 {print $2}' "$img.sha256") == "$img" ]]
sha256sum -c "$img.sha256"
bytes=$(stat -c%s "$img")
[[ $bytes -gt 0 && $bytes -le 33554432 && $(head -c8 "$img") == ANDROID! ]]
adb exec-out cat "$boot" > "$d/boot.img"
[[ $(stat -c%s "$d/boot.img") == 33554432 ]]
adb push "$img" /tmp/t482l-test.img
adb exec-out cat /tmp/t482l-test.img | cmp "$img" -
# Clean expdb using the observed #51/#52 empty layout with LOG_EMMC_SIG.
truncate -s 20971520 "$d/clean.bin"
printf '\357\220\126\170' | dd of="$d/clean.bin" bs=1 seek=20971008 conv=notrunc status=none
adb push "$d/clean.bin" /tmp/t482l-clean.bin
adb exec-out cat /tmp/t482l-clean.bin | cmp "$d/clean.bin" -
adb shell "dd if=/tmp/t482l-clean.bin of=$exp bs=1048576 && sync"
adb exec-out cat "$exp" | cmp "$d/clean.bin" -
adb shell 'rm -f /sys/fs/pstore/* && test -z "$(ls -A /sys/fs/pstore)"'
adb shell "dd if=/tmp/t482l-test.img of=$boot bs=1048576 && sync"
adb exec-out cat "$boot" > "$d/readback.img"
[[ $(stat -c%s "$d/readback.img") == 33554432 ]]
cmp -n "$bytes" "$img" "$d/readback.img"
echo "Verified test #$n. Ready for adb reboot."
