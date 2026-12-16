def parse_qsl_(qs):
    """
    Parse a query string into a list of (key, value) pairs.
    
    - Separates components by '&' only.
    - Decodes percent-escapes and '+' as space.
    - Keeps blank values (e.g., 'key=' yields ('key', '')).
    - A component with no '=' yields (component, '').
    """
    def unquote(s):
        """Decode percent-escapes and '+' as space."""
        result = []
        i = 0
        n = len(s)
        while i < n:
            c = s[i]
            if c == '+':
                result.append(' ')
                i += 1
            elif c == '%' and i + 2 < n:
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
    
    if not qs:
        return []
    
    pairs = []
    # Split by '&' only
    components = qs.split('&')
    for comp in components:
        if '=' in comp:
            key, value = comp.split('=', 1)
            key = unquote(key)
            value = unquote(value)
        else:
            key = unquote(comp)
            value = ''
        pairs.append((key, value))
    
    return pairs
