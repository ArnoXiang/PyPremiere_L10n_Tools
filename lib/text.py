"""
Extract and modify text content in Adobe Premiere Pro .prproj files.

Handles the binary "Source Text" parameters that contain the actual
rendered text content (not just the layer names).
"""

import base64
import json
import struct
import re

from .compression import decompress_prproj, compress_prproj


def extract_text_from_binary(binary_data):
    """Extract text string from AE Source Text binary format."""
    # Search backwards for the pattern: length(4 bytes) + text + null padding
    for i in range(len(binary_data) - 10, 50, -1):
        potential_len = struct.unpack('<I', binary_data[i:i+4])[0]
        if 1 <= potential_len <= 500:
            text_start = i + 4
            text_end = text_start + potential_len
            if text_end <= len(binary_data):
                try:
                    text = binary_data[text_start:text_end].decode('utf-8')
                    if text.isprintable() or '\r' in text or '\n' in text:
                        if any(c.isalpha() for c in text):
                            return text, i, text_start
                except Exception:
                    pass
    return None, None, None


def modify_text_in_binary(binary_data, new_text):
    """Replace text in AE Source Text binary format."""
    old_text, len_offset, text_offset = extract_text_from_binary(binary_data)

    if old_text is None:
        raise ValueError("Could not find text in binary data")

    old_text_bytes = old_text.encode('utf-8')
    new_text_bytes = new_text.encode('utf-8')

    # Keep everything before the length field
    result = bytearray(binary_data[:len_offset])

    # Add new length (4 bytes LE)
    result.extend(struct.pack('<I', len(new_text_bytes)))

    # Add new text
    result.extend(new_text_bytes)

    # Determine original padding/footer
    old_end = text_offset + len(old_text_bytes)
    remaining = binary_data[old_end:]

    null_count = 0
    for b in remaining:
        if b == 0:
            null_count += 1
        else:
            break

    # Add padding to maintain 4-byte alignment
    padding_needed = (4 - (len(new_text_bytes) % 4)) % 4
    if padding_needed == 0:
        padding_needed = 4
    result.extend(b'\x00' * padding_needed)

    # Add any remaining non-null data
    if null_count < len(remaining):
        result.extend(remaining[null_count:])

    return bytes(result), old_text


def find_source_text_params(xml_content):
    """Find all ArbVideoComponentParam elements with Source Text."""
    pattern = (
        r'(<ArbVideoComponentParam[^>]*>.*?<Name>Source Text</Name>.*?'
        r'<StartKeyframeValue[^>]*>)(.*?)(</StartKeyframeValue>.*?'
        r'</ArbVideoComponentParam>)'
    )

    matches = []
    for match in re.finditer(pattern, xml_content, re.DOTALL):
        b64_data = match.group(2).strip()
        if b64_data:
            try:
                binary_data = base64.b64decode(b64_data)
                text, _, _ = extract_text_from_binary(binary_data)
                if text:
                    matches.append({
                        'full_match': match.group(0),
                        'prefix': match.group(1),
                        'b64_data': b64_data,
                        'suffix': match.group(3),
                        'start': match.start(),
                        'end': match.end(),
                        'text': text,
                        'binary_data': binary_data
                    })
            except Exception:
                pass

    return matches


def list_texts(prproj_path):
    """List all text content in the prproj file."""
    xml_content = decompress_prproj(prproj_path).decode('utf-8')
    texts = find_source_text_params(xml_content)

    print(f"Found {len(texts)} text layers in {prproj_path}:\n")
    for i, item in enumerate(texts):
        display_text = item['text'].replace('\r', '\u21b5\n  ')
        print(f"[{i}] {display_text}")
        print()

    return texts


def replace_text(prproj_path, output_path, replacements):
    """
    Replace text content in prproj file.

    replacements: dict mapping old_text -> new_text
                  or list of (index, new_text) tuples
    """
    xml_content = decompress_prproj(prproj_path).decode('utf-8')
    texts = find_source_text_params(xml_content)

    texts_with_idx = [(i, t) for i, t in enumerate(texts)]
    modified_count = 0

    if isinstance(replacements, dict):
        for idx, item in reversed(texts_with_idx):
            if item['text'] in replacements:
                new_text = replacements[item['text']]
                new_binary, old_text = modify_text_in_binary(item['binary_data'], new_text)
                new_b64 = base64.b64encode(new_binary).decode('ascii')

                new_element = item['prefix'] + new_b64 + '\n\t\t' + item['suffix']
                xml_content = xml_content[:item['start']] + new_element + xml_content[item['end']:]

                print(f"Replaced: '{old_text[:40]}...' -> '{new_text[:40]}...'")
                modified_count += 1
    else:
        for idx, new_text in sorted(replacements, key=lambda x: x[0], reverse=True):
            if 0 <= idx < len(texts):
                item = texts[idx]
                new_binary, old_text = modify_text_in_binary(item['binary_data'], new_text)
                new_b64 = base64.b64encode(new_binary).decode('ascii')

                new_element = item['prefix'] + new_b64 + '\n\t\t' + item['suffix']
                xml_content = xml_content[:item['start']] + new_element + xml_content[item['end']:]

                print(f"Replaced [{idx}]: '{old_text[:40]}...' -> '{new_text[:40]}...'")
                modified_count += 1

    compress_prproj(xml_content, output_path)
    print(f"\nModified {modified_count} text(s), saved to: {output_path}")


def extract_for_translation(prproj_path, output_file):
    """Extract all texts to a JSON file for translation."""
    xml_content = decompress_prproj(prproj_path).decode('utf-8')
    texts = find_source_text_params(xml_content)

    data = {
        "source": prproj_path,
        "texts": [
            {"index": i, "text": item['text']}
            for i, item in enumerate(texts)
        ]
    }

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Extracted {len(texts)} texts to: {output_file}")


def apply_translation(prproj_path, translation_file, output_path):
    """Apply translations from a JSON file."""
    with open(translation_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    replacements = [
        (item['index'], item['text'])
        for item in data['texts']
    ]

    print(f"Found {len(replacements)} translations to apply")
    replace_text(prproj_path, output_path, replacements)
