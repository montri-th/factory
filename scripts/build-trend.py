#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Factory · registrations starting, closing and expanding by month (time-series plan TS-11), in citymeter-trend/1.

Reads production's factory answers (GET only) for the country, the 77 provinces and their districts, and writes:

  data/trend/factory-flows.json         factories that started operating (เริ่มประกอบกิจการ) and closed (เลิก) per month:
                                        one measure with two parts, the net is started − closed (kind S3)
  data/trend/factory-flow-workers.json  the workers of those factories, the same two parts (kind S3)
  data/trend/factory-expansions.json    factories that expanded per month (kind S1, never added to the net: an expansion
                                        is an existing factory, not a new one)
  data/trend/factory-trend-receipts.json  route (without host), bytes, SHA-256 and time of every answer read

August 2023 to April 2025 is what production holds (21 months); the months after it up to the month before the read are
`not_yet` for the country and the provinces. A month or an area without a row is `no_data`, never 0, until a source says
it is zero. The label production gives as “จำหน่ายทะเบียน” reads “เลิก” (owner, 12 Dec 2026). Production's `active`
count is not read: it falls each month by the previous month's closures and never rises with the factories that start
(a register cohort, not the factories operating today), so it would read as a decline that is not one.

  CITYMETER_API_BASE=<api base> python3 -I scripts/build-trend.py --fetch   # read production into .cache/factory-trend
  python3 -I scripts/build-trend.py                                          # build from the raw answers
  python3 -I scripts/build-trend.py --check                                  # rebuild and compare byte for byte

