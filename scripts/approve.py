"""Accept or decline reviewed candidates. Prints a diff and changes nothing unless you add --write.

python3 scripts/approve.py --proposals build/review/proposals.tsv --id arxiv:2501.00001
python3 scripts/approve.py --proposals build/review/proposals.tsv --id arxiv:2501.00001 --write
python3 scripts/approve.py --decline arxiv:2501.00002 --reason "No educational use" --write

Before accepting, fill in why, primary_topic and verified_source in the proposals file.
Evidence tags are never set here. Add them by hand to collection/evidence.tsv.
"""
import argparse, datetime, difflib, pathlib, shutil, sys, tempfile

from catalog import DECISION_FIELDS, FIELDS, ROOT, CatalogError, load, need, normalize_id, read_table, write_table




def plan(root, proposals, ids, decline, reason, distinct, today):
    cat = load(root)
    tables = {n: read_table(root / 'collection' / n, f) for n, f in (('resources.tsv', FIELDS), ('annotations.tsv', FIELDS), ('decisions.tsv', DECISION_FIELDS))}
    rows = {}
    for r in read_table(proposals, FIELDS) if proposals else []:
        need(r['id'] not in rows, f'{r["id"]} appears twice in the proposals')
        rows[r['id']] = r
    for i in ids:
        need(i in rows, f'{i} is not in the proposals')
        r = dict(rows[i])
        known = cat.by_id.get(i)
        if known and known['snapshot'] and not r['title']:
            need(not known.get('noted'), f'{i} already has a row in annotations.tsv. Edit that row.')
            tables['annotations.tsv'].append(r)
            continue
        need(not known, f'{i} is already listed as {known and known["title"]!r}')
        for a in filter(None, (x.strip() for x in r['aliases'].split(';'))):
            need(normalize_id(a) not in cat.by_id, f'{i}: alias {a} is already listed')
        similar = cat.similar(r['title'])
        need(distinct or not similar, f'{i} may duplicate {similar and similar[0][1]["title"]!r}. Compare them, then add --distinct.')
        r['added_at'] = r['added_at'] or today
        tables['resources.tsv'].append(r)
    for i in decline:
        need(normalize_id(i) == i and i not in cat.by_id, f'Cannot decline {i}')
        tables['decisions.tsv'] = [d for d in tables['decisions.tsv'] if d['id'] != i] + [{'id': i, 'decision': 'declined', 'decided_on': today, 'candidate_updated': '', 'reason': reason}]
    for n in tables:
        tables[n].sort(key=lambda r: r['id'])
    return tables


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--proposals', type=pathlib.Path)
    ap.add_argument('--id', action='append', default=[])
    ap.add_argument('--all', action='store_true', help='every row in a file you wrote or checked yourself')
    ap.add_argument('--decline', action='append', default=[])
    ap.add_argument('--reason', default='')
    ap.add_argument('--distinct', action='store_true', help='you compared a similar title and it is a different work')
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args(argv)
    if a.all and a.proposals:
        a.id = [r['id'] for r in read_table(a.proposals, FIELDS)]
    if not a.id and not a.decline:
        ap.error('name at least one --id or --decline')
    if a.decline and not a.reason:
        ap.error('--decline needs --reason')
    try:
        tables = plan(root, a.proposals, a.id, a.decline, a.reason, a.distinct, datetime.date.today().isoformat())
        with tempfile.TemporaryDirectory() as d:  # the full catalog has to load with the change before anything is written
            d = pathlib.Path(d)
            shutil.copytree(root / 'collection', d / 'collection')
            (d / 'papers').mkdir()
            shutil.copy(root / 'papers/index.tsv', d / 'papers')
            for n, rows in tables.items():
                write_table(d / 'collection' / n, DECISION_FIELDS if n == 'decisions.tsv' else FIELDS, rows)
            load(d)
            for n in tables:
                old, new = (root / 'collection' / n).read_text(encoding='utf8'), (d / 'collection' / n).read_text(encoding='utf8')
                sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f'a/collection/{n}', f'b/collection/{n}'))
                if a.write and new != old:
                    (root / 'collection' / n).write_bytes(new.encode())
    except CatalogError as e:
        sys.exit(f'Refused: {e}')
    print('\nWritten. Run python3 scripts/build.py next.' if a.write else '\nDry run. Add --write to apply.')


if __name__ == '__main__':
    main()
