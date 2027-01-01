"""Offline tests. Run with: python3 -m unittest discover -s tests"""
import contextlib, hashlib, io, json, pathlib, re, shutil, subprocess, sys, tempfile, unittest, urllib.error
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import approve, build, catalog, check_links, discover

GAZE = 'doi:10.1145/3411764.3445269'
PRE = 'arxiv:2605.30673'
NEW = {'id': 'arxiv:2501.90001', 'entity': 'work', 'title': 'Fixture: A New Work (with Parentheses), “Quotes” and 数学', 'url': 'https://arxiv.org/abs/2501.90001', 'year': '2025',
       'added_at': '2026-12-30', 'status': 'active', 'scope': 'education', 'primary_topic': 'tutoring', 'secondary_topics': 'assessment; student-work', 'why': 'A fixture.',
       'verified_source': 'https://arxiv.org/abs/2501.90001'}


class Sandbox(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = pathlib.Path(t.name)
        for d in ('collection', 'papers', 'survey'):
            shutil.copytree(ROOT / d, self.root / d)
        shutil.copy(ROOT / 'README.md', self.root)
        for n in ('resources.tsv', 'annotations.tsv'):
            self.table(n)

    def table(self, name, *rows):
        fields = {'evidence.tsv': catalog.EVIDENCE_FIELDS, 'decisions.tsv': catalog.DECISION_FIELDS}.get(name, catalog.FIELDS)
        catalog.write_table(self.root / 'collection' / name, fields, [{**dict.fromkeys(fields, ''), **r} for r in rows])

    def set_tax(self, **changes):
        f = self.root / 'collection/taxonomy.json'
        f.write_text(json.dumps({**json.loads(f.read_text('utf8')), **changes}), 'utf8')

    def load(self):
        return catalog.load(self.root)

    def refused(self, pattern):
        return self.assertRaisesRegex(catalog.CatalogError, pattern)


class Snapshot(unittest.TestCase):
    def test_bytes_and_counts(self):
        tax = json.loads((ROOT / 'collection/taxonomy.json').read_text('utf8'))
        self.assertEqual(hashlib.sha256((ROOT / 'papers/index.tsv').read_bytes()).hexdigest(), tax['snapshot']['sha256'])
        rows = [i['snapshot'] for i in catalog.load().snapshot]
        self.assertEqual(len({r['url'] for r in rows}), 308)
        years = [r['year'] for r in rows]
        self.assertEqual([years.count(y) for y in ('2027', '2026', '2025')], [8, 66, 79])
        grid = [[sum(r['context'] == c and r['function'] == f for r in rows) for f in catalog.FUNCTIONS] for c in catalog.CONTEXTS]
        self.assertEqual(grid, [[33, 44, 4, 3, 0, 0, 0], [3, 0, 43, 4, 0, 0, 0], [11, 1, 45, 21, 0, 0, 0], [4, 4, 0, 7, 0, 6, 0],
                                [0, 0, 0, 3, 22, 24, 0], [4, 1, 0, 4, 0, 1, 0], [0, 0, 0, 0, 0, 0, 16]])

    def test_published_evidence(self):
        """Totals printed in Tables 7 and 8 of the survey."""
        rows = catalog.read_table(ROOT / 'collection/evidence.tsv', catalog.EVIDENCE_FIELDS)
        rows = [r for r in rows if r['approved'] == 'survey']
        kinds = [t for r in rows for t in catalog.split(r['test_types'])]
        self.assertEqual([sum(r['tag'] == t for r in rows) for t in 'CVL'], [0, 32, 12])
        self.assertEqual([kinds.count(t) for t in ('Independent measure', 'Group differences', 'Irrelevant influences', 'Expert judgment', 'Known groups')], [7, 10, 6, 10, 1])
        self.assertEqual([kinds.count(t) for t in ('Immediate test', 'Delayed test', 'Visual function isolated')], [12, 2, 2])


class Catalog(Sandbox):
    def test_edited_snapshot_is_refused(self):
        with (self.root / 'papers/index.tsv').open('a') as f:
            f.write('X\t2026\thttps://example.org/x\tStudent work\tAssessment\n')
        with self.refused('snapshot'):
            self.load()

    def test_addition_and_years(self):
        self.table('resources.tsv', NEW, {**NEW, 'id': 'url:example.org/tool', 'url': 'https://example.org/tool', 'entity': 'resource', 'kinds': 'tool', 'title': 'Fixture tool', 'year': ''},
                   {**NEW, 'id': 'url:example.org/old', 'url': 'https://example.org/old', 'title': 'Fixture undated paper', 'year': ''})
        c = self.load()
        self.assertEqual((len(c.works), len(c.resources), len(c.snapshot)), (310, 1, 308))
        files = build.render(c, self.root)
        self.assertIn('Fixture undated paper', files['years/undated.md'])
        self.assertNotIn('Fixture tool', ''.join(t for n, t in files.items() if n.startswith('years/')))
        self.assertIn('## Recently added', files['README.md'])
        self.assertIn('**310 papers** · **1 tools and guides**', files['README.md'])
        for i in c.works:  # once in the year pages and once under each of its topics
            link = f'](<{i["url"]}>)'
            self.assertEqual(sum(t.count(link) for n, t in files.items() if n.startswith('years/')), 1, i['title'])
            own = {n: t.count(link) for n, t in files.items() if n.startswith('topics/') and link in t}
            self.assertEqual(own, {f'topics/{s}.md': 1 for s in catalog.topics_of(i)})

    def test_preprint_becomes_publication(self):
        self.table('annotations.tsv', {'id': PRE, 'url': 'https://doi.org/10.9999/edition', 'year': '2028', 'venue': 'Fixture Journal', 'first_public_date': '2026-05-28', 'verified_source': 'https://doi.org/10.9999/edition'})
        c = self.load()
        i = c.by_id[PRE]
        self.assertEqual((len(c.works), i['year'], i['first_public_date'], i['snapshot']['year']), (308, '2028', '2026-05-28', '2026'))
        self.assertIs(c.by_id['doi:10.9999/edition'], i)
        files = build.render(c, self.root)
        self.assertIn('Future edition year', files['years/2028.md'])
        self.assertIn('2028, future edition', files['README.md'])
        self.assertIn('https://arxiv.org/abs/2605.30673', files['papers/classroom.md'])
        self.assertNotIn('10.9999/edition', files['survey/README.md'] + files['papers/classroom.md'])

    def test_as_of_marks_future_years(self):
        self.set_tax(as_of='2026-12-31')
        self.assertIn('[2027, future edition]', build.render(self.load(), self.root)['README.md'])

    def test_duplicates_are_refused(self):
        for change, why in (({'id': PRE, 'url': 'https://arxiv.org/abs/2605.30673v2'}, 'Duplicate identifier'), ({'aliases': 'https://DOI.org/10.1145/3411764.3445269'}, 'Duplicate identifier'),
                            ({'title': 'TeachObs: a human-validated benchmark for multimodal teaching observation and model evaluation'}, 'Duplicate title')):
            self.table('resources.tsv', {**NEW, **change})
            with self.refused(why):
                self.load()

    def test_similar_titles_stay_separate(self):
        self.table('resources.tsv', {**NEW, 'title': 'The Aftermath of DrawEduMath: Vision Language Models Underperform with Struggling Students in Geometry'})
        self.assertEqual(len(self.load().works), 309)

    def test_bad_rows_are_refused(self):
        for change in ({'url': 'http://example.org'}, {'url': 'https://u@example.org/x'}, {'primary_topic': 'nope'}, {'secondary_topics': 'tutoring'}, {'why': 'word ' * 25 + 'word'}, {'added_at': '2026-02-30'},
                       {'added_at': '2099-01-01'}, {'verified_source': ''}, {'kinds': 'paperware'}, {'year': '26'}, {'id': 'arxiv:2501.90001v2'}):
            self.table('resources.tsv', {**NEW, **change})
            with self.assertRaises(catalog.CatalogError, msg=str(change)):
                self.load()

    def test_withdrawn_work_leaves_lists_but_not_the_map(self):
        self.table('annotations.tsv', {'id': PRE, 'status': 'withdrawn'})
        (self.root / 'collection/featured.json').write_text('{"picks": []}')
        c = self.load()
        files = build.render(c, self.root)
        self.assertEqual(len(c.works), 307)
        self.assertNotIn('2605.30673', files['years/2026.md'])
        self.assertIn('2605.30673', files['papers/classroom.md'])

    def test_evidence_needs_provenance(self):
        row = {'id': GAZE, 'tag': 'L', 'question': 'q', 'test_types': 'Immediate test', 'assistance': 'procedure', 'locator': 'Section 7', 'source_url': 'https://doi.org/10.1145/3411764.3445269', 'reviewed_on': '2026-12-31', 'approved': 'editor'}
        self.table('evidence.tsv', row)
        self.load()
        for change in ({'locator': ''}, {'approved': 'no'}, {'test_types': 'Great result'}, {'assistance': ''}, {'tag': 'V'}, {'id': 'doi:10.9999/none'}):
            self.table('evidence.tsv', {**row, **change})
            with self.assertRaises(catalog.CatalogError, msg=str(change)):
                self.load()

    def test_identifiers(self):
        for a, b in (('https://arxiv.org/pdf/2501.00001v3', 'arxiv:2501.00001'), ('10.48550/arXiv.2501.00001', 'arxiv:2501.00001'), ('https://dx.doi.org/10.1/AB', None), ('doi:10.1145/ABC.(1)', 'doi:10.1145/abc.(1)'),
                     ('https://www.Example.org/a/', 'url:example.org/a'), ('https://arxiv.org/abs/cs/0112017', 'arxiv:cs/0112017')):
            if b:
                self.assertEqual(catalog.normalize_id(a), b)

    def test_topics_are_never_guessed(self):
        c = catalog.load(self.root)
        self.assertTrue(all(i['primary_topic'] == 'review' for i in c.works if i['routed_by'] == 'none'))
        self.assertEqual(sum(i['routed_by'] == 'none' for i in c.works), 51)


class Build(unittest.TestCase):
    def run_build(self, root, *args):
        return subprocess.run([sys.executable, ROOT / 'scripts/build.py', '--root', root, *args], capture_output=True, text=True)

    def test_repeatable_and_checked(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            a, b = pathlib.Path(a), pathlib.Path(b)
            self.assertNotEqual(self.run_build(a, '--check').returncode, 0)
            for d in (a, b):
                self.assertEqual(self.run_build(d).returncode, 0)
            read = lambda d: {p.relative_to(d): p.read_bytes() for p in d.rglob('*') if p.is_file()}
            self.assertEqual(read(a), read(b))
            self.assertEqual(self.run_build(a, '--check').returncode, 0)
            (a / 'topics/extra.md').write_text('old')
            self.assertIn('topics/extra.md', self.run_build(a, '--check').stderr)
            (a / 'topics/extra.md').unlink()
            (a / 'years/2026.md').write_text('stale')
            self.assertIn('Regenerate years/2026.md', self.run_build(a, '--check').stderr)

    def test_escaping(self):
        c = catalog.load()
        c.works[0]['title'] = '</script><img src=x onerror=alert(1)> [x](javascript:1) | `a`'
        files = build.render(c)
        page = files['docs/index.html']
        self.assertEqual(page.count('</script>'), 2)
        for n, t in files.items():
            if n.endswith('.md'):
                self.assertNotIn('<img', t, n)
                self.assertNotIn('](javascript', t, n)
        data = json.loads(re.search(r'id="data">(.*?)</script>', page, re.S)[1])
        self.assertIn(c.works[0]['title'], [i['t'] for i in data['items']])
        self.assertEqual(sum(i.get('c') == 0 for i in data['items']), 84)
        self.assertEqual(sum(i.get('f') == 0 for i in data['items']), 55)

    def test_explorer_loads_nothing(self):
        page = (ROOT / 'scripts/explorer.html').read_text('utf8')
        self.assertNotRegex(page, r'<(script|img|link|iframe)[^>]+(src|href)=|@import|fetch\(|innerHTML')

    def test_badges(self):
        def light(h):
            v = [int(h[n:n + 2], 16) / 255 for n in (1, 3, 5)]
            v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
            return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
        for c in build.COLORS.values():
            self.assertGreaterEqual(1.05 / (light(c) + .05), 4.5, c)
        page = (ROOT / 'topics/student-work.md').read_text('utf8')
        for line in re.findall(r'^  \[!.*$', page, re.M):
            self.assertIn(line.count('!['), (1, 2, 3, 4))
        self.assertNotIn('![](', page)

    def test_readme_stays_short(self):
        text = (ROOT / 'README.md').read_text('utf8')
        words = re.sub(r'\]\([^)]*\)|<!--.*?-->|<[^>]+>', ' ', text).split()
        self.assertLessEqual(len([w for w in words if re.search(r'\w', w)]), 700)
        for a in ('paper-map', 'reading-paths', 'datasets-and-benchmarks'):  # linked from the project page
            self.assertIn(a, check_links.anchors(text))


class Discover(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / 'collection/queries.json').read_text('utf8'))
        self.records = [r for _, rows, _ in discover.fixture_records(ROOT / 'tests/fixtures') for r in rows]

    def triage(self, decisions={}):
        return discover.triage([{**r} for r in self.records], catalog.load(), self.cfg['packs'], self.cfg, decisions)

    def test_queues(self):
        q = {k: {r['id'] for r in v} for k, v in self.triage().items()}
        self.assertLessEqual({'arxiv:2612.90001', 'arxiv:2612.90005', 'arxiv:2606.12419', 'arxiv:2612.90004'}, q['priority'])
        self.assertEqual(q['withdrawn'], {'arxiv:2612.90003', 'doi:10.9999/fixture.7'})
        self.assertEqual(q['unclear'], {'doi:10.9999/fixture.6'})
        self.assertEqual(q['enabling'], {'arxiv:2612.90006'})
        self.assertIn('arxiv:2612.90002', q['weak'])
        self.assertEqual(q['updates'], {PRE})

    def test_merge_and_near_duplicate(self):
        found = {r['id']: r for r in self.triage()['priority']}
        self.assertEqual(found['arxiv:2612.90005']['sources'], ['arXiv', 'Crossref'])
        self.assertIn('same short name: GeoDial', found['arxiv:2606.12419']['duplicate'])

    def test_decisions(self):
        past = {'arxiv:2612.90001': {'decision': 'declined', 'decided_on': '2026-12-25', 'candidate_updated': ''}}
        self.assertIn('arxiv:2612.90001', [r['id'] for r in self.triage(past)['decided']])
        past['arxiv:2612.90001']['decided_on'] = '2026-12-01'  # revised after the decision
        self.assertIn('arxiv:2612.90001', [r['id'] for r in self.triage(past)['priority']])

    def test_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            for name in 'ab':
                with contextlib.redirect_stdout(io.StringIO()):
                    discover.main(['--offline', '--fixtures', str(ROOT / 'tests/fixtures'), '--since', '2026-12-18', '--until', '2027-01-01', '--out', f'{d}/{name}'])
            a, b = ({p.name: p.read_bytes() for p in (pathlib.Path(d) / n).iterdir()} for n in 'ab')
            self.assertEqual(a, b)
            everything = b''.join(a.values()).decode()
            self.assertNotIn('SECRET-ABSTRACT', everything)
            self.assertNotIn('<img', a['digest.md'].decode())
            self.assertNotIn('](javascript', a['digest.md'].decode())
            self.assertEqual(len(catalog.read_table(pathlib.Path(d) / 'a/proposals.tsv', catalog.FIELDS)), 6)

    def client(self, answers):
        self.now, self.slept = 0, []

        def sleep(s):
            self.slept.append(s)
            self.now += s

        def opener(req, timeout):
            x = answers.pop(0)
            if isinstance(x, Exception):
                raise x
            return contextlib.closing(io.BytesIO(x))
        return discover.Client(3.1, None, opener, sleep, lambda: self.now)

    def test_rate_limit_and_spacing(self):
        busy = urllib.error.HTTPError('u', 429, '', {'Retry-After': '20'}, None)
        c = self.client([busy, b'ok', b'ok'])
        self.assertEqual(c.get('https://u'), b'ok')
        self.assertIn(20, self.slept)
        before = self.now
        c.get('https://v')
        self.assertGreaterEqual(self.now - before, 3.1)
        with self.assertRaisesRegex(discover.SourceError, '429 after 4'):
            self.client([urllib.error.HTTPError('u', 429, '', {}, None) for _ in range(4)]).get('https://u')
        with self.assertRaisesRegex(discover.SourceError, 'HTTP 400'):
            self.client([urllib.error.HTTPError('u', 400, '', {}, None)]).get('https://u')

    def test_partial_and_cut_short(self):
        page = (ROOT / 'tests/fixtures/arxiv-page.xml').read_bytes().replace(b'<opensearch:totalResults>8', b'<opensearch:totalResults>900')
        args = (date(2026, 12, 18), date(2027, 1, 1))
        rows, problems, good = discover.search('arxiv', self.cfg['packs'][:2], *args, self.client([page, page, b'not xml']), self.cfg)
        self.assertEqual((len(rows), good), (16, 2))
        self.assertIn('stopped after 200 of 900', problems[0])
        self.assertIn('unreadable', problems[1])
        self.assertIn('**Partial results.**', discover.digest(self.triage(), {'since': '', 'until': '', 'retrieved': 16, 'problems': problems}, 15))

    def test_every_source_fails(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / 'arxiv-bad.xml').write_text('<oops')
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'Every search failed'):
                discover.main(['--offline', '--fixtures', d, '--out', d + '/out'])


