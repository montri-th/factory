/** OpenStreetMap's buildings do not wait for CityMETER's (js/massing.js, js/shell/building-units.js inTime). */
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {tileToLonLat} from '../js/shell/mvt.js';
import {installMassing} from '../js/massing.js';
import {CM_WAIT_MS} from '../js/shell/building-units.js';

const tile = {z: 14, x: 12767, y: 7560}, at = (px, py) => tileToLonLat(px, py, tile);
const region = [[0, 0], [2048, 0], [2048, 4096], [0, 4096], [0, 0]].map(([x, y]) => at(x, y)), [w, n] = at(-200, -200), [e, s] = at(4300, 4300);
const zone = {id: 'u', code: 'u', name: 'u', province: 'BKK', bbox: [w, s, e, n], polygons: [[[[w, s], [e, s], [e, n], [w, n], [w, s]]]], tileType: 'SUBDISTRICT', tileUnits: [{id: 't', bbox: [w, s, e, n]}]};
/** Minimal MapLibre stand-in. */
function fakeMap() {
  const layers = new Map(), sources = new Map([['openmaptiles', {}]]), data = {};
  return {data, getLayer: id => layers.get(id), getSource: id => sources.get(id), addLayer: def => layers.set(def.id, def), addSource: id => sources.set(id, {setData: d => { data[id] = d; }}),
    removeLayer: id => layers.delete(id), removeSource: id => sources.delete(id), setLayerZoomRange() {}, setFilter() {}, setLayoutProperty() {}, setPaintProperty() {}, getZoom: () => 15.5, getPitch: () => 60, getCenter: () => ({toArray: () => at(1000, 2000)}),
    on() {}, off() {}, once() {}, project: () => ({x: 0, y: 0}), querySourceFeatures: () => [], setFeatureState() {}, removeFeatureState() {}};
}

test('a CityMETER tile that is late does not hold the picture: OpenStreetMap is drawn in time, and the pass runs once more when the tile is there', async () => {
  const bytes = readFileSync(new URL('./fixtures/mvt-sample.pbf', import.meta.url)), map = fakeMap(), results = [];
  let come, asked = 0;
  const late = new Promise(resolve => { come = resolve; });
  const massing = installMassing(map, {beforeId: null, colors: {quiet: '#ECEDE8', focus: '#D9D7CD'}, tileUrl: t => `osm/${t.z}/${t.x}/${t.y}`, cmTileUrl: (t, unit) => `cm/${t.z}/${t.x}/${t.y}/${unit.id}`,
    fetchImpl: async url => (String(url).startsWith('cm/') ? (asked++, late) : {ok: true, arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)}), onResult: r => results.push(r)});
  const began = Date.now(), first = await massing.update({regions: [region], hosts: [], zoom: 15.5, enabled: true, city: true, latitude: 13.75, zones: [zone]});
  assert.ok(asked > 0, 'CityMETER was asked'); assert.ok(Date.now() - began < CM_WAIT_MS + 2000, 'the picture came in time');
  assert.ok(first.features >= 1 && first.cm.failed === first.cm.requests && first.cm.kept === 0, 'drawn from OpenStreetMap meanwhile');
  come({ok: true, arrayBuffer: async () => new ArrayBuffer(0)});
  for (let i = 0; i < 60 && results.length < 2; i++) await new Promise(resolve => setTimeout(resolve, 20));
  assert.equal(results.length, 2, 'once more, not again and again'); assert.equal(results[1].cm.failed, 0);
  massing.dispose();
});

test('Industrial Estate, the page inside this repository, does the same', () => {
  const code = readFileSync(new URL('../industrialestate/js/massing.js', import.meta.url), 'utf8');
  assert.match(code, /inTime\(plan\.requests\.map\(q => loadCmTile\(q\)/); assert.match(code, /if \(late\) rest\.then\(/);
});
