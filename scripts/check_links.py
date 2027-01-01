"""Check links. Never edits or removes anything.

python3 scripts/check_links.py --offline     local files and anchors, no network
python3 scripts/check_links.py --out build/links   also request every outside link once a month
"""
import argparse, collections, concurrent.futures, html, http.client, ipaddress, json, pathlib, re, socket, sys, time
import urllib.error, urllib.parse, urllib.request

from catalog import ROOT, load

AGENT = 'CV4Edu-links/1.0 (+https://github.com/VILab-Drexel/CV4Edu_Survey)'
LINK = re.compile(r'\]\(\s*(?:<([^>]*)>|((?:[^()\s]|\([^()\s]*\))*))\s*\)')


def slug(heading):
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', html.unescape(heading)).replace('`', '').replace('*', '')
    return re.sub(r'[^\w\- ]', '', text.strip().lower()).replace(' ', '-')


def anchors(text):
    found, seen = set(re.findall(r'<a (?:id|name)="([^"]+)"', text)), collections.Counter()
    for h in re.findall(r'^#{1,6}\s+(.+?)\s*$', re.sub(r'^```.*?^```', '', text, flags=re.S | re.M), re.M):
        s = slug(h)
        found.add(s + (f'-{seen[s]}' if seen[s] else ''))
        seen[s] += 1
    return found


def links(text):
    return [a or b for a, b in LINK.findall(re.sub(r'^```.*?^```|`[^`\n]*`', '', text, flags=re.S | re.M))]


def pages(root):
    return sorted(p for p in root.rglob('*.md') if not {'build', '.git'} & set(p.relative_to(root).parts))


def check_local(root):
    texts = {p.resolve(): p.read_text(encoding='utf8') for p in pages(root)}
    names, bad = {p: anchors(t) for p, t in texts.items()}, []
    for p, t in texts.items():
        for u in links(t):
            if re.match(r'[a-z][a-z0-9+.-]*:', u, re.I):
                continue
            path, _, frag = u.partition('#')
            target = (p.parent / urllib.parse.unquote(path)).resolve() if path else p
            where = f'{p.relative_to(root.resolve())}: {u}'
            if root.resolve() not in [target, *target.parents] or not target.exists():
                bad.append(f'{where} (missing file)')
            elif frag and target.suffix == '.md' and frag not in names.get(target, ()):
                bad.append(f'{where} (missing anchor)')
    return bad


def public_host(host, resolve=socket.getaddrinfo):
    """True only when every address of the host is on the public internet."""
    try:
        return all(ipaddress.ip_address(a[4][0].split('%')[0]).is_global for a in resolve(host, 443))
    except (OSError, ValueError):
        return None


def allowed(url, resolve=socket.getaddrinfo):
    p = urllib.parse.urlsplit(url)
    if p.scheme != 'https' or not p.hostname or p.username or p.port not in (None, 443):
        return 'blocked'
    ok = public_host(p.hostname, resolve)
    return 'ok' if ok else 'blocked' if ok is False else 'uncertain'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def request(url, resolve=socket.getaddrinfo, opener=None):
    """Return (status, detail). Each redirect is checked before it is followed."""
    opener = opener or urllib.request.build_opener(NoRedirect)
    for _ in range(6):
        state = allowed(url, resolve)
        if state != 'ok':
            return state, 'host is not public HTTPS' if state == 'blocked' else 'host did not resolve'
        try:
            with opener.open(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=20) as r:
                r.read(65536)
            return 'ok', ''
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get('Location'):
                url = urllib.parse.urljoin(url, e.headers['Location'])
                continue
            return ('broken' if e.code in (404, 410) else 'uncertain'), f'HTTP {e.code}'
        except (OSError, http.client.HTTPException, ValueError) as e:
            return 'uncertain', type(e).__name__
    return 'uncertain', 'too many redirects'


def check_outside(urls, ask=request, sleep=time.sleep):
    """One request at a time per host. A failure is asked again before it is reported."""
    hosts = collections.defaultdict(list)
    for u in sorted(urls):
        hosts[urllib.parse.urlsplit(u).hostname].append(u)

    def host(batch):
        out = {}
        for u in batch:
            out[u] = ask(u)
            sleep(1)
        for u in [u for u in batch if out[u][0] == 'broken']:
            sleep(5)
            out[u] = ask(u)
        return out
    result = {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for part in pool.map(host, hosts.values()):
            result.update(part)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--offline', action='store_true')
    ap.add_argument('--out', type=pathlib.Path, default=ROOT / 'build/links')
    a = ap.parse_args(argv)
    bad = check_local(ROOT)
    print('\n'.join(bad) or f'Local links and anchors work in {len(pages(ROOT))} pages.')
    if a.offline:
        sys.exit(bool(bad))
    urls = {i[k] for i in load().items for k in ('url', 'code_url', 'data_url', 'project_url') if i[k]}
    urls |= {u for n in ('README.md', 'survey/README.md', 'survey/reading-paths.md', 'CONTRIBUTING.md') for u in links((ROOT / n).read_text(encoding='utf8')) if u.startswith('https:')}
    result = check_outside(urls)
    count = collections.Counter(s for s, _ in result.values())
    lines = ['# Link check', '', f'{len(result)} links: ' + ', '.join(f'{count[s]} {s}' for s in ('ok', 'broken', 'uncertain', 'blocked')), '',
             'Many publishers refuse automated requests, so “uncertain” usually means the link works in a browser. Nothing is removed automatically.', '']
    for s in ('broken', 'blocked', 'uncertain'):
        rows = [(u, d) for u, (x, d) in sorted(result.items()) if x == s]
        if rows:
            lines += [f'## {s.capitalize()}', ''] + [f'- <{u}> ({d})' for u, d in rows] + ['']
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / 'links.md').write_text('\n'.join(lines), encoding='utf8')
    print(lines[2])
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
