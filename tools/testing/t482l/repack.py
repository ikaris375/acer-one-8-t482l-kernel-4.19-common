#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Make an offline T482L test image from a full unsigned v2 boot backup."""
import argparse
import gzip
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('backup', type=Path)
parser.add_argument('kernel', type=Path, help='common Image.gz')
parser.add_argument('output', type=Path)
parser.add_argument('--tools', type=Path,
                    default=Path.home() / 'rom/system/tools/mkbootimg',
                    help='AOSP directory containing mkbootimg.py and unpack_bootimg.py')
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--los23-2gb', type=Path, metavar='STOCK_BOOT',
                  help='Use a T482L LOS 23 boot image and the reviewed stock 2/32 DTB')
mode.add_argument('--test51-2gb', action='store_true',
                    help='Use the reviewed 2/32 partition dump and its ramoops layout')
args = parser.parse_args()


def require(test, message):
    if not test:
        raise SystemExit(message)


def unpack(image, directory):
    raw = subprocess.check_output([sys.executable, args.tools / 'unpack_bootimg.py',
                                   '--boot_img', image, '--out', directory,
                                   '--format=mkbootimg', '-0'])
    fields = raw.decode().split(chr(0))[:-1]
    return dict(zip(fields[::2], fields[1::2]))


def pack(fields, image):
    params = [item for pair in fields.items() for item in pair]
    subprocess.run([sys.executable, args.tools / 'mkbootimg.py', *params,
                    '--output', image], check=True)
    # AOSP writes zero here when second_size is zero. Keep the LK header.
    if '--second' not in fields:
        with image.open('r+b') as f:
            f.seek(28)
            f.write(int(fields['--second_offset'], 0).to_bytes(4, 'little'))
    return image.read_bytes()


require(args.backup.is_file() and args.kernel.is_file(), 'Expected regular files')
require(not args.output.exists(), 'Output already exists')
original = args.backup.read_bytes()
require(original.startswith(b'ANDROID!') and int.from_bytes(original[40:44], 'little') == 2,
        'Expected Android boot header v2')
require(original[-64:-60] != b'AVBf', 'AVB footer present, refusing to repack')
limit = len(original)
if args.test51_2gb or args.los23_2gb:
    stock = args.los23_2gb.read_bytes() if args.los23_2gb else original
    limit = len(stock)
    require(hashlib.sha256(stock).hexdigest() ==
            'fa2aa2d04ee07674aedadc535b53d7d6b881ca2cc13c6be93aa8811cf42ea8a0',
            'Expected the reviewed test 51 backup')
with gzip.open(args.kernel, 'rb') as kernel:
    require(kernel.read(60)[56:60] == b'ARMd', 'Expected gzip ARM64 Image')
    while kernel.read(1048576):
        pass

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    fields = unpack(args.backup, root / 'before')
    require(int(fields['--pagesize'], 0) == 2048 and '--dtb' in fields,
            'Expected T482L page size and separate DTB')
    require(int(fields['--kernel_offset'], 0) == 0x40080000,
            'Unexpected kernel load address')
    baseline = pack(fields, root / 'baseline.img')
    if args.test51_2gb:
        # This partition also contains old data beyond the active v2 image.
        # Compare every active byte except the regenerated 32-byte image ID.
        require(len(baseline) == 12873728 and baseline[:576] == original[:576]
                and baseline[608:] == original[608:len(baseline)],
                'Active stock image changed during repack')
        fields['--cmdline'] += (' ramoops.mem_address=0x47c90000 ramoops.mem_size=0xe0000'
                                ' ramoops.console_size=0x40000 ramoops.pmsg_size=0x10000'
                                ' ramoops.record_size=0x20000')
    else:
        require(baseline.ljust(len(original), bytes(1)) == original,
                'Original image does not round-trip exactly with AOSP tools')
    if args.los23_2gb:
        require(fields.get('--os_version', '').split('.')[0] == '16' and
                '--ramdisk' in fields and len(original) <= limit,
                'Expected a T482L Android 16 image with a ramdisk')
        for key, addr in (('--ramdisk_offset', 0x51b00000), ('--dtb_offset', 0x47880000),
                          ('--tags_offset', 0x47880000)):
            require(int(fields[key], 0) == addr, 'Unexpected LOS address ' + key)
        cmd = fields['--cmdline'].split()
        for token in ('ramoops.mem_address=0x47c90000', 'ramoops.mem_size=0xe0000',
                      'bootopt=64S3,32N2,64N2', 'firmware_class.path=/vendor/firmware'):
            require(token in cmd, 'Missing LOS parameter ' + token)
        ramdisk = Path(fields['--ramdisk'])
        blob = ramdisk.read_bytes()
        if blob.startswith(bytes.fromhex('1f8b')):
            blob = gzip.decompress(blob)
        elif not blob.startswith(b'070701'):
            blob = subprocess.check_output(['lz4', '-dc', ramdisk])
        require(blob.startswith(b'070701') and all(item in blob for item in
                (b'fstab.mt6761', b'fstab.mt8766', b'fileencryption=aes-256-xts')),
                'Missing T482L first-stage fstabs or FBE')
        fields['--dtb'] = unpack(args.los23_2gb, root / 'stock')['--dtb']
    fields['--kernel'] = str(args.kernel)
    if 'clk_ignore_unused' not in fields['--cmdline'].split():
        fields['--cmdline'] = (fields['--cmdline'] + ' clk_ignore_unused').strip()
    image = root / 'test.img'
    data = pack(fields, image)
    require(len(data) <= limit, 'Image exceeds backup size. Use full partition backup')
    after = unpack(image, root / 'after')
    for key in ('--kernel', '--ramdisk', '--dtb', '--second', '--recovery_dtbo'):
        if key in fields:
            require(Path(fields.pop(key)).read_bytes() == Path(after.pop(key)).read_bytes(),
                    'Component mismatch ' + key)
    require(fields == after, 'Header or cmdline mismatch')
    with args.output.open('xb') as output:
        output.write(data)
    print(f'Verified {args.output} ({len(data)} bytes). No device written.')