class Carried(unittest.TestCase):
    def test_counts_do_not_mix(self):
        c = catalog.load()
        carried = [i for i in c.items if not i['snapshot'] and not i['added_at']]
        self.assertEqual((sum(i['entity'] == 'work' for i in carried), sum(i['entity'] == 'resource' for i in carried)), (5, 8))
        self.assertIs(c.by_id['arxiv:2209.09513'], c.by_id['doi:10.52202/068431-0182'])  # ScienceQA was already in the survey


class Revision(unittest.TestCase):
    def setUp(self):
        self.c = catalog.load()

    def topics(self, start):
        return [catalog.topics_of(i) for i in self.c.works if i['title'].startswith(start)][0]

    def test_research_problem_decides_the_topic(self):
        self.assertEqual(self.topics('Automated Visual Attention')[0], 'classroom-interaction')
        self.assertNotIn('learner-attention', self.topics('Automated Visual Attention'))
        self.assertEqual(set(self.topics('Classroom Digital Twins')), {'classroom-interaction', 'learner-attention'})
        self.assertEqual(set(self.topics('Breaking out')), {'tutoring', 'learner-attention'})
        self.assertEqual([self.topics(t)[0] for t in ('ClassMind', 'I see you')], ['teacher-support'] * 2)
        self.assertEqual(self.c.primary('review'), [])

    def test_current_titles_leave_the_survey_map_alone(self):
        moved = {i['id']: i for i in self.c.works if i['snapshot'] and i['snapshot']['title'] != i['title']}
        self.assertEqual(set(moved), {'arxiv:2504.00843', 'arxiv:2310.16267', 'arxiv:2507.14306'})
        files = build.render(self.c, ROOT)
        survey = ''.join(t for n, t in files.items() if n.startswith('papers/'))
        browse = ''.join(t for n, t in files.items() if n.startswith(('topics/', 'years/')))
        for i in moved.values():
            new, old = (f'[{catalog.md(t)}](' for t in (i['title'], i['snapshot']['title']))
            self.assertTrue(new in browse and old not in browse and old in survey and new not in survey, i['id'])

    def test_browsing_uses_the_public_year(self):
        moved = [i for i in self.c.works if i['snapshot'] and i['snapshot']['year'] != i['year']]
        self.assertEqual(len(moved), 20)
        self.assertEqual({(i['snapshot']['year'], i['year'], i['venue']) for i in moved}, {
            ('2027', '2026', 'AIED'), ('2027', '2026', 'ICICT'), ('2027', '2025', 'arXiv preprint, accepted to LAK 2027'), ('2025', '2023', ''),
            ('2025', '2024', 'ICPR'), ('2025', '2024', 'ECCV'), ('2025', '2024', 'SAB'), ('2025', '2024', 'APWeb-WAIM Workshops'),
            ('2025', '2024', 'ML4H'), ('2026', '2025', 'ML4H'), ('2026', '2025', 'HAIC'), ('2026', '2025', 'CVML'), ('2026', '2025', 'ICMV'), ('2023', '2022', 'ACCV')})

    def test_scope_is_never_assumed(self):
        data = json.loads(re.search(r'id="data">(.*?)</script>', build.render(self.c, ROOT)['docs/index.html'], re.S)[1])
        shown = {i['u']: i.get('s', '') for i in data['items']}
        for i in self.c.works:
            self.assertEqual(shown[i['url']], i['scope'])

    def test_source_types_match_the_survey(self):
        def count(**where):
            rows = [i for i in self.c.works if i['snapshot'] and all(i['snapshot'][k] == v for k, v in where.items())]
            return [sum(i['scope'] == s for i in rows) for s in ('education', 'enabling', '')]
        self.assertEqual(count(), [128, 50, 130])
        # Counts printed in the survey, Sections 3.4 and Appendix B.
        self.assertEqual(count(context='Student work', function='Assessment'), [29, 0, 14])
        self.assertEqual(count(function='Content understanding'), [1, 14, 7])

    def test_counts_use_the_singular(self):
        for name, text in build.render(self.c, ROOT).items():
            self.assertNotRegex(text, r'\*\*1 (entries|papers|studies|resources)', name)

    def test_learning_analyses(self):
        both = [i for i in self.c.works if 'Visual function isolated' in i['evidence'].get('L', {}).get('test_types', ())]
        self.assertEqual(len(both), 2)
        self.assertEqual([i['id'] for i in both if i['evidence']['L']['assistance'] in ('stated', 'procedure')], [GAZE])
        # Table D2: 6 records by procedure and 8 unclear. A delayed test is a second record.
        count = {k: sum(('Immediate test' in e['test_types']) + ('Delayed test' in e['test_types']) for i in self.c.works for t, e in i['evidence'].items() if e['assistance'] == k) for k in self.c.tax['assistance']}
        self.assertEqual(count, {'stated': 0, 'procedure': 6, 'unclear': 8})

    def test_public_text(self):
        text = (ROOT / 'README.md').read_text('utf8')
        for word in ('related)', 'none yet', 'still need'):
            self.assertNotIn(word, text)
        self.assertIn('An entry may appear under several topics, and collection totals count each entry once.', text)

    def test_enabling_work_has_no_evidence_tag(self):
        rows = self.c.about('enabling')
        self.assertEqual({i['short_name'] for i in rows}, {'BLINK', 'CharXiv', 'Ego4D', 'LLaVA', 'SAM', 'We-Math', ''})
        self.assertFalse([i for i in rows if i['evidence']])


