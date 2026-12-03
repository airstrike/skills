// Render a go/no-go memo (Markdown) to a two-page PDF: pandoc → HTML with memo.css → headless Chrome.
//   node build-memo.mjs <memo.md> [out.pdf] [--header="Apex — Internal — Confidential — 6 Oct 2026"] [--max-pages=2]
// Needs pandoc and puppeteer-core (resolved from --modules=<dir with node_modules>, default the prospectus repo).
// Fails (exit 2) when the PDF runs past --max-pages: cut words, never shrink the type.
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve, basename } from 'node:path';
import { tmpdir } from 'node:os';
const args = process.argv.slice(2), opt = (k, d) => (args.find((a) => a.startsWith(`--${k}=`)) || '').split('=').slice(1).join('=') || d;
const [mdArg, pdfArg] = args.filter((a) => !a.startsWith('--'));
if (!mdArg) { console.error('usage: build-memo.mjs <memo.md> [out.pdf] [--header=...] [--max-pages=2]'); process.exit(1); }
const md = resolve(mdArg), dir = dirname(md), pdf = resolve(pdfArg || md.replace(/\.md$/, '.pdf'));
const here = dirname(new URL(import.meta.url).pathname), css = `${here}/memo.css`;
const header = opt('header', 'Internal — Confidential'), maxPages = +opt('max-pages', 2);
const modules = opt('modules', '/Users/andy/projects/prospectus/projects/amwaj');
const html = `${tmpdir()}/${basename(md, '.md')}.memo.html`; // scratch, outside the repo
const fonts = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Instrument+Serif&family=Source+Serif+4:opsz,wght@8..60,400;8..60,650&display=swap">';
execFileSync('pandoc', [md, '-f', 'markdown', '-t', 'html5', '-s', '--columns=10000', '--embed-resources', '--resource-path', dir, '--css', css,
  '--metadata', `pagetitle=${basename(md, '.md')}`, '-o', html], { stdio: 'inherit', cwd: dir });
const page = readFileSync(html, 'utf8').replace('</head>', `${fonts}<style>@page{@top-left{content:${JSON.stringify(header)};font:500 7.5pt "Instrument Sans",sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#8a7a6a}}</style></head>`);
writeFileSync(html, page);
const require = createRequire(`${modules}/package.json`);
const puppeteer = require('puppeteer-core');
let free = () => {};
const slot = '/Users/andy/projects/prospectus/engine/context/tools/chrome-slot.mjs';
if (existsSync(slot)) free = await (await import(slot)).chromeSlot(); // at most 2 headless Chrome per machine
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--no-sandbox'] });
try {
  const p = await b.newPage();
  await p.goto('file://' + html, { waitUntil: 'networkidle0' });
  await p.evaluateHandle('document.fonts.ready');
  await p.pdf({ path: pdf, format: 'Letter', preferCSSPageSize: true, printBackground: true });
} finally { await b.close(); free(); }
const pages = (readFileSync(pdf, 'latin1').match(/\/Type\s*\/Page[^s]/g) || []).length;
console.log(`${pdf}  ${pages} page${pages === 1 ? '' : 's'}`);
if (pages > maxPages) { console.error(`over ${maxPages} pages: cut the text (sections 1-3 first), don't shrink the type`); process.exit(2); }
