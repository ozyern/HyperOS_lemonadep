"""Fix a use-after-free in the 9 Pro's 64-bit Adreno Vulkan driver.

A framebuffer keeps one internal "pass instance", which points at the render pass
the framebuffer was created with. vkCmdBeginRenderPass reuses the instance without
updating that pointer. Vulkan lets an app destroy the first render pass and draw
with a compatible one, and HyperOS 4's launcher does: the driver then reads freed
memory in vkEndCommandBuffer and the launcher crashes at random.

The patch stores the current render pass in the instance when it is reused.
"""
import struct

HOOK = 0xF6018                      # str x5, [x19, #0x2d8]   (x5 = instance, x19 = pass state)
CONTEXT = {0xF6014: 0xF9410D05,     # ldr x5, [x8, #0x218]    (x8 = framebuffer)
           0xF6018: 0xF9016E65,
           0xF601C: 0xF9403E71}     # ldr x17, [x19, #0x78]   (so x17 is free before it)
CAVE = 0x1F8EA0                     # zero padding after the code, in its last page
CAVE_END = 0x1F9000


class AdrenoError(Exception):
    pass


def _b(src, dst):
    return 0x14000000 | ((dst - src) >> 2 & 0x3FFFFFF)


def _cbz_x(reg, src, dst):
    return 0xB4000000 | ((dst - src) >> 2 & 0x7FFFF) << 5 | reg


def patch(data):
    """Returns the patched driver, or None if it is patched already."""
    d = bytearray(data)
    word = lambda a: struct.unpack_from("<I", d, a)[0]
    put = lambda a, v: struct.pack_into("<I", d, a, v)
    code = [0xF9016E65,                          # str x5, [x19, #0x2d8]
            0xF9410E71,                          # ldr x17, [x19, #0x218]  current render pass
            _cbz_x(5, CAVE + 8, CAVE + 20),
            _cbz_x(17, CAVE + 12, CAVE + 20),
            0xF90104B1,                          # str x17, [x5, #0x208]
            _b(CAVE + 20, HOOK + 4)]
    if len(d) < CAVE_END:
        raise AdrenoError("not the driver this patch was made for")
    if word(HOOK) == _b(HOOK, CAVE) and [word(CAVE + 4 * i) for i in range(6)] == code:
        return None
    if any(word(a) != v for a, v in CONTEXT.items()) or any(d[CAVE:CAVE_END]):
        raise AdrenoError("not the driver this patch was made for")
    # grow the code segment over the padding so the new code is officially part of it
    phoff, = struct.unpack_from("<Q", d, 32)
    size, count = struct.unpack_from("<HH", d, 54)
    for i in range(count):
        p = phoff + i * size
        kind, flags = struct.unpack_from("<II", d, p)
        off, va, _, filesz, memsz = struct.unpack_from("<5Q", d, p + 8)
        if kind == 1 and flags & 1 and off == va and off + filesz == CAVE == off + memsz:
            struct.pack_into("<QQ", d, p + 32, CAVE_END - off, CAVE_END - off)
            break
    else:
        raise AdrenoError("code segment is not where it should be")
    for i, v in enumerate(code):
        put(CAVE + 4 * i, v)
    put(HOOK, _b(HOOK, CAVE))
    return bytes(d)
