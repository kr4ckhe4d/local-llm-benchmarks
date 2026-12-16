def parse_qsl_(qs):
    """
    Reproduce urllib.parse.parse_qsl(qs, keep_blank_values=True) from scratch.
    
    - Splits on '&' only
    - Decodes percent-escapes
    - Treats '+' as space
    - Keeps blank values
    - Components with no '=' yield (key, '')
    """
    result = []
    
    if not qs:
        return result
    
    # Split on '&'
    pairs = qs.split('&')
    
    for pair in pairs:
        if not pair:
            # Empty pair (e.g., trailing & or consecutive &&)
            # With keep_blank_values=True, empty pairs are skipped? 
            # Actually, let's check: urllib.parse.parse_qsl("", keep_blank_values=True) returns []
            # urllib.parse.parse_qsl("a&", keep_blank_values=True) returns [('a', '')]
            # urllib.parse.parse_qsl("&a", keep_blank_values=True) returns [('a', '')]
            # urllib.parse.parse_qsl("a&&b", keep_blank_values=True) returns [('a', ''), ('b', '')]
            # So empty pairs are skipped.
            continue
        
        if '=' in pair:
            key, value = pair.split('=', 1)
        else:
            key = pair
            value = ''
        
        # Decode key and value
        key = _unquote_plus(key)
        value = _unquote_plus(value)
        
        result.append((key, value))
    
    return result


def _unquote_plus(s):
    """
    Decode percent-escapes and replace '+' with space.
    """
    if not s:
        return s
    
    # Replace '+' with space first
    s = s.replace('+', ' ')
    
    # Decode percent-escapes
    result = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == '%' and i + 2 < n:
            hex_digits = s[i+1:i+3]
            try:
                byte_value = int(hex_digits, 16)
                # Append the character
                result.append(chr(byte_value))
                i += 3
            except ValueError:
                # Invalid hex, keep as-is
                result.append(s[i])
                i += 1
        else:
            result.append(s[i])
            i += 1
    
    return ''.join(result)
