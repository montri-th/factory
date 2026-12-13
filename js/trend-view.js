/**
 * Factory · registrations starting and closing over time (time-series plan TS-11, TS-65), read with the shared trend
 * module (citymeter-shell 0.7.0, js/shell/trend.js) the way every demo reads a series.
 *
 * Five files (scripts/build-trend.py), each its own chart:
 *   data/trend/factory-flows.json              factories that started operating (above the line) and closed (below), the
 *                                              net line started − closed, per month — the country and the provinces
 *   data/trend/factory-flow-workers.json       the workers of those factories, the same two parts, per month
 *   data/trend/factory-flows-year.json         the same two measures per year, with the districts: a district reads
 *   data/trend/factory-flow-workers-year.json  years (a month of every district would make each file some 18 MB)
 *   data/trend/factory-expansions.json         factories that expanded, bars of their own (an existing factory, never
 *                                              added to the net), still production's August 2023 – April 2025
 * Since 0.11.0 (TS-65) the started and closed factories are the Department of Industrial Works' monthly lists
 * (เริ่มประกอบกิจการ · จำหน่ายทะเบียน, shown as “เลิก”), from April 2006 and November 2004 to January 2026. The measure is
 * a contract: the panel's switch picks the files (workers → workers of the factories started and closed; registrations →
 * factories started and closed, then the expansions). Every block says where its data stops (the expansions their own
 * April 2025, owner's OD-T8), and every chart and table of the department's lists says what “เลิก” counts (OD-T15).
 * A file of started and closed factories (kind S3) is read part by part — the sentence and the badge of the started,
 * then of the closed — while the chart keeps the net line: over twenty years the net crosses zero, and a percent change
 * of a net that changes sign (−12 from 7, “−271.4%”) says nothing (found issue P-T36, for the shared module).
 * Shown on the country and province overview and on a district, each against the area above it, only without a
 * narrowing filter (the files count every registration). The view keeps its one provenance line (`trendSource`).
 */
import {summaryText, chartHtml, badgeHtml, tableHtml, chipsHtml, chipsOf, direction, periodLabel, dateLabel, isMeasured, lastMeasured, seriesOf, TREND_SCHEMA} from './shell/trend.js';

export const TREND_FILES = Object.freeze({
  flows: 'data/trend/factory-flows.json', workers: 'data/trend/factory-flow-workers.json',
  flowsYear: 'data/trend/factory-flows-year.json', workersYear: 'data/trend/factory-flow-workers-year.json',
  expansions: 'data/trend/factory-expansions.json',
});
export const TREND_IDS = Object.freeze({
  flows: 'factory-flows', workers: 'factory-flow-workers', flowsYear: 'factory-flows-year', workersYear: 'factory-flow-workers-year',
  expansions: 'factory-expansions',
});
/** The files that count the department's lists (started and closed): each carries the line that says what “เลิก” counts. */
const LISTS = new Set(['flows', 'workers', 'flowsYear', 'workersYear']);
/** What “เลิก” counts (owner, OD-T15), under every chart and in every table of the lists. */
export const CLOSED_LINE = Object.freeze({
  th: 'เลิก = นับจากรายชื่อ “จำหน่ายทะเบียนโรงงาน” ของกรมโรงงานอุตสาหกรรม',
  en: 'Closed = counted from the Department of Industrial Works list of cancelled factory registrations',
});

const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

/** The trend address of a place: TH for the country, the province code, or a district `KKN/D/4006`. */
export function trendAt({province = '', area = null} = {}) {
  if (area?.id && area.province) return `${area.province}/D/${area.id}`;
  return province || 'TH';
}

/** A file is usable when it is the contract and names the measure this view expects. */
export const validTrend = (doc, key) => doc?.schema === TREND_SCHEMA && doc.measure?.id === TREND_IDS[key] && doc.areas && typeof doc.areas === 'object';

/** The files a measure reads at a place, in order: a district reads years, the country and a province months. */
export const filesFor = (metric, at = 'TH') => {
  const year = String(at).includes('/D/');
  return metric === 'count' ? [year ? 'flowsYear' : 'flows', 'expansions'] : [year ? 'workersYear' : 'workers'];
};

/** The grain of the readings at a place, for the section heading. */
export const grainAt = at => (String(at).includes('/D/') ? 'year' : 'month');

function chipFor(doc, at, chip) {
  const ids = chipsOf(doc, at);
  if (chip && ids.includes(chip)) return chip;
  return ids.includes('10y') ? '10y' : 'all';
}

/** The parts of a file of flows (kind S3), each read on its own; null for a file of one series. */
const partsOf = doc => (doc.measure?.kind === 'S3' && Array.isArray(doc.measure.parts) ? doc.measure.parts : null);
/** The file as one part names itself: the sentence then says “เริ่มประกอบกิจการ” or “เลิก”, not the whole measure. */
const asPart = (doc, part) => ({...doc, measure: {...doc.measure, th: part.th, en: part.en}});

