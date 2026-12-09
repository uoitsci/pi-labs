"""List the files in an initramfs image without unpacking it (no cpio or
lsinitrd needed on the test host, only the decompressor's command)."""
import subprocess
from pathlib import Path

# Magic bytes -> decompress command (reads stdin, writes stdout)
_DECOMPRESSORS = {
    b"\x28\xb5\x2f\xfd": ["zstd", "-dc"],
    b"\x1f\x8b": ["gzip", "-dc"],
    b"\xfd7zXZ": ["xz", "-dc"],
    b"\x02\x21\x4c\x18": ["lz4", "-dc"],
}


def _read_newc(data: bytes, pos: int, names: set) -> int:
    """Add the entry names of the "newc" cpio archive at pos; return the
    offset just past its trailer."""
    while True:
        if data[pos:pos + 6] not in (b"070701", b"070702"):
            raise ValueError(f"no cpio header at offset {pos}")
        namesize = int(data[pos + 94:pos + 102], 16)
        filesize = int(data[pos + 54:pos + 62], 16)
        name = data[pos + 110:pos + 110 + namesize - 1].decode()
        pos = (pos + 110 + namesize + 3) & ~3
        pos = (pos + filesize + 3) & ~3
        if name == "TRAILER!!!":
            return pos
        names.add(name.removeprefix("./"))


def initramfs_files(path: Path) -> set:
    """Paths in the initramfs (no leading / or ./), e.g. "usr/bin/rpi-bootdev-tag".

    An initramfs is one or more cpio archives back to back, each plain or
    compressed (initramfs-tools puts an uncompressed one, with firmware, before
    the compressed main one). A compressed archive is taken to run to the end."""
    raw = path.read_bytes()
    names = set()
    pos = 0
    while pos < len(raw):
        if raw[pos:pos + 4] == b"0707":
            pos = _read_newc(raw, pos, names)
        elif raw[pos] == 0:
            pos += 1  # padding between archives
        else:
            for magic, cmd in _DECOMPRESSORS.items():
                if raw.startswith(magic, pos):
                    out = subprocess.run(cmd, input=raw[pos:], capture_output=True, check=True).stdout
                    end = 0
                    while end < len(out) and out[end:end + 4] == b"0707":
                        end = _read_newc(out, end, names)
                    return names
            raise ValueError(f"{path}: unknown data at offset {pos}: {raw[pos:pos + 8].hex()}")
    return names
