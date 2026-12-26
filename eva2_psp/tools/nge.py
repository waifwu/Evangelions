"""Containers of Evangelion 2 (PS2 and PSP): HGAR archives, .evs scripts, BIND files and TEXT tables.
Every reader has a writer that gives back the same bytes when nothing was changed (see roundtrip.py).
"""
import struct, zlib

u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
pad4 = lambda n: (n + 3) // 4 * 4


def cstr(b, o):
    return b[o:b.index(b'\0', o)]


# ---------------------------------------------------------------- HGAR archive
def har_read(b):
    """-> dict(version, extra, entries); an entry is [name (12 bytes), tag (4 bytes), data]."""
    assert b[:4] == b'HGAR', b[:4]
    n = u16(b, 6)
    offs = [u32(b, 8 + 4 * i) for i in range(n)]
    first = offs[0] if n else len(b)
    entries = []
    for i, o in enumerate(offs):
        size = u32(b, o + 16)
        end = offs[i + 1] if i + 1 < n else len(b)
        assert o + 20 + size == end, ('archive has a gap', i, o, size, end)
        entries.append([b[o:o + 12], b[o + 12:o + 16], b[o + 20:o + 20 + size]])
    return dict(version=u16(b, 4), extra=b[8 + 4 * n:first], entries=entries)


def har_write(h):
    n = len(h['entries'])
    at = 8 + 4 * n + len(h['extra'])
    table, body = [], bytearray()
    for name, tag, data in h['entries']:
        data = data + bytes(pad4(len(data)) - len(data))
        table.append(at + len(body))
        body += name + tag + struct.pack('<I', len(data)) + data
    return b'HGAR' + struct.pack('<HH', h['version'], n) + struct.pack(f'<{n}I', *table) + h['extra'] + bytes(body)


def har_names(names):
    """The part behind the offsets in an archive of version 3: a table that finds an entry by its name, then the names.
    The table has two places per entry, each the name's number and where its row begins; the number modulo the size of
    the table is the place, or the next free one."""
    n = len(names)
    table, rows = [(0, 0xffff)] * (2 * n), b''
    for i, name in enumerate(names):
        raw = name.encode('latin1')
        number = (sum(raw) + 101 * len(raw)) & 0xffff
        at = number % (2 * n)
        while table[at][1] != 0xffff:
            at = (at + 1) % (2 * n)
        table[at] = (number, len(rows))
        rows += struct.pack('<I', i) + raw + bytes(4 - len(raw) % 4)
    return b''.join(struct.pack('<HH', *t) for t in table) + rows


def har_put(h, name, data):
    """Replaces the entry called `name`, or adds it behind the others."""
    names = [entry_name(e) for e in h['entries']]
    if name in names:
        h['entries'][names.index(name)][2] = data
        return
    stem, dot, kind = name.partition('.')
    assert len(names) < 256
    tag = bytes((len(names),)) + h['entries'][-1][1][1:]    # its number, then what the others of the archive have
    h['entries'].append([(stem.ljust(8) + dot + kind).encode('latin1').ljust(12, b'\0'), tag, data])
    if h['version'] == 3:
        assert h['extra'] == har_names(names), 'the table of names is not the expected one'
        h['extra'] = har_names(names + [name])


def entry_name(e):
    return e[0].decode('latin1').replace(' ', '').rstrip('\0').lower()


def unpack(d):
    """A packed entry is its unpacked length followed by a raw deflate stream."""
    if len(d) < 8:
        return d
    try:
        u = zlib.decompress(d[4:], -15)
    except zlib.error:
        return d
    return u if len(u) == u32(d, 0) else d


def pack(u):
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return struct.pack('<I', len(u)) + c.compress(u) + c.flush()


# ---------------------------------------------------------------- .evs script
def evs_read(a):
    """-> list of [opcode, body]."""
    assert a[:4] == b'.EVS'
    return [[u16(a, q), a[q + 4:q + 4 + u16(a, q + 2)]] for q in (u32(a, 8 + 4 * k) for k in range(u32(a, 4)))]


def evs_write(cmds):
    out, table = bytearray(), []
    at = 8 + 4 * len(cmds)
    for op, body in cmds:
        table.append(at + len(out))
        out += struct.pack('<HH', op, len(body)) + body
        out += bytes(pad4(len(out)) - len(out))
    return b'.EVS' + struct.pack('<I', len(cmds)) + struct.pack(f'<{len(table)}I', *table) + bytes(out)


# ---------------------------------------------------------------- TEXT table
def text_read(a):
    """-> dict(head, keys, strings, tail). keys: [(4 key bytes, string number or None)];
    strings: [[8 bytes before the text (voice, expression), text]] in file order."""
    assert a[:4] == b'TEXT', a[:4]
    n, t = u32(a, 4), u32(a, 8)
    start = t + 8 * n
    strings, at, pos = [], {}, start
    while pos + 8 < len(a):
        s = cstr(a, pos + 8)
        at[pos] = len(strings)
        strings.append([a[pos:pos + 8], s])
        pos = pad4(pos + 8 + len(s) + 1)
    keys = []
    for i in range(n):
        o = u32(a, t + 8 * i + 4)
        keys.append((a[t + 8 * i:t + 8 * i + 4], at.get(o, ('raw', o))))
    return dict(head=a[:t], keys=keys, strings=strings, tail=a[pos:])


def text_write(x):
    start = len(x['head']) + 8 * len(x['keys'])
    body, at = bytearray(), []
    for rec, s in x['strings']:
        at.append(start + len(body))
        body += rec + s + b'\0'
        body += bytes(pad4(len(body)) - len(body))
    end = start + len(body)
    table = bytearray()
    for key, k in x['keys']:
        o = at[k] if isinstance(k, int) else end      # the one entry that points past the last string
        table += key + struct.pack('<I', o)
    return x['head'] + bytes(table) + bytes(body) + x['tail']


# ---------------------------------------------------------------- BIND file of blocks
def bind_read(b):
    assert b[:4] == b'BIND'
    wide, n, unit, first = u16(b, 4), u16(b, 6), u32(b, 8), u32(b, 12)
    size = lambda i: u16(b, 16 + 2 * i) if wide == 2 else u32(b, 16 + 4 * i)
    blocks, pos = [], first
    for i in range(n):
        blocks.append(b[pos:pos + size(i)])
        pos += (size(i) + unit - 1) // unit * unit
    return dict(head=b[:first], wide=wide, unit=unit, blocks=blocks, tail=b[pos:])


def bind_write(x):
    head, parts = bytearray(x['head']), []
    for i, blk in enumerate(x['blocks']):
        struct.pack_into('<H' if x['wide'] == 2 else '<I', head, 16 + x['wide'] * i, len(blk))
        parts.append(blk + bytes((len(blk) + x['unit'] - 1) // x['unit'] * x['unit'] - len(blk)))
    return bytes(head) + b''.join(parts) + x['tail']
