#!/usr/bin/env python3
"""Keep the names of private persons out of data/factories.json, without the exports of a full build.

    python3 -I scripts/withhold-names.py [--check]

Names, operators and the points of registrations known only by a person's name follow scripts/build-data.py#published_names, which a full
build uses too. What follows from them is set again: the site of such a registration, the plants within 3 km of an estate that carry a
published point (industrialestate/data/around.json, estates.json, data/estate-context.json) and the counts. A second run changes nothing; --check writes nothing and fails when a file is not as the rule leaves it.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('build_data', ROOT / 'scripts' / 'build-data.py')
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
compact = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
FILES = {n: ROOT / n for n in ('data/factories.json', 'data/build-report.json', 'data/factory-sites.json', 'industrialestate/data/around.json',
                               'industrialestate/data/estates.json', 'data/estate-context.json')}


def around_record(entries, unstated_family, km):
    """What an estate says of the plants round it, as industrialestate/scripts/build-data.py counts it: entries are [slot, workers, family(, 1)]."""
    fam, unstated, moi = {}, [0, 0], [e for e in entries if len(e) > 3]
    for _, w, fi, *_ in entries:
        if fi is None:
            continue
        if fi == unstated_family:
            unstated[0] += w or 0
            unstated[1] += 1
            continue
        e = fam.setdefault(fi, [fi, 0, 0])
        e[1] += w or 0
        e[2] += 1
    workers = [e[1] for e in entries if e[1] is not None]
    rec = {'km': km, 'n': len(entries), 'withWorkers': len(workers), 'workers': sum(workers), 'families': sorted(fam.values(), key=lambda x: (-x[1], -x[2], x[0]))[:5]}
    if unstated[1]:
        rec['unstated'] = unstated
    if moi:
        rec.update(moi=len(moi), moiWorkers=sum(e[1] for e in moi))
    return rec


def main():
    before = {n: p.read_text(encoding='utf-8') for n, p in FILES.items()}
    data, report, sites, around, estates, context = (json.loads(before[n]) for n in FILES)
    ends = {n: t[len(t.rstrip('\n')):] for n, t in before.items()}
    style = {n: compact for n in FILES} | {'data/build-report.json': lambda o: json.dumps(o, ensure_ascii=False, indent=2)}
    for n, o in zip(FILES, (data, report, sites, around, estates, context)):
        if style[n](o) + ends[n] != before[n]:
            raise SystemExit(f'{n}: not as its builder writes it')
    cols, withheld = data['cols'], {}
    place = {fid: i for i, fid in enumerate(cols['key'])}
    for i, fid in enumerate(cols['key']):
        name, op, person = B.published_names(fid, cols['name'][i], cols['op'][i])
        person = person or cols['person'][i] == 1
        cols['name'][i], cols['op'][i], cols['person'][i] = name, op, int(person)
        if person:
            cols['lat'][i] = cols['lon'][i] = None
            withheld[fid] = ''
        else:
            withheld[fid] = name or op
    counts = {'points': sum(v is not None for v in cols['lat']), 'persons': sum(cols['person'])}
    data['meta']['counts'].update(counts)
    report['counts'].update(counts)
    gone = [fid for fid in sites['sites'] if fid in withheld and not withheld[fid]]
    for fid in gone:
        del sites['sites'][fid]
    # the plants near an estate: only rows with a published point, each under the name the page may show
    old, unstated = around['rows'], around['meta']['families'].index('ไม่ระบุกลุ่มอุตสาหกรรม')
    records = {e['id']: e for e in estates['estates']}
    for eid, entries in around['estates'].items():
        if records[eid]['around'] != around_record(entries, unstated, around['meta']['km']):
            raise SystemExit(f'{eid}: what it says of the plants round it is not what its list gives')
    stays = [r for r in old if not cols['person'][place[r[0]]]]
    slot = {r[0]: k for k, r in enumerate(stays)}
    around['rows'] = [[r[0], cols['name'][place[r[0]]], *r[2:]] for r in stays]
    for eid, entries in around['estates'].items():
        kept = [[slot[old[e[0]][0]], *e[1:]] for e in entries if old[e[0]][0] in slot]
        around['estates'][eid] = kept
        records[eid]['around'] = around_record(kept, unstated, around['meta']['km'])
        context['around'][eid] = [f for f in context['around'][eid] if f in slot]
    after = {'data/factories.json': compact(data) + ends['data/factories.json']}
    report['outputSha256'] = hashlib.sha256(after['data/factories.json'].encode('utf-8')).hexdigest()
    after.update({n: style[n](o) + ends[n] for n, o in (('data/build-report.json', report), ('data/factory-sites.json', sites), ('industrialestate/data/around.json', around),
                                                            ('industrialestate/data/estates.json', estates), ('data/estate-context.json', context))})
    changed = [n for n in FILES if after[n] != before[n]]
    if '--check' in sys.argv[1:]:
        raise SystemExit(f'not as the rule leaves it: {", ".join(changed)}' if changed else 0)
    for n in changed:
        FILES[n].write_text(after[n], encoding='utf-8')
    print(json.dumps({**counts, 'sitesRemoved': len(gone), 'files': changed}, ensure_ascii=False))


if __name__ == '__main__':
    main()
