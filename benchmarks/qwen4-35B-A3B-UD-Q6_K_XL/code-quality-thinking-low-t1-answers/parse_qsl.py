def parse_qsl_(qs):
    """Reimplementation of urllib.parse.parse_qsl(qs, keep_blank_values=True)
    using only '&' as the separator."""
    if isinstance(qs, (bytes, bytearray)):
        raw = bytes(qs)
    else:
        raw = str(qs).encode('utf-8', 'surrogateescape')

    def unquote_plus(b):
        b = b.replace(b'+', b' ')
        out = bytearray()
        i, n = 0, len(b)
        while i < n:
            c = b[i]
            if c == 0x25 and i + 2 < n:  # '%' followed by two hex digits
                hi = _hex_val(b[i + 1])
                lo = _hex_val(b[i + 2])
                if hi is not None and lo is not None:
                    out.append((hi << 4) | lo)
                    i += 3
                    continue
            out.append(c)
            i += 1
        return out.decode('utf-8', 'replace')

    def _hex_val(c):
        if 0x30 <= c <= 0x39:
            return c - 0x30
        if 0x41 <= c <= 0x46:
            return c - 0x37
        if 0x61 <= c <= 0x66:
            return c - 0x57
        return None

    pairs = []
    for comp in raw.split(b'&'):
        if not comp:
            continue
        name, eq, value = comp.partition(b'=')
        pairs.append((unquote_plus(name), unquote_plus(value)))
    return pairs
