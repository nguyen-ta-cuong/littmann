// Uses the built website like a visitor: node site/check.mjs [https://littmann.dev] [--in chrome,webkit,safari,dia]
// Without an address it takes the one in build/site, and serves that itself for as long as it looks.
// Without `--in` it takes Google Chrome, for which it needs `npm install --prefix build/tools puppeteer-core`, and `webkit`, which
// Safari is made of. Neither shows a window. `safari` and `dia` are the apps themselves: they open a tab, which has to stay in view,
// and close it. Parts run side by side, and it ends with 1 when something is not as it should be.
import { existsSync } from 'node:fs'
import { browse } from './browsers.mjs'
import { BUILT, serve } from './serve.mjs'

const given = process.argv.slice(2), at = given.indexOf('--in')
const names = at < 0 ? ['chrome', 'webkit'] : given.splice(at, 2)[1].split(',')
if (!given[0] && !existsSync(`${BUILT}/index.html`)) { console.error('There is no build/site. node site/build.mjs makes it.'); process.exit(1) }
const URL_ = given[0]?.replace(/\/$/, '') ?? `http://localhost:${(await serve([BUILT], 0)).address().port}`
const sleep = ms => new Promise(r => setTimeout(r, ms))
// Without a disk image, a site has no download, and without a network when it was built no film. That can be so on somebody's Mac, and never online.
const has = path => !URL_.startsWith('http://localhost') || fetch(URL_ + path, { method: 'HEAD' }).then(r => r.ok, () => { console.error(`${URL_} does not answer`); process.exit(1) })
const [offers, plays] = [await has('/download/latest.json'), await has('/media/film.mp4')]

