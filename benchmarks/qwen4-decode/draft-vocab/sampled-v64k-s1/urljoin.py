def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin from scratch per RFC 3986.
    """
    if not base:
        return url

    # Parse base URL
    base_scheme, base_netloc, base_path, base_query, base_fragment = _parse_url(base)
    # Parse reference URL
    ref_scheme, ref_netloc, ref_path, ref_query, ref_fragment = _parse_url(url)

    # If reference has a scheme, it's an absolute URL
    if ref_scheme:
        return _build_url(ref_scheme, ref_netloc, ref_path, ref_query, ref_fragment)

    # If reference has netloc, it's a scheme-relative URL
    if ref_netloc:
        return _build_url(base_scheme, ref_netloc, ref_path, ref_query, ref_fragment)

    # If reference path is empty and no query, use base's path and query
    if not ref_path and not ref_query:
        # Use base's path and query, but update fragment if present
        if ref_fragment:
            return _build_url(base_scheme, base_netloc, base_path, base_query, ref_fragment)
        else:
            # Empty reference: return base without fragment
            return _build_url(base_scheme, base_netloc, base_path, base_query, "")

    # If reference is query-only or fragment-only
    if not ref_path:
        # Query-only or fragment-only
        if ref_query:
            return _build_url(base_scheme, base_netloc, base_path, ref_query, ref_fragment)
        else:
            # Fragment-only
            return _build_url(base_scheme, base_netloc, base_path, base_query, ref_fragment)

    # If reference path starts with /, it's an absolute path
    if ref_path.startswith('/'):
        return _build_url(base_scheme, base_netloc, ref_path, ref_query, ref_fragment)

    # Relative path: merge with base path
    # Remove the last segment of base path (if any) and append reference path
    if base_path:
        # Find the last '/' in base path
        last_slash = base_path.rfind('/')
        if last_slash != -1:
            merged_path = base_path[:last_slash + 1] + ref_path
        else:
            merged_path = ref_path
    else:
        merged_path = ref_path

    # Normalize the merged path (resolve . and ..)
    normalized_path = _normalize_path(merged_path)

    return _build_url(base_scheme, base_netloc, normalized_path, ref_query, ref_fragment)


def _parse_url(url):
    """
    Parse a URL into (scheme, netloc, path, query, fragment).
    """
    scheme = ""
    netloc = ""
    path = ""
    query = ""
    fragment = ""

    # Extract fragment
    frag_idx = url.find('#')
    if frag_idx != -1:
        fragment = url[frag_idx + 1:]
        url = url[:frag_idx]

    # Extract query
    query_idx = url.find('?')
    if query_idx != -1:
        query = url[query_idx + 1:]
        url = url[:query_idx]

    # Extract scheme
    colon_idx = url.find(':')
    if colon_idx != -1:
        # Check if it looks like a scheme (letters, digits, +, -, . before colon)
        potential_scheme = url[:colon_idx]
        if potential_scheme and all(c.isalnum() or c in '+-.' for c in potential_scheme):
            scheme = potential_scheme
            url = url[colon_idx + 1:]

    # Extract netloc
    if url.startswith('//'):
        url = url[2:]
        # Find the end of netloc (next /, ?, or # - but ? and # already handled)
        slash_idx = url.find('/')
        if slash_idx != -1:
            netloc = url[:slash_idx]
            url = url[slash_idx:]
        else:
            netloc = url
            url = ""

    # Remaining is path
    path = url

    return scheme, netloc, path, query, fragment


def _normalize_path(path):
    """
    Normalize a path by resolving '.' and '..' segments.
    """
    if not path:
        return path

    # Split into segments
    segments = path.split('/')
    result = []

    for segment in segments:
        if segment == '.':
            continue
        elif segment == '..':
            if result and result[-1] != '':
                result.pop()
            # If path is absolute (starts with /), don't pop the initial empty string
            # Actually, for absolute paths, the first segment is empty (due to leading /)
            # We should not pop the initial empty segment for absolute paths
            # Let's handle this more carefully
        else:
            result.append(segment)

    # Reconstruct
    normalized = '/'.join(result)

    # Preserve leading slash if original had one
    if path.startswith('/') and not normalized.startswith('/'):
        normalized = '/' + normalized

    # If path ends with / or . or .., ensure trailing slash is preserved appropriately
    # Actually, let's handle this more carefully by re-implementing

    # Better approach: process segments properly
    return _normalize_path_proper(path)


def _normalize_path_proper(path):
    """
    Properly normalize a path per RFC 3986.
    """
    if not path:
        return path

    is_absolute = path.startswith('/')
    
    # Split into segments
    segments = path.split('/')
    output = []
    
    for i, segment in enumerate(segments):
        # If it's the first segment and path is absolute, it's empty (before the /)
        if i == 0 and is_absolute:
            output.append(segment)  # This is ''
            continue
        
        if segment == '.':
            continue
        elif segment == '..':
            if len(output) > 1:
                output.pop()
            elif len(output) == 1 and not is_absolute:
                # For relative paths, '..' at the start just stays or is removed
                # Actually, per RFC, leading .. in relative paths should be kept
                # But for simplicity, we remove it if possible
                pass
            # For absolute paths, we don't pop the initial ''
            # For relative paths, if output has only one element and it's not empty, pop it
            # Actually, let's just pop if there's something to pop
            if output and output[-1] != '':
                output.pop()
        else:
            output.append(segment)
    
    # Reconstruct
    normalized = '/'.join(output)
    
    # Handle trailing slash
    if path.endswith('/') and not normalized.endswith('/'):
        if normalized:
            normalized += '/'
    
    # If the path was just '.' or '..', handle edge cases
    if path == '.':
        return './' if is_absolute else '.'
    if path == '..':
        return '../' if is_absolute else '..'
    
    return normalized


def _build_url(scheme, netloc, path, query, fragment):
    """
    Build a URL from components.
    """
    url = ""
    
    if scheme:
        url += scheme + ":"
    
    if netloc:
        url += "//" + netloc
    
    url += path
    
    if query:
        url += "?" + query
    
    if fragment:
        url += "#" + fragment
    
    return url
