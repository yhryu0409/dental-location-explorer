/* Map-only, unranked alternatives in the currently visible neighbourhood. */
window.attachSupplementaryPoints = function attachSupplementaryPoints(
  map,
  toggle,
  status,
  escape,
  format,
  expandedLink,
) {
  const layer = L.layerGroup().addTo(map);
  const icon = L.divIcon({ className: 'supplement-site-icon', iconSize: [14, 14], iconAnchor: [7, 7] });
  const purposes = {
    grocery: '식료품·편의',
    health_retail: '안경·약국',
    laundry: '세탁',
    personal_care: '미용',
    stationery: '문구',
    bakery: '제과',
  };
  let pending;
  let timer;
  let jumpTo;
  let searchRequest;
  const input = document.getElementById('supplementAddress');
  const matches = document.getElementById('supplementMatches');
  const searchStatus = document.getElementById('supplementSearchStatus');
  function find(point) {
    input.dataset.focused = point.id;
    jumpTo = point.id;
    if (!toggle.checked) toggle.click();
    map.setView([point.lat, point.lon], 15, { animate: false });
    refresh();
    map.getContainer().scrollIntoView({ block: 'center' });
  }
  document.getElementById('supplementSearchForm').onsubmit = async (event) => {
    event.preventDefault();
    searchRequest?.abort();
    matches.replaceChildren();
    const query = input.value.trim();
    if (query.replace(/\s/g, '').length < 2) {
      searchStatus.textContent = '주소를 두 글자 이상 입력해 주세요.';
      return;
    }
    const request = new AbortController();
    searchRequest = request;
    searchStatus.textContent = '주소 검색 중…';
    try {
      const response = await fetch('/api/supplementary-points?' + new URLSearchParams({ query }), {
        signal: request.signal,
      });
      if (!response.ok) throw new Error('주소 검색에 실패했습니다. 다시 시도해 주세요.');
      const { points, count } = await response.json();
      if (request.signal.aborted) return;
      searchStatus.textContent =
        count > points.length
          ? '검색 결과 ' + count + '곳 중 ' + points.length + '곳 표시'
          : '검색 결과 ' + count + '곳';
      for (const p of points) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = p.label;
        button.onclick = () => find(p);
        matches.appendChild(button);
      }
    } catch (error) {
      if (!request.signal.aborted) searchStatus.textContent = error.message;
    }
  };
  input.oninput = () => {
    searchRequest?.abort();
    matches.replaceChildren();
    searchStatus.textContent = '';
  };
  function refresh() {
    clearTimeout(timer);
    pending?.abort();
    layer.clearLayers();
    if (!toggle.checked) {
      status.textContent = '';
      return;
    }
    if (map.getZoom() < 11) {
      status.textContent = '동네를 확대하면 보조 후보점이 표시됩니다.';
      return;
    }
    status.textContent = '이 화면의 보조 후보점을 불러오는 중…';
    timer = setTimeout(loadVisible, 120);
  }
  async function loadVisible() {
    const request = new AbortController();
    pending = request;
    const bounds = map.getBounds().toBBoxString();
    try {
      const response = await fetch('/api/supplementary-points?' + new URLSearchParams({ bounds }), {
        signal: request.signal,
      });
      if (!response.ok) throw new Error('보조 후보점 자료를 불러오지 못했습니다.');
      const { points, count } = await response.json();
      if (request.signal.aborted) return;
      if (count > points.length) {
        status.textContent = '보조 후보점 ' + format(count, 0) + '곳이 있습니다. 지도를 확대해 주세요.';
        return;
      }
      for (const p of points) {
        const marker = L.marker([p.lat, p.lon], {
          icon,
          title: p.label,
          alt: '보조 후보점 ' + p.label,
          zIndexOffset: 120,
        });
        marker.bindTooltip(() => escape(p.label));
        marker.bindPopup(
          () => {
            return (
              '<div class="supplement-site-popup"><strong>' +
              escape(p.label) +
              '</strong><br>' +
              '<a href="' +
              escape(expandedLink(p.id)) +
              '">이 위치의 재산정 수요·순위 보기 →</a><br>' +
              '방문형 점포 ' +
              format(p.stores, 0) +
              '곳 · 생활 비음식 ' +
              format(p.daily, 0) +
              '곳<br>' +
              '생활 업종 ' +
              p.purposes.map((code) => escape(purposes[code] ?? code)).join(' · ') +
              '<br>' +
              '층수가 확인된 저층 점포 ' +
              format(p.low_floor, 0) +
              '곳<br>' +
              '직선 500m 내 추정 주민 ' +
              format(p.nearby_residents, 0) +
              '명<br>' +
              '<small>상가 주소 대표 좌표 · 500m 인구는 후보 간 중첩 가능</small></div>'
            );
          },
          { autoPan: false },
        );
        marker.addTo(layer);
        marker.getElement().setAttribute('aria-label', '보조 개원 후보점 ' + p.label);
        if (p.id === jumpTo) {
          marker.openPopup();
          jumpTo = undefined;
        }
      }
      status.textContent =
        '현재 화면 보조 후보점 ' + format(count, 0) + '곳 · 점을 눌러 재산정 수요를 확인하세요.';
    } catch (error) {
      if (!request.signal.aborted)
        status.textContent = error.message + ' 지도를 이동하거나 표시를 다시 켜면 재시도합니다.';
    }
  }
  toggle.addEventListener('change', refresh);
  map.on('moveend resize', refresh);
  refresh();
};
