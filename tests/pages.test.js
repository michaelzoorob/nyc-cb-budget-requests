// Browser tests of the committed pages, served the way Vercel serves them.
//   cd tests && npm install && npx playwright install chromium && npm test
// CHROMIUM=/path/to/chrome uses a browser already installed.
const test = require('node:test'), assert = require('node:assert/strict');
const http = require('node:http'), fs = require('node:fs'), path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const TYPE = { '.html': 'text/html; charset=utf-8', '.json': 'application/json', '.js': 'text/javascript', '.css': 'text/css' };
let server, base, browser;

test.before(async () => {
  server = http.createServer((q, s) => {
    let f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0]));
    if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');   // /stories as well as /stories/
    if (!f.startsWith(ROOT) || !fs.existsSync(f)) { s.writeHead(404); return s.end(); }
    s.writeHead(200, { 'content-type': TYPE[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(s);
  });
  await new Promise(r => server.listen(0, r)); base = 'http://localhost:' + server.address().port;
  browser = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {});
});
test.after(async () => { await browser.close(); server.close(); });

// A page that fails the test on any script error or missing local file.
async function open(t, url, opts) {
  const ctx = await browser.newContext(opts || { viewport: { width: 1280, height: 900 } }), page = await ctx.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.status() >= 400 && r.url().startsWith(base)) errors.push(r.status() + ' ' + r.url()); });
  t.after(async () => { await ctx.close(); assert.deepEqual(errors, []); });
  if (url) await page.goto(base + url);
  page.text = s => page.locator(s).first().innerText().then(x => x.replace(/\s+/g, ' ').trim());
  return page;
}
const count = p => p.text('#count');
const letters = p => p.$$eval('#fuLetters .fu-letter', ws => ws.map(w => ({ to: w.querySelector('.fu-to').textContent, subject: w.querySelector('.fu-subj').value, body: w.querySelector('.fu-body').value })));
const SABBA = '/dashboard/?board=QCB2&id=1bb795f8c5d4';
const YEARS = ['dashboard', ...[2026, 2025, 2024, 2023, 2022, 2021, 2020].map(y => 'fy' + y)];

