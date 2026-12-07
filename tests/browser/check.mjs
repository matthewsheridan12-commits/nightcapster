// Browser checks on the built site (_site/): an accessibility scan of every page in light
// and dark mode at desktop and phone width, plus checks of the behavior the site promises:
// it works with JavaScript off, the checklist remembers ticks in this browser only, and
// no page talks to any other site.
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
  '.svg': 'image/svg+xml', '.xml': 'application/xml', '.txt': 'text/plain; charset=utf-8' };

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
      if (view !== 'narrow') {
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
  const count = await page.locator('main, footer').locator('a[href], button, input, select, summary').count();
  let reached = 0;
  for (let i = 0; i < count + 5; i += 1) {
    await page.keyboard.press('Tab');
    const state = await page.evaluate(() => {
      const el = document.activeElement;
      return el === document.body ? null : getComputedStyle(el).outlineStyle;
    });
    if (state === null) break;
    if (state === 'none') { fail('home', 'a focused element has no outline'); break; }
    reached += 1;
  }
  behavior('every link after the skip link on the home page can be reached with Tab', reached === count, `${reached} of ${count}`);
  behavior('smooth scrolling is off when reduced motion is asked for',
    await page.evaluate(() => getComputedStyle(document.documentElement).scrollBehavior) === 'auto');
  for (const p of problems) fail('keyboard', p);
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