/** The sentences and the badges of a block: one of each, or, for flows, one of each per part (P-T36). */
export function readings(doc, at, {chip, lang = 'th', nameOf = a => a} = {}) {
  const parts = partsOf(doc);
  if (!parts) return {summary: `<p class="trend-summary">${esc(summaryText(doc, at, {chip, lang, nameOf}))}</p>`, badge: badgeHtml(direction(doc, at, {chip}), {lang})};
  const e = lang === 'en';
  return {
    summary: parts.map(p => `<p class="trend-summary" data-part="${esc(p.id)}">${esc(summaryText(asPart(doc, p), at, {chip, part: p.id, lang, nameOf}))}</p>`).join(''),
    badge: `<div class="trend-part-badges">${parts.map(p => `<div class="trend-part-badge" data-part="${esc(p.id)}"><span class="trend-part-name">${esc(e ? p.en : p.th)}</span>${badgeHtml(direction(doc, at, {chip, part: p.id}), {lang})}</div>`).join('')}</div>`,
  };
}

function block(doc, at, {chip, t, nameOf, lang, chips = true, define = false}) {
  const e = lang === 'en';
  const c = chipFor(doc, at, chip);
  const question = e ? doc.display?.questionEn : doc.display?.question;
  const line = define ? `<p class="hint trend-define">${esc(e ? CLOSED_LINE.en : CLOSED_LINE.th)}</p>` : '';
  const read = readings(doc, at, {chip: c, lang, nameOf});
  return `<div class="trend" data-schema="${TREND_SCHEMA}" data-measure="${esc(doc.measure.id)}" data-scale="${esc(doc.display?.scale || 'landometer-series-10-v8')}">`
    + (question ? `<p class="trend-question">${esc(question)}</p>` : '')
    + read.summary
    + chartHtml(doc, at, {chip: c, lang, nameOf, t})
    + line
    + read.badge
    + `<details class="trend-table-fold"><summary>${e ? 'Show as a table' : 'ดูเป็นตาราง'}</summary>${line}${tableHtml(doc, at, {chip: c, lang, nameOf})}</details>`
    + (chips ? chipsHtml(doc, at, {chip: c, lang}) : '')
    + '</div>';
}

const has = (doc, at) => seriesOf(doc, at).some(p => isMeasured(p.state));

/** “ข้อมูลล่าสุด ม.ค. 2569” (a month) or “ข้อมูลล่าสุด ปี 2568” (a year) — where the measured periods stop. */
export function lastLine(doc, at, lang = 'th') {
  const last = lastMeasured(seriesOf(doc, at));
  if (!last) return '';
  const year = /^\d{4}$/.test(last.period);
  const when = periodLabel(last.period, lang);
  return `<p class="hint trend-last">${esc(lang === 'en' ? `Latest data ${when}` : `ข้อมูลล่าสุด ${year ? 'ปี ' : ''}${when}`)}</p>`;
}

/**
 * The readings of one place for the panel's measure. Empty when no file has a measured period for the place (the
 * section is then left out, never drawn empty).
 */
export function trendBlocks(docs, at, {metric = 'workers', chip = '', t = '', nameOf = a => a, lang = 'th'} = {}) {
  const e = lang === 'en';
  const keys = filesFor(metric, at).filter(k => docs?.[k] && has(docs[k], at));
  if (!keys.length) return '';
  const first = docs[keys[0]];
  const out = [lastLine(first, at, lang), block(first, at, {chip, t, nameOf, lang, define: LISTS.has(keys[0])})];
  if (keys[1]) {
    const second = docs[keys[1]];
    out.push(`<p class="hint trend-split">${esc(e ? 'Expansions are existing factories, so they are kept out of the net above' : 'การขยายกิจการเป็นโรงงานเดิม จึงแยกไว้ ไม่นับรวมในเส้นสุทธิด้านบน')}</p>`);
    const own = lastLine(second, at, lang);
    if (own !== out[0]) out.push(own);
    out.push(block(second, at, {chip, t, nameOf, lang, chips: false, define: LISTS.has(keys[1])}));
  }
  return out.join('');
}

/**
 * The files' sources as one part of the view's provenance line, in the page's language (the day each was read): the
 * department's lists, and production's register for the expansions when they are shown. Takes the documents shown.
 */
export function trendSource(docs, lang = 'th') {
  const list = (Array.isArray(docs) ? docs : [docs]).filter(Boolean);
  const e = lang === 'en';
  const parts = [];
  const lists = list.find(d => d.measure?.id !== TREND_IDS.expansions);
  const expansions = list.find(d => d.measure?.id === TREND_IDS.expansions);
  if (lists) parts.push(e ? `Department of Industrial Works monthly lists of factories started and cancelled, read ${dateLabel(lists.source.retrievedAt, lang)}` : `รายชื่อโรงงานเริ่มและจำหน่ายทะเบียนรายเดือน กรมโรงงานอุตสาหกรรม อ่าน ${dateLabel(lists.source.retrievedAt, lang)}`);
  if (expansions) parts.push(e ? `expansions: CityMETER production factory register, read ${dateLabel(expansions.source.retrievedAt, lang)}` : `ขยายกิจการ: ทะเบียนโรงงาน CityMETER production อ่าน ${dateLabel(expansions.source.retrievedAt, lang)}`);
  return parts.join(' · ');
}
