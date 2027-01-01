"""Read the survey snapshot and the living collection as one catalog. Python 3.9+, standard library only."""
import collections, csv, datetime, hashlib, html, json, pathlib, re, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTEXTS = ['Classroom learning and teaching', 'Student work', 'Embodied and procedural skills',
            'Accessibility and inclusive learning', 'Educational content', 'Informal learning',
            'Educational administration, safety, and governance']
FUNCTIONS = ['Perception', 'Interpretation', 'Assessment', 'Feedback and interaction', 'Content understanding',
             'Content generation', 'Institutional decisions and governance']
SNAPSHOT_FIELDS = ['title', 'year', 'url', 'context', 'function']
FIELDS = ('id entity title short_name url year venue first_public_date added_at status kinds scope area primary_topic secondary_topics '
          'methods modalities why aliases code_url data_url project_url verified_source').split()
EVIDENCE_FIELDS = 'id tag question test_types assistance locator source_url reviewed_on approved'.split()
DECISION_FIELDS = 'id decision decided_on candidate_updated reason'.split()
LISTS = ('kinds', 'secondary_topics', 'methods', 'modalities', 'aliases')
ARXIV = re.compile(r'(?:arxiv\.org/(?:abs|pdf|html)/|10\.48550/arxiv\.|^arxiv:)([a-z-]+(?:\.[a-z]{2})?/\d{7}|\d{4}\.\d{4,5})(?:v\d+)?', re.I)


class CatalogError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise CatalogError(message)


def normalize_id(value):
    """Return doi:..., arxiv:... or url:... for a link or identifier. Versions and letter case do not matter."""
    value = value.strip()
    m = ARXIV.search(value)
    if m:
        return 'arxiv:' + m[1].lower()
    m = re.match(r'(?:https?://(?:dx\.)?doi\.org/|doi:\s*)(10\.\d{4,9}/\S+)$', value, re.I) or re.match(r'(10\.\d{4,9}/\S+)$', value)
    if m:
        return 'doi:' + urllib.parse.unquote(m[1]).lower()
    if value.startswith('url:'):
        return value
    p = urllib.parse.urlsplit(value)
    need(p.scheme in ('http', 'https') and p.hostname, f'Not a link, DOI or arXiv number: {value!r}')
    return 'url:' + p.hostname.lower().removeprefix('www.') + p.path.rstrip('/') + (f'?{p.query}' if p.query else '')


def title_key(title):
    return re.sub(r'[\W_]', '', title.casefold())


def check_url(url, where):
    p = urllib.parse.urlsplit(url)
    need(p.scheme == 'https' and p.hostname and not p.username and not re.search(r'[\s<>\\"]', url), f'{where}: bad link {url!r}')


def check_date(value, where):
    try:
        need(datetime.date.fromisoformat(value).isoformat() == value, f'{where}: bad date {value!r}')
    except ValueError:
        raise CatalogError(f'{where}: bad date {value!r}')


def read_table(path, fields):
    with path.open(encoding='utf8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', strict=True)
        need(reader.fieldnames == fields, f'{path.name}: expected columns {fields}')
        rows = list(reader)
    for n, r in enumerate(rows, 2):
        need(None not in r and None not in r.values(), f'{path.name}:{n}: wrong number of columns')
        need(all(v == v.strip() and (v.isprintable() or not v) for v in r.values()), f'{path.name}:{n}: stray spaces or control characters')
    return rows


def write_table(path, fields, rows):
    with path.open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fields, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def split(value):
    return [x.strip() for x in value.split(';') if x.strip()]


