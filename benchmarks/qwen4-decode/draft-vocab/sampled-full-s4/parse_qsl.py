def parse_qsl_(qs):
    """
    Parse a query string into a list of (key, value) tuples.
    - Separates pairs by '&'
    - Separates key and value by '='
    - Decodes percent-escapes and '+' as space
    - Keeps blank values
    - A component with no '=' yields (component, '')
    """
    if not qs:
        return []
    
    def unquote(s):
        """Decode percent-escapes and '+' as space."""
        # First, replace '+' with space
        s = s.replace('+', ' ')
        # Then decode percent-escapes
        i = 0
        n = len(s)
        result = []
        while i < n:
            c = s[i]
            if c == '%' and i + 2 < n:
                hex_str = s[i+1:i+3]
                try:
                    val = int(hex_str, 16)
                    result.append(chr(val))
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
    parts = qs.split('&')
    for part in parts:
        if not part:
            continue
        if '=' in part:
            key, value = part.split('=', 1)
        else:
            key = part
            value = ''
        key = unquote(key)
        value = unquote(value)
        pairs.append((key, value))
    
    return pairs
