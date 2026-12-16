def parse_qsl_(qs):
    """
    Parse a query string into a list of (key, value) tuples.
    
    - Only '&' is used as the separator.
    - '+' is decoded as space.
    - Percent-escapes are decoded.
    - Blank values are kept.
    - A component with no '=' yields a pair with an empty value.
    """
    # Decode percent-escapes and '+' as space
    def unquote(s):
        # First, handle percent-escapes
        result = []
        i = 0
        n = len(s)
        while i < n:
            c = s[i]
            if c == '%':
                if i + 2 < n:
                    hex_chars = s[i+1:i+3]
                    try:
                        byte_val = int(hex_chars, 16)
                        result.append(chr(byte_val))
                        i += 3
                        continue
                    except ValueError:
                        pass
                # If invalid, keep as is
                result.append(c)
                i += 1
            elif c == '+':
                result.append(' ')
                i += 1
            else:
                result.append(c)
                i += 1
        return ''.join(result)
    
    if not qs:
        return []
    
    pairs = []
    # Split by '&'
    components = qs.split('&')
    
    for comp in components:
        if '=' in comp:
            key, value = comp.split('=', 1)
        else:
            key = comp
            value = ''
        
        key = unquote(key)
        value = unquote(value)
        
        pairs.append((key, value))
    
    return pairs
