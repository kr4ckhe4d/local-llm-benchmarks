def parse_qsl_(qs):
    result = []
    if not qs:
        return result
    for component in qs.split('&'):
        if not component:
            continue
        if '=' in component:
            key, value = component.split('=', 1)
        else:
            key, value = component, ''
        key = _decode(key)
        value = _decode(value)
        result.append((key, value))
    return result


def _decode(s):
    s = s.replace('+', ' ')
    result = bytearray()
    i = 0
    while i < len(s):
        if s[i] == '%' and i + 2 < len(s):
            hex_str = s[i + 1:i + 3]
            try:
                result.append(int(hex_str, 16))
                i += 3
            except ValueError:
                result.append(ord('%'))
                i += 1
        else:
            result.extend(s[i].encode('utf-8'))
            i += 1
    return result.decode('utf-8', errors='surrogateescape')