/** Goes through all of it in one browser. */
async function visit(browser) {
  const wrong = [], waiting = [], home = browser.home ?? URL_
  let checks = 0, free = browser.atOnce ?? Infinity

  /** Opens a page of its own and passes it to `body`, with a function that notes what is not so. */
  async function part(name, { path = '/', width = 1440, height = 900, phone = false, calm = false, script = true }, body) {
    const is = (what, yes) => { checks++; if (!yes) wrong.push(`${name}: ${what}`) }
    let page
    if (free < 1) await new Promise(r => waiting.push(r))
    free--
    try {
      page = await browser.page({ width, height, phone, calm, script }, w => wrong.push(`${name}: ${w}`), home)
      await page.goto(home + path)
      await body(page, is)
      is('is wider than the screen', await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    } catch (e) { wrong.push(`${name}: ${e.message}`) }
    await page?.done().catch(e => wrong.push(`${name}: ${e.message}`))
    free++
    waiting.shift()?.()
  }
  const to = (page, s) => page.$eval(s, e => e.scrollIntoView({ block: 'center', behavior: 'instant' }))
  const text = (page, s) => page.$eval(s, e => e.innerText.trim())
  /** Whether it becomes so within some seconds. A busy Mac takes its time, and so does a server far away. */
  const soon = async (so, end = Date.now() + 8000) => { while (Date.now() < end) { if (await so()) return true; await sleep(60) } return false }

  /** Waits for the app in the page. Answers its frame, whether it `offers` a button with a name, and what clicks on one. */
  async function app(page) {
    await to(page, '#window')
    await page.waitForSelector('#window.on iframe', { timeout: 15000 })
    const frame = await (await page.$('#window iframe')).contentFrame()
    const offers = name => soon(() => frame.evaluate(name => [...document.querySelectorAll('button')].some(b => (b.getAttribute('aria-label') ?? b.textContent) === name), name))
    const press = async name => {
      const at = await frame.evaluate(name => { const b = [...document.querySelectorAll('button')].find(b => (b.getAttribute('aria-label') ?? b.textContent) === name)?.getBoundingClientRect(); return b && [b.x + b.width / 2, b.y + b.height / 2] }, name)
      const box = await (await page.$('#window')).boundingBox()
      if (at) await page.mouse.click(box.x + at[0], box.y + at[1])
      return !!at
    }
    return { frame, offers, press }
  }

  /** Goes through the tabs above the window, which has to stay where it is, however long the sentence about a tab is. */
  async function tabs(page, is) {
    const tops = await page.evaluate(() => [...document.querySelectorAll('.live [data-tab]')].map(b => { b.click(); return Math.round(document.querySelector('#window').getBoundingClientRect().top) }))
    is(`the window moves from tab to tab (${tops.join(', ')})`, tops.length === 7 && new Set(tops).size === 1)
  }

  /** Goes through the builds with the keys: what it says about each has to be in view, and no pulse may run through it. */
  async function pulse(page, is) {
    await to(page, '#builds')
    is('the pulse says nothing', await soon(() => page.$eval('#builds .says b', e => e.textContent !== '' && e.parentElement.style.opacity === '1')))
    const seen = await page.evaluate(async () => {
      const box = document.querySelector('#builds'), says = box.querySelector('.says'), canvas = box.querySelector('canvas'), out = { cut: 0, crossed: 0, heights: new Set(), builds: +box.getAttribute('aria-valuemax') }
      const probe = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d')
      probe.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--red')
      probe.fillRect(0, 0, 1, 1)
      const [r, g, b] = probe.getImageData(0, 0, 1, 1).data, dots = canvas.width / canvas.clientWidth
      for (let i = 0; i < out.builds; i++) {
        box.dispatchEvent(new KeyboardEvent('keydown', { key: i ? 'ArrowRight' : 'Home', bubbles: true, cancelable: true }))
        for (let f = 0; f < 3; f++) await new Promise(requestAnimationFrame)
        const at = box.getBoundingClientRect(), words = [...says.children].map(e => { const w = document.createRange(); w.selectNodeContents(e); return w.getBoundingClientRect() })
        if (words.some(w => w.left < 0 || w.right > innerWidth)) out.cut++
        const inside = words.some(w => { const { data } = canvas.getContext('2d').getImageData((w.left - at.left) * dots, (w.top - at.top) * dots, w.width * dots, w.height * dots); for (let p = 0; p < data.length; p += 4) if (Math.abs(data[p] - r) + Math.abs(data[p + 1] - g) + Math.abs(data[p + 2] - b) < 24) return true; return false })
        if (inside) out.crossed++
        out.heights.add(says.offsetHeight)
      }
      return { ...out, heights: out.heights.size }
    })
    is(`the words at the pulse are cut for ${seen.cut} of ${seen.builds} builds`, seen.builds === 12 && !seen.cut)
    is(`a pulse runs through the words for ${seen.crossed} of ${seen.builds} builds`, !seen.crossed)
    is('the words at the pulse are not laid out alike', seen.heights === 1)
  }

  await Promise.all([
    part('body', {}, async (page, is) => {
      await page.waitForSelector('.table.ready', { timeout: 8000 })
      await sleep(1500)
      const at = () => page.$eval('#glass', e => { const m = new DOMMatrix(getComputedStyle(e).transform); return [m.e, m.f] })
      const lit = () => page.evaluate(() => { const c = document.createElement('canvas'), b = document.querySelector('#body'); c.width = 60; c.height = 40; return new Promise(r => requestAnimationFrame(() => { c.getContext('2d').drawImage(b, 0, 0, 60, 40); r([...c.getContext('2d').getImageData(0, 0, 60, 40).data].filter((v, i) => i % 4 === 0 && v > 90).length) })) })
      is('the body is not drawn', await lit() > 60)
      await page.mouse.move(900, 500)
      await page.mouse.move(1000, 620, { steps: 6 })
      await sleep(900)
      const [x, y] = await at(), r = await page.$eval('#glass', e => e.clientWidth / 2)
      is(`the lens does not follow the pointer (${(x + r).toFixed()}, ${(y + r).toFixed()})`, Math.hypot(x + r - 1000, y + r - 620) < 12)
      // Its figures are as wide as in the headlines. Canvas and page have different ways to ask a font for that.
      const wide = await page.evaluate(async () => {
        const { openDisplay } = await import(new URL('js/display.js', document.baseURI)), c = document.createElement('canvas'), r = 128, e = document.createElement('b')
        const display = openDisplay(c)
        display.resize(r, 1)
        display.draw({ lens: { cell: 0, name: '', path: '', bytes: 3.75 * 1048576, share: 0, since: 0 }, trace: () => 0, beat: 1, r, hue: '#000000', dt: 1 })
        const { data } = c.getContext('2d').getImageData(0, r * .78, r * 2, 20), lit = []
        for (let x = 0; x < r * 2; x++) for (let y = 0; y < 20; y++) if (data[(y * r * 2 + x) * 4] > 160) { lit.push(x); break }
        e.style.cssText = `position: absolute; font: 860 ${r * .33}px Archivo; font-stretch: 125%; letter-spacing: -.045em`
        e.textContent = '3.7 MB'
        document.body.append(e)
        return (lit.at(-1) - lit[0]) / e.getBoundingClientRect().width
      })
      is(`the figures in the lens are not as wide as they should be (${wide.toFixed(2)})`, wide > .92 && wide < 1.04)
      await page.click('#listen')
      is('it does not say that it listens', await text(page, '#listen') === 'Listening' && await page.$eval('#listen', e => e.getAttribute('aria-pressed')) === 'true')
      await page.click('#listen')
      is('it does not stop listening', await text(page, '#listen') === 'Listen')
    }),
    part('app', {}, async (page, is) => {
      const { frame, offers, press } = await app(page)
      is('it does not say that the app runs', /not a picture/.test((await text(page, '.live h2')).replace(/\s+/g, ' ')))
      is('the app shows no picture', await frame.$eval('#labels', c => c.width > 900))
      // The part under the pointer gets a white line, above the names on the map. Everything above a text is drawn in a second go, which Safari's WebGPU loses.
      const on = await (await page.$('#window')).boundingBox()
      const white = (x, y, w, h) => frame.$eval('#labels', (c, x, y, w, h) => { const { data } = c.getContext('2d').getImageData(c.width * x | 0, c.height * y | 0, c.width * w | 0, c.height * h | 0); let n = 0; for (let i = 0; i < data.length; i += 4) if (Math.min(data[i], data[i + 1], data[i + 2], data[i + 3]) > 200) n++; return n }, x, y, w, h)
      const [line, words] = [() => white(.228, .25, .012, .1), () => white(0, .08, .2, .4)], had = await words()
      is('the app has no words', had > 200)
      is('something is outlined before anybody points at it', await line() === 0)
      await page.mouse.move(on.x + on.width * .33, on.y + on.height * .4)
      is('what is under the pointer is not outlined', await soon(async () => await line() > 20))
      is('words disappear while the pointer is on the map', await words() > had * .8)
      await page.click('.live [data-tab="2"]')
      await sleep(500)
      is('a tab of the page does not lead', /knows/.test(await text(page, '#tab-says')))
      const box = await (await page.$('#window')).boundingBox()
      // A tab of the app itself.
      await press('Binaries')
      is('a tab of the app does not lead', await soon(() => page.$eval('.live [data-tab="3"]', e => e.getAttribute('aria-pressed') === 'true')))
      await page.click('.live [data-tab="0"]')
      await sleep(500)
      await page.mouse.click(box.x + box.width * .8, box.y + box.height * .225)
      is('a finding has no way to an agent', await soon(() => frame.evaluate(() => [...document.querySelectorAll('button')].some(b => /Copy agent query/.test(b.getAttribute('aria-label') ?? b.textContent)))))
      // "Refresh" analyzes the files again. Nobody works for a page, so it has to come to an end by itself.
      await page.mouse.click(box.x + box.width * .883, box.y + box.height * .0345)
      is('"Refresh" does nothing', await soon(() => frame.evaluate(() => [...document.querySelectorAll('button')].some(b => /^Cancel/.test(b.getAttribute('aria-label') ?? b.textContent)))))
      await sleep(2000)
      is('an analysis in the page never ends', await soon(() => frame.evaluate(() => [...document.querySelectorAll('button')].some(b => /^Findings/.test(b.getAttribute('aria-label') ?? b.textContent)))))
      // The third finding is about an image that nothing uses. There is no file to move, and everything else is as on a Mac.
      await page.mouse.click(box.x + box.width * .8, box.y + box.height * .44)
      is('an unused image cannot go to the Trash', await offers('Move to Trash') && await press('Move to Trash') && await offers('Put back'))
      is('what went to the Trash does not come back', await offers('Undo') && await press('Undo') && await offers('Move to Trash'))
      // Code that nothing uses goes in the page as it does on a Mac: with the box above the list, and back again.
      await page.click('.live [data-tab="5"]')
      is('the code that nothing uses is not there', await offers('All that is certain'))
      is('code that nothing uses cannot go', await press('All that is certain') && await offers('Remove code') && await press('Remove code') && await offers('Undo'))
      is('code that went does not come back', await press('Undo') && await offers('All that is certain'))
      await page.click('#theme')
      is('the app does not turn light', await soon(() => frame.evaluate(() => document.documentElement.dataset.theme === 'light')))
    }),
    part('launch', { width: 1280, calm: true }, async (page, is) => {
      const { frame, offers, press } = await app(page)
      const says = what => soon(async () => what.test(await text(page, '#tab-says')))
      const loads = () => frame.evaluate(() => performance.getEntriesByType('resource').filter(e => /launch\.json/.test(e.name)).length)
      is('how the app starts is loaded before anybody wants to see it', await loads() === 0)
      // On a slow line, and while nothing in the window moves, the answer has to bring its own picture.
      await frame.evaluate(() => { const real = window.fetch; window.fetch = async (...a) => { await new Promise(r => setTimeout(r, 900)); return real(...a) } })
      await page.click('.live [data-tab="6"]')
      is('the tab about the start does not lead', await says(/starts/) && await offers('Save order file'))
      is('it does not say what is new at the start', await offers('New 119') && await press('New 119'))
      // What takes a Mac, the page says in a sentence, and the window goes on.
      is('it does not say who saves an order file', await press('Save order file') && await says(/saves the file/))
      is('there is no way to another recording', await press('Record again') && await offers('Record launch'))
      is('it does not say who records', await press('Record launch') && await says(/simulator/) && await offers('Record launch'))
      is('it does not say who builds', await press('Build and record') && await says(/Xcode/) && await offers('Build and record'))
      is('it does not say who shows a simulator', await press('Show simulator') && await says(/shows the simulator/) && await offers('Show simulator'))
      is('there is no way back to the pages', await press('Cancel') && await offers('Save order file'))
      await page.click('.live [data-tab="0"]')
      await page.click('.live [data-tab="6"]')
      is('how the app starts is loaded twice', await offers('Save order file') && await loads() === 1)
      await tabs(page, is)
    }),
    part('body without a graphics chip', {}, async (page, is) => {
      await page.waitForSelector('.table.ready', { timeout: 8000 })
      await page.$eval('#body', c => { c.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext() })
      await sleep(300)
      is('no picture takes its place', await page.$eval('.table', e => /body\.webp/.test(getComputedStyle(e).backgroundImage)) && await page.$eval('#glass', e => getComputedStyle(e).display === 'none'))
    }),
    part('sections', {}, async (page, is) => {
      await to(page, '#builds')
      is('the largest growth is not said', await soon(() => page.$eval('#builds .says', e => e.style.opacity === '1' && /\+5\.8 MB/.test(e.innerText))))
      await page.focus('#builds')
      await page.keyboard.press('Home')
      is('keys do not go through the builds', /first/.test(await page.$eval('#builds', e => e.getAttribute('aria-valuetext'))))
      await to(page, '.terminal')
      await page.click('#t-measure')
      is('the terminal does not change', await page.$eval('#p-measure', e => !e.hidden && /1,639,025/.test(e.textContent)))
      await page.keyboard.press('ArrowRight')
      is('keys do not go through the terminal', await page.evaluate(() => document.activeElement.id === 't-prove' && !document.querySelector('#p-prove').hidden))
      await page.click('#copy')
      await sleep(100)
      is('nothing is copied', /^littmann diff/.test(await page.evaluate(() => window.copied.at(-1))) && await text(page, '#copy') === 'Copied')
      await page.click('.questions details:nth-of-type(3) summary')
      is('a question does not open', await page.$eval('.questions details:nth-of-type(3)', e => e.open))
      await tabs(page, is)
    }),
    // What the page shows of the app is as dark or as light as the page, also after somebody has changed that.
    ...['dark', 'light'].map(theme => part(`pictures on a ${theme} page`, { path: `/?theme=${theme}` }, async (page, is) => {
      is('a loop is loaded before anybody comes near', await page.evaluate(() => [...document.querySelectorAll('.clip video')].every(v => !v.src && !v.poster)))
      for (const light of theme === 'light' ? ['-light', ''] : ['', '-light']) {
        for (const [id, file] of [['changes', 'changes'], ['archives', 'archive']]) {
          await to(page, `#${id} video`)
          is(`${file}${light}.mp4 does not play`, await soon(() => page.$eval(`#${id} video`, (v, file) => v.currentSrc.endsWith(file) && !v.paused && v.currentTime > 0 && `${v.videoWidth} ${v.videoHeight}` === `${v.width} ${v.height}`, `/${file}${light}.mp4`)))
          is(`${file}${light}.mp4 has no picture`, await page.$eval(`#${id} video`, async (v, light) => new RegExp(`\\/(changes-clip|archive)${light}\\.webp$`).test(v.poster) && (await fetch(v.poster)).ok, light))
        }
        for (const [id, file] of [['launch', 'launch-clip'], ['store', 'store']]) {
          await to(page, `#${id} img`)
          is(`there is no ${file}${light}.webp`, await soon(() => page.$eval(`#${id} img`, (e, file) => e.src.endsWith(file) && e.complete && `${e.naturalWidth} ${e.naturalHeight}` === `${e.getAttribute('width')} ${e.getAttribute('height')}`, `/${file}${light}.webp`)))
        }
        await to(page, '#theme')
        await page.click('#theme')
      }
    })),
    plays && part('film', {}, async (page, is) => {
      await page.click('#play')
      is('the film does not play', await soon(() => page.$eval('#film video', v => !v.paused && v.currentTime > .2 && v.videoWidth === 1920)))
      is('the film has no captions', await soon(() => page.$eval('#film video', v => { v.textTracks[0].mode = 'hidden'; return v.textTracks[0].cues?.length > 10 })))
      is('the film gets a ring although nobody used the keyboard', !(await page.$eval('#film video', v => v.matches(':focus-visible'))))
      await page.click('#stop')
      is('the film does not close', await page.$eval('#film', e => e.hidden))
    }),
    part('phone', { width: 390, height: 844, phone: true }, async (page, is) => {
      await page.waitForSelector('.table.ready', { timeout: 8000 })
      await to(page, '#window')
      await page.tap('.live [data-tab="1"]')
      is('it says on a phone that this is no picture', await page.evaluate(() => getComputedStyle(document.querySelector('.live h2 .runs')).display === 'none'))
      is('a phone gets no picture of the changes', await soon(() => page.$eval('#still', e => /changes/.test(e.src) && e.complete && e.naturalWidth > 0)) && !(await page.$('#window iframe')))
      // One for each tab, by day and by night, and all of one size.
      for (const light of ['', '-light']) {
        if (light) await page.click('#theme')
        for (const [i, name] of ['map', 'changes', 'history', 'binaries', 'symbols', 'code', 'launch'].entries()) {
          await page.tap(`.live [data-tab="${i}"]`)
          is(`a phone gets no picture called ${name}${light}`, await soon(() => page.$eval('#still', (e, file) => e.src.endsWith(file) && e.complete && e.naturalWidth === 2480 && e.naturalHeight === 1560, `/${name}${light}.webp`)))
        }
      }
      await tabs(page, is)
    }),
    part('calm', { calm: true }, async (page, is) => {
      await page.waitForSelector('.table.ready', { timeout: 8000 })
      const [a, b] = [await page.$eval('#glass', e => e.style.transform), await sleep(900).then(() => page.$eval('#glass', e => e.style.transform))]
      is('it moves for somebody who wants less motion', a === b)
      await to(page, '#changes video')
      await sleep(500)
      is('a loop plays for somebody who wants less motion', await page.$eval('#changes video', v => v.paused && v.controls))
      // As when a font arrives late, while nobody looks at that part of the page.
      await page.evaluate(() => { document.querySelector('#builds .says').style.letterSpacing = '2px' })
      is('the words at the pulse stick out of the page when they get wider', await soon(() => page.$eval('#builds .says', e => e.getBoundingClientRect().right <= innerWidth), Date.now() + 1500))
      await page.evaluate(() => { document.querySelector('#builds .says').style.letterSpacing = '' })
      await pulse(page, is)
    }),
    part('small phone', { width: 320, height: 640, phone: true, calm: true }, async (page, is) => {
      await tabs(page, is)
      is('the name and the links overlap', await page.evaluate(() => { const name = document.createRange(); name.selectNodeContents(document.querySelector('.top .brand')); return name.getBoundingClientRect().right <= document.querySelector('.top nav').getBoundingClientRect().left }))
      await pulse(page, is)
    }),
    part('no script', { script: false }, async (page, is) => {
      is('the text is not there', /Listen to/.test(await text(page, 'h1')) && /Say/.test(await text(page, '.last h2')))
      is('there is no picture of the body', /body\.webp/.test(await page.$eval('.table', e => getComputedStyle(e).backgroundImage)))
    }),
    part('docs', { path: '/docs/findings/' }, async (page, is) => {
      is('there are not sixteen rules', (await page.$$('.prose h3')).length === 16)
      await page.keyboard.press('/')
      await page.keyboard.type('linker map')
      is('the search finds nothing', await soon(async () => (await page.$$('.hits a')).length > 2))
      await Promise.all([page.waitForNavigation(), page.keyboard.press('Enter')])
      is('the search leads nowhere', /linkmap/.test(await page.url()))
      await page.click('.prose pre button, .way a')
    }),
    part('docs on a slow line', { path: '/docs/findings/' }, async (page, is) => {
      // Nothing arrives until `arrive` is called, however long the typing takes.
      await page.evaluate(() => { const real = window.fetch, held = new Promise(r => { window.arrive = r }); window.asked = 0; window.fetch = async (...a) => { window.asked++; await held; return real(...a) } })
      await page.keyboard.press('/')
      await page.keyboard.type('linker map')
      await page.keyboard.press('Enter')
      is('the search is not asked for once', await page.evaluate(() => window.asked) === 1)
      await page.evaluate(() => { window.arrive() })
      is('Enter does nothing before the search is there', await soon(() => page.evaluate(() => /linkmap/.test(location.href) && document.readyState === 'complete').catch(() => false)))
    }),
    part('command line on a phone', { path: '/docs/cli/', width: 320, height: 640, phone: true }, async (page, is) => {
      is('the list of pages is not folded', !(await page.$eval('.pages', e => e.open)))
    }),
    part('light docs', { path: '/docs/?theme=light' }, async (page, is) => {
      is('it is not light', await page.evaluate(() => getComputedStyle(document.body).backgroundColor) === 'rgb(247, 243, 236)')
      await page.click('#theme')
      is('it does not turn dark', await page.evaluate(() => !(document.documentElement.dataset.theme === 'light')))
    }),
    offers && part('what the app asks for', { path: '/docs/news/' }, async (page, is) => {
      // Every copy of the app that is out reads this file, and takes nothing that is not like this (`release_in` in
      // apps/mac/update.blood).
      const said = await page.evaluate(() => fetch('/download/latest.json').then(r => (r.ok ? r.json() : null)))
      is('there is no such file', said)
      if (!said) return
      is('its version is none', /^\d+\.\d+\.\d+$/.test(said.version))
      is('it leads to another place', said.url === `https://littmann.dev/download/${said.version}/littmann.dmg` || !said.url.startsWith('http'))
      const there = await page.evaluate(async version => {
        const file = await fetch(`/download/${version}/littmann.dmg`).then(r => (r.ok ? r.arrayBuffer() : new ArrayBuffer(0)))
        return { bytes: file.byteLength, sum: [...new Uint8Array(await crypto.subtle.digest('SHA-256', file))].map(b => b.toString(16).padStart(2, '0')).join('') }
      }, said.version)
      is('the file is another one', there.bytes === said.bytes && there.sum === said.sha256)
      is('it does not say which macOS it needs, or what is new', /^\d+\.\d+$/.test(said.macos) && said.news.length > 0 && said.news.length < 6)
    }),
    part('a page that is not there', { path: '/404.html' }, async (page, is) => { is('it says nothing', /pulse/.test(await text(page, 'h1'))) }),
  ])
  await browser.close()
  for (const w of wrong) console.error(w)
  console.log(`${browser.name}: ${checks} checks, ${wrong.length} wrong${offers ? '' : '. There is no disk image, so nobody looked at the download'}${plays ? '' : '. The film is missing, so nobody looked at that'}`)
  return wrong.length
}

const all = await Promise.all(names.map(async n => visit(await browse(n, URL_))))
process.exit(all.some(Boolean) ? 1 : 0)