class Approve(Sandbox):
    def go(self, rows, *args):
        f = self.root / 'proposals.tsv'
        catalog.write_table(f, catalog.FIELDS, [{**dict.fromkeys(catalog.FIELDS, ''), **r} for r in rows])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            approve.main(['--proposals', str(f), *args], self.root)
        return out.getvalue()

    def test_dry_run_then_write(self):
        file = self.root / 'collection/resources.tsv'
        before = file.read_bytes()
        self.assertIn('+arxiv:2501.90001', self.go([NEW], '--id', NEW['id']))
        self.assertEqual(file.read_bytes(), before)
        self.go([NEW], '--id', NEW['id'], '--write')
        self.assertEqual(len(self.load().works), 309)

    def test_topic_choice_for_a_survey_paper(self):
        self.go([{'id': GAZE, 'primary_topic': 'learner-attention', 'secondary_topics': 'tutoring'}], '--all', '--write')
        i = self.load().by_id[GAZE]
        self.assertEqual((i['primary_topic'], i['routed_by'], sorted(i['evidence'])), ('learner-attention', 'editor', ['L', 'V']))

    def test_refusals(self):
        near = {**NEW, 'title': 'GeoDial: Something Else'}
        for row, why in (({**NEW, 'why': ''}, 'why is required'), ({**NEW, 'aliases': GAZE}, 'already listed'), ({**NEW, 'id': PRE}, 'already listed'), (near, '--distinct')):
            with self.assertRaisesRegex(SystemExit, why):
                self.go([row], '--id', row['id'], '--write')
        self.assertEqual(len(self.load().works), 308)
        self.go([near], '--id', near['id'], '--distinct', '--write')
        self.assertEqual(len(self.load().works), 309)


