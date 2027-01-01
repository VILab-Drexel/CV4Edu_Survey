"""Find candidate papers and write a review digest. Nothing is added to the collection.

python3 scripts/discover.py --offline --fixtures tests/fixtures --out build/review
python3 scripts/discover.py --since 2027-01-01 --until 2027-01-14 --out build/review

Optional environment variables: CV4EDU_CONTACT (an institutional email sent to Crossref and OpenAlex),
CV4EDU_OPENALEX=1 (also search OpenAlex).
"""
import argparse, collections, csv, datetime, hashlib, html, json, os, pathlib, re, sys, time
import email.utils, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

from catalog import DECISION_FIELDS, FIELDS, ROOT, CatalogError, load, md, normalize_id, read_table, title_key

AGENT = 'CV4Edu-discovery/1.0 (+https://github.com/VILab-Drexel/CV4Edu_Survey)'
ATOM = {'a': 'http://www.w3.org/2005/Atom', 'x': 'http://arxiv.org/schemas/atom', 'o': 'http://a9.com/-/spec/opensearch/1.1/'}
MAX_BYTES = 20_000_000


class SourceError(Exception):
    pass


class Client:
    """Polite GET with cache, spacing between calls (retries included) and bounded backoff."""

    def __init__(self, gap, cache=None, opener=urllib.request.urlopen, sleep=time.sleep, clock=time.monotonic, tries=4):
        self.gap, self.cache, self.opener, self.sleep, self.clock, self.tries, self.last = gap, cache, opener, sleep, clock, tries, None

    def get(self, url):
        file = self.cache / hashlib.sha256(url.encode()).hexdigest() if self.cache else None
        if file and file.exists() and time.time() - file.stat().st_mtime < 86400:
            return file.read_bytes()
        for n in range(self.tries):
            if self.last is not None:
                self.sleep(max(0, self.gap - (self.clock() - self.last)))
            wait = min(60, 2 ** n * max(1, self.gap))
            try:
                with self.opener(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=30) as r:
                    data = r.read(MAX_BYTES + 1)
                self.last = self.clock()
                if len(data) > MAX_BYTES:
                    raise SourceError('response too large')
                if file:
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(data)
                return data
            except urllib.error.HTTPError as e:
                self.last, reason = self.clock(), f'HTTP {e.code}'
                if e.code not in (429, 500, 502, 503, 504):
                    raise SourceError(reason)
                wait = max(wait, retry_after(e.headers.get('Retry-After')))
                if wait > 300:
                    raise SourceError(f'{reason}, asked to wait {wait:.0f} seconds')
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                self.last, reason = self.clock(), type(e).__name__
            if n + 1 < self.tries:
                self.sleep(wait)
        raise SourceError(f'{reason} after {self.tries} tries')


