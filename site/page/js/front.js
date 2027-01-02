// The front page. Everything on it can be read without this.
import { FONT, openDisplay } from './display.js'
import { HUES, openPulse, sized } from './pulse.js'
import { isLight, trace } from './site.js'

const $ = (s, at = document) => at.querySelector(s)
const $$ = (s, at = document) => [...at.querySelectorAll(s)]
const still = matchMedia('(prefers-reduced-motion: reduce)')
const color = name => getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim()

/** Calls `tick(seconds)` for each frame while `el` is on screen, and nobody looks at another tab. */
function whileSeen(el, tick) {
  let seen = false, frame = 0, last = 0
  const go = now => {
    frame = requestAnimationFrame(go)
    const dt = last ? Math.min(.1, (now - last) / 1000) : 1 / 60
    last = now
    tick(dt)
  }
  const mind = () => {
    const run = seen && !document.hidden
    if (run && !frame) { last = 0; frame = requestAnimationFrame(go) }
    if (!run && frame) { cancelAnimationFrame(frame); frame = 0 }
  }
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; mind() }).observe(el)
  document.addEventListener('visibilitychange', mind)
}

// The app on the table. ------------------------------------------------------------------------------
async function table() {
  const hero = $('.hero'), box = $('.table'), listen = $('#listen'), glass = $('#glass')
  const instead = why => { box.classList.add('still'); console.info(`The front page shows a picture instead: ${why}`) }
  let p
  try {
    const [app, module] = await Promise.all([fetch('data/nimbus.txt').then(r => r.text()), WebAssembly.compileStreaming(fetch('wasm/pulse.wasm')), document.fonts.load(FONT)])
    p = await openPulse({ canvas: $('#body'), module, app })
  } catch (err) { return instead(err.message) }
  // A phone does this to a page that nobody has looked at for a while.
  let lost = false
  $('#body').addEventListener('webglcontextlost', () => {
    lost = listen.hidden = true
    sound?.audio.close()
    sound = undefined
    instead('the graphics chip has let go of it')
  })
  const display = openDisplay(glass)
  p.view.names = false
  let W = 0, H = 0, begun = false, frames = 0, spent = 0, sharpness = 2
  function fit() {
    const at = hero.getBoundingClientRect(), wide = innerWidth > 860
    if (at.width === W && at.height === H) return
    W = at.width; H = at.height
    const r = wide ? Math.min(128, W * .092) : 86
    p.view.radius = r
    p.view.wide = wide ? 7.5 : 6
    p.resize(W, H, Math.min(devicePixelRatio || 1, sharpness))
    display.resize(r, Math.min(devicePixelRatio, 2))
    const words = $('.actions').parentElement.lastElementChild.getBoundingClientRect(), bar = $('.top').getBoundingClientRect()
    // It begins where the words end.
    const end = Math.max(...$$('.words > *').map(e => e.getBoundingClientRect().right)) - at.left
    const place = wide ? { x: Math.round(Math.max(W * .43, end + 26)), y: Math.round(bar.bottom - at.top + 4), w: 0, h: 0 } : { x: 18, y: Math.round(words.bottom - at.top + 26), w: Math.round(W * 1.08), h: 0 }
    if (wide) place.w = Math.round((W - place.x) * 1.12)
    place.h = H - place.y + 26
    const l = listen.getBoundingClientRect()
    // The lens stays off the menu, and where it can be read.
    p.reach(place.x + r * (wide ? 1.12 : 1.1), place.y + r * (wide ? 1.02 : .8), W - place.x - r * (wide ? 2.05 : 2.3), H - place.y - r * 1.75)
    p.lay(place, begun || still.matches)
    if (!begun) p.put(l.left - at.left + 30, still.matches ? place.y + r : -r - 40)
    p.hold(l.left - at.left + l.width / 2, l.top - at.top + l.height / 2, 1.2)
    begun = true
  }
  listen.hidden = false
  fit()
  const paint = dt => {
    p.draw()
    const r = p.view.radius
    display.draw({ lens: p.lens, trace: p.trace, beat: p.beat, r, hue: HUES[p.lens.hue], dt })
    glass.style.transform = `translate3d(${(p.lens.x - r).toFixed(2)}px, ${(p.lens.y - r).toFixed(2)}px, 0)`
  }
  // Without motion there is one picture, and one more wherever the visitor points.
  const settle = () => { for (let i = 0; i < 70; i++) p.live(1 / 60); paint(1) }

  let rest = 0
  const lead = e => {
    const at = hero.getBoundingClientRect(), x = e.clientX - at.left, y = e.clientY - at.top, on = p.place
    if (x < on.x - 30 || y < on.y - 20) return p.release()
    p.lead(x, y)
    if (still.matches) settle()
  }
  hero.addEventListener('pointermove', e => { if (e.pointerType !== 'touch') lead(e) })
  hero.addEventListener('pointerleave', () => p.release())
  hero.addEventListener('pointerdown', e => {
    if (e.target.closest('a, button')) return
    lead(e)
    const at = hero.getBoundingClientRect()
    p.poke(e.clientX - at.left, e.clientY - at.top, 44, -.9)
    if (e.pointerType === 'touch') { clearTimeout(rest); rest = setTimeout(() => p.release(), 4200) }
  })

  // What it sounds like: louder for what is heavier, and only when somebody asks for it.
  let sound
  listen.addEventListener('click', async () => {
    const on = listen.getAttribute('aria-pressed') !== 'true'
    listen.setAttribute('aria-pressed', String(on))
    $('span', listen).textContent = on ? 'Listening' : 'Listen'
    if (!sound) {
      const audio = new AudioContext(), out = audio.createGain(), low = audio.createBiquadFilter()
      const beats = [false, true].map(second => { const data = p.thump(audio.sampleRate, second), b = audio.createBuffer(1, data.length, audio.sampleRate); b.copyToChannel(data, 0); return b })
      low.type = 'lowpass'
      low.connect(out)
      out.connect(audio.destination)
      sound = { audio, out, low, beats }
    }
    await sound.audio.resume()
    sound.out.gain.setTargetAtTime(on ? .95 : 0, sound.audio.currentTime, .04)
    sound.on = on
  })
  const beat = said => {
    if (!sound?.on) return
    const heavy = p.lens.cell < 0 ? .1 : Math.sqrt(Math.min(p.lens.share, .2) / .2)
    const s = sound.audio.createBufferSource(), g = sound.audio.createGain()
    s.buffer = sound.beats[said & 1 ? 0 : 1]
    s.playbackRate.value = 1.5 - heavy * .5
    g.gain.value = .22 + heavy * .78
    sound.low.frequency.value = 260 + heavy * 900
    s.connect(g).connect(sound.low)
    s.start()
  }

  // A slow chip gets fewer points to draw, instead of fewer pictures.
  const ease = dt => {
    if (++frames > 40) spent += dt
    if (frames < 130) return
    const slow = spent / 90 > 1 / 38
    frames = slow ? 0 : -1e9
    spent = 0
    if (slow && sharpness > .5) { sharpness = Math.min(sharpness, devicePixelRatio) * .66; p.resize(W, H, sharpness) }
  }
  if (still.matches) settle()
  else whileSeen(hero, dt => {
    if (lost) return
    const said = p.live(dt)
    if (said) beat(said)
    paint(dt)
    ease(dt)
  })
  box.classList.add('ready')
  new ResizeObserver(() => { if (lost) return; fit(); if (still.matches) settle() }).observe(hero)
}
table()