def check_entry(row, tax, where):
    """Rules shared by resources.tsv, annotations.tsv and proposals."""
    topics = {t['slug'] for t in tax['topics']}
    need(row['area'] in ('', *tax['areas']) and bool(row['area']) == (row['primary_topic'] == 'enabling'), f'{where}: an entry under enabling needs a known area, and only there')
    need(row['primary_topic'] != 'enabling' or row['scope'] == 'enabling', f'{where}: enabling entries need scope enabling')
    for key in ('url', 'code_url', 'data_url', 'project_url', 'verified_source'):
        if row[key]:
            check_url(row[key], f'{where} {key}')
    for key in ('first_public_date', 'added_at'):
        if row[key]:
            check_date(row[key], f'{where} {key}')
    need(not row['year'] or re.fullmatch(r'(19|20)\d\d', row['year']), f'{where}: bad year')
    need(row['status'] in ('', 'active', 'deferred', 'withdrawn', 'retracted'), f'{where}: bad status')
    need(row['scope'] in ('', *tax['scopes']), f'{where}: bad scope')
    need(row['entity'] in ('', 'work', 'resource'), f'{where}: entity is work or resource')
    need(not set(split(row['kinds'])) - set(tax['kinds']), f'{where}: unknown kind {row["kinds"]!r}')
    sec = split(row['secondary_topics'])
    need(not row['primary_topic'] or row['primary_topic'] in topics | {'enabling'}, f'{where}: unknown topic {row["primary_topic"]!r}')
    need(not set(sec) - topics and len(sec) == len(set(sec)) <= 3 and row['primary_topic'] not in sec,
         f'{where}: use up to three known secondary topics that differ from the primary topic')
    need(len(row['why'].split()) <= 25, f'{where}: keep the reason to 25 words')


def load(root=ROOT, pinned=True):
    root = pathlib.Path(root)
    tax = json.loads((root / 'collection/taxonomy.json').read_text(encoding='utf8'))
    topics = {t['slug'] for t in tax['topics']}
    snap = root / tax['snapshot']['file']
    if pinned:
        need(hashlib.sha256(snap.read_bytes()).hexdigest() == tax['snapshot']['sha256'],
             'papers/index.tsv differs from the published survey snapshot. Add papers to collection/resources.tsv.')
    rules = {(r['context'], f): r for r in tax['routing'] for f in (FUNCTIONS if r['function'] == '*' else [r['function']])}
    need(all(c in CONTEXTS and f in FUNCTIONS and r['primary'] in topics and not set(r['secondary']) - topics
             for (c, f), r in rules.items()), 'taxonomy.json: bad routing rule')
    items, by_id = [], {}

    def add(item):
        for i in [item['id'], *item['aliases']]:
            need(i not in by_id, f'Duplicate identifier {i}: {item["title"]!r} and {by_id.get(i, item)["title"]!r}')
            by_id[i] = item
        items.append(item)

    for r in read_table(snap, SNAPSHOT_FIELDS):
        where = f'snapshot {r["title"][:50]!r}'
        need(all(r.values()) and re.fullmatch(r'\d{4}', r['year']) and r['context'] in CONTEXTS and r['function'] in FUNCTIONS, f'{where}: bad row')
        check_url(r['url'], where)
        rule = rules.get((r['context'], r['function']))
        add({**dict.fromkeys(FIELDS, ''), **{k: [] for k in LISTS}, **r, 'id': normalize_id(r['url']), 'entity': 'work', 'snapshot': dict(r),
             'status': 'active', 'primary_topic': rule['primary'] if rule else tax['fallback']['slug'],
             'secondary_topics': list(rule['secondary']) if rule else [], 'routed_by': 'rule' if rule else 'none'})
    for n, r in enumerate(read_table(root / 'collection/annotations.tsv', FIELDS), 2):
        where = f'annotations.tsv:{n}'
        check_entry(r, tax, where)
        item = by_id.get(r['id'])
        need(item and item['snapshot'] and item['id'] == r['id'] and 'noted' not in item, f'{where}: needs one row per snapshot id, got {r["id"]!r}')
        need(not r['entity'] and not r['added_at'], f'{where}: entity and added_at come from the snapshot')
        need(r['primary_topic'] or not r['secondary_topics'], f'{where}: set a primary topic with the secondary topics')
        need(r['verified_source'] or not any(r[k] for k in ('title', 'url', 'year', 'venue', 'first_public_date')), f'{where}: cite verified_source for bibliographic changes')
        item['noted'] = True
        if r['primary_topic']:
            item.update(primary_topic=r['primary_topic'], secondary_topics=split(r['secondary_topics']), routed_by='editor')
        for k in FIELDS:
            if k in ('id', 'primary_topic', 'secondary_topics') or not r[k]:
                continue
            item[k] = split(r[k]) if k in LISTS else r[k]
        for a in item['aliases'] + ([normalize_id(r['url'])] if r['url'] else []):
            a = normalize_id(a)
            need(by_id.get(a, item) is item, f'{where}: {a} already belongs to another entry')
            by_id[a] = item
    for n, r in enumerate(read_table(root / 'collection/resources.tsv', FIELDS), 2):
        where = f'resources.tsv:{n}'
        check_entry(r, tax, where)
        for k in ('id', 'entity', 'title', 'url', 'primary_topic', 'scope', 'why', 'verified_source', 'status'):
            need(r[k], f'{where}: {k} is required')
        need(r['entity'] == 'work' or r['kinds'], f'{where}: a resource needs a kind')
        need(r['id'] == normalize_id(r['id']), f'{where}: write the id as {normalize_id(r["id"])}')
        need(r['first_public_date'] <= tax['as_of'] and r['added_at'] <= tax['as_of'], f'{where}: date is after as_of in taxonomy.json')
        item = {**r, **{k: split(r[k]) for k in LISTS}, 'snapshot': None, 'routed_by': 'editor'}
        item['aliases'] = [a for a in dict.fromkeys(normalize_id(x) for x in [*item['aliases'], r['url']]) if a != r['id']]
        add(item)
    titles = {}
    for i in items:
        other = titles.setdefault(title_key(i['title']), i)
        need(other is i or other['entity'] != i['entity'], f'Duplicate title {i["title"]!r}')
        i['evidence'] = {}
    for n, r in enumerate(read_table(root / 'collection/evidence.tsv', EVIDENCE_FIELDS), 2):
        where = f'evidence.tsv:{n}'
        need(all(v for k, v in r.items() if k != 'assistance'), f'{where}: every column is required')
        need(r['assistance'] in (tax['assistance'] if r['tag'] == 'L' else ('',)), f'{where}: assistance describes learning tests only')
        need(r['id'] in by_id and by_id[r['id']]['id'] == r['id'], f'{where}: unknown id {r["id"]}')
        need(r['tag'] in tax['tests'] and not set(split(r['test_types'])) - set(tax['tests'][r['tag']]), f'{where}: unknown tag or test')
        need(r['approved'] in ('survey', 'editor'), f'{where}: approved is survey or editor')
        check_url(r['source_url'], where)
        check_date(r['reviewed_on'], where)
        ev = by_id[r['id']]['evidence']
        need(r['tag'] not in ev, f'{where}: one row per study and tag')
        ev[r['tag']] = {**r, 'test_types': split(r['test_types'])}
    return Catalog(tax, items, by_id)