class Links(unittest.TestCase):
    def test_local(self):
        self.assertEqual(check_links.check_local(ROOT), [])

    def test_finds_missing(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / 'a.md').write_text('# One\n[x](#one) [y](#two) [z](gone.md) [p](b(1).md) [o](../out.md)')
            (pathlib.Path(d) / 'b(1).md').write_text('')
            self.assertEqual(len(check_links.check_local(pathlib.Path(d))), 3)

    def test_only_public_https(self):
        at = lambda ip: lambda h, p: [(0, 0, 0, '', (ip, p))]
        self.assertEqual(check_links.allowed('https://example.org/', at('93.184.216.34')), 'ok')
        for u, ip in (('http://example.org/', '93.184.216.34'), ('https://example.org:8443/', '93.184.216.34'), ('https://x/', '127.0.0.1'), ('https://x/', '169.254.169.254'), ('https://x/', '10.0.0.1')):
            self.assertEqual(check_links.allowed(u, at(ip)), 'blocked')

    def test_redirect_and_status(self):
        at = lambda h, p: [(0, 0, 0, '', ('127.0.0.1' if h == 'inside' else '93.184.216.34', p))]

        class Opener:
            def __init__(self, *codes):
                self.codes = list(codes)

            def open(self, req, timeout):
                code, where = self.codes.pop(0)
                raise urllib.error.HTTPError(req.full_url, code, '', {'Location': where}, None)
        ask = lambda *codes: check_links.request('https://example.org/', at, Opener(*codes))[0]
        self.assertEqual([ask((404, '')), ask((403, '')), ask((429, '')), ask((302, 'https://inside/'))], ['broken', 'uncertain', 'uncertain', 'blocked'])


