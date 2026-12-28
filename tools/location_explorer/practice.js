'use strict';

const get = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const defaults = { effect: 1, purpose: 0.2, national: 0.2, regionalKm: 40, nationalKm: 180 };
const requestParams = new URLSearchParams();
for (const [key, fallback] of Object.entries(defaults))
  requestParams.set(key, params.get(key) || String(fallback));
const state = {
  data: null,
  mode: params.get('mode') === 'current' ? 'current' : 'entry',
  team: params.get('team') === '3' ? 3 : 1,
  selected: params.get('id') || params.get('node'),
  limit: 50,
  filtered: [],
  ranked: [],
  reference: [],
  ranks: new Map(),
  fetchId: 0,
};
const nf = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 0 });
const fmt = (n) => (Number.isFinite(n) ? nf.format(n) : '보류');
const txt = (s) =>
  String(s ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const compact = (s) =>
  String(s || '')
    .toLowerCase()
    .replace(/\s+/g, '');
const current = () => state.mode === 'current';
const groupId = (r) => r.comparison_group_id || r.market_id || r.id;
const groupClinicCount = (r) =>
  Number.isInteger(r.comparison_dental_count) ? r.comparison_dental_count : r.market_dental_count;
const sameEntryGroup = (a, b) => a && b && groupId(a) === groupId(b);
const scoreOrder = (a, b) =>
  (Number.isFinite(markValue(b)) ? markValue(b) : -Infinity) -
    (Number.isFinite(markValue(a)) ? markValue(a) : -Infinity) || a.id.localeCompare(b.id);
const markValue = (r) => (current() ? r.per_doctor : state.team === 1 ? r.one : r.three);
const perDoctor = (r) => (current() ? r.per_doctor : markValue(r) == null ? null : markValue(r) / state.team);
const sizeName = { all: '전체 기관', one: '1인 기관', two: '2인 기관', three: '3인 이상 기관' };
function sizeMatch(r, size) {
  return (
    size === 'all' ||
    (size === 'one' && r.doctors === 1) ||
    (size === 'two' && r.doctors === 2) ||
    (size === 'three' && r.doctors >= 3)
  );
}
const initialSize = params.get('size');
if (Object.hasOwn(sizeName, initialSize)) get('size').value = initialSize;
if (params.get('kind') === 'new') get('kind').value = 'new';
get('search').value = params.get('q') || '';
const floorInput = get('minClinics');
const floorParam = params.get('minClinics') || '';
let acceptedFloor =
  /^\d+$/.test(floorParam) && Number.isSafeInteger(Number(floorParam)) ? Number(floorParam) : 0;
if (acceptedFloor) floorInput.value = String(acceptedFloor);
function clinicFloor() {
  return current() ? 0 : acceptedFloor;
}
let initialProvince = params.get('province') || '';
let map, markers, selectedMarker;
if (window.L) {
  map = L.map('map', { preferCanvas: true }).fitBounds([
    [33, 125],
    [38.5, 130.5],
  ]);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '© OpenStreetMap contributors',
  }).addTo(map);
  markers = L.layerGroup().addTo(map);
  selectedMarker = L.layerGroup().addTo(map);
  map.on('moveend', drawMap);
} else {
  get('map').textContent = '배경지도 연결을 확인해 주세요. 표에서 모든 주소와 점수를 확인할 수 있습니다.';
}
let controller;
function updateURL() {
  const q = new URLSearchParams(requestParams);
  q.set('team', String(state.team));
  q.set('mode', state.mode);
  if (current() && get('size').value !== 'all') q.set('size', get('size').value);
  if (!current() && get('kind').value !== 'all') q.set('kind', get('kind').value);
  if (clinicFloor() > 0) q.set('minClinics', String(clinicFloor()));
  if (get('search').value.trim()) q.set('q', get('search').value.trim());
  if (get('province').value) q.set('province', get('province').value);
  if (state.selected) q.set('id', state.selected);
  history.replaceState(null, '', '?' + q);
  const old = new URLSearchParams(requestParams);
  old.set('model', 'wide-choice-v1');
  old.set('team', String(state.team));
  if (!current() && state.selected && !state.selected.startsWith('cp-')) old.set('node', state.selected);
  get('previous').href = '/destination.html?' + old;
}
function inputState() {
  get('entrant').setAttribute('aria-pressed', String(!current()));
  get('incumbent').setAttribute('aria-pressed', String(current()));
  get('teamControl').hidden = current();
  get('kindControl').hidden = current();
  get('minClinicsControl').hidden = current();
  get('sizeControl').hidden = !current();
  get('team').value = String(state.team);
  const effect = Number(requestParams.get('effect'));
  if (![...get('effect').options].some((o) => Number(o.value) === effect)) {
    get('effect').add(new Option(String(Math.round(effect * 100)), String(effect)));
  }
  get('effect').value = String(effect);
  get('parameterText').textContent =
    '목적진료 비중 ' +
    Math.round(Number(requestParams.get('purpose')) * 100) +
    '% · 목적진료 중 전국 비중 ' +
    Math.round(Number(requestParams.get('national')) * 100) +
    '% · 권역 ' +
    requestParams.get('regionalKm') +
    'km / 전국 ' +
    requestParams.get('nationalKm') +
    'km';
}
async function load() {
  const attempt = ++state.fetchId;
  controller?.abort();
  controller = new AbortController();
  get('retry').hidden = true;
  get('analysis').hidden = true;
  get('status').textContent = '전국 수요를 불러오는 중입니다. 첫 조회는 계산에 시간이 걸릴 수 있습니다.';
  inputState();
  try {
    const response = await fetch('/api/expanded?' + requestParams, { signal: controller.signal });
    if (!response.ok) throw Error('조회 실패 (' + response.status + ')');
    const data = await response.json();
    if (attempt !== state.fetchId) return;
    if (!Array.isArray(data.candidates) || !Array.isArray(data.clinics))
      throw Error('전국 자료 형식을 확인할 수 없습니다.');
    state.data = data;
    state.lookup = {
      entry: new Map(data.candidates.map((r) => [r.id, r])),
      current: new Map(data.clinics.map((r) => [r.id, r])),
    };
    const oldProvince = get('province').value || initialProvince;
    initialProvince = '';
    const provinces = new Set([...data.candidates, ...data.clinics].map((r) => r.province).filter(Boolean));
    get('province').innerHTML =
      '<option value="">전국</option>' +
      [...provinces]
        .sort()
        .map((p) => '<option>' + txt(p) + '</option>')
        .join('');
    get('province').value = provinces.has(oldProvince) ? oldProvince : '';
    get('analysis').hidden = false;
    if (map) map.invalidateSize();
    const unknown = state.selected && !state.lookup[state.mode].has(state.selected);
    if (unknown) state.selected = null;
    refresh();
    if (state.selected) selectRow(state.selected, true);
    get('status').textContent =
      (unknown ? '요청한 ID가 이번 자료에 없어 전국 목록을 표시합니다. ' : '') +
      '신규 후보 ' +
      fmt(data.candidates.length) +
      '곳 · 기존 치과 ' +
      fmt(data.clinics.length) +
      '곳 · 주민 환산 수요 기준';
    get('sources').textContent =
      '전국 상가정보 2026년 6월, 주민등록 2026년 9월, HIRA 의료기관 2026년 10월 13일 관측, SGIS 통계 2024년·경계 2025년. 자료 릴리스 ' +
      data.release +
      ' · 기존 치과와 신규 후보는 동일한 상권과 목적지 효과를 사용합니다. 기존 치과는 개원 진입자를 추가하기 전의 기관별 배분 결과입니다.';
  } catch (error) {
    if (attempt !== state.fetchId || error.name === 'AbortError') return;
    get('status').textContent = '전국 비교 자료를 불러오지 못했습니다. ' + error.message;
    get('retry').hidden = false;
  }
}
function refresh() {
  if (!state.data) return;
  inputState();
  state.limit = 50;
  const rows = current() ? state.data.clinics : state.data.candidates;
  state.ranked = [...rows].sort(scoreOrder);
  state.groups = new Map();
  if (!current())
    for (const r of state.ranked) {
      const id = groupId(r);
      if (!state.groups.has(id)) state.groups.set(id, []);
      state.groups.get(id).push(r);
    }
  state.groupRanks = new Map();
  let lastGroupScore,
    groupRank = 0,
    groupIndex = 0;
  for (const [id, members] of state.groups) {
    const value = markValue(members[0]);
    if (!Number.isFinite(value)) continue;
    groupIndex++;
    if (value !== lastGroupScore) groupRank = groupIndex;
    state.groupRanks.set(id, groupRank);
    lastGroupScore = value;
  }
  state.ranks = new Map();
  let previous,
    rank = 0;
  for (let i = 0; i < state.ranked.length; i++) {
    const r = state.ranked[i],
      v = markValue(r);
    if (!Number.isFinite(v)) break;
    if (previous !== v) rank = i + 1;
    state.ranks.set(r.id, rank);
    previous = v;
  }
  state.reference = state.data.clinics
    .filter(
      (r) =>
        r.doctors > 0 && Number.isFinite(r.per_doctor) && (!current() || sizeMatch(r, get('size').value)),
    )
    .sort((a, b) => a.per_doctor - b.per_doctor);
  state.referenceN = state.reference.reduce((s, r) => s + r.doctors, 0);
  filterRows();
}
function filterRows() {
  if (!state.data) return;
  const prov = get('province').value,
    q = compact(get('search').value);
  const minimum = clinicFloor();
  const matchLocation = (r) =>
    (!prov || r.province === prov) && (!q || compact([r.label, r.address].join(' ')).includes(q));
  state.conditionRanks = new Map();
  if (current()) {
    state.filtered = state.ranked.filter((r) => matchLocation(r) && sizeMatch(r, get('size').value));
    state.matchCount = state.filtered.length;
  } else {
    // Match every component address, but always rank one best actual scenario per group.
    const matches = [...state.groups.values()].filter(
      (members) =>
        members.some((r) => matchLocation(r) && (get('kind').value !== 'new' || r.supplemental)) &&
        (!minimum ||
          (Number.isInteger(groupClinicCount(members[0])) &&
            groupClinicCount(members[0]) >= minimum &&
            Number.isFinite(markValue(members[0])))),
    );
    state.filtered = matches.map((members) => members[0]);
    state.matchCount = matches.reduce((sum, members) => sum + members.length, 0);
    let previous,
      rank = 0;
    state.filtered.forEach((r, i) => {
      const score = markValue(r);
      if (!Number.isFinite(score)) return;
      if (score !== previous) rank = i + 1;
      state.conditionRanks.set(groupId(r), rank);
      previous = score;
    });
  }
  const selected = state.lookup[state.mode].get(state.selected);
  if (!state.filtered.some((r) => (current() ? r.id === state.selected : sameEntryGroup(r, selected)))) {
    state.selected = null;
  }
  state.limit = 50;
  renderTable();
  renderDetail();
  drawMap();
  updateURL();
}
function renderTable() {
  const thead = current()
    ? ['전국 1인당 순위', '기관명·주소', '치과의사 수', '기관 전체 몫', '1인당 몫']
    : [
        '조건 내 상권 순위',
        '전국 상권 순위',
        '통합 상권별 최고 입지',
        '통합 상권 기존 치과',
        '팀 전체 몫',
        '1인당 몫',
      ];
  get('head').innerHTML =
    '<tr>' +
    thead.map((s, i) => '<th' + (i >= 3 ? ' class="num"' : '') + '>' + s + '</th>').join('') +
    '</tr>';
  get('resultsTitle').textContent = current()
    ? '기존 치과의사 1인당 수요'
    : clinicFloor()
      ? '기존 치과 ' + fmt(clinicFloor()) + '곳 이상 통합 상권 순위'
      : '전국 통합 상권 개원 순위';
  get('mapTitle').textContent = current() ? '기존 치과 분포' : '통합 상권별 개원 후보 지도';
  get('count').textContent = current()
    ? '검색 결과 ' + fmt(state.filtered.length) + '곳'
    : '통합 상권 ' + fmt(state.filtered.length) + '곳 · 구성 후보점 ' + fmt(state.matchCount) + '곳';
  get('sortInfo').textContent = current()
    ? '전국 기관을 1인당 주민 환산 몫 순으로 표시합니다. 규모·지역을 선택해도 전국 순위는 유지됩니다.'
    : '최소 치과 수 0에서도 인접 상권을 통합해 한 번씩 표시합니다. 각 통합 상권은 신규 ' +
      state.team +
      '명 팀 전체 몫이 가장 큰 실제 후보점으로 비교하며, 후보별 점수를 합산하지 않습니다. 지역·주소·후보 유형 검색은 모든 구성 후보에 적용합니다. 기존 치과 수는 통합 상권에 속한 치과의원·치과병원 기관 수이며, 직선 500m 수와 다릅니다.';
  get('rows').innerHTML =
    state.filtered
      .slice(0, state.limit)
      .map((r) => {
        const members = current() ? [] : state.groups.get(groupId(r));
        const label =
          '<small>' +
          (current()
            ? txt(r.address)
            : txt(r.address || r.label) +
              ' · 후보 ' +
              fmt(members.length) +
              '곳 · 원래 상권 ' +
              fmt(
                r.comparison_market_count ?? new Set(members.map((m) => m.market_id).filter(Boolean)).size,
              ) +
              '개') +
          '</small>';
        const count = current()
          ? fmt(r.doctors) + '명'
          : Number.isInteger(groupClinicCount(r))
            ? fmt(groupClinicCount(r)) + '곳'
            : '미확인';
        const filteredRank = current() ? '' : '<td>' + fmt(state.conditionRanks.get(groupId(r))) + '</td>';
        const selected = state.lookup[state.mode].get(state.selected);
        const active = current() ? r.id === state.selected : sameEntryGroup(r, selected);
        return (
          '<tr' +
          (active ? ' class="selected"' : '') +
          '>' +
          filteredRank +
          '<td>' +
          fmt(current() ? state.ranks.get(r.id) : state.groupRanks.get(groupId(r))) +
          '</td><td><button data-row="' +
          txt(r.id) +
          '">' +
          txt(r.label) +
          '</button>' +
          label +
          '</td><td>' +
          count +
          '</td><td class="num">' +
          fmt(current() ? r.total : markValue(r)) +
          '</td><td class="num">' +
          fmt(perDoctor(r)) +
          '</td></tr>'
        );
      })
      .join('') || '<tr><td colspan="' + thead.length + '">조건에 맞는 위치가 없습니다.</td></tr>';
  get('more').hidden = state.filtered.length <= state.limit;
}
function drawMap() {
  if (!map || !state.data) return;
  markers.clearLayers();
  selectedMarker.clearLayers();
  const bounds = map.getBounds();
  const local = state.filtered.filter(
    (r) => Number.isFinite(r.lat) && Number.isFinite(r.lon) && bounds.contains([r.lat, r.lon]),
  );
  const cap = map.getZoom() < 11 ? 300 : 1200;
  for (const r of local.slice(0, cap)) {
    if (r.id === state.selected) continue;
    L.circleMarker([r.lat, r.lon], {
      radius: 4,
      weight: 1,
      color: '#fff',
      fillColor: current() ? '#4d7082' : r.supplemental ? '#815296' : '#147a6b',
      fillOpacity: 0.85,
    })
      .bindTooltip(() => txt(r.label))
      .on('click', () => selectRow(r.id, false))
      .addTo(markers);
  }
  const r = state.lookup[state.mode].get(state.selected);
  const alternatives =
    !current() && r && map.getZoom() >= 13
      ? (state.groups.get(groupId(r)) || []).filter(
          (x) => x.id !== r.id && Number.isFinite(x.lat) && Number.isFinite(x.lon),
        )
      : [];
  for (const x of alternatives) {
    L.circleMarker([x.lat, x.lon], {
      radius: 6,
      weight: 2,
      color: '#815296',
      fillColor: '#f3eafa',
      fillOpacity: 0.8,
    })
      .bindTooltip(() => txt(x.address || x.label) + ' · 같은 통합 상권 후보')
      .on('click', () => selectRow(x.id, false))
      .addTo(selectedMarker);
  }
  if (r && Number.isFinite(r.lat) && Number.isFinite(r.lon)) {
    L.circleMarker([r.lat, r.lon], {
      radius: 8,
      weight: 3,
      color: '#b85829',
      fillColor: '#fff',
      fillOpacity: 1,
    })
      .bindTooltip(() => txt(r.label))
      .addTo(selectedMarker);
  }
  get('mapCaption').textContent =
    (current()
      ? '청회색은 기존 치과입니다.'
      : '녹색·보라색 작은 점은 통합 상권 대표 후보입니다. 주황 테두리는 선택 후보점이며, 동네 단위로 확대하면 같은 통합 상권의 다른 후보를 연보라 테두리로 표시합니다. 다른 후보도 눌러 선택할 수 있습니다.') +
    (local.length > cap
      ? ' 현재 범위에서 상위 ' + fmt(cap) + '곳을 표시합니다. 확대하면 더 많은 지점을 볼 수 있습니다.'
      : ' 화면 안 ' + (current() ? '기관 ' : '통합 상권 대표 ') + fmt(local.length) + '곳.') +
    (alternatives.length ? ' 같은 통합 상권 다른 후보 ' + fmt(alternatives.length) + '곳.' : '');
}
function quartiles() {
  const cutoffs = [10, 25, 50, 75, 90];
  if (!current() || get('size').value === 'all') {
    const national = state.data.distribution?.per_doctor;
    if (national && cutoffs.every((n) => Number.isFinite(national['p' + n])))
      return cutoffs.map((n) => national['p' + n]);
  }
  let i = 0,
    count = 0;
  return cutoffs.map((n) => {
    const target = (n * state.referenceN) / 100;
    while (i < state.reference.length && count < target) count += state.reference[i++].doctors;
    return i > 0 ? state.reference[i - 1].per_doctor : null;
  });
}
function renderBench(v) {
  const size = current() ? sizeName[get('size').value] : sizeName.all;
  const dist = quartiles();
  const percentile =
    Number.isFinite(v) && state.referenceN
      ? (state.reference.reduce((s, r) => s + (r.per_doctor <= v ? r.doctors : 0), 0) * 100) /
        state.referenceN
      : null;
  const placement =
    percentile === null
      ? ''
      : percentile > 99.9
        ? '상위 0.1% 이내'
        : percentile < 0.1
          ? '하위 0.1% 이내'
          : '약 ' + percentile.toFixed(1) + '백분위';
  get('benchmark').innerHTML =
    '<h2>전국 기존 치과의사 1인당 수요 분포</h2><p class="sub">' +
    size +
    '의 의사 ' +
    fmt(state.referenceN) +
    '명 기준 · 같은 기관 의사에게 기관 평균을 적용했습니다.</p>' +
    '<div class="quartiles">' +
    ['10백분위', '25백분위', '중앙값', '75백분위', '90백분위']
      .map(
        (k, i) =>
          '<div' +
          (i === 2 ? ' class="median"' : '') +
          '><span>' +
          k +
          '</span><strong>' +
          fmt(dist[i]) +
          '</strong></div>',
      )
      .join('') +
    '</div>' +
    (percentile === null
      ? ''
      : '<div class="position-track" role="img" aria-label="선택 위치는 ' +
        percentile.toFixed(1) +
        '백분위"><i style="left:' +
        percentile +
        '%"></i></div><p class="comparison">선택한 ' +
        (current() ? '기관' : '개원 후보점 시나리오') +
        '의 1인당 몫 ' +
        fmt(v) +
        '명은 이 비교집단에서 ' +
        placement +
        '입니다.</p>');
}
function nearDistance(a, b) {
  const rad = Math.PI / 180;
  const dx = (b.lon - a.lon) * Math.cos(((a.lat + b.lat) * rad) / 2),
    dy = b.lat - a.lat;
  return 111.2 * Math.hypot(dx, dy);
}
function renderDetail() {
  const r = state.lookup[state.mode].get(state.selected);
  if (!r) {
    get('detail').innerHTML =
      '<h2>위치 상세</h2><p>' +
      (state.filtered.length
        ? '지도에서 점을 누르거나 아래 표에서 주소를 선택하세요.'
        : '검색 조건에 맞는 위치가 없습니다.') +
      '</p>';
    renderBench(null);
    return;
  }
  const v = perDoctor(r);
  const base = current() ? r.base_per_doctor : state.team === 1 ? r.base_one : r.base_three;
  const old = current() ? null : state.team === 1 ? r.original_one : r.original_three;
  const kpi = (label, value, unit = '명') =>
    '<div><span>' + label + '</span><b>' + fmt(value) + '</b><small> ' + unit + '</small></div>';
  const nearbyDistances = (current() ? state.data.candidates : state.data.clinics)
    .filter((x) => Number.isFinite(x.lat) && Number.isFinite(x.lon))
    .map((x) => ({ x, km: nearDistance(r, x) }))
    .filter((a) => a.km <= 5)
    .sort((a, b) => a.km - b.km);
  const nearbyRows = nearbyDistances.slice(0, 4);
  const nearbyExtra = current() ? [] : nearbyDistances.slice(4, 15);
  const proxTitle = current() ? '가까운 개원 후보' : '가까운 기존 치과';
  get('detail').innerHTML =
    '<h2>' +
    txt(r.label) +
    '</h2><p class="sub">' +
    txt(
      current()
        ? r.address
        : (r.address || r.label) + ' · ' + (r.supplemental ? '추가 개원 후보점' : '기존 개원 후보점'),
    ) +
    '</p>' +
    '<div class="detail-kpis">' +
    kpi(
      current() ? '기관 전체 몫' : '신규 ' + state.team + '명 전체 몫',
      current() ? r.total : markValue(r),
    ) +
    kpi('1인당 몫', v) +
    kpi(
      current() ? '치과의사' : '전국 후보점 순위',
      current() ? r.doctors : state.ranks.get(r.id),
      current() ? '명' : '위',
    ) +
    '</div>' +
    (r.pending || v == null
      ? '<p class="sub">원천 보류 또는 인력 확인이 필요한 항목은 수요 비교에서 제외합니다.</p>'
      : '') +
    (current()
      ? '<p class="comparison">목적지 효과 0에서 기존 의사 1인당 ' + fmt(base) + '명</p>'
      : '<p class="comparison">목적지 효과 0에서 신규 ' +
        state.team +
        '명 몫 ' +
        fmt(base) +
        '명' +
        (Number.isFinite(old) ? ' · 이전 모형 ' + fmt(old) + '명' : '') +
        '</p>') +
    (!current() ? groupDetail(r) : '') +
    (!current() && Number.isFinite(r.market_population) && Number.isFinite(r.effective_dentists)
      ? '<p class="sub">선택 후보의 원래 상권: ' +
        ({ new: '신설 상권', reactivated: '복원 상권', existing: '기존 상권' }[r.market_change] ||
          '연결 상권') +
        ' · 기존 치과 ' +
        (Number.isInteger(r.market_dental_count) ? fmt(r.market_dental_count) + '곳' : '미확인') +
        ' · 배분 수요 ' +
        fmt(r.market_population) +
        '명 · 배분 경쟁인력 ' +
        r.effective_dentists.toFixed(2) +
        '명</p>'
      : '') +
    (r.supplemental && Number.isFinite(r.nearby_residents)
      ? '<p class="sub">직선 500m 주변 추정 주민 ' + fmt(r.nearby_residents) + '명</p>'
      : '') +
    (Number.isFinite(r.nearby_doctors_500m) && Number.isFinite(r.nearby_clinics_500m)
      ? '<p class="comparison">' +
        (current() ? '선택 기관' : '선택 후보점') +
        ' 직선 500m 경쟁 치과 ' +
        fmt(r.nearby_clinics_500m) +
        '곳 · 치과의사 ' +
        fmt(r.nearby_doctors_500m) +
        '명' +
        (current() ? ' (선택 기관 제외)' : '') +
        '</p>'
      : '') +
    '<h3>' +
    proxTitle +
    '</h3><ul class="nearby">' +
    nearbyRows
      .map(
        ({ x, km }) =>
          '<li><button data-near="' +
          txt(x.id) +
          '">' +
          txt(x.label) +
          '</button><span>직선 ' +
          km.toFixed(2) +
          'km' +
          (current() ? '' : ' · ' + fmt(x.doctors) + '인') +
          '</span></li>',
      )
      .join('') +
    '</ul>' +
    (nearbyExtra.length
      ? '<details class="nearby-more"><summary>가까운 치과 더 보기 · 직선 5km 내 최대 15곳</summary><ul class="nearby">' +
        nearbyExtra
          .map(
            ({ x, km }) =>
              '<li><button data-near="' +
              txt(x.id) +
              '">' +
              txt(x.label) +
              '</button><span>직선 ' +
              km.toFixed(2) +
              'km · ' +
              fmt(x.doctors) +
              '인</span></li>',
          )
          .join('') +
        '</ul></details>'
      : '') +
    (nearbyRows.length ? '' : '<p class="nearby-empty">직선 5km 안에서 확인된 지점이 없습니다.</p>');
  renderBench(v);
}
function groupDetail(r) {
  const members = state.groups.get(groupId(r)) || [r],
    representative = members[0];
  const marketCount =
    r.comparison_market_count ?? new Set(members.map((m) => m.market_id).filter(Boolean)).size;
  const count = groupClinicCount(r);
  const rank = state.groupRanks.get(groupId(r));
  return (
    '<section class="group-detail"><h3>통합 상권 · ' +
    (Number.isFinite(rank) ? '전국 ' + fmt(rank) + '위' : '전국 순위 보류') +
    '</h3>' +
    '<p class="comparison">원래 상권 ' +
    fmt(marketCount) +
    '개 · 구성 후보점 ' +
    fmt(members.length) +
    '곳 · 통합 상권 기존 치과 ' +
    (Number.isInteger(count) ? fmt(count) + '곳' : '미확인') +
    '</p>' +
    (Number.isFinite(r.comparison_population) && Number.isFinite(r.comparison_effective_dentists)
      ? '<p class="comparison">통합 상권 배분 수요 ' +
        fmt(r.comparison_population) +
        '명 · 배분 경쟁인력 ' +
        r.comparison_effective_dentists.toFixed(2) +
        '명</p>'
      : '') +
    '<p class="sub">현재 ' +
    state.team +
    '명 기준 대표: ' +
    txt(representative.address || representative.label) +
    '. 아래 주소를 선택하면 해당 후보의 점수와 주변 정보를 확인합니다. 각 점수는 독립 개원 시나리오이며 합산하지 않습니다.</p>' +
    '<div class="group-candidates table-scroll"><table><thead><tr><th>구성 후보 주소</th><th class="num">1명 전체 몫</th><th class="num">3명 전체 몫</th><th class="num">원래 상권 치과</th></tr></thead><tbody>' +
    members
      .map(
        (m) =>
          '<tr' +
          (m.id === r.id ? ' class="selected"' : '') +
          '><td><button data-candidate="' +
          txt(m.id) +
          '"' +
          (m.id === r.id ? ' aria-current="true"' : '') +
          '>' +
          txt(m.address || m.label) +
          '</button><small>' +
          txt(m.label) +
          ' · ' +
          (m.supplemental ? '추가 후보' : '기존 후보') +
          (m.id === representative.id ? ' · 대표' : '') +
          '</small></td><td class="num">' +
          fmt(m.one) +
          '</td><td class="num">' +
          fmt(m.three) +
          '</td><td class="num">' +
          (Number.isInteger(m.market_dental_count) ? fmt(m.market_dental_count) + '곳' : '미확인') +
          '</td></tr>',
      )
      .join('') +
    '</tbody></table></div></section>'
  );
}
function selectRow(id, move) {
  if (!state.lookup[state.mode].has(id)) return;
  state.selected = id;
  const r = state.lookup[state.mode].get(id);
  if (map && move && Number.isFinite(r.lat) && Number.isFinite(r.lon))
    map.setView([r.lat, r.lon], 14, { animate: false });
  renderTable();
  renderDetail();
  drawMap();
  updateURL();
}
function changeMode(mode, id = null) {
  if (!state.data) return;
  state.mode = mode;
  state.selected = id;
  get('search').value = '';
  get('province').value = '';
  get('size').value = 'all';
  get('kind').value = 'all';
  if (id && mode === 'entry') {
    acceptedFloor = 0;
    floorInput.value = '';
  }
  refresh();
  if (id) selectRow(id, true);
}
get('entrant').onclick = () => changeMode('entry');
get('incumbent').onclick = () => changeMode('current');
get('team').onchange = () => {
  state.team = Number(get('team').value);
  refresh();
};
floorInput.oninput = () => {
  const value = Number(floorInput.value || 0);
  const valid = !floorInput.validity.badInput && Number.isSafeInteger(value) && value >= 0;
  floorInput.setAttribute('aria-invalid', String(!valid));
  get('clinicFloorHint').hidden = valid;
  if (valid) {
    acceptedFloor = value;
    filterRows();
  }
};
floorInput.onblur = () => {
  if (floorInput.getAttribute('aria-invalid') === 'true') {
    floorInput.value = String(acceptedFloor);
    floorInput.oninput();
  }
};
get('effect').onchange = () => {
  requestParams.set('effect', get('effect').value);
  updateURL();
  load();
};
get('size').onchange = refresh;
get('province').onchange = get('kind').onchange = get('search').oninput = filterRows;
get('rows').onclick = (e) => {
  const b = e.target.closest('button[data-row]');
  if (b) selectRow(b.dataset.row, true);
};
get('detail').onclick = (e) => {
  const candidate = e.target.closest('button[data-candidate]');
  if (candidate) {
    selectRow(candidate.dataset.candidate, true);
    return;
  }
  const b = e.target.closest('button[data-near]');
  if (b) changeMode(current() ? 'entry' : 'current', b.dataset.near);
};
get('more').onclick = () => {
  state.limit += 50;
  renderTable();
};
get('extent').onclick = () => {
  if (!map) return;
  const points = state.filtered
    .filter((r) => Number.isFinite(r.lat) && Number.isFinite(r.lon))
    .map((r) => [r.lat, r.lon]);
  if (points.length) map.fitBounds(L.latLngBounds(points), { maxZoom: 15, padding: [18, 18] });
};
get('retry').onclick = load;
load();
