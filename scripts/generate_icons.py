"""Render the package's simple archive glyph using only the standard library."""
from pathlib import Path
import struct
import zlib


def render(size):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))
    pixels = bytearray()
    for y in range(size):
        pixels.append(0)
        for x in range(size):
            px, py = x / size, y / size
            color = (30, 55, 75, 255)
            if 0.22 < px < 0.78 and 0.20 < py < 0.80:
                color = (63, 183, 163, 255)
            if 0.28 < px < 0.72 and 0.29 < py < 0.35:
                color = (239, 249, 246, 255)
            if 0.44 < px < 0.56 and 0.45 < py < 0.69:
                color = (239, 249, 246, 255)
            if 0.55 < py < 0.72 and abs(px - 0.5) < (py - 0.55):
                color = (239, 249, 246, 255)
            pixels.extend(color)
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(bytes(pixels), 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "packages/cli"
    for name, size in (("ICON.PNG", 64), ("ICON_256.PNG", 256)):
        (root / name).write_bytes(render(size))
