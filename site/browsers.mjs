// The browsers that `check.mjs` can use the website in. All of them have a page with the few things of Puppeteer's that it needs.
import { execFileSync, spawn } from 'node:child_process'
import { existsSync, mkdirSync, statSync } from 'node:fs'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { createInterface } from 'node:readline'
import { Readable } from 'node:stream'
import { fileURLToPath } from 'node:url'

const tools = fileURLToPath(new URL('../build/tools/', import.meta.url))
const sleep = ms => new Promise(r => setTimeout(r, ms))
const quoted = JSON.stringify

// What is copied stays in the page, and the clipboard of whoever runs this as it is.
const COPIED = `window.copied = []; Object.defineProperty(navigator, 'clipboard', { value: { writeText: async t => { window.copied.push(t) } } });`

/** Google Chrome without a window. */
async function chrome() {
  const puppeteer = createRequire(process.env.PUPPETEER_FROM ?? tools)('puppeteer-core')
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--mute-audio'] })
  return {
    name: await browser.version(),
    async page({ width, height, phone, calm, script }, wrong, home) {
      const context = await browser.createBrowserContext(), page = await context.newPage()
      page.on('pageerror', e => wrong(`error on the page: ${e.message}`))
      page.on('console', m => { if (m.type() === 'error') wrong(m.text()) })
      page.on('response', r => { if (r.status() >= 400 && !r.url().endsWith('/nowhere')) wrong(`${r.status()} ${r.url()}`) })
      page.on('request', r => { if (!r.url().startsWith(home) && !/^(data|blob):/.test(r.url())) wrong(`asks another server: ${r.url()}`) })
      await page.setViewport({ width, height, isMobile: phone, hasTouch: phone, deviceScaleFactor: phone ? 2 : 1 })
      if (calm) await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }])
      await page.setJavaScriptEnabled(script)
      await page.evaluateOnNewDocument(COPIED)
      return Object.assign(page, { done: () => context.close() })
    },
    close: () => browser.close(),
  }
}

/** What runs functions in a page or in a frame of it. `run` takes the body of an async function, as text. */
class Frame {
  /** `inside` does the same in the frame of the page, for a browser that has a way of its own to get there. */
  constructor(run, inside) { this.run = run; this.inside = inside }
  evaluate(does, ...given) { return this.run(`return (${does})(...${quoted(given)})`) }
  $eval(where, does, ...given) { return this.run(`const e = document.querySelector(${quoted(where)}); if (!e) throw Error(${quoted(`there is no ${where}`)}); return (${does})(e, ...${quoted(given)})`) }
  async $$(where) { return Array(await this.run(`return document.querySelectorAll(${quoted(where)}).length`)).fill(where) }
  async $(where) {
    if (!(await this.$$(where)).length) return null
    return {
      boundingBox: () => this.$eval(where, e => { const { x, y, width, height } = e.getBoundingClientRect(); return { x, y, width, height } }),
      contentFrame: () => new Frame(this.inside ?? (body => this.run(`return document.querySelector(${quoted(where)}).contentWindow.eval(${quoted(`(async () => { ${body} })()`)})`))),
    }
  }
  async waitForSelector(where, { timeout = 30000 } = {}) {
    for (const end = Date.now() + timeout; Date.now() < end; await sleep(80)) if ((await this.$$(where)).length) return
    throw Error(`waited in vain for ${where}`)
  }
}

/** A page of a browser that can only `go` somewhere, `run` something, and pass on a `mouse` and a `key`. */
class Page extends Frame {
  constructor(by) {
    super(by.run, by.inside)
    this.by = by
    this.done = by.done
    this.mouse = {
      move: async (x, y, { steps = 1 } = {}) => {
        const [a, b] = this.at ?? [x, y]
        for (let i = 1; i <= steps; i++) await by.mouse('move', a + (x - a) * i / steps, b + (y - b) * i / steps)
        this.at = [x, y]
      },
      click: async (x, y) => { await this.mouse.move(x, y); await by.mouse('down', x, y); await by.mouse('up', x, y) },
    }
    this.keyboard = { press: by.key, type: async text => { for (const c of text) await by.key(c) } }
    this.tap = this.click
  }
  goto(to) { return this.by.go(to) }
  async click(where) {
    const [x, y] = await this.$eval(where, e => {
      let at = e.getBoundingClientRect()
      if (at.top < 0 || at.bottom > innerHeight) { e.scrollIntoView({ block: 'center', behavior: 'instant' }); at = e.getBoundingClientRect() }
      return [at.x + at.width / 2, at.y + at.height / 2]
    })
    await this.mouse.click(x, y)
  }
  focus(where) { return this.$eval(where, e => { e.focus() }) }
  waitForNavigation() { return this.by.loaded() }
  url() { return this.evaluate(() => location.href) }
}

