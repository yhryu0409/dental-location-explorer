'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(__dirname + '/practice.html', 'utf8');
const source = fs.readFileSync(__dirname + '/practice.js', 'utf8');
const common = {
  lat: 35,
  lon: 129,
  province: '경상남도',
  base_one: 70,
  base_three: 150,
  market_population: 1000,
  effective_dentists: 2,
  comparison_population: 3000,
  comparison_effective_dentists: 5,
  nearby_clinics_500m: 3,
  nearby_doctors_500m: 6,
};
const candidates = [
  {
    ...common,
    id: 'demo-west',
    label: '길 건너 원후보',
    address: '가상로 100',
    one: 90,
    three: 250,
    market_id: 'm1',
    market_dental_count: 2,
    comparison_group_id: 'combined',
    comparison_market_count: 2,
    comparison_dental_count: 5,
  },
  {
    ...common,
    id: 'cp-best',
    label: '통합 대표',
    address: '가상로 120',
    one: 100,
    three: 200,
    supplemental: true,
    market_id: 'm2',
    market_dental_count: 3,
    comparison_group_id: 'combined',
    comparison_market_count: 2,
    comparison_dental_count: 5,
  },
  {
    ...common,
    id: 'a-tied',
    label: '독립 상권',
    address: '서울로 1',
    province: '서울특별시',
    one: 100,
    three: 180,
    market_id: 'm3',
    market_dental_count: 4,
    comparison_group_id: 'other',
    comparison_market_count: 1,
    comparison_dental_count: 4,
  },
  {
    ...common,
    id: 'pending',
    label: '보류 후보',
    address: '미상로 1',
    one: null,
    three: null,
    market_id: 'm4',
    market_dental_count: 0,
    comparison_group_id: 'pending',
    comparison_market_count: 1,
    comparison_dental_count: 0,
  },
];
const clinics = [
  { id: 'clinic-zero', label: '수요 0 치과', address: '제로로', doctors: 1, total: 0, per_doctor: 0 },
  {
    id: 'clinic-null',
    label: '보류 치과',
    address: '보류로',
    doctors: null,
    total: null,
    per_doctor: null,
    pending: true,
  },
];
async function page(search = '') {
  const elements = Object.fromEntries(
    [...html.matchAll(/id="([^"]+)"/g)].map((x) => [
      x[1],
      {
        value: '',
        innerHTML: '',
        textContent: '',
        hidden: false,
        attrs: {},
        validity: { badInput: false },
        setAttribute(k, v) {
          this.attrs[k] = v;
        },
        getAttribute(k) {
          return this.attrs[k];
        },
      },
    ]),
  );
  elements.size.value = elements.kind.value = 'all';
  elements.effect.options = [1, 0.75, 0.5, 0.25, 0].map((value) => ({ value: String(value) }));
  elements.effect.add = (o) => elements.effect.options.push(o);
  const location = { search },
    history = {
      replaceState(a, b, url) {
        location.url = url;
      },
    };
  const context = vm.createContext({
    document: { getElementById: (id) => elements[id] },
    window: {},
    URLSearchParams,
    AbortController,
    Intl,
    location,
    history,
    Option: function (text, value) {
      this.text = text;
      this.value = value;
    },
    fetch: async () => ({ ok: true, json: async () => ({ candidates, clinics, release: 'fixture' }) }),
  });
  vm.runInContext(source, context);
  for (let i = 0; i < 4; i++) await new Promise((resolve) => setImmediate(resolve));
  assert.equal(elements.retry.hidden, true, elements.status.textContent);
  const read = (expression) => vm.runInContext(expression, context);
  const ids = () => Array.from(read('state.filtered.map(r=>r.id)'));
  return { elements, location, read, ids };
}
(async () => {
  const p = await page('?id=demo-west');
  assert.deepEqual(
    p.ids(),
    ['a-tied', 'cp-best', 'pending'],
    'N=0 groups across original market boundaries, preserves missing scores',
  );
  assert.equal(p.read('state.selected'), 'demo-west', 'nonrepresentative deep link preserved');
  assert.match(p.location.url, /id=demo-west/);
  assert.match(p.elements.detail.innerHTML, /data-candidate="cp-best"/);
  assert.match(p.elements.detail.innerHTML, /data-candidate="demo-west"/);
  assert.match(p.elements.detail.innerHTML, /통합 상권 기존 치과 5곳/);
  assert.match(p.elements.detail.innerHTML, /선택 후보점 직선 500m 경쟁 치과 3곳/);
  assert.match(p.elements.detail.innerHTML, /통합 상권 배분 수요 3,000명/);
  assert.equal(p.read('state.groupRanks.get("combined")'), 1, 'equal actual maxima receive same rank');
  assert.equal(p.read('state.groupRanks.get("other")'), 1);
  p.elements.minClinics.value = '5';
  p.elements.minClinics.oninput();
  assert.deepEqual(
    p.ids(),
    ['cp-best'],
    'N applies to combined five institutions, not component two or three',
  );
  assert.equal(p.read('state.selected'), 'demo-west');
  p.elements.search.value = '가상로100';
  p.elements.search.oninput();
  assert.deepEqual(p.ids(), ['cp-best'], 'nonrepresentative address finds whole group');
  p.elements.team.value = '3';
  p.elements.team.onchange();
  assert.deepEqual(p.ids(), ['demo-west'], 'team switch chooses highest actual three-person scenario');
  assert.equal(p.read('markValue(state.filtered[0])'), 250, 'scores are not summed');
  p.elements.detail.onclick({
    target: {
      closest(selector) {
        return selector === 'button[data-candidate]' ? { dataset: { candidate: 'cp-best' } } : null;
      },
    },
  });
  assert.equal(p.read('state.selected'), 'cp-best');
  assert.match(p.location.url, /id=cp-best/);
  p.elements.minClinics.value = '0';
  p.elements.minClinics.oninput();
  p.elements.search.value = '';
  p.elements.search.oninput();
  assert.equal(p.ids().length, 3);
  p.elements.minClinics.value = '-1';
  p.elements.minClinics.oninput();
  assert.equal(p.elements.minClinics.getAttribute('aria-invalid'), 'true');
  assert.equal(p.ids().length, 3);
  p.elements.incumbent.onclick();
  assert.deepEqual(p.ids(), ['clinic-zero', 'clinic-null']);
  assert.match(p.elements.rows.innerHTML, /수요 0 치과/);
  assert.match(p.elements.rows.innerHTML, />0<\/td>/);
  assert.match(p.elements.rows.innerHTML, /보류/);
  assert.equal(p.read('state.ranks.get("clinic-zero")'), 1);
  assert.equal(p.read('state.ranks.has("clinic-null")'), false);
  const cp = await page('?id=cp-best&team=3&minClinics=5');
  assert.equal(cp.read('state.selected'), 'cp-best');
  assert.deepEqual(cp.ids(), ['demo-west']);
  console.log(
    'practice UI: combined default/N filter, actual-score representatives/ties, member search/deep links/selections, pooled labels, incumbent zero/missing scores passed',
  );
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
