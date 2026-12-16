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
        # Remove the last segment from base path and append url path
        last_slash = base_path.rfind('/')
        if last_slash == -1:
            merged_path = url_path
        else:
            merged_path = base_path[:last_slash + 1] + url_path

    # Remove dot segments
    merged_path = _remove_dot_segments(merged_path)

    return _rebuild_url(base_scheme, base_netloc, merged_path, url_query, url_fragment)


def _split_url(url):
    """
    Split a URL into scheme, netloc, path, query, fragment.
    Returns (scheme, netloc, path, query, fragment) where query and fragment
    include the leading '?' and '#' respectively, or are empty strings.
    """
    scheme = ''
    rest = url

    # Extract scheme
    if ':' in rest:
        colon_pos = rest.index(':')
        # Scheme must be before any '/' or '?' or '#'
        if all(c.isalnum() or c in '+-.' for c in rest[:colon_pos]):
            scheme = rest[:colon_pos]
            rest = rest[colon_pos + 1:]

    netloc = ''
    path = ''
    query = ''
    fragment = ''

    # Extract fragment
    if '#' in rest:
        hash_pos = rest.index('#')
        fragment = rest[hash_pos:]
        rest = rest[:hash_pos]

    # Extract query
    if '?' in rest:
        question_pos = rest.index('?')
        query = rest[question_pos:]
        rest = rest[:question_pos]

    # Extract netloc
    if rest.startswith('//'):
        rest = rest[2:]
        # Find end of netloc (first '/', '?', or '#')
        end_pos = len(rest)
        for i, c in enumerate(rest):
            if c in '/?#':
                end_pos = i
                break
        netloc = rest[:end_pos]
        rest = rest[end_pos:]

    # Remaining is path
    path = rest

    return scheme, netloc, path, query, fragment


def _rebuild_url(scheme, netloc, path, query, fragment):
    """
    Rebuild a URL from its components.
    """
    result = ''
    if scheme:
        result += scheme + ':'
    if netloc:
        result += '//' + netloc
    result += path
    if query:
        result += query
    if fragment:
        result += fragment
    return result


def _remove_dot_segments(path):
    """
    Remove dot segments from a path per RFC 3986 Section 5.2.4.
    """
    # Input buffer
    input_buf = path
    # Output buffer
    output_buf = []

    while input_buf:
        # A. If the input buffer begins with a prefix of "../" or "./", then remove that prefix from the input buffer; otherwise,
        if input_buf.startswith('../'):
            input_buf = input_buf[3:]
        elif input_buf.startswith('./'):
            input_buf = input_buf[2:]
        # B. If the input buffer begins with a prefix of "/./" or if the input buffer is exactly a "/." of any length, then,
        # equivalent to the last segment being ".".
        elif input_buf.startswith('/./'):
            input_buf = '/' + input_buf[3:]
        elif input_buf == '/.':
            input_buf = '/'
        # C. If the input buffer begins with a prefix of "/../" or if the input buffer is exactly "/.." of any length,
        # then, if the output buffer is not empty, remove the last segment (up to, but not including, the "/" immediately preceding the
        # matching prefix) from the output buffer.
        elif input_buf.startswith('/../'):
            input_buf = '/' + input_buf[4:]
            if output_buf:
                # Remove last segment
                output_buf.pop()
        elif input_buf == '/..':
            input_buf = '/'
            if output_buf:
                output_buf.pop()
        # D. If the input buffer consists only of "." or "..", then remove that from the input buffer.
        elif input_buf in ('.', '..'):
            input_buf = ''
        # E. Move the first path segment (including the initial "/" character, if any) from the input buffer to the end of the
        # output buffer.
        else:
            if input_buf.startswith('/'):
                # Find next '/'
                next_slash = input_buf.find('/', 1)
                if next_slash == -1:
                    output_buf.append(input_buf)
                    input_buf = ''
                else:
                    output_buf.append(input_buf[:next_slash])
                    input_buf = input_buf[next_slash:]
            else:
                # No leading slash, take the whole thing
                output_buf.append(input_buf)
                input_buf = ''

    return ''.join(output_buf)
