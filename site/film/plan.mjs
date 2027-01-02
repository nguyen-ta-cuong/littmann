// When things happen in the film. The heart of `site.pulse` beats 62 times in a minute, two beats are a bar,
// and everything is on that grid: the cuts, the words and the music.
export const FPS = 60, BEAT = 60 / 62, BAR = BEAT * 2, BARS = 47.0
export const FRAMES = Math.round(BARS * BAR * FPS)

/** Where the parts begin that film.js draws and score.py plays by themselves. A scene that is put in moves them. */
export const PARTS = { app: 8, agent: 29.1, archive: 34.1, lighter: 36.7, name: 40.65, aah: 44.8 }

/** What stands on screen: from bar, to bar, top, lines, and how large. */
export const WORDS = [
  [.35, 3.95, 248, 'Every release,', { at: 'big', size: 98 }],
  [1.35, 3.95, 344, 'a little <em>heavier.</em>', { at: 'big', size: 98 }],
  [4.45, 7.45, 330, 'Listen to\nyour <em>app.</em>', { size: 142 }],
  [8.75, 9.72, 420, 'Found by\n<em>itself.</em>'],
  [9.95, 11.65, 420, 'Down to\nthe <em>module.</em>'],
  [11.95, 13.55, 420, 'What\ncan <em>go.</em>'],
  [13.72, 15.05, 420, 'And what\nto <em>do.</em>'],
  [15.35, 17.42, 420, 'One click.'],
  [16.32, 17.42, 521, '<em>Gone.</em>'],
  [17.58, 19.03, 420, 'One more.'],
  [18.07, 19.03, 521, '<em>Back.</em>'],
  [19.32, 20.7, 420, 'Dead\n<em>code.</em>'],
  [20.9, 22.52, 420, 'Cut it\n<em>out.</em>'],
  [22.78, 23.6, 420, 'Then\nand <em>now.</em>'],
  [23.78, 25.95, 420, 'What\n<em>grew?</em>', { size: 124 }],
  [26.28, 28.9, 420, 'The build\nthat <em>did it.</em>'],
  [29.25, 33.95, 132, 'Your agent <em>operates.</em>', { size: 124 }],
  [34.35, 36.5, 400, 'Xcode archives.\nIt <em>listens.</em>', { size: 96 }],
  [37.05, 40.3, 336, 'Lighter by\n<em>5.8 MB.</em>', { slim: true, size: 142 }],
  [44.8, 46.9, 392, 'Say <em>aah.</em>', { size: 300, middle: true }],
]

/** The takes: from bar, to bar, name, and which second of it is on at which bar. `side` makes the dark side for the words wider.
 * Two times at nearly the same bar leave out what is between them: in `open` the loading screen, which is there for five pictures, and in `trash` and
 * `code` a part of the half second in which the app looks at the project once more, so that things are gone with the word and the bells. */
export const TAKES = [
  { from: 7.98, to: 11.8, name: 'open', time: [[7.98, 3.42], [9.38, 6.12], [9.524, 6.4], [9.5241, 6.503], [11.8, 10.8]],
    camera: [[7.98, 570, 205, 7.2, 960, 540], [8.95, 620, 390, 1.24, 1010, 540, 'out'], [9.05, 620, 390, 1.24, 1010, 540], [9.4, 240, 284, 2.1, 1160, 520, 'both'], [9.62, 240, 284, 2.1, 1160, 520], [10.15, 565, 215, 1.8, 1215, 530, 'both'], [11.8, 575, 205, 1.86, 1215, 530]] },
  { from: 11.8, to: 15.2, name: 'finding', time: [[11.8, .85], [15.2, 7.43]],
    camera: [[11.8, 1010, 250, 1.95, 1250, 470], [12.3, 1010, 252, 1.98, 1250, 470], [12.85, 800, 470, 1.5, 1230, 545, 'both'], [13.5, 800, 480, 1.52, 1230, 545], [14.0, 760, 640, 1.64, 1335, 600, 'both'], [15.2, 760, 642, 1.68, 1335, 600]] },
  { from: 15.2, to: 19.2, name: 'trash', side: 1.15, time: [[15.2, 2.69], [16.25, 4.72], [16.31, 4.84], [16.3101, 5.26], [18.0, 7.98], [19.2, 10.3]],
    camera: [[15.2, 965, 342, 1.97, 1344, 608], [16.8, 965, 342, 2.03, 1340, 616], [17.35, 667, 589, 2.1, 1415, 560, 'both'], [19.2, 667, 589, 2.14, 1415, 560]] },
  { from: 19.2, to: 22.7, name: 'code', time: [[19.2, 3.14], [20.25, 5.175], [21.25, 7.045], [21.36, 7.258], [21.3601, 7.505], [22.7, 10.1]],
    camera: [[19.2, 541, 200, 1.98, 1378, 488], [20.4, 541, 200, 2.03, 1378, 488], [20.95, 940, 300, 1.95, 1315, 540, 'both'], [21.65, 940, 300, 1.98, 1315, 540], [22.15, 593, 585, 1.7, 1360, 540, 'both'], [22.7, 593, 585, 1.72, 1360, 540]] },
  { from: 22.7, to: 26.1, name: 'changes', time: [[22.7, .72], [26.1, 7.3]],
    camera: [[22.7, 238, 348, 2.15, 1170, 540], [22.98, 238, 348, 2.15, 1170, 540], [23.55, 560, 410, 1.4, 1230, 540, 'both'], [24.8, 560, 420, 1.44, 1230, 540], [25.4, 470, 560, 1.95, 1200, 560, 'both'], [26.1, 470, 560, 2, 1200, 560]] },
  { from: 26.1, to: 29.1, name: 'history', time: [[26.1, 1.42], [29.1, 7.2]],
    camera: [[26.1, 590, 430, 1.45, 1230, 560], [27.0, 590, 430, 1.5, 1230, 560], [27.75, 760, 330, 2, 1290, 480, 'both'], [29.1, 765, 330, 2.05, 1290, 480]] },
  { from: 34.1, to: 36.7, name: 'archive', time: [[34.1, .25], [36.7, 5.28]],
    camera: [[34.1, 620, 390, 1.24, 1060, 540], [34.75, 620, 390, 1.24, 1060, 540], [35.3, 585, 690, 2.05, 1300, 680, 'both'], [36.7, 585, 692, 2.1, 1300, 680]] },
]