// The film. ------------------------------------------------------------------------------------------
{
  const film = $('#film'), video = $('video', film), play = $('#play')
  play.addEventListener('click', e => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return
    e.preventDefault()
    film.hidden = false
    film.scrollIntoView({ block: 'center', behavior: still.matches ? 'auto' : 'smooth' })
    video.play().catch(() => {})
    // Then the space bar stops it. Safari draws a ring around it also for a click of the mouse, which has a `detail`.
    video.focus({ preventScroll: true, focusVisible: !e.detail })
  })
  $('#stop').addEventListener('click', () => { video.pause(); film.hidden = true; play.focus() })
}

// The app itself, once somebody comes near it. ------------------------------------------------------
{
  const box = $('#window'), img = $('#still'), says = $('#tab-says'), tabs = $$('.live [data-tab]')
  const names = ['map', 'changes', 'history', 'binaries', 'symbols', 'code', 'launch']
  const words = ['Every file, module and image, as large as it is. Red can go.', 'What 7.4.0 has gained and lost since 7.3.2.', 'Every build of the app that this Mac knows.', 'Code, link data and local symbols of every binary.', 'What the linker put in, down to the function.', 'Swift and Objective-C that nothing uses. Tick it, and Remove code takes it out.', 'What runs when the app starts, whose it is, and what of it is new since 7.3.2.']
  let frame, tab = 0
  const tell = message => frame?.contentWindow?.postMessage({ littmann: message }, location.origin)
  const picture = () => { img.src = `media/${names[tab]}${isLight() ? '-light' : ''}.webp` }
  function show(to) {
    tab = to
    tabs.forEach((b, i) => b.setAttribute('aria-pressed', String(i === to)))
    says.textContent = words[to]
  }
  tabs.forEach((b, i) => b.addEventListener('click', () => { show(i); frame ? tell({ tab: i }) : picture() }))
  addEventListener('littmann-theme', () => { frame ? tell({ theme: isLight() ? 'light' : 'dark' }) : picture() })
  addEventListener('message', e => {
    const m = e.origin === location.origin && e.source === frame?.contentWindow && e.data?.littmann
    if (!m) return
    if (m.ready) { box.classList.add('on'); if (tab) tell({ tab }) }
    if (m.failed) { frame.remove(); frame = null; box.closest('.live').classList.add('pictures') }
    if (m.tab !== undefined) show(m.tab)
    if (m.wish) says.textContent = { copy: 'Copied. Give it to your agent.', open: 'On your Mac, this opens an app of yours.', finder: 'On your Mac, this shows the file in the Finder.', other: 'This page has only 7.4.0 and 7.3.2. Your Mac compares any two.', record: 'On your Mac, this starts your app in a simulator.', build: 'On your Mac, this has Xcode build your app first.', show: 'On your Mac, this shows the simulator.', save: 'On your Mac, this saves the file for the linker.', forget: 'On your Mac, this forgets where the file for the linker is.' }[m.wish] ?? ''
  })
  // It needs the width of a window. On a phone there are pictures of it.
  new IntersectionObserver(([e], watch) => {
    if (!e.isIntersecting || box.clientWidth < 760 || !('WebAssembly' in window)) return
    watch.disconnect()
    frame = document.createElement('iframe')
    frame.title = 'Littmann, running in this page'
    frame.src = `demo/?theme=${isLight() ? 'light' : 'dark'}`
    frame.allow = 'clipboard-write'
    box.append(frame)
  }, { rootMargin: '160px' }).observe(box)
  if (isLight()) picture()
}

