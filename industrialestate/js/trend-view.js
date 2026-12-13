/**
 * CityMETER Industrial Estate · factories started and closed by month in the province (time-series plan TS-11, TS-65),
 * read with the shared trend module (citymeter-shell 0.7.0, js/shell/trend.js) from CityMETER Factory's own file — the
 * same bytes, by URL, never a copy (montri-th/factory scripts/build-trend.py).
 *
 * The place is the province the estate's source names (this demo places nothing by point-in-polygon), against the
 * country. Since 1.5.0 (Factory 0.11.0, TS-65) the file is the Department of Industrial Works' monthly lists
 * (เริ่มประกอบกิจการ · จำหน่ายทะเบียน, shown as “เลิก”), April 2006 / November 2004 to January 2026: the block says where
 * the data stops and, under the chart and in the table, what “เลิก” counts (owner, OD-T15). Shown on a province and on
 * an estate, with the file's source in the view's one provenance line. The started and the closed factories are read
 * part by part (the sentence and the badge of each), the chart keeping the net line, as in CityMETER Factory: a percent
 * change of a net that changes sign says nothing (P-T36).
 */
import {summaryText, chartHtml, badgeHtml, tableHtml, chipsHtml, chipsOf, direction, periodLabel, dateLabel, isMeasured, lastMeasured, seriesOf, TREND_SCHEMA} from './shell/trend.js';

/** Factory's file, by the same absolute path on GitHub Pages (montri-th.github.io/factory/…) and citymeter.pages.dev. */
export const FLOWS_URL = '/factory/data/trend/factory-flows.json';
export const validFlows = doc => doc?.schema === TREND_SCHEMA && doc.measure?.id === 'factory-flows' && doc.areas && typeof doc.areas === 'object';
/** What “เลิก” counts (owner, OD-T15), the same words as CityMETER Factory's view. */
export const CLOSED_LINE = Object.freeze({
  th: 'เลิก = นับจากรายชื่อ “จำหน่ายทะเบียนโรงงาน” ของกรมโรงงานอุตสาหกรรม',
  en: 'Closed = counted from the Department of Industrial Works list of cancelled factory registrations',
});

const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

/** The province's block, or '' when the file has no measured month for it. */
export function provinceFlows(doc, code, {chip = '', nameOf = a => a, lang = 'th'} = {}) {
  if (!validFlows(doc) || !seriesOf(doc, code).some(p => isMeasured(p.state))) return '';
  const e = lang === 'en';
  const ids = chipsOf(doc, code);
  const c = chip && ids.includes(chip) ? chip : (ids.includes('10y') ? '10y' : 'all');
  const last = lastMeasured(seriesOf(doc, code));
  const line = `<p class="hint trend-define">${esc(e ? CLOSED_LINE.en : CLOSED_LINE.th)}</p>`;
  return `<p class="hint trend-last">${esc(e ? `Latest data ${periodLabel(last.period, lang)}` : `ข้อมูลล่าสุด ${periodLabel(last.period, lang)}`)}</p>`
    + `<div class="trend" data-schema="${TREND_SCHEMA}" data-measure="factory-flows" data-scale="${esc(doc.display?.scale || 'landometer-series-10-v8')}">`
    + `<p class="trend-question">${esc(e ? doc.display.questionEn : doc.display.question)}</p>`
    + doc.measure.parts.map(p => `<p class="trend-summary" data-part="${esc(p.id)}">${esc(summaryText({...doc, measure: {...doc.measure, th: p.th, en: p.en}}, code, {chip: c, part: p.id, lang, nameOf}))}</p>`).join('')
    + chartHtml(doc, code, {chip: c, lang, nameOf})
    + line
    + `<div class="trend-part-badges">${doc.measure.parts.map(p => `<div class="trend-part-badge" data-part="${esc(p.id)}"><span class="trend-part-name">${esc(e ? p.en : p.th)}</span>${badgeHtml(direction(doc, code, {chip: c, part: p.id}), {lang})}</div>`).join('')}</div>`
    + `<details class="trend-table-fold"><summary>${e ? 'Show as a table' : 'ดูเป็นตาราง'}</summary>${line}${tableHtml(doc, code, {chip: c, lang, nameOf})}</details>`
    + chipsHtml(doc, code, {chip: c, lang})
    + '</div>';
}

/** The file's source as one part of the view's provenance line. */
export function flowsSource(doc, lang = 'th') {
  const read = dateLabel(doc.source.retrievedAt, lang);
  return lang === 'en' ? `CityMETER Factory: Department of Industrial Works monthly lists of factories started and cancelled, read ${read}` : `CityMETER Factory: รายชื่อโรงงานเริ่มและจำหน่ายทะเบียนรายเดือน กรมโรงงานอุตสาหกรรม อ่าน ${read}`;
}
