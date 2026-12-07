// Makes the PNG and ICO files for the logo from the SVG sources in brand/, and copies the two SVGs
// the site uses. Run `npm run icons` after editing anything in brand/, then commit the results.
// It draws with the Chromium that the accessibility check already installs, so it needs no other tool.
//
// brand/ is the source of truth. Written to site/static/: favicon.svg, logo-mark.svg, favicon-16x16.png,
// favicon-32x32.png, favicon-48x48.png, favicon.ico, apple-touch-icon.png, icon-192.png, icon-512.png,
// social-preview.png.
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { chromium } from 'playwright';

const ROOT = resolve(import.meta.dirname, '..');
const BRAND = join(ROOT, 'brand');
const OUT = join(ROOT, 'site', 'static');
await mkdir(OUT, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage();

// Draw an SVG file at a given size and return PNG bytes.
async function render(svgFile, width, height = width) {
  let svg = await readFile(join(BRAND, svgFile), 'utf8');
  svg = svg.replace(/<svg\b([^>]*)>/, (_, attrs) =>
    `<svg${attrs.replace(/\s(width|height)="[^"]*"/g, '')} width="${width}" height="${height}" style="display:block">`);
  await page.setViewportSize({ width, height });
  await page.setContent(`<!DOCTYPE html><html><body style="margin:0;background:transparent">${svg}</body></html>`);
  return page.screenshot({ type: 'png', omitBackground: true, clip: { x: 0, y: 0, width, height } });
}

const jobs = [
  ['favicon-16x16.png', 'favicon-16.svg', 16],
  ['favicon-32x32.png', 'favicon.svg', 32],
  ['favicon-48x48.png', 'favicon.svg', 48],
  ['apple-touch-icon.png', 'mark-on-navy-square.svg', 180],
  ['icon-192.png', 'mark-on-navy-square.svg', 192],
  ['icon-512.png', 'mark-on-navy-square.svg', 512],
  ['social-preview.png', 'social-preview.svg', 1280, 640],
];
const made = {};
for (const [name, svg, w, h] of jobs) {
  made[name] = await render(svg, w, h);
  await writeFile(join(OUT, name), made[name]);
}
await browser.close();

// favicon.ico: three PNG-compressed images (16, 32, 48 px).
const sizes = [[16, 'favicon-16x16.png'], [32, 'favicon-32x32.png'], [48, 'favicon-48x48.png']];
const header = Buffer.alloc(6);
header.writeUInt16LE(1, 2);                       // type: icon
header.writeUInt16LE(sizes.length, 4);
let offset = 6 + 16 * sizes.length;
const entries = [];
for (const [size, name] of sizes) {
  const entry = Buffer.alloc(16);
  entry.writeUInt8(size, 0); entry.writeUInt8(size, 1);
  entry.writeUInt16LE(1, 4); entry.writeUInt16LE(32, 6);
  entry.writeUInt32LE(made[name].length, 8); entry.writeUInt32LE(offset, 12);
  offset += made[name].length;
  entries.push(entry);
}
await writeFile(join(OUT, 'favicon.ico'), Buffer.concat([header, ...entries, ...sizes.map(([, n]) => made[n])]));

await copyFile(join(BRAND, 'favicon.svg'), join(OUT, 'favicon.svg'));
await copyFile(join(BRAND, 'mark-cream.svg'), join(OUT, 'logo-mark.svg'));
console.log('Wrote the logo files to site/static/');
