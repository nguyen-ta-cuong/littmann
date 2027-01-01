// The window of Littmann in a page. Blood's own host for `pkg/ui` draws it and passes on what the pointer and
// the keys do. It keeps the module to itself, so this stands in between when the module is opened, and tells
// the window what it cannot find out alone: which app to show, light or dark, which tab.

import './symbols.js'

const decoder = new TextDecoder()
const surface = document.getElementById('stage')
let wasm, handle

const theme = () => (document.documentElement.dataset.theme = new URLSearchParams(location.search).get('theme') === 'light' ? 'light' : 'dark')
theme()

// Runs `use` with the places of these pieces in the module's memory.
function lend(pieces, use) {
  const places = pieces.map(p => (p.length ? wasm.blood_alloc(p.length, 16) >>> 0 : 0))
  pieces.forEach((p, i) => new Uint8Array(wasm.memory.buffer, places[i], p.length).set(p))
  try {
    return use(...places.flatMap((at, i) => [at, pieces[i].length]))
  } finally {
    pieces.forEach((p, i) => p.length && wasm.blood_free(places[i], p.length))
  }
}

// Where the pointer was last. Pointing there again makes the host draw, and changes nothing else.
let last = { clientX: -16, clientY: -16, pointerId: 1 }
for (const type of ['pointermove', 'pointerdown', 'pointerup']) {
  surface.addEventListener(type, e => { if (e.isTrusted) last = { clientX: e.clientX, clientY: e.clientY, pointerId: e.pointerId } }, true)
}
surface.addEventListener('pointerleave', () => { last = { ...last, clientX: -16, clientY: -16 } })
const draw = () => surface.dispatchEvent(new PointerEvent('pointermove', { ...last, isPrimary: true }))

const tell = message => parent !== window && parent.postMessage({ littmann: message }, location.origin)

// An analysis takes a moment on a Mac, and nobody works here. So after a moment, the page shows its two builds again.
let working
function showAgain(ms) {
  clearTimeout(working)
  working = setTimeout(() => { lend(files, (...at) => wasm.demo_show(handle, ...at)); draw() }, ms)
}

const load = async name => new Uint8Array(await (await fetch(`data/${name}`)).arrayBuffer())

// How the app starts is a file of its own, because most visitors never open that tab. The window asks for it with every picture until it has
// an answer. When the file cannot be had, it offers to try again.
let coming = false
async function bringLaunch() {
  if (coming) return
  coming = true
  const file = await load('launch.json').catch(() => new Uint8Array())
  coming = false
  lend([file], (...at) => wasm.demo_launch(handle, ...at))
  draw()
}

// Does what the window ordered in the last frame, as far as a page can.
let tab = 0
function perform() {
  if (!handle) return
  const at = wasm.blood_alloc(8192, 16) >>> 0
  const size = wasm.demo_wishes(handle, at, 8192) >>> 0
  const text = size && size <= 8192 ? decoder.decode(new Uint8Array(wasm.memory.buffer, at, size)) : ''
  wasm.blood_free(at, 8192)
  for (const wish of text ? JSON.parse(text) : []) {
    if (wish.what === 'copy') navigator.clipboard?.writeText(wish.text).catch(() => {})
    if (wish.what === 'work' || wish.what === 'other') showAgain(2400)
    if (wish.what === 'stop') showAgain(300)
    if (wish.what === 'launch') bringLaunch()
    if (['work', 'stop', 'launch'].includes(wish.what)) continue
    tell({ wish: wish.what, text: wish.text })
  }
  const now = wasm.demo_shown(handle)
  if (now !== tab) tell({ tab: (tab = now) })
}

// Blood's host names an empty field for screen readers only. Everybody gets to see the name.
new MutationObserver(() => {
  for (const field of surface.querySelectorAll('input:not([placeholder])')) field.placeholder = field.getAttribute('aria-label') ?? ''
}).observe(surface, { childList: true, subtree: true })

const instantiate = WebAssembly.instantiate
WebAssembly.instantiate = async (bytes, imports) => {
  WebAssembly.instantiate = instantiate
  const { module, instance: { exports } } = await instantiate(bytes, imports)
  wasm = exports
  return {
    module,
    instance: {
      exports: {
        ...exports,
        open_surface(...how) {
          handle = exports.open_surface(...how)
          exports.demo_theme(handle, document.documentElement.dataset.theme === 'light' ? 0 : 1)
          lend(files, (...at) => exports.demo_show(handle, ...at))
          return handle
        },
        step_surface(...how) {
          const drawn = exports.step_surface(...how)
          queueMicrotask(perform)
          return drawn
        },
      },
    },
  }
}

addEventListener('message', e => {
  if (e.origin !== location.origin || !handle) return
  const { tab: to, theme, finding } = e.data?.littmann ?? {}
  if (to !== undefined) wasm.demo_tab(handle, to)
  if (finding !== undefined) wasm.demo_finding(handle, finding)
  if (theme) {
    document.documentElement.dataset.theme = theme
    wasm.demo_theme(handle, theme === 'light' ? 0 : 1)
  }
  draw()
})

/**
 * Whether a copy of what WebGPU has drawn is a copy of the last drawing. Blood's host draws what lies above a text by copying
 * several times in one picture. Safari 27 answers each time with the first copy, and the text disappears under it.
 */
async function copiesTheLast() {
  const device = await (await navigator.gpu.requestAdapter())?.requestDevice()
  if (!device) return true
  const canvas = document.createElement('canvas'), copy = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
  canvas.width = canvas.height = 16
  const gpu = canvas.getContext('webgpu')
  gpu.configure({ device, format: navigator.gpu.getPreferredCanvasFormat(), alphaMode: 'premultiplied' })
  const view = gpu.getCurrentTexture().createView()
  for (const green of [0, 1]) {
    const e = device.createCommandEncoder()
    e.beginRenderPass({ colorAttachments: [{ view, clearValue: { r: 1 - green, g: green, b: 0, a: 1 }, loadOp: 'clear', storeOp: 'store' }] }).end()
    device.queue.submit([e.finish()])
    copy.drawImage(canvas, 0, 0)
  }
  device.destroy()
  return copy.getImageData(8, 8, 1, 1).data[1] > 200
}

let files
try {
  const [copies, ...all] = await Promise.all([navigator.gpu ? copiesTheLast().catch(() => false) : true, ...['head.json', 'head.json.symbols', 'base.json', 'history.txt', 'code.json'].map(load)])
  files = all
  // Without WebGPU the host draws on a plain canvas, which looks the same.
  if (!copies) Object.defineProperty(navigator, 'gpu', { value: undefined })
  const { start } = await import('./ui/host.js')
  // The host starts by itself where it finds this name. It gets it once everything is there.
  surface.id = 'surface'
  await start()
  tell({ ready: true })
} catch (err) {
  const box = document.getElementById('error')
  box.hidden = false
  box.textContent = `The app could not start here: ${err?.message ?? err}`
  tell({ failed: true })
}
