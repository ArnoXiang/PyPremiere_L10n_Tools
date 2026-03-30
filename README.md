# PyPremiere_L10n

A Python tool for programmatically reading and modifying text in Adobe Premiere Pro `.prproj` project files. Built for localization workflows — extract text, translate it, and repackage the project.

## How .prproj files work

Premiere Pro project files are **gzip-compressed XML** with a non-standard OS byte (`0x13`). Standard gzip tools write a different OS byte, which can cause Premiere to reject the file as corrupt. This tool handles that correctly.

Text content (titles, lower thirds, captions) is stored inside the XML as base64-encoded binary blobs in `ArbVideoComponentParam` elements with the name "Source Text". This tool parses that binary format to extract and replace the actual rendered text.

For a deep technical dive, see [Adobe_Premiere_Pro_Project_File_Format.md](Adobe_Premiere_Pro_Project_File_Format.md).

## Requirements

Python 3.x — no external dependencies (stdlib only).

## Usage

All commands go through `pypremiere_tool.py`:

### Inspect a project file

```bash
# Verify file integrity and show header info
python pypremiere_tool.py verify project.prproj

# List all text layers
python pypremiere_tool.py list project.prproj
```

### Decompress / recompress

```bash
# Decompress to raw XML (for manual inspection)
python pypremiere_tool.py decompress project.prproj [output.xml]

# Recompress XML back to .prproj
python pypremiere_tool.py compress project.xml [output.prproj]
```

### Localization workflow

```bash
# 1. Extract all text to a JSON translation file
python pypremiere_tool.py extract project.prproj texts.json

# 2. Edit texts.json with your translations...

# 3. Apply translations back to a new project file
python pypremiere_tool.py apply project.prproj texts.json translated.prproj
```

### Quick text replacement

```bash
python pypremiere_tool.py replace project.prproj output.prproj 'Hello World' 'Hola Mundo'
```

## Project structure

```
PyPremiere_L10n/
├── pypremiere_tool.py          # CLI entry point (all commands)
├── lib/
│   ├── compression.py      # Gzip decompress/compress with Premiere-compatible headers
│   └── text.py             # Source Text binary parsing, extraction, and replacement
└── Adobe_Premiere_Pro_Project_File_Format.md   # Technical whitepaper
```
