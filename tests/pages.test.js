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

test('OMB’s answers: the Adopted one, and the Executive one where it differed', async t => {
  const p = await open(t, '/dashboard/?c_ombresponse=adopted+budget%3A'), n = parseInt(await count(p));
  assert.ok(n > 200 && n < 400);
  const cells = await p.$$eval('tbody tr', trs => trs.slice(0, 40).map(tr => [...tr.querySelectorAll('.omb-p')].map(x => [x.querySelector('.omb-b').textContent, x.lastChild.textContent.trim()])));
  for (const c of cells) { assert.deepEqual(c.map(x => x[0]), ['Adopted Budget', 'Executive Budget']); assert.ok(c[0][1] && c[1][1] && c[0][1] !== c[1][1]); }
  const [d] = await Promise.all([p.waitForEvent('download'), p.click('#dlBtn')]), text = fs.readFileSync(await d.path(), 'utf8');
  assert.match(text.split('\r\n')[0], /,Agency Response,OMB Executive Response,OMB Adopted Response,Agency Stance,/);
  assert.ok(text.includes(cells[0][0][1].slice(0, 40)) && text.includes(cells[0][1][1].slice(0, 40)));
  // Links from before the Adopted answers were added.
  const old = await open(t, '/dashboard/?board=QCB2&c_ombexecutiveresponse=elected+officials&sort=ombexecutiveresponse.asc');
  assert.ok(parseInt(await count(old)) > 0 && parseInt(await count(old)) < 65);
  assert.match(old.url(), /c_ombresponse=elected\+officials/); assert.match(old.url(), /sort=ombresponse\.asc/);
});

test('the committee menu has all eight, and Small Business and Local Economy filters', async t => {
  const p = await open(t, '/dashboard/?board=QCB2&committee=Small+Business+and+Local+Economy');
  assert.equal(parseInt(await count(p)), 1);
  assert.match(await p.textContent('tbody tr'), /lease grants for IBZ/);
  assert.equal(await p.locator('#commSel option').count(), 9);
  await p.selectOption('#commSel', 'Land Use');
  assert.equal(parseInt(await count(p)), 13);
});

test('column menus work from the keyboard', async t => {
  const p = await open(t, '/dashboard/?board=QCB2'), f = p.locator('th', { hasText: 'Agency' }).first().locator('.th-funnel');
  await f.focus(); await p.keyboard.press('Enter'); assert.ok(await p.evaluate(() => !!document.activeElement.closest('.colmenu')));
  await p.keyboard.press('Escape'); assert.ok(!(await p.isVisible('.colmenu'))); assert.ok(await f.evaluate(e => e === document.activeElement));
});

test('reloading keeps the place, and so does filtering from a row', async t => {
  const p = await open(t, '/dashboard/');
  await p.waitForFunction(() => { scrollTo(0, 60000); return scrollY > 59000; }, null, { polling: 60 }); await p.reload();
  await p.waitForFunction(() => scrollY > 59000, null, { timeout: 5000 });
  const [before, after, held] = await p.evaluate(() => { const r = [...document.querySelectorAll('tbody tr')].find(x => x.getBoundingClientRect().top > 100 && [...x.querySelectorAll('.cf')].some(c => c.textContent === 'Support'));
    const c = [...r.querySelectorAll('.cf')].find(x => x.textContent === 'Support'), a = r.getBoundingClientRect().top; c.click(); return [a, r.getBoundingClientRect().top, document.activeElement === c]; });
  assert.ok(Math.abs(before - after) < 3); assert.ok(held);
});

// ---- letters -------------------------------------------------------------------------------
test('Sabba Park: the letters a board would send', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn');
  const [council, bp] = await letters(p);
  assert.equal(council.subject, 'Funding request from Queens CB2: Sabba Park Fencing');
  assert.match(council.to, /Council Member .+, District 26/);
  assert.equal(council.body.split('\n\n').slice(1, 5).join('\n\n'),
    'On behalf of Queens Community Board 2, I am writing to ask for your support in funding one of our FY2027 budget requests. We asked the Department of Parks & Recreation to install proper fencing at Sabba Park, which now has only traffic barriers and chicken wire, to protect children, pets and seniors from the roadway.\n\n' +
    'The agency said it supports the request but doesn’t have capital funding for the project and suggested we ask our elected officials for capital funding. In the Adopted Budget, OMB said the agency recommends funding it but that funds are uncertain.\n\n' +
    'We ask that you advocate for funding this project in the next fiscal year’s capital budget. Please let us know if we can be helpful.\n\n' +
    'Thank you for your support.');
  assert.match(bp.body, /We ask that the Borough President advocate for funding this project/);
  await p.check('#fuDisc');
  assert.match((await letters(p))[0].body, /We’d also be grateful for your consideration of discretionary funds for it\. Please let us know/);
});

