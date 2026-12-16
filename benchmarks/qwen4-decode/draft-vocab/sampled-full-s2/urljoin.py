def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin from scratch per RFC 3986.
    """
    if not base:
        return url
    if not url:
        # Empty reference: return base without fragment
        return base.split('#', 1)[0]

    # Helper to parse a URL into components
    def parse_url(u):
        if not u:
            return None
        scheme = None
        netloc = None
        path = ''
        query = None
        fragment = None

        # Check for scheme
        if '://' in u:
            idx = u.index('://')
            scheme = u[:idx]
            rest = u[idx + 3:]
        elif u.startswith('//'):
            # scheme-relative
            rest = u
        else:
            rest = u

        # Now parse rest for netloc, path, query, fragment
        # Find fragment
        if '#' in rest:
            frag_idx = rest.index('#')
            fragment = rest[frag_idx + 1:]
            rest = rest[:frag_idx]

        # Find query
        if '?' in rest:
            q_idx = rest.index('?')
            query = rest[q_idx + 1:]
            rest = rest[:q_idx]

        # Now rest is netloc/path
        if rest.startswith('//'):
            # Has netloc
            # Find the end of netloc: next '/' or end
            slash_idx = rest.find('/', 2)
            if slash_idx == -1:
                netloc = rest[2:]
                path = ''
            else:
                netloc = rest[2:slash_idx]
                path = rest[slash_idx:]
        else:
            netloc = None
            path = rest

        return (scheme, netloc, path, query, fragment)

    base_parts = parse_url(base)
    if base_parts is None:
        return url

    base_scheme, base_netloc, base_path, base_query, base_fragment = base_parts
    url_parts = parse_url(url)
    if url_parts is None:
        return base

    url_scheme, url_netloc, url_path, url_query, url_fragment = url_parts

    # RFC 3986 Section 5.2
    if url_scheme:
        # Absolute URL: use url's scheme, netloc, path, query
        # Fragment is url's fragment if present, else None
        result_scheme = url_scheme
        result_netloc = url_netloc
        result_path = url_path
        result_query = url_query
        result_fragment = url_fragment
    else:
        # No scheme in reference
        if url_netloc is not None:
            # Scheme-relative: //host/path
            result_scheme = base_scheme
            result_netloc = url_netloc
            result_path = url_path
            result_query = url_query
            result_fragment = url_fragment
        else:
            # Relative path
            if url_path == '':
                # Empty path
                result_scheme = base_scheme
                result_netloc = base_netloc
                result_path = base_path
                if url_query is not None:
                    result_query = url_query
                else:
                    result_query = base_query
                result_fragment = url_fragment
            else:
                # Non-empty relative path
                if url_path.startswith('/'):
                    # Absolute path
                    result_scheme = base_scheme
                    result_netloc = base_netloc
                    result_path = url_path
                    result_query = url_query
                    result_fragment = url_fragment
                else:
                    # Merge base path and relative path
                    # RFC 3986 Section 5.2.3
                    if base_netloc and not base_path:
                        # Base has netloc but no path
                        merged = '/' + url_path
                    else:
                        # Take base path up to last '/'
                        last_slash = base_path.rfind('/')
                        if last_slash != -1:
                            base_dir = base_path[:last_slash + 1]
                        else:
                            base_dir = ''
                        merged = base_dir + url_path

                    # Normalize merged path (remove dot segments)
                    result_path = remove_dot_segments(merged)
                    result_scheme = base_scheme
                    result_netloc = base_netloc
                    result_query = url_query
                    result_fragment = url_fragment

    # Build the result
    result = ''
    if result_scheme:
        result += result_scheme + '://'
    elif result_netloc:
        result += '//'
    if result_netloc:
        result += result_netloc
    result += result_path
    if result_query is not None:
        result += '?' + result_query
    if result_fragment is not None:
        result += '#' + result_fragment

    return result


def remove_dot_segments(path):
    """
    Remove dot segments from a URL path per RFC 3986 Section 5.2.4.
    """
    if not path:
        return path

    input_list = path.split('/')
    output = []

    for segment in input_list:
        if segment == '.':
            # Skip '.' segments
            continue
        elif segment == '..':
            # Pop last element from output if possible
            if output:
                output.pop()
            # If path starts with /, keep the leading slash behavior
            # Actually, for leading '/', we need to be careful
            # The algorithm: if output is not empty, pop
            # But we need to handle the leading slash case
        else:
            output.append(segment)

    # Reconstruct path
    # If original path started with '/', ensure result starts with '/'
    if path.startswith('/'):
        # Ensure we have at least the leading slash
        if not output:
            return '/'
        else:
            return '/' + '/'.join(output)
    else:
        return '/'.join(output)
