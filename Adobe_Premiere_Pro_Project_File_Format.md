# Understanding Adobe Premiere Pro Project File Compression

## A Technical Whitepaper for Localization Practitioners

---

## Abstract

Adobe Premiere Pro stores project data in `.prproj` files, which appear to be proprietary binary files. This whitepaper documents the actual file format—gzip-compressed XML with a non-standard header—and explains why standard compression tools fail to properly repackage modified projects. We also examine how text content is stored within the XML structure, providing essential knowledge for localization workflows.

---

## 1. Introduction

When localizing video projects, translators often need to modify text elements such as titles, lower thirds, and captions directly in project files. Adobe Premiere Pro's `.prproj` format initially appears opaque, but understanding its structure enables programmatic text extraction and replacement.

This whitepaper documents findings from reverse-engineering the `.prproj` format and provides practical guidance for localization workflows.

---

## 2. File Format Discovery

### 2.1 Initial Observation

Renaming a `.prproj` file to `.zip` and opening it with archive utilities sometimes works, leading many to conclude the format is ZIP-based. However, this is misleading—the file is actually **gzip-compressed**, not a ZIP archive.

### 2.2 Magic Bytes Analysis

Every file format begins with identifying bytes called "magic numbers." Examining a `.prproj` file reveals:

```
Offset  Bytes       Meaning
------  ----------  ------------------
0x00    1F 8B       Gzip magic number
0x02    08          Compression method (deflate)
0x03    00          Flags
0x04    00 00 00 00 Modification time
0x08    00          Extra flags
0x09    13          Operating system
```

The bytes `1F 8B` definitively identify this as **gzip format**, not ZIP (which would begin with `50 4B`, the ASCII characters "PK").

### 2.3 Why ZIP Tools Sometimes Work

Some ZIP utilities auto-detect gzip streams and decompress them transparently. This creates the illusion that the file is a ZIP archive. However, these tools typically fail during recompression because they create actual ZIP archives rather than gzip streams.

---

## 3. The Gzip Header Problem

### 3.1 Standard Gzip Structure

The gzip format (RFC 1952) defines a 10-byte header:

| Offset | Size | Field | Description |
|--------|------|-------|-------------|
| 0 | 2 | Magic | Always `1F 8B` |
| 2 | 1 | Method | Compression method (8 = deflate) |
| 3 | 1 | Flags | Feature flags |
| 4 | 4 | MTime | Modification timestamp |
| 8 | 1 | XFL | Extra flags for compression level |
| 9 | 1 | OS | Operating system identifier |

### 3.2 The OS Byte Issue

The **OS byte** at offset 9 identifies which operating system created the file. Standard values include:

| Value | Operating System |
|-------|------------------|
| 0 | FAT filesystem |
| 3 | Unix |
| 7 | Macintosh |
| 11 | NTFS filesystem |
| 255 | Unknown |

Adobe Premiere Pro uses **OS byte value 19 (0x13)**, which is not defined in the gzip specification. This appears to be an Adobe-specific identifier.

### 3.3 Why Standard Tools Fail

When you decompress a `.prproj` file and recompress it with standard gzip tools:

```bash
# Decompress
gunzip -c project.prproj > project.xml

# Modify XML...

# Recompress (FAILS in Premiere)
gzip -c project.xml > project.prproj
```

The recompressed file will have OS byte `03` (Unix) or `07` (Mac) instead of `19`. Premiere Pro appears to validate this byte and may reject files with unexpected values, reporting them as "corrupt."

### 3.4 Correct Recompression

To create Premiere-compatible files, you must manually construct the gzip header:

```python
import zlib
import struct

def compress_prproj(xml_content, output_path):
    # Compress using deflate
    compressor = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
    compressed = compressor.compress(xml_content) + compressor.flush()

    # Build header with OS byte = 19
    header = struct.pack('<2sBBIBB',
        b'\x1f\x8b',  # Magic
        8,            # Method (deflate)
        0,            # Flags
        0,            # MTime
        0,            # XFL
        19            # OS byte (Adobe's value)
    )

    # Calculate trailer (CRC32 + original size)
    crc = zlib.crc32(xml_content) & 0xffffffff
    size = len(xml_content) & 0xffffffff
    trailer = struct.pack('<II', crc, size)

    # Write complete file
    with open(output_path, 'wb') as f:
        f.write(header + compressed + trailer)
```

---

## 4. XML Structure Overview

### 4.1 Root Structure

Once decompressed, the project file is UTF-8 encoded XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<PremiereData Version="3">
    <Project ObjectRef="1"/>
    <Project ObjectID="1" ClassID="..." Version="43">
        <!-- Project data -->
    </Project>
    <!-- Additional objects -->
</PremiereData>
```

### 4.2 Object Reference System

Premiere uses an object-reference system where elements reference each other by ID:

```xml
<Clip ObjectID="123" ...>
    <Source ObjectRef="456"/>
</Clip>

<MediaSource ObjectID="456" ...>
    <!-- Source data -->
</MediaSource>
```

This allows complex relationships while maintaining a relatively flat XML structure.

---

## 5. Text Content Storage

### 5.1 The InstanceName Misconception

Text layers have an `<InstanceName>` element that displays readable text:

```xml
<VideoFilterComponent ObjectID="494" ...>
    <Component Version="6">
        <DisplayName>Text</DisplayName>
        <InstanceName>Have your next
birthday party at
Monterey Skates!</InstanceName>
    </Component>
    <MatchName>AE.ADBE Text</MatchName>
