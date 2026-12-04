def parse_qsl_(qs):
    """Parse a query string into a list of (key, value) pairs.

    Equivalent to urllib.parse.parse_qsl(qs, keep_blank_values=True),
    with '&' as the *only* separator (';' is not one).
    """
    _HEX = '0123456789abcdefABCDEF'

    def unquote(s):
        """Percent-decode s: UTF-8, undecodable bytes -> U+FFFD."""
        if '%' not in s:
            return s
        pieces = []
        buf = bytearray()
        i, n = 0, len(s)
        while i < n:
            ch = s[i]
            if (ch == '%' and i + 2 < n
                    and s[i + 1] in _HEX and s[i + 2] in _HEX):
                buf.append(int(s[i + 1:i + 3], 16))
                i += 3
            else:
                if buf:
                    pieces.append(buf.decode('utf-8', 'replace'))
                    del buf[:]
                pieces.append(ch)
                i += 1
        if buf:
            pieces.append(buf.decode('utf-8', 'replace'))
        return ''.join(pieces)

    if isinstance(qs, (bytes, bytearray, memoryview)):
        qs = bytes(qs).decode('utf-8', 'replace')
    elif not isinstance(qs, str):
        raise TypeError('must be string or bytes object, not %s'
                        % type(qs).__name__)

    result = []
    for field in qs.split('&'):
        if not field:                      # empty components are dropped
            continue
        key, sep, value = field.partition('=')
        if not sep:                        # no '=' -> empty value
            value = ''
        # '+' -> ' ' is applied after percent-decoding, exactly as CPython
        # does it in parse_qsl (so "%2B" comes out as a space).
        result.append((unquote(key).replace('+', ' '),
                       unquote(value).replace('+', ' ')))
    return result