class Public(unittest.TestCase):
    def test_nothing_private_is_tracked(self):
        run = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True)
        names = [n for n in run.stdout.splitlines() if (ROOT / n).is_file()] if run.returncode == 0 else self.skipTest('not a Git checkout')
        for n in names:
            self.assertNotRegex(n.lower(), r'\.(xlsx?|pdf|zip|docx|tex|env)$')
            text = (ROOT / n).read_text('utf8')
            if n != 'tests/test_collection.py':
                self.assertNotRegex(text, r'\bB\d-E\d{3}\b|\b[BN]\d{3}\b\s*\[', n)  # internal study and evaluation codes
                self.assertNotRegex(text, r'[\w.]+@(gmail|drexel|outlook)\.|gh[ps]_\w{20}|sk-\w{20}|-----BEGIN', n)

    def test_workflows(self):
        for f in (ROOT / '.github/workflows').glob('*.yml'):
            t = f.read_text('utf8')
            self.assertIn('permissions:\n  contents: read', t)
            self.assertNotIn('pull_request_target', t)
            self.assertNotIn('secrets.', t)
            self.assertIn('timeout-minutes', t)
            for u in re.findall(r'uses: (\S+)', t):
                self.assertRegex(u, r'^actions/[\w-]+@[0-9a-f]{40}$')


if __name__ == '__main__':
    unittest.main()
