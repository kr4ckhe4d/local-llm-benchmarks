def parse_qsl_(qs):
    """
    Parse a query string into a list of (key, value) pairs.
    
    - Separates on '&' only.
    - Decodes percent-escapes and '+' as space.
    - Keeps blank values (empty string).
    - A component with no '=' yields (key, '').
    """
    def _unquote(s):
        """Decode percent-escapes and '+' as space."""
        # Replace '+' with space first
        s = s.replace('+', ' ')
        # Decode percent-escapes
        result = []
        i = 0
        n = len(s)
        while i < n:
            if s[i] == '%' and i + 2 < n + 1 and i + 2 < n + 1:
                # Check if there are two hex digits after %
                if i + 2 < n + 1 and i + 2 <= n - 1:
                    hex_digits = s[i+1:i+3]
                    if len(hex_digits) == 2 and all(c in '0123456789abcdefABCDEF' for c in hex_digits):
                        byte_val = int(hex_digits, 16)
                        result.append(chr(byte_val))
                        i += 3
                        continue
            result.append(s[i])
            i += 1
        return ''.join(result)

    if not qs:
        return []

    pairs = []
    # Split on '&'
    components = qs.split('&')
    for comp in components:
        if '=' in comp:
            key, value = comp.split('=', 1)
            key = _unquote(key)
            value = _unquote(value)
        else:
            key = _unquote(comp)
            value = ''
        pairs.append((key, value))

    return pairs