def retry_after(value):
    if not value:
        return 0
    if value.strip().isdigit():
        return int(value)
    try:
        t = email.utils.parsedate_to_datetime(value)
        return max(0, (t - datetime.datetime.now(t.tzinfo or datetime.timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return 0


def clean(s):
    return ' '.join(re.sub(r'<[^>]{0,200}>', ' ', html.unescape(html.unescape(s or ''))).split())


# Adapters. Each yields (records, total) pages. "text" is used for matching only and never written out.

def parse_arxiv(data):
    if b'<!DOCTYPE' in data[:2000].upper():
        raise SourceError('unexpected document type')
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise SourceError('unreadable Atom response')
    out = []
    for e in root.findall('a:entry', ATOM):
        g = lambda t: clean(e.findtext(t, '', ATOM))
        link = g('a:id')
        if 'arxiv.org/abs/' not in link:
            raise SourceError('arXiv error: ' + g('a:summary')[:120])
        doi, note = g('x:doi'), g('x:comment') + ' ' + g('a:summary')
        rid = normalize_id(link)
        out.append({'id': rid, 'title': g('a:title'), 'url': 'https://arxiv.org/abs/' + rid[6:], 'first_public': g('a:published')[:10], 'updated': g('a:updated')[:10],
                    'venue': g('x:journal_ref'), 'aliases': [normalize_id(doi)] if doi else [], 'source': 'arXiv', 'text': g('a:summary'),
                    'withdrawn': bool(re.search(r'\bthis (paper|article|submission|manuscript) (has been|is|was) withdrawn|^withdrawn\b', note, re.I))})
    return out, int(root.findtext('o:totalResults', '0', ATOM) or 0)


def parse_crossref(data):
    m = json.loads(data)['message']
    out = []
    for i in m['items']:
        if not i.get('title') or i.get('type') in ('component', 'peer-review', 'grant', 'journal', 'proceedings', 'book'):
            continue
        parts = (i.get('issued', {}).get('date-parts') or [[None]])[0]
        rel = i.get('relation') or {}
        alias = [x['id'] for k in ('has-preprint', 'is-preprint-of', 'is-version-of') for x in rel.get(k, []) if x.get('id-type') in ('doi', 'arxiv')]
        ids = []
        for a in alias:
            try:
                ids.append(normalize_id('arxiv:' + a if re.fullmatch(r'\d{4}\.\d{4,5}(v\d+)?', a) else a))
            except CatalogError:
                pass
        doi = i['DOI'].lower()
        out.append({'id': normalize_id('doi:' + doi), 'title': clean(i['title'][0]), 'url': 'https://doi.org/' + doi,
                    'first_public': '-'.join(f'{p:02d}' for p in parts if p), 'updated': i.get('indexed', {}).get('date-time', '')[:10] if i.get('update-to') else '',
                    'venue': clean((i.get('container-title') or [''])[0]), 'aliases': ids, 'source': 'Crossref', 'text': clean(i.get('abstract')),
                    'withdrawn': any(u.get('type') in ('retraction', 'withdrawal') for u in i.get('update-to', []) + i.get('updated-by', []))})
    return out, m.get('total-results', 0)


def parse_openalex(data):
    m = json.loads(data)
    out = []
    for i in m['results']:
        if i.get('doi') and i.get('title'):
            src = ((i.get('primary_location') or {}).get('source') or {}).get('display_name') or ''
            words = ' '.join(i.get('abstract_inverted_index') or {})
            out.append({'id': normalize_id(i['doi']), 'title': clean(i['title']), 'url': i['doi'], 'first_public': i.get('publication_date') or '', 'updated': '',
                        'venue': clean(src), 'aliases': [], 'source': 'OpenAlex', 'text': words, 'withdrawn': bool(i.get('is_retracted'))})
    return out, m['meta']['count']


def quote(words):
    return ' OR '.join(f'all:"{w}"' if ' ' in w else f'all:{w}' for w in words)


def urls(source, pack, since, until, page, size, contact):
    enc = urllib.parse.urlencode
    if source == 'arxiv':
        q = f'({quote(pack["education"])}) AND ({quote(pack["visual"])}) AND submittedDate:[{since:%Y%m%d}0000 TO {until:%Y%m%d}2359]'
        return 'https://export.arxiv.org/api/query?' + enc({'search_query': q, 'start': page * size, 'max_results': size, 'sortBy': 'submittedDate', 'sortOrder': 'descending'})
    words = f'{pack["education"][0]} {pack["visual"][0]} {pack["visual"][1]}'
    if source == 'crossref':
        p = {'query.bibliographic': words, 'filter': f'from-created-date:{since},until-created-date:{until}', 'rows': size, 'offset': page * size, 'sort': 'relevance'}
        return 'https://api.crossref.org/works?' + enc({**p, **({'mailto': contact} if contact else {})})
    p = {'search': words, 'filter': f'from_publication_date:{since},to_publication_date:{until}', 'per-page': size, 'page': page + 1}
    return 'https://api.openalex.org/works?' + enc({**p, **({'mailto': contact} if contact else {})})


PARSE = {'arxiv': parse_arxiv, 'crossref': parse_crossref, 'openalex': parse_openalex}


def search(source, packs, since, until, client, cfg, contact=''):
    """Return records, a list of problems and the number of pages that worked."""
    found, problems, good = [], [], 0
    size, pages = cfg['page_size'][source], cfg['max_pages'][source]
    for pack in packs:
        for page in range(pages):
            try:
                records, total = PARSE[source](client.get(urls(source, pack, since, until, page, size, contact)))
            except (SourceError, KeyError, TypeError, ValueError) as e:
                problems.append(f'{source}, {pack["id"]}, page {page + 1}: {e if isinstance(e, SourceError) else "unexpected response"}')
                break
            good += 1
            found += [{**r, 'pack': pack['id']} for r in records]
            if (page + 1) * size >= total:
                break
        else:
            # Crossref and OpenAlex match loosely and rank by relevance, so only an arXiv cut loses true matches.
            if source == 'arxiv':
                problems.append(f'{source}, {pack["id"]}: stopped after {pages * size} of {total} results')
    return found, problems, good


def has(words, text):
    return [w for w in words if re.search(r'\b' + re.escape(w) + r'(s|es)?\b', text, re.I)]


def triage(records, cat, packs, cfg, decisions):
    """Merge exact identifiers, then sort every record into one queue."""
    merged, where = [], {}
    for r in records:
        ids = [r['id'], *r['aliases']]
        hit = next((where[i] for i in ids if i in where), None)
        if hit is None:
            hit = {**r, 'packs': [], 'sources': [], 'ids': []}
            merged.append(hit)
        for key, value in (('packs', r['pack']), ('sources', r['source'])):
            if value not in hit[key]:
                hit[key].append(value)
        hit['ids'] += [i for i in ids if i not in hit['ids']]
        hit['withdrawn'] |= r['withdrawn']
        for i in ids:
            where.setdefault(i, hit)
    by_pack, queues, titles = {p['id']: p for p in packs}, collections.defaultdict(list), {}
    for r in merged:
        text = f'{r["title"]} {r["text"]}'
        known = next((cat.by_id[i] for i in r['ids'] if i in cat.by_id), None)
        past = next((decisions[i] for i in r['ids'] if i in decisions), None)
        same = titles.setdefault(title_key(r['title']), r)
        r['duplicate'] = '; '.join(f'{why}: {i["title"]} ({i["id"]})' for _, i, why in cat.similar(r['title'])[:2])
        if same is not r:
            r['duplicate'] = '; '.join(filter(None, [f'same title in this digest: {same["id"]}', r['duplicate']]))
        scored = []
        for p in packs:
            e, v = has(p['education'], text), has(p['visual'], text)
            if e and v:
                scored.append((2 * len(has(e, r['title'])) + 2 * len(has(v, r['title'])) + len(e) + len(v), p, e, v))
        scored.sort(key=lambda x: (-x[0], x[1]['id']))
        noise = has(cfg['noise'], text)
        r['topic'] = (scored[0][1] if scored else by_pack[r['packs'][0]])['topic']
        r['score'] = (scored[0][0] if scored else 0) - 4 * len(noise)
        r['why_matched'] = f'{", ".join(scored[0][2][:2])} + {", ".join(scored[0][3][:2])}' if scored else 'search match only'
        if noise:
            r['why_matched'] += f' (lowered for: {", ".join(noise)})'
        if r['withdrawn']:
            q = 'withdrawn'
        elif known:
            new = [i for i in r['ids'] if i not in cat.by_id]
            q = 'updates' if new else 'known'
            r['duplicate'] = f'already listed as {known["id"]}: {known["title"]}'
        elif past and not (past['decision'] == 'declined' and r['updated'] > (past['candidate_updated'] or past['decided_on'])):
            q = 'decided'
        elif scored and r['score'] > 0:
            q = 'priority' if has(cfg['signals'], text) and has(cfg['education'], text) else 'unclear'
        elif has(cfg['enabling'], text) and not noise:
            q = 'enabling'
        else:
            q = 'weak'
        queues[q].append(r)
    for q in queues.values():
        q.sort(key=lambda r: (-r['score'], r['title'].casefold(), r['id']))
    return queues


def digest(queues, meta, budget):
    def item(r):
        rows = [f'- [{md(r["title"])}](<{r["url"]}>)', f'  - `{r["id"]}` · {", ".join(r["sources"])} · first public {r["first_public"] or "unknown"}' + (f' · {md(r["venue"])}' if r['venue'] else ''),
                f'  - Proposed topic: {r["topic"]} · matched {md(r["why_matched"])}']
        return rows + ([f'  - **Check for a duplicate:** {md(r["duplicate"])}'] if r['duplicate'] else [])
    p = queues['priority']
    lines = ['# CV4Edu discovery digest', '', f'Searched {meta["since"]} to {meta["until"]}. arXiv uses the submission date and Crossref uses the date a record was created, which can differ from publication.', '',
             '**Partial results.** Some searches failed or were cut short. See Problems below.' if meta['problems'] else 'All searches finished.', '',
             '| | Count |', '|---|---:|', f'| Retrieved | {meta["retrieved"]} |', f'| For review | {len(p)} |', f'| Less certain matches | {len(queues["unclear"])} |', f'| Enabling research | {len(queues["enabling"])} |',
             f'| New versions of listed papers | {len(queues["updates"])} |', f'| Already listed | {len(queues["known"])} |', f'| Already decided | {len(queues["decided"])} |',
             f'| Withdrawn or retracted | {len(queues["withdrawn"])} |', f'| Weak matches, not shown | {len(queues["weak"])} |', '',
             'The order reflects search terms. It does not measure research quality.', '', f'## Review first ({min(len(p), budget)})', '']
    for r in p[:budget]:
        lines += item(r)
    for name, rows in ((f'More matches ({max(0, len(p) - budget)})', p[budget:]), ('New versions of listed papers', queues['updates']), ('Less certain matches', queues['unclear']), ('Enabling research', queues['enabling']), ('Withdrawn or retracted', queues['withdrawn'])):
        if rows:
            lines += ['', f'## {name}', '']
            for r in rows:
                lines += item(r)
    if meta['problems']:
        lines += ['', '## Problems', ''] + [f'- {md(x)}' for x in meta['problems']]
    return '\n'.join(lines) + '\n'


def write(out, queues, meta, budget):
    out.mkdir(parents=True, exist_ok=True)
    (out / 'digest.md').write_text(digest(queues, meta, budget), encoding='utf8')
    keep = ('id', 'title', 'url', 'first_public', 'updated', 'venue', 'ids', 'sources', 'packs', 'topic', 'score', 'why_matched', 'duplicate')
    data = {'meta': meta, 'queues': {q: [{k: r[k] for k in keep} for r in queues[q]] for q in ('priority', 'unclear', 'enabling', 'updates', 'withdrawn')}}
    (out / 'candidates.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf8')
    with (out / 'proposals.tsv').open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, FIELDS, delimiter='\t', lineterminator='\n', restval='')
        w.writeheader()
        for q in ('priority', 'unclear', 'enabling'):
            for r in queues[q]:
                day = r['first_public'] if re.fullmatch(r'\d{4}-\d\d-\d\d', r['first_public']) else ''
                w.writerow({'id': r['id'], 'entity': 'work', 'title': r['title'], 'url': r['url'], 'year': r['first_public'][:4], 'venue': r['venue'], 'first_public_date': day, 'status': 'active',
                            'scope': 'enabling' if q == 'enabling' else 'education', 'primary_topic': r['topic'], 'aliases': '; '.join(i for i in r['ids'] if i != r['id'])})


def fixture_records(folder):
    for source in PARSE:
        for f in sorted(folder.glob(f'{source}*')):
            try:
                yield source, [{**r, 'pack': 'student-work'} for r in PARSE[source](f.read_bytes())[0]], None
            except (SourceError, KeyError, TypeError, ValueError) as e:
                yield source, [], f'{source}, {f.name}: {e if isinstance(e, SourceError) else "unexpected response"}'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    day = datetime.date.fromisoformat
    ap.add_argument('--offline', action='store_true', help='read saved responses instead of the network')
    ap.add_argument('--fixtures', type=pathlib.Path)
    ap.add_argument('--since', type=day)
    ap.add_argument('--until', type=day)
    ap.add_argument('--sources', default='arxiv,crossref' + (',openalex' if os.environ.get('CV4EDU_OPENALEX') == '1' else ''))
    ap.add_argument('--out', type=pathlib.Path, default=ROOT / 'build/review')
    a = ap.parse_args(argv)
    cfg = json.loads((ROOT / 'collection/queries.json').read_text(encoding='utf8'))
    until = a.until or datetime.datetime.now(datetime.timezone.utc).date()
    since = a.since or until - datetime.timedelta(days=14)
    if since > until:
        ap.error('--since must not be after --until')
    records, problems, good = [], [], 0
    if a.offline:
        if not a.fixtures:
            ap.error('--offline needs --fixtures')
        for _, rows, problem in fixture_records(a.fixtures):
            records += rows
            good += problem is None
            problems += [problem] if problem else []
    else:
        for source in a.sources.split(','):
            if source not in PARSE:
                ap.error(f'unknown source {source}')
            client = Client(cfg['gap_seconds'][source], ROOT / 'build/cache')
            rows, bad, n = search(source, cfg['packs'], since, until, client, cfg, os.environ.get('CV4EDU_CONTACT', ''))
            records, problems, good = records + rows, problems + bad, good + n
    decisions = {i['id']: i for i in read_table(ROOT / 'collection/decisions.tsv', DECISION_FIELDS)}
    queues = triage(records, load(), cfg['packs'], cfg, decisions)
    meta = {'since': str(since), 'until': str(until), 'offline': a.offline, 'retrieved': len(records), 'problems': problems}
    write(a.out, queues, meta, cfg['weekly_budget'])
    print(f'{len(records)} retrieved, {len(queues["priority"])} for review, {len(queues["enabling"])} enabling, {len(problems)} problems. See {a.out}/digest.md')
    if not good:
        sys.exit('Every search failed.')


if __name__ == '__main__':
    main()
