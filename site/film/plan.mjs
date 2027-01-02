// When things happen in the film. The heart of `site.pulse` beats 62 times in a minute, two beats are a bar,
// and everything is on that grid: the cuts, the words and the music.
export const FPS = 60, BEAT = 60 / 62, BAR = BEAT * 2, BARS = 50.5
export const FRAMES = Math.round(BARS * BAR * FPS)

/** Where the parts begin that film.js draws and score.py plays by themselves. A scene that is put in moves them. At `rest` the beat stops and the red light goes out, at `heart` the
 * first launch is recorded, and at `back` both are there again. At `get` somebody clicks for the release from the App Store, and at `land` it stands beside the build. */
export const PARTS = { app: 8, rest: 21.5, heart: 23, back: 24.5, store: 26.5, get: 28, land: 29, agent: 34, archive: 39, lighter: 41.5, name: 45.5, aah: 48.3 }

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
  [18.12, 19.03, 521, '<em>Back.</em>'],
  [19.32, 20.7, 420, 'Dead\n<em>code.</em>'],
  [20.9, 22.4, 420, 'Cut it\n<em>out.</em>'],
  [23, 24.1, 420, 'The first\n<em>beat.</em>'],
  [24.2, 25.4, 420, 'Before the\nfirst <em>tap.</em>'],
  [25.5, 26.5, 420, 'Whose\n<em>code?</em>'],
  [26.8, 27.7, 420, 'Others are\n<em>lighter.</em>'],
  [28, 29.6, 420, 'So was\n<em>yours.</em>'],
  [29.75, 31.35, 420, 'What\n<em>grew?</em>', { size: 124 }],
  [31.68, 33.85, 420, 'The build\nthat <em>did it.</em>'],
  [34.15, 38.85, 132, 'Your agent <em>operates.</em>', { size: 124 }],
  [39.25, 41.3, 400, 'Xcode archives.\nIt <em>listens.</em>', { size: 96 }],
  [41.85, 45.15, 336, 'Lighter by\n<em>5.8 MB.</em>', { slim: true, size: 142 }],
  [48.3, 50.4, 392, 'Say <em>aah.</em>', { size: 300, middle: true }],
]

/** Seconds of a take that go by fast at first and then slower, as blood does that a heart has pushed. */
const pushed = (from, to, a, b) => [0, .1, .2, .35, .5, .7, 1].map(u => [+(from + (to - from) * u).toFixed(4), +(a + (b - a) * (1 - (1 - u) ** 3)).toFixed(3)])

/** The takes: from bar, to bar, name, and which second of it is on at which bar. `side` makes the dark side for the words wider, or has the two places, in
 * pixels and from a bar on, between which it fades. Between `beats` the window beats with the heart. `lit` leaves a part of the window in the dark whose sentences the edge of the picture
 * would cut in two: from bar, to bar, and how much light there is at which point from the top. After filming, measure the seconds again.
 * Two times at nearly the same bar leave out what is between them: in `open` the loading screen, which is there for five pictures, and in `trash` and
 * `code` a part of the half second in which the app looks at the project once more, so that things are gone with the word and the bells. */
