#!/usr/bin/env python3
"""Build CityMETER · Industrial Estate data from the industrial-estate research master.

Inputs (never committed: the research sheet export and the boundary bundle stay outside the repository):
  --sheet    the Research Master exported as .xlsx ("CityMETER Industrial Estates — นิคม สวน และเขตอุตสาหกรรม
             106 รายการ — Research Master 2026-10-25"), tabs DEMO_CATALOG, DEMO_BOUNDARIES, DEMO_FACTORY_LINKS,
             DEMO_FID_CANDIDATES, DEMO_LINK_SUMMARY, LOGO_LIBRARY, 01_ESTATES, 12_ALIASES; and when present the R8
             review tabs (release 1.1.0): LOGO_LIBRARY_R8 (replaces its entity's LOGO_LIBRARY row), 10_FIELD_EVIDENCE_R8
             (name_en with evidence_status source_supported fills an empty English name), 29_BOUNDARY_QA_R8 (an outline
             whose area differs from the area its source states by more than 15 % says so, without either area) and
             DEMO_DIRECTORY_SOURCES_R8 (an owner's customer list is linked, its counts never shown or summed)
  --r7       industrial-boundary-research-r7-20261026.geojson (the boundary bundle DEMO_BOUNDARIES names in
             source_bundle_sha256); only the 46 features DEMO_BOUNDARIES selects for the demo are read — or, with --r9, the
             66 parts of 64 estates and the 3 context areas the R9 package names (each the R7 shape of its version id)
  --r9       the unpacked R9 demo-boundary package (release 1.3.0) with the sheet tab 30_DEMO_COVERAGE_R9
  --logos    folder of display copies made by scripts/build-logos.py (logo manifest included)
  --factory  ../data/factories.json of CityMETER Factory (rows with a published point, for the around-estate set)
  --index    ../data/area-index.json (production province codes and names)

Outputs:
  data/estates.json          the 106 catalogue records (one row = one approved catalogue record, not one legal estate)
  data/boundaries.geojson    the OpenStreetMap source snapshots the demo may draw (ODbL): 46 outlines, or with --r9 66 parts
                             of 64 estates followed by 3 context areas (`ctx`)
  data/directory.json        IEAT directory names by estate (loaded when a panel needs them) and FID candidates
  ../data/estate-context.json  what CityMETER Factory reads: estates, outlines and the FID → estate name candidates

Meaning (registry P01/P03 contracts, industrial-estate-demo/1.0.0):
  - estate_record_count: distinct estate_id; 106 records are catalogue records, not legal estates or sites.
  - source_directory_record_count: distinct directory_id with default_estate_directory_eligible = true per estate
    (6,811 across 56 estates); 48 ambiguous and 78 unaffiliated records are kept apart, never added to an estate.
    An estate with no linked record in this snapshot is `none` — never a measured zero.
  - candidate_fid_count: distinct target_fid per estate from DEMO_FID_CANDIDATES (name candidates only); never a
    factory count, never summed across estates.
  - verified_factory_count: null / no_data for every record.
  - Province is the source label; no point-in-polygon assignment of anything.
"""
import argparse
import hashlib
import json
import math
import re
from datetime import date, datetime
from pathlib import Path

import openpyxl

TYPES = [
    {'id': 'estate', 'th': 'นิคมอุตสาหกรรม', 'en': 'Industrial estate'},
    {'id': 'park', 'th': 'สวนอุตสาหกรรม', 'en': 'Industrial park'},
    {'id': 'zone', 'th': 'เขตอุตสาหกรรม', 'en': 'Industrial zone'},
]
TYPE_INDEX = {t['th']: i for i, t in enumerate(TYPES)}
# DEMO_BOUNDARIES.demo_boundary_status → what the page says when no outline is drawn (DATA_METHOD.md §3).
BOUNDARY_STATES = {
    'demo_source_snapshot_ready': 'shown',
    'hold_existing_scope_or_identity_conflict': 'hold',
    'hold_specific_scope_or_identity': 'scope',
    'missing_whole_candidate': 'missing',
    'hold_no_eligible_licensed_whole_source': 'license',
}
# R9 (estate master 30_DEMO_COVERAGE_R9, reviewed 2026-11-10; the owner's publish to the website now 2026-11-17): what the demo may draw.
R9_STATES = {'demo_source_outline': 'shown', 'context_only': 'context'}   # no_usable_outline keeps its DEMO_BOUNDARIES reason
AROUND_KM = 3.0
QA_GAP = 0.15   # R8 outline QA: an outline whose area is more than 15 % from its source's stated area says so
PERSON = re.compile(r'^\s*(นาย|นาง|นางสาว|น\.ส\.|ด\.ช\.|ด\.ญ\.|mr\.?\s|mrs\.?\s|ms\.?\s|miss\s)', re.I)
EXCLUDED_FIELDS = [
    'directory names written as a natural person\'s (shown as ผู้ประกอบการบุคคลธรรมดา, never sent to Google)',
    'source_record_id and IEAT directory detail URLs per company',
    'review notes, hold reasons by review id, candidate geometry ids other than the demo selection',
    'geometry area (QA only in the master, not an official area)',
    'parcel or contact data of any source',
    'internal Drive / Sheet URLs',
]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tab(wb, name):
    rows = [r for r in wb[name].iter_rows(values_only=True) if any(c not in (None, '') for c in r)]
    head = rows[0]
    return [dict(zip(head, r)) for r in rows[1:]]