class Catalog:
    def __init__(self, tax, items, by_id):
        self.tax, self.items, self.by_id = tax, items, by_id
        self.topics = {t['slug']: t for t in [*tax['topics'], tax['enabling'], tax['fallback']]}
        self.active = sorted((i for i in items if i['status'] == 'active'), key=sort_key)
        self.works = [i for i in self.active if i['entity'] == 'work']
        self.resources = [i for i in self.active if i['entity'] == 'resource']
        self.snapshot = [i for i in items if i['snapshot']]
        self.this_year = int(tax['as_of'][:4])

    def primary(self, slug):
        return [i for i in self.active if i['primary_topic'] == slug]

    def about(self, slug):
        """Every entry with this topic, main or not."""
        return [i for i in self.active if slug in topics_of(i)]

    def years(self):
        return collections.Counter(i['year'] for i in self.works if i['year'])

    def similar(self, title, limit=0.86):
        """Possible duplicates by title. A shared acronym is a reason to look, never a reason to merge."""
        import difflib
        key, acro, out = title_key(title), acronym(title), []
        for i in self.items:
            other = title_key(i['title'])
            m = difflib.SequenceMatcher(None, key, other, autojunk=False)
            ratio = m.ratio() if m.real_quick_ratio() >= limit and m.quick_ratio() >= limit else 0
            if ratio >= limit:
                out.append((ratio, i, 'similar title'))
            elif acro and acro == acronym(i['title']):
                out.append((ratio, i, 'same short name'))
        return sorted(out, key=lambda x: (-x[0], x[1]['id']))


def acronym(title):
    m = re.match(r'([^\s:]{3,24}):\s', title)
    return title_key(m[1]) if m and re.search(r'[A-Z].*[A-Z0-9]', m[1]) else ''


def topics_of(i):
    return [i['primary_topic'], *i['secondary_topics']]


def sort_key(i):
    return (-int(i['year'] or 0), i['title'].casefold(), i['id'])


def md(text):
    """Escape text from outside for Markdown, including HTML."""
    return re.sub(r'([*_^~\[\]\\`|$@#])', lambda m: f'&#{ord(m[0])};', html.escape(' '.join(text.split()), quote=False))
