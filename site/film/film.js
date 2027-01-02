// The film, one picture at a time. `seek(n)` shows picture n and waits until everything in it is there, so that
// a render never depends on how fast the machine is. Open film.html?play to watch it without sound.
import { openDisplay } from '/js/display.js'
import { HUES, openPulse } from '/js/pulse.js'
import { AGENT, BAR, BARS, BEAT, BUILDS, DONE, FPS, FRAMES, PARTS, TAKES, WORDS, secondAt } from './plan.mjs'

const $ = s => document.querySelector(s)
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
const mix = (a, b, t) => a + (b - a) * t
const out = t => 1 - (1 - clamp(t)) ** 4
const both = t => { t = clamp(t); return t < .5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2 }
const eases = { out: t => 1 - 2 ** (-10 * clamp(t)) * (1 - clamp(t)), both, line: t => clamp(t), push: t => 1 - (1 - clamp(t)) ** 3 }
const show = (el, on) => { el.style.display = on ? '' : 'none' }
const { rest, heart, back, agent, archive, lighter, name, aah } = PARTS

const [module, before, app, fixed] = await Promise.all([WebAssembly.compileStreaming(fetch('/wasm/pulse.wasm')), ...['base', 'nimbus', 'fixed'].map(n => fetch(`/data/${n}.txt`).then(r => r.text()))])
await Promise.all(['880 100px Archivo', 'italic 600 100px Besley', '500 30px "Sometype Mono"', '640 30px "Sometype Mono"'].map(f => document.fonts.load(f)))
const logs = Object.fromEntries(await Promise.all(TAKES.map(async t => [t.name, (await (await fetch(`/takes/${t.name}.json`)).json()).log])))

// The body. It lives from the first picture on, whether it is seen or not, so its beat never leaves the grid.
const body = await openPulse({ canvas: $('#body'), module, app: before, still: true })
const display = openDisplay($('#glass'))
const R = 158
body.view.radius = R
body.view.wide = 9
body.view.names = false
body.resize(1920, 1080, 2)
display.resize(R, 2)
$('#body').style.cssText = 'width:1920px;height:1080px'
const place = (mb, x = 1400) => { const f = .56 + .44 * clamp((mb - 81.5) / 8.8), w = 980 * f, h = 900 * f; return { x: x - w / 2, y: 548 - h / 2, w, h } }
const frameOf = bar => Math.round(bar * BAR * FPS)
const events = new Map()
const when = (bar, does) => events.set(frameOf(bar), [...(events.get(frameOf(bar)) ?? []), does])
BUILDS.forEach(([, mb], i) => when(i / 2, () => { if (i === BUILDS.length - 1) body.take(app); body.lay(place(mb), false) }))
when(3.9, () => { body.put(1560, -260); body.hold(1690, -40, 1.12) })
const aim = name => { const at = body.spot(name); body.lead(at.x, at.y + 8); return at }
let hit
when(4.12, () => { hit = aim('NimbusCore') })
when(5.5, () => aim('radar-tour.mp4'))
when(6.5, () => aim('NimbusCore'))
when(lighter - .2, () => { body.lay(place(90.3), true); aim('storm-hero') })
when(lighter + .75, () => { body.take(fixed); body.lay(place(83.2), false) })
when(lighter + 1.4, () => aim('NimbusCore'))
let lived = -1
body.live(4 / 60)
function live(frame) {
  while (lived < frame) {
    lived++
    for (const does of events.get(lived) ?? []) does()
    body.live(1 / FPS)
    // The first contact, with a splash.
    if (lived === frameOf(4.5)) body.poke(hit.x, hit.y, 70, -.42)
    display.draw({ lens: body.lens, trace: body.trace, beat: body.beat, r: R, hue: HUES[body.lens.hue], dt: 1 / FPS })
  }
}

