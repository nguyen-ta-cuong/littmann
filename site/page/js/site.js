// What every page has: light and dark, and the line between two parts that beats.
const root = document.documentElement
const button = document.getElementById('theme')
const still = matchMedia('(prefers-reduced-motion: reduce)')

export const isLight = () => root.dataset.theme === 'light'
function name() {
  button?.setAttribute('aria-label', isLight() ? 'Use dark mode' : 'Use light mode')
  document.querySelector('meta[name=theme-color]').content = isLight() ? '#f7f3ec' : '#0c0a0b'
}
button?.addEventListener('click', () => {
  root.dataset.theme = isLight() ? 'dark' : 'light'
  try { localStorage.setItem('littmann-theme', root.dataset.theme) } catch {}
  name()
  dispatchEvent(new CustomEvent('littmann-theme'))
})
name()

const bump = (t, at, wide) => Math.exp(-(((t - at) / wide) ** 2))
/** One beat on a monitor, as `trace` in site/pulse/heart.blood has it. */
export const trace = t => .13 * bump(t, .10, .028) - .12 * bump(t, .178, .009) + bump(t, .20, .0105) - .27 * bump(t, .224, .0125) + .25 * bump(t, .43, .05)

// The line, with its beat where `data-at` says, from 0 to 1.
for (const line of document.querySelectorAll('.pulse')) {
  const at = Number(line.dataset.at ?? .3), wide = 1200, high = 64
  let d = `M0 ${high / 2}`
  for (let x = 0; x <= 150; x += 1.5) d += `L${(at * wide - 40 + x).toFixed(1)} ${(high / 2 - trace(x / 270) * 27).toFixed(2)}`
  d += `L${wide} ${high / 2}`
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('viewBox', `0 0 ${wide} ${high}`)
  svg.setAttribute('preserveAspectRatio', 'none')
  svg.setAttribute('aria-hidden', 'true')
  svg.innerHTML = `<path d="${d}"/><path d="${d}" pathLength="1" stroke-dasharray=".16 1.2" stroke-dashoffset=".16"/>`
  const box = document.createElement('div')
  box.className = line.className
  box.append(svg)
  line.replaceWith(box)
  if (still.matches) continue
  const run = svg.lastChild
  new IntersectionObserver((seen, watch) => {
    if (!seen[0].isIntersecting) return
    watch.disconnect()
    run.animate([{ strokeDashoffset: .16 }, { strokeDashoffset: -1.02 }], { duration: 1500, easing: 'cubic-bezier(.35, 0, .4, 1)', fill: 'forwards' }).finished.then(() => run.remove(), () => {})
  }, { threshold: 1, rootMargin: '0px 0px -12% 0px' }).observe(box)
}