// Notes what goes wrong, in a browser that does not tell. With `calm`, the visitor has asked for less motion.
const listen = calm => `${COPIED}
  window.wrongs = [];
  addEventListener('error', e => wrongs.push(e.target?.src || e.target?.href ? 'cannot load ' + (e.target.src || e.target.href) : 'error on the page: ' + e.message), true);
  addEventListener('unhandledrejection', e => wrongs.push('error on the page: ' + (e.reason?.message ?? e.reason)));
  { const say = console.error; console.error = (...all) => { wrongs.push(all.join(' ')); say(...all) } }
  ${calm ? `{ const ask = window.matchMedia.bind(window); window.matchMedia = q => /reduced-motion/.test(q) ? Object.defineProperty(ask(q), 'matches', { value: true }) : ask(q) }` : ''}`
const heard = home => `
  const all = [window, ...Array.from({ length: frames.length }, (_, i) => frames[i])], out = []
  for (const w of all) {
    out.push(...(w.wrongs ?? []))
    for (const { name, responseStatus } of w.performance.getEntriesByType('resource')) {
      if (responseStatus >= 400) out.push(responseStatus + ' ' + name)
      if (!name.startsWith(${quoted(home)}) && !/^(data|blob):/.test(name)) out.push('asks another server: ' + name)
    }
  }
  return out`

/** Sends orders and waits for what becomes of them. */
function counter(send) {
  const open = new Map()
  let last = 0
  return {
    ask: (what, given = {}) => new Promise((yes, no) => {
      const id = ++last, late = setTimeout(() => { open.delete(id); no(Error(`no answer to ${what} ${given.kind ?? given.key ?? ''}`)) }, 20000)
      open.set(id, [is => { clearTimeout(late); yes(is) }, error => { clearTimeout(late); no(error) }])
      send({ id, do: what, ...given })
    }),
    hear({ id, is, error }) {
      const [yes, no] = open.get(id) ?? [() => {}, () => {}]
      open.delete(id)
      error === undefined ? yes(is) : no(Error(error))
    },
    end() { for (const [, no] of open.values()) no(Error('the browser is gone')) },
  }
}

/** The WebKit of this Mac, which is the one of Safari, in windows that nobody sees. */
async function webkit() {
  const source = fileURLToPath(new URL('webkit.swift', import.meta.url)), program = `${tools}webkit`
  if (!existsSync(program) || statSync(program).mtimeMs < statSync(source).mtimeMs) {
    mkdirSync(tools, { recursive: true })
    execFileSync('swiftc', ['-O', '-swift-version', '5', '-o', program, source], { stdio: 'inherit' })
  }
  const child = spawn(program, [], { stdio: ['pipe', 'pipe', 'inherit'] })
  const { ask, hear, end } = counter(order => child.stdin.write(`${quoted(order)}\n`))
  createInterface({ input: child.stdout }).on('line', line => hear(JSON.parse(line)))
  child.on('exit', end)
  return {
    name: `WebKit ${execFileSync('plutil', ['-extract', 'CFBundleVersion', 'raw', '/System/Library/Frameworks/WebKit.framework/Resources/Info.plist']).toString().trim()}`,
    async page({ width, height, phone, calm, script }, wrong, home) {
      const { page, window } = await ask('open', { width, height, scale: phone ? 2 : 1, script, before: listen(calm) })
      const run = async (body, inside = false) => JSON.parse(await ask('run', { page, inside, code: `return JSON.stringify((await (async () => { ${body} })()) ?? null)` }))
      return Object.assign(new Page({
        run,
        inside: body => run(body, true),
        go: url => ask('go', { page, url }),
        loaded: () => ask('loaded', { page }),
        mouse: (kind, x, y) => ask('mouse', { page, kind, x, y }),
        // What a key does is there with the next picture, or it has left the page.
        key: async key => { await ask('key', { page, key }); await Promise.race([run('await new Promise(r => requestAnimationFrame(() => setTimeout(r)))').catch(() => {}), sleep(400)]) },
        done: async () => { for (const w of await run(heard(home))) wrong(w); await ask('close', { page }) },
      }), { screenshot: ({ path }) => execFileSync('screencapture', ['-x', '-o', `-l${window}`, path]) })
    },
    close: async () => { child.stdin.end() },
  }
}

