def urljoin_(base, url):
    """Reimplementation of urllib.parse.urljoin following RFC 3986 Section 5."""

    def _split(uri):
        """Split a URI into (scheme, authority, path, query, fragment)."""
        scheme = None
        authority = None
        query = None
        fragment = None

        remaining = uri

        # Fragment
        if '#' in remaining:
            remaining, fragment = remaining.split('#', 1)

        # Query
        if '?' in remaining:
            remaining, query = remaining.split('?', 1)

        # Scheme
        for i, ch in enumerate(remaining):
            if ch == ':':
                scheme = remaining[:i]
                remaining = remaining[i + 1:]
                break
            if not (ch.isalnum() or ch in '+-.'):
                scheme = None
                break

        # Authority
        if remaining.startswith('//'):
            remaining = remaining[2:]
            idx = remaining.find('/')
            if idx == -1:
                authority = remaining
                remaining = ''
            else:
                authority = remaining[:idx]
                remaining = remaining[idx:]

        return scheme, authority, remaining, query, fragment

    def _remove_dot_segments(path):
        """Remove . and .. segments from path per RFC 3986 Section 5.2.4."""
        # Step-by-step algorithm using input/output buffers
        output = []
        segments = path.split('/')

        for i, seg in enumerate(segments):
            if seg == '.':
                # Current segment is "."
                if i < len(segments) - 1:
                    # If this is not the last segment, append "/"
                    output.append('')
            elif seg == '..':
                # Current segment is ".."
                if output:
                    output.pop()
                if i < len(segments) - 1:
                    # If this is not the last segment, append "/"
                    output.append('')
            else:
                output.append(seg)

        result = '/'.join(output)
        # Preserve trailing slash if original had one and last segment was . or ..
        if path.endswith(('/.', '/..')) and not result.endswith('/'):
            result += '/'
        return result

    def _merge_paths(base_path, ref_path):
        """Merge a relative path with the base path per RFC 3986 Section 5.3."""
        if base_path and not base_path.startswith('/'):
            # If base has authority, prefix with "/"
            base_path = '/' + base_path
        # Get directory of base path (everything up to and including last /)
        idx = base_path.rfind('/')
        if idx >= 0:
            base_dir = base_path[:idx + 1]
        else:
            base_dir = ''
        return base_dir + ref_path

    # Parse both URIs
    b_scheme, b_authority, b_path, b_query, b_fragment = _split(base)
    r_scheme, r_authority, r_path, r_query, r_fragment = _split(url)

    # A. If the reference is empty, return base without fragment
    if not url:
        r_fragment = None

    # B. Parse the reference (already done above)

    # C. Scheme-based resolution
    if r_scheme is not None:
        # Reference has a scheme: use reference's scheme, authority, path
        r_path = _remove_dot_segments(r_path)
        result_path = r_path
        result_authority = r_authority
        result_scheme = r_scheme
        result_query = r_query
        result_fragment = r_fragment
    else:
        if r_authority is not None:
            # D. Reference has authority (scheme-relative //host/path)
            r_path = _remove_dot_segments(r_path)
            result_path = r_path
            result_authority = r_authority
            result_scheme = b_scheme
            result_query = r_query
            result_fragment = r_fragment
        else:
            # E. Empty reference or relative path
            if not r_path:
                result_path = b_path
                if r_query is not None:
                    result_query = r_query
                else:
                    result_query = b_query
                result_authority = b_authority
                result_scheme = b_scheme
                result_fragment = r_fragment
            else:
                # F. Relative path
                result_path = _merge_paths(b_path, r_path)
                result_path = _remove_dot_segments(result_path)
                result_authority = b_authority
                result_scheme = b_scheme
                result_query = r_query
                result_fragment = r_fragment

    # G. Build the result string
    result = ''
    if result_scheme is not None:
        result += result_scheme + ':'
    if result_authority is not None:
        result += '//' + result_authority
    result += result_path
    if result_query is not None:
        result += '?' + result_query
    if result_fragment is not None:
        result += '#' + result_fragment

    return result
