/**
 * Factory · registrations starting and closing by month (time-series plan TS-11), read with the shared trend module
 * (citymeter-shell 0.7.0, js/shell/trend.js) the way every demo reads a series.
 *
 * Three files (scripts/build-trend.py), each its own chart:
 *   data/trend/factory-flows.json         factories that started operating (above the line) and closed (below), the
 *                                         net line started − closed — the registrations measure
 *   data/trend/factory-flow-workers.json  the workers of those factories, the same two parts — the workers measure
 *   data/trend/factory-expansions.json    factories that expanded, bars of their own (an existing factory, never added
 *                                         to the net) — the registrations measure
 * The measure is a contract: the panel's switch picks the file (workers → workers of the factories started and closed;
 * registrations → factories started and closed, then the expansions). Production holds August 2023 to April 2025, so a
 * monthly reading needs 24 months and says “ข้อมูลยังไม่พอ”, and every block says where the data stops.
 * Shown on the country and province overview and on a district, each against the area above it, only without a
 * narrowing filter (the files count every registration). The view keeps its one provenance line (`trendSource`).
 */
import {summaryText, chartHtml, badgeHtml, tableHtml, chipsHtml, chipsOf, direction, periodLabel, dateLabel, isMeasured, lastMeasured, seriesOf, TREND_SCHEMA} from './shell/trend.js';

export const TREND_FILES = Object.freeze({flows: 'data/trend/factory-flows.json', workers: 'data/trend/factory-flow-workers.json', expansions: 'data/trend/factory-expansions.json'});
export const TREND_IDS = Object.freeze({flows: 'factory-flows', workers: 'factory-flow-workers', expansions: 'factory-expansions'});

const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

/** The trend address of a place: TH for the country, the province code, or a district `KKN/D/4006`. */
export function trendAt({province = '', area = null} = {}) {
  if (area?.id && area.province) return `${area.province}/D/${area.id}`;
  return province || 'TH';
}

/** A file is usable when it is the contract and names the measure this view expects. */
export const validTrend = (doc, key) => doc?.schema === TREND_SCHEMA && doc.measure?.id === TREND_IDS[key] && doc.areas && typeof doc.areas === 'object';

/** The files a measure reads, in order. */
export const filesFor = metric => (metric === 'count' ? ['flows', 'expansions'] : ['workers']);

function chipFor(doc, at, chip) {
  const ids = chipsOf(doc, at);
  if (chip && ids.includes(chip)) return chip;
  return ids.includes('10y') ? '10y' : 'all';
}

function block(doc, at, {chip, t, nameOf, lang, chips = true}) {
  const e = lang === 'en';
  const c = chipFor(doc, at, chip);
  const question = e ? doc.display?.questionEn : doc.display?.question;
  return `<div class="trend" data-schema="${TREND_SCHEMA}" data-measure="${esc(doc.measure.id)}" data-scale="${esc(doc.display?.scale || 'landometer-series-10-v8')}">`
    + (question ? `<p class="trend-question">${esc(question)}</p>` : '')
    + `<p class="trend-summary">${esc(summaryText(doc, at, {chip: c, lang, nameOf}))}</p>`
    + chartHtml(doc, at, {chip: c, lang, nameOf, t})
    + badgeHtml(direction(doc, at, {chip: c}), {lang})
    + `<details class="trend-table-fold"><summary>${e ? 'Show as a table' : 'ดูเป็นตาราง'}</summary>${tableHtml(doc, at, {chip: c, lang, nameOf})}</details>`
    + (chips ? chipsHtml(doc, at, {chip: c, lang}) : '')
    + '</div>';
}

const has = (doc, at) => seriesOf(doc, at).some(p => isMeasured(p.state));

/** “ข้อมูลล่าสุด เม.ย. 2568” — where the measured months stop, said once above the charts. */
export function lastLine(doc, at, lang = 'th') {
  const last = lastMeasured(seriesOf(doc, at));
  if (!last) return '';
  return `<p class="hint trend-last">${esc(lang === 'en' ? `Latest data ${periodLabel(last.period, lang)}` : `ข้อมูลล่าสุด ${periodLabel(last.period, lang)}`)}</p>`;
}

/**
 * The readings of one place for the panel's measure. Empty when no file has a measured month for the place (the section
 * is then left out, never drawn empty).
 */
export function trendBlocks(docs, at, {metric = 'workers', chip = '', t = '', nameOf = a => a, lang = 'th'} = {}) {
  const e = lang === 'en';
  const keys = filesFor(metric).filter(k => docs?.[k] && has(docs[k], at));
  if (!keys.length) return '';
  const first = docs[keys[0]];
  const out = [lastLine(first, at, lang), block(first, at, {chip, t, nameOf, lang})];
  if (keys[1]) {
    out.push(`<p class="hint trend-split">${esc(e ? 'Expansions are existing factories, so they are kept out of the net above' : 'การขยายกิจการเป็นโรงงานเดิม จึงแยกไว้ ไม่นับรวมในเส้นสุทธิด้านบน')}</p>`);
    out.push(block(docs[keys[1]], at, {chip, t, nameOf, lang, chips: false}));
  }
  return out.join('');
}

/** The files' source as one part of the view's provenance line, in the page's language (the date they were read). */
export function trendSource(doc, lang = 'th') {
  const read = dateLabel(doc.source.retrievedAt, lang);
  return lang === 'en' ? `CityMETER production factory register by month, read ${read}` : `ทะเบียนโรงงานรายเดือน CityMETER production อ่าน ${read}`;
}
