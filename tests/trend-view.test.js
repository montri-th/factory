/**
 * Over time (time-series plan TS-11): the three trend files and the section that reads them.
 *   files     citymeter-trend/1 · provinces add up to the country in every month and part · districts placed by the
 *             crosswalk · missing is null, never 0 · not_yet after April 2025 for the country and the provinces only ·
 *             the plan's acceptance (started operating Aug 2023 – Apr 2025: 2,430 factories, 85,449 workers)
 *   section   the measure picks the file; a monthly reading of 21 months says “not enough data”; where the data stops
 *             is said; expansions never join the net; one provenance line names the files
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {readJSON} from './helpers.js';
import {TREND_FILES, filesFor, trendAt, trendBlocks, trendSource, validTrend} from '../js/trend-view.js';
import {direction, seriesOf, TREND_SCHEMA} from '../js/shell/trend.js';
import {trendSection, provenance} from '../js/panel.js';

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ');
const flows = readJSON(TREND_FILES.flows), workers = readJSON(TREND_FILES.workers), expansions = readJSON(TREND_FILES.expansions);
const docs = {flows, workers, expansions};
const provinces = doc => Object.keys(doc.areas).filter(k => k !== 'TH' && !k.includes('/'));
const cell = (doc, at, p, part) => doc.areas[at].find(x => x[0] === p && (!part || x[3] === part));

test('the files: the contract, the measures, two parts for the flows and none for the expansions', () => {
  for (const key of ['flows', 'workers', 'expansions']) assert.ok(validTrend(docs[key], key), key);
  assert.equal(flows.schema, TREND_SCHEMA);
  assert.deepEqual(flows.measure.parts.map(p => [p.id, p.th, p.sign]), [['start', 'เริ่มประกอบกิจการ', 1], ['cancel', 'เลิก', -1]]);
  assert.equal(expansions.measure.parts, undefined, 'an expansion is an existing factory, never part of the net');
  for (const doc of Object.values(docs)) {
    assert.equal(provinces(doc).length, 77);
    assert.ok(!doc.source.endpoint.includes('://'), 'the route without its host');
    for (const k of Object.keys(doc.areas)) if (k !== 'TH') assert.equal(doc.parents[k], k.includes('/') ? k.split('/')[0] : 'TH', k);
  }
});

test('the acceptance: 2,430 factories and 85,449 workers started operating, August 2023 – April 2025', () => {
  const months = flows.areas.TH.filter(p => p[3] === 'start' && p[2] === 'measured').map(p => p[0]);
  assert.deepEqual([months[0], months.at(-1), months.length], ['2023-08', '2025-04', 21]);
  const sum = (doc, part) => doc.areas.TH.filter(p => p[3] === part && p[2] === 'measured').reduce((s, p) => s + p[1], 0);
  assert.equal(sum(flows, 'start'), 2430);
  assert.equal(sum(workers, 'start'), 85449);
});

test('provinces add up to the country in every month and part; missing is never 0', () => {
  for (const doc of Object.values(docs)) {
    const parts = doc.measure.parts?.map(p => p.id) || [undefined];
    for (const part of parts) {
      for (const p of doc.areas.TH.filter(x => (!part || x[3] === part) && x[2] === 'measured').map(x => x[0])) {
        const total = provinces(doc).reduce((s, c) => s + (cell(doc, c, p, part)?.[1] ?? 0), 0);
        assert.equal(total, cell(doc, 'TH', p, part)[1], `${doc.measure.id} ${part || ''} ${p}`);
      }
    }
    for (const pts of Object.values(doc.areas)) for (const q of pts) {
      if (q[1] === 0) assert.equal(q[2], 'measured_zero');
      if (q[2] !== 'measured' && q[2] !== 'measured_zero') assert.equal(q[1], null);
    }
  }
});

test('after April 2025 the country and the provinces are not_yet; districts stop at the last measured month', () => {
  assert.deepEqual(cell(flows, 'TH', '2025-05', 'start'), ['2025-05', null, 'not_yet', 'start']);
  assert.deepEqual(cell(flows, 'KKN', '2026-11', 'cancel'), ['2026-11', null, 'not_yet', 'cancel']);
  const district = Object.keys(flows.areas).find(k => k.includes('/D/'));
  assert.equal(flows.areas[district].some(p => p[0] > '2025-04'), false);
});

test('readings: 21 months are not enough for a monthly direction; the net is started − closed', () => {
  assert.equal(direction(flows, 'TH').state, 'insufficient');
  const net = seriesOf(flows, 'TH').find(p => p.period === '2023-08');
  assert.equal(net.value, cell(flows, 'TH', '2023-08', 'start')[1] - cell(flows, 'TH', '2023-08', 'cancel')[1]);
});

test('the section: the measure picks the file, says where the data stops, keeps expansions apart', () => {
  assert.deepEqual(filesFor('workers'), ['workers']);
  assert.deepEqual(filesFor('count'), ['flows', 'expansions']);
  const w = trendBlocks(docs, 'TH', {metric: 'workers'});
  assert.ok(w.includes('data-measure="factory-flow-workers"') && !w.includes('data-measure="factory-flows"'));
  assert.match(text(w), /ข้อมูลล่าสุด เม\.ย\. 2568/);
  assert.match(text(w), /ข้อมูลยังไม่พอ/);
  const c = trendBlocks(docs, trendAt({province: 'CBI'}), {metric: 'count'});
  assert.ok(c.includes('data-measure="factory-flows"') && c.includes('data-measure="factory-expansions"'));
  assert.match(text(c), /ไม่นับรวมในเส้นสุทธิ/);
  const en = trendBlocks(docs, 'TH', {metric: 'count', lang: 'en', nameOf: () => 'Thailand'});
  assert.match(text(en), /Latest data Apr 2025/);
  assert.ok(!/[ก-๙]/.test(text(en)), 'no Thai in the English readings');
});

test('the panel: one heading named for the measure, the files’ source in the one provenance line', () => {
  const html = trendBlocks(docs, 'TH', {metric: 'count'});
  const ctx = {unit: {id: 'count'}, trend: {html, source: trendSource(flows)}, meta: {}};
  assert.match(text(trendSection(ctx)), /โรงงานเริ่มและเลิกรายเดือน แห่ง/);
  assert.match(text(provenance(ctx, 'ทั่วประเทศ', {trend: ctx.trend.source})), /ทะเบียนโรงงานรายเดือน CityMETER production อ่าน/);
  assert.equal(trendSection({unit: {id: 'workers'}, trend: null}), '');
});

test('Industrial Estate reads the same file by URL for the province its source names, against the country', async () => {
  const {FLOWS_URL, provinceFlows, flowsSource, validFlows} = await import('../industrialestate/js/trend-view.js');
  assert.equal(FLOWS_URL, `/factory/${TREND_FILES.flows}`, 'the same file at the same absolute path on both sites');
  assert.ok(validFlows(flows));
  const html = provinceFlows(flows, 'CBI', {nameOf: at => (at === 'TH' ? 'ประเทศไทย' : 'ชลบุรี')});
  assert.match(text(html), /ข้อมูลล่าสุด เม\.ย\. 2568/);
  assert.match(text(html), /ชลบุรี/);
  assert.match(flowsSource(flows), /CityMETER Factory: ทะเบียนโรงงานรายเดือน production อ่าน/);
});