/** Clicks of the pointer, in bars, for the picture and for the sound. */
export const clicks = logs => TAKES.flatMap(t => (logs[t.name] ?? []).filter(e => e.k === 'click').map(e => barAt(t, e.t)).filter(b => b !== undefined))

const line = (keys, x) => {
  if (x <= keys[0][0]) return keys[0][1]
  for (let i = 1; i < keys.length; i++) if (x <= keys[i][0]) return keys[i - 1][1] + (keys[i][1] - keys[i - 1][1]) * (x - keys[i - 1][0]) / (keys[i][0] - keys[i - 1][0])
  return keys.at(-1)[1]
}
export const secondAt = (take, bar) => line(take.time, bar)
export const barAt = (take, second) => {
  const bar = line(take.time.map(([b, s]) => [s, b]), second)
  return second >= take.time[0][1] && second <= take.time.at(-1)[1] ? bar : undefined
}

/** The builds of the first bars: version and megabytes, one for each beat. */
export const BUILDS = [['7.1.0', 81.5], ['7.2.0', 84.0], ['7.2.1', 83.3], ['7.3.0', 85.0], ['7.3.1', 83.8], ['7.3.2', 84.2], ['7.4.0', 84.4], ['7.4.0', 90.3]]

/** What the agent does: bar, line. A line that begins with `>` is typed. */
export const AGENT = [
  [29.45, '> Make this app smaller. Change only what littmann is certain of.'],
  [30.85, '<b>littmann query base.json --kind finding --confidence high --limit 5</b>'],
  [31.1, '  storm-hero           in 2 catalogs       1,639,025'],
  [31.225, '  Inter-Variable.ttf   3 copies            1,624,000'],
  [31.35, '  sunrise-hero         used nowhere        1,457,837'],
  [31.475, '  onboarding-map       used nowhere          979,550'],
  [31.6, '  paywall-globe        used nowhere          786,710'],
  [32.5, '<b>littmann diff base.json head.json</b>'],
  [32.85, '  94,193,222  to  88,030,558                <u>−6,162,664 bytes</u>'],
]
export const DONE = [31.85, 31.95, 32.05, 32.15, 32.25]

/** Everything that is to be heard, in seconds, for score.py. */
export function sounds(logs) {
  const s = bar => +(bar * BAR).toFixed(4), typed = AGENT[0][1].length - 2
  return {
    length: +(BARS * BAR).toFixed(4), beat: BEAT, bar: BAR,
    clicks: clicks(logs).map(s),
    keys: Array.from({ length: typed }, (_, i) => +(s(AGENT[0][0]) + (i + 1) / 27).toFixed(4)),
    lines: AGENT.slice(1).map(([bar]) => s(bar)), done: DONE.map(s),
    words: WORDS.map(([bar]) => s(bar)),
    moves: TAKES.flatMap(t => t.camera.filter(k => k[6] === 'both').map((k, i) => s(k[0] - .45))),
    parts: PARTS, contact: s(4.5), zoom: [s(7.42), s(PARTS.app)], grow: s(3.5), trash: [s(16.32), s(18.07)], code: s(21.46),
    slim: [s(PARTS.lighter + .75), s(PARTS.lighter + 2.1)], end: s(PARTS.name), aah: s(PARTS.aah + .12),
  }
}
