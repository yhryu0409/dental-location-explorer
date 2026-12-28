'use strict';
// Exercise the shipped HTML, including the exact data used by offline readers.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');

const html = fs.readFileSync(path.join(__dirname, '../../docs/site-lab.html'), 'utf8');
function open(hash = '', protocol = 'file:') {
  function element() {
    return {
      style: {},
      dataset: {},
      children: [],
      append(child) {
        this.children.push(child);
      },
      setAttribute(k, v) {
        this[k] = v;
      },
    };
  }
  const elements = Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map((m) => [m[1], element()]));
  elements.team.children = [element(), element(), element()];
  const document = { documentElement: {}, getElementById: (id) => elements[id], createElement: element };
  const location = { protocol, hash };
  const history = {
    replaceState(_, __, url) {
      assert.notEqual(protocol, 'file:');
      location.hash = url;
    },
  };
  const context = vm.createContext({ URLSearchParams, document, location, history });
  vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], context);
  return { elements, location, data: vm.runInContext('data', context) };
}

test('the full demo works offline without a map service, APIs or an installation', () => {
  assert.doesNotMatch(html, /<(?:script|link|img)\b[^>]*(?:src|href)=/i);
  const { elements: e } = open();
  assert.equal(e.score.textContent, '2,407');
  assert.equal(e.new['aria-pressed'], 'false');
  e.new.onclick();
  assert.equal(e.new['aria-pressed'], 'true');
  assert.equal(e.ranking.children[0].dataset.site, 2);
  assert.equal(e.name.textContent, 'Central Station');
  e.ranking.children[0].onclick();
  assert.equal(e.score.textContent, '2,798');
  e.team.children[2].onclick();
  e.lang.onclick();
  assert.equal(e.name.textContent, '강변지구');
  assert.equal(e.score.textContent, '2,068');
  assert.match(e.total.textContent, /6,204/);
  e.plot.children[0].onclick();
  assert.equal(e.name.textContent, '서부공원');
  e.base.onclick();
  assert.equal(e.ranking.children[0].dataset.site, 1);
});

test('language, selection, team size and population survive a shared URL', () => {
  const { elements: e, location } = open('#lang=ko&team=2&growth=1&site=C', 'https:');
  assert.equal(e.score.textContent, '2,365');
  assert.equal(e.name.textContent, '강변지구');
  e.plot.children[0].onclick();
  assert.equal(open(location.hash).elements.name.textContent, '서부공원');
});

test('both population scenarios conserve the fixture counts and split the shared team total', () => {
  const { data } = open();
  assert.equal(
    data.cells.reduce((s, c) => s + c[2], 0),
    data.base,
  );
  assert.equal(
    data.cells.reduce((s, c) => s + c[3], 0),
    data.growth,
  );
  for (const [i, rows] of data.cases.entries()) {
    const team = (i % 3) + 1;
    for (const [k, r] of rows.entries()) {
      assert(Math.abs(r.score - (r.direct + r.pooled) / 2) < 0.000002);
      assert(r.score >= r.destination && r.destination >= 0);
      assert.equal(r.destination, data.cases[i % 3][k].destination);
      if (team === 1) continue;
      const prev = data.cases[i - 1][k].score;
      assert(r.score > prev);
      assert(r.score / team < prev / (team - 1));
    }
  }
});
