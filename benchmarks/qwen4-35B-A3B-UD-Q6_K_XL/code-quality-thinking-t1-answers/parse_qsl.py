def parse_qsl_(qs):
    """Reimplementation of urllib.parse.parse_qsl(qs, keep_blank_values=True).

    Only '&' separates components, '+' and %xx escapes are decoded, blank
    values are kept, and a component without '=' gets an empty value.
    """
    # hex digit lookup table ('%2f' and '%2F' both valid)
    _hextobyte = {}
    for _hi in "0123456789abcdefABCDEF":
        for _lo in "0123456789abcdefABCDEF":
            _hextobyte[_hi + _lo] = int(_hi + _lo, 16)

    def _unquote(text):
        # Percent-decode at the byte level, then decode as UTF-8,
        # substituting U+FFFD for invalid sequences.
        raw = bytearray(text.encode("utf-8", "surrogatepass"))
        if 0x25 not in raw:                      # no '%' anywhere
            return text
        out = bytearray()
        i, n = 0, len(raw)
        while i < n:
            if raw[i] == 0x25 and i + 2 < n:     # '%' plus two more bytes
                code = _hextobyte.get(raw[i + 1:i + 3].decode("latin-1"))
                if code is not None:
                    out.append(code)
                    i += 3
                    continue
            out.append(raw[i])                   # literal '%' (bad escape)
            i += 1
        return out.decode("utf-8", "replace")

    def _decode(component):
        return _unquote(component.replace("+", " "))

    if not qs:
        return []

    pairs = []
    for component in qs.split("&"):
        if not component:                        # empty fields are skipped
            continue
        name, _, value = component.partition("=")
        pairs.append((_decode(name), _decode(value)))
    return pairs
