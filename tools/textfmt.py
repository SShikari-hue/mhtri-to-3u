"""Readers for the text files of the two games (used by build_maps.py)."""
import struct


def load(path):
    """Tri string archive (e.g. data00_eng.bin, big-endian): list of blocks, each a list of string lists."""
    d = open(path, 'rb').read()
    u = lambda b, o: struct.unpack('>I', b[o:o + 4])[0]
    out = []
    for i in range(u(d, 4)):
        off, sz = u(d, 8 + 8 * i), u(d, 12 + 8 * i)
        b = d[off:off + sz]
        first = u(b, 0)
        lists = []
        for p in range(0, first, 8):
            to, c = u(b, p), u(b, p + 4)
            strings = []
            for k in range(c):
                so = u(b, to + 4 * k)
                strings.append(b[so:b.index(b'\0', so)].decode('utf8', 'replace'))
            lists.append(strings)
        out.append(lists)
    return out


def read_gmd(path):
    """MH3U GMD text file (little-endian): the list of its strings."""
    d = open(path, 'rb').read()
    assert d[:4] == b'GMD\0'
    nstr = struct.unpack_from('<I', d, 0x10)[0]
    size = struct.unpack_from('<I', d, 0x18)[0]
    parts = d[len(d) - size:].split(b'\0')[:-1]
    assert len(parts) == nstr, (len(parts), nstr)
    return [p.decode('utf8', 'replace') for p in parts]
