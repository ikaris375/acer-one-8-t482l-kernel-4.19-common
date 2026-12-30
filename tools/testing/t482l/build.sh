#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0
set -euo pipefail
cd "$(dirname "$0")/../../.."
export PATH="${CLANG_DIR:-$HOME/clang-r383902}/bin:$PATH"
out=${OUT_DIR:-$HOME/t482l-build/common}
arm32=${CROSS_COMPILE_ARM32:-arm-linux-gnueabi-}
if ! command -v "${arm32}as" >/dev/null && [[ -z ${CROSS_COMPILE_ARM32:-} ]]; then
    arm32=arm-linux-gnueabihf-
fi
for tool in aarch64-linux-gnu-as "${arm32}as" clang ld.lld llvm-nm; do
    command -v "$tool"
done
clang --version
args=(O="$out" ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-gnu-
      CROSS_COMPILE=aarch64-linux-gnu- CROSS_COMPILE_ARM32="$arm32"
      LD=ld.lld AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy
      OBJDUMP=llvm-objdump STRIP=llvm-strip)
make "${args[@]}" acer_t482l_defconfig
make "${args[@]}" -j"${JOBS:-10}" Image.gz modules
gzip -t "$out/arch/arm64/boot/Image.gz"
llvm-nm "$out/vmlinux" > "$out/t482l-symbols.txt"
for symbol in jd9365_dy080018_iwxim31a_a1_wxga_boe8_lcm_drv acer_t482l_ili9881_lcm_drv mtk_eint_do_init; do
    grep -w "$symbol" "$out/t482l-symbols.txt"
done
sha256sum "$out/arch/arm64/boot/Image.gz"
