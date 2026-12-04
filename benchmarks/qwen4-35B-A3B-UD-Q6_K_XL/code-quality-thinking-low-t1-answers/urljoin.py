def urljoin_(base, url):
    import re

    _scheme_re = re.compile(r'^([A-Za-z][A-Za-z0-9+.\-]*):')

    def _split(uri):
        """Split a URI/reference into components.

        Returns (scheme, authority, path, query, fragment, query_defined,
        fragment_defined). scheme/authority are None when absent.
        """
        scheme = None
        rest = uri
        m = _scheme_re.match(uri)
        if m:
            scheme = m.group(1)
            rest = uri[m.end():]
        authority = None
        if rest.startswith('//'):
            rest = rest[2:]
            end = len(rest)
            for i, ch in enumerate(rest):
                if ch in '/?#':
                    end = i
                    break
            authority = rest[:end]
            rest = rest[end:]
        frag_i = rest.find('#')
        if frag_i >= 0:
            fragment = rest[frag_i + 1:]
            rest = rest[:frag_i]
            fragment_defined = True
        else:
            fragment = ''
            fragment_defined = False
        query_i = rest.find('?')
        if query_i >= 0:
            query = rest[query_i + 1:]
            path = rest[:query_i]
            query_defined = True
        else:
            query = ''
            path = rest
            query_defined = False
        return scheme, authority, path, query, fragment, query_defined, fragment_defined

    def _remove_dot_segments(path):
        """RFC 3986 section 5.2.4."""
        inp = path
        out = []
        while inp:
            if inp.startswith('../'):
                inp = inp[3:]
            elif inp.startswith('./'):
                inp = inp[2:]
            elif inp.startswith('/./'):
                inp = '/' + inp[3:]
            elif inp == '/.':
                inp = '/'
            elif inp.startswith('/../'):
                inp = '/' + inp[4:]
                if out:
                    out.pop()
            elif inp == '/..':
                inp = '/'
                if out:
                    out.pop()
            elif inp in ('.', '..'):
                inp = ''
            else:
                if inp.startswith('/'):
                    idx = inp.find('/', 1)
                else:
                    idx = inp.find('/')
                if idx == -1:
                    seg, inp = inp, ''
                else:
                    seg, inp = inp[:idx], inp[idx:]
                out.append(seg)
        return ''.join(out)

    def _merge(base_path, ref_path):
        if not base_path:
            return '/' + ref_path
        idx = base_path.rfind('/')
        if idx == -1:
            return ref_path
        return base_path[:idx + 1] + ref_path

    b_scheme, b_auth, b_path, b_query, b_frag, b_qdef, b_fdef = _split(base)
    r_scheme, r_auth, r_path, r_query, r_frag, r_qdef, r_fdef = _split(url)

    # No base: the reference is the result.
    if b_scheme is None and b_auth is None and not b_path:
        return url

    if r_scheme is not None:
        # A reference with a scheme replaces the base entirely.
        t_scheme = r_scheme
        t_auth = r_auth
        t_path = _remove_dot_segments(r_path)
        t_query = r_query if r_qdef else None
    elif r_auth is not None:
        # Scheme-relative reference (//host/p).
        t_scheme = b_scheme
        t_auth = r_auth
        t_path = _remove_dot_segments(r_path)
        t_query = r_query if r_qdef else None
    else:
        t_scheme = b_scheme
        t_auth = b_auth
        if not r_path:
            t_path = b_path
            t_query = r_query if r_qdef else (b_query if b_qdef else None)
        else:
            if r_path.startswith('/'):
                t_path = _remove_dot_segments(r_path)
            else:
                t_path = _remove_dot_segments(_merge(b_path, r_path))
            t_query = r_query if r_qdef else None

    result = ''
    if t_scheme is not None:
        result += t_scheme + ':'
    if t_auth is not None:
        result += '//' + t_auth
    result += t_path
    if t_query is not None:
        result += '?' + t_query
    if r_fdef:
        result += '#' + r_frag
    return result
