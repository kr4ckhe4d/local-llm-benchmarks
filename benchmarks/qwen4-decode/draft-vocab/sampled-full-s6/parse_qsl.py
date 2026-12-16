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
            if s[i] == '%' and i + 2 < n:
                hex_chars = s[i+1:i+3]
                try:
                    byte_val = int(hex_chars, 16)
                    result.append(chr(byte_val))
                    i += 3
                except ValueError:
                    # Invalid hex, keep as is
                    result.append(s[i])
                    i += 1
            else:
                result.append(s[i])
                i += 1
        return ''.join(result)
    
    pairs = []
    # Split by '&'
    components = qs.split('&')
    for comp in components:
        if comp == '':
            # Empty component (e.g., from trailing '&' or '&&'), skip? 
            # Actually, in urllib.parse, empty strings are skipped.
            # Let's check: parse_qsl("a=1&") returns [('a','1')]
            # parse_qsl("&a=1") returns [('a','1')]
            # So empty components are skipped.
            continue
        if '=' in comp:
            key, value = comp.split('=', 1)
            key = _unquote(key)
            value = _unquote(value)
        else:
            key = _unquote(comp)
            value = ''
        pairs.append((key, value))
    
    return pairs