export const TAKES = [
  { from: 7.98, to: 11.8, name: 'open', time: [[7.98, 3.42], [9.38, 6.12], [9.524, 6.4], [9.5241, 6.503], [11.8, 10.8]],
    camera: [[7.98, 570, 205, 7.2, 960, 540], [8.95, 620, 390, 1.24, 1010, 540, 'out'], [9.05, 620, 390, 1.24, 1010, 540], [9.4, 240, 284, 2.1, 1160, 520, 'both'], [9.62, 240, 284, 2.1, 1160, 520], [10.15, 565, 215, 1.8, 1215, 530, 'both'], [11.8, 575, 205, 1.86, 1215, 530]] },
  { from: 11.8, to: 15.2, name: 'finding', time: [[11.8, .85], [15.2, 7.43]],
    camera: [[11.8, 1010, 250, 1.95, 1250, 470], [12.3, 1010, 252, 1.98, 1250, 470], [12.85, 800, 470, 1.5, 1230, 545, 'both'], [13.5, 800, 480, 1.52, 1230, 545], [14.0, 760, 640, 1.64, 1335, 600, 'both'], [15.2, 760, 642, 1.68, 1335, 600]] },
  { from: 15.2, to: 19.2, name: 'trash', side: 1.15, time: [[15.2, 2.69], [16.25, 4.72], [16.31, 4.84], [16.3101, 5.26], [18.0, 7.98], [19.2, 10.3]],
    camera: [[15.2, 965, 342, 1.97, 1344, 608], [16.8, 965, 342, 2.03, 1340, 616], [17.35, 667, 589, 2.1, 1415, 560, 'both'], [19.2, 667, 589, 2.14, 1415, 560]] },
  { from: 19.2, to: 22.5, name: 'code', time: [[19.2, 3.14], [20.25, 5.175], [21.25, 7.045], [21.36, 7.258], [21.3601, 7.505], [22.5, 9.71]],
    camera: [[19.2, 541, 200, 1.98, 1378, 488], [20.4, 541, 200, 2.03, 1378, 488], [20.95, 940, 300, 1.95, 1315, 540, 'both'], [21.65, 940, 300, 1.98, 1315, 540], [22.1, 593, 585, 1.7, 1360, 540, 'both'], [22.5, 593, 585, 1.72, 1360, 540]] },
  // One beat of the heart for each launch. It pushes the blood ahead until the wall of the circle is brightest, and then the blood flows at its own pace. What lies between is left out. The
  // dive ends in the squares of the pages. So near, nobody reads anything of an order file there.
  { from: 22.5, to: 26.5, name: 'launch', beats: [23, 24.2], lit: [[22.5, 22.8116, [[618, 1], [622, 0], [655, 0], [662, 1]]], [24.5, 25.5, [[168, 1], [170, 0], [188, 0], [192, 1]]]], side: [[22.5, 620, 900], [24.5, 760, 930], [25.5, 745, 800]],
    time: [[22.5, 5.64], [22.75, 6.126], [22.8115, 6.211], [22.8116, 6.27], [22.9999, 6.27], [23, 6.367], [23.06, 7.61], [23.4999, 8.46], [23.5, 11.5], [23.56, 13.01], [23.9999, 13.86], [24, 16.6], [24.06, 17.51], [24.4999, 18.36], [24.5, 21.916], [25.4999, 23.746], [25.5, 26.438], [26, 26.718], [26.5, 27.688]],
    camera: [[22.5, 254, 680, 2.9, 1330, 560], [22.8115, 254, 680, 2.95, 1330, 560], [22.8116, 431.5, 393, 2.5, 1390, 540], [24.15, 431.5, 393, 2.5, 1390, 540], [24.4999, 449.5, 353, 16, 1330, 540, 'line'], [24.5, 37.8, 306.5, 18, 1330, 540], [25, 112, 185, 4.1, 1366, 540, 'out'], [25.4999, 112, 185, 4.12, 1366, 540], [25.5, 1052, 240, 3, 1350, 540], [26.5, 1052, 240, 3.05, 1350, 540]] },
  // The hand comes to an app on each eighth. Two beats push the blood through the tube of the download, and it lands beside the size of today's build. Code from the App Store is encrypted, so
  // the executable is one field in the map.
  { from: 26.5, to: 31.5, name: 'store',
    time: [[26.5, 4.333], [26.6875, 4.603], [26.75, 4.975], [26.7501, 6.996], [26.875, 7.496], [27, 8.026], [27.125, 8.156], [27.25, 8.246], [27.375, 8.426], [27.5, 9.056], [28, 9.974], [28.035, 10.05], ...pushed(28.0351, 28.47, 10.31, 17.2), ...pushed(28.5, 28.95, 17.22, 22.983), [28.9999, 23], [29, 26.489], [31.5, 31.328]],
    camera: [[26.5, 182, 201, 2.75, 1400.5, 540], [27.5, 182, 201, 2.8, 1400.5, 540], [27.97, 470, 290.6, 2.6, 1071, 571, 'both'], [28.035, 470, 290.6, 2.6, 1071, 571], [28.5, 470, 290.6, 2.6, 1071, 571], [28.95, 930, 290.6, 2.3, 1071, 571, 'push'], [28.9999, 930, 290.6, 2.3, 1071, 571], [29, 100, 170, 4, 1164, 540], [29.45, 100, 170, 4.05, 1164, 540], [29.95, 525, 262, 2.7, 1294, 540, 'both'], [30.25, 525, 262, 2.72, 1294, 540], [30.8, 528, 590, 2.6, 1279, 540, 'both'], [31.5, 528, 590, 2.65, 1279, 540]] },
  { from: 31.5, to: 34, name: 'history', side: [[31.5, 660, 860]], time: [[31.5, 1.42], [34, 6.259]],
    camera: [[31.5, 590, 430, 1.45, 1230, 560], [32.4, 590, 430, 1.5, 1230, 560], [33.15, 760, 330, 2, 1290, 480, 'both'], [34, 765, 330, 2.05, 1290, 480]] },
  { from: 39, to: 41.5, name: 'archive', time: [[39, .25], [41.5, 5.09]],
    camera: [[39, 620, 390, 1.24, 1060, 540], [39.65, 620, 390, 1.24, 1060, 540], [40.2, 585, 690, 2.05, 1300, 680, 'both'], [41.5, 585, 692, 2.1, 1300, 680]] },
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
  for (let i = 1; i < take.time.length; i++) {
    const [a, from] = take.time[i - 1], [b, to] = take.time[i]
    // Between two times at the same bar is what nobody sees, so nobody hears it either.
    if (b - a > .001 && second >= from && second <= to) return a + (b - a) * (second - from) / (to - from)
  }
}

