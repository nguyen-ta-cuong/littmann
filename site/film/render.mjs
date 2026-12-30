// Renders the film. It needs Google Chrome, ffmpeg, and `npm install --prefix build/tools puppeteer-core`.
//
//   node render.mjs URL still FOLDER BAR [BAR ...]    single pictures, to look at
//   node render.mjs URL all OUT.mp4 [WORKERS]          the whole film without sound, or a loop of clip.html
//
// URL is where film.html is served, with the takes beside it (see README.md). Each worker is a browser that draws
// a stretch of the film, so the result is the same with any number of them.
import { spawn } from 'node:child_process'
import { mkdir, rm, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { createRequire } from 'node:module'
import { BAR } from './plan.mjs'

const puppeteer = createRequire(process.env.PUPPETEER_FROM ?? new URL('../../build/tools/', import.meta.url))('puppeteer-core')
const [url, what, to, ...rest] = process.argv.slice(2)

async function open() {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--hide-scrollbars', '--mute-audio', '--force-color-profile=srgb'], defaultViewport: { width: 1920, height: 1080, deviceScaleFactor: 1 } })
  const page = await browser.newPage()
  page.on('pageerror', e => console.error(`page: ${e.message}`))
  page.on('response', r => { if (r.status() >= 400 && !r.url().endsWith('favicon.ico')) console.error(r.status(), r.url()) })
  await page.goto(url)
  await page.waitForFunction(() => document.documentElement.dataset.ready === '1', { timeout: 30000 })
  const [w, h] = await page.evaluate(() => window.SIZE ?? [1920, 1080])
  if (w !== 1920) await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 })
  return { browser, page }
}
const probe = await open()
const { FPS, FRAMES } = await probe.page.evaluate(() => ({ FPS: window.FPS ?? 60, FRAMES: window.FRAMES }))
await probe.browser.close()
const shoot = async (page, n, quality = 96) => { await page.evaluate(n => window.seek(n), n); return page.screenshot({ type: 'jpeg', quality, optimizeForSpeed: true }) }

if (what === 'still') {
  await mkdir(to, { recursive: true })
  const bars = rest.map(Number).sort((a, b) => a - b), lanes = 4
  await Promise.all(Array.from({ length: lanes }, async (_, lane) => {
    const { browser, page } = await open()
    for (let i = lane; i < bars.length; i += lanes) await writeFile(join(to, `${bars[i].toFixed(2).padStart(5, '0')}.jpg`), await shoot(page, Math.min(FRAMES - 1, Math.round(bars[i] * BAR * FPS)), 90))
    await browser.close()
  }))
} else {
  const workers = Number(rest[0] ?? 8), folder = `${to}.parts`, began = Date.now()
  await rm(folder, { recursive: true, force: true })
  await mkdir(folder, { recursive: true })
  // Short stretches, so that a slow one does not hold up the end.
  const size = 180, jobs = Array.from({ length: Math.ceil(FRAMES / size) }, (_, i) => [i, i * size, Math.min(FRAMES, (i + 1) * size)])
  await Promise.all(Array.from({ length: workers }, async () => {
    const { browser, page } = await open()
    for (let job; (job = jobs.shift());) {
      const [i, from, end] = job
      const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '8', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709', join(folder, `${String(i).padStart(3, '0')}.mp4`)], { stdio: ['pipe', 'inherit', 'inherit'] })
      const done = new Promise((yes, no) => ff.on('close', c => (c ? no(Error(`ffmpeg ${c}`)) : yes())))
      for (let n = from; n < end; n++) if (!ff.stdin.write(await shoot(page, n))) await new Promise(r => ff.stdin.once('drain', r))
      ff.stdin.end()
      await done
    }
    await browser.close()
  }))
  const count = Math.ceil(FRAMES / size)
  await writeFile(join(folder, 'list.txt'), Array.from({ length: count }, (_, i) => `file '${String(i).padStart(3, '0')}.mp4'`).join('\n'))
  await new Promise((yes, no) => spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', join(folder, 'list.txt'), '-c', 'copy', to], { stdio: 'inherit' }).on('close', c => (c ? no(Error('concat')) : yes())))
  await rm(folder, { recursive: true, force: true })
  console.log(`${to}: ${FRAMES} pictures in ${((Date.now() - began) / 1000).toFixed(0)} s`)
}
// A browser that is slow to go does not hold up what comes next.
process.exit(0)
