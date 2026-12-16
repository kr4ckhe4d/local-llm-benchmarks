def parse_qsl_(qs):
    """
    Parse a query string into a list of (key, value) tuples.
    
    - Separates pairs by '&' only.
    - Separates key and value by '=' (first '=' only).
    - Decodes percent-escapes and '+' as space.
    - Keeps blank values (e.g., 'key=' becomes ('key', '')).
    - A component with no '=' yields (component, '').
    """
    if not qs:
        return []
    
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
            elif c == '%':
                if i + 2 < n:
                    hex_str = s[i+1:i+3]
                    try:
                        code = int(hex_str, 16)
                        result.append(chr(code))
                        i += 3
                    except ValueError:
                        result.append(c)
                        i += 1
                else:
                    result.append(c)
                    i += 1
            else:
                result.append(c)
                i += 1
        return ''.join(result)
    
    pairs = []
    for part in qs.split('&'):
        if not part:
            continue
        if '=' in part:
            key, value = part.split('=', 1)
            pairs.append((unquote(key), unquote(value)))
        else:
            pairs.append((unquote(part), ''))
    
    return pairs
