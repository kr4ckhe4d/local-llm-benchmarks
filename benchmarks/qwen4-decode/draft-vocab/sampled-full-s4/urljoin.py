def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin behavior from scratch, implementing
    RFC 3986 reference resolution.
    """
    if not url:
        # Empty reference: return base without its fragment
        if '#' in base:
            return base.split('#', 1)[0]
        return base

    # Parse base into components
    base_scheme = ''
    base_netloc = ''
    base_path = ''
    base_query = ''
    base_fragment = ''

    # Extract scheme
    if '://' in base:
        idx = base.index('://')
        base_scheme = base[:idx].lower()
        rest = base[idx + 3:]
    else:
        rest = base

    # Extract netloc
    if rest.startswith('//'):
        rest = rest[2:]
        if '/' in rest:
            idx = rest.index('/')
            base_netloc = rest[:idx]
            rest = rest[idx:]
        elif '?' in rest:
            idx = rest.index('?')
            base_netloc = rest[:idx]
            rest = rest[idx:]
        elif '#' in rest:
            idx = rest.index('#')
            base_netloc = rest[:idx]
            rest = rest[idx:]
        else:
            base_netloc = rest
            rest = ''
    else:
        base_netloc = ''

    # Extract path, query, fragment from rest
    # Fragment comes first in parsing order but is last in string
    if '#' in rest:
        idx = rest.index('#')
        base_fragment = rest[idx + 1:]
        rest = rest[:idx]
    else:
        base_fragment = ''

    if '?' in rest:
        idx = rest.index('?')
        base_query = rest[idx + 1:]
        rest = rest[:idx]
    else:
        base_query = ''

    base_path = rest

    # Parse reference (url) into components
    ref_scheme = ''
    ref_netloc = ''
    ref_path = ''
    ref_query = ''
    ref_fragment = ''

    # Extract scheme
    if '://' in url:
        idx = url.index('://')
        ref_scheme = url[:idx].lower()
        rest = url[idx + 3:]
    else:
        rest = url

    # Extract netloc
    if rest.startswith('//'):
        rest = rest[2:]
        if '/' in rest:
            idx = rest.index('/')
            ref_netloc = rest[:idx]
            rest = rest[idx:]
        elif '?' in rest:
            idx = rest.index('?')
            ref_netloc = rest[:idx]
            rest = rest[idx:]
        elif '#' in rest:
            idx = rest.index('#')
            ref_netloc = rest[:idx]
            rest = rest[idx:]
        else:
            ref_netloc = rest
            rest = ''
    else:
        ref_netloc = ''

    # Extract path, query, fragment from rest
    if '#' in rest:
        idx = rest.index('#')
        ref_fragment = rest[idx + 1:]
        rest = rest[:idx]
    else:
        ref_fragment = ''

    if '?' in rest:
        idx = rest.index('?')
        ref_query = rest[idx + 1:]
        rest = rest[:idx]
    else:
        ref_query = ''

    ref_path = rest

    # Now apply RFC 3986 Section 5.2.2 resolution algorithm

    if ref_scheme and ref_scheme == base_scheme:
        # Same scheme: remove scheme from reference
        ref_scheme = ''

    if ref_scheme:
        # Different scheme: use reference's components
        target_scheme = ref_scheme
        target_netloc = ref_netloc
        target_path = ref_path
        target_query = ref_query
        target_fragment = ref_fragment
    else:
        target_scheme = base_scheme
        if ref_netloc:
            # Reference has netloc
            target_netloc = ref_netloc
            target_path = ref_path
            target_query = ref_query
            target_fragment = ref_fragment
        else:
            # No netloc in reference
            target_netloc = base_netloc
            if ref_path == '':
                target_path = base_path
                if ref_query != '':
                    target_query = ref_query
                else:
                    target_query = base_query
            else:
                if ref_path.startswith('/'):
                    # Absolute path
                    target_path = ref_path
                else:
                    # Merge base path with reference path
                    # Take base path up to last slash
                    if base_netloc and not base_path:
                        merged = '/' + ref_path
                    else:
                        # Remove last segment from base path
                        if base_path.endswith('/'):
                            merged = base_path + ref_path
                        else:
                            last_slash = base_path.rfind('/')
                            if last_slash == -1:
                                merged = ref_path
                            else:
                                merged = base_path[:last_slash + 1] + ref_path
                    target_path = merged
                target_query = ref_query
            target_fragment = ref_fragment

    # Normalize the path (remove dot segments)
    target_path = _remove_dot_segments(target_path)

    # Assemble the result
    result = ''
    if target_scheme:
        result += target_scheme + '://'
    else:
        # No scheme: if netloc present, include //
        if target_netloc:
            result += '//'
    if target_netloc:
        result += target_netloc
    result += target_path
    if target_query != '':
        result += '?' + target_query
    if target_fragment != '':
        result += '#' + target_fragment

    return result


def _remove_dot_segments(path):
    """
    Remove dot segments from a URL path per RFC 3986 Section 5.2.4.
    """
    if not path:
        return path

    # We need to preserve leading slashes and handle the path carefully
    # The algorithm works on the path as a string

    # Count leading slashes
    leading_slashes = 0
    for ch in path:
        if ch == '/':
            leading_slashes += 1
        else:
            break

    # Work with the remaining part after leading slashes
    remaining = path[leading_slashes:]

    # Split into segments by '/'
    # But we need to be careful: the path may end with '/'
    # Let's use a stack-based approach

    # We'll process the path character by character or segment by segment
    # RFC 3986 algorithm:
    # Input: path
    # Output: output buffer

    # Let's implement the standard algorithm
    input_buf = path
    output_buf = []

    # The algorithm from RFC 3986 5.2.4:
    # A.  While the input buffer is not empty, perform the following steps.
    #     Let input be the input buffer.
    #     1.  If the first two characters in the input string are equal to
    #         "..", then indicate that the base buffer is to be truncated in
    #         the manner described by steps 2 and 3 below; remove the first
    #         two characters from the input string; and append a "/"
    #         character to the last segment of the output buffer.
    #
    #     Actually, let me use a cleaner implementation.

    # Simpler approach: split into segments, process, rejoin
    # But we need to handle the leading slash and trailing slash properly

    # Let's use the standard algorithm directly
    # Input buffer = path
    # Output buffer = empty

    # We'll work with the path as-is
    inp = path
    out = []

    # The RFC algorithm:
    # 1. If the first two characters in the input string are equal to "..",
    #    then indicate that the base buffer is to be truncated...
    # This is complex. Let me use a well-known implementation.

    # Alternative: split by '/', process segments
    # Preserve the leading slash
    has_leading_slash = path.startswith('/')
    has_trailing_slash = path.endswith('/') and len(path) > 1

    # Split the path into segments
    # For a path like "/a/b/c", segments are ["a", "b", "c"]
    # For a path like "a/b/c", segments are ["a", "b", "c"]
    # For a path like "/a/b/", segments are ["a", "b"] with trailing slash

    if path == '/':
        return '/'

    # Remove leading slash for processing
    p = path
    if p.startswith('/'):
        p = p[1:]

    # Split into segments
    segments = p.split('/')

    # Process segments
    result_segments = []
    for seg in segments:
        if seg == '.':
            # Skip
            continue
        elif seg == '..':
            if result_segments:
                result_segments.pop()
            # If no segments to pop, we stay at root
        else:
            result_segments.append(seg)

    # Reconstruct
    new_path = '/'.join(result_segments)

    if has_leading_slash:
        new_path = '/' + new_path
    if has_trailing_slash and new_path != '/':
        new_path += '/'

    # If the result is empty but we had a leading slash, return '/'
    if not new_path and has_leading_slash:
        new_path = '/'

    return new_path