test('letters go to the office that handles the board’s request', async t => {
  const p = await open(t, '/dashboard/'), to = await p.evaluate(() => {
    window.dispatchEvent(new Event('beforeprint')); const out = {};
    for (const tr of document.querySelectorAll('tbody tr')) { const td = l => (tr.querySelector('td[data-th="' + l + '"]') || {}).textContent || '';
      const ag = td('Agency').trim(), key = { 'School Construction Authority': td('Board').trim(), 'Department of Cultural Affairs': td('Type').trim(), 'Department of Sanitation': 'any', 'Economic Development Corporation': td('Board').startsWith('QCB') ? 'Q' : 'other' }[ag] || (/^Department of Parks/.test(ag) ? td('Board').trim().split('CB')[0] : '');
      if (!key || out[ag + key] || !/^Contact agency|^Track/.test(td('Follow-up').trim()) || tr.querySelector('.fu-dest')) continue;
      tr.querySelector('.fu-btn').click(); out[ag + key] = document.querySelector('#fuLetters .fu-to').textContent; document.querySelector('.fu-x').click(); }
    return out; });
  // Manhattan and Queens have a borough contact on file. Brooklyn's is listed but unconfirmed, so it is not pre-selected.
  const parks = { M: /Manhattan borough office/, Q: /Queens borough office/, BK: /Community board budget contact/, BX: /Community board budget contact/ };
  for (const b in parks) assert.match(to['Department of Parks & Recreation' + b], parks[b], b);
  assert.match(to['Department of Sanitationany'], /Community board contact/); assert.match(to['Economic Development Corporationother'], /Gigi Li/); assert.match(to['Economic Development CorporationQ'], /Angie Espino/);
  assert.match(to['Department of Cultural AffairsCapital'], /capital requests/); assert.match(to['Department of Cultural AffairsExpense'], /expense requests/);
  const sca = Object.entries(to).filter(([k]) => /^School.*(MCB|BXCB|QCB|SICB)/.test(k));
  assert.ok(sca.length > 5); for (const [k, v] of sca) assert.match(v, /Community Engagement Liaison/, k);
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

// Some requests and answers hold codes in their own text ("Tracking Code: 103200801C",
// "case number DOT-729008-R4D2"). The letters for them, quotations included, leave the codes out.
test('no letter in any year repeats a code from a request or an answer', async t => {
  const p = await open(t);
  for (const y of YEARS) { await p.goto(`${base}/${y}/?board=all`);
    const r = await p.evaluate(() => { window.dispatchEvent(new Event('beforeprint'));
      const CODE = /\b\d{9}[CE]\b|\bDOT-\d{6}|budget request ?#|tracking code/i, out = []; let n = 0;
      const rows = window.cbTable.rows.filter(x => CODE.test(window.cbTable.value(x, 'Title') + window.cbTable.value(x, 'Explanation') + window.cbTable.value(x, 'Agency Response'))).map(x => x.d.id);
      const want = new Set(rows);
      document.querySelectorAll('tbody tr').forEach(tr => { const row = window.cbTable.rowOf(tr), b = tr.querySelector('.fu-btn'); if (!b || !row || !want.has(row.d.id)) return;
        n++; b.click(); document.querySelectorAll('#fuLetters .fu-letter').forEach(w => { const x = w.querySelector('.fu-subj').value + ' ' + w.querySelector('.fu-body').value;
          const m = CODE.exec(x); if (m) out.push(x.slice(Math.max(0, m.index - 60), m.index + 30)); }); document.querySelector('.fu-x').click(); });
      return { n, out }; });
    assert.ok(r.n > 0, y); assert.deepEqual(r.out, [], y); }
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

test('each recipient’s letter has its own sent mark', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn'); const b = p.locator('.fu-sentbtn');
  const names = () => p.evaluate(() => Object.values(JSON.parse(localStorage.getItem('cbFollowupSent'))).map(m => m.to.length));
  await b.nth(0).click(); assert.deepEqual(await b.allInnerTexts(), ['Sent ✓ (undo)', 'Mark as sent']);
  await b.nth(1).click(); assert.deepEqual(await names(), [2]);
  await b.nth(0).click(); assert.deepEqual(await names(), [1]); assert.deepEqual(await b.allInnerTexts(), ['Mark as sent', 'Sent ✓ (undo)']);
});

test('marking every letter in a digest marks every request, and the unsent view follows', async t => {
  const p = await open(t, '/dashboard/?board=QCB2&fu=unsent'), n = parseInt(await count(p));
  await p.locator('.fu-btn').first().click(); await p.locator('.fu-sentbtn').first().click(); await p.keyboard.press('Escape');
  assert.equal(parseInt(await count(p)), n - 1);
  await p.goto(base + '/dashboard/?board=QCB2'); await p.click('.fu-digest');
  for (const b of await p.locator('.fu-sentbtn', { hasText: 'Mark' }).all().then(x => x.reverse())) await b.click();
  assert.deepEqual([...new Set(await p.locator('.fu-sentbtn').allInnerTexts())], ['Sent ✓ (undo)']);
});

const sentMarks = p => p.evaluate(() => JSON.parse(localStorage.getItem('cbFollowupSent') || '{}'));

test('two tabs keep each other’s sent marks and contacts', async t => {
  const a = await open(t, SABBA), b = await a.context().newPage(); await b.goto(base + SABBA);
  await a.click('.fu-btn'); await b.click('.fu-btn');
  await a.locator('.fu-sentbtn').nth(0).click();
  await b.waitForFunction(() => /undo/.test(document.querySelector('.fu-sentbtn').textContent));
  await b.locator('.fu-sentbtn').nth(1).click();
  assert.deepEqual(Object.values(await sentMarks(a)).map(m => m.to.length), [2]);
  for (const [p, mail] of [[a, 'a@example.org'], [b, 'b@example.org']]) {
    if (!(await p.isVisible('[data-f=email]'))) await p.click('#fuRecips summary');
    await p.fill('[data-f=email]', mail); await p.click('.fu-add button');
  }
  const mine = await a.evaluate(() => Object.values(JSON.parse(localStorage.getItem('cbFollowupContacts')))[0].map(c => c.email));
  assert.deepEqual(mine, ['a@example.org', 'b@example.org']);
  assert.ok(!(await a.locator('.fu-to').allInnerTexts()).some(x => /b@example/.test(x)), 'a contact added in one tab is not chosen in the other');
});

test('each recipient keeps the date their letter was sent, and undoing a digest keeps earlier marks', async t => {
  const p = await open(t); await p.clock.setFixedTime(new Date('2026-10-01T15:00:00Z')); await p.goto(base + SABBA);
  await p.click('.fu-btn'); await p.locator('.fu-sentbtn').nth(0).click();
  await p.clock.setFixedTime(new Date('2026-11-15T15:00:00Z')); await p.locator('.fu-sentbtn').nth(1).click();
  assert.deepEqual(Object.values(Object.values(await sentMarks(p))[0].on), ['2026-10-01', '2026-11-15']);
  await p.locator('.fu-sentbtn').nth(1).click(); const before = await sentMarks(p);
  await p.goto(base + '/dashboard/?board=QCB2'); await p.click('.fu-digest');
  const won = p.locator('.fu-letter', { hasText: 'Julie Won' }).first().locator('.fu-sentbtn');
  await won.click(); assert.ok(Object.keys(await sentMarks(p)).length > 5);
  await won.click(); assert.deepEqual(await sentMarks(p), before);
  // A mark from before names were kept is not this digest's to undo.
  const old = { '2027|c80cfb62f5b7': { d: '2026-10-01' } }; await p.evaluate(m => localStorage.setItem('cbFollowupSent', JSON.stringify(m)), old);
  await p.reload(); await p.click('.fu-digest'); const b = p.locator('.fu-letter', { hasText: 'City Planning' }).first().locator('.fu-sentbtn');
  await b.click(); assert.equal(Object.keys(await sentMarks(p)).length, 4); await b.click(); assert.deepEqual(await sentMarks(p), old);
});

test('a history with missing years says “at least”', async t => {
  const p = await open(t, '/dashboard/?board=BKCB6&sort=yearsrequested.desc'); await p.locator('.fu-btn').first().click();
  assert.match((await letters(p))[0].body, /We’ve made this request in at least 6 budget years since FY2021\./);
});

test('the unsent view and the unsent menu agree', async t => {
  const p = await open(t, '/dashboard/?board=BKCB1&fu=unsent'), n = await count(p);
  await p.goto(base + '/dashboard/?board=BKCB1'); await p.selectOption('#fuSel', '__unsent'); assert.equal(await count(p), n);
  assert.equal(await p.locator('tbody tr', { hasText: 'No follow-up needed' }).count(), 0);
});

test('an edited joint letter keeps its edits when a recipient or an ask is added', async t => {
  const p = await open(t, SABBA), body = p.locator('.fu-body').first(); await p.click('.fu-btn');
  await p.locator('input[name=fuMode][value=joint]').check();
  await body.fill((await body.inputValue()).replace('Thank you for your support.', 'We met on Tuesday.'));
  await p.locator('#fuRecips label', { hasText: 'Commissioner' }).first().locator('input').check(); await p.check('#fuDisc');
  const v = await body.inputValue();
  assert.match(v, /^Dear Commissioner /); assert.match(v, /We met on Tuesday\./); assert.match(v, /discretionary funds/); assert.doesNotMatch(v, /Thank you for your support/);
  await p.uncheck('#fuDisc'); assert.doesNotMatch(await body.inputValue(), /discretionary/); assert.match(await body.inputValue(), /Tuesday/);
});

test('one request opened from a link gives way to another board', async t => {
  const p = await open(t, SABBA); assert.equal(parseInt(await count(p)), 1);
  await p.evaluate(() => { document.querySelector('#boardPanel .cm-mini[data-act=none]').click(); document.querySelector('#boardList input[value=BKCB1]').click(); });
  assert.ok(parseInt(await count(p)) > 50); assert.doesNotMatch(p.url(), /id=/);
});

test('closing a letter keeps the place, and new results start in view', async t => {
  const p = await open(t, '/dashboard/?board=QCB2&fu=unsent'), r = p.locator('tbody tr').nth(30), top = () => p.evaluate(() => document.activeElement.closest('tr').getBoundingClientRect().top);
  await r.scrollIntoViewIfNeeded(); await r.locator('.fu-btn').click(); await p.locator('.fu-sentbtn').first().click();
  const was = await r.evaluate(e => e.getBoundingClientRect().top); await p.keyboard.press('Escape');
  assert.ok(Math.abs(await top() - was) < 2, 'the next request takes the marked one’s place');
  await p.fill('#q', 'park');
  const inView = () => p.waitForFunction(() => { const y = document.querySelector('tbody tr').getBoundingClientRect().top; return y > 0 && y < innerHeight / 2; });
  await inView(); await p.goto(base + '/dashboard/?board=QCB2'); await p.waitForTimeout(300); await p.evaluate(() => scrollTo(0, document.body.scrollHeight));
  await p.locator('th', { hasText: 'Agency' }).first().locator('.th-funnel').click(); await p.locator('.colmenu .cm-opt input').nth(2).uncheck(); await inView();
});

test('printing an open letter prints the letters alone', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn'); await p.emulateMedia({ media: 'print' });
  for (const s of ['tbody tr', '.controls', '#fuRecips', '.fu-acts']) assert.ok(!(await p.locator(s).first().isVisible()), s);
  // The letter is printed as text, which can run over several pages, and goes when printing ends.
  await p.evaluate(() => dispatchEvent(new Event('beforeprint')));
  assert.equal((await p.locator('.fu-print').first().innerText()).replace(/\s+/g, ' '), (await letters(p)).map(l => l.subject + ' ' + l.body)[0].replace(/\s+/g, ' '));
  await p.evaluate(() => dispatchEvent(new Event('afterprint'))); assert.equal(await p.locator('.fu-print').count(), 0);
});

test('an edited letter takes in facts and recipients in their places', async t => {
  const p = await open(t, '/dashboard/?board=QCB4&id=66b4b7a18f5a'), body = p.locator('.fu-body').first(), fact = p.locator('#fuFacts input');
  const paras = async () => (await body.inputValue()).split('\n\n'), say = async (a, b) => body.fill((await body.inputValue()).replace(a, b));
  await p.click('.fu-btn'); await fact.nth(0).uncheck(); await fact.nth(1).uncheck(); await say('I am writing', 'we are writing'); await fact.nth(0).check();
  let v = await paras(); assert.match(v[0], /^Dear /); assert.match(v[1], /we are writing/); assert.match(v[2], /^311 received 540 complaints/);
  await say('540 complaints', 'more than 500 complaints'); await fact.nth(1).check();
  assert.match((await paras())[2], /^311 received more than 500 complaints .+ Two years earlier the number was 408\. 311 received 12 reports/);
  await fact.nth(1).uncheck(); assert.doesNotMatch((await paras())[2], /12 reports/);
  await p.locator('input[name=fuMode][value=joint]').check(); await say(/Thank you for .+\./, 'We hope to hear from you.');
  const own = (await paras()).length; await p.locator('#fuRecips label', { hasText: 'Council Member' }).first().locator('input').check();
  v = await paras(); assert.equal(v.length, own + 1); assert.match(v.at(-3), /Council Member/); assert.equal(v.at(-2), 'We hope to hear from you.'); assert.match(v.at(-1), /^Sincerely,/);
});

test('from the keyboard, the year and board menus wait for Enter', async t => {
  const p = await open(t, '/dashboard/?board=QCB2'); await p.focus('#yearSel'); await p.keyboard.press('ArrowDown'); await p.waitForTimeout(300);
  assert.match(p.url(), /\/dashboard\//); await p.keyboard.press('Enter'); await p.waitForURL('**/fy2026/?board=QCB2');
  await p.goto(base + '/'); await p.focus('#pick'); await p.keyboard.press('ArrowDown'); await p.waitForTimeout(300);
  assert.equal(p.url(), base + '/'); await p.keyboard.press('Enter'); await p.waitForURL('**/dashboard/?board=MCB1');
});

test('a year without a board or a column passes the choice on to the next year', async t => {
  const p = await open(t, '/dashboard/?board=all&xboard=BKCB6');
  for (const y of ['2025', '2024']) { await p.selectOption('#yearSel', y); await p.waitForURL(`**/fy${y}/**`); }
  assert.match(p.url(), /xboard=BKCB6/);
});

test('no letter is addressed to an agency the City never named', async t => {
  const p = await open(t); 
  for (const y of YEARS) { await p.goto(`${base}/${y}/`);
    assert.deepEqual(await p.evaluate(() => [...new Set(window.cbTable.rows.map(r => r.d.fa))].filter(a => /\b(appropriate|relevant|responsible|another|other|individual) (city )?agenc|covered organization|jurisdiction|federal agencies/i.test(a))), [], y); }
  await p.goto(base + '/dashboard/?board=MCB1&id=1415678d9b2f'); await p.click('.fu-btn');
  assert.match((await letters(p))[0].body, /Could you tell us which agency can take up this request/);
});

test('a link without https:// still leaves the site', async t => {
  const p = await open(t, '/dashboard/?board=MCB2&id=d370cb74aa83'); await p.click('.fu-btn');
  assert.equal(await p.getAttribute('#fuMeta a', 'href'), 'https://www.nycpedramps.info');
});

test('adding a contact checks the address and keeps the recipients chosen', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn');
  await p.locator('#fuRecips label', { hasText: 'Won' }).locator('input').uncheck(); await p.click('#fuRecips summary');
  await p.fill('[data-f=email]', 'pat@parks'); await p.click('.fu-add button');
  assert.match(await p.$eval('[data-f=email]', e => e.validationMessage), /Enter an email address/);
  await p.fill('[data-f=email]', 'pat@parks.nyc.gov'); await p.click('.fu-add button');
  const on = await p.$$eval('#fuRecips input:checked', x => x.map(e => e.closest('label').innerText));
  assert.ok(on.some(x => /pat@parks/.test(x))); assert.ok(!on.some(x => /Won/.test(x)));
});

test('dragging a selection out of the letter leaves the panel open', async t => {
  const p = await open(t, SABBA); await p.click('.fu-btn'); const b = await p.locator('.fu-body').first().boundingBox();
  await p.mouse.move(b.x + 60, b.y + 60); await p.mouse.down(); await p.mouse.move(5, b.y + 60, { steps: 4 }); await p.mouse.up();
  assert.ok(await p.isVisible('#fuModal')); await p.mouse.click(5, 300); assert.ok(!(await p.isVisible('#fuModal')));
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
  const p = await open(t), got = []; p.on('request', r => { if (/\/search-/.test(r.url())) got.push(path.basename(r.url())); });
  await p.goto(base + '/stories/?area=QCB2&q=basement'); await p.waitForSelector('#ngChart svg');
  assert.deepEqual(got.sort(), ['search-QCB2.json', 'search-index.json']);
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

test('stories shows no year’s words under another year when one cannot load', async t => {
  const p = await open(t); await p.route('**/fy2026.json', r => r.abort()); await p.goto(base + '/stories/?area=QCB2'); await p.waitForSelector('#leads li');
  await p.selectOption('#year', '2026'); await p.click('#tb-issues'); await p.waitForSelector('#loadErr:not([hidden])');
  assert.ok(!(await p.isVisible('#storyText'))); assert.ok(await p.isDisabled('#copyStory')); await p.unroute('**/fy2026.json'); await p.click('#retry');
  await p.waitForFunction(() => /FY2026/.test(document.getElementById('story').textContent)); assert.ok(!(await p.isVisible('#loadErr'))); assert.ok(await p.isEnabled('#copyStory'));
});

test('stories: search says so when one file cannot load, and recovers', async t => {
  const p = await open(t); await p.route('**/search-QCB2.json', r => r.abort()); await p.goto(base + '/stories/?tab=search&q=basement');
  await p.waitForSelector('#ngRetry'); await p.waitForTimeout(500); assert.ok(await p.isVisible('#ngRetry'));
  await p.selectOption('#scope', 'bd:QCB3'); await p.waitForSelector('#ngChart svg'); await p.selectOption('#scope', 'bd:QCB2'); await p.waitForSelector('#ngRetry');
  await p.unroute('**/search-QCB2.json'); await p.click('#ngRetry'); await p.waitForSelector('#ngChart svg');
});

test('stories: search counts what boards wrote, not what agencies answered', async t => {
  const p = await open(t, '/stories/?tab=search&q=311'); await p.waitForFunction(() => /matches what/.test(document.getElementById('hits').innerText));
  const n = +(await p.text('#hits .sub')).match(/and (\d+) requests/)[1];
  assert.equal(n, await p.evaluate(() => { const r = termRx('311'); return Y.requests.filter(q => r.test(q[7] + ' ' + q[8])).length; }));
});

test('stories: trends leave out a year when any board in the area has no data', async t => {
  const p = await open(t, '/stories/?area=bk&tab=topics&topic=nycha'); await p.waitForFunction(() => document.getElementById('storyText').innerText.length > 50);
  assert.match(await p.text('#topicsNote'), /Trends leave out FY2020 and FY2025, which have no published requests for Brooklyn CB6 and Brooklyn CB12\./);
  assert.match(await p.text('#storyText'), /in FY2021 \(11\)/);
});

test('stories: Back returns through stories, and a story takes the focus', async t => {
  const p = await open(t, '/stories/?area=QCB2'); await p.waitForSelector('#leads li');
  await p.locator('#brief a.lk').first().focus(); await p.keyboard.press('Enter');
  assert.equal(await p.evaluate(() => document.activeElement.id), 'story'); assert.match(p.url(), /tab=issues&issue=/);
  await p.goBack(); assert.ok(p.url().endsWith('/stories/?area=QCB2')); await p.waitForFunction(() => document.getElementById('tb-overview').getAttribute('aria-selected') === 'true');
});

test('stories: search takes symbols, accents and plurals, and its years open without a mouse', async t => {
  const p = await open(t, '/stories/?tab=search&q=library&area=QCB2&in=requests'); await p.waitForSelector('#ngPick');
  assert.equal(await p.getAttribute('#ngSrc [data-v=r]', 'aria-pressed'), 'true');
  const hit = (q, text) => p.evaluate(([q, x]) => { const r = termRx(q); return r.test(x); }, [q, text]);
  for (const [q, x] of [['library', 'two libraries'], ['facility', 'new facilities.'], ['$1 million', 'about $1 million for'], ['u.s.', 'the U.S. law'], ['cafe', 'a café in'], ['café', 'a café in'], ['park', 'parks']]) assert.ok(await hit(q, x), q);
  for (const [q, x] of [['park', 'parking'], ['bus', 'business'], ['art', 'start']]) assert.ok(!(await hit(q, x)), q);
  await p.selectOption('#ngPick', { index: 2 }); assert.match(await p.text('#ngYear h3'), /^FY20\d\d: /);
});

test('stories: the year note goes when the year changes, and the summary link keeps the board', async t => {
  const p = await open(t, '/stories/?year=2022&area=QCB2'); await p.waitForSelector('#leads li'); assert.ok(await p.isVisible('#yearNote'));
  await p.selectOption('#year', '2026'); assert.ok(!(await p.isVisible('#yearNote')));
  await p.waitForFunction(() => /year=2026&board=QCB2/.test(document.getElementById('sumLink').href));
});

test('planner: a request opens alone on the dashboard', async t => {
  const p = await open(t, '/plan/?board=MCB2'); await p.waitForSelector('.need-b');
  const href = await p.locator('a', { hasText: 'Open in dashboard' }).first().getAttribute('href');
  await p.goto(base + href); assert.equal(parseInt(await count(p)), 1);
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

test('planner: the possible gaps are named, and each name opens its row', async t => {
  const p = await open(t, '/plan/?board=BKCB2'); await p.waitForSelector('.card.gaps .go');
  const names = await p.$$eval('.card.gaps .names:first-of-type .go, .card.gaps .v + .names .go', x => x.map(e => e.textContent));
  assert.deepEqual(names, await p.$$eval('tr.need', trs => trs.filter(r => r.querySelector('.t-gap')).map(r => r.querySelector('.need-b').textContent)));
  assert.equal(+(await p.text('.card.gaps .v')).split(' ')[0], names.length); assert.ok(names.length > 1);
  await p.hover('.card.gaps .go'); assert.match(await p.text('#tip'), /^#\d+ of 59 per resident, #\d+ by count/);
  const last = p.locator('.card.gaps .go').nth(names.length - 1); await last.focus(); await p.keyboard.press('Enter');
  assert.deepEqual(await p.$$eval('tr.need.open .need-b', x => x.map(e => [e.textContent, e.getAttribute('aria-expanded'), e === document.activeElement])), [[names.at(-1), 'true', true]]);
  await last.click(); assert.equal(await p.locator('tr.need.open').count(), 1);          // a second click keeps it open
  await p.goto(base + '/plan/'); await p.waitForSelector('.ov-b .t-gap'); const n = p.locator('.ov-b .t-gap').first(); await n.hover();
  assert.equal((await p.text('#tip')).split(' · ').length, +(await n.innerText()));
});

test('planner: a year opens that year’s requests, together', async t => {
  const p = await open(t, '/plan/?board=QCB2'), chip = p.locator('tr.need a.yr[href*="%2C"], tr.need a.yr[href*=","]').first();
  const n = +(await chip.getAttribute('aria-label')).match(/(\d+) requests/)[1], year = (await chip.getAttribute('aria-label')).slice(2, 6); assert.ok(n > 1);
  assert.equal(await p.locator('tr.need').first().locator('a.yr').count(), 0);                    // a gap was asked for in no year
  await chip.click(); await p.waitForSelector('#chips .chip');
  assert.equal(parseInt(await count(p)), n); assert.match(await p.text('h1'), new RegExp('Queens Community Board 2: FY' + year));
  assert.match(await p.text('#chips'), new RegExp(': ' + n + ' requests')); assert.match(p.url(), /[?&]for=/);
  await p.click('#chips button[aria-label="Clear these requests"]');
  assert.ok(parseInt(await count(p)) > n); assert.doesNotMatch(p.url(), /[?&](id|for)=/);
});
test('planner: every year has its own page to open', () => {
  const s = fs.readFileSync(path.join(ROOT, 'plan/index.html'), 'utf8'), latest = JSON.parse(fs.readFileSync(path.join(ROOT, 'plan/planner.json'), 'utf8')).latestFy;
  const map = Object.fromEntries([...s.match(/var YEAR_PAGE = \{(.*?)\}/)[1].matchAll(/(\d{4}): "([^"]+)"/g)].map(m => [m[1], m[2]]));
  assert.deepEqual(map, Object.fromEntries(YEARS.map(y => [y === 'dashboard' ? latest : y.slice(2), `/${y}/`])));
});
test('planner: a label shows only its rows, and a name in the card brings its row back', async t => {
  const p = await open(t, '/plan/?board=QCB2'), rows = p.locator('tr.need:visible'), all = await rows.count(), b = p.locator('.legend button.t-backs');
  await b.click(); const n = await rows.count(); assert.ok(n > 0 && n < all); assert.equal(await b.getAttribute('aria-pressed'), 'true');
  assert.deepEqual([...new Set(await rows.locator('.tag').allInnerTexts())], ['Backs your request']); assert.equal(await p.text('.shown'), `Showing ${n} of ${all}. Show all`);
  await b.click(); assert.equal(await rows.count(), all); assert.equal(await p.text('.shown'), '');
  await b.focus(); await p.keyboard.press('Enter'); await p.click('.shown button'); assert.equal(await rows.count(), all);
  await b.click(); await p.locator('.card.gaps .go').first().click(); assert.equal(await rows.count(), all); assert.equal(await p.locator('tr.need.open:visible').count(), 1);
  const two = p.locator('section', { hasText: 'How the City answers the kinds' }).last(), f = two.locator('button.tag').first(), k = await f.innerText();
  await f.click(); for (const r of await two.locator('tr[data-k]:visible').allInnerTexts()) assert.ok(r.includes(k), r);
});
for (const [who, opts] of [['a computer', undefined], ['a phone', { viewport: { width: 390, height: 664 }, hasTouch: true, isMobile: true }]])
  test(`planner: a top issue opens what the board wrote, on ${who}`, async t => {
    const p = await open(t, '/plan/?board=QCB2', opts); await p.locator('.card a', { hasText: 'Parks and open space' }).click();
    await p.waitForFunction(() => /^Parks and open space · Queens CB2/.test(document.getElementById('story').textContent) && document.getElementById('story').getBoundingClientRect().top < 150);
    // An issue the board wrote in is not on the City's list, and opens the board's own words for it.
    await p.goto(base + '/plan/?board=BKCB6'); await p.locator('.card a', { hasText: 'Build and Preserve Housing' }).click();
    await p.waitForFunction(() => /wrote in “Build and Preserve Housing”/.test(document.getElementById('storyText').textContent));
  });
test('summary: a percentage opens exactly its requests, in old years too', async t => {
  const p = await open(t, '/summary/?board=QCB2');
  for (const q of ['?board=QCB2', '?year=2024&board=QCB2,BKCB1', '?year=2025']) {
    await p.goto(base + '/summary/' + q); await p.waitForSelector('#agencies td a');
    const links = await p.$$eval('#agencies td a[title], #boards td a[title], #totals a', xs => xs.map(a => [a.getAttribute('href'), a.title ? +a.textContent.match(/\((\d+)\)/)[1] : 0]));
    assert.ok(links.length > 10);
    for (const [h, n] of [links.find(x => x[1]), links.filter(x => x[1]).at(-1), links[Math.floor(links.length / 2)]]) {
      await p.goto(base + h); if (n) assert.equal(parseInt(await count(p)), n, h); }
  }
  // Brooklyn CB16 got no answers for FY2025, so "neutral" for the whole city leaves it out.
  await p.goto(base + '/summary/?year=2025'); const h = await p.locator('#totals a', { hasText: 'neutral' }).getAttribute('href');
  assert.match(h, /xboard=BKCB16/); await p.goto(base + h); assert.ok(parseInt(await count(p)) > 2900);
});
test('dashboard: a filter that starts with ^ keeps only answers that begin that way', async t => {
  const p = await open(t, '/dashboard/?board=all&c_agencyresponse=' + encodeURIComponent('agency supports but cannot accommodate')), loose = parseInt(await count(p));
  await p.goto(base + '/dashboard/?board=all&c_agencyresponse=' + encodeURIComponent('^agency supports but cannot accommodate')); const strict = parseInt(await count(p));
  assert.ok(strict > 1000 && strict < loose); assert.match(await p.text('#chips'), /starts with “agency supports/); assert.match(new URL(p.url()).searchParams.get('c_agencyresponse'), /^\^/);
});
test('planner: a board without gaps says so', async t => {
  const p = await open(t, '/plan/'); await p.waitForSelector('.ov-b'); const u = await p.$$eval('.ov-b a', a => a.find(x => !x.querySelector('.t-gap')).getAttribute('href'));
  await p.goto(base + '/plan/' + u); assert.match(await p.text('.card.gaps .v'), /^0 of \d+ needs tracked$/);
});

test('home: a menu reaches every board without the map', async t => {
  const p = await open(t, '/'); assert.equal(await p.locator('#pick option').count(), 60);
  await p.selectOption('#pick', 'QCB2'); await p.waitForURL('**/dashboard/?board=QCB2');
});

test('home: links from when the dashboard lived there still work', async t => {
  const p = await open(t, '/?board=QCB2&year=2024'); await p.waitForURL('**/fy2024/?board=QCB2');
});

// ---- every page ------------------------------------------------------------------------------
const PAGES = ['', ...YEARS.map(y => y + '/'), 'stories/', 'summary/', 'plan/'];
test('every page has a link title, description and picture', () => {
  const png = fs.readFileSync(path.join(ROOT, 'preview.png'));
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1200, 630]);
  const seen = new Set();
  for (const u of PAGES) {
    const head = fs.readFileSync(path.join(ROOT, u, 'index.html'), 'utf8').split('</head>')[0], tag = k => (head.match(new RegExp(`<meta (?:name|property)="${k}" content="([^"]+)">`)) || [])[1];
    assert.equal(tag('og:title'), head.match(/<title>(.*?)<\/title>/)[1], u); assert.equal(tag('og:description'), tag('description'), u);
    assert.ok(tag('description').length > 80 && tag('description').length < 200, u); assert.equal(tag('og:image'), 'https://nyc-cb-budget-requests.vercel.app/preview.png');
    seen.add(tag('description'));
  }
  assert.equal(seen.size, PAGES.length);
});

const mail = async a => { await a.hover(); const u = new URL(await a.getAttribute('href')); return { to: u.pathname, body: u.searchParams.get('body') }; };
for (const u of ['/', '/dashboard/?board=QCB2', '/stories/?area=QCB2', '/plan/?board=QCB2', '/summary/?year=2026'])
  test(`${u}: "Report a mistake" opens an email that names the page`, async t => {
    const p = await open(t, u); await p.waitForTimeout(300);
    const m = await mail(p.locator('a.report:visible').first()); assert.match(m.to, /^[^@\s]+@[^@\s]+$/); assert.ok(m.body.endsWith('Page: ' + p.url()), m.body); assert.doesNotMatch(m.body, /Request:/);
  });
test('"Report a mistake" in the letter panel names the request, and follows the filters', async t => {
  const p = await open(t, SABBA); await p.locator('.fu-btn').first().click();
  assert.match((await mail(p.locator('#fuReport'))).body, /Request: Queens Community Board 2, FY2027, .*Sabba Park.*\nPage: /);
  await p.goto(base + '/dashboard/?board=QCB2'); await p.fill('#q', 'sidewalk'); await p.waitForFunction(() => /q=sidewalk/.test(location.search));
  assert.match((await mail(p.locator('a.report:visible').first())).body, /q=sidewalk/);
});

// statecapacityecosystem.com serves a copy of the pages from another folder: see Deploying in the README.
test('pages load only files beside them', () => {
  for (const u of PAGES) {
    const s = fs.readFileSync(path.join(ROOT, u, 'index.html'), 'utf8');
    assert.deepEqual((s.match(/(?:src|href)="\/(?!"|(?:dashboard|summary|plan|stories|fy20\d\d)\/)[^"]*"/g) || []), [], u);
    assert.deepEqual((s.match(/<script[^>]* src=|<link rel="stylesheet"/g) || []), [], u);
  }
  // What the copy job looks for on the home page. Without these it copies nothing.
  const home = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
  for (const s of ['<link rel="icon" href="data:,">', '<title>', '<p class="sub">']) assert.equal(home.split(s).length, 2, s);
  for (const d of ['stories', 'plan']) assert.deepEqual(fs.readdirSync(path.join(ROOT, d), { withFileTypes: true }).filter(e => e.isDirectory()).map(e => e.name), []);
});

for (const u of ['/', '/dashboard/?board=QCB2', '/stories/?area=QCB2', '/stories/?tab=topics', '/plan/?board=QCB2', '/summary/'])
  test(`${u} fits a phone`, async t => {
    const p = await open(t, u, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); await p.waitForTimeout(500);
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'the page scrolls sideways');
  });