// ---- dashboard -----------------------------------------------------------------------------
for (const y of YEARS) test(`${y}: opens, draws a screenful and drafts letters`, async t => {
  const p = await open(t, `/${y}/`);
  const [shown, total] = (await count(p)).match(/\d+/g).map(Number);
  assert.equal(shown, total); assert.ok(total > 3000);
  assert.ok(await p.evaluate(() => document.getElementsByTagName('*').length) < 12000, 'too many elements at load');
  await p.locator('.fu-btn').first().click();
  for (const l of await letters(p)) {
    assert.match(l.body, /^Dear .+,\n\nOn behalf of .+ Community Board \d+, I am writing /);
    assert.doesNotMatch(l.body + l.subject, /undefined|NaN|\[object|priority \d|\b\d{9}[CE]\b/);
  }
});

test('a link restores every kind of filter, and the page writes the same link back', async t => {
  const q = '?board=QCB2%2CQCB1&q=park&committee=Parks+and+Environment&c_type=Capital&c_explanation=park&sort=title.desc';
  const p = await open(t, '/dashboard/' + q), n = parseInt(await count(p));
  assert.ok(n > 0 && n < 100);
  const u = new URL(p.url()).searchParams, want = new URLSearchParams(q);
  for (const [k, v] of want) assert.equal(u.get(k), v, k);
  assert.deepEqual(await p.$$eval('tbody .board', x => [...new Set(x.map(e => e.textContent))].sort()), ['QCB1', 'QCB2']);
});

test('search ignores quotation marks’ shape, case and extra spaces', async t => {
  const p = await open(t, '/dashboard/'), n = async s => { await p.fill('#q', s); return parseInt(await count(p)); };
  assert.equal(await n("children's"), await n('CHILDREN’S'));
  assert.equal(await n('bike  lane'), await n('bike lane'));
  assert.equal(await n('no such words at all'), 0);
});

test('row buttons, cards and chips filter and unfilter', async t => {
  const p = await open(t, '/dashboard/?board=QCB2'), all = await count(p);
  await p.locator('tbody .pill.ce-c').first().click();
  const capital = parseInt(await count(p));
  assert.equal(String(capital), await p.text('[data-card="capital"]'));
  assert.equal(await p.locator('.card[data-val="Capital"]').getAttribute('aria-pressed'), 'true');
  assert.equal(await p.evaluate(() => document.activeElement.closest('td') && document.activeElement.getAttribute('aria-pressed')), 'true', 'the clicked button keeps the focus');
  await p.locator('#chips button[aria-label^="Clear"]').click();
  assert.equal(await count(p), all);
});

test('scrolling, find-in-page and printing reach every row', async t => {
  const p = await open(t, '/dashboard/'), drawn = () => p.locator('tbody tr').count();
  const first = await drawn(); assert.ok(first < 1000);
  await p.evaluate(() => scrollTo(0, document.body.scrollHeight)); await p.waitForFunction(n => document.querySelectorAll('tbody tr').length > n, first);
  await p.evaluate(() => dispatchEvent(new Event('beforeprint')));
  assert.equal(await drawn(), parseInt(await count(p)));
});

test('the CSV holds the filtered rows in order', async t => {
  const p = await open(t, '/dashboard/?board=QCB2&sort=title.asc');
  const [d] = await Promise.all([p.waitForEvent('download'), p.click('#dlBtn')]), text = fs.readFileSync(await d.path(), 'utf8');
  assert.equal(text.charCodeAt(0), 0xfeff);
  assert.equal(text.split('\r\n').length, 1 + parseInt(await count(p)));
  assert.match(text, /^\ufeffPriority,Type,Board,Agency,Title,/);
});

// ---- letters -------------------------------------------------------------------------------
test('Sabba Park: the letters a board would send', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn');
  const [council, bp] = await letters(p);
  assert.equal(council.subject, 'Funding request from Queens CB2: Sabba Park Fencing');
  assert.match(council.to, /Council Member .+, District 26/);
  assert.equal(council.body.split('\n\n').slice(1, 5).join('\n\n'),
    'On behalf of Queens Community Board 2, I am writing to ask for your support in funding one of our FY2027 budget requests. We asked the Department of Parks & Recreation to install proper fencing at Sabba Park, which now has only traffic barriers and chicken wire, to protect children, pets and seniors from the roadway.\n\n' +
    'The agency said it supports the request but doesn’t have capital funding for the project and suggested we ask our elected officials for capital funding. In the Executive Budget, OMB said the agency recommends funding it but that funds are uncertain.\n\n' +
    'We ask that you advocate for funding this project in the next fiscal year’s capital budget. Please let us know if we can be helpful.\n\n' +
    'Thank you for your support.');
  assert.match(bp.body, /We ask that the Borough President advocate for funding this project/);
  await p.check('#fuDisc');
  assert.match((await letters(p))[0].body, /We’d also be grateful for your consideration of discretionary funds for it\. Please let us know/);
});

test('no letter carries the City’s bookkeeping, a cost question or a broken sentence', async t => {
  const p = await open(t, '/dashboard/');
  const bad = await p.evaluate(() => {
    window.dispatchEvent(new Event('beforeprint'));
    const RULES = { code: /\btracking code\b|\bpriority (?:number )?\d/i, cost: /how much (?:funding|money|it would cost)|estimated cost|what it would cost/i,
      broken: /undefined|\bNaN\b|\ban? your agency\b|\bthe your\b|\bthe MTA New York| ,|\.\.|\b(\w{3,}) \1\b/, subject: /(?: (?:and|or|of|to|the|with|from|costing)|…)$/ };
    const out = [], btns = [...document.querySelectorAll('tbody .fu-btn')].filter((b, i) => i % 7 === 0);
    // The letter's own sentences: a quoted response may say anything.
    btns.forEach(b => { b.click(); document.querySelectorAll('#fuLetters .fu-letter').forEach(w => {
      const text = w.querySelector('.fu-body').value.replace(/“[^”]*”/g, '“”'), subj = w.querySelector('.fu-subj').value;
      for (const k in RULES) if (RULES[k].test(k === 'subject' ? subj.replace(/…$/, m => subj.length > 95 ? '' : m) : text)) out.push(k + ': ' + subj); }); document.querySelector('.fu-x').click(); });
    return { n: btns.length, out };
  });
  assert.ok(bad.n > 400); assert.deepEqual(bad.out, []);
});