// Pictures and films of the real window, as dark or as light as the page. The films play while they can be seen. -----
const dressed = file => isLight() ? file.replace(/\.\w+$/, '-light$&') : file
for (const img of $$('.clip img')) {
  const file = img.getAttribute('src'), dress = () => { img.src = dressed(file) }
  if (isLight()) dress()
  addEventListener('littmann-theme', dress)
}
for (const video of $$('.clip video')) {
  // Both are equally long, so the light one goes on where the dark one was.
  const dress = () => {
    const at = video.currentTime, plays = !video.paused
    video.poster = dressed(video.dataset.poster)
    video.src = dressed(video.dataset.src)
    video.currentTime = at
    if (plays) video.play().catch(() => {})
  }
  if (still.matches) video.controls = true
  // Nothing of it is loaded before somebody comes near.
  new IntersectionObserver(([e], watch) => { if (e.isIntersecting) { watch.disconnect(); dress() } }, { rootMargin: '800px' }).observe(video)
  new IntersectionObserver(([e]) => {
    if (still.matches) return
    e.intersectionRatio > .45 ? video.play().catch(() => {}) : video.pause()
  }, { threshold: [0, .5], rootMargin: '120px' }).observe(video)
  addEventListener('littmann-theme', () => { if (video.src) dress() })
}

/** A canvas that is as sharp as the screen. */
function sharp(canvas) {
  const g = canvas.getContext('2d'), size = { w: 0, h: 0, g }
  const fit = () => {
    const d = Math.min(devicePixelRatio, 2)
    size.w = canvas.clientWidth
    size.h = canvas.clientHeight
    canvas.width = size.w * d
    canvas.height = size.h * d
    g.setTransform(d, 0, 0, d, 0, 0)
  }
  fit()
  return Object.assign(size, { fit })
}

