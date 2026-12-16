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

        # Parse netloc if present
        if rest.startswith('//'):
            rest = rest[2:]
            # Find end of netloc
            slash_idx = rest.find('/')
            if slash_idx == -1:
                # Check for ? or #
                q_idx = rest.find('?')
                f_idx = rest.find('#')
                end_idx = len(rest)
                if q_idx != -1:
                    end_idx = min(end_idx, q_idx)
                if f_idx != -1:
                    end_idx = min(end_idx, f_idx)
                netloc = rest[:end_idx]
                rest = rest[end_idx:]
            else:
                netloc = rest[:slash_idx]
                rest = rest[slash_idx:]

        # Now rest is path, possibly with ?query and #fragment
        # Extract fragment
        if '#' in rest:
            hash_idx = rest.index('#')
            fragment = rest[hash_idx + 1:]
            rest = rest[:hash_idx]

        # Extract query
        if '?' in rest:
            q_idx = rest.index('?')
            query = rest[q_idx + 1:]
            rest = rest[:q_idx]

        path = rest

        return {
            'scheme': scheme,
            'netloc': netloc,
            'path': path,
            'query': query,
            'fragment': fragment
        }

    base_parts = parse_url(base)
    url_parts = parse_url(url)

    if url_parts is None:
        return base

    # If url has a scheme, it's absolute
    if url_parts['scheme'] is not None:
        # Reconstruct the url
        result = url_parts['scheme'] + '://'
        if url_parts['netloc'] is not None:
            result += url_parts['netloc']
        result += url_parts['path']
        if url_parts['query'] is not None:
            result += '?' + url_parts['query']
        if url_parts['fragment'] is not None:
            result += '#' + url_parts['fragment']
        return result

    # If url starts with //, it's scheme-relative
    if url.startswith('//'):
        result = ''
        if base_parts['scheme'] is not None:
            result += base_parts['scheme'] + '://'
        # url_parts has netloc and path
        if url_parts['netloc'] is not None:
            result += url_parts['netloc']
        result += url_parts['path']
        if url_parts['query'] is not None:
            result += '?' + url_parts['query']
        if url_parts['fragment'] is not None:
            result += '#' + url_parts['fragment']
        return result

    # If url starts with /, it's an absolute path
    if url.startswith('/'):
        result = ''
        if base_parts['scheme'] is not None:
            result += base_parts['scheme'] + '://'
        if base_parts['netloc'] is not None:
            result += base_parts['netloc']
        result += url_parts['path']
        if url_parts['query'] is not None:
            result += '?' + url_parts['query']
        if url_parts['fragment'] is not None:
            result += '#' + url_parts['fragment']
        return result

    # If url starts with ? or #, it's query-only or fragment-only
    if url.startswith('?'):
        result = ''
        if base_parts['scheme'] is not None:
            result += base_parts['scheme'] + '://'
        if base_parts['netloc'] is not None:
            result += base_parts['netloc']
        result += base_parts['path']
        result += '?' + url_parts['query']
        if url_parts['fragment'] is not None:
            result += '#' + url_parts['fragment']
        return result

    if url.startswith('#'):
        result = ''
        if base_parts['scheme'] is not None:
            result += base_parts['scheme'] + '://'
        if base_parts['netloc'] is not None:
            result += base_parts['netloc']
        result += base_parts['path']
        if base_parts['query'] is not None:
            result += '?' + base_parts['query']
        result += '#' + url_parts['fragment']
        return result

    # Relative path reference
    # We need to merge the base path with the url path
    base_path = base_parts['path']
    url_path = url_parts['path']

    # Remove the last segment of base_path (the "current directory")
    if base_path:
        last_slash = base_path.rfind('/')
        if last_slash == -1:
            merged_path = url_path
        else:
            merged_path = base_path[:last_slash + 1] + url_path
    else:
        merged_path = url_path

    # Normalize the path (handle . and ..)
    def normalize_path(path):
        # Split by /
        segments = path.split('/')
        result = []
        for seg in segments:
            if seg == '.':
                continue
            elif seg == '..':
                if result and result[-1] != '':
                    result.pop()
                # If result is empty or last is '', keep the ..? 
                # Per RFC 3986, if there's nothing to pop, remove the ..
            else:
                result.append(seg)
        
        # Reconstruct
        normalized = '/'.join(result)
        
        # Handle leading slash
        if path.startswith('/'):
            if not normalized:
                normalized = '/'
            else:
                normalized = '/' + normalized
        else:
            if not normalized:
                normalized = ''
        
        return normalized

    merged_path = normalize_path(merged_path)

    result = ''
    if base_parts['scheme'] is not None:
        result += base_parts['scheme'] + '://'
    if base_parts['netloc'] is not None:
        result += base_parts['netloc']
    result += merged_path
    if url_parts['query'] is not None:
        result += '?' + url_parts['query']
    if url_parts['fragment'] is not None:
        result += '#' + url_parts['fragment']
    return result
