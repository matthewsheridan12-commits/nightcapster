// Browser checks on the built site (_site/): an accessibility scan of every page in light
// and dark mode at desktop and phone width, plus checks of the behavior the site promises:
// it works with JavaScript off, the checklist remembers ticks in this browser only, the
// Wake-Up Call calculator gives the figures the build worked out, and no page talks to any
// other site.
//
// Usage: node tests/browser/check.mjs [--report FILE]
import { createServer } from 'node:http';
import { readFile, writeFile } from 'node:fs/promises';
import { existsSync, statSync } from 'node:fs';
import { extname, join, normalize, resolve } from 'node:path';
import { chromium } from 'playwright';
import { AxeBuilder } from '@axe-core/playwright';

const ROOT = resolve(import.meta.dirname, '..', '..');
const SITE = join(ROOT, '_site');
const config = await readFile(join(ROOT, 'site', 'config.yaml'), 'utf8');
const baseUrl = /^base_url:\s*"([^"]+)"/m.exec(config)[1];
const PREFIX = new URL(baseUrl).pathname;            // the path the site is served under
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.svg': 'image/svg+xml', '.xml': 'application/xml', '.txt': 'text/plain; charset=utf-8',
  '.json': 'application/json; charset=utf-8' };

// Serve _site/ under the same path GitHub Pages will use, so relative links are tested for real.
const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  let file = path.startsWith(PREFIX) ? normalize(join(SITE, path.slice(PREFIX.length))) : null;
  if (file && file.startsWith(SITE) && existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!file || !file.startsWith(SITE) || !existsSync(file)) {
    res.writeHead(404, { 'content-type': TYPES['.html'] });
    res.end(await readFile(join(SITE, '404.html')));
    return;
  }
  res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
  res.end(await readFile(file));
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const origin = `http://127.0.0.1:${server.address().port}`;
const home = origin + PREFIX;

const sitemap = await readFile(join(SITE, 'sitemap.xml'), 'utf8');
const pages = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1].slice(baseUrl.length));
pages.push('no-such-page/');                          // the 404 page, as a visitor would meet it

const failures = [];
const fail = (where, what) => { failures.push(`${where}: ${what}`); };
const report = { pages: pages.length, scans: 0, violations: 0, incomplete: 0, behavior: [] };
const behavior = (name, ok, detail = '') => {
  report.behavior.push({ name, ok, detail });
  if (!ok) fail('behavior', `${name} ${detail}`);
};

// What the build published for the Wake-Up Call page: its inputs, and worked examples.
const wakeData = JSON.parse(await readFile(join(SITE, 'data', 'wake-up-call.json'), 'utf8'));
const wakeExamples = JSON.parse(await readFile(join(SITE, 'data', 'wake-up-call-examples.json'), 'utf8')).examples;

const browser = await chromium.launch();

async function open(options = {}) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...options });
  const page = await context.newPage();
  const problems = [];
  page.on('console', m => { if (m.type() === 'error') problems.push(`console: ${m.text()}`); });
  page.on('pageerror', e => problems.push(`script error: ${e}`));
  page.on('request', r => { if (!r.url().startsWith(origin)) problems.push(`request to another site: ${r.url()}`); });
  return { context, page, problems };
}

// Move through a page with the keyboard from wherever focus is, until focus leaves the page.
// Returns what was reached, in order. A focused element with no outline is a failure.
async function walk(page, where, limit) {
  const reached = [];
  for (let i = 0; i < limit; i += 1) {
    await page.keyboard.press('Tab');
    const state = await page.evaluate(() => {
      const el = document.activeElement;
      if (el === document.body) return null;
      return { id: el.id, tag: el.tagName.toLowerCase(), type: el.type || '', name: el.name || '',
        inForm: !!el.closest('#wake-form'), outline: getComputedStyle(el).outlineStyle };
    });
    if (state === null) break;
    if (state.outline === 'none') { fail(where, `a focused element has no outline: ${state.tag}#${state.id}`); break; }
    reached.push(state);
  }
  return reached;
}

// Scan the page as it stands now and record what axe finds.
async function scan(page, where) {
  const results = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  report.scans += 1;
  report.incomplete += results.incomplete.length;
  for (const v of results.violations) {
    report.violations += 1;
    fail(where, `${v.id} (${v.impact}): ${v.help}; ${v.nodes.length} place(s), first: ${v.nodes[0].target.join(' ')}`);
  }
  for (const v of results.incomplete) {
    // "Incomplete" means axe could not decide. Print them so a person can look.
    console.log(`  needs a human look: ${where}: ${v.id}: ${v.nodes.length} place(s), first: ${v.nodes[0].target.join(' ')}`);
  }
}

// 1. Accessibility scan: WCAG 2.0, 2.1 and 2.2 at levels A and AA, plus axe's best-practice rules.
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'];
const VIEWS = { desktop: { width: 1280, height: 800 }, phone: { width: 390, height: 844 }, narrow: { width: 320, height: 640 } };
for (const path of pages) {
  for (const colorScheme of ['light', 'dark']) {
    for (const [view, viewport] of Object.entries(VIEWS)) {
      const where = `${path || 'home'} [${colorScheme}, ${view}]`;
      const { context, page, problems } = await open({ viewport, colorScheme });
      const response = await page.goto(home + path, { waitUntil: 'load' });
      if (path !== 'no-such-page/' && response.status() !== 200) fail(where, `HTTP ${response.status()}`);
      // Open every collapsed section so that what is inside is scanned too.
      await page.evaluate(() => document.querySelectorAll('details').forEach(d => { d.open = true; }));
      // Reflow: no sideways scrolling of the page, down to 320 px wide (WCAG 1.4.10).
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      if (overflow > 0) fail(where, `page scrolls sideways by ${overflow}px`);
      if (view !== 'narrow') await scan(page, where);
      for (const p of problems) {
        // The address that does not exist answers 404 on purpose; that one message is expected.
        if (path === 'no-such-page/' && p.includes('status of 404')) continue;
        fail(where, p);
      }
      await context.close();
    }
  }
}

// 2. With JavaScript off, the words are still there and the boxes still tick.
{
  const { context, page, problems } = await open({ javaScriptEnabled: false });
  for (const path of pages.filter(p => p !== 'no-such-page/')) {
    await page.goto(home + path);
    const words = (await page.locator('main').innerText()).split(/\s+/).length;
    if (words < 40) fail(`${path || 'home'} [no JavaScript]`, `only ${words} words in the main content`);
  }
  await page.goto(home + 'checklist/');
  const box = page.locator('.task input').first();
  await box.check();
  behavior('checklist ticks without JavaScript', await box.isChecked());
  behavior('checklist tools stay hidden without JavaScript', await page.locator('#checklist-tools').isHidden());
  behavior('a note explains that ticks are not saved without JavaScript', await page.locator('noscript').count() === 1);
  await page.goto(home + 'providers/');
  behavior('all provider entries show without JavaScript', await page.locator('.provider:visible').count() === await page.locator('.provider').count());
  await page.goto(home + 'wake-up-call/');
  behavior('the Wake-Up Call calculator stays hidden without JavaScript', await page.locator('#wake').isHidden());
  behavior('a note explains that the calculator needs JavaScript', await page.locator('noscript').count() === 1);
  behavior('the Wake-Up Call table shows every provider without JavaScript',
    await page.locator('.wake-table tbody tr:visible').count() === wakeData.providers.length,
    `${await page.locator('.wake-table tbody tr:visible').count()} of ${wakeData.providers.length}`);
  behavior('the Wake-Up Call table says unknown where the data gives no lag figure',
    await page.locator('.wake-table tbody tr', { hasText: 'Unknown: the data gives no figure.' }).count() ===
      wakeData.providers.filter(p => !Object.values(p.figures).some(f => f.group === 'lag')).length);
  behavior('the model notice shows without JavaScript', (await page.locator('main').innerText()).includes(wakeData.notice));
  for (const p of problems) fail('no JavaScript', p);
  await context.close();
}

