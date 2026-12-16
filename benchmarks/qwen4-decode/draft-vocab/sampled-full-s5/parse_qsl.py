def parse_qsl_(qs):
    """
    Parse a query string into a list of (key, value) pairs.
    
    - Uses '&' as the only separator.
    - Decodes percent-escapes and '+' as space.
    - Keeps blank values (i.e., if a component has no '=', value is '').
    - Returns a list of (key, value) tuples in order.
    """
    result = []
    if not qs:
        return result
    
    # Split by '&' only
    pairs = qs.split('&')
    
    for pair in pairs:
        if not pair:
            continue
        if '=' in pair:
            key, value = pair.split('=', 1)
        else:
            key = pair
            value = ''
        
        # Decode percent-escapes and '+' as space
        key = _unquote(key)
        value = _unquote(value)
        
        result.append((key, value))
    
    return result


def _unquote(s):
    """
    Decode percent-escapes and '+' as space.
    """
    # Replace '+' with space first
    s = s.replace('+', ' ')
    
    # Decode percent-escapes
    i = 0
    n = len(s)
    result = []
    while i < n:
        if s[i] == '%' and i + 2 < n:
            hex_chars = s[i+1:i+3]
            try:
                byte_val = int(hex_chars, 16)
                # Append the character
                result.append(chr(byte_val))
                i += 3
            except ValueError:
                # Invalid hex, keep the % and continue
                result.append(s[i])
                i += 1
        else:
            result.append(s[i])
            i += 1
    
    return ''.join(result)
