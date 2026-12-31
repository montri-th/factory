/**
 * Province → district → subdistrict (js/sublevel.js, js/app.js, js/panel.js#renderArea). The same file in every demo whose open
 * district is one selected area; the three lines under PAGE say which demo this is.
 *
 * The page's own options (createSubLevel in js/app.js) and its own openLevel are read from js/app.js and run here on the
 * published data. tests/fixtures/subdistricts-cut.json holds two districts of the outline files CityMETER · Administrative
 * Area publishes, their rows as published.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as model from '../js/model.js';
import {buildAreaIndex, areaWord} from '../js/areas.js';
import {buildAreaModel} from '../js/map-layers.js';
import {buildAreaProfile} from '../js/profile-model.js';
import {renderArea} from '../js/panel.js';
import {buildBreadcrumb} from '../js/breadcrumb.js';
import {createSubLevel, districtOfCode, provinceOfCode} from '../js/sublevel.js';
import {createCodec, serialize} from '../js/shell/url.js';
import {SUBAREA_BASE, openedBy} from '../js/shell/subareas.js';

/* PAGE */
const DATA = 'data/factories.json', DISTRICTS = ['1047', '1103'], OPEN = ['workers', 'count'], CLOSED = [];
const profileOf = (rows, id, index, data, metric) => buildAreaProfile(rows, id, index, data.families, {metric, classes: data.classes});

const read = f => JSON.parse(readFileSync(new URL(`../${f}`, import.meta.url), 'utf8'));
const app = readFileSync(new URL('../js/app.js', import.meta.url), 'utf8');
const cut = read('tests/fixtures/subdistricts-cut.json');
const areaIndex = read('data/area-index.json');
model.setProvinces(areaIndex.provinces);
const index = buildAreaIndex(areaIndex), data = model.decodeDataset(read(DATA), index);
const scope = metric => data.rows;

/** The level as the page makes it: the options of js/app.js, with outlines of the fixture (or none, `missing`). */
function pageLevel(state, {missing = false, lang = 'th', onOutlines = () => {}} = {}) {
  const made = /const subs = createSubLevel\((\{[\s\S]*?\n\})\);/.exec(app)?.[1];
  assert.ok(made, 'the page makes its level in js/app.js');
  const fetchJSON = async url => {
    const code = url.replace(SUBAREA_BASE, '').replace('.json', '');
    if (missing || !cut[code]) throw Object.assign(new Error('not found'), {status: 404});
    return cut[code];
  };
  const said = [];
  const names = ['fetchJSON', 'outlineJSON', 'LANG', 'PAGE_LANG', 'state', 'buildAreaModel', 'hasPoint', 'onOutlines', 'partial', 'console'];
  const options = new Function(...names, `return (${made});`)(fetchJSON, fetchJSON, lang, lang, state, buildAreaModel, model.hasPoint, onOutlines, key => said.push(key), {warn() {}});
  return {subs: createSubLevel(options), options, said};
}
/** openLevel of js/app.js over a state of our own. */
function pageOpenLevel(state, subs) {
  const text = /\nfunction openLevel\(area\) \{[\s\S]*?\n\}\n/.exec(app)?.[0];
  assert.ok(text, 'openLevel stands in js/app.js');
  return new Function('state', 'subs', 'districtOfCode', `${text} return openLevel;`)(state, subs, districtOfCode);
}
const world = async (more = {}, options = {}) => {
  const state = {index, scopeRows: scope(OPEN[0]), metric: OPEN[0], selectedArea: '', selectedSub: '', subLevel: null, ...more};
  const {subs, said, options: made} = pageLevel(state, options);
  for (const d of DISTRICTS) await subs.ensure(d);
  return {state, subs, said, made, openLevel: pageOpenLevel(state, subs)};
};
const names = d => { const a = index.byId.get(d), p = model.provinceByCode(a.province); return {district: {th: `${areaWord(a.province)}${a.name}`, en: a.nameEn}, province: {th: p.th, en: p.en}}; };