def iso(value):
    if value is None or value == '':
        return None
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y-%m-%d')
    text = str(value).strip()
    m = re.match(r'(\d{4}-\d{2}-\d{2})', text)
    return m.group(1) if m else text


def num(value):
    if value is None or value == '':
        return None
    return int(round(float(value)))


def clean(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip()


# ---------- geometry (planar, metres in a local equirectangular frame) ----------
def to_xy(lon, lat, lat0):
    return (lon * 111320.0 * math.cos(math.radians(lat0)), lat * 110574.0)


def dp(points, tol):
    """Douglas–Peucker on a ring of (x, y, lon, lat); keeps the first and last point."""
    if len(points) < 3:
        return points
    stack, keep = [(0, len(points) - 1)], {0, len(points) - 1}
    while stack:
        a, b = stack.pop()
        ax, ay = points[a][0], points[a][1]
        bx, by = points[b][0], points[b][1]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy) or 1e-9
        best, index = -1.0, -1
        for i in range(a + 1, b):
            px, py = points[i][0], points[i][1]
            d = abs(dy * px - dx * py + bx * ay - by * ax) / norm if norm > 1e-9 else math.hypot(px - ax, py - ay)
            if d > best:
                best, index = d, i
        if best > tol and index > 0:
            keep.add(index)
            stack += [(a, index), (index, b)]
    return [points[i] for i in sorted(keep)]


def simplify_ring(ring, lat0, tol):
    pts = [(*to_xy(lon, lat, lat0), lon, lat) for lon, lat in ring]
    if pts[0][2:] != pts[-1][2:]:
        pts.append(pts[0])
    out = dp(pts, tol)
    if len(out) < 4:
        out = pts if len(pts) >= 4 else out
    coords = [[round(p[2], 6), round(p[3], 6)] for p in out]
    if coords[0] != coords[-1]:
        coords.append(coords[0])
    return coords


def polygons_of(geometry):
    if geometry['type'] == 'Polygon':
        return [geometry['coordinates']]
    if geometry['type'] == 'MultiPolygon':
        return geometry['coordinates']
    raise ValueError(f"unexpected geometry {geometry['type']}")


def simplify(geometry, tol):
    polys = polygons_of(geometry)
    lat0 = sum(c[1] for c in polys[0][0]) / len(polys[0][0])
    out = []
    for poly in polys:
        rings = [simplify_ring(r, lat0, tol) for r in poly]
        rings = [r for r in rings if len(r) >= 4]
        if rings:
            out.append(rings)
    if len(out) == 1:
        return {'type': 'Polygon', 'coordinates': out[0]}
    return {'type': 'MultiPolygon', 'coordinates': out}


def bbox(geometry):
    xs, ys = [], []
    for poly in polygons_of(geometry):
        for ring in poly:
            for lon, lat in ring:
                xs.append(lon)
                ys.append(lat)
    return [round(min(xs), 6), round(min(ys), 6), round(max(xs), 6), round(max(ys), 6)]


def ring_area_xy(ring):
    return sum(ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1] for i in range(len(ring) - 1)) / 2


def label_point(geometry):
    """A point inside the largest outer ring (area centroid when it falls inside, else the best interior sample)."""
    polys = polygons_of(geometry)
    lat0 = sum(c[1] for c in polys[0][0]) / len(polys[0][0])
    best = max(polys, key=lambda p: abs(ring_area_xy([to_xy(x, y, lat0) for x, y in p[0]])))
    ring = best[0]
    xy = [to_xy(x, y, lat0) for x, y in ring]
    a = ring_area_xy(xy) or 1e-9
    cx = sum((xy[i][0] + xy[i + 1][0]) * (xy[i][0] * xy[i + 1][1] - xy[i + 1][0] * xy[i][1]) for i in range(len(xy) - 1)) / (6 * a)
    cy = sum((xy[i][1] + xy[i + 1][1]) * (xy[i][0] * xy[i + 1][1] - xy[i + 1][0] * xy[i][1]) for i in range(len(xy) - 1)) / (6 * a)
    lon, lat = cx / (111320.0 * math.cos(math.radians(lat0))), cy / 110574.0
    if inside(lon, lat, best):
        return [round(lon, 6), round(lat, 6)]
    # Fallback: the midpoint of the longest horizontal chord through the bbox middle.
    b = bbox({'type': 'Polygon', 'coordinates': best})
    y = (b[1] + b[3]) / 2
    xs = sorted(x for x in _crossings(ring, y))
    best_mid, best_len = None, -1
    for i in range(0, len(xs) - 1, 2):
        if xs[i + 1] - xs[i] > best_len:
            best_len, best_mid = xs[i + 1] - xs[i], (xs[i] + xs[i + 1]) / 2
    return [round(best_mid if best_mid is not None else (b[0] + b[2]) / 2, 6), round(y, 6)]


