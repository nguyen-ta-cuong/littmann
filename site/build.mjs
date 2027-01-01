// Builds the website into build/site, a folder that any static host can serve as it is.
//
//   node site/build.mjs [--out FOLDER] [--url https://example.com] [--no-wasm] [--app FILE]
//
// It takes Blood (see `toolchain` in workspace.blood), `wasm-ld` (`brew install lld`) and Node 22 or later,
// and no packages. `BLOOD_DB` names another store for the compiler. With `--no-wasm` the modules of the last
// build stay, which is enough after a change to a page. With `--app` the app in the page is that file, and not
// made of these sources. `--url` is where the site will be: search engines and previews in chats want full
// addresses, and without it the pages say none.
//
// Two things can be missing in a checkout, and then the site is one without them: the disk image, which takes the
// signature of a maintainer, and the film, which is not in git and comes from the website.
import { execFile } from 'node:child_process'
import { createHash } from 'node:crypto'
import { cp, mkdir, readFile, readdir, rename, rm, stat, writeFile } from 'node:fs/promises'
import { homedir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'
import { gzipSync } from 'node:zlib'
import { render } from './markdown.mjs'
import { newsOf } from './news.mjs'
import { guard, measure, prove } from './terminal.mjs'

const run = promisify(execFile)
const ROOT = fileURLToPath(new URL('..', import.meta.url))
const HERE = join(ROOT, 'site')
const args = process.argv.slice(2)
const option = name => (args.includes(name) ? args[args.indexOf(name) + 1] : undefined)
const OUT = resolve(option('--out') ?? join(ROOT, 'build', 'site'))
const URL_ = (option('--url') ?? '').replace(/\/$/, '')
const fail = why => { console.error(`build.mjs: ${why}`); process.exit(1) }

/** The folder of a package of Blood, as package.lock pins it. */
async function packageOf(name) {
  const lock = await readFile(join(ROOT, 'package.lock'), 'utf8')
  const found = new RegExp(`name: "${name.replace('.', '\\.')}"\\n[\\s\\S]*?hash: "blake3:([0-9a-f]+)"`).exec(lock)
  const at = join(process.env.BLOOD_PKG_CACHE ?? join(homedir(), '.cache', 'blood', 'v1', 'pkgs'), found?.[1] ?? 'none')
  await stat(at).catch(() => fail(`${name} is not on this Mac. Run \`blood pkg fetch\`.`))
  return at
}

/** Replaces `from`, which has to be there exactly once. */
function patch(text, from, to, where) {
  if (text.split(from).length !== 2) fail(`${where} of Blood's web host has changed. Look at what this patch is for, and adapt it:\n${from}`)
  return text.replace(from, () => to)
}

/** The modules, where each goes in the site, and how it is built. The window of the app is as small as the compiler can make it: that is 30% less to
 * load, and still draws a picture in one or two milliseconds. */
const MODULES = [['site.pulse', 'wasm/pulse.wasm', []], ['site.demo', 'demo/surface.wasm', ['--opt', 'z']]]

async function modules() {
  const blood = process.env.BLOOD ?? join(homedir(), '.blood', 'bin', 'blood')
  const store = process.env.BLOOD_DB ? ['--db', process.env.BLOOD_DB] : [], app = option('--app')
  // Runs that share a store take turns, so one comes after the other.
  for (const [name, to, how] of MODULES) {
    await mkdir(dirname(join(OUT, to)), { recursive: true })
    if (app && name === 'site.demo') { await cp(app, join(OUT, to)); continue }
    await run(blood, [...store, 'build', name, '--emit', 'cdylib', '--target', 'wasm32-unknown-unknown', ...how, '-o', join(OUT, to)], { cwd: ROOT, maxBuffer: 1 << 26 }).catch(e => fail(`${name} does not build:\n${e.stdout}${e.stderr}`))
  }
}

/** Blood's own host for `pkg/ui` in a browser, with two changes. */
async function host() {
  const js = join(await packageOf('ui.web'), 'js'), to = join(OUT, 'demo', 'ui')
  await mkdir(to, { recursive: true })
  for (const name of ['abi', 'editor', 'host', 'render', 'trap', 'window']) {
    let text = await readFile(join(js, `${name}.js`), 'utf8')
    // It knows how wide text is only roughly, and cuts words that are some points wider.
    if (name === 'render') text = patch(text, '      ink.rect(x, y, w, h)\n      ink.clip()\n    }\n    ink.font', '      ink.rect(x - 14, y, w + 28, h)\n      ink.clip()\n    }\n    ink.font', 'render.js')
    // It has no drawings for the symbols of macOS. The page has (demo/symbols.js).
    if (name === 'host') text = patch(text, 'lastInterleaved = !!draw(frame, width, height, scale, { baseInk: ink, overlayInk, showShapes, showLabels })', 'lastInterleaved = !!draw(frame, width, height, scale, { baseInk: ink, overlayInk, showShapes, showLabels })\n    globalThis.drawSymbols?.(ink, frame, scale)', 'host.js')
    await writeFile(join(to, `${name}.js`), text)
  }
  await cp(join(await packageOf('ui'), 'linux', 'shaders.wgsl.inc'), join(to, 'ui.wgsl'))
  await writeFile(join(to, 'LICENSE.txt'), `The files in this folder are from Blood (https://github.com/anomalyco/blood), with small changes that\nsite/build.mjs makes.\n\n${await readFile(join(homedir(), '.blood', 'default', 'LICENSE'), 'utf8').catch(() => 'MIT License. Copyright (c) 2026 Anomaly')}`)
}

/**
 * Gets the film, and answers whether there is one. In git, each new film would add 25 MB for good, so git has only its sum, in
 * film.json. Without a network there is still a site, but not one that site/publish.sh takes.
 */
async function film() {
  const at = join(HERE, 'page', 'media', 'film.mp4')
  const { sha256 } = JSON.parse(await readFile(join(HERE, 'page', 'media', 'film.json'), 'utf8'))
  const is = data => data !== null && createHash('sha256').update(data).digest('hex') === sha256
  const here = await readFile(at).catch(() => null)
  if (is(here)) return true
  console.log('Fetching the film from littmann.dev, 25 MB')
  const got = await fetch('https://littmann.dev/media/film.mp4').then(async r => (r.ok ? Buffer.from(await r.arrayBuffer()) : null)).catch(() => null)
  if (!is(got)) {
    const named = 'the film that film.json names'
    console.warn(here ? `site/page/media/film.mp4 is not ${named}, and ${got ? 'neither is the one on littmann.dev' : 'littmann.dev did not answer'}.`
      : `The film is missing. ${got ? `The one on littmann.dev is not ${named}` : 'littmann.dev did not answer'}.`)
    return here !== null
  }
  if (here) {
    // Somebody may have made it, and film.json does not know.
    await mkdir(join(ROOT, 'build'), { recursive: true })
    await rename(at, join(ROOT, 'build', 'film-before.mp4'))
    console.warn('site/page/media/film.mp4 was not the film that film.json names. It is build/film-before.mp4 now.')
  }
  await writeFile(at, got)
  return true
}

/** Every file below a folder, by its path in there. */
async function files(at, inside = '') {
  const out = []
  for (const e of await readdir(join(at, inside), { withFileTypes: true })) {
    const path = join(inside, e.name)
    if (e.name.startsWith('.')) continue
    e.isDirectory() ? out.push(...(await files(at, path))) : out.push(path)
  }
  return out
}

/** What the pages say about the app that changes from build to build. */
async function facts() {
  const version = /TOOL_VERSION: str = "(.*)"/.exec(await readFile(join(ROOT, 'core', 'ir', 'values.blood'), 'utf8'))?.[1] ?? fail('no version in core/ir/values.blood')
  // What site/release.sh wrote down about this version. Until then, the app that was built last has to do.
  const about = await readFile(join(ROOT, 'build', 'releases', version, 'about.json'), 'utf8').then(JSON.parse, () => ({}))
  let bytes = about.app_bytes ?? 0
  const app = join(ROOT, 'build', 'Littmann.app')
  if (!bytes) for (const f of await files(app).catch(() => [])) bytes += (await stat(join(app, f))).size
  // The app for others, which site/release.sh makes. The newest one has an address that stays, and each version one of its
  // own, which Homebrew takes. Without it, the buttons lead to how to install one.
  const image = join(ROOT, 'build', 'Littmann.dmg'), there = await readFile(image).catch(() => null)
  if (there) {
    // Those before it stay where they were, for as long as build/releases has them. In a copy of the project that folder may be a
    // link to the real one. As a link in OUT, what is written next would replace files that are out.
    await cp(join(ROOT, 'build', 'releases'), join(OUT, 'download'), { recursive: true, dereference: true }).catch(() => {})
    for (const to of ['latest', version]) { await mkdir(join(OUT, 'download', to), { recursive: true }); await writeFile(join(OUT, 'download', to, 'littmann.dmg'), there) }
    // This is what the app asks for when it looks for a newer version, and what Homebrew does (`release_in` in
    // apps/mac/update.blood, `livecheck` in site/host/littmann.rb). Without what a version needs, somebody could get one
    // that does not start. site/release.sh writes it down, and only the first four versions are from before that.
    const macos = about.macos ?? (/^0\.1\.[0-3]$/.test(version) ? '15.0' : fail(`build/releases/${version}/about.json is not there. For a version that is out, take it from ${URL_ || 'https://littmann.dev'}/download/${version}/about.json`))
    await writeFile(join(OUT, 'download', 'latest.json'), `${JSON.stringify({ version, url: `${URL_}/download/${version}/littmann.dmg`, sha256: createHash('sha256').update(there).digest('hex'), bytes: there.length, macos, news: await newsOf(version) }, null, 2)}\n`)
  } else console.warn('build/Littmann.dmg is not there, so "Download" leads to the docs. site/release.sh makes it.')
  const film = await readFile(join(HERE, 'page', 'media', 'film.json'), 'utf8').then(JSON.parse, () => ({ length: '1:15', text: '' }))
  return {
    VERSION: version, APP_SIZE: bytes ? (bytes / 1e6).toFixed(1) : '6.6', SPEED: SPEED,
    DOWNLOAD: there ? 'download/latest/littmann.dmg' : 'docs/#install', DOWNLOAD_ATTR: there ? ' download' : '',
    CHECKSUM: there ? createHash('sha256').update(there).digest('hex') : 'SHA256-OF-THE-IMAGE',
    FILM_LENGTH: film.length, FILM_TEXT: film.text,
    TERMINAL_MEASURE: measure, TERMINAL_PROVE: prove, TERMINAL_CI: guard,
  }
}

/** The full analysis of `bench.main` on an M3 Pro, 2026-12-26: a 500 MB app without asset catalogs, its 200 MB linker
 * map, and a snapshot, median 356 ms. */
const SPEED = '0.36 s'

// GitHub writes `${{ … }}` in small letters, so its own braces stay.
const fill = (text, values) => text.replace(/\{\{([A-Z_]+)\}\}/g, (all, name) => values[name] ?? fail(`nothing to put in for ${all}`))

async function pages(known) {
  const part = async name => readFile(join(HERE, 'parts', `${name}.html`), 'utf8')
  const [head, top, foot, guide] = await Promise.all(['head', 'top', 'foot', 'guide'].map(part))
  /** A whole page from its middle. `up` leads from there to the front page. */
  const whole = (body, about, up) => {
    const address = URL_ ? `<link rel="canonical" href="${URL_}/${about.path}">\n<meta property="og:url" content="${URL_}/${about.path}">\n<meta property="og:image" content="${URL_}/assets/card.jpg">\n<meta name="twitter:image" content="${URL_}/assets/card.jpg">` : ''
    const values = { ...known, UP: up, GET: `${up}${known.DOWNLOAD}`, TITLE: about.title, ABOUT: about.about, ADDRESS: address, EXTRA: about.extra ?? '', HERE_DOCS: about.path.startsWith('docs') ? ' aria-current="page"' : '' }
    return fill(`${head}${top}${body}${foot}`, values)
  }
  await writeFile(join(OUT, 'index.html'), whole(await readFile(join(HERE, 'page', 'index.html'), 'utf8'), { path: '', title: 'Littmann. Listen to your app.', about: 'A native Mac app that shows what makes your iOS app big, and what can safely go. Drop in an .ipa or an archive. What is in your app never leaves your Mac.', extra: '<link rel="stylesheet" href="css/front.css">\n<link rel="preload" href="wasm/pulse.wasm" as="fetch" type="application/wasm" crossorigin>' }, './'))
  await writeFile(join(OUT, '404.html'), whole('<main class="wrap lost" id="main"><h1>No <em>pulse.</em></h1><p>There is no page here. <a href="/">Go to the front page</a>, or <a href="/docs/">look in the docs</a>.</p></main>', { path: '404.html', title: 'No pulse here · Littmann', about: 'There is no page here.' }, '/'))

  // The docs, in the order of their file names.
  const docs = []
  for (const name of (await readdir(join(HERE, 'docs'))).filter(n => n.endsWith('.md')).sort()) {
    const text = fill(await readFile(join(HERE, 'docs', name), 'utf8'), known)
    const [, front, body] = /^---\n([\s\S]*?)\n---\n([\s\S]*)$/.exec(text) ?? fail(`docs/${name} has no front matter`)
    const about = Object.fromEntries(front.split('\n').map(l => [l.slice(0, l.indexOf(':')).trim(), l.slice(l.indexOf(':') + 1).trim()]))
    // `04b-dead-code.md` comes after `04-findings.md`.
    const slug = name.replace(/^\d+[a-z]?-/, '').replace(/\.md$/, '')
    docs.push({ ...about, body, at: slug === 'start' ? 'docs' : `docs/${slug}`, ...render(body) })
  }
  const index = []
  for (const [i, d] of docs.entries()) {
    const up = d.at === 'docs' ? '../' : '../../'
    const link = to => (to.at === 'docs' ? `${up}docs/` : `${up}${to.at}/`)
    const aside = docs.map(o => `<li${o === d ? ' class="here"' : ''}><a href="${link(o)}"${o === d ? ' aria-current="page"' : ''}>${o.name}</a>${o === d && d.heads.length > 1 ? `<ul>${d.heads.map(h => `<li><a href="#${h.id}">${h.html}</a></li>`).join('')}</ul>` : ''}</li>`).join('\n')
    const next = docs[i + 1], before = docs[i - 1]
    const way = `<nav class="way" aria-label="Next pages">${before ? `<a href="${link(before)}"><span>Before</span>${before.name}</a>` : '<i></i>'}${next ? `<a href="${link(next)}"><span>Next</span>${next.name}</a>` : ''}</nav>`
    const html = d.html.replaceAll('href="/', `href="${up}`)
    const body = fill(guide, { TITLE: d.title.replace(/\*(.+?)\*/g, '<em>$1</em>'), LEAD: render(d.lead ?? '').html.replace(/^<p>|<\/p>\s*$/g, '').replaceAll('href="/', `href="${up}`), ASIDE: aside, BODY: html, WAY: way, UP: up })
    await mkdir(join(OUT, d.at), { recursive: true })
    await writeFile(join(OUT, d.at, 'index.html'), whole(body, { path: `${d.at}/`, title: `${d.name} · Littmann`, about: d.about, extra: `<link rel="stylesheet" href="${up}css/docs.css">\n<script type="module" src="${up}js/docs.js"></script>` }, up))
    for (const h of d.sections) index.push({ page: d.name, title: h.title, at: `${d.at}/${h.id ? `#${h.id}` : ''}`, text: h.text })
  }
  await writeFile(join(OUT, 'docs', 'search.json'), JSON.stringify(index))
  // For agents: everything in one file that needs no browser.
  await writeFile(join(OUT, 'llms.txt'), `# Littmann\n\n> ${docs[0].about}\n\nVersion ${known.VERSION}. A Mac app and the command \`littmann\`, which measure a built iOS app and the Xcode project that it was made from, and say what the app runs when it starts (\`littmann record\`, \`littmann launch\`). What is in them never leaves the machine. \`littmann agent-guide\` prints the contract of the command.\n\n${docs.map(d => `# ${d.name}\n\n${d.body.trim()}`).join('\n\n')}\n`)
  await writeFile(join(OUT, 'licenses.txt'), (await run('sh', [join(ROOT, 'licenses', 'all.sh')])).stdout)
  if (URL_) await writeFile(join(OUT, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${['', ...docs.map(d => `${d.at}/`)].map(p => `<url><loc>${URL_}/${p}</loc></url>`).join('\n')}\n</urlset>\n`)
  await writeFile(join(OUT, 'robots.txt'), `User-agent: *\nAllow: /\n${URL_ ? `Sitemap: ${URL_}/sitemap.xml\n` : ''}`)
  return docs.length
}

/**
 * What the host sends along with each file, in the form of Cloudflare (`_headers`). A page may only load what is on this
 * site, so that it cannot ask another server even by mistake, and only run the script that stands in its own head.
 * Cloudflare puts a script of its own into pages, for analytics, unless they say `no-transform`. As it does not compress
 * what says so, the large files take that back.
 */
async function headers() {
  const own = /<script>([\s\S]*?)<\/script>/.exec(await readFile(join(HERE, 'parts', 'head.html'), 'utf8'))[1]
  const rules = { 'default-src': "'none'", 'script-src': `'self' 'wasm-unsafe-eval' 'sha256-${createHash('sha256').update(own).digest('base64')}'`, 'style-src': "'self' 'unsafe-inline'", 'img-src': "'self' data:", 'font-src': "'self'", 'media-src': "'self'", 'connect-src': "'self'", 'frame-src': "'self'", 'frame-ancestors': "'self'", 'base-uri': "'self'", 'form-action': "'self'" }
  const whole = 'public, max-age=0, must-revalidate', other = (path, how = whole) => `${path}\n  ! Cache-Control\n  Cache-Control: ${how}`
  await writeFile(join(OUT, '_headers'), `/*
  Content-Security-Policy: ${Object.entries(rules).map(r => r.join(' ')).join('; ')}
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Cache-Control: ${whole}, no-transform
${['/js/*', '/css/*', '/wasm/*', '/demo/ui/*', '/demo/data/*', '/demo/demo.js', '/demo/symbols.js', '/demo/surface.wasm', '/docs/search.json', '/llms.txt'].map(p => other(p)).join('\n')}
${other('/fonts/*', 'public, max-age=31536000, immutable')}
${other('/media/*', 'public, max-age=3600')}
/download/*.dmg
  Content-Type: application/x-apple-diskimage
/*.txt
  Content-Type: text/plain; charset=utf-8
`)
}

/** Links and files that lead nowhere, and names that are there twice. */
async function check(hasFilm) {
  const all = new Set((await files(OUT)).map(f => f.replaceAll('\\', '/'))), wrong = []
  // Without a disk image there is no folder with downloads, and without a network no film.
  const offers = [...all].some(f => f.startsWith('download/'))
  const canLack = at => at.startsWith('download/') ? !offers : at === 'media/film.mp4' && !hasFilm
  const ids = new Map()
  const text = new Map()
  for (const f of all) {
    if (!f.endsWith('.html') || f.startsWith('demo/')) continue
    const html = await readFile(join(OUT, f), 'utf8')
    text.set(f, html)
    const own = [...html.matchAll(/\sid="([^"]+)"/g)].map(m => m[1])
    for (const id of own) if (own.indexOf(id) !== own.lastIndexOf(id)) wrong.push(`${f}: id "${id}" is there twice`)
    ids.set(f, new Set(own))
  }
  for (const [f, html] of text) {
    for (const [, to] of html.matchAll(/\s(?:href|src|poster)="([^"]+)"/g)) {
      if (/^(https?:|mailto:|data:|blob:)/.test(to)) continue
      const [path, hash] = to.split('#')
      let at = path === '' ? f : path.startsWith('/') ? path.slice(1) : join(dirname(f), path.split('?')[0]).replaceAll('\\', '/')
      if (at === '' || at === '.' || at.endsWith('/')) at = join(at === '.' ? '' : at, 'index.html')
      if (at === 'demo/index.html' || all.has(at) || all.has(`${at}/index.html`)) {
        const page = all.has(at) ? at : `${at}/index.html`
        if (hash && ids.has(page) && !ids.get(page).has(hash)) wrong.push(`${f}: ${to} names no place on that page`)
      } else if (!canLack(at)) wrong.push(`${f}: ${to} is not there`)
    }
  }
  return [...new Set(wrong)]
}

const wasm = !args.includes('--no-wasm')
if (!wasm) for (const [, to] of MODULES) await stat(join(OUT, to)).catch(() => fail(`${join(OUT, to)} is not there yet. Build once without --no-wasm.`))
await mkdir(OUT, { recursive: true })
const hasFilm = await film()
// What was there goes, except the modules when they are to stay.
for (const e of await readdir(OUT)) if (wasm || !['wasm', 'demo'].includes(e)) await rm(join(OUT, e), { recursive: true, force: true })
await cp(join(HERE, 'page'), OUT, { recursive: true, filter: f => !/\/\.[^/]*$/.test(f) })
const [known] = await Promise.all([facts(), host(), wasm ? modules() : null])
const count = await pages(known)
await headers()
const wrong = await check(hasFilm)
for (const w of wrong) console.error(w)
let total = 0
for (const f of await files(OUT)) total += (await stat(join(OUT, f))).size
const packed = async f => (gzipSync(await readFile(join(OUT, f)), { level: 9 }).length / 1024).toFixed(0)
console.log(`${OUT}: ${count} pages of docs, ${(total / 1e6).toFixed(1)} MB in all. Gzipped, the front page moves with ${await packed('wasm/pulse.wasm')} KB, and the app is ${await packed('demo/surface.wasm')} KB.`)
if (wrong.length) process.exit(1)
