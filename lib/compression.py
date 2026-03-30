"""
Decompress and recompress Adobe Premiere Pro .prproj files.

Premiere Pro uses gzip compression with a non-standard OS byte (0x13 = 19).
Standard gzip tools use different OS values which may cause Premiere to
reject the file as corrupt.
"""

import gzip
import zlib
import struct
import os


def decompress_prproj(input_path, output_path=None):
    """
    Decompress a .prproj file and return the raw XML bytes.

    If output_path is provided, also writes the XML to that file.
    """
    with gzip.open(input_path, 'rb') as f:
        xml_bytes = f.read()

    if output_path is not None:
        with open(output_path, 'wb') as f:
            f.write(xml_bytes)

    return xml_bytes


def compress_prproj(xml_content, output_path, os_byte=19):
    """
    Compress XML content to .prproj format with Premiere-compatible header.

    Args:
        xml_content: XML as str or bytes.
        output_path: Path for the output .prproj file.
        os_byte: OS identifier byte (19 = Premiere's custom value).
    """
    if isinstance(xml_content, str):
        xml_content = xml_content.encode('utf-8')

    compressor = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
    compressed = compressor.compress(xml_content) + compressor.flush()

    # Build gzip header manually
    # Format: magic(2) + method(1) + flags(1) + mtime(4) + xfl(1) + os(1)
    header = struct.pack('<2sBBIBB',
        b'\x1f\x8b',  # Magic number
        8,             # Compression method (deflate)
        0,             # Flags (no extras)
        0,             # MTime (none)
        0,             # XFL
        os_byte        # OS byte (19 for Premiere)
    )

    crc = zlib.crc32(xml_content) & 0xffffffff
    size = len(xml_content) & 0xffffffff
    trailer = struct.pack('<II', crc, size)

    with open(output_path, 'wb') as f:
        f.write(header)
        f.write(compressed)
        f.write(trailer)


def verify_prproj(file_path):
    """Verify a .prproj file can be decompressed and return header info."""
    with open(file_path, 'rb') as f:
        header = f.read(10)

    magic, method, flags, mtime, xfl, os_byte = struct.unpack('<2sBBIBB', header)

    info = {
        'file': file_path,
        'magic': magic,
        'magic_valid': magic == b'\x1f\x8b',
        'method': method,
        'method_name': 'deflate' if method == 8 else 'unknown',
        'flags': flags,
        'os_byte': os_byte,
    }

    try:
        with gzip.open(file_path, 'rb') as f:
            content = f.read()
        info['decompressed_size'] = len(content)
        info['has_xml_declaration'] = content.startswith(b'<?xml')
        info['success'] = True
    except Exception as e:
        info['success'] = False
        info['error'] = str(e)

    return info
