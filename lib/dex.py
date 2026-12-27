"""Just enough DEX reading to ask "does this class have this member?"."""
import struct
import zipfile


def _uleb(b, o):
    r = s = 0
    while True:
        x = b[o]
        o += 1
        r |= (x & 127) << s
        s += 7
        if x < 128:
            return r, o


def dex_files(path):
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith(".dex"):
                yield z.read(n)


class _Dex:
    def __init__(self, b):
        self.b = b
        (ns, os_, nt, ot, np, op, self.nf, self.of, self.nm, self.om,
         self.nc, self.oc) = struct.unpack_from("<12I", b, 56)
        s = self.s = []
        for i in range(ns):
            _, o = _uleb(b, struct.unpack_from("<I", b, os_ + 4 * i)[0])
            s.append(b[o:b.index(b"\0", o)].decode("utf-8", "replace"))
        t = self.t = [s[struct.unpack_from("<I", b, ot + 4 * i)[0]] for i in range(nt)]
        self.p = []
        for i in range(np):
            _, r, po = struct.unpack_from("<3I", b, op + 12 * i)
            self.p.append("(%s)%s" % ("".join(t[k] for k in self._list(po)), t[r]))

    def _list(self, off):
        if not off:
            return ()
        n = struct.unpack_from("<I", self.b, off)[0]
        return struct.unpack_from("<%dH" % n, self.b, off + 4)

    def field(self, i):
        c, ty, n = struct.unpack_from("<HHI", self.b, self.of + 8 * i)
        return self.t[c], self.s[n] + ":" + self.t[ty]

    def method(self, i):
        c, pr, n = struct.unpack_from("<HHI", self.b, self.om + 8 * i)
        return self.t[c], self.s[n] + self.p[pr]

    def classes(self):
        for i in range(self.nc):
            ci, _af, su, ifs, _src, _ann, cd, _sv = struct.unpack_from("<8I", self.b, self.oc + 32 * i)
            members = set()
            if cd:
                counts, o = [], cd
                for _ in range(4):
                    n, o = _uleb(self.b, o)
                    counts.append(n)
                for which, n in enumerate(counts):
                    k = 0
                    for _ in range(n):
                        d, o = _uleb(self.b, o)
                        _, o = _uleb(self.b, o)
                        if which > 1:
                            _, o = _uleb(self.b, o)
                        k += d
                        members.add((self.field if which < 2 else self.method)(k)[1])
            sup = self.t[su] if su != 0xFFFFFFFF else None
            yield self.t[ci], (sup, [self.t[j] for j in self._list(ifs)], members)


class Index:
    """Classes and members of a set of jars/apks. First definition wins."""

    def __init__(self, paths=()):
        self.c = {}
        for p in paths:
            self.add(p)

    def add(self, path):
        for b in dex_files(path):
            for name, info in _Dex(b).classes():
                self.c.setdefault(name, info)

    def has(self, cls, member):
        """True / False, or None when part of the hierarchy is not indexed."""
        todo, seen, unknown = [cls], set(), False
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            if k not in self.c:
                unknown = True
                continue
            sup, ifs, members = self.c[k]
            if member in members:
                return True
            todo += ifs + ([sup] if sup else [])
        return None if unknown else False


def references(path):
    """{class: {members}} that the dex files of path mention, and all strings."""
    out, strings = {}, set()
    for b in dex_files(path):
        x = _Dex(b)
        strings.update(x.s)
        for t in x.t:
            t = t.lstrip("[")
            if t[0] == "L":
                out.setdefault(t, set())
        for n, get in ((x.nm, x.method), (x.nf, x.field)):
            for i in range(n):
                c, m = get(i)
                if c[0] == "L":
                    out[c].add(m)
    return out, strings