def _crossings(ring, y):
    for i in range(len(ring) - 1):
        (x1, y1), (x2, y2) = ring[i], ring[i + 1]
        if (y1 > y) != (y2 > y):
            yield x1 + (y - y1) * (x2 - x1) / (y2 - y1)


def in_ring(lon, lat, ring):
    hit = False
    for i in range(len(ring) - 1):
        (x1, y1), (x2, y2) = ring[i], ring[i + 1]
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def inside(lon, lat, poly):
    return in_ring(lon, lat, poly[0]) and not any(in_ring(lon, lat, h) for h in poly[1:])


def distance_m(lon, lat, geometry, lat0):
    """Straight-line distance from a point to the outline (0 when the point falls inside it)."""
    polys = polygons_of(geometry)
    if any(inside(lon, lat, p) for p in polys):
        return 0.0
    px, py = to_xy(lon, lat, lat0)
    best = float('inf')
    for poly in polys:
        for ring in poly:
            xy = [to_xy(x, y, lat0) for x, y in ring]
            for i in range(len(xy) - 1):
                (ax, ay), (bx, by) = xy[i], xy[i + 1]
                dx, dy = bx - ax, by - ay
                t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
                best = min(best, math.hypot(px - (ax + t * dx), py - (ay + t * dy)))
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sheet', required=True)
    ap.add_argument('--r7', required=True)
    ap.add_argument('--logos', required=True)
    ap.add_argument('--factory', default=str(Path(__file__).resolve().parents[2] / 'data/factories.json'))
    ap.add_argument('--index', default=str(Path(__file__).resolve().parents[2] / 'data/area-index.json'))
    ap.add_argument('--out', default=str(Path(__file__).resolve().parents[1] / 'data'))
    ap.add_argument('--factory-out', default=str(Path(__file__).resolve().parents[2] / 'data/estate-context.json'))
    ap.add_argument('--built-on', default=date.today().isoformat())
    ap.add_argument('--r9', help='folder of the R9 demo-boundary package (02-CityMETER__industrial-estate-demo-boundaries-R9__2026-11-10.zip, '
                    'unpacked): demo-boundaries-r9.geojson, context-only-r9.geojson, package-manifest.json; with the sheet tab 30_DEMO_COVERAGE_R9')
    args = ap.parse_args()

    wb = openpyxl.load_workbook(args.sheet, read_only=True, data_only=True)
    catalog = tab(wb, 'DEMO_CATALOG')
    boundaries = {r['estate_id']: r for r in tab(wb, 'DEMO_BOUNDARIES')}
    links = tab(wb, 'DEMO_FACTORY_LINKS')
    candidates = tab(wb, 'DEMO_FID_CANDIDATES')
    summary = {r['estate_id']: r for r in tab(wb, 'DEMO_LINK_SUMMARY')}
    logos = {r['entity_id']: r for r in tab(wb, 'LOGO_LIBRARY')}
    master = {r['estate_id']: r for r in tab(wb, '01_ESTATES')}
    # R8 review tabs (2026-11-10): supplemental rows joined by estate_id only; the canonical tabs are not changed.
    has = lambda name: name in wb.sheetnames
    r8_logos = tab(wb, 'LOGO_LIBRARY_R8') if has('LOGO_LIBRARY_R8') else []
    for r in r8_logos:
        logos[r['entity_id']] = r
    names_r8 = {}
    for r in (tab(wb, '10_FIELD_EVIDENCE_R8') if has('10_FIELD_EVIDENCE_R8') else []):
        if r['field_name'] == 'name_en' and r['evidence_status'] == 'source_supported' and clean(r['observed_value']):
            assert r['estate_id'] not in names_r8, r['estate_id']
            names_r8[r['estate_id']] = clean(r['observed_value'])
    qa_r8 = {r['estate_id']: r for r in (tab(wb, '29_BOUNDARY_QA_R8') if has('29_BOUNDARY_QA_R8') else [])}
    lists_r8 = {}
    for r in (tab(wb, 'DEMO_DIRECTORY_SOURCES_R8') if has('DEMO_DIRECTORY_SOURCES_R8') else []):
        if r['source_type'] == 'operator_customer_list' and str(r['source_url'] or '').startswith('https://'):
            assert r['estate_id'] not in lists_r8, r['estate_id']
            lists_r8[r['estate_id']] = r
    aliases = {}
    for r in tab(wb, '12_ALIASES'):
        if r['alias'] and r.get('alias_status') in ('source_supported', None, 'reviewed', 'accepted'):
            aliases.setdefault(r['estate_id'], []).append(clean(r['alias']))
    readme = {r['หัวข้อ']: r['รายละเอียด'] for r in tab(wb, 'DEMO_README')}

    index = json.loads(Path(args.index).read_text())
    prov_by_name = {p['name']: p for p in index['provinces']}
    r7 = json.loads(Path(args.r7).read_text())
    r7_by_version = {f['properties']['geometry_version_id']: f for f in r7['features']}
    # R9 (release 1.3.0): the demo may draw 64 estates (66 source parts, never merged, cut or stretched), 3 more only as
    # context areas, and 39 none. Every part is the R7 source geometry of its version id, unmodified (checked here).
    r9 = None
    if args.r9:
        d = Path(args.r9)
        manifest = json.loads((d / 'package-manifest.json').read_text())
        for f in manifest['files']:
            assert sha256(d / f['path']) == f['sha256'], f['path']
        assert has('30_DEMO_COVERAGE_R9'), 'the R9 package needs the sheet tab 30_DEMO_COVERAGE_R9'
        coverage = {r['estate_id']: r for r in tab(wb, '30_DEMO_COVERAGE_R9')}
        parts = {'demo': {}, 'context': {}}
        for kind, name in (('demo', 'demo-boundaries-r9.geojson'), ('context', 'context-only-r9.geojson')):
            for f in json.loads((d / name).read_text())['features']:
                q = f['properties']
                assert not q['geometry_modified'] and q['license'] == 'ODbL-1.0', q['geometry_version_id']
                assert not any(q[k] for k in ('whole_extent_verified', 'current_boundary_verified', 'legal_boundary_verified', 'factory_membership_verified'))
                assert (kind == 'demo') == bool(q['default_estate_outline_allowed']), q['geometry_version_id']
                src = r7_by_version.get(q['geometry_version_id'])
                assert src is None or src['geometry'] == f['geometry'], q['geometry_version_id']
                assert kind == 'context' or src is not None, f"{q['geometry_version_id']}: an outline the demo draws must be an R7 source shape"
                parts[kind].setdefault(q['estate_id'], []).append(f)
        assert len(coverage) == 106 and sum(len(v) for v in parts['demo'].values()) == 66 and len(parts['demo']) == 64 and len(parts['context']) == 3
        for eid, r in coverage.items():
            st = r['demo_display_status']
            assert (st == 'demo_source_outline') == (eid in parts['demo']) and (st == 'context_only') == (eid in parts['context']), eid
        r9 = {'coverage': coverage, 'parts': parts, 'manifest': manifest, 'dir': d}
    logo_manifest = json.loads((Path(args.logos) / 'manifest.json').read_text())
    logo_by_sha = {x['sourceSha256']: x for x in logo_manifest['logos']}

    # ---------- factory rows with a published point (CityMETER Factory, same repository) ----------
    fdata = json.loads(Path(args.factory).read_text())
    cols = fdata['cols']
    fids = cols['key']
    fid_index = {k: i for i, k in enumerate(fids)}
    family_of_group = [g['family'] for g in fdata['groups']]
    # Factory 0.9.0: `ws` = the source of each worker figure (0 DIW, 1 MOI TOTAL_WORKER where DIW has none, -1 none) and
    # the family `unstated` (no DIW industry group) — kept apart here too, never ranked as an industry.
    ws_col = cols.get('ws') or [0 if w is not None else -1 for w in cols['workers']]
    unstated_family = next((k for k, f in enumerate(fdata['families']) if f['id'] == 'unstated'), None)
    points = [(i, cols['lon'][i], cols['lat'][i]) for i in range(len(fids)) if cols['lat'][i] is not None and cols['lon'][i] is not None]

    # ---------- estates ----------
    assert len(catalog) == 106, len(catalog)
    estates, features, factory_outlines, context_features = [], [], [], []
    around_points = {}
    shown = 0
    for c in catalog:
        eid = c['estate_id']
        pname = clean(c['province'])
        prov = prov_by_name.get(pname)
        assert prov, f'{eid}: province label {pname!r} has no production code'
        b = boundaries[eid]
        state = BOUNDARY_STATES[b['demo_boundary_status']]
        assert (state == 'shown') == bool(b['demo_selected']) == bool(c['demo_selected']), eid
        cov = r9['coverage'][eid] if r9 else None
        if r9:
            # R9 widens what the demo may draw; the master's own states are not changed (an R8 outline stays drawn).
            r9_state = R9_STATES.get(cov['demo_display_status'])
            assert state != 'shown' or r9_state == 'shown', eid
            state = r9_state or state
        rec = {
            'id': eid,
            'name': clean(c['name_th']),
            'nameEn': clean(c['name_en']) or names_r8.get(eid) or None,
            'type': TYPE_INDEX[clean(c['industrial_area_type'])],
            'province': prov['id'],
            'grain': 'campus' if 'campus' in (c['entity_grain'] or '') else 'listed',
            'ieat': (master.get(eid, {}).get('ieat_catalogue_membership') or '').startswith('พบ'),
            'url': c['source_url'] if str(c['source_url'] or '').startswith('https://') else None,
            'checkedOn': iso(c['source_checked_on']),
            'aliases': sorted(set(a for a in aliases.get(eid, []) if a and a != clean(c['name_th'])))[:6],
        }
        # Boundary: the master's demo selection only (current/legal boundary accepted: none).
        boundary = {'state': state}
        if r9:
            boundary['labelTh'] = clean(cov['display_label_th'])
        if r9 and state in ('shown', 'context'):
            # R9 parts: each drawn on its own (never merged); the label sits in the largest part.
            fs = r9['parts']['demo' if state == 'shown' else 'context'][eid]
            p = fs[0]['properties']
            geoms = [simplify(f['geometry'], 1.5) for f in fs]
            boxes = [bbox(g) for g in geoms]
            largest = max(range(len(fs)), key=lambda k: (boxes[k][2] - boxes[k][0]) * (boxes[k][3] - boxes[k][1]))
            boundary.update({
                'version': p['geometry_version_id'],
                'osm': p['source_feature_id'],
                'osmVersion': num(p['source_version']),
                'snapshot': iso(p['source_snapshot_date']),
                'lastEdit': iso(p['source_last_edit_at']),
                'bbox': [min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes)],
                'label': label_point(geoms[largest]),
                'note': clean(p['uncertainty_note']),
                'role': p['display_role'],
            })
            assert all(clean(f['properties']['display_label_th']) == boundary['labelTh'] for f in fs), eid
            if len(fs) > 1:
                boundary['parts'] = [{'osm': f['properties']['source_feature_id'], 'osmVersion': num(f['properties']['source_version']),
                                      'lastEdit': iso(f['properties']['source_last_edit_at'])} for f in fs]
            if p['newly_available_for_demo']:
                boundary['r9'] = True
            if state == 'context':
                context_features.extend({'type': 'Feature', 'properties': {'id': eid, 'ctx': True}, 'geometry': g} for g in geoms)
        if state == 'shown':
            if r9:
                fs = r9['parts']['demo'][eid]
                shapes = [f['geometry'] for f in fs]
            else:
                f = r7_by_version[b['demo_geometry_version_id']]
                p = f['properties']
                assert p['estate_id'] == eid and p.get('source_provider') == 'OpenStreetMap', eid
                shapes = [f['geometry']]
                geometry = simplify(f['geometry'], 1.5)
                boundary.update({
                    'version': b['demo_geometry_version_id'],
                    'osm': b['source_feature_id'],
                    'osmVersion': num(b['source_version']),
                    'snapshot': iso(b['source_snapshot_date']),
                    'lastEdit': iso(b['source_last_edit_at']),
                    'bbox': bbox(geometry),
                    'label': label_point(geometry),
                })
            # R8 outline QA: the area the source states versus the outline's (QA only); whole coverage stays unconfirmed.
            # More than 15 % apart → the page says the outline may be partial (smaller) or take in more (larger).
            q = qa_r8.get(eid)
            ratio = float(q['ratio']) if q and q['ratio'] not in (None, '') else None
            if ratio and abs(ratio - 1) > QA_GAP:
                boundary['qa'] = {
                    'dir': 'smaller' if ratio < 1 else 'larger',
                    'url': q['area_source_url'] if str(q['area_source_url'] or '').startswith('https://') else None,
                    'on': iso(q['checked_on']),
                }
            for shape in shapes:
                features.append({'type': 'Feature', 'id': len(features), 'properties': {'id': eid}, 'geometry': simplify(shape, 1.5)})
                factory_outlines.append({'type': 'Feature', 'id': len(factory_outlines), 'properties': {'id': eid}, 'geometry': simplify(shape, 6.0)})
            # Around-estate set: Factory registrations with a published point within AROUND_KM of the outline — of its
            # nearest part when the source has several (0 inside it). A distance set for context, never membership or tenancy.
            lat0 = boundary['label'][1]
            bx = boundary['bbox']
            pad_lat, pad_lon = AROUND_KM * 1000 / 110574.0, AROUND_KM * 1000 / (111320.0 * math.cos(math.radians(lat0)))
            near = [i for i, lon, lat in points if bx[0] - pad_lon <= lon <= bx[2] + pad_lon and bx[1] - pad_lat <= lat <= bx[3] + pad_lat
                    and min(distance_m(lon, lat, shape, lat0) for shape in shapes) <= AROUND_KM * 1000]
            workers = [cols['workers'][i] for i in near if cols['workers'][i] is not None]
            fam, unstated = {}, [0, 0]
            for i in near:
                w = cols['workers'][i]
                fi = family_of_group[cols['group'][i]] if cols['group'][i] is not None else None
                if fi is None:
                    continue
                if fi == unstated_family:
                    unstated[0] += w or 0
                    unstated[1] += 1
                    continue
                e = fam.setdefault(fi, [fi, 0, 0])
                e[1] += w or 0
                e[2] += 1
            moi = [i for i in near if ws_col[i] == 1]
            rec['around'] = {
                'km': AROUND_KM, 'n': len(near), 'withWorkers': len(workers), 'workers': sum(workers),
                'families': sorted(fam.values(), key=lambda x: (-x[1], -x[2], x[0]))[:5],
            }
            if unstated[1]:
                rec['around']['unstated'] = unstated
            if moi:
                rec['around']['moi'] = len(moi)
                rec['around']['moiWorkers'] = sum(cols['workers'][i] for i in moi)
            around_points[eid] = sorted(near, key=lambda i: (-(cols['workers'][i] or 0), fids[i]))
            shown += 1
        rec['boundary'] = boundary

        # IEAT directory (snapshot of the listing; not a verified factory, tenant, company or operation count).
        s = summary[eid]
        n = num(c['source_directory_records'])
        rec['dir'] = {
            'state': 'measured' if c['directory_count_state'] == 'measured' and n else 'none',
            'n': n if c['directory_count_state'] == 'measured' and n else None,
            'cand': num(c['candidate_fid_count']) if num(c['candidate_fid_count']) else None,
            'withCand': num(c['with_current_candidate_records']) if num(c['with_current_candidate_records']) else None,
        }
        assert num(s['source_directory_records']) == (n or 0), eid
        assert c['accepted_count_state'] == 'no_data' and c['accepted_factory_count'] is None, eid
        # R8: the developer's own customer list, linked; its counts and qualifiers stay in the master (never summed).
        ol = lists_r8.get(eid)
        rec['ownerList'] = {'url': ol['source_url'], 'on': iso(ol['checked_on']),
                            'shared': ol['access_status'] == 'shared_list_partial_access'} if ol else None

        # Logo: the master's role and label; a company or parent mark is labelled as such (owner 2026-11-10).
        lg = logos.get(eid)
        rec['logo'] = None
        if lg and lg['logo_sha256'] and lg['logo_sha256'] in logo_by_sha:
            asset = logo_by_sha[lg['logo_sha256']]
            rec['logo'] = {
                'file': asset['file'], 'w': asset['width'], 'h': asset['height'],
                'label': clean(lg['logo_label']), 'role': lg['fallback_status'], 'surface': lg['recommended_surface'] or 'any',
            }
        rec['logoLabel'] = clean(lg['logo_label']) if lg and lg['logo_label'] else None
        rec['logoRole'] = lg['fallback_status'] if lg else None
        rec['developer'] = clean(c['related_company_name']) or None
        rec['relation'] = c['company_relation_role'] or None
        estates.append(rec)
    assert shown == (64 if r9 else 46), shown

    # ---------- directory (default view: eligible records by estate; ambiguous and unaffiliated apart) ----------
    by_dir = {}
    for r in candidates:
        fid = str(r['target_fid'] or '').strip()
        if fid and fid in fid_index:
            by_dir.setdefault(r['source_record_key'], set()).add(fid)
    directory, apart = {}, {'ambiguous': 0, 'unaffiliated': 0}
    persons = 0
    for r in links:
        key = r['directory_id']
        name = clean(r['source_name_raw'])
        person = bool(PERSON.search(name))
        persons += person
        cand = sorted(by_dir.get(key, ()))
        if not r['default_estate_directory_eligible']:
            apart['ambiguous' if r['estate_label_status'] == 'scope_ambiguous' else 'unaffiliated'] += 1
            continue
        directory.setdefault(r['estate_display_id'], []).append([key.split(':', 1)[1], '' if person else name, [fid_index[f] for f in cand] if not person else []])
    for eid, rows in directory.items():
        rows.sort(key=lambda x: (x[1] == '', x[1]))
    counts = {eid: len(v) for eid, v in directory.items()}
    for rec in estates:
        if rec['dir']['state'] == 'measured':
            assert counts.get(rec['id']) == rec['dir']['n'], (rec['id'], counts.get(rec['id']), rec['dir']['n'])
        else:
            assert rec['id'] not in counts, rec['id']

    # FID → estates (default-estate candidate subset), for Factory.
    fid_estates = {}
    for r in candidates:
        fid, eid = str(r['target_fid'] or '').strip(), r['estate_display_id']
        if fid in fid_index and eid:
            fid_estates.setdefault(fid, set()).add(eid)
    est_index = {e['id']: i for i, e in enumerate(estates)}
    # Context areas (R9) follow the outlines in boundaries.geojson, flagged `ctx`: drawn apart, never an estate outline.
    for k, f in enumerate(context_features):
        f['id'] = len(features) + k

    built = args.built_on
    meta = {
        'dataset': 'CityMETER Industrial Estate',
        'datasetTh': 'นิคม สวน และเขตอุตสาหกรรม',
        'registryId': 'research.TH.industrial_estates',
        'productId': 'industrialEstate',
        'contract': 'industrial-estate-demo/1.0.0',
        'sheetTitle': 'CityMETER Industrial Estates — นิคม สวน และเขตอุตสาหกรรม 106 รายการ — Research Master 2026-10-25',
        'catalogCheckedOn': max(e['checkedOn'] for e in estates if e['checkedOn']),
        'directorySnapshotOn': '2026-11-04',
        'osmSnapshotOn': '2026-10-25',
        'candidatePeriod': '2025-12-31',
        'preparedOn': '2026-11-10',
        'builtOn': built,
        'counts': {
            'records': len(estates),
            'types': {t['id']: sum(e['type'] == i for e in estates) for i, t in enumerate(TYPES)},
            'provinces': len({e['province'] for e in estates}),
            'ieat': sum(e['ieat'] for e in estates),
            'outlines': shown,
            'outlineParts': len(features),
            'boundaryStates': {s: sum(e['boundary']['state'] == s for e in estates) for s in list(BOUNDARY_STATES.values()) + (['context'] if r9 else [])},
            'directory': sum(counts.values()),
            'directoryEstates': len(counts),
            'directoryAll': len(links),
            'directoryApart': apart,
            'directoryPersons': persons,
            'candidateEdges': sum(1 for r in candidates if r['estate_display_id']),
            'candidateFids': len(fid_estates),
            'candidateFidsAll': len({str(r['target_fid']) for r in candidates}),
            'logos': sum(1 for e in estates if e['logo']),
            'logoFallback': sum(1 for e in estates if not e['logo']),
            'verifiedFactories': None,
            # R8 review round (2026-11-10)
            'namesEnR8': sum(1 for e in estates if e['id'] in names_r8 and e['nameEn'] == names_r8[e['id']]),
            'outlineQa': sum(1 for e in estates if e['boundary'].get('qa')),
            'outlineQaRows': sum(1 for e in estates if e['boundary']['state'] == 'shown' and e['id'] in qa_r8),
            'ownerLists': sum(1 for e in estates if e['ownerList']),
        },
        'r8': {'checkedOn': '2026-11-10', 'note': 'R8 review tabs are supplemental records joined by estate_id: logos (LOGO_LIBRARY_R8), English names '
               '(10_FIELD_EVIDENCE_R8, source_supported), outline QA (29_BOUNDARY_QA_R8: more than 15 % from the source area; whole coverage '
               'unconfirmed for every outline) and owner customer lists (DEMO_DIRECTORY_SOURCES_R8, linked, counts never shown). No new geometry.'},
        **({'r9': {'reviewedOn': '2026-11-10', 'schema': r9['manifest']['schema_version'],
                   'note': 'R9 widens what the demo may draw (owner-confirmed for the demo): 64 estates from 66 OpenStreetMap source parts '
                           '(each part drawn on its own, never merged, cut or stretched), 3 context areas apart from the estate outlines, 39 '
                           'with no outline that can be shown. display_label_th and uncertainty_note of 30_DEMO_COVERAGE_R9 stay beside the '
                           'shape. Whole extent, current boundary, legal boundary and factory membership are verified for none.',
                   'counts': {'outlines': len(r9['parts']['demo']), 'parts': sum(len(v) for v in r9['parts']['demo'].values()),
                              'context': len(r9['parts']['context']), 'none': sum(1 for r in r9['coverage'].values() if r['demo_display_status'] == 'no_usable_outline')}}}
           if r9 else {}),
        'around': {'km': AROUND_KM, 'source': 'CityMETER Factory rows with a published point (data/factories.json of this repository)',
                   'rule': 'straight-line distance from the point to the OpenStreetMap outline ≤ 3 km (0 inside it); a context set, never membership',
                   'workers': 'CityMETER Factory worker figures: DIW คนงานรวม first; MOI TOTAL_WORKER only where DIW has none (Factory 0.9.0) — '
                              '`moi`/`moiWorkers` count the MOI figures of a set; `unstated` = [workers, registrations] without a DIW '
                              'industry group, kept apart from the ranked families',
                   'workerSources': fdata['meta'].get('workerSources', [])},
        'inputs': {
            'sheet': {'file': Path(args.sheet).name, 'sha256': sha256(args.sheet), 'tabs': ['DEMO_CATALOG', 'DEMO_BOUNDARIES', 'DEMO_FACTORY_LINKS', 'DEMO_FID_CANDIDATES', 'DEMO_LINK_SUMMARY', 'LOGO_LIBRARY', '01_ESTATES', '12_ALIASES', 'DEMO_README']
                      + [t for t in ('LOGO_LIBRARY_R8', '10_FIELD_EVIDENCE_R8', '29_BOUNDARY_QA_R8', 'DEMO_DIRECTORY_SOURCES_R8') if has(t)]
                      + (['30_DEMO_COVERAGE_R9'] if r9 else [])},
            'r7': {'file': Path(args.r7).name, 'sha256': sha256(args.r7)},
            **({'r9': {'package': '02-CityMETER__industrial-estate-demo-boundaries-R9__2026-11-10.zip',
                       'files': {f['path']: f['sha256'] for f in r9['manifest']['files'] if f['path'].endswith('.geojson') or f['path'] == '30_DEMO_COVERAGE_R9.csv'}}}
               if r9 else {}),
            'factory': {'file': 'data/factories.json', 'sha256': sha256(args.factory)},
            'logos': {'manifest': 'assets/logos/manifest.json'},
            'demoPackage': {'file': 'industrial-estate-demo-prep-2026-11-10.zip', 'sha256': clean(readme.get('SHA-256 ของ ZIP', '')),
                            'note': 'Prepared bundle named in DEMO_README; read through the sheet tabs it was built from (the archive itself is larger than the Drive connector returns)'},
        },
        'excludedFields': EXCLUDED_FIELDS,
        'attribution': {'boundaries': '© OpenStreetMap contributors · ODbL 1.0 · https://www.openstreetmap.org/copyright'},
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'estates.json').write_text(json.dumps({'meta': meta, 'types': TYPES, 'estates': estates}, ensure_ascii=False, separators=(',', ':')) + '\n')
    (out / 'boundaries.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'attribution': meta['attribution']['boundaries'], 'features': features + context_features}, ensure_ascii=False, separators=(',', ':')) + '\n')
    (out / 'directory.json').write_text(json.dumps({
        'meta': {'snapshotOn': '2026-11-04', 'source': 'IEAT factory directory (ทำเนียบโรงงานในนิคมอุตสาหกรรม, ieat.go.th) as linked in DEMO_FACTORY_LINKS',
                 'candidatePeriod': '2025-12-31', 'fids': 'candidate FIDs are indexes into fids[] (CityMETER Factory keys)',
                 'person': 'an empty name is a natural person\'s, withheld', 'apart': apart},
        'fids': fids_used(directory, fids),
        'estates': remap(directory, fids),
    }, ensure_ascii=False, separators=(',', ':')) + '\n')

    # Around-estate points (lazy file): CityMETER Factory rows with a published point within AROUND_KM of an outline.
    used = sorted({i for v in around_points.values() for i in v})
    slot = {i: k for k, i in enumerate(used)}
    (out / 'around.json').write_text(json.dumps({
        'meta': {'source': 'CityMETER Factory data/factories.json (same repository)', 'km': AROUND_KM, 'rule': meta['around']['rule'],
                 'row': '[slot, workers|null, family index|null(, 1 when the figure is MOI’s)] per estate, heaviest first; slot indexes rows[]',
                 'families': [f['th'] for f in fdata['families']], 'familiesEn': [f['en'] for f in fdata['families']]},
        'rows': [[fids[i], cols['name'][i], round(cols['lon'][i], 6), round(cols['lat'][i], 6)] for i in used],
        'estates': {eid: [[slot[i], cols['workers'][i], family_of_group[cols['group'][i]] if cols['group'][i] is not None else None]
                          + ([1] if ws_col[i] == 1 else []) for i in v]
                    for eid, v in sorted(around_points.items())},
    }, ensure_ascii=False, separators=(',', ':')) + '\n')

    # ---------- Factory context ----------
    context = {
        'meta': {'dataset': meta['dataset'], 'registryId': meta['registryId'], 'contract': meta['contract'], 'builtOn': built,
                 'directorySnapshotOn': meta['directorySnapshotOn'], 'osmSnapshotOn': meta['osmSnapshotOn'], 'candidatePeriod': meta['candidatePeriod'],
                 'around': meta['around'], 'attribution': meta['attribution'], 'counts': {'records': len(estates), 'outlines': shown, 'candidateFids': len(fid_estates)}},
        'types': TYPES,
        'estates': [{k: e[k] for k in ('id', 'name', 'nameEn', 'type', 'province', 'url', 'logoLabel')} | {
            'outline': e['boundary']['state'] == 'shown',
            # Only a drawn outline gives Factory a frame (an R9 context area is the estate demo's alone).
            'bbox': e['boundary'].get('bbox') if e['boundary']['state'] == 'shown' else None,
            'label': e['boundary'].get('label') if e['boundary']['state'] == 'shown' else None,
            'dir': e['dir']['n'], 'logo': {k: e['logo'][k] for k in ('file', 'w', 'h', 'surface')} if e['logo'] else None,
            'logoRole': e['logoRole']}
            # R9: the drawn outline's own label (display_label_th) travels with it.
            | ({'outlineTh': e['boundary']['labelTh']} if e['boundary']['state'] == 'shown' and e['boundary'].get('labelTh') else {})
            for e in estates],
        'outlines': {'type': 'FeatureCollection', 'features': [{**f, 'properties': {'i': est_index[f['properties']['id']]}} for f in factory_outlines]},
        'fid': {fid: sorted(est_index[e] for e in eids) for fid, eids in sorted(fid_estates.items())},
        # Around-estate set per outlined estate (the same set the estate demo lists): Factory keys, heaviest first.
        'around': {eid: [fids[i] for i in v] for eid, v in sorted(around_points.items())},
    }
    Path(args.factory_out).write_text(json.dumps(context, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(json.dumps(meta['counts'], ensure_ascii=False))
    for name in ['estates.json', 'boundaries.geojson', 'directory.json', 'around.json']:
        print(name, (out / name).stat().st_size)
    print('estate-context.json', Path(args.factory_out).stat().st_size)


def fids_used(directory, fids):
    used = sorted({i for rows in directory.values() for r in rows for i in r[2]})
    fids_used.map = {old: new for new, old in enumerate(used)}
    return [fids[i] for i in used]


def remap(directory, fids):
    m = fids_used.map
    return {eid: [[r[0], r[1], [m[i] for i in r[2]]] for r in rows] for eid, rows in sorted(directory.items())}


if __name__ == '__main__':
    main()