test('the ask to a Council Member fits what the agency said', async t => {
  const p = await open(t, '/dashboard/');
  const asks = await p.evaluate(() => {
    window.dispatchEvent(new Event('beforeprint')); const out = {};
    for (const w of window.cbTable.rows) { const fp = w.d.fp; if (out[fp] || !w.el || !w.el.querySelector('.fu-btn')) continue;
      w.el.querySelector('.fu-btn').click();
      const boxes = [...document.querySelectorAll('#fuRecips input[type=checkbox]')], cm = boxes.findIndex(b => /Council Member/.test(b.closest('label').textContent));
      if (cm >= 0) { boxes.forEach((b, i) => { if (b.checked !== (i === cm)) b.click(); }); out[fp] = document.querySelector('#fuLetters .fu-body').value.split('\n\n').slice(-3, -2)[0]; }
      document.querySelector('.fu-x').click(); }
    return out;
  });
  assert.match(asks.status, /getting a clear timeline for this request from /);
  assert.match(asks.reconsider, /persuading .+ to reconsider this request for the next fiscal year’s budget/);
  assert.match(asks.study, /to study this request and share the results with us/);
  assert.match(asks.discuss, /setting up a meeting with /);
  assert.match(asks.funding, /advocate for funding this (?:project|request) in the next fiscal year’s (?:capital )?budget/);
});

test('an edited letter survives closing the panel, takes a new name, and can be undone', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn');
  const body = p.locator('.fu-body').first(), original = await body.inputValue();
  await body.fill(original.replace('Thank you for your support.', 'With thanks,'));
  await p.keyboard.press('Escape'); await p.click('.fu-btn');
  assert.match(await body.inputValue(), /With thanks,/);
  await p.fill('#fuName', 'A. Chair');
  assert.match(await body.inputValue(), /With thanks,[\s\S]*Sincerely,\nA\. Chair\n/);
  await p.locator('.fu-undo').first().click();
  assert.equal(await body.inputValue(), original.replace('[Your name]', 'A. Chair'));
  assert.equal(await p.locator('.fu-undo').first().isVisible(), false);
});

test('marking a letter sent marks that request alone, and lasts', async t => {
  const p = await open(t, '/dashboard/');
  const pair = await p.evaluate(() => { const by = {}; for (const r of cbTable.rows) (by[r.d.id] = by[r.d.id] || []).push(r); return Object.values(by).find(x => x.length > 1).map(r => ({ id: r.d.id, tc: r.d.tc, board: r.d.board })); });
  await p.goto(`${base}/dashboard/?board=${pair[0].board}&id=${pair[0].id}`);
  assert.equal(await p.locator('tbody tr').count(), pair.length);
  await p.locator('.fu-btn').first().click(); await p.locator('.fu-sentbtn').first().click(); await p.click('.fu-x');
  assert.equal(await p.locator('.fu-sent').count(), 1);
  await p.reload(); assert.equal(await p.locator('.fu-sent').count(), 1);
});

test('a mark saved under the old shared key is kept for every copy', async t => {
  const p = await open(t, '/dashboard/');
  const id = await p.evaluate(() => { const n = {}; for (const r of cbTable.rows) n[r.d.id] = (n[r.d.id] || 0) + 1; const id = Object.keys(n).find(k => n[k] > 1); localStorage.setItem('cbFollowupSent', JSON.stringify({ ['2027|' + id]: { d: '2026-10-01', to: ['x'] } })); return id; });
  await p.goto(`${base}/dashboard/?id=${id}`);
  assert.equal(await p.locator('.fu-sent').count(), await p.locator('tbody tr').count());
});

test('one letter per official lists the board’s requests', async t => {
  const p = await open(t, '/dashboard/?board=QCB2&c_followup=Contact%20elected%20officials'); await p.click('.fu-digest');
  const l = (await letters(p)).find(x => /Council Member/.test(x.to));
  assert.match(l.subject, /^Funding requests from Queens CB2: \d+ FY2027 budget requests$/);
  assert.match(l.body, /\n1\. We asked .+\n\n2\. We asked /);
});

test('the letter panel keeps the keyboard inside it', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn');
  for (let i = 0; i < 60; i++) await p.keyboard.press('Tab');
  assert.equal(await p.evaluate(() => document.getElementById('fuModal').contains(document.activeElement)), true);
  await p.keyboard.press('Escape');
  assert.equal(await p.evaluate(() => document.activeElement.className), 'fu-btn');
});

// ---- stories -------------------------------------------------------------------------------
const said = p => p.waitForFunction(() => document.querySelectorAll('#brief p').length > 1);
test('stories opens with or without its last slash', async t => {
  const p = await open(t, '/stories?area=QCB2'); await said(p);
  assert.match(await p.text('#brief'), /^In its FY2027 Statement of Community District Needs, Queens CB2 named /);
});

test('stories makes no claim about answers that were never published', async t => {
  const p = await open(t, '/stories/?area=BXCB12&year=2026'); await said(p);
  const x = await p.text('#brief');
  assert.match(x, /No agency responses to its FY2026 requests were published\./); assert.doesNotMatch(x, /support/);
});