/** Runs in a tab of an installed browser. It has a frame for each page, and does in it what a visitor would. */
function visitor() {
  const frames = new Map(), plain = new Set()
  // Each page of the website calls this before anything else.
  window.prepare = w => { let f = w; while (f.parent !== window) f = f.parent; if (f.frameElement.before) w.eval(f.frameElement.before) }
  const fit = () => { for (const f of frames.values()) f.style.transform = `scale(${Math.min(1, innerWidth / f.offsetWidth, innerHeight / f.offsetHeight)})` }
  addEventListener('resize', fit)
  let hidden = 0
  document.addEventListener('visibilitychange', () => { hidden += document.hidden })
  const loaded = page => new Promise(r => frames.get(page).addEventListener('load', () => r(null), { once: true }))
  /** What is at this place, also in a frame of the page. */
  function find(w, x, y) {
    const e = w.document.elementFromPoint(x, y)
    if (e?.tagName !== 'IFRAME') return { w, e, x, y }
    const at = e.getBoundingClientRect()
    return find(e.contentWindow, x - at.x, y - at.y)
  }
  const does = {
    // A browser draws nothing in a tab that is hidden or covered.
    seen: () => new Promise(r => {
      const look = () => { if (!document.hidden) { document.removeEventListener('visibilitychange', look); r(hidden) } }
      document.addEventListener('visibilitychange', look)
      look()
    }),
    open({ page, width, height, script, before }) {
      const f = document.createElement('iframe')
      f.style.cssText = `position: absolute; border: 0; width: ${width}px; height: ${height}px; transform-origin: 0 0`
      if (!script) { f.sandbox = 'allow-same-origin'; plain.add(page) } else f.before = before
      frames.set(page, f)
      document.body.append(f)
      fit()
    },
    go({ page, url }) { const done = loaded(page); frames.get(page).src = url; return done },
    loaded: ({ page }) => loaded(page),
    run({ page, code }) {
      const w = frames.get(page).contentWindow, body = `(async () => { ${code} })()`
      return plain.has(page) ? Function('document', 'getComputedStyle', 'innerWidth', `return ${body}`)(w.document, e => w.getComputedStyle(e), w.innerWidth) : w.eval(body)
    },
    mouse({ page, kind, x: px, y: py }) {
      const { w, e, x, y } = find(frames.get(page).contentWindow, px, py)
      if (!e) return
      const how = { bubbles: true, cancelable: true, composed: true, view: w, clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', isPrimary: true, buttons: kind === 'down' ? 1 : 0 }
      e.dispatchEvent(new w.PointerEvent(`pointer${kind}`, how))
      if (kind === 'down') e.closest('a, button, input, summary, video, [tabindex]')?.focus({ preventScroll: true })
      if (kind === 'up') e.dispatchEvent(new w.MouseEvent('click', { ...how, detail: 1 }))
    },
    key({ page, key }) {
      let d = frames.get(page).contentDocument
      while (d.activeElement?.contentDocument) d = d.activeElement.contentDocument
      const e = d.activeElement ?? d.body, w = d.defaultView
      if (!e.dispatchEvent(new w.KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, composed: true })) || e.tagName !== 'INPUT') return
      if (key === 'Enter') return e.form?.requestSubmit()
      e.value += key
      e.dispatchEvent(new w.InputEvent('input', { bubbles: true, data: key, inputType: 'insertText' }))
    },
    close({ page }) { frames.get(page).remove(); frames.delete(page); return hidden },
    end() { orders.close(); document.body.textContent = 'Done. You can close this tab.'; setTimeout(close, 200) },
  }
  const orders = new EventSource('orders')
  orders.onmessage = async ({ data }) => {
    const { id, do: what, ...given } = JSON.parse(data), out = { id }
    try { out.is = (await does[what](given)) ?? null } catch (err) { out.error = String(err?.message ?? err) }
    fetch('answer', { method: 'POST', body: JSON.stringify(out) })
  }
}

