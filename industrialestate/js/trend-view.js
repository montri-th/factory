/**
 * CityMETER Industrial Estate · factories started and closed by month in the province (time-series plan TS-11), read
 * with the shared trend module (citymeter-shell 0.7.0, js/shell/trend.js) from CityMETER Factory's own file — the same
 * bytes, by URL, never a copy (montri-th/factory scripts/build-trend.py).
 *
 * The place is the province the estate's source names (this demo places nothing by point-in-polygon), against the
 * country. Production holds August 2023 to April 2025: the block says where the data stops, and a monthly direction
 * needs 24 months, so it reads “ข้อมูลยังไม่พอ”. Shown on a province and on an estate, with the file's source in the
 * view's one provenance line.
 */
import {summaryText, chartHtml, badgeHtml, tableHtml, chipsHtml, chipsOf, direction, periodLabel, dateLabel, isMeasured, lastMeasured, seriesOf, TREND_SCHEMA} from './shell/trend.js';

/** Factory's file, by the same absolute path on GitHub Pages (montri-th.github.io/factory/…) and citymeter.pages.dev. */
export const FLOWS_URL = '/factory/data/trend/factory-flows.json';
export const validFlows = doc => doc?.schema === TREND_SCHEMA && doc.measure?.id === 'factory-flows' && doc.areas && typeof doc.areas === 'object';

const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

/** The province's block, or '' when the file has no measured month for it. */
export function provinceFlows(doc, code, {chip = '', nameOf = a => a, lang = 'th'} = {}) {
  if (!validFlows(doc) || !seriesOf(doc, code).some(p => isMeasured(p.state))) return '';
  const e = lang === 'en';
  const ids = chipsOf(doc, code);
  const c = chip && ids.includes(chip) ? chip : (ids.includes('10y') ? '10y' : 'all');
  const last = lastMeasured(seriesOf(doc, code));
  return `<p class="hint trend-last">${esc(e ? `Latest data ${periodLabel(last.period, lang)}` : `ข้อมูลล่าสุด ${periodLabel(last.period, lang)}`)}</p>`
    + `<div class="trend" data-schema="${TREND_SCHEMA}" data-measure="factory-flows" data-scale="${esc(doc.display?.scale || 'landometer-series-10-v8')}">`
    + `<p class="trend-question">${esc(e ? doc.display.questionEn : doc.display.question)}</p>`
    + `<p class="trend-summary">${esc(summaryText(doc, code, {chip: c, lang, nameOf}))}</p>`
    + chartHtml(doc, code, {chip: c, lang, nameOf})
    + badgeHtml(direction(doc, code, {chip: c}), {lang})
    + `<details class="trend-table-fold"><summary>${e ? 'Show as a table' : 'ดูเป็นตาราง'}</summary>${tableHtml(doc, code, {chip: c, lang, nameOf})}</details>`
    + chipsHtml(doc, code, {chip: c, lang})
    + '</div>';
}

/** The file's source as one part of the view's provenance line. */
export function flowsSource(doc, lang = 'th') {
  const read = dateLabel(doc.source.retrievedAt, lang);
  return lang === 'en' ? `CityMETER Factory: production factory register by month, read ${read}` : `CityMETER Factory: ทะเบียนโรงงานรายเดือน production อ่าน ${read}`;
}