const shots = new Map()
async function picture(take, second) {
  const n = Math.max(1, Math.round(second * 60) + 1), key = `${take}/${String(n).padStart(5, '0')}`
  if (!shots.has(key)) {
    const r = await fetch(`/frames/${key}.jpg`)
    if (!r.ok) return null
    shots.set(key, await createImageBitmap(await r.blob()))
    if (shots.size > 3) { const [old] = shots.keys(); shots.get(old).close(); shots.delete(old) }
  }
  return shots.get(key)
}
function pointerAt(log, t) {
  let a = log[0], b = log[0]
  for (const e of log) { if (e.t <= t) a = e; b = e; if (e.t > t) break }
  const u = b.t > a.t ? clamp((t - a.t) / (b.t - a.t)) : 0
  return [mix(a.x, b.x, u), mix(a.y, b.y, u)]
}
function cameraAt(keys, bar) {
  if (bar <= keys[0][0]) return keys[0].slice(1, 6)
  for (let i = 1; i < keys.length; i++) {
    if (bar > keys[i][0]) continue
    const a = keys[i - 1], b = keys[i], t = eases[b[6] ?? 'line']((bar - a[0]) / (b[0] - a[0]))
    // Sizes go by their ratio, or a long way in looks fast at its end.
    const s = Math.exp(mix(Math.log(a[3]), Math.log(b[3]), t))
    return [mix(a[1], b[1], t), mix(a[2], b[2], t), s, mix(a[4], b[4], t), mix(a[5], b[5], t)]
  }
  return keys.at(-1).slice(1, 6)
}

const says = WORDS.map(([from, to, top, text, o = {}]) => {
  const el = document.createElement('div')
  el.className = 'say'
  el.innerHTML = text
  el.style.top = `${top}px`
  if (o.size) el.style.fontSize = `${o.size}px`
  if (o.middle) el.style.cssText += ';left:0!important;width:1920px;text-align:center;transform-origin:50% 50%'
  $('#stage').insertBefore(el, $('#end'))
  return { el, from, to, o }
})
const under = document.createElement('div')
under.className = 'small'
$('#stage').insertBefore(under, $('#end'))
const icon = $('#end img')
await icon.decode()