</VideoFilterComponent>
```

**Important:** `<InstanceName>` is only a label shown in Premiere's UI panels. Modifying it does not change the rendered text in the video.

### 5.2 Actual Text Storage

Rendered text is stored in `<ArbVideoComponentParam>` elements with the name "Source Text":

```xml
<ArbVideoComponentParam ObjectID="1089" ...>
    <Name>Source Text</Name>
    <StartKeyframeValue Encoding="base64" BinaryHash="...">
        MAIAAAAAAABEMyIRDAAAAAAABgAKAAQABgAAAGQA...
    </StartKeyframeValue>
</ArbVideoComponentParam>
```

The actual text is embedded within **binary data** that is **base64-encoded**.

### 5.3 Binary Text Format

Decoding the base64 data reveals a binary structure containing:

1. **Header/metadata** (~380 bytes)
2. **Font information** (font family name as null-terminated string)
3. **Text length** (4-byte little-endian integer)
4. **Text content** (UTF-8 encoded string)
5. **Null padding** (for alignment)

Example structure (hexadecimal):

```
Offset  Content
------  -----------------------------------------------
0x000   [Header and style data - ~500 bytes]
0x17C   "Aleo-Black" [font name]
0x204   32 00 00 00  [length: 50 bytes, little-endian]
0x208   "Have your next\rbirthday party at \rMonterey Skates!"
```

### 5.4 Line Breaks

Text uses **carriage return** (`\r`, byte `0x0D`) for line breaks, not newline (`\n`, byte `0x0A`). This is consistent with legacy Mac text conventions that After Effects (the underlying text engine) inherited.

---

## 6. Localization Workflow

### 6.1 Text Extraction Process

1. Decompress the `.prproj` file using gzip
2. Parse the XML to find `<ArbVideoComponentParam>` elements with `<Name>Source Text</Name>`
3. Decode the base64 `<StartKeyframeValue>` content
4. Extract the text string from the binary data (located near the end, preceded by a 4-byte length field)

### 6.2 Text Replacement Process

1. Encode the new translated text as UTF-8
2. Update the 4-byte length field to match the new text length
3. Replace the text content in the binary data
4. Adjust null padding for 4-byte alignment
5. Re-encode to base64
6. Update the XML
7. Recompress with correct gzip header (OS byte = 19)

### 6.3 Considerations

- **Character encoding:** Ensure UTF-8 encoding for international characters
- **Text length:** Longer translations may affect layout; coordinate with video editors
- **Line breaks:** Preserve `\r` characters for multi-line text
- **Font support:** Verify fonts support target language characters
- **Binary hash:** The `BinaryHash` attribute appears to be a format identifier, not a content checksum, and typically does not require modification

---

## 7. Tools and Implementation

### 7.1 Python Dependencies

The compression and XML handling require only Python standard library modules:

- `gzip` - For reading gzip streams
- `zlib` - For low-level compression with custom headers
- `struct` - For binary data packing/unpacking
- `base64` - For base64 encoding/decoding
- `re` - For XML pattern matching

### 7.2 Sample Implementation

A reference implementation is provided in `prproj_text_tool.py`, which offers:

- `list` - Display all text content in a project
- `extract` - Export texts to a translation-friendly format
- `apply` - Import translated texts back into the project
- `replace` - Direct text substitution

---

## 8. Limitations and Caveats

### 8.1 Version Compatibility

This analysis is based on Premiere Pro project files circa 2024-2025. Adobe may modify the format in future versions.

### 8.2 Complex Text Features

Advanced text features (per-character styling, animations, expressions) involve additional binary data structures not fully documented here.

### 8.3 Motion Graphics Templates

Text in Motion Graphics Templates (`.mogrt`) may use different storage mechanisms and require separate analysis.

### 8.4 Validation

Always test modified project files in Premiere Pro before delivering to clients. Create backups of original files.

---

## 9. Conclusion

Adobe Premiere Pro's `.prproj` format is gzip-compressed XML with a non-standard OS byte (19) in the header. Text content is stored as binary data within base64-encoded parameter values, not in the human-readable `<InstanceName>` fields.

Understanding these implementation details enables localization practitioners to:

1. Programmatically extract text for translation
2. Reintegrate translations without manual re-editing
3. Build automated localization pipelines for video projects

The key insight is that standard compression tools fail not due to proprietary encryption, but simply due to a non-standard byte in an otherwise standard format.

---

## References

1. RFC 1952 - GZIP File Format Specification
2. Adobe Premiere Pro SDK Documentation
3. After Effects Text Layer Specification (internal format basis)

---

## Appendix A: Quick Reference

### Identifying a .prproj File

```bash
file project.prproj
# Output: gzip compressed data, original size modulo 2^32 XXXXXXX
```

### Viewing Header Bytes

```bash
xxd project.prproj | head -1
# Output: 00000000: 1f8b 0800 0000 0000 0013 ...
#                   ^^^^                  ^^
#                   gzip magic            OS byte (19)
```

### Manual Decompression

```bash
gunzip -c project.prproj > project.xml
```

### Searching for Text Content

```bash
grep -n "Source Text" project.xml
```

---

## Appendix B: Gzip vs ZIP Comparison

| Characteristic | Gzip | ZIP |
|----------------|------|-----|
| Magic bytes | `1F 8B` | `50 4B` ("PK") |
| File structure | Single compressed stream | Archive with multiple entries |
| Directory support | No | Yes |
| Compression | Deflate | Deflate (and others) |
| Premiere Pro uses | **Yes** | No |

This distinction is critical: attempting to create a ZIP file will always fail, regardless of compression settings.