// 3. The checklist remembers ticks in this browser, and nowhere else.
{
  const { context, page, problems } = await open();
  await page.goto(home + 'checklist/');
  const boxes = page.locator('.task input');
  const total = await boxes.count();
  await boxes.nth(0).check();
  await boxes.nth(3).check();
  behavior('progress counts ticks', (await page.locator('#progress').innerText()).startsWith(`2 of ${total} checked`));
  await page.reload();
  behavior('ticks survive a reload', await boxes.nth(0).isChecked() && await boxes.nth(3).isChecked() && !(await boxes.nth(1).isChecked()));
  const keys = await page.evaluate(() => Object.keys(window.localStorage));
  behavior('one localStorage key, nothing else stored', keys.length === 1 && keys[0] === 'nightcapster.checklist.v1', keys.join(','));
  behavior('no cookies are set', (await context.cookies()).length === 0 && await page.evaluate(() => document.cookie) === '');

  await page.locator('#services summary').click();
  const firstService = page.locator('#services input').first();
  const sectionId = await firstService.getAttribute('value');
  await firstService.uncheck();
  behavior('a service you do not use can be hidden', await page.locator(`section[aria-labelledby="${sectionId}"]`).isHidden());
  const shown = Number((await page.locator('#progress').innerText()).match(/of (\d+)/)[1]);
  behavior('hidden services are left out of the count', shown < total, `${shown} of ${total}`);
  await page.reload();
  behavior('the hidden service stays hidden after a reload', await page.locator(`section[aria-labelledby="${sectionId}"]`).isHidden());
  await page.locator('#services summary').click();
  await firstService.check();

  await page.locator('#reset').click();
  behavior('clear removes every tick', await page.locator('.task input:checked').count() === 0);
  behavior('clear offers an undo', await page.locator('#undo').isVisible());
  await page.locator('#undo').click();
  behavior('undo restores the ticks', await page.locator('.task input:checked').count() === 2);
  await page.locator('#reset').click();
  await page.reload();
  behavior('cleared ticks stay cleared after a reload', await page.locator('.task input:checked').count() === 0);

  // Keyboard: the space bar ticks a focused box.
  await boxes.nth(1).focus();
  await page.keyboard.press('Space');
  behavior('the keyboard can tick a box', await boxes.nth(1).isChecked());
  for (const p of problems) fail('checklist', p);
  await context.close();
}

// 4. Provider filters.
{
  const { context, page, problems } = await open();
  await page.goto(home + 'providers/');
  const total = await page.locator('.provider').count();
  await page.locator('#filter-name').fill('groq');
  behavior('the name filter narrows the list', await page.locator('.provider:visible').count() === 1);
  behavior('the filter says how many are shown', (await page.locator('#filter-count').innerText()) === `Showing 1 of ${total} providers.`);
  await page.locator('#filter-name').fill('');
  await page.locator('#filter-cap').selectOption({ index: 1 });
  const some = await page.locator('.provider:visible').count();
  behavior('the hard-cap filter narrows the list', some > 0 && some < total, `${some} of ${total}`);
  await page.locator('#filter-cap').selectOption('');
  behavior('clearing the filters shows everything', await page.locator('.provider:visible').count() === total);
  for (const p of problems) fail('providers', p);
  await context.close();
}

// 5. Keyboard and motion.
{
  const { context, page, problems } = await open({ reducedMotion: 'reduce' });
  await page.goto(home);
  await page.keyboard.press('Tab');
  const first = await page.evaluate(() => document.activeElement.className);
  behavior('the first Tab stop is the skip link', first === 'skip');
  const outline = await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle);
  behavior('the focused link has a visible outline', outline !== 'none', outline);
  await page.keyboard.press('Enter');
  behavior('the skip link moves focus to the content', await page.evaluate(() => document.activeElement.id) === 'main');
  // Every link and control on the home page can be reached with Tab, and shows where it is.
  // The video's own controls are Tab stops too; they are checked in section 8. The download link
  // inside <video> is fallback text that shows only where the browser cannot play the video.
  const count = await page.locator('main, footer').locator(':is(a[href], button, input, select, summary):not(video *)').count();
  const reached = (await walk(page, 'home', count + 5)).filter(r => r.tag !== 'video').length;
  behavior('every link after the skip link on the home page can be reached with Tab', reached === count, `${reached} of ${count}`);
  behavior('smooth scrolling is off when reduced motion is asked for',
    await page.evaluate(() => getComputedStyle(document.documentElement).scrollBehavior) === 'auto');
  for (const p of problems) fail('keyboard', p);
  await context.close();
}

