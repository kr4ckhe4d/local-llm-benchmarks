def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin from scratch, implementing RFC 3986 reference resolution.
    """
    if not base:
        return url

    # Parse the base URL into components
    base_scheme, base_netloc, base_path, base_query, base_fragment = _parse_url(base)
    
    # Parse the reference URL into components
    ref_scheme, ref_netloc, ref_path, ref_query, ref_fragment = _parse_url(url)

    # If the reference has a scheme, it's an absolute URL
    if ref_scheme:
        # The reference is absolute; use it as-is
        return _build_url(ref_scheme, ref_netloc, ref_path, ref_query, ref_fragment)

    # If the reference has a netloc (starts with //), it's scheme-relative
    if ref_netloc:
        # Use the base scheme with the reference's netloc, path, query, fragment
        return _build_url(base_scheme, ref_netloc, ref_path, ref_query, ref_fragment)

    # If the reference path is empty
    if not ref_path:
        # If the reference has a query, use base path with reference query
        if ref_query is not None:
            return _build_url(base_scheme, base_netloc, base_path, ref_query, ref_fragment)
        # If the reference has only a fragment, use base path and query with reference fragment
        if ref_fragment is not None:
            return _build_url(base_scheme, base_netloc, base_path, base_query, ref_fragment)
        # Empty reference: return base without fragment
        return _build_url(base_scheme, base_netloc, base_path, base_query, None)

    # If the reference path starts with '/', it's an absolute path
    if ref_path.startswith('/'):
        # Use base scheme and netloc with reference path, query, fragment
        return _build_url(base_scheme, base_netloc, ref_path, ref_query, ref_fragment)

    # Relative path: merge with base path
    # Remove the last segment of the base path
    if base_path:
        # Find the last '/' in base_path
        last_slash = base_path.rfind('/')
        if last_slash != -1:
            base_dir = base_path[:last_slash + 1]
        else:
            base_dir = ''
    else:
        base_dir = ''

    # Merge base_dir with ref_path
    merged_path = base_dir + ref_path

    # Normalize the path (remove . and ..)
    normalized_path = _normalize_path(merged_path)

    return _build_url(base_scheme, base_netloc, normalized_path, ref_query, ref_fragment)


def _parse_url(url):
    """
    Parse a URL into (scheme, netloc, path, query, fragment).
    Returns None for missing components.
    """
    scheme = None
    netloc = None
    path = ''
    query = None
    fragment = None

    # Extract fragment
    if '#' in url:
        url, fragment = url.split('#', 1)

    # Extract query
    if '?' in url:
        url, query = url.split('?', 1)

    # Extract scheme
    if ':' in url:
        # Check if it's a valid scheme (letters, digits, +, -, .)
        colon_pos = url.index(':')
        potential_scheme = url[:colon_pos]
        if potential_scheme and all(c.isalnum() or c in '+-.' for c in potential_scheme):
            scheme = potential_scheme
            url = url[colon_pos + 1:]

    # Extract netloc
    if url.startswith('//'):
        url = url[2:]
        # Find the end of netloc (next /, ?, or #)
        end_pos = len(url)
        for i, c in enumerate(url):
            if c in '/?#':
                end_pos = i
                break
        netloc = url[:end_pos]
        url = url[end_pos:]

    # The rest is the path
    path = url

    return scheme, netloc, path, query, fragment


def _build_url(scheme, netloc, path, query, fragment):
    """
    Build a URL from components.
    """
    result = ''
    if scheme:
        result += scheme + ':'
    if netloc:
        result += '//' + netloc
    result += path
    if query is not None:
        result += '?' + query
    if fragment is not None:
        result += '#' + fragment
    return result


def _normalize_path(path):
    """
    Normalize a path by removing '.' and '..' segments.
    """
    if not path:
        return path

    # Split into segments
    segments = path.split('/')
    normalized = []

    for segment in segments:
        if segment == '.':
            continue
        elif segment == '..':
            if normalized and normalized[-1] != '':
                normalized.pop()
            # If we're at the root, '..' is ignored
        else:
            normalized.append(segment)

    # Rejoin
    result = '/'.join(normalized)

    # Preserve leading slash
    if path.startswith('/'):
        if not result.startswith('/'):
            result = '/' + result
    # Preserve trailing slash if the original path ended with / and the last segment wasn't . or ..
    # Actually, let's be more careful: if the original path ended with '/', we should preserve that
    # unless the last segment was removed by normalization
    if path.endswith('/') and not path.endswith('//'):
        # Check if the last segment was . or ..
        last_seg = path.rstrip('/').split('/')[-1] if path.rstrip('/') else ''
        if last_seg not in ('.', '..'):
            if not result.endswith('/'):
                result += '/'
        else:
            # The trailing slash was part of . or .., so it's already handled
            pass

    return result
