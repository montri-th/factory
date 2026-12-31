/**
 * CityMETER · Industrial Estate — the names a reader of this page may type (js/shell/finder.js lists them and opens what they name).
 * An industrial estate or zone by its name or the names it goes by; who develops it.
 */
import {decodeData} from './model.js';

export const SEARCH_KINDS = Object.freeze([{id: 'estate'}]);
export const SEARCH_HEADS = Object.freeze([['นิคมอุตสาหกรรม', 'นิคม'], ['สวนอุตสาหกรรม', 'เขตประกอบการอุตสาหกรรม', 'ชุมชนอุตสาหกรรม'], 'industrial estate']);
export const SEARCH_HINT = 'ลองชื่อนิคมอุตสาหกรรม สวนอุตสาหกรรม หรือจังหวัด';

export function* searchEntries({data, provinces}) {
  const byCode = new Map(provinces.map(p => [p.id || p.code, p]));
  for (const e of data.estates) { const p = byCode.get(e.province); yield {id: e.id, kind: 'estate', name: e.name, nameEn: e.nameEn, aka: e.aliases?.length ? e.aliases : undefined, within: [p?.name || p?.th, p?.nameEn || p?.en, e.developer].filter(Boolean), province: e.province || '', row: e}; }
}

export function searchNote(entry, {data, provinces}) {
  const e = entry.row, p = provinces.find(x => (x.id || x.code) === e.province);
  return [data.types[e.type]?.th, p?.name || p?.th].filter(Boolean).join(' · ');
}

/** The address a name opens, in the shared grammar (js/shell/url.js). */
export const searchAddress = entry => `e=estate:${encodeURIComponent(entry.id)}`;

/** The files the names come from, and how they are read, for the pictures and titles of shared links. */
export const SEARCH_FILES = Object.freeze({estates: 'data/estates.json', index: 'data/area-index.json'});
export const searchContext = f => ({data: decodeData(f.estates, f.index), provinces: f.index.provinces});