// Every build as a beat: up for what it gained, down for what it lost. -------------------------------
async function history() {
  const box = $('#builds'), says = $('.says', box), c = sharp($('canvas', box))
  const rows = (await (await fetch('demo/data/history.txt')).text()).trim().split('\n').map(l => l.split('\t'))
  const builds = rows.map(([version, number, when, bytes], i) => ({ name: `${version} (${number})`, when, size: sized(+bytes), by: i ? +bytes - +rows[i - 1][3] : 0 }))
  const most = Math.max(...builds.map(b => Math.abs(b.by)))
  const text = (b, i) => (b.by ? `${b.by > 0 ? '+' : '−'}${sized(Math.abs(b.by))}` : i ? 'same size' : 'the first one')
  let at = builds.length - 2, ran = still.matches ? 1 : 0, shown = at, top
  const edge = () => Math.max(c.w * .05, 24), gap = () => (c.w - 2 * edge()) / (builds.length - 1), x = i => edge() + gap() * i
  function height(px) {
    let y = 0
    for (const [i, b] of builds.entries()) {
      const t = (px - x(i)) / gap() * .62 + .2
      if (t < -.05 || t > .75) continue
      const s = Math.sign(b.by) * Math.sqrt(Math.abs(b.by) / most)
      y += trace(t) * (s < 0 ? s * .8 : Math.max(s, .05))
    }
    return y
  }
  function draw(pace = 1) {
    const { g, w, h } = c, mid = h * .72, high = h * .5, red = color('red'), rule = color('rule')
    g.clearRect(0, 0, w, h)
    g.lineWidth = 1
    g.strokeStyle = rule
    const step = Math.max(22, w / 56)
    for (const [n, a] of [[1, .42], [5, .95]]) {
      g.globalAlpha = a
      g.beginPath()
      for (let gx = edge() % step; gx < w; gx += step * n) { g.moveTo(gx, 0); g.lineTo(gx, h) }
      for (let gy = mid % step; gy < h; gy += step * n) { g.moveTo(0, gy); g.lineTo(w, gy) }
      g.stroke()
    }
    g.globalAlpha = 1
    const end = w * ran, fine = gap() / 96
    g.beginPath()
    // A pulse is thinner than a pixel on a phone. So every build is a point of the line, or its tip would be missing.
    g.moveTo(0, mid - height(0) * high)
    for (let px = edge() % fine; px <= end; px += fine) g.lineTo(px, mid - height(px) * high)
    g.strokeStyle = red
    g.lineWidth = Math.max(2.2, w / 560)
    g.lineJoin = 'round'
    g.stroke()
    const px = ran < 1 ? end : x(shown), peak = ran < 1 ? height(end) : height(x(at))
    g.beginPath()
    g.arc(px, mid - (ran < 1 ? peak : height(x(shown))) * high, 6.5, 0, 7)
    g.fillStyle = color('ink')
    g.fill()
    g.font = `500 13px ${color('mono')}`
    g.fillStyle = color('muted')
    g.textAlign = 'center'
    let free = -99
    builds.forEach((b, i) => {
      const v = b.name.split(' ')[0]
      if (i && v === builds[i - 1].name.split(' ')[0] || x(i) - free < 46 || x(i) > end) return
      free = x(i)
      g.fillText(v, x(i), h - 14)
    })
    if (ran >= 1) {
      const wide = says.offsetWidth, left = Math.max(6, Math.min(x(shown) - wide / 2, w - wide - 6))
      // Above all that lies below them, so that no pulse of a neighbor runs through the words.
      let highest = 0
      for (let px = left; px <= left + wide; px += 3) highest = Math.max(highest, height(px))
      for (const i of builds.keys()) if (x(i) >= left && x(i) <= left + wide) highest = Math.max(highest, height(x(i)))
      const to = Math.max(0, mid - highest * high - says.offsetHeight - 26)
      top = top === undefined ? to : top + (to - top) * pace
      says.style.transform = `translate(${left.toFixed(1)}px, ${top.toFixed(1)}px)`
    }
    says.style.opacity = ran >= 1 ? 1 : 0
  }
  function pick(i) {
    at = Math.min(builds.length - 1, Math.max(0, i))
    const b = builds[at]
    $('b', says).textContent = text(b, at)
    $('span', says).textContent = `${b.name}, ${b.size}, ${b.when}`
    says.classList.toggle('grew', b.by > 0)
    box.setAttribute('aria-valuenow', at + 1)
    box.setAttribute('aria-valuetext', `${b.name}, ${b.when}, ${b.size}, ${text(b, at)}`)
  }
  const nearest = e => Math.round((e.clientX - box.getBoundingClientRect().left - edge()) / gap())
  box.setAttribute('aria-valuemax', builds.length)
  box.addEventListener('pointermove', e => pick(nearest(e)))
  box.addEventListener('pointerdown', e => pick(nearest(e)))
  box.addEventListener('keydown', e => {
    const to = { ArrowLeft: at - 1, ArrowDown: at - 1, ArrowRight: at + 1, ArrowUp: at + 1, Home: 0, End: builds.length - 1 }[e.key]
    if (to === undefined) return
    e.preventDefault()
    pick(to)
  })
  pick(at)
  whileSeen(box, dt => {
    if (ran < 1) ran = Math.min(1, ran + dt / 2.1)
    const pace = still.matches ? 1 : Math.min(1, dt * 13)
    shown += (at - shown) * pace
    draw(pace)
  })
  new ResizeObserver(() => { c.fit(); draw() }).observe(box)
  // The words get wider when their font arrives after the first picture, and must not stick out of the page.
  new ResizeObserver(() => draw(still.matches ? 1 : 0)).observe(says)
}
history()