test('the subdistricts and the records without one are the figure of the district, in every measure the level opens for', async () => {
  const {subs} = await world();
  for (const metric of OPEN) for (const d of DISTRICTS) {
    const rows = scope(metric), level = subs.open(d, rows, metric), page = buildAreaModel(rows, index, {metric}).byId.get(d);
    assert.ok(level && level.areas.length >= 2, `${metric} ${d}`);
    const at = level.areas.map(a => level.get(a.id));
    assert.equal(level.total, page.value || 0, `${metric} ${d}: the figure the page shows`);
    assert.equal(at.reduce((n, a) => n + a.value, 0) + level.lost.value, level.total, `${metric} ${d}: subdistricts plus not known`);
    assert.equal(at.reduce((n, a) => n + a.count, 0) + level.lost.count, page.count, `${metric} ${d}: records`);
    assert.equal(level.lost.noPoint + level.lost.outside + level.lost.conflict, level.lost.value);
    assert.equal(level.count, rows.filter(r => r.area === d).length);
    // Each subdistrict holds rows of its own district, and what the table shows of it is what it counts.
    for (const a of level.areas) { assert.equal(districtOfCode(a.id), d); assert.equal(level.rowsOf(a.id).length, level.get(a.id).count); assert.ok(level.rowsOf(a.id).every(r => r.area === d)); }
  }
});

test('nothing is a zero while a record of the district has no place, and a value nobody recorded is not one', async () => {
  const {subs} = await world();
  for (const metric of OPEN) for (const d of DISTRICTS) {
    const level = subs.open(d, scope(metric), metric);
    for (const a of level.areas.map(x => level.get(x.id))) {
      assert.ok(['measured', 'zero', 'no_data', 'unknown'].includes(a.state));
      if (a.state === 'zero') assert.equal(level.lost.count, 0);
      if (a.state === 'unknown') assert.ok(level.lost.count > 0);
      assert.equal(Boolean(a.fill), a.state === 'measured' || a.state === 'zero');
      if (a.state === 'measured') assert.match(a.fill, /^#[0-9A-Fa-f]{6}$/);
    }
  }
});

test('the list names every subdistrict once, says what has no place, and draws no figure per area', async () => {
  for (const lang of ['th', 'en']) {
    const {subs} = await world({}, {lang});
    for (const metric of OPEN) for (const d of DISTRICTS) {
      const level = subs.open(d, scope(metric), metric), html = subs.listHtml(level, {names: names(d)});
      if (!level.count) { assert.equal(html, ''); continue; }
      for (const a of level.areas) assert.equal(html.split(`data-id="${a.id}"`).length - 1, 1, `${a.id} in ${metric}`);
      assert.equal(/ไม่ระบุ(แขวง|ตำบล)|Subdistrict not known/.test(html), level.lost.count > 0);
      assert.doesNotMatch(html, /ตร\.กม\.|km²|undefined|NaN|null/);
      if (lang === 'en') assert.doesNotMatch(html.replace(/<(\w+)[^>]* lang="th"[^>]*>[^<]*<\/\1>/g, ''), /[ก-๙]/);
    }
  }
});

test('an address with a subdistrict opens it; one with a code no outline holds opens its district', async () => {
  const levels = /levels: (\[[^\]]*\]), place: (\{[^}]*\})/.exec(app);
  assert.ok(levels, 'the levels of the address stand in js/app.js');
  const codec = createCodec({dataset: 'x', levels: new Function(`return ${levels[1]}`)(), place: new Function(`return ${levels[2]}`)(), provinceOf: (code, kind) => (kind === 'S' ? provinceOfCode(code) : index.byId.get(code)?.province || '')});
  const {state, subs, openLevel} = await world();
  for (const d of DISTRICTS) {
    const province = provinceOfCode(d), code = subs.open(d, state.scopeRows, state.metric).areas[0].id;
    const own = codec.decode(`?d=x&at=${province}/S/${code}`).own;
    assert.equal(own.get('sub'), code);
    assert.equal(serialize(codec.encode(new URLSearchParams({area: d, sub: code}))), `d=x&at=${province}/S/${code}`);
    Object.assign(state, {selectedArea: d, selectedSub: code}); state.fell = false; openLevel(index.byId.get(d));
    assert.deepEqual([state.selectedSub, state.fell, state.subLevel.district], [code, false, d]);
    const crumbs = buildBreadcrumb({area: index.byId.get(d), sub: subs.crumb(code)});
    assert.deepEqual(crumbs.map(c => c.level), ['country', 'province', 'area', 'sub']);
    assert.match(crumbs.at(-1).label, province === 'BKK' ? /^แขวง/ : /^ตำบล/);
    assert.ok(crumbs.at(-1).href.includes(`/${province}/S/${code}`));
    // No outline holds the code 99 of a district.
    Object.assign(state, {selectedArea: d, selectedSub: `${d}99`}); state.fell = false; openLevel(index.byId.get(d));
    assert.deepEqual([state.selectedSub, state.fell, state.subLevel.district], ['', true, d]);
    assert.deepEqual(openedBy({province, kind: 'S', code: `${d}99`}, subs.store), {province, district: d, sub: ''});
  }
});

