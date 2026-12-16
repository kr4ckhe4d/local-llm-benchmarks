def urljoin_(base, url):
    """
    Join a base URL and a relative URL, following RFC 3986.
    """
    if not url:
        # Empty string: return base without fragment
        if '#' in base:
            return base[:base.index('#')]
        return base

    # Split base into components
    base_scheme, base_netloc, base_path, base_query, base_fragment = _split_url(base)
    url_scheme, url_netloc, url_path, url_query, url_fragment = _split_url(url)

    # If url has a scheme, it's an absolute URL
    if url_scheme:
        return _rebuild_url(url_scheme, url_netloc, url_path, url_query, url_fragment)

    # If url starts with //, it's scheme-relative
    if url.startswith('//'):
        return _rebuild_url(base_scheme, url_netloc, url_path, url_query, url_fragment)

    # If url starts with /, it's an absolute path
    if url.startswith('/'):
        return _rebuild_url(base_scheme, base_netloc, url_path, url_query, url_fragment)

    # If url starts with ?, it's a query-only reference
    if url.startswith('?'):
        return _rebuild_url(base_scheme, base_netloc, base_path, url_query, url_fragment)

    # If url starts with #, it's a fragment-only reference
    if url.startswith('#'):
        return _rebuild_url(base_scheme, base_netloc, base_path, base_query, url_fragment)

    # Relative path reference: merge with base path
    if base_netloc and not base_path:
        merged_path = '/' + url_path
    else:
        # Remove the last segment of base path
        if base_path:
            last_slash = base_path.rfind('/')
            if last_slash != -1:
                base_dir = base_path[:last_slash + 1]
            else:
                base_dir = ''
        else:
            base_dir = ''
        merged_path = base_dir + url_path

    # Normalize the path
    normalized_path = _normalize_path(merged_path)

    return _rebuild_url(base_scheme, base_netloc, normalized_path, url_query, url_fragment)


def _split_url(url):
    """
    Split a URL into (scheme, netloc, path, query, fragment).
    """
    scheme = ''
    netloc = ''
    path = ''
    query = ''
    fragment = ''

    # Extract fragment
    if '#' in url:
        fragment = url[url.index('#') + 1:]
        url = url[:url.index('#')]

    # Extract query
    if '?' in url:
        query = url[url.index('?') + 1:]
        url = url[:url.index('?')]

    # Extract scheme
    if ':' in url:
        # Check if it's a valid scheme (starts with letter, followed by letters/digits/+/-/.)
        colon_idx = url.index(':')
        potential_scheme = url[:colon_idx]
        if potential_scheme and potential_scheme[0].isalpha() and all(
            c.isalnum() or c in '+-.' for c in potential_scheme
        ):
            scheme = potential_scheme
            url = url[colon_idx + 1:]

    # Extract netloc
    if url.startswith('//'):
        url = url[2:]
        # Find end of netloc
        for i, c in enumerate(url):
            if c in '/?#':
                netloc = url[:i]
                url = url[i:]
                break
        else:
            netloc = url
            url = ''

    # Remaining is path
    path = url

    return scheme, netloc, path, query, fragment


def _normalize_path(path):
    """
    Normalize a URL path by resolving '.' and '..' segments.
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
            # If we're at the root or first segment, '..' is ignored (or kept depending on context)
            # For absolute paths, leading '..' is ignored
        else:
            normalized.append(segment)

    # Reconstruct path
    result = '/'.join(normalized)

    # Preserve leading slash
    if path.startswith('/'):
        if not result.startswith('/'):
            result = '/' + result

    # Preserve trailing slash if original had one and result is not empty
    if path.endswith('/') and result and not result.endswith('/'):
        result += '/'

    return result


def _rebuild_url(scheme, netloc, path, query, fragment):
    """
    Rebuild a URL from its components.
    """
    url = ''

    if scheme:
        url += scheme + ':'

    if netloc:
        url += '//' + netloc

    url += path

    if query:
        url += '?' + query

    if fragment:
        url += '#' + fragment

    return url
