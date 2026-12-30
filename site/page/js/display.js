// The display on the stethoscope: what is under it, how heavy that is, and how it beats.
import { sized } from './pulse.js'

const FACE = 'Archivo, "Arial Narrow", system-ui, sans-serif'
// The canvas of Safari cannot stretch a font. There, the wide end of the same file has a name of its own, from css/front.css.
const WIDE = 'fontStretch' in CanvasRenderingContext2D.prototype ? FACE : `"Archivo Wide", ${FACE}`
/** What has to be loaded before the first picture. */
export const FONT = `860 40px ${WIDE}`

/** Draws the display over the glass, `r` wide to each side, on a canvas of its own. */
export function openDisplay(canvas) {
  const g = canvas.getContext('2d')
  let shown = 0, now = '', heavy = 0, tint = null
  function resize(r, dpr) {
    canvas.width = canvas.height = Math.round(r * 2 * dpr)
    canvas.style.width = canvas.style.height = `${r * 2}px`
    g.setTransform(dpr, 0, 0, dpr, 0, 0)
  }
  function fit(text, weight, wide, size, room) {
    let px = size
    do { g.font = `${weight} ${px}px ${wide ? WIDE : FACE}`; g.fontStretch = wide ? 'ultra-expanded' : 'normal' } while (g.measureText(text).width > room && (px -= 1) > 9)
    return px
  }
  const parse = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16))
  function draw({ lens, trace, beat, r, hue, dt }) {
    const on = lens.cell >= 0
    if (lens.path + lens.name !== now) { now = lens.path + lens.name; shown = 0 }
    shown = Math.min(1, shown + dt * 5)
    heavy += (Math.sqrt(Math.min(lens.share, .2) / .2) - heavy) * Math.min(1, dt * 7)
    g.clearRect(0, 0, r * 2, r * 2)
    if (!on) return
    g.save()
    g.beginPath()
    g.arc(r, r, r - 2, 0, 7)
    g.clip()
    // It takes on the color of what it is on, and lets the map be seen at the rim.
    const to = parse(hue)
    tint = tint ? tint.map((c, i) => c + (to[i] - c) * Math.min(1, dt * 9)) : to
    const fill = g.createRadialGradient(r, r, r * .5, r, r, r * .98)
    const rgb = tint.map(Math.round).join(' ')
    fill.addColorStop(0, `rgb(${rgb} / .95)`)
    fill.addColorStop(.55, `rgb(${rgb} / .82)`)
    fill.addColorStop(1, `rgb(${rgb} / 0)`)
    g.fillStyle = fill
    g.fillRect(0, 0, r * 2, r * 2)
    const ink = tint[0] * .3 + tint[1] * .59 + tint[2] * .11 < 112 ? '#fff' : '#0b1118'
    // The beat runs through from the right, larger for what is heavier.
    const mid = r * 1.45, high = r * (.07 + .33 * heavy), across = 1.5
    g.beginPath()
    for (let x = 0; x <= r * 2; x += 1.5) {
      const t = lens.since - (1 - x / (r * 2)) * across
      const y = mid - trace(((t % beat) + beat) % beat) * high
      x ? g.lineTo(x, y) : g.moveTo(x, y)
    }
    g.lineWidth = 2.2
    g.lineJoin = 'round'
    g.strokeStyle = ink
    g.globalAlpha = .82
    g.stroke()
    g.globalAlpha = shown
    g.fillStyle = ink
    g.textAlign = 'center'
    const lift = (1 - shown) * 5
    fit(lens.name, 640, false, r * .135, r * 1.34)
    g.fillText(lens.name, r, r * .60 + lift)
    const text = sized(lens.bytes)
    fit(text, 860, true, r * .33, r * 1.52)
    g.letterSpacing = '-0.045em'
    g.fillText(text, r, r * .97 + lift)
    g.letterSpacing = '0px'
    g.restore()
  }
  return { resize, draw }
}