// 6. Wake-Up Call: the calculator gives the figures the build worked out from the data.
{
  const WAKE = home + 'wake-up-call/';
  const money = value => (value === null ? '' : value.toFixed(2));
  const cards = page => page.evaluate(() => [...document.querySelectorAll('#wake-figures > li')].map(li => ({ ...li.dataset })));
  const provider = id => wakeData.providers.find(p => p.id === id);

  // Put one setup into the page and read back what it shows.
  const show = (page, example) => page.evaluate(ex => {
    const fire = (el, type) => el.dispatchEvent(new Event(type, { bubbles: true }));
    const pick = document.getElementById('wake-provider');
    pick.value = ex.provider;
    fire(pick, 'change');
    for (const [setting, option] of Object.entries(ex.choices)) {
      const box = document.getElementById(`wake-set-${setting}-${option}`);
      box.checked = true;
      fire(box, 'change');
    }
    for (const box of document.querySelectorAll('#wake-setup input[type=text]')) {
      box.value = ex.amounts[box.id.slice('wake-amount-'.length)] ?? '';
      fire(box, 'input');
    }
    const rate = document.getElementById('wake-rate');
    rate.value = ex.rate;
    fire(rate, 'input');
    // The sentence in the live region waits for a pause in typing. The button says it right away.
    document.getElementById('wake-form').requestSubmit();
    return {
      cards: [...document.querySelectorAll('#wake-figures > li')].map(li => ({ ...li.dataset })),
      // The figure as a visitor reads it: the amount, then any words that follow it.
      shown: [...document.querySelectorAll('#wake-figures > li .wake-amount')].map(p => [...p.childNodes].map(n => n.textContent).join(' ')),
      summary: document.getElementById('wake-summary').textContent,
      best: { ...document.getElementById('wake-best').dataset },
      // The sentence under the cards that sets the 48-hour figure beside nothing stopping spend, or null when it is not showing.
      compare: (box => (box && !box.hidden ? box.textContent : null))(document.getElementById('wake-compare')),
    };
  }, example);

  // Where the page cites its figures. A citation names a data field, a source and the date it
  // was read. It is either a list in each card, or one list under the cards when the three
  // would say the same thing. Every card also keeps its own line about the spend rate.
  const citations = page => page.evaluate(() => {
    const complete = node => !!node && !!node.querySelector('code') && !!node.querySelector('time[datetime]') &&
      !!node.querySelector('a[href^="https://"]');
    const entry = node => [...node.querySelectorAll('.cites li')].filter(item => item.textContent.startsWith('Provider entry '));
    const lines = node => [...node.querySelectorAll('.cites li')].map(item => item.textContent);
    const block = document.getElementById('wake-cites');
    const showing = !!block && !block.closest('[hidden]');
    return {
      shared: showing && entry(block).length === 1 && complete(entry(block)[0]),
      heading: showing && block.querySelector('h3') ? block.querySelector('h3').textContent : '',
      sharedLines: showing ? lines(block) : [],
      sharedLinks: showing ? [...block.querySelectorAll('.cites a')].map(a => a.href) : [],
      follows: showing && !!(document.getElementById('wake-figures').compareDocumentPosition(block) & Node.DOCUMENT_POSITION_FOLLOWING),
      cards: [...document.querySelectorAll('#wake-figures > li')].map(li => ({
        state: li.dataset.state,
        own: entry(li).length === 1 && complete(entry(li)[0]),
        entries: entry(li).length,
        lines: lines(li),
        rate: lines(li).filter(text => text.startsWith('Spend rate: ')).length,
        why: li.querySelector('.wake-why') ? li.querySelector('.wake-why').textContent : '',
      })),
    };
  });
  // A card with a figure is cited when its own list or the shared list is complete, and never by both.
  const isCited = (card, cites) => (card.own ? !cites.shared && cites.sharedLines.length === 0 : cites.shared && card.entries === 0);

  // 6a. Every worked example the build published gives the same answer in the browser.
  {
    const { context, page, problems } = await open();
    await page.goto(WAKE);
    let agree = 0;
    let worded = 0;
    let compared = 0;
    let cited = 0;
    let sharedLists = 0;
    let ownLists = 0;
    const uncited = [];
    const differ = [];
    const misworded = [];
    const miscompared = [];
    for (const ex of wakeExamples) {
      const seen = await show(page, ex);
      const want = ex.windows.map(w => [String(w.hours), w.state, money(w.amount), String(w.unknown_overshoot), money(w.at_most), w.binding ?? ''].join('|'));
      const got = seen.cards.map(c => [c.hours, c.state, c.amount, c.unknown, c.atMost, c.binding].join('|'));
      const wantBest = ex.best
        ? [ex.best.setting, ex.best.option, money(ex.best.amount), money(ex.best.at_most), money(ex.best.saving)].join('|')
        : '||||';
      const gotBest = [seen.best.setting, seen.best.option, seen.best.amount, seen.best.atMost, seen.best.saving].join('|');
      const same = want.join(';') === got.join(';') && wantBest === gotBest && ex.not_compared.join(',') === seen.best.notCompared;
      // The words on the page: the rate as typed, and each figure as the build words it.
      const wantShown = ex.windows.map(w => (w.state === 'needs_amount' ? 'Not worked out yet' : w.shown)).join(';');
      if (seen.summary === ex.summary && seen.shown.join(';') === wantShown && seen.summary.includes(` at ${ex.rate_shown} an hour, `)) worded += 1;
      else if (misworded.length < 3) misworded.push(`${ex.provider} (${ex.label}, rate ${ex.rate}): build "${ex.summary}" [${wantShown}]; browser "${seen.summary}" [${seen.shown.join(';')}]`);
      // The sentence that compares the 48-hour figure with nothing stopping spend: the build's words, or no sentence.
      if (seen.compare === ex.comparison) compared += 1;
      else if (miscompared.length < 3) miscompared.push(`${ex.provider} (${ex.label}, rate ${ex.rate}): build "${ex.comparison}"; browser "${seen.compare}"`);
      // Every figure has a citation, in its own card or in the one list under the cards.
      const cites = await citations(page);
      const figures = cites.cards.filter(c => c.state !== 'needs_amount');
      if (cites.cards.length === 3 && figures.every(c => isCited(c, cites)) && cites.cards.every(c => c.rate === 1)) cited += 1;
      else if (uncited.length < 3) uncited.push(`${ex.provider} (${ex.label}, rate ${ex.rate})`);
      if (figures.length && cites.shared) sharedLists += 1;
      if (figures.length && figures.every(c => c.own)) ownLists += 1;
      if (same) agree += 1;
      else if (differ.length < 3) differ.push(`${ex.provider} (${ex.label}, rate ${ex.rate}): build ${want.join(';')} best ${wantBest}; browser ${got.join(';')} best ${gotBest}`);
    }
    behavior('the calculator agrees with every worked example the build published',
      wakeExamples.length > 0 && agree === wakeExamples.length, `${agree} of ${wakeExamples.length}. ${differ.join(' // ')}`);
    behavior('the page words the rate and every figure as the build does, for every worked example',
      worded === wakeExamples.length, `${worded} of ${wakeExamples.length}. ${misworded.join(' // ')}`);
    behavior('the page compares the 48-hour figure with nothing stopping spend as the build does, for every worked example',
      compared === wakeExamples.length, `${compared} of ${wakeExamples.length}. ${miscompared.join(' // ')}`);
    behavior('the worked examples cover a setup with that comparison and a setup without it',
      wakeExamples.some(e => typeof e.comparison === 'string' && e.comparison.startsWith('With nothing stopping spend, ')) &&
      wakeExamples.some(e => e.comparison === null));
    behavior('every figure in every worked example has a citation, in its card or in one list under the cards',
      cited === wakeExamples.length, `${cited} of ${wakeExamples.length}. ${uncited.join(' // ')}`);
    behavior('the worked examples cover citations shown once and citations shown card by card',
      sharedLists > 0 && ownLists > 0, `${sharedLists} shown once, ${ownLists} card by card`);
    behavior('the worked examples cover every provider', new Set(wakeExamples.map(e => e.provider)).size === wakeData.providers.length);

    // A rate is shown as it was typed, and a figure under one cent is never shown as zero.
    const quiet = wakeData.providers.find(p => p.model.stops.length && wakeExamples.some(e => e.provider === p.id && e.windows.every(w => w.state === 'no_stop')));
    const open0 = wakeExamples.find(e => e.provider === quiet.id && e.windows.every(w => w.state === 'no_stop'));
    for (const [typed, shown] of [['0.004', 'US$0.004'], ['1.005', 'US$1.005'], ['1,714.884167', 'US$1,714.884167']]) {
      const seen = await show(page, { ...open0, rate: typed });
      behavior(`a rate typed as ${typed} is shown as ${shown} an hour`, seen.summary.startsWith(`${quiet.short_name} at ${shown} an hour, `), seen.summary);
    }
    const tiny = await show(page, { ...open0, rate: '0.004' });
    behavior('a figure under one cent is shown as less than one cent, not as zero',
      tiny.shown[0] === 'less than US$0.01' && tiny.summary.includes('less than US$0.01 after 1 hour') && !/US\$0( |$)/.test(tiny.shown.join(' ')) &&
      !tiny.summary.includes('US$0 '), `${tiny.shown.join(';')} | ${tiny.summary}`);
    behavior('the calculator stores nothing in this browser',
      await page.evaluate(() => window.localStorage.length + window.sessionStorage.length) === 0);
    behavior('the calculator sets no cookies', (await context.cookies()).length === 0 && await page.evaluate(() => document.cookie) === '');
    for (const p of problems) fail('wake-up-call examples', p);
    await context.close();
  }

  // 6b. The reported Gemini case, with only what the data records.
  {
    const { context, page, problems } = await open();
    await page.goto(WAKE);
    const incident = wakeData.incidents.find(i => i.id === '2026-02-gemini-82k');
    const google = provider('google');
    await page.locator('#wake-provider').selectOption('google');
    await page.locator(`button.start[data-incident="${incident.id}"]`).click();
    behavior('an incident button fills in the rate the incident implies', await page.locator('#wake-rate').inputValue() === incident.rate_text);
    // The starting Google setup at that rate: the first tier cap, set beside nothing stopping spend.
    const usd = value => 'US$' + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const compare = page.locator('#wake-compare');
    const wantCompare = `With nothing stopping spend, 48 hours at this rate would be ${usd(incident.amount_usd)}. ` +
      `In this setup it is ${google.figures.tier1_cap.display} plus an unknown overshoot.`;
    behavior('Gemini case: under the cards, the starting setup is compared with nothing stopping spend',
      await compare.count() === 1 && await compare.isVisible() && await compare.innerText() === wantCompare &&
      await page.evaluate(() => document.getElementById('wake-figures').nextElementSibling.id) === 'wake-compare',
      `${await compare.count() ? await compare.textContent() : 'no #wake-compare'} against ${wantCompare}`);
    await page.locator('label[for="wake-set-tier-none"]').click();
    behavior('Gemini case: with nothing stopping spend there is no comparison',
      await compare.count() === 1 && await compare.isHidden() && await compare.textContent() === '');
    let shown = await cards(page);
    behavior('Gemini case: no cap, alerts only, at the reported rate gives the reported amount after 48 hours',
      shown.length === 3 && shown[2].hours === '48' && shown[2].state === 'no_stop' && shown[2].amount === money(incident.amount_usd),
      `${shown[2]?.amount} against ${money(incident.amount_usd)}`);
    behavior('Gemini case: the rate is cited to the incident and its source',
      await page.locator('#wake-figures > li').nth(2).locator('.cites code', { hasText: incident.id }).count() === 1 &&
      await page.locator('#wake-figures > li').nth(2).locator(`.cites a[href="${incident.sources[0].url}"]`).count() === 1);
    await page.locator('label[for="wake-set-billing-prepay"]').click();
    shown = await cards(page);
    behavior('Gemini case: prepaid credits cannot reach the reported amount',
      Number(shown[2].amount) <= google.figures.prepaid_max.value && Number(shown[2].amount) < incident.amount_usd, shown[2].amount);
    await page.locator('label[for="wake-set-billing-postpay"]').click();
    await page.locator('label[for="wake-set-tier-t1"]').click();
    shown = await cards(page);
    behavior('Gemini case: the first tier cap with no automatic increase cannot reach the reported amount',
      shown[2].amount === money(google.figures.tier1_cap.value) && shown[2].binding === 'tier1', `${shown[2].amount} ${shown[2].binding}`);
    behavior('an overshoot the data gives no figure for is called unknown, not zero',
      shown[2].unknown === 'true' && await page.locator('#wake-figures > li').nth(2).locator('.wake-plus').innerText() === 'plus an unknown overshoot');
    // Where the first tier figure can be too low: the note, in the data's words, and the incident it links.
    const floor = page.locator('#wake-notes-list li', { hasText: 'Automatic upgrades are documented' });
    const floorText = await floor.innerText();
    behavior('Google, first tier: the note says when the figure is a floor, in the data\'s words',
      await floor.count() === 1 && floorText.includes(`The ${google.figures.tier1_cap.display} Tier 1 figure holds only for an account that has not met`) &&
      floorText.includes('it is a floor, not a maximum') &&
      floorText.includes('Google confirmed that usage driven by an attacker triggered an automatic raise'), floorText);
    const related = floor.locator('a');
    const target = await related.getAttribute('href');
    const answer = await page.request.get(new URL(target, page.url()).href);
    behavior('the note links an incident page that exists',
      await related.count() === 1 && wakeData.incidents.some(i => target.endsWith(`incidents/${i.id}/`)) && answer.status() === 200, `${target} ${answer.status()}`);
    await page.locator('label[for="wake-set-tier-t2"]').click();
    behavior('on the second tier the note about upgrades stays, without the first-tier sentence',
      await page.locator('#wake-notes-list li', { hasText: 'Automatic upgrades are documented' }).count() === 1 &&
      await page.locator('#wake-notes-list li', { hasText: 'Tier 1 figure' }).count() === 0);
    await page.locator('label[for="wake-set-tier-t1"]').click();
    let best = await page.locator('#wake-best-text').innerText();
    behavior('a change is not compared while the amount it needs is missing, and the page says so',
      (await page.locator('#wake-best').getAttribute('data-setting')) === '' && best.includes('48-hour') && best.includes('Not compared, because an amount is missing'), best);
    await page.locator('#wake-amount-project_cap_amount').fill(String(google.figures.tier1_cap.value));
    best = await page.locator('#wake-best-text').innerText();
    behavior('the page names the single change that helps the 48-hour figure most, and by how much',
      (await page.locator('#wake-best').getAttribute('data-setting')) === 'project_cap' && best.includes('48-hour') && best.includes('known limit on the overshoot'), best);
    const none = wakeData.providers.find(p => p.model.settings.length === 0);
    await page.locator('#wake-provider').selectOption(none.id);
    for (const a of none.model.amounts) await page.locator(`#wake-amount-${a.id}`).fill(String(google.figures.tier1_cap.value));
    best = await page.locator('#wake-best-text').innerText();
    behavior('where the data covers no setting that can be changed, the page says none',
      (await page.locator('#wake-best').getAttribute('data-setting')) === '' && best.startsWith('The data covers no setting you can change'), best);
    for (const p of problems) fail('wake-up-call Gemini case', p);
    await context.close();
  }

  // 6c. Labels, the live region, citations and mistakes in what is typed.
  {
    const { context, page, problems } = await open();
    await page.goto(WAKE);
    behavior('the calculator shows when JavaScript is on', await page.locator('#wake').isVisible());
    behavior('the answer is announced in a live region', await page.locator('#wake-summary[role="status"]').count() === 1);
    behavior('the page asks for a rate before it shows any figure',
      (await page.locator('#wake-summary').innerText()).includes('Type a spend rate') && await page.locator('#wake-figures').isHidden());
    let unlabelled = [];
    for (const p of wakeData.providers) {
      await page.locator('#wake-provider').selectOption(p.id);
      unlabelled = unlabelled.concat(await page.evaluate(() => {
        const missing = [];
        for (const box of document.querySelectorAll('#wake-form input, #wake-form select')) {
          if (!box.labels.length || !box.labels[0].textContent.trim()) missing.push(box.id);
        }
        for (const group of document.querySelectorAll('#wake-form fieldset')) {
          if (!group.querySelector('legend') || !group.querySelector('legend').textContent.trim()) missing.push(group.id);
        }
        return missing;
      }));
    }
    behavior('every control in the calculator has a label, for every provider', unlabelled.length === 0, unlabelled.join(','));

    await page.locator('#wake-provider').selectOption('groq');
    const before = await page.locator('#wake-summary').innerText();
    await page.locator('#wake-rate').fill('250');
    // The sentence follows once typing has paused.
    await page.waitForFunction(text => document.getElementById('wake-summary').innerText !== text, before, { timeout: 5000 }).catch(() => {});
    const after = await page.locator('#wake-summary').innerText();
    behavior('the live region changes when the figures change', after !== before && after.includes('after 48 hours'), after);
    // The three windows rest on the same fields here, so the citation is shown once, under the cards.
    const groq = provider('groq');
    let cites = await citations(page);
    let cited = cites.cards.map(c => isCited(c, cites));
    behavior('every figure names its data field, its source and the date it was read', cited.length === 3 && cited.every(Boolean), cited.join(','));
    behavior('citations that are the same for all three windows are shown once, under the cards',
      cites.shared && cites.follows && cites.heading === 'Where these figures come from' &&
      cites.cards.every(c => c.entries === 0) && cites.sharedLines.length === 1 &&
      cites.sharedLines[0].startsWith(`Provider entry ${groq.id}, `) &&
      groq.sources.every(s => cites.sharedLinks.includes(s.url)) && cites.sharedLinks.length === groq.sources.length,
      `heading "${cites.heading}"; ${cites.sharedLines.length} line(s) under the cards; ${cites.cards.map(c => c.entries).join(',')} in the cards`);
    behavior('each card keeps its note on what stopped spend and its spend-rate line',
      cites.cards.length === 3 && cites.cards.every(c => c.why.trim() !== '' && c.rate === 1 && c.lines.length === 1),
      cites.cards.map(c => c.lines.length).join(','));
    await scan(page, 'wake-up-call/ [citations shown once]');

    // Where the windows rest on different things, each card keeps its own list.
    const mixed = wakeExamples.find(e => e.provider === 'google' && e.windows[0].state === 'not_reached' && e.windows[2].binding === 'project_cap');
    if (!mixed) fail('wake-up-call form', 'no worked example where one window is stopped by a typed cap and another is not');
    else {
      await show(page, mixed);
      cites = await citations(page);
      cited = cites.cards.map(c => isCited(c, cites));
      const typedCap = cites.cards.map(c => c.lines.some(text => text.startsWith('Cap or balance amount: typed by you')));
      behavior('every figure still has a citation when the windows cite different things', cited.length === 3 && cited.every(Boolean), cited.join(','));
      behavior('citations that differ between windows stay in their own cards',
        !cites.shared && cites.sharedLines.length === 0 && cites.cards.every(c => c.own && c.rate === 1 && c.why.trim() !== '') &&
        typedCap.join(',') === 'false,true,true', `${cites.sharedLines.length} line(s) under the cards; typed cap cited: ${typedCap.join(',')}`);
      await scan(page, 'wake-up-call/ [citations card by card]');
      await show(page, { ...mixed, provider: 'groq', choices: {}, amounts: {}, rate: '250' });
    }
    const typed = await page.locator('#wake-figures > li').first().locator('.cites li').first().innerText();
    behavior('a typed rate is labelled as an assumption', typed.includes('typed by you') && typed.includes('assumption'), typed);
    behavior('the model notice sits with the figures', (await page.locator('#wake-results').innerText()).includes(wakeData.notice));

    await page.locator('#wake-rate').fill('lots');
    behavior('a rate that is not a number is explained in words',
      await page.locator('#wake-rate-error').isVisible() && await page.locator('#wake-rate').getAttribute('aria-invalid') === 'true' &&
      (await page.locator('#wake-rate').getAttribute('aria-describedby')).includes('wake-rate-error') &&
      await page.locator('#wake-figures').isHidden());
    await scan(page, 'wake-up-call/ [a mistake in the rate]');
    await page.locator('#wake-rate').fill('250');
    behavior('fixing the rate clears the message',
      await page.locator('#wake-rate-error').isHidden() && await page.locator('#wake-rate').getAttribute('aria-invalid') === null);
    for (const p of problems) fail('wake-up-call form', p);
    await context.close();
  }

  // 6c2. The live region is rewritten once typing pauses, not on every keystroke, so a screen
  // reader announces the answer once. The page's clock is held still here, so nothing that
  // waits can run until the check lets time pass.
  {
    const { context, page, problems } = await open();
    const start = Date.now();
    await page.clock.install({ time: start });
    await page.goto(WAKE);
    await page.clock.pauseAt(start + 60 * 60 * 1000);
    const google = provider('google');
    const usd = value => 'US$' + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    await page.locator('#wake-provider').selectOption('google');
    await page.locator('label[for="wake-set-tier-none"]').click();      // nothing stops spend: each figure is the rate times the time
    await page.evaluate(() => {
      const box = document.getElementById('wake-summary');
      window.wakeUpdates = [];
      new MutationObserver(() => window.wakeUpdates.push(box.textContent))
        .observe(box, { childList: true, characterData: true, subtree: true });
    });
    const updates = () => page.evaluate(() => window.wakeUpdates.slice());

    const typed = '1714.88';
    const followed = [];
    await page.locator('#wake-rate').focus();
    for (let i = 1; i <= typed.length; i += 1) {
      await page.keyboard.press(typed[i - 1]);
      const first = (await cards(page))[0];
      followed.push(!!first && first.hours === '1' && first.amount === money(Number(typed.slice(0, i))));
    }
    behavior('the figures follow every keystroke', typed.length === 7 && followed.every(Boolean), followed.join(','));
    let seen = await updates();
    behavior('the live region is not rewritten while a rate is being typed', seen.length === 0, `${seen.length} update(s) after ${typed.length} keystrokes`);
    await page.clock.runFor(400);
    seen = await updates();
    behavior('the live region still waits 400 ms after the last keystroke', seen.length === 0, `${seen.length} update(s)`);
    await page.clock.runFor(200);
    seen = await updates();
    const rate = Number(typed);
    const wantSummary = `${google.short_name} at US$1,714.88 an hour, in this setup: ` +
      wakeData.windows_hours.map(h => `${usd(Math.round(rate * h * 100) / 100)} after ${h} ${h === 1 ? 'hour' : 'hours'}`).join('; ') + '.';
    behavior('typing a 7-character rate rewrites the live region once, not seven times', seen.length === 1, `${seen.length} update(s)`);
    behavior('after the pause the live region gives the answer for the rate as typed',
      await page.locator('#wake-summary').innerText() === wantSummary, `${await page.locator('#wake-summary').innerText()} against ${wantSummary}`);
    await page.clock.runFor(5000);
    behavior('nothing more is announced after the pause', (await updates()).length === 1, `${(await updates()).length} update(s)`);

    // The button, a choice and a change of provider say the answer right away, and only once.
    await page.keyboard.press('1');
    await page.keyboard.press('Enter');
    seen = await updates();
    behavior('the button rewrites the live region right away',
      seen.length === 2 && seen[1].includes(' at US$1,714.881 an hour, '), `${seen.length} update(s): ${seen[seen.length - 1]}`);
    await page.clock.runFor(5000);
    behavior('the answer the button gave is not announced again when the pause ends', (await updates()).length === 2, `${(await updates()).length} update(s)`);
    await page.locator('label[for="wake-set-tier-t1"]').click();
    seen = await updates();
    behavior('a choice rewrites the live region right away',
      seen.length === 3 && seen[2].includes(`${google.figures.tier1_cap.display} plus an unknown overshoot after 48 hours`), `${seen.length} update(s): ${seen[seen.length - 1]}`);
    const groq = provider('groq');
    await page.locator('#wake-provider').selectOption('groq');
    seen = await updates();
    behavior('a change of provider rewrites the live region right away',
      seen.length === 4 && seen[3].startsWith(`${groq.short_name} at `), `${seen.length} update(s): ${seen[seen.length - 1]}`);
    // An amount box waits for a pause too.
    await page.locator('label[for="wake-set-limit-on"]').click();
    const amountBox = page.locator('#wake-amount-limit_amount');
    await amountBox.focus();
    for (const key of '400') await page.keyboard.press(key);
    const during = (await updates()).length;
    await page.clock.runFor(600);
    seen = await updates();
    behavior('typing a cap amount rewrites the live region once, after the pause',
      during === 5 && seen.length === 6 && seen[5].startsWith(`${groq.short_name} at `) && !seen[5].includes('not typed yet'),
      `${during} before the pause, ${seen.length} after: ${seen[seen.length - 1]}`);
    for (const p of problems) fail('wake-up-call live region', p);
    await context.close();
  }

  // How the focused element shows that it has focus: an outline or a box-shadow, and the
  // contrast of the outline against the page behind it.
  const focusMark = page => page.evaluate(() => {
    const el = document.activeElement;
    const style = getComputedStyle(el);
    const outlined = style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) > 0;
    const channels = color => color.match(/[\d.]+/g).slice(0, 3).map(Number);
    const light = color => {
      const [r, g, b] = channels(color).map(v => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const a = light(style.outlineColor);
    const b = light(getComputedStyle(document.body).backgroundColor);
    return {
      id: el.id,
      visible: outlined || style.boxShadow !== 'none',
      outline: `${style.outlineStyle} ${style.outlineWidth} ${style.outlineColor}`,
      shadow: style.boxShadow,
      contrast: outlined ? (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) : 0,
    };
  });

  // 6d. The whole calculator works from the keyboard.
  {
    const { context, page, problems } = await open();
    await page.goto(WAKE);
    await page.locator('#wake-provider').selectOption('google');
    await page.locator('.skip').focus();
    await page.keyboard.press('Enter');
    const expected = await page.evaluate(() => {
      const visible = el => !el.closest('[hidden]');
      const form = document.getElementById('wake-form');
      return [...form.querySelectorAll('select, input[type=text], button')].filter(visible).length +
        [...form.querySelectorAll('fieldset')].filter(visible).length;      // one stop for each group of choices
    });
    const reached = (await walk(page, 'wake-up-call/', 200)).filter(r => r.inForm && r.tag !== 'a');
    const groups = new Set(reached.filter(r => r.type === 'radio').map(r => r.name));
    const stops = reached.filter(r => r.type !== 'radio').length + groups.size;
    behavior('every control in the calculator can be reached with the keyboard and shows where it is',
      stops === expected && reached.some(r => r.id === 'wake-rate') && reached.some(r => r.type === 'submit'), `${stops} of ${expected}`);

    await page.locator('#wake-set-budget-alerts').focus();
    await page.keyboard.press('ArrowDown');
    behavior('arrow keys move between choices', await page.locator('#wake-set-budget-cap').isChecked());
    await page.locator('#wake-set-billing-postpay').focus();
    behavior('a choice that depends on another stays hidden until it applies', await page.locator('#wake-set-auto_reload').isHidden());
    await page.keyboard.press('ArrowDown');
    behavior('choosing with the keyboard shows the choices that now apply',
      await page.locator('#wake-set-billing-prepay').isChecked() && await page.locator('#wake-set-auto_reload').isVisible());
    await page.locator('#wake-rate').focus();
    await page.keyboard.type('1000');
    await page.keyboard.press('Enter');
    behavior('Enter shows the figures and moves to the answer',
      await page.evaluate(() => document.activeElement.id) === 'wake-results-title' && await page.locator('#wake-figures > li').count() === 3);
    const landed = await focusMark(page);
    behavior('after Enter in the rate box, the answer heading shows that it has focus',
      landed.id === 'wake-results-title' && landed.visible, `${landed.id}: outline ${landed.outline}, box-shadow ${landed.shadow}`);
    await page.locator('button.start').first().focus();
    await page.keyboard.press('Space');
    behavior('an incident button works from the keyboard',
      await page.locator('#wake-rate').inputValue() === await page.locator('button.start').first().getAttribute('data-rate'));
    for (const p of problems) fail('wake-up-call keyboard', p);
    await context.close();
  }

  // 6d2. The heading that takes focus after "Show the bill" shows it in light and dark mode,
  // whether the button was pressed from the keyboard or clicked, at 3:1 or better against the page.
  for (const colorScheme of ['light', 'dark']) {
    const { context, page, problems } = await open({ colorScheme });
    await page.goto(WAKE);
    await page.locator('#wake-rate').focus();
    await page.keyboard.type('1000');
    await page.keyboard.press('Enter');
    const keyed = await focusMark(page);
    behavior(`the answer heading has a focus outline of 3:1 or better after a keyboard submit [${colorScheme}]`,
      keyed.id === 'wake-results-title' && keyed.visible && keyed.contrast >= 3,
      `${keyed.id}: outline ${keyed.outline}, contrast ${keyed.contrast.toFixed(2)}`);
    await page.locator('#wake-rate').focus();
    await page.locator('#wake-form button[type=submit]').click();
    const clicked = await focusMark(page);
    behavior(`the answer heading has a focus outline of 3:1 or better after the button is clicked [${colorScheme}]`,
      clicked.id === 'wake-results-title' && clicked.visible && clicked.contrast >= 3,
      `${clicked.id}: outline ${clicked.outline}, contrast ${clicked.contrast.toFixed(2)}`);
    await scan(page, `wake-up-call/ with the answer heading focused [${colorScheme}]`);
    for (const p of problems) fail(`wake-up-call focus [${colorScheme}]`, p);
    await context.close();
  }

  // 6e. Accessibility scan and reflow with an answer on the page, since the first scan saw it empty.
  for (const colorScheme of ['light', 'dark']) {
    for (const [view, viewport] of Object.entries(VIEWS)) {
      const where = `wake-up-call/ with figures [${colorScheme}, ${view}]`;
      const { context, page, problems } = await open({ viewport, colorScheme });
      await page.goto(WAKE);
      const example = wakeExamples.find(e => e.provider === 'google' && e.windows.some(w => w.unknown_overshoot));
      if (!example) fail(where, 'no worked example for Google with an unknown overshoot');
      else await show(page, example);
      await page.evaluate(() => document.querySelectorAll('details').forEach(d => { d.open = true; }));
      if (await page.locator('#wake-figures > li').count() !== 3) fail(where, 'the figures are not showing');
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      if (overflow > 0) fail(where, `page scrolls sideways by ${overflow}px`);
      if (view !== 'narrow') await scan(page, where);
      for (const p of problems) fail(where, p);
      await context.close();
    }
  }
}

// 7. $51 Self-Check: the page shows the verdicts the build worked out, quotes the data, and
// keeps nothing. Every verdict is read from the build's own data script, never worked out here.
{
  const SELF = home + '51-self-check/';
  const selfText = await readFile(join(SITE, 'assets', 'js', 'self-check-data.js'), 'utf8');
  const selfData = JSON.parse(/window\.NIGHTCAPSTER_SELF_CHECK = (\{.*\});\s*$/s.exec(selfText)[1]);
  const defaults = Object.fromEntries(selfData.checks.map(c => [c.id, c.default]));

  // Choose a provider and answers, press the button, and read the report back.
  const selfReport = (page, providerId, answers) => page.evaluate(({ providerId, answers }) => {
    const fire = (el, type) => el.dispatchEvent(new Event(type, { bubbles: true }));
    const pick = document.getElementById('self-provider');
    pick.value = providerId;
    fire(pick, 'change');
    for (const [check, answer] of Object.entries(answers)) {
      const box = document.getElementById(`self-${check}-${answer}`);
      box.checked = true;
      fire(box, 'change');
    }
    document.getElementById('self-form').requestSubmit();
    return {
      shown: !document.getElementById('self-results').hidden,
      rows: [...document.querySelectorAll('#self-rows > li')].map(li => ({
        check: li.dataset.check,
        answer: li.dataset.answer,
        state: li.dataset.state,
        label: li.querySelector('.self-state-label').textContent,
        answerText: li.querySelector('.self-answer').textContent,
        reason: li.querySelector('.self-reason').textContent,
        quotes: [...li.querySelectorAll('.self-quoted')].map(q => q.textContent),
        checked: (li.querySelector('.self-checked time') || {}).getAttribute?.('datetime') ?? null,
        links: [...li.querySelectorAll('.self-sources a')].map(a => a.getAttribute('href')),
        reads: [...li.querySelectorAll('.self-sources time')].map(x => x.getAttribute('datetime')),
        steps: li.querySelectorAll('.self-steps li').length,
        confirmedNote: li.querySelectorAll('.self-confirmed-note').length,
        order: [...li.children].map(c => c.className),
      })),
      byHand: [...document.querySelectorAll('#self-by-hand li')].map(li => li.textContent),
      summary: document.getElementById('self-summary').textContent,
      notice: (document.querySelector('#self-results [role="note"]') || {}).textContent,
      focused: document.activeElement.id,
    };
  }, { providerId, answers });

  // 7a. Every provider, every answer of every check (one check varied at a time).
  {
    const { context, page, problems } = await open();
    await page.goto(SELF);
    behavior('the self-check form shows when JavaScript is on', await page.locator('#self').isVisible());
    behavior('the self-check summary is a live region', await page.locator('#self-summary[role="status"]').count() === 1);
    let tried = 0;
    let agree = 0;
    const differ = [];
    let quoted = 0;
    const misquoted = [];
    for (const p of selfData.providers) {
      for (const check of selfData.checks) {
        for (const answer of check.answers) {
          const seen = await selfReport(page, p.id, { ...defaults, [check.id]: answer.id });
          tried += 1;
          const row = seen.rows.find(r => r.check === check.id);
          const want = p.checks[check.id].verdicts[answer.id];
          const ok = seen.shown && seen.rows.length === selfData.checks.length && row &&
            row.state === want.state && row.label === selfData.states[want.state].label &&
            row.answer === answer.id && row.answerText === `Your answer: ${answer.label}` &&
            row.reason === selfData.reasons[want.reason] &&
            (want.state === 'confirmed' ? row.steps === 0 && row.confirmedNote === 1 : row.steps === check.steps.length && row.confirmedNote === 0);
          if (ok) agree += 1;
          else if (differ.length < 3) differ.push(`${p.id} ${check.id}=${answer.id}: want ${want.state}, got ${row && row.state} "${row && row.label}"`);
        }
      }
      // With the default answers: every row quotes the data, dates it and lists every source.
      const seen = await selfReport(page, p.id, defaults);
      const sources = p.sources.map(s => s.url).join(' ');
      const reads = p.sources.map(s => s.accessed).join(' ');
      const good = seen.rows.every(r => {
        const info = p.checks[r.check];
        const texts = info.quotes.length ? info.quotes.map(q => q.text) : ['The data file holds no text for this check.'];
        return r.quotes.join('|') === texts.join('|') && r.checked === p.last_verified &&
          r.links.join(' ') === sources && r.reads.join(' ') === reads &&
          r.order.join(',') === 'self-row-title,self-answer,self-reason,self-data,self-change';
      }) && seen.byHand.join('|') === p.verify_by_hand.join('|') && seen.notice === selfData.notice &&
        seen.summary.includes(p.name);
      if (good) quoted += 1;
      else if (misquoted.length < 3) misquoted.push(p.id);
    }
    behavior('the self-check shows the state the build holds, for every provider and every answer',
      tried > 0 && agree === tried, `${agree} of ${tried}. ${differ.join(' // ')}`);
    behavior('every self-check row quotes the data word for word, with the checked-on date and every source',
      quoted === selfData.providers.length, `${quoted} of ${selfData.providers.length}. ${misquoted.join(', ')}`);

    // Changing anything hides the old report.
    await selfReport(page, selfData.providers[0].id, defaults);
    await page.locator(`label[for="self-reload-on"]`).click();
    behavior('changing an answer hides the self-check report',
      await page.locator('#self-results').isHidden() && (await page.locator('#self-summary').textContent()) === '');
    await selfReport(page, selfData.providers[0].id, defaults);
    await page.locator('#self-provider').selectOption(selfData.providers[1].id);
    behavior('changing the provider hides the self-check report', await page.locator('#self-results').isHidden());

    // No provider chosen: an error tied to the select, and focus on the select.
    await page.locator('#self-provider').selectOption('');
    await page.locator('#self-form button[type=submit]').click();
    behavior('with no provider chosen, an error is tied to the select and focus moves to it',
      await page.locator('#self-provider-error').isVisible() &&
      (await page.locator('#self-provider').getAttribute('aria-describedby')) === 'self-provider-error' &&
      await page.evaluate(() => document.activeElement.id) === 'self-provider' &&
      await page.locator('#self-results').isHidden());

    behavior('the self-check stores nothing in this browser',
      await page.evaluate(() => window.localStorage.length + window.sessionStorage.length) === 0);
    behavior('the self-check sets no cookies', (await context.cookies()).length === 0 && await page.evaluate(() => document.cookie) === '');
    behavior('the self-check writes nothing to the address bar', page.url() === SELF);
    for (const p of problems) fail('self-check', p);    // includes any request to another site
    await context.close();
  }

  // 7b. The keyboard alone: choose, answer, press Enter, and land on the results heading.
  for (const colorScheme of ['light', 'dark']) {
    const { context, page, problems } = await open({ colorScheme });
    await page.goto(SELF);
    await page.locator('#self-provider').focus();
    await page.keyboard.press('ArrowDown');
    const picked = await page.locator('#self-provider').inputValue();
    let outlines = true;
    const stops = [];
    for (let i = 0; i < 12; i += 1) {
      await page.keyboard.press('Tab');
      const s = await page.evaluate(() => ({ id: document.activeElement.id, type: document.activeElement.type,
        name: document.activeElement.name, outline: getComputedStyle(document.activeElement).outlineStyle }));
      if (s.outline === 'none') outlines = false;
      stops.push(s);
      if (s.type === 'submit') break;
    }
    // Tab moves group to group; arrows choose within a group.
    const groups = stops.filter(s => s.type === 'radio').map(s => s.name);
    await page.locator('#self-limit-unsure').focus();
    await page.keyboard.press('ArrowUp');
    const arrowed = await page.locator('#self-limit-none').isChecked();
    await page.locator('#self-form button[type=submit]').focus();
    await page.keyboard.press('Enter');
    const landed = await page.evaluate(() => {
      const el = document.activeElement;
      const style = getComputedStyle(el);
      return { id: el.id, outline: style.outlineStyle, width: parseFloat(style.outlineWidth) };
    });
    behavior(`the self-check works from the keyboard alone and focus lands on the results heading [${colorScheme}]`,
      picked !== '' && outlines && groups.join(',') === selfData.checks.map(c => `self-${c.id}`).join(',') && arrowed &&
      landed.id === 'self-results-title' && landed.outline !== 'none' && landed.width > 0 &&
      await page.locator('#self-results').isVisible(),
      `${picked} ${groups.join(',')} ${arrowed} ${JSON.stringify(landed)}`);
    for (const p of problems) fail(`self-check keyboard [${colorScheme}]`, p);
    await context.close();
  }

  // 7c. Accessibility scan, with nothing chosen and with a report showing: no violations and
  // nothing left undecided on this page. Reflow down to 320 px.
  for (const colorScheme of ['light', 'dark']) {
    for (const [view, viewport] of Object.entries(VIEWS)) {
      for (const withReport of [false, true]) {
        const where = `51-self-check/${withReport ? ' with a report' : ''} [${colorScheme}, ${view}]`;
        const { context, page, problems } = await open({ viewport, colorScheme });
        await page.goto(SELF);
        if (withReport) {
          const p = selfData.providers.find(e => Object.values(e.checks).some(c => c.verdicts.hard?.state === 'confirmed')) || selfData.providers[0];
          await selfReport(page, p.id, { ...defaults, limit: 'none', reload: 'off' });
        }
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        if (overflow > 0) fail(where, `page scrolls sideways by ${overflow}px`);
        if (view !== 'narrow') {
          const results = await new AxeBuilder({ page }).withTags(TAGS).analyze();
          report.scans += 1;
          report.violations += results.violations.length;
          report.incomplete += results.incomplete.length;
          for (const v of results.violations) fail(where, `${v.id} (${v.impact}): ${v.help}; first: ${v.nodes[0].target.join(' ')}`);
          for (const v of results.incomplete) fail(where, `axe could not decide ${v.id}; first: ${v.nodes[0].target.join(' ')}`);
        }
        for (const p of problems) fail(where, p);
        await context.close();
      }
    }
  }

  // 7d. Without JavaScript: the form is hidden, and the notice, the three meanings, the four
  // checks and the table of every provider are there.
  {
    const { context, page, problems } = await open({ javaScriptEnabled: false });
    await page.goto(SELF);
    const main = await page.locator('main').innerText();
    behavior('the self-check form stays hidden without JavaScript', await page.locator('#self').isHidden());
    behavior('the self-check notice, the three meanings and the four checks show without JavaScript',
      main.includes(selfData.notice) && Object.values(selfData.states).every(s => main.includes(s.meaning)) &&
      selfData.checks.every(c => main.includes(c.question)) && await page.locator('.self-notice').first().isVisible());
    behavior('the self-check table shows every provider without JavaScript',
      await page.locator('.self-table tbody tr:visible').count() === selfData.providers.length);
    for (const p of problems) fail('self-check without JavaScript', p);
    await context.close();
  }
}

// 8. The demo video on the home page: native controls, captions, nothing fetched until play,
// nothing from another site, and the controls can be reached with the keyboard.
{
  const { context, page, problems } = await open();
  const requests = [];
  page.on('request', r => requests.push(r.url()));
  let videoBytes = 0;
  page.on('response', async r => {
    if (r.url().endsWith('.mp4')) videoBytes += Number(r.headers()['content-length'] ?? 0);
  });
  await page.goto(home, { waitUntil: 'load' });
  await page.waitForTimeout(1500);
  const video = page.locator('main video');
  const attrs = await video.evaluate(v => ({
    controls: v.hasAttribute('controls'), preload: v.getAttribute('preload'), playsinline: v.hasAttribute('playsinline'),
    autoplay: v.hasAttribute('autoplay'), loop: v.hasAttribute('loop'), muted: v.hasAttribute('muted'), paused: v.paused,
  }));
  behavior('the home page has one video', await video.count() === 1);
  behavior('the home page video has controls, preload="none" and playsinline, and does not play by itself',
    attrs.controls && attrs.preload === 'none' && attrs.playsinline && !attrs.autoplay && !attrs.loop && !attrs.muted && attrs.paused,
    JSON.stringify(attrs));
  const track = await page.locator('main video track').evaluateAll(ts => ts.map(t => ({
    kind: t.kind, srclang: t.srclang, isDefault: t.default, state: t.readyState, cues: t.track.cues ? t.track.cues.length : 0 })));
  behavior('the home page video has one English captions track, on by default, that loads',
    track.length === 1 && track[0].kind === 'captions' && track[0].srclang === 'en' && track[0].isDefault && track[0].state === 2 && track[0].cues > 0,
    JSON.stringify(track));
  const mp4 = requests.filter(u => u.endsWith('.mp4'));
  behavior('loading the home page does not download the video before play is pressed',
    mp4.length === 0 && videoBytes === 0, `${mp4.length} request(s) for the MP4, ${videoBytes} bytes`);
  const away = requests.filter(u => !u.startsWith(origin));
  behavior('the home page with the video makes no request to another site', away.length === 0, away.join(', '));
  // Tab from the top of the page until focus is inside the video's controls.
  let reachedVideo = false;
  let outlined = false;
  for (let i = 0; i < 80 && !reachedVideo; i += 1) {
    await page.keyboard.press('Tab');
    const state = await page.evaluate(() => ({ tag: document.activeElement.tagName.toLowerCase(),
      outline: getComputedStyle(document.activeElement).outlineStyle }));
    if (state.tag === 'video') { reachedVideo = true; outlined = state.outline !== 'none'; }
  }
  behavior('the video\'s controls can be reached with the keyboard, and show where focus is', reachedVideo && outlined);
  for (const p of problems) fail('home video', p);
  await context.close();
}

// 9. The note under the demo video has a visible "Download the video" link. Tab from the top of
// the page until it has focus, at every width in light and dark, and check it shows where it is.
for (const colorScheme of ['light', 'dark']) {
  for (const [view, viewport] of Object.entries(VIEWS)) {
    const where = `home download link [${colorScheme}, ${view}]`;
    const { context, page, problems } = await open({ viewport, colorScheme });
    await page.goto(home, { waitUntil: 'load' });
    const isDownload = 'a[href$="assets/video/nightcapster-demo.mp4"]:not(video *)';
    const links = await page.locator(isDownload).evaluateAll(els => els.map(a => ({
      text: a.textContent.trim(), inNote: !!a.closest('.demo-note') })));
    let reached = null;
    for (let i = 0; i < 80 && !reached; i += 1) {
      await page.keyboard.press('Tab');
      reached = await page.evaluate(selector => {
        const el = document.activeElement;
        if (!el.matches(selector) || !el.closest('.demo-note')) return null;
        const style = getComputedStyle(el);
        return { text: el.textContent.trim(), outline: style.outlineStyle, width: parseFloat(style.outlineWidth) };
      }, isDownload);
    }
    const visible = reached !== null && await page.locator(`.demo-note ${isDownload}`).isVisible();
    behavior(`the visible "Download the video" link under the video can be reached with Tab and shows where focus is [${colorScheme}, ${view}]`,
      links.length === 1 && links[0].text === 'Download the video' && links[0].inNote &&
      reached !== null && reached.text === 'Download the video' && visible && reached.outline !== 'none' && reached.width > 0,
      `${JSON.stringify(links)} ${JSON.stringify(reached)} visible: ${visible}`);
    for (const p of problems) fail(where, p);
    await context.close();
  }
}

// 10. The demo video sits near the top of the home page: its section starts within one and a half
// screens of the top, at desktop and phone width, and its poster loads from the site itself.
for (const [view, viewport] of [['desktop', VIEWS.desktop], ['phone', VIEWS.phone]]) {
  const { context, page, problems } = await open({ viewport });
  let posterStatus = 0;
  page.on('response', r => { if (r.url().endsWith('assets/video/poster.jpg')) posterStatus = r.status(); });
  await page.goto(home, { waitUntil: 'load' });
  const spot = await page.evaluate(() => ({
    top: Math.round(document.querySelector('.home-video').getBoundingClientRect().top + window.scrollY),
    afterHero: document.querySelector('.hero').nextElementSibling === document.querySelector('.home-video') }));
  behavior(`the demo video section starts within one and a half screens of the top of the home page [${view}]`,
    spot.afterHero && spot.top <= viewport.height * 1.5, `${spot.top}px down, ${viewport.height}px screen, directly after the hero: ${spot.afterHero}`);
  behavior(`the demo video poster loads [${view}]`, posterStatus === 200, `HTTP ${posterStatus}`);
  for (const p of problems) fail(`home video position [${view}]`, p);
  await context.close();
}

// 11. The phone menu: one compact row until it is opened, then all the links with room to tap.
// It works the same with JavaScript off, because the browser itself opens and closes it.
for (const colorScheme of ['light', 'dark']) {
  for (const [view, viewport] of [['phone', VIEWS.phone], ['narrow', VIEWS.narrow]]) {
    const where = `phone menu [${colorScheme}, ${view}]`;
    const { context, page, problems } = await open({ viewport, colorScheme });
    await page.goto(home + 'providers/', { waitUntil: 'load' });
    const button = page.getByRole('button', { name: 'Menu', exact: true });
    const menu = page.locator('#site-menu');
    // What a screen reader is told, read from the browser's own accessibility tree.
    const cdp = await context.newCDPSession(page);
    const expanded = async () => {
      const { nodes } = await cdp.send('Accessibility.getFullAXTree');
      return nodes.find(n => n.role?.value === 'button' && n.name?.value === 'Menu')?.properties.find(p => p.name === 'expanded')?.value.value;
    };
    const row = await page.evaluate(() => {
      const box = s => document.querySelector(s).getBoundingClientRect();
      return { header: box('.site-header').height, brandRight: box('.brand').right, left: box('.menu-button').left, tall: box('.menu-button').height };
    });
    behavior(`${where}: closed, the header is one row with the name left and the button right`,
      !await menu.isVisible() && await expanded() === false && row.header <= 72 && row.brandRight < row.left && row.tall >= 44, JSON.stringify(row));

    await button.focus();
    await page.keyboard.press('Enter');
    const links = await menu.locator('a').evaluateAll(els => els.map(a => {
      const r = a.getBoundingClientRect();
      return { current: a.getAttribute('aria-current'), text: a.textContent, height: r.height, bottom: r.bottom };
    }));
    behavior(`${where}: Enter opens it, showing all seven links at least 44px tall and the current page marked`,
      await menu.isVisible() && await expanded() === true && links.length === 7 && links.every(l => l.height >= 44 && l.bottom <= viewport.height) &&
      links.filter(l => l.current === 'page').map(l => l.text).join() === 'Provider facts', JSON.stringify(links));
    await scan(page, `${where}, open`);
    await page.keyboard.press('Tab');
    behavior(`${where}: Tab goes from the button to the first link`,
      await page.evaluate(() => document.activeElement === document.querySelector('#site-menu a')));
    await page.keyboard.press('Escape');
    behavior(`${where}: Escape closes it and focus returns to the button`,
      !await menu.isVisible() && await button.evaluate(el => el === document.activeElement));

    await button.click();
    await page.mouse.click(viewport.width / 2, viewport.height - 10);
    behavior(`${where}: a tap outside closes it`, !await menu.isVisible());
    await button.click();
    await button.click();
    behavior(`${where}: a second tap on the button closes it`, !await menu.isVisible());
    await button.click();
    await menu.getByRole('link', { name: 'Method' }).click();
    await page.waitForURL('**/method/');
    behavior(`${where}: a link goes to its page, with the menu closed`, !await menu.isVisible());
    for (const p of problems) fail(where, p);
    await context.close();
  }
}
{
  const { context, page } = await open({ viewport: VIEWS.phone, javaScriptEnabled: false });
  await page.goto(home);
  await page.getByRole('button', { name: 'Menu', exact: true }).click();
  behavior('the phone menu opens without JavaScript', await page.locator('#site-menu a').first().isVisible());
  await page.setViewportSize(VIEWS.desktop);
  await page.goto(home);
  behavior('on a desktop the links are in the header and there is no menu button',
    await page.locator('#site-menu a').last().isVisible() && !await page.locator('.menu-button').isVisible());
  await context.close();
}

await browser.close();
server.close();

const reportArg = process.argv.indexOf('--report');
if (reportArg !== -1) await writeFile(process.argv[reportArg + 1], JSON.stringify(report, null, 1) + '\n');

console.log(`${report.scans} accessibility scans of ${report.pages} pages (light and dark, desktop and phone): ` +
  `${report.violations} violations, ${report.incomplete} items axe could not decide.`);
console.log(`${report.behavior.filter(b => b.ok).length} of ${report.behavior.length} behavior checks passed.`);
if (failures.length) {
  console.error(`\n${failures.length} problem(s):`);
  for (const f of failures) console.error(`  ${f}`);
  process.exit(1);
}
