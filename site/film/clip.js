// clip.html?name=changes: one take with the pointer in it and a camera, 30 pictures in a second. The end fades into
// the beginning, so that it can go round. `changes-light` is the same take of the light window.
const CLIPS = {
  changes: { from: .3, to: 9.5, camera: [[.3, 620, 390, 1], [1.7, 620, 390, 1], [2.7, 575, 425, 1.5], [6.1, 575, 425, 1.52], [7.1, 905, 330, 1.52], [9.5, 905, 330, 1.54]] },
  archive: { from: .1, to: 6.8, camera: [[.1, 620, 390, 1], [1.7, 620, 390, 1], [2.7, 560, 560, 1.56], [6.8, 560, 562, 1.6]] },
}
const clamp = x => Math.min(1, Math.max(0, x)), mix = (a, b, t) => a + (b - a) * t
const ease = t => (t = clamp(t), t < .5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2)
const name = new URLSearchParams(location.search).get('name'), clip = CLIPS[name.replace('-light', '')]
const { log } = await (await fetch(`/takes/${name}.json`)).json()
const g = document.getElementById('shot').getContext('2d')
const load = async t => createImageBitmap(await (await fetch(`/frames/${name}/${String(Math.max(1, Math.round(t * 60) + 1)).padStart(5, '0')}.jpg`)).blob())
const start = await load(clip.from)
window.SIZE = [1488, 936]
window.FPS = 30
window.FRAMES = Math.round((clip.to - clip.from) * 30)
window.seek = async n => {
  const t = clip.from + n / 30, shot = await load(t), over = clamp((t - clip.to + .45) / .4), k = clip.camera
  let i = 1
  while (i < k.length - 1 && t > k[i][0]) i++
  const [a, b] = [k[i - 1], k[i]], u = ease((t - a[0]) / (b[0] - a[0]))
  let [x, y, s] = [1, 2, 3].map(c => mix(a[c], b[c], u))
  const back = ease(over)
  ;[x, y, s] = [mix(x, 620, back), mix(y, 390, back), mix(s, 1, back)]
  // The camera never looks past the edge of the window.
  const S = s * 1.2, X = Math.min(0, Math.max(1488 - 1240 * S, 744 - x * S)), Y = Math.min(0, Math.max(936 - 780 * S, 468 - y * S))
  document.getElementById('win').style.transform = `translate(${X}px, ${Y}px) scale(${S})`
  g.globalAlpha = 1
  g.drawImage(shot, 0, 0)
  if (over) { g.globalAlpha = over; g.drawImage(start, 0, 0) }
  shot.close()
  let p = log[0], q = log[0]
  for (const e of log) { if (e.t <= t) p = e; q = e; if (e.t > t) break }
  const v = q.t > p.t ? clamp((t - p.t) / (q.t - p.t)) : 0, click = log.filter(e => e.k === 'click' && e.t <= t).at(-1)
  const size = 1.5 * (1 - .16 * Math.exp(-((((click ? t - click.t : 9) - .05) / .06) ** 2)))
  const el = document.getElementById('pointer')
  el.style.transform = `translate(${X + mix(p.x, q.x, v) * S - 2 * size}px, ${Y + mix(p.y, q.y, v) * S - 1.5 * size}px) scale(${size})`
  el.style.opacity = 1 - over
}
await window.seek(0)
document.documentElement.dataset.ready = '1'