/** What is different for a page that runs in a frame of that tab. */
function tame() {
  // Nobody hears it, and a film without sound may play without a real click.
  const play = HTMLMediaElement.prototype.play
  HTMLMediaElement.prototype.play = function () { this.muted = true; return play.call(this) }
  // Links lead where they always do and leave no history behind. Only a tab without one may close itself.
  addEventListener('click', e => {
    const a = e.target.closest?.('a[href]')
    if (!a || e.defaultPrevented) return
    e.preventDefault()
    location.replace(a.href)
  })
}

/**
 * A browser as it is installed on this Mac, with everything that its user has set. It opens one tab, which has to stay in view, and
 * closes it again. What the visitor does there are events that a page made itself, so what a browser allows only after a real click
 * is not proved here.
 */
const installed = app => async site => {
  const page = `<!doctype html><meta charset="utf-8"><title>The website, checked</title><body style="margin: 0; overflow: hidden; background: #333; color: #fff; font: 16px system-ui"><script>(${visitor})()</script>`
  let send, begin
  const begun = new Promise(r => { begin = r }), { ask, hear } = counter(order => send(order))
  const server = createServer(async (req, res) => {
    if (req.url === '/-/') return res.writeHead(200, { 'content-type': 'text/html' }).end(page)
    if (req.url === '/-/orders') {
      res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-store' }).flushHeaders()
      send = order => res.write(`data: ${quoted(order)}\n\n`)
      return begin(req.headers['user-agent'])
    }
    if (req.url === '/-/answer') {
      let text = ''
      for await (const part of req) text += part
      res.writeHead(204).end()
      return hear(JSON.parse(text))
    }
    // Everything else is the website, with one line in front of each page.
    try {
      const from = await fetch(site + req.url, { redirect: 'manual', headers: req.headers.range ? { range: req.headers.range } : {} })
      const head = Object.fromEntries(['content-type', 'content-range', 'accept-ranges', 'location', 'cache-control'].flatMap(n => (from.headers.has(n) ? [[n, from.headers.get(n)]] : [])))
      res.writeHead(from.status, head)
      if (/html/.test(head['content-type'])) return res.end((await from.text()).replace('<head>', '<head><script>parent.prepare ? parent.prepare(window) : parent !== window && parent.parent.prepare?.(window)</script>'))
      from.body ? Readable.fromWeb(from.body).on('error', () => res.destroy()).pipe(res) : res.end()
    } catch { res.destroy() }
  })
  await new Promise(r => server.listen(0, 'localhost', r))
  const home = `http://localhost:${server.address().port}`
  execFileSync('open', ['-g', '-a', app, `${home}/-/`])
  const agent = await Promise.race([begun, sleep(20000)])
  if (!agent) throw Error(`${app} did not open the page`)
  let last = 0
  return {
    name: `${app}, ${/(Version|Chrome)\/[\d.]+/.exec(agent)?.[0].replace('/', ' ')}`,
    home,
    // Like a visitor, one page after the other. A browser has six connections to a server, and films hold on to them.
    atOnce: 1,
    async page({ width, height, calm, script }, wrong) {
      const page = ++last, hidden = await ask('seen').catch(() => { throw Error(`${app} cannot be seen, and draws nothing then. Bring its window into view`) })
      await ask('open', { page, width, height, script, before: `${listen(calm)};(${tame})()` })
      const run = code => ask('run', { page, code })
      return new Page({
        run,
        go: url => ask('go', { page, url }),
        loaded: () => ask('loaded', { page }),
        mouse: (kind, x, y) => ask('mouse', { page, kind, x, y }),
        key: async key => { await ask('key', { page, key }); await sleep(30) },
        done: async () => {
          if (script) for (const w of await run(heard(home))) wrong(w)
          if (await ask('close', { page }) !== hidden) wrong('the tab was hidden for a moment, so this part proves nothing')
        },
      })
    },
    close: async () => { await ask('end').catch(() => {}); server.close(); server.closeAllConnections() },
  }
}

const known = { chrome, webkit, safari: installed('Safari'), dia: installed('Dia') }
/** Opens the browser with this name to use the website at `site` in it. */
export function browse(name, site) {
  if (!known[name]) throw Error(`There is no browser called ${name}, only ${Object.keys(known).join(', ')}.`)
  return known[name](site)
}
