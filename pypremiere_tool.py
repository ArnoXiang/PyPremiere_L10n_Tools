#!/usr/bin/env python3
"""
PyPremiere_L10n - Tool for working with Adobe Premiere Pro .prproj files.

Supports decompressing/recompressing project files and extracting,
replacing, and translating text content within them.
"""

import sys
import os

from lib.compression import decompress_prproj, compress_prproj, verify_prproj
from lib.text import list_texts, replace_text, extract_for_translation, apply_translation


def cmd_decompress(args):
    input_file = args[0]
    output_file = args[1] if len(args) > 1 else input_file.replace('.prproj', '.xml')

    xml_bytes = decompress_prproj(input_file, output_file)
    print(f"Decompressed: {input_file} -> {output_file}")
    print(f"XML size: {len(xml_bytes):,} bytes")


def cmd_compress(args):
    input_file = args[0]
    output_file = args[1] if len(args) > 1 else input_file.replace('.xml', '.prproj')

    with open(input_file, 'rb') as f:
        xml_content = f.read()

    compress_prproj(xml_content, output_file)
    print(f"Compressed: {input_file} -> {output_file}")
    print(f"Original size: {len(xml_content):,} bytes")
    print(f"Compressed size: {os.path.getsize(output_file):,} bytes")


def cmd_verify(args):
    info = verify_prproj(args[0])

    print(f"File: {info['file']}")
    valid_str = 'valid' if info['magic_valid'] else 'INVALID'
    print(f"  Magic: {info['magic'].hex()} ({valid_str})")
    print(f"  Method: {info['method']} ({info['method_name']})")
    print(f"  Flags: {info['flags']}")
    print(f"  OS byte: {info['os_byte']} (0x{info['os_byte']:02x})")

    if info['success']:
        print(f"  Decompression: SUCCESS ({info['decompressed_size']:,} bytes)")
        xml_str = 'Valid' if info['has_xml_declaration'] else 'Missing XML declaration'
        print(f"  XML structure: {xml_str}")
    else:
        print(f"  Decompression: FAILED - {info['error']}")


def cmd_list(args):
    list_texts(args[0])


def cmd_extract(args):
    extract_for_translation(args[0], args[1])


def cmd_apply(args):
    apply_translation(args[0], args[1], args[2])


def cmd_replace(args):
    prproj = args[0]
    output = args[1]
    old_text = args[2]
    new_text = args[3]
    replace_text(prproj, output, {old_text: new_text})


COMMANDS = {
    'decompress': (cmd_decompress, 1, 'decompress input.prproj [output.xml]'),
    'compress':   (cmd_compress,   1, 'compress input.xml [output.prproj]'),
    'verify':     (cmd_verify,     1, 'verify file.prproj'),
    'list':       (cmd_list,       1, 'list input.prproj'),
    'extract':    (cmd_extract,    2, 'extract input.prproj texts.json'),
    'apply':      (cmd_apply,      3, 'apply input.prproj texts.json output.prproj'),
    'replace':    (cmd_replace,    4, "replace input.prproj output.prproj 'old text' 'new text'"),
}


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("PyPremiere_L10n - Adobe Premiere Pro .prproj tool\n")
        print("Usage:")
        for name, (_, _, usage) in COMMANDS.items():
            print(f"  python pypremiere_tool.py {usage}")
        sys.exit(1)

    command = sys.argv[1]
    handler, min_args, usage = COMMANDS[command]
    args = sys.argv[2:]

    if len(args) < min_args:
        print(f"Usage: python pypremiere_tool.py {usage}")
        sys.exit(1)

    handler(args)
