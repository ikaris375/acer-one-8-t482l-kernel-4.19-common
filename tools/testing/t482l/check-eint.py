#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Run the actual EINT init loop on a host with mock DT properties and MMIO."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[3]
source = (root / 'drivers/pinctrl/mediatek/mtk-eint.c').read_text()
start = source.index('static unsigned int mtk_eint_hw_init(')
end = source.index(chr(10) + '}', start) + 2
harness = '''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#define __iomem
struct device_node { bool mt6761, legacy, modern; };
struct device { struct device_node *of_node; };
struct regs { unsigned int dom_en, mask_set; };
struct hw { unsigned int ap_num; };
struct mtk_eint {
    struct device *dev;
    unsigned char *base;
    struct regs *regs;
    struct hw *hw;
};
static bool of_device_is_compatible(struct device_node *np, const char *name)
{
    assert(!strcmp(name, "mediatek,mt6761-pinctrl"));
    return np->mt6761;
}
static bool of_property_read_bool(struct device_node *np, const char *key)
{
    if (!strcmp(key, "reg_bases")) return np->modern;
    assert(!strcmp(key, "mediatek,pctl-regmap"));
    return np->legacy;
}
static unsigned char bank[4096];
static unsigned int writes[4096];
static void writel(unsigned int value, unsigned char *address)
{
    assert(value == 0xffffffff);
    assert(address >= bank && address < bank + sizeof(bank));
    writes[address - bank]++;
}
''' + source[start:end] + '''
int main(void)
{
    struct regs regs = { 0x400, 0xc0 };
    struct hw hw = { 160 };
    for (int flags = 0; flags < 8; ++flags) {
        struct device_node np = { flags & 1, flags & 2, flags & 4 };
        struct device dev = { &np };
        struct mtk_eint eint = { &dev, bank, &regs, &hw };
        memset(writes, 0, sizeof(writes));
        assert(mtk_eint_hw_init(&eint) == 0);
        for (int i = 0; i < 5; ++i) {
            assert(writes[0x400 + 4*i] == 1);
            assert(writes[0xc0 + 4*i] == (flags != 3));
            writes[0x400 + 4*i] = writes[0xc0 + 4*i] = 0;
        }
        for (int i = 0; i < 4096; ++i) assert(!writes[i]);
    }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'check-eint'
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-x', 'c', '-', '-o', exe],
                   input=harness, text=True, check=True)
    subprocess.run([exe], check=True)
print('PASS: EINT writes for all eight DT property combinations')