// Three channels of a monitor. ----------------------------------------------------------------------
for (const channel of $$('.channel')) {
  const c = sharp($('canvas', channel)), kind = channel.dataset.kind
  const [every, high] = { fast: [.34, .43], light: [1.1, .20], flat: [1, 0] }[kind]
  let t = 2.75
  const draw = () => {
    const { g, w, h } = c, across = 3.4, head = (t / across % 1) * w
    g.clearRect(0, 0, w, h)
    g.lineWidth = 2.2
    g.lineJoin = 'round'
    g.strokeStyle = color('red')
    // Like on a real one, the line is written over itself, with a gap in front of the pen.
    for (const [from, to, when] of [[0, head, 0], [head + 26, w, -across]]) {
      g.beginPath()
      for (let x = from; x <= to; x += 1.25) {
        const s = Math.floor(t / across) * across + when + x / w * across
        g.lineTo(x, h * .62 - (s < 0 ? 0 : trace((s % every) * Math.max(1, .5 / every))) * h * high)
      }
      g.stroke()
    }
    g.beginPath()
    g.arc(head, h * .62 - trace((t % every) * Math.max(1, .5 / every)) * h * high, 4.5, 0, 7)
    g.fillStyle = color('ink')
    g.fill()
  }
  if (still.matches) { t = 3.3; draw(); addEventListener('littmann-theme', draw) } else whileSeen(channel, dt => { t += dt; draw() })
  new ResizeObserver(() => { c.fit(); draw() }).observe(channel)
}

// The terminal. --------------------------------------------------------------------------------------
{
  const box = $('.terminal'), tabs = $$('[role=tab]', box), copy = $('#copy')
  const panel = t => document.getElementById(t.getAttribute('aria-controls'))
  let now = tabs[0], timer
  function show(to, focus) {
    now = to
    for (const t of tabs) { const on = t === to; t.setAttribute('aria-selected', String(on)); t.tabIndex = on ? 0 : -1; panel(t).hidden = !on }
    if (focus) to.focus()
    copy.textContent = 'Copy'
  }
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => show(t))
    t.addEventListener('keydown', e => {
      const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key]
      if (to === undefined) return
      e.preventDefault()
      show(tabs[(to + tabs.length) % tabs.length], true)
    })
  })
  copy.addEventListener('click', async () => {
    const pre = $('pre', panel(now))
    try { await navigator.clipboard.writeText(pre.dataset.copy); copy.textContent = 'Copied' } catch { getSelection().selectAllChildren(pre); copy.textContent = 'Selected' }
    clearTimeout(timer)
    timer = setTimeout(() => { copy.textContent = 'Copy' }, 1800)
  })
}
