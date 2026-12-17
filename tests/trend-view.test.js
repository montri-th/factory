/**
 * Over time (time-series plan TS-11, TS-65): the five trend files and the section that reads them.
 *   files     citymeter-trend/1 · since 0.11.0 the Department of Industrial Works' monthly lists (started April 2006,
 *             closed November 2004, to January 2026) for the country and the provinces by month, and with the districts
 *             by year · the provinces add up to the country except three documented months · missing is null, never 0 ·
 *             a year is twelve measured months · the plan's acceptance (Aug 2023 – Apr 2025: 2,430 factories started,
 *             85,449 workers) and production's months (closed equal, started within one factory, OD-T14)
 *   section   the measure and the place pick the files (a district reads years); where the data stops is said, the
 *             expansions with their own month (OD-T8); what “เลิก” counts under every chart and in every table
 *             (OD-T15); expansions never join the net; one provenance line names both sources
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {readJSON} from './helpers.js';
import {TREND_FILES, CLOSED_LINE, filesFor, grainAt, readings, trendAt, trendBlocks, trendSource, validTrend} from '../js/trend-view.js';
import {direction, seriesOf, TREND_SCHEMA} from '../js/shell/trend.js';
import {trendSection, provenance} from '../js/panel.js';

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ');
const docs = Object.fromEntries(Object.entries(TREND_FILES).map(([k, f]) => [k, readJSON(f)]));
const {flows, workers, flowsYear, workersYear, expansions} = docs;
const receipts = readJSON('data/trend/factory-trend-receipts.json');
const index = readJSON('data/area-index.json');
const provinces = doc => Object.keys(doc.areas).filter(k => k !== 'TH' && !k.includes('/'));
const districts = doc => Object.keys(doc.areas).filter(k => k.includes('/D/'));
const cell = (doc, at, p, part) => doc.areas[at].find(x => x[0] === p && (!part || x[3] === part));
const SHORT = ['2005-03', '2005-05', '2006-12'];
const measured = s => s === 'measured' || s === 'measured_zero';

test('the files: the contract, the measures, the places of each file', () => {
  for (const key of Object.keys(TREND_FILES)) assert.ok(validTrend(docs[key], key), key);
  assert.equal(flows.schema, TREND_SCHEMA);
  for (const doc of [flows, workers, flowsYear, workersYear]) {
    assert.deepEqual(doc.measure.parts.map(p => [p.id, p.th, p.en, p.sign]), [['start', 'เริ่มประกอบกิจการ', 'Started operating', 1], ['cancel', 'เลิก', 'Closed', -1]]);
    assert.equal(provinces(doc).length, 77);
    assert.match(doc.source.url, /^https:\/\/www\.diw\.go\.th\//);
    assert.ok(doc.source.file && !doc.source.endpoint, 'the department’s lists, read from the research tab’s snapshot');
    assert.match(doc.source.name, /กรมโรงงานอุตสาหกรรม/);
  }
  assert.equal(expansions.measure.parts, undefined, 'an expansion is an existing factory, never part of the net');
  assert.ok(!expansions.source.endpoint.includes('://'), 'production’s route without its host');
  assert.deepEqual([districts(flows).length, districts(workers).length], [0, 0], 'the monthly files hold the country and the provinces');
  assert.equal(districts(flowsYear).length, index.areas.id.length, 'the yearly files hold every district');
  assert.deepEqual([flows.time.grain, flowsYear.time.grain], ['month', 'year']);
  for (const doc of Object.values(docs)) for (const k of Object.keys(doc.areas)) if (k !== 'TH') assert.equal(doc.parents[k], k.includes('/') ? k.split('/')[0] : 'TH', k);
});

test('the acceptance and production’s months: 2,430 factories and 85,449 workers started, August 2023 – April 2025', () => {
  const window = p => p >= '2023-08' && p <= '2025-04';
  const sum = (doc, part) => doc.areas.TH.filter(p => p[3] === part && window(p[0])).reduce((s, p) => s + p[1], 0);
  assert.equal(sum(flows, 'start'), 2430);
  assert.equal(sum(workers, 'start'), 85449);
  assert.equal(sum(flows, 'cancel'), 1819);
  const {parity} = receipts.checks;
  assert.deepEqual([parity.cancel.months, parity.cancel.equal], [21, 21], 'closed: the same in every month');
  assert.equal(parity.start.equal + parity.start.differ.length, 21);
  assert.ok(parity.start.differ.every(d => Math.abs(d.lists - d.production) <= 1), 'started: within one factory (OD-T14)');
  assert.deepEqual(parity.start.totals.lists, parity.start.totals.production);
});

test('the provinces add up to the country, except the three months whose old closures have no district', () => {
  for (const doc of [flows, workers]) {
    for (const part of ['start', 'cancel']) {
      for (const p of doc.areas.TH.filter(x => x[3] === part && measured(x[2])).map(x => x[0])) {
        const cells = provinces(doc).map(c => cell(doc, c, p, part));
        if (!cells.every(c => measured(c[2]))) continue;
        const total = cells.reduce((s, c) => s + c[1], 0);
        const country = cell(doc, 'TH', p, part)[1];
        if (part === 'cancel' && SHORT.includes(p)) assert.ok(total < country, `${doc.measure.id} ${p}`);
        else assert.equal(total, country, `${doc.measure.id} ${part} ${p}`);
      }
    }
  }
  assert.deepEqual(receipts.checks.districtsShortOfCountry.map(d => [d.month, d.short]), [['2005-03', 1], ['2005-05', 2], ['2006-12', 1]]);
});

test('missing is never 0: lists that could not be opened, empty files and the month not yet published', () => {
  for (const doc of Object.values(docs)) for (const pts of Object.values(doc.areas)) for (const q of pts) {
    if (q[1] === 0) assert.equal(q[2], 'measured_zero');
    if (!measured(q[2])) assert.equal(q[1], null);
  }
  // the lists read on 17 Dec 2026: started to June 2026, closed to March 2026 (as the department's site holds them)
  const latest = part => flows.areas.TH.filter(p => p[3] === part && measured(p[2])).at(-1)[0];
  assert.deepEqual([latest('start'), latest('cancel')], ['2026-06', '2026-03'], 'the latest list of each kind');
  assert.deepEqual(receipts.lists.latestByKind, {start: '2026-06', cancel: '2026-03'});
  assert.equal(receipts.lists.latest, '2026-03', 'the latest month both kinds hold');
  assert.deepEqual(['2026-02', '2026-03'].map(p => cell(flows, 'TH', p, 'start')[1]), [54, 103], 'the lists that were header-only on 12 Dec 2026');
  assert.deepEqual(['2026-02', '2026-03'].map(p => cell(flows, 'TH', p, 'cancel')[1]), [55, 22]);
  for (const at of ['TH', 'KKN']) {
    assert.deepEqual(cell(flows, at, '2026-07', 'start'), ['2026-07', null, 'no_data', 'start']);
    assert.deepEqual(cell(flows, at, '2026-04', 'cancel'), ['2026-04', null, 'no_data', 'cancel']);
    assert.deepEqual(cell(flows, at, '2026-11', 'cancel'), ['2026-11', null, 'no_data', 'cancel']);
    assert.deepEqual(cell(flows, at, '2026-12', 'start'), ['2026-12', null, 'not_yet', 'start']);
  }
  assert.equal(cell(flows, 'TH', '2006-03', 'start')[2], 'no_data', 'the started lists begin in April 2006');
  assert.equal(cell(flows, 'TH', '2006-04', 'start')[2], 'measured');
  assert.equal(cell(flows, 'TH', '2004-11', 'cancel')[2], 'measured', 'the closed lists begin in November 2004');
  assert.deepEqual(['2020-02', '2020-08'].map(p => cell(flows, 'TH', p, 'cancel')[2]), ['no_data', 'no_data']);
  assert.deepEqual(receipts.lists.fileHeaderOnly.start, []);
});

test('a year is twelve measured months; a district’s years add up to its province', () => {
  const months = (doc, at, y, part) => doc.areas[at].filter(p => p[3] === part && p[0].startsWith(`${y}-`));
  for (const [doc, year] of [[flows, flowsYear], [workers, workersYear]]) {
    for (const at of ['TH', 'CBI', 'BKK']) {
      for (const y of ['2007', '2015', '2024', '2025']) {
        for (const part of ['start', 'cancel']) {
          const m = months(doc, at, y, part);
          assert.equal(m.length, 12);
          if (m.every(p => measured(p[2]))) assert.equal(cell(year, at, y, part)[1], m.reduce((s, p) => s + p[1], 0), `${year.measure.id} ${at} ${y} ${part}`);
          else assert.equal(cell(year, at, y, part)[1], null);
        }
      }
    }
  }
  assert.deepEqual(cell(flowsYear, 'TH', '2020', 'cancel'), ['2020', null, 'no_data', 'cancel'], 'a year with a missing month');
  assert.deepEqual(cell(flowsYear, 'TH', '2026', 'start'), ['2026', null, 'not_yet', 'start'], 'the year still running');
  for (const c of ['CBI', 'RYG', 'SKA']) {
    for (const y of ['2010', '2025']) {
      const ds = districts(flowsYear).filter(d => d.startsWith(`${c}/D/`));
      const total = ds.reduce((s, d) => s + cell(flowsYear, d, y, 'start')[1], 0);
      assert.equal(total, cell(flowsYear, c, y, 'start')[1], `${c} ${y}`);
    }
  }
  assert.equal(cell(flowsYear, 'SKA/D/9004', '2019', 'cancel')[2], 'no_data', 'a list row without a registration number');
});

test('readings: twenty years of months give a direction; the net is started − closed', () => {
  assert.notEqual(direction(flows, 'TH').state, 'insufficient');
  const net = seriesOf(flows, 'TH').find(p => p.period === '2025-01');
  assert.equal(net.value, cell(flows, 'TH', '2025-01', 'start')[1] - cell(flows, 'TH', '2025-01', 'cancel')[1]);
});

test('flows are read part by part: a net that changes sign never reads as a percent (P-T36)', () => {
  const at = 'RYG';   // Chon Buri until the lists of 17 Dec 2026; Rayong's net crosses zero with them
  const net = direction(flows, at, {chip: '10y'});
  assert.ok(net.base.value > 0 && net.latest.value < 0, 'Rayong’s net crosses zero over the latest 24 months');
  const html = trendBlocks(docs, at, {metric: 'count', nameOf: a => (a === 'TH' ? 'ประเทศไทย' : 'ระยอง')});
  for (const id of ['start', 'cancel']) assert.ok(html.includes(`class="trend-summary" data-part="${id}"`), id);
  const r = readings(flows, at, {chip: '10y', nameOf: a => (a === 'TH' ? 'ประเทศไทย' : 'ระยอง')});
  assert.match(text(r.summary), /ระยอง · เริ่มประกอบกิจการ: 12 เดือนล่าสุด .* ระยอง · เลิก: 12 เดือนล่าสุด /);
  assert.equal((r.badge.match(/class="trend-badge"/g) || []).length, 2, 'one badge per part');
  const pct = n => `${n < 0 ? '−' : '+'}${Math.abs(n).toFixed(1)}%`;
  assert.ok(!text(html).includes(pct(net.pct)), 'the net’s percent is not shown');
  const one = readings(expansions, at, {chip: 'all'});
  assert.ok(!one.summary.includes('data-part'), 'a file of one series reads as before');
});

test('the section: the measure and the place pick the files; where the data stops; what “เลิก” counts', () => {
  assert.deepEqual(filesFor('workers'), ['workers']);
  assert.deepEqual(filesFor('count', 'CBI'), ['flows', 'expansions']);
  assert.deepEqual(filesFor('count', 'CBI/D/2001'), ['flowsYear', 'expansions']);
  assert.deepEqual(filesFor('workers', 'CBI/D/2001'), ['workersYear']);
  assert.deepEqual([grainAt('TH'), grainAt('CBI'), grainAt('CBI/D/2001')], ['month', 'month', 'year']);
  const w = trendBlocks(docs, 'TH', {metric: 'workers'});
  assert.ok(w.includes('data-measure="factory-flow-workers"') && !w.includes('data-measure="factory-flows"'));
  assert.match(text(w), /ข้อมูลล่าสุด มี\.ค\. 2569/);
  assert.doesNotMatch(text(w), /ข้อมูลยังไม่พอ/);
  assert.equal(text(w).split(CLOSED_LINE.th).length - 1, 2, 'under the chart and in the table');
  const c = trendBlocks(docs, trendAt({province: 'CBI'}), {metric: 'count'});
  assert.ok(c.includes('data-measure="factory-flows"') && c.includes('data-measure="factory-expansions"'));
  assert.match(text(c), /ไม่นับรวมในเส้นสุทธิ/);
  assert.match(text(c), /ข้อมูลล่าสุด มี\.ค\. 2568/, 'the expansions say their own month (OD-T8; Chon Buri has no row in April 2025)');
  assert.match(text(trendBlocks(docs, 'TH', {metric: 'count'})), /ข้อมูลล่าสุด มี\.ค\. 2569 .*ข้อมูลล่าสุด เม\.ย\. 2568/);
  assert.equal(text(c).split(CLOSED_LINE.th).length - 1, 2, 'the expansions are not the lists');
  const d = trendBlocks(docs, trendAt({area: {id: '2001', province: 'CBI'}}), {metric: 'count'});
  assert.ok(d.includes('data-measure="factory-flows-year"'));
  assert.match(text(d), /ข้อมูลล่าสุด ปี 2568/);
  const en = trendBlocks(docs, 'TH', {metric: 'count', lang: 'en', nameOf: () => 'Thailand'});
  assert.match(text(en), /Latest data Mar 2026/);
  assert.ok(text(en).includes(CLOSED_LINE.en));
  assert.ok(!/[ก-๙]/.test(text(en)), 'no Thai in the English readings');
});

test('the panel: one heading named for the measure and its grain, both sources in the one provenance line', () => {
  const html = trendBlocks(docs, 'TH', {metric: 'count'});
  const source = trendSource([flows, expansions]);
  const ctx = {unit: {id: 'count'}, trend: {html, grain: 'month', source}, meta: {}};
  assert.match(text(trendSection(ctx)), /โรงงานเริ่มและเลิกรายเดือน แห่ง/);
  assert.match(text(trendSection({...ctx, unit: {id: 'workers'}, trend: {...ctx.trend, grain: 'year'}})), /คนงานของโรงงานที่เริ่มและเลิกรายปี คน/);
  assert.match(text(provenance(ctx, 'ทั่วประเทศ', {trend: source})), /รายชื่อโรงงานเริ่มและจำหน่ายทะเบียนรายเดือน กรมโรงงานอุตสาหกรรม อ่าน 17 ธ\.ค\. 2569 · ขยายกิจการ: ทะเบียนโรงงาน CityMETER production อ่าน 13 ธ\.ค\. 2569/);
  assert.doesNotMatch(trendSource([workers]), /production/, 'the workers view reads the lists alone');
  assert.match(trendSource([flows, expansions], 'en'), /^Department of Industrial Works monthly lists .* · expansions: CityMETER production factory register, read /);
  assert.equal(trendSection({unit: {id: 'workers'}, trend: null}), '');
});

test('Industrial Estate reads the same monthly file by URL for the province its source names, against the country', async () => {
  const {FLOWS_URL, provinceFlows, flowsSource, validFlows, CLOSED_LINE: IE_LINE} = await import('../industrialestate/js/trend-view.js');
  assert.equal(FLOWS_URL, `/factory/${TREND_FILES.flows}`, 'the same file at the same absolute path on both sites');
  assert.ok(validFlows(flows));
  assert.deepEqual(IE_LINE, CLOSED_LINE, 'the same words in both demos');
  const html = provinceFlows(flows, 'CBI', {nameOf: at => (at === 'TH' ? 'ประเทศไทย' : 'ชลบุรี')});
  assert.match(text(html), /ข้อมูลล่าสุด มี\.ค\. 2569/);
  assert.match(text(html), /ชลบุรี/);
  assert.equal(text(html).split(CLOSED_LINE.th).length - 1, 2);
  assert.match(flowsSource(flows), /CityMETER Factory: รายชื่อโรงงานเริ่มและจำหน่ายทะเบียนรายเดือน กรมโรงงานอุตสาหกรรม อ่าน 17 ธ\.ค\. 2569/);
});