test('stories does not count years with no data as zero', async t => {
  const p = await open(t, '/stories/?area=BKCB6'); await said(p);
  assert.doesNotMatch(await p.text('#leads'), /vs 0 in FY2020/);
});

test('stories: every area’s points read cleanly and count enough requests', async t => {
  const p = await open(t, '/stories/'); await p.waitForSelector('#leads li');
  const opts = await p.$$eval('#scope option', os => os.map(o => o.value)); assert.ok(opts.length > 100);
  for (const v of opts.filter((o, i) => i % 6 === 0)) {
    await p.selectOption('#scope', v); await p.waitForTimeout(30);
    const text = await p.locator('#leads').innerText() + ' ' + await p.locator('#brief').innerText();
    assert.doesNotMatch(text, /undefined|NaN|\b0 (?:requests|boards)|\b0%|\b1 (?:requests|boards)\b|\ball 1\b|new yorkers| {2}/, v);
    for (const m of text.matchAll(/(\d+) of (?:its|their) [\d,]+ requests are about/g)) assert.ok(+m[1] >= 5, v + ': ' + m[0]);
  }
});

test('stories searches one board from that board’s file alone', async t => {
  const p = await open(t), got = []; p.on('request', r => { if (/\/search\//.test(r.url())) got.push(path.basename(r.url())); });
  await p.goto(base + '/stories/?area=QCB2&q=basement'); await p.waitForSelector('#ngChart svg');
  assert.deepEqual(got.sort(), ['QCB2.json', 'index.json']);
});

test('stories: the year picked last wins, however slowly the first one loads', async t => {
  const p = await open(t); await p.route('**/fy2027.json', async r => { await new Promise(x => setTimeout(x, 800)); await r.continue(); });
  await p.goto(base + '/stories/'); await p.selectOption('#year', '2026'); await said(p); await p.waitForTimeout(1000);
  assert.equal(await p.text('#briefHead'), 'New York City, FY2026');
});

test('stories says so when data cannot load, and recovers', async t => {
  const p = await open(t); await p.route('**/trends.json', r => r.abort()); await p.goto(base + '/stories/');
  await p.waitForSelector('#retry'); await p.unroute('**/trends.json'); await p.click('#retry'); await said(p);
});

test('stories links open one request on the dashboard', async t => {
  const p = await open(t, '/stories/?area=QCB2&tab=topics&topic=parkfix'); await p.waitForFunction(() => /[&?]id=/.test((document.querySelector('#reqWrap a') || {}).href));
  await p.goto(await p.locator('#reqWrap a').first().evaluate(a => a.href)); assert.match(await count(p), /^1 \/ /);
});

// ---- the other pages -----------------------------------------------------------------------
test('summary: totals, an unanswered board and keyboard sorting', async t => {
  const p = await open(t, '/summary/'); assert.match(await p.text('#totals'), /^In FY2027, agencies answered 3,809 requests/);
  await p.focus('#agencies th[data-k="name"]'); await p.keyboard.press('Enter');
  assert.equal(await p.locator('#agencies th[data-k="name"]').getAttribute('aria-sort'), 'ascending');
  await p.goto(base + '/summary/?year=2026&board=BXCB12'); assert.match(await p.text('#totals'), /made 11 requests\. No agency response to them was published\./);
});

test('planner: a need opens by keyboard, and the overview has its own heading', async t => {
  const p = await open(t, '/plan?board=QCB2'); await p.waitForSelector('.need-b'); await p.focus('.need-b'); await p.keyboard.press('Enter');
  assert.equal(await p.locator('#d0').isVisible(), true);
  await p.selectOption('#board', ''); assert.match(await p.text('#subtitle'), /^What a community board’s/);
});

test('home: a menu reaches every board without the map', async t => {
  const p = await open(t, '/'); assert.equal(await p.locator('#pick option').count(), 60);
  await p.selectOption('#pick', 'QCB2'); await p.waitForURL('**/dashboard/?board=QCB2');
});

test('home: links from when the dashboard lived there still work', async t => {
  const p = await open(t, '/?board=QCB2&year=2024'); await p.waitForURL('**/fy2024/?board=QCB2');
});

for (const u of ['/', '/dashboard/?board=QCB2', '/stories/?area=QCB2', '/stories/?tab=topics', '/plan/?board=QCB2', '/summary/'])
  test(`${u} fits a phone`, async t => {
    const p = await open(t, u, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); await p.waitForTimeout(500);
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'the page scrolls sideways');
  });