/** The builds of the first bars: version and megabytes, one for each beat. */
export const BUILDS = [['7.1.0', 81.5], ['7.2.0', 84.0], ['7.2.1', 83.3], ['7.3.0', 85.0], ['7.3.1', 83.8], ['7.3.2', 84.2], ['7.4.0', 84.4], ['7.4.0', 90.3]]

/** What the agent does: how many bars after that part begins, and a line. One that begins with `>` is typed. */
export const AGENT = [
  [.35, '> Make this app smaller. Change only what littmann is certain of.'],
  [1.75, '<b>littmann query base.json --kind finding --confidence high --limit 5</b>'],
  [2, '  storm-hero           in 2 catalogs       1,639,025'],
  [2.125, '  Inter-Variable.ttf   3 copies            1,624,000'],
  [2.25, '  sunrise-hero         used nowhere        1,457,837'],
  [2.375, '  onboarding-map       used nowhere          979,550'],
  [2.5, '  paywall-globe        used nowhere          786,710'],
  [3.4, '<b>littmann diff base.json head.json</b>'],
  [3.75, '  94,193,222  to  88,030,558                <u>−6,162,664 bytes</u>'],
].map(([bar, text]) => [PARTS.agent + bar, text])
export const DONE = [2.75, 2.85, 2.95, 3.05, 3.15].map(bar => PARTS.agent + bar)

/** Everything that is to be heard, in seconds, for score.py. */
export function sounds(logs) {
  const s = bar => +(bar * BAR).toFixed(4), typed = AGENT[0][1].length - 2, { rest, back, store, lighter } = PARTS
  const search = TAKES.find(t => t.name === 'store')
  return {
    length: +(BARS * BAR).toFixed(4), beat: BEAT, bar: BAR,
    clicks: clicks(logs).map(s),
    keys: [...logs.store.filter(e => e.k === 'key').map(e => barAt(search, e.t)).filter(b => b !== undefined).map(s), ...Array.from({ length: typed }, (_, i) => +(s(AGENT[0][0]) + (i + 1) / 27).toFixed(4))],
    lines: AGENT.slice(1).map(([bar]) => s(bar)), done: DONE.map(s),
    words: WORDS.map(([bar]) => s(bar)),
    // In the rest, nothing is heard of them.
    moves: TAKES.flatMap(t => t.camera.filter(k => k[6] === 'both').map(k => k[0] - .45)).filter(bar => bar < rest || bar > back).map(s),
    parts: PARTS, contact: s(4.5), zoom: [s(7.42), s(PARTS.app)], grow: s(3.5), trash: [s(16.32), s(18.12)], code: s(21.46),
    others: s(store + .375),
    slim: [s(lighter + .75), s(lighter + 2.1)], end: s(PARTS.name), aah: s(PARTS.aah + .12),
  }
}