test('without the outlines, and under a measure the level cannot carry, the page stays at the district', async () => {
  const [d] = DISTRICTS, off = await world({}, {missing: true}), asked = off.said.length;
  assert.deepEqual([...new Set(off.said)], ['subareas']);
  assert.match(app, /^ {2}'subareas': \[/m, 'the page has words for the part that is missing');
  Object.assign(off.state, {selectedArea: d, selectedSub: `${d}01`}); off.openLevel(index.byId.get(d));
  // The page asks once more for the district it opens, says so when that fails too, and does not ask on every update.
  await new Promise(resolve => setTimeout(resolve, 0));
  for (let i = 0; i < 3; i++) { off.state.selectedSub = i ? '' : `${d}01`; off.openLevel(index.byId.get(d)); await new Promise(resolve => setTimeout(resolve, 0)); }
  assert.deepEqual([off.state.selectedSub, off.state.subLevel], ['', null]);
  assert.ok(off.said.length <= asked + 1, `asked ${off.said.length - asked} times more`);
  const {state, subs, openLevel} = await world();
  for (const metric of CLOSED) {
    Object.assign(state, {metric, selectedArea: d, selectedSub: `${d}01`}); openLevel(index.byId.get(d));
    assert.deepEqual([state.selectedSub, state.subLevel, subs.holds(`${d}01`, metric)], ['', null, false], metric);
  }
});

test('an open subdistrict reads like its district: its own head, its rank in the district, one line of source and boundary', async () => {
  const {subs} = await world(), metric = OPEN[0];
  for (const d of DISTRICTS) {
    const level = subs.open(d, scope(metric), metric), top = [...level.areas].sort((a, b) => level.get(b.id).value - level.get(a.id).value)[0], n = names(d);
    const p = profileOf(level.rows, top.id, level.index, data, metric), word = subs.word(level);
    assert.equal(p.value, level.get(top.id).value); assert.equal(p.count, level.get(top.id).count);
    const html = renderArea({...p, words: {...p.words, area: word}, rank: null, sub: subs.view(level, top.id, {names: n})}, () => '', {meta: data.meta, unit: model.unitWords(metric), index, groups: data.groups});
    assert.ok(html.includes(`<h2>${word}${top.name}</h2>`));
    assert.ok(html.includes(`data-action="select-area" data-id="${d}">${n.district.th}</button>`));
    assert.doesNotMatch(html, /ทั่วประเทศ|undefined|NaN/);
    assert.ok(html.includes(`/S/${top.id}`), 'the link to CityMETER names the subdistrict');
    assert.equal(html.split('data-prov="boundary"').length - 1, 1);
    assert.ok(html.includes(`${word}${top.name} ${n.district.th} ${n.province.th}`), 'the boundary names all three levels');
  }
});
