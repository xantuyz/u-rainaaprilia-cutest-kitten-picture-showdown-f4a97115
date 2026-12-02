#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown — entry program.

Copies the bundled AI-generated kitten image (kitten.jpg) to
<output-dir>/entry.png and verifies the copy before finishing.

Standard library only — no third-party dependencies, no network.
Deterministic: a pure byte copy, so every run writes identical bytes.

Output directory: sys.argv[1] if given, else $MAKEFUN_OUTPUT_DIR,
else /output.
"""

import hashlib
import os
import struct
import sys

ASSET_NAME = "kitten.jpg"
EXPECTED_SHA256 = "52296af404e8b0e6a7429b928d6177ab24920fbddd34c0f473cd1500b2f76e53"
MAX_BYTES = 1048576
MAX_DIMENSION = 1024

JPEG_SOI = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def asset_path():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, ASSET_NAME)


def output_dir():
    if len(sys.argv) > 1 and sys.argv[1]:
        return sys.argv[1]
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        return env
    return "/output"


def jpeg_dimensions(data):
    """Read width/height from a JPEG byte string (no PIL)."""
    if not data.startswith(JPEG_SOI):
        raise ValueError("not a JPEG file")
    pos = 2
    while pos + 9 < len(data):
        if data[pos] != 0xFF:
            raise ValueError("bad JPEG marker at offset %d" % pos)
        marker = data[pos + 1]
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        size = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if size < 2:
            raise ValueError("bad JPEG segment size")
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        pos += 2 + size
    raise ValueError("no JPEG SOF frame found")


def png_dimensions(data):
    """Read width/height from a PNG byte string (no PIL)."""
    if not data.startswith(PNG_MAGIC):
        raise ValueError("not a PNG file")
    if len(data) < 24:
        raise ValueError("PNG too short for IHDR")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def main():
    src = asset_path()
    with open(src, "rb") as f:
        data = f.read()

    if len(data) > MAX_BYTES:
        raise SystemExit("asset exceeds 1 MiB: %d bytes" % len(data))
    if data.startswith(PNG_MAGIC):
        width, height = png_dimensions(data)
        fmt = "PNG"
    elif data.startswith(JPEG_SOI):
        width, height = jpeg_dimensions(data)
        fmt = "JPEG"
    else:
        raise SystemExit("asset is neither PNG nor JPEG (bad magic bytes)")
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise SystemExit("asset too large: %dx%d" % (width, height))
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit("asset SHA-256 mismatch: %s" % digest)

    out_dir = output_dir()
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "entry.png")
    with open(dest, "wb") as f:
        f.write(data)
    os.chmod(dest, 0o644)

    # Verify the written copy is byte-identical to the asset.
    with open(dest, "rb") as f:
        written = f.read()
    if hashlib.sha256(written).hexdigest() != EXPECTED_SHA256:
        raise SystemExit("written entry.png SHA-256 mismatch")
    # Re-check the written copy's format, dimensions and permissions:
    # the gate reads this file, so a bad copy must fail loudly here.
    if written.startswith(PNG_MAGIC):
        w2, h2 = png_dimensions(written)
    elif written.startswith(JPEG_SOI):
        w2, h2 = jpeg_dimensions(written)
    else:
        raise SystemExit("written entry.png has bad magic bytes")
    if (w2, h2) != (width, height):
        raise SystemExit("written entry.png dimensions changed: %dx%d" % (w2, h2))
    if len(written) > MAX_BYTES:
        raise SystemExit("written entry.png exceeds 1 MiB: %d bytes" % len(written))
    mode = os.stat(dest).st_mode & 0o777
    if mode != 0o644:
        raise SystemExit("written entry.png mode is %o, expected 644" % mode)

    print("wrote %s (%s, %dx%d, %d bytes, sha256 %s)"
          % (dest, fmt, width, height, len(written), digest))


if __name__ == "__main__":
    main()
