"""Generate a deterministic G icon without a GUI or third-party dependencies."""
import struct
import zlib
from pathlib import Path

GLYPH = ("01110", "10001", "10000", "10111", "10001", "10001", "01110")


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(size):
    scale = max(1, size // 10)
    left, top = (size - 5 * scale) // 2, (size - 7 * scale) // 2
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            gx, gy = (x - left) // scale, (y - top) // scale
            white = 0 <= gx < 5 and 0 <= gy < 7 and GLYPH[gy][gx] == "1"
            rows.extend((255, 255, 255, 255) if white else (0, 120, 212, 255))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def main():
    sizes = (16, 32, 48, 256)
    images = [png(size) for size in sizes]
    offset = 6 + len(sizes) * 16
    entries = []
    for size, data in zip(sizes, images):
        entries.append(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    output = Path(__file__).with_name("icon.ico")
    output.write_bytes(struct.pack("<HHH", 0, 1, len(sizes)) + b"".join(entries + images))
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