District addresses come from the hub's area crosswalk (TS-04, by code only): --crosswalk ../CityMETER/.cache/crosswalk.
Checks that stop the build: the provinces add up to the country in every month and part, and the plan's acceptance
(started operating, August 2023 – April 2025: 2,430 factories, 85,449 workers). A province month whose districts hold
more than the province is kept at province level and its districts are withheld (`suppressed`). Industrial Estate
(industrialestate/) reads these files for the province an estate's source names: it places nothing by point-in-polygon.
"""
import argparse
import datetime as dt
import hashlib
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
ACCEPT = {'start': (2430, 85449)}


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


def build(raw, crosswalk):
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
    # sums: provinces add up to the country (the build stops otherwise). A province month whose districts hold more than
    # the province (production's district answer counts factories the province does not — Nakhon Si Thammarat and
    # Bangkok in a few months) keeps its province figure and withholds its districts (`suppressed`); fewer is a
    # factory without a district.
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

    def pts(s, a, k, part=None):
        out = []
        for m in months:
            row = values[s].get(a, {}).get(m)
            if '/D/' in a and (s, a.split('/')[0], m) in overcount:
                q = [m, None, 'suppressed']
            else:
                q = [m, None, 'no_data'] if row is None else [m, row[k], 'measured_zero' if row[k] == 0 else 'measured']
            out.append(q + ([part] if part else []))
        if '/D/' not in a:
            out += [[m, None, 'not_yet'] + ([part] if part else []) for m in later]
        return out
    source = {'name': 'CityMETER production · factory (ทะเบียนโรงงาน กรมโรงงานอุตสาหกรรม)', 'endpoint': 'factory/{status}/info/lv1/{province uuid}?currentDetailType=D',
              'retrievedAt': metas['start']['lv0']['retrievedAt'], 'sha256': metas['start']['lv0']['sha256'],
              'reads': [{'endpoint': f'factory/{s}/info/lv0', 'retrievedAt': metas[s]['lv0']['retrievedAt'], 'sha256': metas[s]['lv0']['sha256']} for s in STATUSES if s != 'start']}
    time_ = {'mode': 'MONTH', 'grain': 'month', 'start': months[0], 'end': later[-1] if later else months[-1], 'preliminaryFrom': None, 'calendar': 'gregorian'}
    boundary = {'level': 'D', 'version': 'CityMETER production base · 77 จังหวัด · 928 อำเภอ', 'crosswalk': 'hub docs/time-series/crosswalk-summary.json (TS-04)'}
    TH_M = ['ม.ค.', 'ก.พ.', 'มี.ค.', 'เม.ย.', 'พ.ค.', 'มิ.ย.', 'ก.ค.', 'ส.ค.', 'ก.ย.', 'ต.ค.', 'พ.ย.', 'ธ.ค.']
    th = lambda p: f'{TH_M[int(p[5:]) - 1]} {int(p[:4]) + 543}'
    notes = [f'ข้อมูลล่าสุด {th(months[-1])} · เดือนหลังจากนั้นถึง {th(end)} ยังไม่ถึงรอบข้อมูลของแหล่ง (not_yet)',
             'เดือนหรือพื้นที่ที่ไม่มีแถวในคำตอบเป็น no_data ไม่ใช่ศูนย์ จนกว่าแหล่งยืนยันว่าเป็นศูนย์',
             'โรงงานบางแห่งไม่ระบุอำเภอ ผลรวมอำเภอจึงอาจน้อยกว่าจังหวัด',
             f'เดือนที่คำตอบรายอำเภอของ production นับเกินยอดจังหวัด ({len({(c, m) for _, c, m in overcount})} จังหวัด-เดือน เช่น นครศรีธรรมราช) ปิดค่าอำเภอของจังหวัดนั้นในเดือนนั้น (suppressed) ยอดจังหวัดยังแสดง',
             'นับเหตุการณ์ในทะเบียนของกรมโรงงานอุตสาหกรรม ไม่ใช่การเติบโตหรือหดตัวของเศรษฐกิจพื้นที่',
             'คำตอบดิบทุกจังหวัด ขนาด และ SHA-256 อยู่ใน data/trend/factory-trend-receipts.json']
    parts = [{'id': 'start', 'th': 'เริ่มประกอบกิจการ', 'en': 'Started operating', 'sign': 1}, {'id': 'cancel', 'th': 'เลิก', 'en': 'Closed', 'sign': -1}]

    def flows(k, mid, mth, men, unit, unitEn, question, questionEn):
        doc = {
            'schema': SCHEMA,
            'measure': {'id': mid, 'th': mth, 'en': men, 'unit': unit, 'unitEn': unitEn, 'denominator': None, 'kind': 'S3', 'additive': True, 'parts': parts},
            'source': source, 'time': time_, 'boundary': boundary,
            'segments': [{'id': 'diw', 'from': months[0], 'to': time_['end'], 'definition': 'ทะเบียนโรงงานที่เริ่มประกอบกิจการและที่จำหน่ายทะเบียน (เลิก) ต่อเดือน ตามที่ตั้งโรงงาน'}],
            'areas': {a: pts('start', a, k, 'start') + pts('cancel', a, k, 'cancel') for a in areas if '/D/' not in a or a in values['start'] or a in values['cancel']},
            'parents': {a: p for a, p in parents.items() if '/D/' not in a or a in values['start'] or a in values['cancel']},
            'display': {'chart': 'inout', 'transform': 'none', 'scale': SERIES, 'question': question, 'questionEn': questionEn, 'table': True},
            'direction': MONTHLY, 'notes': notes}
        return dump(doc)
    files = {
        'factory-flows.json': flows(0, 'factory-flows', 'โรงงานเริ่มประกอบกิจการและเลิก', 'Factories started and closed', 'แห่ง', 'factories',
                                    'แต่ละเดือนมีโรงงานเริ่มประกอบกิจการและเลิกในพื้นที่นี้กี่แห่ง', 'How many factories started and closed here each month'),
        'factory-flow-workers.json': flows(1, 'factory-flow-workers', 'คนงานของโรงงานที่เริ่มและเลิก', 'Workers of the factories started and closed', 'คน', 'workers',
                                           'โรงงานที่เริ่มและเลิกในแต่ละเดือนมีคนงานรวมกี่คน', 'How many workers the factories that started and closed each month had'),
    }
    files['factory-expansions.json'] = dump({
        'schema': SCHEMA,
        'measure': {'id': 'factory-expansions', 'th': 'โรงงานขยายกิจการ', 'en': 'Factories expanded', 'unit': 'แห่ง', 'unitEn': 'factories', 'denominator': None, 'kind': 'S1', 'additive': True},
        'source': {**source, 'endpoint': 'factory/expand/info/lv1/{province uuid}?currentDetailType=D', 'retrievedAt': metas['expand']['lv0']['retrievedAt'], 'sha256': metas['expand']['lv0']['sha256'], 'reads': []},
        'time': time_, 'boundary': boundary,
        'segments': [{'id': 'diw', 'from': months[0], 'to': time_['end'], 'definition': 'ทะเบียนโรงงานที่ขยายกิจการต่อเดือน ตามที่ตั้งโรงงาน (โรงงานเดิม ไม่นับเป็นโรงงานใหม่)'}],
        'areas': {a: pts('expand', a, 0) for a in areas if '/D/' not in a or a in values['expand']},
        'parents': {a: p for a, p in parents.items() if '/D/' not in a or a in values['expand']},
        'display': {'chart': 'bars', 'transform': 'none', 'scale': SERIES, 'question': 'แต่ละเดือนมีโรงงานขยายกิจการในพื้นที่นี้กี่แห่ง', 'questionEn': 'How many factories expanded here each month', 'table': True},
        'direction': MONTHLY, 'notes': notes})
    files['factory-expansions.json'] = files['factory-expansions.json'].replace('"reads":[],', '')
    receipts = {'schema': 'citymeter-factory-trend-receipts/1', 'task': 'TS-11', 'routeHostless': True,
                'reads': {s: {'lv0': metas[s]['lv0'], 'lv1': [{'province': c, **metas[s]['lv1'][c]} for c in sorted(metas[s]['lv1'])]} for s in STATUSES},
                'months': {'measured': [months[0], months[-1], len(months)], 'notYet': [later[0], later[-1], len(later)] if later else None},
                'areas': {'country': 1, 'provinces': len(provinces), 'districts': len(districts)},
                'unplacedInDistricts': unplaced,
                'districtsWithheld': [{'status': s, 'province': c, 'month': m, 'over': n} for (s, c, m), n in sorted(overcount.items())],
                'checks': {'provincesSumToCountry': not [p for p in problems if 'country' in p],

                           'acceptance': {'start': {'factories': ACCEPT['start'][0], 'workers': ACCEPT['start'][1], 'from': months[0], 'to': months[-1]}}}}
    files['factory-trend-receipts.json'] = json.dumps(receipts, ensure_ascii=False, indent=1) + '\n'
    return files, problems, len(districts)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--fetch', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--raw', type=Path, default=RAW)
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
    files, problems, districts = build(a.raw, a.crosswalk)
    for p in problems[:40]:
        print('PROBLEM', p)
    if problems:
        raise SystemExit(f'{len(problems)} problems; nothing written')
    if a.check:
        bad = [n for n, text in files.items() if not (OUT / n).exists() or (OUT / n).read_text('utf-8') != text]
        if bad:
            raise SystemExit(f'differs from the committed files: {bad}')
        print(f'OK: {len(files)} files rebuilt byte for byte · {districts} districts · sums and acceptance hold')
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for n, text in files.items():
        (OUT / n).write_text(text, 'utf-8')
        print(n, len(text.encode('utf-8')))


if __name__ == '__main__':
    main()