/** Shows picture `n` of the film. */
window.seek = async n => {
  const bar = n / FPS / BAR
  live(n)
  const take = TAKES.find(t => bar >= t.from && bar < t.to), again = bar >= lighter && bar < name, inBody = bar < 8.02 || again

  // The body, and the way into the glass.
  show($('#tissue'), inBody)
  if (inBody) {
    body.view.ink = clamp(bar / .22) * (1 - clamp((bar - name + .3) / .28))
    body.view.glass = bar < 3.9 ? 0 : again ? body.view.ink : 1
    body.draw()
    const into = again ? 0 : clamp((bar - 7.42) / .58), z = Math.exp(into ** 3 * Math.log(16)), slow = bar < 7.42 ? 1 + bar * .004 : 1.0297
    const { x, y } = body.lens, k = z * (again ? 1 + (bar - lighter) * .006 : slow)
    $('#tissue').style.transform = `translate(${mix(0, 960 - x, into ** 2)}px, ${mix(0, 540 - y, into ** 2)}px) translate(${x}px, ${y}px) scale(${k}) translate(${-x}px, ${-y}px)`
    $('#glass').style.transform = `translate(${x - R}px, ${y - R}px)`
    $('#glass').style.opacity = body.view.glass * (1 - clamp((into - .12) / .3))
  }

  // The red light goes out with the music, and then each beat of the heart lights it for a moment.
  const red = bar < rest || bar >= back ? 1 : bar < heart ? 1 - clamp((bar - rest) / .9) : 1 - .5 * clamp(((bar * 2) % 1) * 1.5)

  // The app.
  const win = $('#win'), pointer = $('#pointer'), ring = $('#ring')
  for (const el of [win, pointer, $('#side'), $('#red')]) show(el, !!take)
  show(ring, false)
  if (take) {
    const second = secondAt(take, bar), shot = await picture(take.name, second)
    if (shot) $('#shot').getContext('2d').drawImage(shot, 0, 0, 2480, 1560)
    // Whoever has no sound sees the heart all the same.
    const beat = take.beats && bar >= take.beats[0] && bar < take.beats[1] ? 1 + .024 * Math.exp(-(((((bar * 2) % 1) * BEAT - .08) / .07) ** 2)) : 1
    const [wx, wy, near, sx, sy] = cameraAt(take.camera, bar), s = near * beat, put = (x, y) => [sx + (x - wx) * s, sy + (y - wy) * s]
    const [ox, oy] = put(0, 0)
    win.style.transform = `translate(${ox}px, ${oy}px) scale(${s})`
    // Light falls only on what matters, where the picture would otherwise cut a sentence in two.
    const lit = take.lit?.find(([from, to]) => bar >= from && bar < to)
    $('#shot').style.maskImage = lit ? `linear-gradient(${lit[2].map(([y, light]) => `rgb(0 0 0 / ${light}) ${y}px`).join(', ')})` : ''
    const [px, py] = pointerAt(logs[take.name], second), [x, y] = put(px, py)
    const click = logs[take.name].filter(e => e.k === 'click' && e.t <= second).at(-1), since = click ? second - click.t : 9
    const press = 1 - .16 * Math.exp(-(((since - .05) / .06) ** 2)), k = (1.55 + .28 * Math.min(s, 2)) * press
    pointer.style.transform = `translate(${x - 2 * k}px, ${y - 1.5 * k}px) scale(${k})`
    pointer.style.opacity = bar < 8.35 && take.name === 'open' ? clamp((bar - 8.2) / .15) : 1
    if (since < .42) {
      const [cx, cy] = put(click.x, click.y)
      show(ring, true)
      ring.style.transform = `translate(${cx}px, ${cy}px) scale(${.35 + out(since / .42) * 1.5})`
      ring.style.opacity = 1 - since / .42
    }
    // What is behind the words fades where it always does, times `side`, or between the two places that `side` has for this bar.
    const side = $('#side').style, ends = Array.isArray(take.side) && take.side.filter(([b]) => bar >= b).at(-1)
    side.transform = $('#red').style.transform = `scaleX(${ends ? 1 : take.side ?? 1})`
    side.background = ends ? `linear-gradient(90deg, #12070a 0, #12070a ${ends[1]}px, #12070a00 ${ends[2]}px)` : ''
    side.opacity = take.name === 'open' ? clamp((bar - 8.62) / .25) : 1
    $('#red').style.opacity = side.opacity * red
  }
  $('#glow').style.opacity = bar < 4 ? clamp(bar / 3) * .85 : inBody || take ? .85 * red : mix(.85, .55, clamp((bar - name) / .3))

  // Words. They put on weight as they come, and those about losing it lose it.
  const slimmer = both((bar - lighter - .75) / 1.5)
  for (const { el, from, to, o } of says) {
    const on = bar >= from && bar < to
    show(el, on)
    if (!on) continue
    const t = (bar - from) * BAR, left = (to - bar) * BAR, a = out(t / .55)
    const wide = o.at === 'big' ? mix(66, 118, clamp((bar - .4) / 3.3) ** 1.3) : o.slim ? mix(125, 70, slimmer) : o.size === 300 ? 125 : mix(92, 122, a)
    el.style.fontStretch = `${wide}%`
    el.style.opacity = clamp(t / .16) * clamp(left / .2)
    el.style.transform = `translateY(${mix(34, 0, a)}px)`
  }

  // How heavy it is.
  const weight = $('#weight'), first = bar >= .2 && bar < 3.95, last = bar >= lighter + .35 && bar < name - .35
  show(weight, first || last)
  show(under, first || last || (bar >= 4.75 && bar < 7.45) || (bar >= aah + .7 && bar < aah + 2.1))
  under.style.textAlign = first || last || bar < 8 ? 'left' : 'center'
  under.style.width = first || last || bar < 8 ? 'auto' : '1692px'
  // The last words are as large as "Listen to your app.", so that they can be read on a phone.
  Object.assign(under.style, first || last || bar < 8 ? { font: '', fontStretch: '', letterSpacing: '', color: '' } : { font: '760 62px/1.1 Archivo', fontStretch: '118%', letterSpacing: '-.035em', color: '#f5f0ea' })
  if (first) {
    const i = Math.min(BUILDS.length - 1, Math.floor(bar * 2 + 1e-6)), t = clamp((bar * 2 - i) * BEAT / .42)
    const from = i ? BUILDS[i - 1][1] : BUILDS[0][1], mb = mix(from, BUILDS[i][1], out(t))
    weight.textContent = `${mb.toFixed(1)} MB`
    weight.style.top = '640px'
    weight.style.fontStretch = `${mix(64, 125, clamp((mb - 81.5) / 8.8))}%`
    weight.style.color = i === BUILDS.length - 1 ? '#ff3b55' : '#f5f0ea'
    weight.style.opacity = clamp((bar - .2) / .1) * clamp((3.95 - bar) / .1)
    under.textContent = `Nimbus ${BUILDS[i][0]}`
    under.style.top = '836px'
    under.style.opacity = weight.style.opacity
  } else if (last) {
    const mb = mix(89.8, 83.9, slimmer)
    weight.textContent = `${mb.toFixed(1)} MB`
    weight.style.top = '672px'
    weight.style.color = '#f5f0ea'
    weight.style.fontStretch = `${mix(125, 70, slimmer)}%`
    weight.style.opacity = clamp((bar - lighter - .35) / .1) * clamp((name - .35 - bar) / .1)
    under.textContent = 'Nimbus 7.4.1'
    under.style.top = '868px'
    under.style.opacity = weight.style.opacity
  } else if (bar < 8) {
    under.textContent = 'What makes it big.\nWhat can safely go.'
    under.style.top = '672px'
    under.style.opacity = clamp((bar - 4.75) / .12) * clamp((7.45 - bar) / .1)
  } else {
    under.textContent = 'Littmann never uploads your app.'
    under.style.top = '752px'
    under.style.opacity = clamp((bar - aah - .7) / .15) * clamp((aah + 2.1 - bar) / .1)
  }

  // The agent.
  const term = $('#term'), working = bar >= agent && bar < archive
  show(term, working)
  if (working) {
    term.style.transform = `translateY(${mix(60, 0, out((bar - agent) / .4))}px)`
    term.style.opacity = clamp((bar - agent) / .12) * clamp((archive - bar) / .1)
    let html = ''
    AGENT.forEach(([at, text], i) => {
      if (bar < at) return
      if (text[0] === '>') {
        const n = Math.floor((bar - at) * BAR * 27), whole = text.slice(2)
        html += `<u>&gt;</u> <b>${whole.slice(0, n)}</b>${bar < agent + 1.7 && Math.floor(bar * 4) % 2 === 0 ? '<b>▏</b>' : ''}\n\n`
      } else {
        const d = i - 2, done = d >= 0 && d < DONE.length && bar >= DONE[d]
        html += `${done ? `<i>${text}</i>   <u>gone</u>` : text}\n${i === 6 ? '\n' : ''}`
      }
    })
    term.firstChild.innerHTML = html
  }

  // The end.
  const end = $('#end'), closing = bar >= name && bar < aah - .2
  show(end, closing)
  if (closing) {
    const t = (bar - name) * BAR, [h1, p, small] = [$('#end h1'), $('#end p'), $('#end small')], away = clamp((aah - .25 - bar) / .14)
    const beat = 1 + .035 * Math.exp(-(((((bar * 2) % 1) * BEAT - .09) / .07) ** 2))
    icon.style.transform = `scale(${mix(.55, 1, out(t / .6)) * beat})`
    icon.style.opacity = clamp(t / .18)
    h1.style.fontStretch = `${mix(70, 125, out((t - .12) / .8))}%`
    h1.style.opacity = clamp((t - .12) / .2)
    for (const [el, at] of [[p, .97], [small, 1.45]]) { el.style.opacity = clamp((t - at) / .25); el.style.transform = `translateY(${mix(22, 0, out((t - at) / .5))}px)` }
    end.style.opacity = away
  }
  $('#black').style.opacity = bar < .1 ? 1 - bar / .1 : clamp((bar - BARS + .2) / .18)
  body.gl.finish()
}
window.FRAMES = FRAMES
window.FPS = FPS
await window.seek(0)
document.documentElement.dataset.ready = '1'
if (new URLSearchParams(location.search).has('play')) {
  const from = performance.now()
  const go = async () => { const n = Math.floor((performance.now() - from) / 1000 * FPS); if (n >= FRAMES) return; await window.seek(n); requestAnimationFrame(go) }
  go()
}
