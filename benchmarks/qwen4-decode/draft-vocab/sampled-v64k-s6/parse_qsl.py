def parse_qsl_(qs):
    """
    Reproduce urllib.parse.parse_qsl(qs, keep_blank_values=True) from scratch.
    - Separates by '&' only.
    - Decodes percent-escapes and '+' as space.
    - Keeps blank values (e.g., 'key=' -> ('key', '')).
    - A component with no '=' yields (key, '').
    - Returns list of (key, value) tuples in order.
    """
    if not qs:
        return []
    
    def _unquote(s):
        """Decode percent-escapes and '+' as space."""
        # Replace '+' with space first, then decode percent-escapes
        s = s.replace('+', ' ')
        # Decode percent-escapes
        i = 0
        n = len(s)
        result = []
        while i < n:
            c = s[i]
            if c == '%' and i + 2 < n:
                hex_str = s[i+1:i+3]
                try:
                    byte_val = int(hex_str, 16)
                    result.append(chr(byte_val))
                    i += 3
                except ValueError:
                    result.append(c)
                    i += 1
            else:
                result.append(c)
                i += 1
        return ''.join(result)
    
    pairs = []
    # Split by '&'
    components = qs.split('&')
    for comp in components:
        if not comp:
            # Empty component, skip
            continue
        if '=' in comp:
            # Split on first '='
            idx = comp.index('=')
            key = comp[:idx]
            value = comp[idx+1:]
        else:
            key = comp
            value = ''
        key = _unquote(key)
        value = _unquote(value)
        pairs.append((key, value))
    
    return pairs
