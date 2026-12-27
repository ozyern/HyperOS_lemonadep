"""Extract partitions from a raw super.img (tools/lpunpack predates the
virtual A/B header that every current Xiaomi super uses)."""
import os
import struct

GEOMETRY_MAGIC, HEADER_MAGIC = 0x616C4467, 0x414C5030
SECTOR = 512
TARGET_LINEAR, TARGET_ZERO = 0, 1


def extract(super_img, out_dir, parts):
    """Write <part>.img for each wanted partition (slot a, or unsuffixed).
    Returns the names found."""
    with open(super_img, "rb") as f:
        f.seek(4096)
        if struct.unpack("<I", f.read(4))[0] != GEOMETRY_MAGIC:
            raise ValueError("%s is not a super image" % super_img)
        base = 4096 * 3
        f.seek(base)
        head = f.read(128)
        magic, _major, _minor, size = struct.unpack_from("<IHHI", head)
        if magic != HEADER_MAGIC:
            raise ValueError("%s has no LP metadata" % super_img)
        tables = [struct.unpack_from("<III", head, 80 + 12 * i) for i in range(4)]

        def rows(i):
            off, num, esz = tables[i]
            f.seek(base + size + off)
            data = f.read(num * esz)
            return [data[n * esz:(n + 1) * esz] for n in range(num)]

        extents = [struct.unpack_from("<QIQI", r) for r in rows(1)]
        if len(rows(3)) != 1:
            raise ValueError("super spans several block devices")
        found = []
        for r in rows(0):
            name = r[:36].split(b"\0")[0].decode()
            _attrs, first, count, _group = struct.unpack_from("<IIII", r, 36)
            part = name[:-2] if name.endswith("_a") else name
            if part not in parts or not count:
                continue
            with open(os.path.join(out_dir, part + ".img"), "wb") as o:
                for sectors, kind, start, _src in extents[first:first + count]:
                    left = sectors * SECTOR
                    if kind == TARGET_ZERO:
                        o.seek(left, os.SEEK_CUR)
                        continue
                    f.seek(start * SECTOR)
                    while left:
                        buf = f.read(min(left, 1 << 22))
                        if not buf:
                            raise ValueError("%s is truncated" % super_img)
                        o.write(buf)
                        left -= len(buf)
                o.truncate(o.tell())
            found.append(part)
    return found
