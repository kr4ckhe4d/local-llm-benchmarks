def parse_qsl_(qs):
    """
    Reproduce urllib.parse.parse_qsl(qs, keep_blank_values=True) from scratch.
    
    - Splits on '&' only
    - Decodes percent-escapes and '+' as space
    - Keeps blank values
    - Components with no '=' yield (key, '')
    - Returns list of (key, value) tuples in order
    """
    if not qs:
        return []
    
    result = []
    pairs = qs.split('&')
    
    for pair in pairs:
        if pair == '':
            # Skip empty strings from trailing/leading '&' or consecutive '&'
            continue
        
        if '=' in pair:
            key, value = pair.split('=', 1)
        else:
            key = pair
            value = ''
        
        # Decode key and value
        key = _unquote(key)
        value = _unquote(value)
        
        result.append((key, value))
    
    return result


def _unquote(s):
    """
    Decode percent-escapes and '+' as space.
    """
    if not s:
        return s
    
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
                    byte_val = int(hex_str, 16)
                    result.append(chr(byte_val))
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
