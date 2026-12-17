#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Factory · registrations starting, closing and expanding over time (time-series plan TS-11, TS-65), in citymeter-trend/1.

Since 0.11.0 (TS-65) the factories that started operating and closed come from the Department of Industrial Works'
monthly lists (กรมโรงงานอุตสาหกรรม): “เริ่มประกอบกิจการ” and “จำหน่ายทะเบียน”, shown as “เลิก” (owner, 12 Dec 2026), as the
research team entered them in tab 37_FACTORY_FLOWS_MONTHLY of the factory research master: one row per month and kind for
the country, and one per district that has factories in the list, with the list file and its SHA-256. The build reads a
CSV snapshot of that tab (--tab37, with its read record beside it) and writes:

  data/trend/factory-flows.json              factories started and closed per month, the country and the 77 provinces:
                                             one measure with two parts, the net is started − closed (kind S3)
  data/trend/factory-flow-workers.json       the workers of those factories, the same two parts (kind S3)
  data/trend/factory-flows-year.json         the same per year, with the districts: a district reads years (every month of
  data/trend/factory-flow-workers-year.json  every district would be some 18 MB per file, and most of its months are 0)
  data/trend/factory-expansions.json         factories that expanded per month: still production's August 2023 – April
                                             2025 (the department's expansion lists could not be opened); kind S1, never
                                             added to the net — an expansion is an existing factory
  data/trend/factory-trend-receipts.json     the snapshot, every list file and its SHA-256, production's reads, the checks

A month whose list could not be opened, or whose file holds only its header row, is `no_data` everywhere; a month not yet
published is `not_yet`. A month's list names the factories of the whole country, so a province or a district without a
factory in it is a measured zero. A province is the sum of its districts; a district row the team could not count (no
registration number, or no workers figure) makes that district and its province `no_data` for that month. A year is the
sum of twelve measured months, else `no_data` (`not_yet` for the year still running).

  CITYMETER_API_BASE=<api base> python3 -I scripts/build-trend.py --fetch   # read production into .cache/factory-trend
  python3 -I scripts/build-trend.py [--tab37 <csv.gz>]                       # build (default .cache/factory-trend/tab37.csv.gz)
  python3 -I scripts/build-trend.py --check                                  # rebuild and compare byte for byte

Checks that stop the build: the snapshot matches its read record and has the 16 columns; every district code is in
data/area-index.json under the province its code names; in every measured month the districts add up to the country,
except the three documented months (March and May 2005, December 2006: four old closures whose district could not be
confirmed); against production, August 2023 – April 2025, closed equal in every month and started within one factory
(owner's rule OD-T14: within 1% or 5 factories), and the plan's acceptance (started: 2,430 factories, 85,449 workers).
Production's `active` count is not read (a register cohort that falls by the closures and never rises with the
factories that start). Industrial Estate (industrialestate/) reads factory-flows.json for the province an estate's
source names: it places nothing by point-in-polygon.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/trend'
RAW = ROOT / '.cache/factory-trend'
ICT = dt.timezone(dt.timedelta(hours=7))
SCHEMA = 'citymeter-trend/1'
STATUSES = ('start', 'cancel', 'expand')
SERIES = 'landometer-series-10-v8'
MONTHLY = {'rule': 'monthly-12v12', 'flatPct': 2, 'minMeasured': 22, 'consistency': [80, 60]}
YEARLY = {'rule': 'yearly-first-last', 'flatPct': 2, 'consistency': [80, 60]}
ACCEPT = {'start': (2430, 85449)}
TAB37_COLUMNS = ['period', 'period_raw', 'event_type', 'event_label_raw', 'area_level', 'province_code', 'district_code',
                 'factories', 'factories_status', 'workers', 'workers_status', 'file_rows', 'file_complete', 'source_file',
                 'sha256', 'note']
KINDS = {'start': 'start', 'registry_removal': 'cancel'}     # the tab's event_type → the part of the measure
SHORT = {('cancel', '2005-03'), ('cancel', '2005-05'), ('cancel', '2006-12')}   # districts short of the country (TS-63)
PARITY = ('2023-08', '2025-04')                                # the months production holds
TH_M = ['ม.ค.', 'ก.พ.', 'มี.ค.', 'เม.ย.', 'พ.ค.', 'มิ.ย.', 'ก.ค.', 'ส.ค.', 'ก.ย.', 'ต.ค.', 'พ.ย.', 'ธ.ค.']
PARTS = [{'id': 'start', 'th': 'เริ่มประกอบกิจการ', 'en': 'Started operating', 'sign': 1}, {'id': 'cancel', 'th': 'เลิก', 'en': 'Closed', 'sign': -1}]
CLOSED_TH = 'เลิก = นับจากรายชื่อ “จำหน่ายทะเบียนโรงงาน” ของกรมโรงงานอุตสาหกรรม'


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch(base, route, target):
    request = urllib.request.Request(base.rstrip('/') + '/' + route, headers={'User-Agent': 'CityMETER-Factory-trend-build', 'Accept-Encoding': 'identity'})
    with urllib.request.urlopen(request, timeout=300) as response:
        if response.status != 200:
            raise SystemExit(f'{route.split("?")[0]}: HTTP {response.status}')
        body = response.read()
    json.loads(body)
    target.write_bytes(body)
    path, _, query = route.partition('?')
    if '/lv1/' in path:
        path = path.rsplit('/', 1)[0] + '/{province uuid}'
    return {'endpoint': path, 'query': query or None, 'bytes': len(body), 'sha256': sha(body),
            'retrievedAt': dt.datetime.now(ICT).isoformat(timespec='seconds')}


def month(r):
    return f"{r['y']}-{r['m']:02d}"


def shift(p, k):
    i = int(p[:4]) * 12 + int(p[5:]) - 1 + k
    return f'{i // 12}-{i % 12 + 1:02d}'


def th(p):
    return f'{TH_M[int(p[5:]) - 1]} {int(p[:4]) + 543}' if len(p) == 7 else str(int(p) + 543)


def read_status(raw):
    meta = json.loads((raw / '_reads.json').read_text('utf-8'))
    body = (raw / 'lv0.json').read_bytes()
    if sha(body) != meta['lv0']['sha256']:
        raise SystemExit(f'{raw.name}/lv0.json differs from its receipt')
    lv1 = {}
    for code, rec in meta['lv1'].items():
        b = (raw / f'lv1-{code}.json').read_bytes()
        if sha(b) != rec['sha256']:
            raise SystemExit(f'{raw.name}/lv1-{code}.json differs from its receipt')
        lv1[code] = json.loads(b)['value']
    return meta, json.loads(body)['value'], lv1


def build_production(raw, crosswalk):
    """Production's factory answers, August 2023 – April 2025: the expansions file (unchanged since 0.10.0) and the
    started and closed months the department's lists are checked against."""
    P = json.loads((crosswalk / 'P.json').read_text('utf-8'))['map']
    D = json.loads((crosswalk / 'D.json').read_text('utf-8'))['map']
    metas, values = {}, {}   # values[status][area][month] = (factories, workers)
    problems = []
    for s in STATUSES:
        meta, lv0, lv1 = read_status(raw / s)
        metas[s] = meta
        v = values[s] = {}
        country = list(lv0['countryDatas'].values())
        v['TH'] = {month(r): (r['totalFactory'], r['totalWorker']) for r in country[0]['rows']}
        for uuid, body in lv0['provinceDatas'].items():
            code = P.get(uuid)
            if not code:
                raise SystemExit(f'{s}: province {uuid} is not in the crosswalk')
            v[code] = {month(r): (r['totalFactory'], r['totalWorker']) for r in body['rows']}
        for code, value in lv1.items():
            own = list(value['provinceDatas'].values())
            if own and {month(r): (r['totalFactory'], r['totalWorker']) for r in own[0]['rows']} != v.get(code, {}):
                problems.append(f'{s} {code}: province rows of the province answer differ from the national answer')
            for uuid, body in value['districtDatas'].items():
                at = D.get(uuid)
                if not at or not at.startswith(code + '/D/'):
                    raise SystemExit(f'{s}: district {uuid} of {code} is not in the crosswalk')
                v[at] = {month(r): (r['totalFactory'], r['totalWorker']) for r in body['rows']}
    months = sorted(values['start']['TH'])
    if months != [shift(months[0], k) for k in range(len(months))]:
        problems.append('the country months of the started factories are not consecutive')
    for s in STATUSES:
        if sorted(values[s]['TH']) != months:
            problems.append(f'{s}: country months differ from the started factories')
    provinces = sorted(set(P.values()))
    districts = sorted({a for s in STATUSES for a in values[s] if '/D/' in a})
    # A province month whose districts hold more than the province (production's district answer counts factories the
    # province does not — Nakhon Si Thammarat and Bangkok in a few months) keeps its province figure and withholds its
    # districts (`suppressed`); fewer is a factory without a district.
    unplaced, overcount = {}, {}
    for s in STATUSES:
        v = values[s]
        for m in months:
            for k in (0, 1):
                if sum(v[c][m][k] for c in provinces if m in v.get(c, {})) != v['TH'][m][k]:
                    problems.append(f'{s} {m}: provinces ≠ country')
                for c in provinces:
                    ds = [d for d in districts if d.startswith(c + '/D/') and m in v.get(d, {})]
                    pv = v.get(c, {}).get(m, (0, 0))[k]
                    dv = sum(v[d][m][k] for d in ds)
                    if dv > pv:
                        overcount[(s, c, m)] = max(overcount.get((s, c, m), 0), dv - pv)
                    elif dv < pv and k == 0:
                        unplaced[f'{s} {c} {m}'] = pv - dv
    for s, (fac, wrk) in ACCEPT.items():
        got = (sum(values[s]['TH'][m][0] for m in months), sum(values[s]['TH'][m][1] for m in months))
        if got != (fac, wrk):
            problems.append(f'acceptance {s}: {got} ≠ {(fac, wrk)}')
    read = max(dt.datetime.fromisoformat(metas[s]['lv0']['retrievedAt']) for s in STATUSES)
    end = shift(f'{read.year}-{read.month:02d}', -1)
    later = []
    p = shift(months[-1], 1)
    while p <= end:
        later.append(p)
        p = shift(p, 1)
    areas = ['TH'] + provinces + districts
    parents = {**{c: 'TH' for c in provinces}, **{d: d.split('/')[0] for d in districts}}

    def pts(s, a, k):
        out = []
        for m in months:
            row = values[s].get(a, {}).get(m)
            if '/D/' in a and (s, a.split('/')[0], m) in overcount:
                out.append([m, None, 'suppressed'])
            else:
                out.append([m, None, 'no_data'] if row is None else [m, row[k], 'measured_zero' if row[k] == 0 else 'measured'])
        if '/D/' not in a:
            out += [[m, None, 'not_yet'] for m in later]
        return out
    source = {'name': 'CityMETER production · factory (ทะเบียนโรงงาน กรมโรงงานอุตสาหกรรม)', 'endpoint': 'factory/expand/info/lv1/{province uuid}?currentDetailType=D',
              'retrievedAt': metas['expand']['lv0']['retrievedAt'], 'sha256': metas['expand']['lv0']['sha256'], 'reads': []}   # as written since 0.10.0
    time_ = {'mode': 'MONTH', 'grain': 'month', 'start': months[0], 'end': later[-1] if later else months[-1], 'preliminaryFrom': None, 'calendar': 'gregorian'}
    boundary = {'level': 'D', 'version': 'CityMETER production base · 77 จังหวัด · 928 อำเภอ', 'crosswalk': 'hub docs/time-series/crosswalk-summary.json (TS-04)'}
    notes = [f'ข้อมูลล่าสุด {th(months[-1])} · เดือนหลังจากนั้นถึง {th(end)} ยังไม่ถึงรอบข้อมูลของแหล่ง (not_yet)',
             'เดือนหรือพื้นที่ที่ไม่มีแถวในคำตอบเป็น no_data ไม่ใช่ศูนย์ จนกว่าแหล่งยืนยันว่าเป็นศูนย์',
             'โรงงานบางแห่งไม่ระบุอำเภอ ผลรวมอำเภอจึงอาจน้อยกว่าจังหวัด',
             f'เดือนที่คำตอบรายอำเภอของ production นับเกินยอดจังหวัด ({len({(c, m) for _, c, m in overcount})} จังหวัด-เดือน เช่น นครศรีธรรมราช) ปิดค่าอำเภอของจังหวัดนั้นในเดือนนั้น (suppressed) ยอดจังหวัดยังแสดง',
             'นับเหตุการณ์ในทะเบียนของกรมโรงงานอุตสาหกรรม ไม่ใช่การเติบโตหรือหดตัวของเศรษฐกิจพื้นที่',
             'คำตอบดิบทุกจังหวัด ขนาด และ SHA-256 อยู่ใน data/trend/factory-trend-receipts.json']
    expansions = dump({
        'schema': SCHEMA,
        'measure': {'id': 'factory-expansions', 'th': 'โรงงานขยายกิจการ', 'en': 'Factories expanded', 'unit': 'แห่ง', 'unitEn': 'factories', 'denominator': None, 'kind': 'S1', 'additive': True},
        'source': source, 'time': time_, 'boundary': boundary,
        'segments': [{'id': 'diw', 'from': months[0], 'to': time_['end'], 'definition': 'ทะเบียนโรงงานที่ขยายกิจการต่อเดือน ตามที่ตั้งโรงงาน (โรงงานเดิม ไม่นับเป็นโรงงานใหม่)'}],
        'areas': {a: pts('expand', a, 0) for a in areas if '/D/' not in a or a in values['expand']},
        'parents': {a: p for a, p in parents.items() if '/D/' not in a or a in values['expand']},
        'display': {'chart': 'bars', 'transform': 'none', 'scale': SERIES, 'question': 'แต่ละเดือนมีโรงงานขยายกิจการในพื้นที่นี้กี่แห่ง', 'questionEn': 'How many factories expanded here each month', 'table': True},
        'direction': MONTHLY, 'notes': notes})
    reads = {s: {'lv0': metas[s]['lv0'], 'lv1': [{'province': c, **metas[s]['lv1'][c]} for c in sorted(metas[s]['lv1'])]} for s in STATUSES}
    production = {'reads': reads, 'months': {'measured': [months[0], months[-1], len(months)], 'notYet': [later[0], later[-1], len(later)] if later else None},
                  'expansions': {'areas': {'country': 1, 'provinces': len(provinces), 'districts': len([d for d in districts if d in values['expand']])},
                                 'districtsWithheld': [{'province': c, 'month': m, 'over': n} for (s, c, m), n in sorted(overcount.items()) if s == 'expand']}}
    return values, months, expansions, production, problems


def read_tab37(path):
    """The snapshot (gzip, as kept beside the build; a plain CSV also reads) and its read record `tab37-read.json`."""
    body = path.read_bytes()
    if path.suffix == '.gz':
        body = gzip.decompress(body)
    record = json.loads((path.parent / 'tab37-read.json').read_text('utf-8'))
    if sha(body) != record['sha256'] or len(body) != record['bytes']:
        raise SystemExit(f'{path.name} differs from its read record')
    rows = list(csv.reader(io.StringIO(body.decode('utf-8'))))
    if rows[0] != TAB37_COLUMNS:
        raise SystemExit(f'{path.name}: the columns are not the 16 the build reads')
    return body, record, [dict(zip(rows[0], r)) for r in rows[1:]]


def num(v):
    return int(v) if v != '' else None


def build_lists(rows, index):
    """The department's lists by part, month and area: {part: {area: {month: (state, factories, workers state, workers)}}}."""
    by_code = {p['code']: p['id'] for p in index['provinces']}
    district_of = dict(zip(index['areas']['id'], index['areas']['province']))
    provinces = [p['id'] for p in index['provinces']]
    districts = {p: [] for p in provinces}
    for d, p in zip(index['areas']['id'], index['areas']['province']):
        districts[p].append(f'{p}/D/{d}')
    country, rowsof, lists, problems = {}, {}, {}, []
    for r in rows:
        part = KINDS.get(r['event_type'])
        if part is None:
            raise SystemExit(f'unknown event_type {r["event_type"]!r}')
        if r['area_level'] == 'country':
            if (part, r['period']) in country:
                raise SystemExit(f'two country rows for {part} {r["period"]}')
            country[(part, r['period'])] = r
            lists.setdefault(part, []).append(r)
        elif r['area_level'] == 'district':
            prov = by_code.get(r['province_code'])
            if not prov or district_of.get(r['district_code']) != prov:
                raise SystemExit(f'district {r["district_code"]} is not in data/area-index.json under province {r["province_code"]}')
            key = (part, f'{prov}/D/{r["district_code"]}', r['period'])
            if key in rowsof:
                raise SystemExit(f'two rows for {key}')
            rowsof[key] = r
        else:
            raise SystemExit(f'unknown area_level {r["area_level"]!r}')
    periods = sorted({m for _, m in country})
    months = [periods[0]]
    while months[-1] < periods[-1]:
        months.append(shift(months[-1], 1))
    for part in ('start', 'cancel'):
        if sorted(m for p, m in country if p == part) != months:
            raise SystemExit(f'{part}: the country rows are not one per month')
    measured = lambda st: st in ('measured', 'measured_zero')
    first = min(m for (p, m), r in country.items() if measured(r['factories_status']))
    months = [m for m in months if m >= first]
    out = {}   # out[k][part][area][month] = (state, value) for k in factories, workers
    for k in ('factories', 'workers'):
        out[k] = {part: {} for part in ('start', 'cancel')}
        for part in ('start', 'cancel'):
            o = out[k][part]
            for m in months:
                c = country[(part, m)]
                listed = measured(c['factories_status'])
                cst = c[f'{k}_status'] if listed else c['factories_status']
                cv = num(c[k]) if measured(cst) else None
                o.setdefault('TH', {})[m] = (('measured_zero' if cv == 0 else 'measured') if measured(cst) else cst, cv)
                for p in provinces:
                    total, gap = 0, False
                    for d in districts[p]:
                        if not listed:
                            o.setdefault(d, {})[m] = (cst, None)
                            continue
                        r = rowsof.get((part, d, m))
                        if r is None:
                            o.setdefault(d, {})[m] = ('measured_zero', 0)
                        elif measured(r[f'{k}_status']):
                            v = num(r[k])
                            o.setdefault(d, {})[m] = ('measured_zero' if v == 0 else 'measured', v)
                            total += v
                        else:
                            o.setdefault(d, {})[m] = (r[f'{k}_status'], None)
                            gap = True
                    if not listed:
                        o.setdefault(p, {})[m] = (cst, None)
                    elif gap:
                        o.setdefault(p, {})[m] = ('no_data', None)
                    else:
                        o.setdefault(p, {})[m] = ('measured_zero' if total == 0 else 'measured', total)
                # the districts against the country: equal, or the three documented months short
                if listed and measured(cst) and all(measured(o[p][m][0]) for p in provinces):
                    s = sum(o[p][m][1] for p in provinces)
                    if s != cv and not ((part, m) in SHORT and 0 < cv - s <= 2 and k == 'factories') and not ((part, m) in SHORT and cv > s and k == 'workers'):
                        problems.append(f'{k} {part} {m}: districts {s} ≠ country {cv}')
                if (part, m) in SHORT and k == 'factories' and o['TH'][m][1] == sum(o[p][m][1] for p in provinces):
                    problems.append(f'{part} {m}: listed as short but the districts add up — update SHORT')
    return out, months, provinces, districts, lists, problems


def yearly(series, years):
    """Twelve measured months make a year; a running year is not_yet; any other gap is no_data."""
    out = []
    for y in years:
        cells = [series.get(f'{y}-{m:02d}', ('no_data', None)) for m in range(1, 13)]
        states = [c[0] for c in cells]
        if all(s in ('measured', 'measured_zero') for s in states):
            v = sum(c[1] for c in cells)
            out.append((str(y), v, 'measured_zero' if v == 0 else 'measured'))
        elif 'not_yet' in states:
            out.append((str(y), None, 'not_yet'))
        else:
            out.append((str(y), None, 'no_data'))
    return out


def build(raw, crosswalk, tab37):
    index = json.loads((ROOT / 'data/area-index.json').read_text('utf-8'))
    values, prod_months, expansions, production, problems = build_production(raw, crosswalk)
    body, record, rows = read_tab37(tab37)
    data, months, provinces, districts, lists, more = build_lists(rows, index)
    problems += more
    measured = lambda st: st in ('measured', 'measured_zero')
    # production, August 2023 – April 2025: closed equal every month, started within one factory (OD-T14), same totals
    parity = {}
    for part, s in (('start', 'start'), ('cancel', 'cancel')):
        diffs = []
        for m in prod_months:
            mine = data['factories'][part]['TH'][m][1]
            theirs = values[s]['TH'][m][0]
            if mine is None:
                problems.append(f'parity {part} {m}: no list for a month production holds')
                continue
            if mine != theirs:
                diffs.append({'month': m, 'lists': mine, 'production': theirs})
        allowed = 0 if part == 'cancel' else 1
        if any(abs(d['lists'] - d['production']) > allowed for d in diffs):
            problems.append(f'parity {part}: {diffs}')
        tot = (sum(data['factories'][part]['TH'][m][1] for m in prod_months), sum(data['workers'][part]['TH'][m][1] or 0 for m in prod_months))
        ptot = (sum(values[s]['TH'][m][0] for m in prod_months), sum(values[s]['TH'][m][1] for m in prod_months))
        parity[part] = {'months': len(prod_months), 'equal': len(prod_months) - len(diffs), 'differ': diffs, 'totals': {'lists': tot, 'production': ptot}}
    for s, (fac, wrk) in ACCEPT.items():
        got = parity[s]['totals']['lists']
        if tuple(got) != (fac, wrk):
            problems.append(f'acceptance {s} from the lists: {got} ≠ {(fac, wrk)}')
    last = max(m for m in months if measured(data['factories']['start']['TH'][m][0]) and measured(data['factories']['cancel']['TH'][m][0]))
    pending = [m for m in months if m > last and data['factories']['start']['TH'][m][0] == 'not_yet']
    rowof = {part: {r['period']: r for r in lists[part]} for part in ('start', 'cancel')}
    header_only = {part: [m for m in months if rowof[part][m]['factories_status'] == 'no_data' and rowof[part][m]['file_rows'] == '0'] for part in ('start', 'cancel')}
    unopened = {part: [m for m in months if rowof[part][m]['factories_status'] == 'no_data' and not rowof[part][m]['source_file']] for part in ('start', 'cancel')}
    # One kind of list may run past the latest month both hold (17 Dec 2026: the started lists to June 2026, the
    # closed lists to March 2026, as the department's site holds them); never both, and never with a hole in the lead
    lead = {part: max(m for m in months if measured(data['factories'][part]['TH'][m][0])) for part in ('start', 'cancel')}
    if lead['start'] > last and lead['cancel'] > last:
        problems.append('both kinds run past the latest month they share')
    if any(not measured(data['factories'][part]['TH'][m][0]) for part in ('start', 'cancel') for m in months if last < m <= lead[part]):
        problems.append('a hole between the latest shared month and the latest list of one kind')
    tail_empty = {part: [m for m in header_only[part] if m > lead[part]] for part in ('start', 'cancel')}
    tail_unopened = {part: [m for m in unopened[part] if m > lead[part]] for part in ('start', 'cancel')}
    same_tail = tail_empty['start'] == tail_empty['cancel'] and tail_unopened['start'] == tail_unopened['cancel']
    after_empty = tail_empty['start'] if same_tail else []
    after_unopened = tail_unopened['start'] if same_tail else []
    KIND_TH = {'start': 'เริ่ม', 'cancel': 'เลิก'}
    gaps = {part: [m for m in months if m <= last and data['factories'][part]['TH'][m][0] == 'no_data'] for part in ('start', 'cancel')}
    firsts = {part: min(m for m in months if measured(data['factories'][part]['TH'][m][0])) for part in ('start', 'cancel')}
    wgaps = {part: [m for m in months if measured(data['factories'][part]['TH'][m][0]) and data['workers'][part]['TH'][m][0] == 'no_data'] for part in ('start', 'cancel')}
    short = sorted(m for _, m in SHORT)
    short_n = sum(data['factories']['cancel']['TH'][m][1] - sum(data['factories']['cancel'][p][m][1] for p in provinces) for m in short)
    holes = sorted({(part, a.split('/')[0], m) for part in ('start', 'cancel') for a, ser in data['factories'][part].items() if '/D/' in a
                    for m, (st, _) in ser.items() if st == 'no_data' and measured(data['factories'][part]['TH'][m][0])})
    name = {p['id']: p['name'] for p in index['provinces']}
    # the file read is the snapshot of the research tab (its time is when it was saved); when the team read the
    # department's list files is in the receipts (`lists.listsRead`)
    source = {'name': 'กรมโรงงานอุตสาหกรรม · รายชื่อโรงงานเริ่มประกอบกิจการและจำหน่ายทะเบียนรายเดือน (แท็บ 37_FACTORY_FLOWS_MONTHLY ของทีมวิจัย)',
              'url': 'https://www.diw.go.th/webdiw/start-factory/', 'file': 'research tab 37_FACTORY_FLOWS_MONTHLY · CSV snapshot · 16 columns',
              'retrievedAt': record['savedAt'], 'sha256': record['sha256']}
    boundary = {'level': 'province', 'version': 'CityMETER production base · 77 จังหวัด · 928 อำเภอ', 'crosswalk': 'รหัสจังหวัดและอำเภอของกรมการปกครองตาม data/area-index.json (ไม่จับคู่ด้วยชื่อ)'}
    segment = lambda a, b: [{'id': 'diw-lists', 'from': a, 'to': b,
                             'definition': 'โรงงานที่เริ่มประกอบกิจการ และโรงงานที่จำหน่ายทะเบียน (แสดงว่า เลิก) นับเลขทะเบียนในรายชื่อรายเดือนของกรมโรงงานอุตสาหกรรม ตามที่ตั้งโรงงาน',
                             'definitionEn': 'Factories that started operating and factories whose registration was cancelled (shown as closed), counted by registration number in the monthly lists of the Department of Industrial Works, where each factory is'}]
    ths = lambda ms: ' · '.join(th(m) for m in ms)

    def span(ms):
        if not ms:
            return ''
        if len(ms) == 1:
            return th(ms[0])
        a, b = ms[0], ms[-1]
        return f'{TH_M[int(a[5:]) - 1]} – {th(b)}' if a[:4] == b[:4] else f'{th(a)} – {th(b)}'
    common = [f'รายชื่อเริ่มประกอบกิจการเริ่มที่ {th(firsts["start"])} · รายชื่อจำหน่ายทะเบียนเริ่มที่ {th(firsts["cancel"])} · เดือนที่เปิดไฟล์รายชื่อไม่ได้หรือไฟล์มีแต่หัวตารางเป็น no_data ไม่ใช่ศูนย์ (ก่อน {th(last)}: เริ่ม {len(gaps["start"])} เดือน · เลิก {len(gaps["cancel"])} เดือน)',
              'รายชื่อของแต่ละเดือนครอบคลุมทั้งประเทศ จังหวัดหรืออำเภอที่ไม่มีโรงงานในรายชื่อจึงเป็นศูนย์ (measured_zero)',
              CLOSED_TH,
              f'ช่วง {th(PARITY[0])} – {th(PARITY[1])} ตรงกับทะเบียนโรงงานใน CityMETER production: เลิกตรง {parity["cancel"]["equal"]} จาก {parity["cancel"]["months"]} เดือน · เริ่มตรง {parity["start"]["equal"]} จาก {parity["start"]["months"]} เดือน อีก {len(parity["start"]["differ"])} เดือนต่าง 1 แห่ง ยอดรวมเท่ากัน',
              'นับเหตุการณ์ในทะเบียนของกรมโรงงานอุตสาหกรรม ไม่ใช่การเติบโตหรือหดตัวของเศรษฐกิจพื้นที่',
              'ไฟล์รายชื่อของแต่ละเดือนและ SHA-256 อยู่ใน data/trend/factory-trend-receipts.json']
    lead_notes = [f'รายชื่อ{KIND_TH[part]}มีถึง {th(lead[part])}' for part in ('start', 'cancel') if lead[part] > last]
    tail_notes = ([] if same_tail else
                  [x for part in ('start', 'cancel') for x in (tail_empty[part] and f'{span(tail_empty[part])} ไฟล์รายชื่อ{KIND_TH[part]}มีแต่หัวตาราง (no_data)',
                                                               tail_unopened[part] and f'{span(tail_unopened[part])} ยังไม่มีรายชื่อ{KIND_TH[part]}ที่เปิดได้ (no_data)')])
    head = ' · '.join(x for x in [f'ข้อมูลล่าสุด {th(last)}', *lead_notes, after_empty and f'{span(after_empty)} ไฟล์รายชื่อมีแต่หัวตาราง (no_data)',
                                   after_unopened and f'{span(after_unopened)} มีลิงก์ในคลังแต่เปิดไฟล์รายชื่อไม่ได้ (no_data)', *tail_notes,
                                   pending and f'{ths(pending)} ยังไม่เผยแพร่ (not_yet)'] if x)
    fac_notes = [head, *common[:3], f'{ths(short)} รายการเลิก {short_n} รายการระบุอำเภอไม่ได้ ผลรวมจังหวัดจึงน้อยกว่าประเทศ 1–2 แห่ง',
                 *[f'{th(m)} แถวหนึ่งของรายชื่อ{"เลิก" if part == "cancel" else "เริ่ม"}ใน{name[p]}ไม่มีเลขทะเบียน จังหวัดนั้นและอำเภอของแถวนั้นในเดือนนั้นจึงเป็น no_data' for part, p, m in holes],
                 *common[3:]]
    wrk_notes = [head, *common[:3], 'คนงานรวมจากทุกแถวในรายชื่อตามจำนวนที่ไฟล์ระบุ',
                 f'เดือนที่บางแถวไม่มีจำนวนคนงาน พื้นที่ของแถวนั้นและประเทศเป็น no_data (เริ่ม {len(wgaps["start"])} เดือน · เลิก {len(wgaps["cancel"])} เดือน)',
                 f'{ths(short)} รายการเลิกที่ระบุอำเภอไม่ได้ทำให้คนงานรวมของจังหวัดน้อยกว่าประเทศ', *common[3:]]
    year_notes = ['ปีหนึ่งรวมจาก 12 เดือนที่มีรายชื่อครบเท่านั้น ปีที่ขาดเดือนใดเป็น no_data · ปีที่ยังไม่จบเป็น not_yet',
                  'อำเภออ่านเป็นรายปี: รายเดือนของทุกอำเภอทำให้ไฟล์ใหญ่ราว 18 MB และเดือนส่วนใหญ่เป็นศูนย์ · จังหวัดและประเทศมีรายเดือนใน factory-flows.json และ factory-flow-workers.json',
                  f'ปี {th(short[0][:4])} และ {th(short[-1][:4])} รายการเลิก {short_n} รายการระบุอำเภอไม่ได้ ผลรวมจังหวัดของปีนั้นจึงน้อยกว่าประเทศ',
                  *common[1:3], *common[4:]]
    years = list(range(int(months[0][:4]) + 1, int(months[-1][:4]) + 1))

    def monthly_doc(k, mid, mth, men, unit, unitEn, question, questionEn, notes):
        areas = ['TH'] + provinces
        return dump({
            'schema': SCHEMA,
            'measure': {'id': mid, 'th': mth, 'en': men, 'unit': unit, 'unitEn': unitEn, 'denominator': None, 'kind': 'S3', 'additive': True, 'parts': PARTS},
            'source': source, 'time': {'mode': 'MONTH', 'grain': 'month', 'start': months[0], 'end': months[-1], 'preliminaryFrom': None, 'calendar': 'gregorian'},
            'boundary': boundary, 'segments': segment(months[0], months[-1]),
            'areas': {a: [[m, *reversed(data[k][part][a][m]), part] for part in ('start', 'cancel') for m in months] for a in areas},
            'parents': {p: 'TH' for p in provinces},
            'display': {'chart': 'inout', 'transform': 'none', 'scale': SERIES, 'question': question, 'questionEn': questionEn, 'table': True},
            'direction': MONTHLY, 'notes': notes})

    def yearly_doc(k, mid, mth, men, unit, unitEn, question, questionEn):
        areas = ['TH'] + provinces + [d for p in provinces for d in districts[p]]
        return dump({
            'schema': SCHEMA,
            'measure': {'id': mid, 'th': mth, 'en': men, 'unit': unit, 'unitEn': unitEn, 'denominator': None, 'kind': 'S3', 'additive': True, 'parts': PARTS},
            'source': source, 'time': {'mode': 'YEAR', 'grain': 'year', 'start': str(years[0]), 'end': str(years[-1]), 'preliminaryFrom': None, 'calendar': 'gregorian'},
            'boundary': {**boundary, 'level': 'D'}, 'segments': segment(str(years[0]), str(years[-1])),
            'areas': {a: [[y, v, st, part] for part in ('start', 'cancel') for y, v, st in yearly(data[k][part][a], years)] for a in areas},
            'parents': {**{p: 'TH' for p in provinces}, **{d: p for p in provinces for d in districts[p]}},
            'display': {'chart': 'inout', 'transform': 'none', 'scale': SERIES, 'question': question, 'questionEn': questionEn, 'table': True},
            'direction': YEARLY, 'notes': year_notes})

    files = {
        'factory-flows.json': monthly_doc('factories', 'factory-flows', 'โรงงานเริ่มประกอบกิจการและเลิก', 'Factories started and closed', 'แห่ง', 'factories',
                                          'แต่ละเดือนมีโรงงานเริ่มประกอบกิจการและเลิกในพื้นที่นี้กี่แห่ง', 'How many factories started and closed here each month', fac_notes),
        'factory-flow-workers.json': monthly_doc('workers', 'factory-flow-workers', 'คนงานของโรงงานที่เริ่มและเลิก', 'Workers of the factories started and closed', 'คน', 'workers',
                                                 'โรงงานที่เริ่มและเลิกในแต่ละเดือนมีคนงานรวมกี่คน', 'How many workers the factories that started and closed each month had', wrk_notes),
        'factory-flows-year.json': yearly_doc('factories', 'factory-flows-year', 'โรงงานเริ่มประกอบกิจการและเลิกรายปี', 'Factories started and closed by year', 'แห่ง', 'factories',
                                              'แต่ละปีมีโรงงานเริ่มประกอบกิจการและเลิกในพื้นที่นี้กี่แห่ง', 'How many factories started and closed here each year'),
        'factory-flow-workers-year.json': yearly_doc('workers', 'factory-flow-workers-year', 'คนงานของโรงงานที่เริ่มและเลิกรายปี', 'Workers of the factories started and closed by year', 'คน', 'workers',
                                                     'โรงงานที่เริ่มและเลิกในแต่ละปีมีคนงานรวมกี่คน', 'How many workers the factories that started and closed each year had'),
        'factory-expansions.json': expansions,
    }
    receipts = {'schema': 'citymeter-factory-trend-receipts/2', 'tasks': ['TS-11', 'TS-65'], 'routeHostless': True,
                'lists': {'tab': record['tab'], 'workbook': record['workbook'], 'query': record['query'], 'snapshotSavedAt': record['savedAt'],
                          'listsRead': [record['listsReadFrom'], record['listsReadTo']], 'bytes': record['bytes'], 'sha256': record['sha256'], 'rows': len(rows),
                          'months': [months[0], months[-1], len(months)], 'latest': last, 'latestByKind': lead, 'notYet': pending, 'noData': gaps,
                          'fileHeaderOnly': header_only, 'fileNotOpened': unopened,
                          'files': {part: [{'month': r['period'], 'state': r['factories_status'], 'file': r['source_file'] or None, 'sha256': r['sha256'] or None,
                                            'fileRows': num(r['file_rows']), 'complete': r['file_complete'] == 'TRUE'} for r in sorted(lists[part], key=lambda r: r['period']) if r['period'] >= months[0]]
                                    for part in ('start', 'cancel')}},
                'production': production,
                'checks': {'parity': parity, 'districtsShortOfCountry': [{'part': p, 'month': m, 'short': data['factories'][p]['TH'][m][1] - sum(data['factories'][p][q][m][1] for q in provinces)} for p, m in sorted(SHORT)],
                           'districtRowsNotCounted': [{'part': p, 'province': q, 'month': m} for p, q, m in holes],
                           'workersMissing': wgaps,
                           'acceptance': {'start': {'factories': ACCEPT['start'][0], 'workers': ACCEPT['start'][1], 'from': PARITY[0], 'to': PARITY[1]}}},
                'areas': {'country': 1, 'provinces': len(provinces), 'districts': sum(len(v) for v in districts.values())}}
    files['factory-trend-receipts.json'] = json.dumps(receipts, ensure_ascii=False, indent=1) + '\n'
    return files, problems, sum(len(v) for v in districts.values())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--fetch', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--raw', type=Path, default=RAW)
    ap.add_argument('--tab37', type=Path, default=RAW / 'tab37.csv.gz')
    ap.add_argument('--crosswalk', type=Path, default=ROOT.parent / 'CityMETER/.cache/crosswalk')
    a = ap.parse_args()
    if a.fetch:
        base = os.environ.get('CITYMETER_API_BASE')
        if not base:
            raise SystemExit('set CITYMETER_API_BASE to the production API base')
        provinces = json.loads((a.crosswalk / 'P.json').read_text('utf-8'))['map']
        for s in STATUSES:
            out = a.raw / s
            out.mkdir(parents=True, exist_ok=True)
            meta = {'lv0': fetch(base, f'factory/{s}/info/lv0', out / 'lv0.json'), 'lv1': {}}
            for uuid, code in sorted(provinces.items(), key=lambda kv: kv[1]):
                meta['lv1'][code] = fetch(base, f'factory/{s}/info/lv1/{uuid}?currentDetailType=D', out / f'lv1-{code}.json')
                time.sleep(0.4)
            (out / '_reads.json').write_text(json.dumps(meta, indent=1) + '\n', 'utf-8')
            print(s, 'read', flush=True)
    files, problems, districts = build(a.raw, a.crosswalk, a.tab37)
    for p in problems[:40]:
        print('PROBLEM', p)
    if problems:
        raise SystemExit(f'{len(problems)} problems; nothing written')
    if a.check:
        bad = [n for n, text in files.items() if not (OUT / n).exists() or (OUT / n).read_text('utf-8') != text]
        if bad:
            raise SystemExit(f'differs from the committed files: {bad}')
        print(f'OK: {len(files)} files rebuilt byte for byte · {districts} districts · sums, parity and acceptance hold')
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for n, text in files.items():
        (OUT / n).write_text(text, 'utf-8')
        print(n, len(text.encode('utf-8')))


if __name__ == '__main__':
    main()
