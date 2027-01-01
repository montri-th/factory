/**
 * D35 in this demo's massing (owner 2026-12-13 02:17: reuse the existing 3D building approach; prefer OSM over V4 when OSM offers greater detail, and 10:56 for the whole family: “…ปรับตามที่พี่แนะนำ”): the rule and the fixtures of CityMETER · Shopping
 * Center (tests/building-units.test.js, commit 0f480e1), as CityMETER · Company 0.4.3 runs them against the family's
 * massing interface (footprints, outlines for the join, podiums).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {tileToLonLat, parseVectorTile} from '../js/shell/mvt.js';
import {shapeTile, shapeCmTile, roundingRadiusM, encloseOffsetM, indexCmBuildings, indexOsmBuildings, podiumIndex, ringDistance, PODIUM_ORDINAL_BASE, OUTLINE_ORDINAL} from '../js/massing.js';
import {chooseSource, podiumHeight, isDefaultOsmHeight, CM_GAP_M} from '../js/building-choice.js';
import {readFileSync} from 'node:fs';
const readText = path => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');
import {encodeTile, square} from './mvt-encode.js';

const T = {z: 14, x: 12767, y: 7560};
const ll = ring => ring.map(([px, py]) => tileToLonLat(px, py, T));
const bboxOf = ring => [Math.min(...ring.map(p => p[0])), Math.min(...ring.map(p => p[1])), Math.max(...ring.map(p => p[0])), Math.max(...ring.map(p => p[1]))];
const zoneRing = ll([[0, 0], [2048, 0], [2048, 4096], [0, 4096], [0, 0]]);
const ZONE = Object.freeze({id: 'unit-a', code: '04100101', name: 'เทศบาลทดสอบ', province: 'NPT', bbox: bboxOf(zoneRing), polygons: [[zoneRing]], tileType: 'MUNICIPALITY', tileUnits: [{id: 'unit-a', bbox: bboxOf(zoneRing)}]});
const focus = ll([[0, 0], [3072, 0], [3072, 4096], [0, 4096], [0, 0]]);
const r = roundingRadiusM(16), d = encloseOffsetM(r);

const osmLayer = parseVectorTile(encodeTile([{name: 'building', features: [
  {id: 201, properties: {render_height: 6, render_min_height: 0}, rings: [square(500, 500, 100), square(3500, 500, 100)]},
  {id: 202, properties: {render_height: 40, render_min_height: 0, hide_3d: true}, rings: [square(1000, 1000, 400)]},
  {id: 203, properties: {render_height: 40, render_min_height: 10}, rings: [square(1100, 1100, 100)]},
  {id: 204, properties: {render_height: 9, render_min_height: 0}, rings: [square(2500, 2500, 100)]},
]}])).layers.building;
const cmLayer = parseVectorTile(encodeTile([{name: 'building-detail', features: [
  {properties: {height_m: '12.50'}, rings: [square(520, 520, 90)]},  // c1: the same place as OSM 201 → OSM drawn
  {properties: {height_m: '30.00'}, rings: [square(1150, 1150, 120)]}, // c2: in the parts outline → left out
  {properties: {height_m: '8.00'}, rings: [square(1700, 3000, 60)]},   // c3: no OSM building near → the fallback
]}])).layers['building-detail'];

test('D35 in a CityMETER unit: every OSM building stays (none replaced), parts (LOD2) stay, the outline stays for the join', () => {
  const cm = indexCmBuildings([{tile: T, layer: cmLayer}]);
  const out = shapeTile(T, osmLayer, {regions: [focus], radiusM: r, offsetM: d, zones: [ZONE], cm});
  assert.deepEqual(out.features.map(f => f.properties.osm_id).sort(), [201, 203, 204]);
  assert.equal(out.replaced, 0, 'CityMETER never replaces an OSM building');
  assert.equal(out.hiddenIds.size, 0);
  assert.equal(out.taken.size, 1, 'c1: OSM draws it');
  assert.equal(out.partOutlines.length, 1);
  const outline = out.footprints.filter(f => f.outline);
  assert.equal(outline.length, 1, 'the hidden outline is kept for the join (building-join.js groups its parts)');
  assert.ok(outline[0].id % 2 ** 24 >= OUTLINE_ORDINAL && outline[0].id % 2 ** 24 < PODIUM_ORDINAL_BASE);
  const osm = indexOsmBuildings([{tile: T, layer: osmLayer, zones: [ZONE]}]);
  const cmOut = shapeCmTile(T, cmLayer, {regions: [focus], radiusM: r, offsetM: d, taken: out.taken, skipRings: out.partOutlines, osm});
  assert.equal(cmOut.kept, 1, 'only c3, where OSM has no building');
  assert.equal(cmOut.footprints[0].source, 'cm');
  assert.equal(cmOut.osmFirst, 1); assert.equal(cmOut.inParts, 1);
});

const octagon = [[620, 200], [680, 200], [700, 220], [700, 280], [680, 300], [620, 300], [600, 280], [600, 220], [620, 200]];
const rectT = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]];
const choiceOsm = parseVectorTile(encodeTile([{name: 'building', features: [
  {id: 301, properties: {render_height: 5, render_min_height: 0}, rings: [square(200, 200, 100)]},
  {id: 302, properties: {render_height: 5, render_min_height: 0}, rings: [octagon]},
  {id: 303, properties: {render_height: 5, render_min_height: 0}, rings: [square(1000, 200, 100)]},
  {id: 304, properties: {render_height: 6, render_min_height: 0}, rings: [square(200, 600, 300)]},
  {id: 305, properties: {render_height: 7, render_min_height: 0}, rings: [square(1000, 600, 100), square(1150, 600, 100)]},
  {id: 306, properties: {render_height: 8, render_min_height: 0}, rings: [square(1400, 200, 100)]},
]}])).layers.building;
const choiceCm = parseVectorTile(encodeTile([{name: 'building-detail', features: [
  {properties: {height_m: '10.00'}, rings: [square(200, 200, 100)]},
  {properties: {height_m: '18.00'}, rings: [square(600, 200, 100)]},
  {properties: {height_m: '12.00'}, rings: [rectT(205, 605, 345, 895)]},
  {properties: {height_m: '14.00'}, rings: [rectT(355, 605, 495, 895)]},
  {properties: {height_m: '9.00'}, rings: [rectT(990, 590, 1260, 710)]},
  {properties: {height_m: '6.00'}, rings: [square(1600, 1600, 60)]},
  {properties: {height_m: '31.00'}, rings: [square(1120, 200, 50)]},
  {properties: {height_m: '40.00'}, rings: [square(1460, 200, 100)]},
]}])).layers['building-detail'];

test('D35 OSM first: every OSM building is drawn (a default height takes the CityMETER height); CityMETER only where no OSM building stands for it or next to it — Shopping Center’s figures', () => {
  const cm = indexCmBuildings([{tile: T, layer: choiceCm}]);
  const osm = indexOsmBuildings([{tile: T, layer: choiceOsm, zones: [ZONE]}]);
  assert.equal(cm.size, 8); assert.equal(osm.size, 7);
  const out = shapeTile(T, choiceOsm, {regions: [focus], radiusM: r, offsetM: d, zones: [ZONE], cm});
  assert.deepEqual(out.features.map(f => f.properties.osm_id).sort(), [301, 302, 303, 304, 305, 305, 306]);
  assert.deepEqual(out.rules, {'osm-first': 5, 'osm-only': 2});
  const h = id => out.features.find(f => f.properties.osm_id === id).properties;
  assert.equal(h(301).render_height, 10); assert.equal(h(301).height_source, 'cm');
  assert.equal(h(302).render_height, 18); assert.equal(h(303).render_height, 5); assert.equal(h(304).render_height, 6);
  assert.equal(out.cmHeights, 2); assert.equal(out.osmFirst, 7); assert.equal(out.taken.size, 5);
  assert.equal(out.footprints.find(f => f.osmId === 301).heightSource, 'cm', 'the panel and the camera read the drawn height');
  const cmOut = shapeCmTile(T, choiceCm, {regions: [focus], radiusM: r, offsetM: d, taken: out.taken, osm});
  assert.equal(cmOut.kept, 1, 'only c6'); assert.equal(cmOut.osmFirst, 7);
  assert.deepEqual(cmOut.features.map(f => f.properties.render_height), [6]);
});

test('D35 podiums: an outline OSM gives a podium height under its towers is drawn as that podium and joined with its parts', () => {
  const layer = parseVectorTile(encodeTile([{name: 'building', features: [
    {id: 401, properties: {render_height: 22, render_min_height: 0, hide_3d: true}, rings: [square(2200, 2200, 400)]},
    {id: 402, properties: {render_height: 114, render_min_height: 0}, rings: [square(2250, 2250, 100)]},
    {id: 403, properties: {render_height: 5, render_min_height: 0}, rings: [square(2400, 2400, 150)]},
    {id: 404, properties: {render_height: 60, render_min_height: 0, hide_3d: true}, rings: [square(200, 2200, 300)]},
    {id: 405, properties: {render_height: 60, render_min_height: 0}, rings: [square(250, 2250, 100)]},
  ]}])).layers.building;
  const podiums = podiumIndex([{tile: T, layer}]);
  assert.deepEqual([...podiums], [[401, 22]]);
  const out = shapeTile(T, layer, {regions: [focus], radiusM: r, offsetM: d, podiums});
  const drawn = id => out.features.filter(f => f.properties.osm_id === id);
  assert.equal(drawn(401).length, 1); assert.equal(drawn(401)[0].properties.podium, true); assert.equal(drawn(401)[0].properties.render_height, 22);
  assert.equal(drawn(404).length, 0, 'an outline carrying its tallest part’s height is not drawn');
  assert.ok(drawn(401)[0].id % 2 ** 24 >= PODIUM_ORDINAL_BASE, 'podium ids are counted apart');
  assert.equal(out.footprints.filter(f => f.osmId === 401 && f.outline).length, 1, 'the outline stays for the join');
  assert.equal(out.footprints.filter(f => f.osmId === 401 && f.podium).length, 1, 'the podium is a drawn piece of the same building');
  const plain = shapeTile(T, layer, {regions: [focus], radiusM: r, offsetM: d});
  assert.equal(plain.features.find(f => f.properties.osm_id === 402).id, drawn(402)[0].id, 'every other building keeps its id');
});

test('D35 rule details and wiring: Shopping Center’s building-choice.js byte for byte; the update indexes both sources before shaping', () => {
  assert.equal(isDefaultOsmHeight(5, 0), true); assert.equal(isDefaultOsmHeight(7.32, 0), false);
  assert.deepEqual(chooseSource({areaM2: 30, height: 9}), {use: 'osm', take: [], height: null, rule: 'osm-only'});
  assert.equal(podiumHeight({height: 22, base: 0}, [{height: 5}, {height: 26}, {height: 114}, {height: 180}]), 22);
  assert.equal(CM_GAP_M, 20);
  assert.equal(ringDistance(square(0, 0, 10), square(20, 0, 10)), 10);
  const m = readText('js/massing.js');
  assert.match(m, /const cmIndex = drawnCm\.length \? indexCmBuildings/);
  assert.match(m, /shapeTile\(tiles\[i\], layer, \{[^}]*cm: cmIndex, podiums\}\)/);
  assert.match(m, /shapeCmTile\(q\.tile, layer, \{[^}]*taken, osm: osmIndex/);
  assert.match(m, /setCredit\(cm\.kept > 0 \|\| cmHeights > 0\)/);
});

test('a grey CityMETER building under the coloured one of the open place is not drawn: its neighbour is, and the join still finds both', () => {
  const layer = parseVectorTile(encodeTile([{name: 'building-detail', features: [
    {properties: {height_m: '8.00'}, rings: [square(1700, 3000, 60)]}, {properties: {height_m: '8.00'}, rings: [square(1950, 3000, 60)]},
  ]}])).layers['building-detail'];
  const all = shapeCmTile(T, layer, {regions: [focus], radiusM: r, offsetM: d}), out = shapeCmTile(T, layer, {regions: [focus], hosts: [ll(square(1703, 3003, 57))], radiusM: r, offsetM: d});
  assert.equal(all.features.length, 2); assert.equal(all.hosted, 0);
  assert.equal(out.features.length, 1); assert.equal(out.hosted, 1); assert.equal(out.footprints.length, 2);
  assert.ok(!out.features.some(f => f.id === all.features[0].id) && out.features[0].id === all.features[1].id, 'the one under the coloured building is the one left out');
  assert.match(readText('js/massing.js'), /shapeCmTile\(q\.tile, layer, \{regions, hosts, radiusM, offsetM/);
});
