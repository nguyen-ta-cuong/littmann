// The app on the table and the stethoscope on it. `site.pulse`, a WebAssembly module written in Blood,
// works out where everything is. This draws it with WebGL2 and decides nothing.

const CELL = 8
const MOST = 400
const encoder = new TextEncoder()
const decoder = new TextDecoder()

const QUAD = `#version 300 es
in vec2 corner;
out vec2 uv;
void main() { uv = corner * .5 + .5; gl_Position = vec4(corner, 0., 1.); }`

// Every part adds e^(-k * distance to its edge). The logarithm of the sum is the distance to the edge of
// all of them together, with the places where two meet rounded off, as liquids do.
const PARTS_V = `#version 300 es
in vec2 corner;
in vec4 rect;
in vec4 more;
uniform vec2 size;
uniform float pad;
out vec2 at;
flat out vec2 half_size;
flat out float swell;
void main() {
  half_size = max(rect.zw * .5, vec2(0.));
  swell = more.z;
  at = corner * (half_size + pad);
  vec2 p = rect.xy + half_size + at;
  gl_Position = vec4(p.x / size.x * 2. - 1., 1. - p.y / size.y * 2., 0., 1.);
}`
const PARTS_F = `#version 300 es
precision highp float;
in vec2 at;
flat in vec2 half_size;
flat in float swell;
uniform float k;
uniform float gap;
out vec4 sum;
void main() {
  float least = min(half_size.x, half_size.y);
  float g = min(gap + swell * 1.5, least * .4);
  vec2 b = half_size - g;
  float r = min(least * .55, 13.);
  vec2 q = abs(at) - b + r;
  float d = length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r;
  float w = exp(-k * clamp(d, -46., 60.)) * smoothstep(0., 3., least);
  sum = vec4(w, w * swell, w * min(least, 60.) / 60., 1.);
}`

// How high the surface is: round at the edges, lifted by the beat and by the water.
const HEIGHT_F = `#version 300 es
precision highp float;
in vec2 uv;
uniform sampler2D parts;
uniform sampler2D water;
uniform vec4 place;
uniform vec2 size;
uniform float k;
out vec4 height;
void main() {
  vec4 s = texture(parts, uv);
  float depth = log(max(s.r, 1e-6)) / k;
  float swell = s.g / max(s.r, 1e-6), large = s.b / max(s.r, 1e-6);
  vec2 p = vec2(uv.x, 1. - uv.y) * size;
  vec2 w = (p - place.xy) / place.zw;
  float wave = clamp(texture(water, clamp(w, 0., 1.)).r, -.34, .8);
  float round_ = mix(10., 21., large);
  float x = clamp((depth + 1.) / round_, 0., 1.);
  float h = sqrt(1. - (1. - x) * (1. - x));
  h *= mix(.62, 1.1, large) * (1. + swell * .3);
  height = vec4(h + wave * .5 * x, depth, wave, swell);
}`

const FINAL_F = `#version 300 es
precision highp float;
in vec2 uv;
uniform sampler2D heights;
uniform sampler2D chart;
uniform vec4 place;
uniform vec2 size;
uniform vec4 lens;     // x, y, radius, how far it is lifted
uniform vec2 stem;     // the way from the lens to its tube
uniform float dpr;
uniform float time;
uniform float beat;
uniform float ink;     // how much of the red there is
uniform float zoom;
uniform float glass;   // how much of the lens is there
uniform float print;
out vec4 color;

float hash(vec2 p) { uvec2 q = floatBitsToUint(p); uint n = (q.x ^ q.y * 2654435769u) * 2246822519u; n = (n ^ n >> 15) * 3266489917u; return float(n >> 8) / 16777216.; }
vec4 field(vec2 p) { return texture(heights, vec2(p.x / size.x, 1. - p.y / size.y)); }

// Two lamps, a long one at the upper left and a small one at the lower right.
vec3 room(vec3 r) {
  float a = smoothstep(.30, .52, dot(r, normalize(vec3(-.62, -.70, .52)))) * smoothstep(1.02, .80, abs(r.x + r.y * .25 + .62) * 2.1);
  float b = pow(max(dot(r, normalize(vec3(.72, .52, .42))), 0.), 22.);
  float sky = smoothstep(.2, -1., r.y) * .16;
  return vec3(1., .93, .90) * a + vec3(1., .34, .36) * b * .7 + vec3(.9, .5, .5) * sky;
}

vec3 tissue(vec2 p, out float cover) {
  float e = 1.35;
  vec4 c = field(p);
  float hx = field(p + vec2(e, 0.)).r - field(p - vec2(e, 0.)).r;
  float hy = field(p + vec2(0., e)).r - field(p - vec2(0., e)).r;
  float wx = field(p + vec2(9., 0.)).b - field(p - vec2(9., 0.)).b;
  float wy = field(p + vec2(0., 9.)).b - field(p - vec2(0., 9.)).b;
  vec3 n = normalize(vec3(-(hx * 5.2 + wx * 3.4), -(hy * 5.2 + wy * 3.4), 1.));
  cover = smoothstep(-1.2, .6, c.g);
  float h = c.r;
  vec3 l = normalize(vec3(-.55, -.72, .58));
  float lit = max(dot(n, l), 0.);
  // Light that went in comes out where there is less in its way.
  float thin = 1. - smoothstep(0., 15., c.g);
  vec3 deep = vec3(.085, .004, .012), full = vec3(.80, .045, .115), hot = vec3(1., .19, .23);
  vec3 col = mix(deep, full, .12 + .72 * lit * smoothstep(.0, .9, h));
  col += hot * thin * smoothstep(.12, .75, h) * .26;
  col += full * c.a * .30 + hot * max(c.b, 0.) * .35;
  float crease = smoothstep(.85, .12, h);
  col *= mix(1., .20, crease);
  vec3 r = reflect(vec3(0., 0., -1.), n);
  float edge = pow(1. - n.z, 2.2);
  col += room(r) * (.16 + .84 * edge) * 1.05 * smoothstep(.25, .8, h);
  // It falls off into the dark to the lower left.
  vec2 q = (p - place.xy) / place.zw;
  col *= mix(.34, 1.06, smoothstep(-.15, .85, q.x * .75 + (1. - q.y) * .45));
  return col;
}

vec3 screen(vec3 col, vec2 p) {
  // Printed in one ink on black: dots grow where it is dark.
  float l = dot(col, vec3(.45, .4, .15));
  mat2 m = mat2(.899, -.438, .438, .899);
  vec2 g = fract(m * p / 3.4) - .5;
  float dots = smoothstep(.50, .22, length(g) * (1.35 - clamp(l * 2.6, 0., .95)));
  return col * mix(1., .52 + .62 * dots, print * (1. - smoothstep(.18, .75, l)));
}

vec4 over(vec4 a, vec4 b) { return b + a * (1. - b.a); }

// What holds the parts together: a dark skin below them, wet enough to show the beat.
vec4 skin(vec2 p) {
  vec2 h = place.zw * .5, q = abs(p - place.xy - h) - h - 7. + 20.;
  float d = length(max(q, 0.)) + min(max(q.x, q.y), 0.) - 20.;
  float wx = field(p + vec2(7., 0.)).b - field(p - vec2(7., 0.)).b, wy = field(p + vec2(0., 7.)).b - field(p - vec2(0., 7.)).b;
  vec3 n = normalize(vec3(-wx * 5., -wy * 5., 1.));
  vec2 w = (p - place.xy) / place.zw;
  float far = mix(.45, 1., smoothstep(-.1, .9, w.x * .75 + (1. - w.y) * .45));
  vec3 c = vec3(.150, .012, .028) + vec3(.42, .03, .07) * pow(max(dot(n, normalize(vec3(-.5, -.66, .75))), 0.), 5.) * .5 + room(reflect(vec3(0., 0., -1.), n)) * .035;
  c += vec3(.9, .14, .2) * smoothstep(-5., -1., d) * .22;
  float a = smoothstep(.7, -.7, d);
  return vec4(c * far * a, a);
}

void main() {
  vec2 p = vec2(uv.x, 1. - uv.y) * size;
  float cover;
  vec3 col = tissue(p, cover);
  vec2 q = p - lens.xy;
  float d = length(q), R = lens.z;
  vec4 outc = vec4(0.);
  vec3 red = screen(col, p);
  // The stethoscope keeps the light off what is under it.
  float shade = smoothstep(R * 1.75, R * .75, length(q - vec2(R * .13, R * .20) * lens.w)) * .72 * glass;
  red *= 1. - shade;
  red += (hash(p * dpr + fract(time) * 61.) - .5) * .035;
  vec4 low = skin(p);
  low.rgb = screen(low.rgb, p) * (1. - shade * .8);
  outc = over(low, vec4(red * cover, cover)) * ink;
  outc.a = max(outc.a, shade * .5 * ink);

  if (glass > 0. && d < R + 26.) {
    float px = 1. / dpr;
    vec2 u = d > 0. ? q / d : vec2(0., -1.);
    // Under the glass is the map as the app shows it, larger, and bent at the rim.
    float x = clamp(d / R, 0., 1.);
    float bend = mix(1. / zoom, 1.06, pow(x, 5.));
    vec2 s = lens.xy + q * bend;
    vec3 seen;
    float split = pow(x, 6.) * 2.6;
    vec2 a = (s - place.xy) / place.zw, o = u * split / place.zw;
    seen.r = texture(chart, a + o).r; seen.g = texture(chart, a).g; seen.b = texture(chart, a - o).b;
    vec2 inside = step(vec2(0.), a) * step(a, vec2(1.));
    seen = mix(vec3(.045, .040, .043), seen, inside.x * inside.y);
    float up = field(s).b;
    seen *= 1. + up * .10 + beat * .05;
    // The dome of the glass.
    float rim = smoothstep(.70, 1., x);
    seen *= 1. - rim * .42;
    float arc = smoothstep(.985, .93, x) * smoothstep(.80, .90, x) * smoothstep(.35, .95, dot(u, normalize(vec2(-.62, -.78))));
    seen += vec3(1., .97, .95) * arc * .50;
    seen += vec3(1.) * smoothstep(.62, .0, length(q / R - vec2(-.34, -.46)) * 1.25) * .05;
    seen += vec3(1., .4, .42) * smoothstep(.90, 1., x) * smoothstep(.45, 1., dot(u, normalize(vec2(.6, .7)))) * .30;
    float in_ = smoothstep(R + px, R - px, d);
    outc = over(outc, vec4(seen * in_, in_) * glass);
    // A dark rubber ring, and around it the shell. It is white as bone, because the red one of the icon would not be seen on all this red.
    float rubber = smoothstep(R - 1. - px, R - 1., d) * smoothstep(R + 5. + px, R + 5., d);
    float t = clamp((d - (R + 4.)) / 17., 0., 1.);
    float shell = smoothstep(R + 4. - px, R + 4., d) * smoothstep(R + 21. + px, R + 21. - px, d);
    vec3 n = normalize(vec3(u * (t * 2. - 1.) * 1.25, .62));
    float lit = max(dot(n, normalize(vec3(-.55, -.72, .62))), 0.);
    float shine = pow(max(dot(n, normalize(vec3(-.40, -.55, .95))), 0.), 34.);
    vec3 bone = mix(vec3(.23, .19, .20), vec3(.97, .945, .92), .06 + .98 * lit) + shine * .30;
    bone = mix(bone, bone * vec3(1.05, .62, .62), smoothstep(.35, -.75, dot(u, vec2(-.6, -.8))) * .42);
    bone += (hash(p * dpr) - .5) * .02;
    outc = over(outc, vec4(vec3(.035, .030, .033) * rubber, rubber) * glass);
    outc = over(outc, vec4(bone * shell, shell) * glass);
  }
  color = outc;
}`

// The tube, as a ribbon with a round look.
const TUBE_V = `#version 300 es
in vec4 knot; // x, y, side, how far along
in vec2 way;
uniform vec2 size;
uniform float wide;
out float side;
out float along;
flat out float unused;
out vec2 across;
void main() {
  side = knot.z; along = knot.w; unused = 0.;
  across = vec2(-way.y, way.x);
  vec2 p = knot.xy + across * knot.z * (wide + 1.);
  gl_Position = vec4(p.x / size.x * 2. - 1., 1. - p.y / size.y * 2., 0., 1.);
}`
const TUBE_F = `#version 300 es
precision highp float;
in float side;
in float along;
in vec2 across;
uniform float wide;
uniform float dpr;
uniform float glass;
uniform float shadow;
uniform float pulse;   // where the beat is on its way up the tube
uniform float ends;
out vec4 color;
void main() {
  float s = side * (wide + 1.) / wide;
  float a = smoothstep(1. + 1. / wide / dpr, 1. - 1. / wide / dpr, abs(s)) * glass;
  if (shadow > 0.) { color = vec4(0., 0., 0., smoothstep(1., 0., abs(side)) * .34 * glass); return; }
  vec3 n = vec3(normalize(across) * s, sqrt(max(1. - s * s, 0.)));
  float lit = max(dot(n, normalize(vec3(-.55, -.72, .62))), 0.);
  float shine = pow(max(dot(n, normalize(vec3(-.36, -.52, .95))), 0.), 40.);
  vec3 c = mix(vec3(.20, .16, .17), vec3(.95, .92, .89), .05 + .97 * lit) + shine * .28;
  float metal = smoothstep(ends, ends + .004, along);
  c = mix(c, vec3(.62, .60, .60) * (.35 + lit) + shine * .8, metal);
  float glow = exp(-pow((along - pulse) * 9., 2.));
  c = mix(c, c * vec3(1.25, .42, .45), glow * .72 * (1. - metal));
  color = vec4(c * a, a);
}`

function program(gl, vertex, fragment) {
  const p = gl.createProgram()
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const s = gl.createShader(type)
    gl.shaderSource(s, source)
    gl.compileShader(s)
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw Error(gl.getShaderInfoLog(s))
    gl.attachShader(p, s)
  }
  gl.linkProgram(p)
  if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw Error(gl.getProgramInfoLog(p))
  const places = {}
  for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) {
    const { name } = gl.getActiveUniform(p, i)
    places[name] = gl.getUniformLocation(p, name)
  }
  return { p, u: places, a: name => gl.getAttribLocation(p, name) }
}

/** The colors of the map in the app, by hue (apps/ui/look.blood). */
export const HUES = ['#35507b', '#855d23', '#247261', '#422f37']

/** Bytes as the app writes them. */
export function sized(bytes) {
  const mb = bytes / 1048576
  if (mb >= 100) return `${Math.floor(mb)} MB`
  if (mb >= 1) return `${(Math.floor(mb * 10) / 10).toFixed(1)} MB`
  return `${Math.max(1, Math.floor(bytes / 1024))} KB`
}

export async function openPulse({ canvas, module, app, still = false, scale = 2 }) {
  const gl = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: still })
  if (!gl || !gl.getExtension('EXT_color_buffer_float') && !gl.getExtension('EXT_color_buffer_half_float')) throw Error('this browser has no WebGL2 with float targets')
  const { instance: { exports: e } } = await WebAssembly.instantiate(module instanceof WebAssembly.Module ? module : await module, {}).then(r => (r.instance ? r : { instance: r }))
  e.__wasm_call_ctors?.()
  const body = e.pulse_open()

  // Room in the module's memory for everything that comes out of it.
  const room = e.blood_alloc(MOST * CELL * 4 + 170 * 170 * 4 + 1024, 16) >>> 0
  const cellsAt = room, waterAt = room + MOST * CELL * 4, smallAt = waterAt + 170 * 170 * 4
  const floats = (at, n) => new Float32Array(e.memory.buffer, at, n)
  function lend(bytes, use) {
    const at = e.blood_alloc(bytes.length, 16) >>> 0
    new Uint8Array(e.memory.buffer, at, bytes.length).set(bytes)
    try { return use(at, bytes.length) } finally { e.blood_free(at, bytes.length) }
  }
  function name(node) {
    const n = e.pulse_name(body, node, smallAt, 1024) >>> 0
    const [text, bytes, path] = decoder.decode(new Uint8Array(e.memory.buffer, smallAt, n)).split('\t')
    return { text, bytes: +bytes, path }
  }

  const parts = program(gl, PARTS_V, PARTS_F), high = program(gl, QUAD, HEIGHT_F), last = program(gl, QUAD, FINAL_F), tube = program(gl, TUBE_V, TUBE_F)
  const quad = gl.createBuffer()
  gl.bindBuffer(gl.ARRAY_BUFFER, quad)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW)
  const cellBuffer = gl.createBuffer(), tubeBuffer = gl.createBuffer()

  function arrays(prog, set) {
    const v = gl.createVertexArray()
    gl.bindVertexArray(v)
    set(prog)
    gl.bindVertexArray(null)
    return v
  }
  const corner = prog => { const a = prog.a('corner'); gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0) }
  const partsArray = arrays(parts, prog => {
    corner(prog)
    gl.bindBuffer(gl.ARRAY_BUFFER, cellBuffer)
    for (const [n, at] of [['rect', 0], ['more', 16]]) { const a = prog.a(n); if (a < 0) continue; gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 4, gl.FLOAT, false, CELL * 4, at); gl.vertexAttribDivisor(a, 1) }
  })
  const highArray = arrays(high, corner), lastArray = arrays(last, corner)
  const tubeArray = arrays(tube, prog => {
    gl.bindBuffer(gl.ARRAY_BUFFER, tubeBuffer)
    for (const [n, c, at] of [['knot', 4, 0], ['way', 2, 16]]) { const a = prog.a(n); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, c, gl.FLOAT, false, 24, at) }
  })

  function texture(filter = gl.LINEAR) {
    const t = gl.createTexture()
    gl.bindTexture(gl.TEXTURE_2D, t)
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, filter], [gl.TEXTURE_MAG_FILTER, filter], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v)
    return t
  }
  const partsMap = texture(), highMap = texture(), waterMap = texture(), chartMap = texture()
  const partsInto = gl.createFramebuffer(), highInto = gl.createFramebuffer()
  const chart = document.createElement('canvas')

  let W = 0, H = 0, dpr = 1, place = { x: 0, y: 0, w: 1, h: 1 }, count = 0, moving = 0, total = 1
  const view = { radius: 122, zoom: 1.28, glass: 1, ink: 1, k: .17, gap: 1.6, print: 1, tube: true, wide: 7.5, lift: 1, names: true }
  let time = 0, hue = HUES

  function resize(w, h, ratio = Math.min(devicePixelRatio || 1, scale)) {
    W = w; H = h; dpr = ratio
    canvas.width = Math.round(w * dpr)
    canvas.height = Math.round(h * dpr)
    for (const [t, f] of [[partsMap, partsInto], [highMap, highInto]]) {
      gl.bindTexture(gl.TEXTURE_2D, t)
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, canvas.width, canvas.height, 0, gl.RGBA, gl.HALF_FLOAT, null)
      gl.bindFramebuffer(gl.FRAMEBUFFER, f)
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0)
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
  }

  /** Puts another build on the table. */
  function take(text) { return lend(encoder.encode(text), (at, n) => e.pulse_take(body, at, n)) }

  /** Lays the map out in this place of the canvas. With `now`, nothing moves there. */
  function lay(at, now = true) {
    place = at
    count = Math.min(MOST, e.pulse_lay(body, at.x, at.y, at.w, at.h, now) >>> 0)
    total = name(0).bytes || 1
    moving = now ? 0 : 1.9
    paint()
  }

  // The map as the app draws it, for under the glass.
  function paint() {
    const s = Math.min(3, view.zoom * dpr), g = chart.getContext('2d')
    chart.width = Math.round(place.w * s)
    chart.height = Math.round(place.h * s)
    g.scale(s, s)
    g.translate(-place.x, -place.y)
    g.fillStyle = '#0d0708'
    g.fillRect(place.x, place.y, place.w, place.h)
    e.pulse_cells(body, cellsAt, MOST * CELL)
    const c = floats(cellsAt, count * CELL).slice()
    g.textBaseline = 'alphabetic'
    const font = (w, px) => `${w} ${px}px -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, sans-serif`
    const fit = (text, room) => {
      if (g.measureText(text).width <= room) return text
      let n = text.length
      while (n > 1 && g.measureText(text.slice(0, n) + '…').width > room) n--
      return n > 1 ? text.slice(0, n) + '…' : ''
    }
    for (let i = 0; i < count; i++) {
      const [x, y, w, h, kind, frame, , node] = c.subarray(i * CELL, i * CELL + CELL)
      if (w < 1 || h < 1) continue
      g.fillStyle = frame ? '#2a181b' : hue[kind]
      g.beginPath()
      g.roundRect(x + .5, y + .5, Math.max(w - 1, .5), Math.max(h - 1, .5), Math.min(6, w * .09, h * .09))
      g.fill()
      if (!view.names || w < 30 || h < 16) continue
      const { text, bytes } = name(node), size = sized(bytes)
      if (frame) {
        g.font = font(500, 10.5)
        const wide = g.measureText(size).width
        g.fillStyle = '#f5ece6'
        g.fillText(fit(text, w - 10 - (w > 90 ? wide + 8 : 0)), x + 5, y + 13)
        if (w > 90) { g.fillStyle = '#b39f99'; g.font = font(400, 10); g.fillText(size, x + w - 5 - g.measureText(size).width, y + 13) }
      } else {
        g.fillStyle = '#f5ece6'
        g.font = font(500, 10.5)
        g.fillText(fit(text, w - 9), x + 5, y + 13)
        g.font = font(400, 10)
        if (h > 30 && g.measureText(size).width < w - 9) g.fillText(size, x + 5, y + 27)
      }
    }
    gl.bindTexture(gl.TEXTURE_2D, chartMap)
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, chart)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR)
    gl.generateMipmap(gl.TEXTURE_2D)
  }

  // A smooth line through the points of the tube, and which way it goes in each.
  function ribbon(n) {
    const k = floats(smallAt, n * 2), steps = 6, out = []
    const at = i => { const j = Math.max(0, Math.min(n - 1, i)); return [k[j * 2], k[j * 2 + 1]] }
    for (let i = 0; i < n - 1; i++) {
      const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)]
      for (let s = 0; s < steps + (i === n - 2 ? 1 : 0); s++) {
        const t = s / steps, t2 = t * t, t3 = t2 * t
        const f = (p, q, r, v) => .5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - v) * t2 + (3 * q - p - 3 * r + v) * t3)
        const g = (p, q, r, v) => .5 * (r - p + 2 * (2 * p - 5 * q + 4 * r - v) * t + 3 * (3 * q - p - 3 * r + v) * t2)
        const dx = g(a[0], b[0], c[0], d[0]), dy = g(a[1], b[1], c[1], d[1]), l = Math.hypot(dx, dy) || 1
        out.push([f(a[0], b[0], c[0], d[0]), f(a[1], b[1], c[1], d[1]), dx / l, dy / l])
      }
    }
    const v = new Float32Array(out.length * 12)
    out.forEach(([x, y, dx, dy], i) => { for (const s of [0, 1]) v.set([x, y, s ? 1 : -1, i / (out.length - 1), dx, dy], (i * 2 + s) * 6) })
    return v
  }

  const lens = { x: 0, y: 0, vx: 0, vy: 0, since: 0, beat: 0, cell: -1, node: -1, name: '', bytes: 0, share: 0, path: '', hue: 3 }
  function look() {
    e.pulse_lens(body, smallAt, 8)
    const [x, y, vx, vy, since, beat, cell] = floats(smallAt, 7)
    Object.assign(lens, { x, y, vx, vy, since, beat })
    if (cell !== lens.cell) {
      lens.cell = cell
      if (cell >= 0) {
        const c = floats(cellsAt, count * CELL).subarray(cell * CELL, cell * CELL + CELL)
        lens.node = c[7]
        lens.hue = c[4]
        const n = name(lens.node)
        Object.assign(lens, { name: n.text, bytes: n.bytes, share: n.bytes / total, path: n.path })
      }
    }
  }

  /** Lets time pass. Answers 1 when a beat begins, 2 when its second sound comes, and 0 else. */
  function live(seconds) {
    const said = e.pulse_live(body, seconds)
    time += seconds
    if (moving > 0) { moving -= seconds; paint() }
    e.pulse_cells(body, cellsAt, MOST * CELL)
    look()
    return said
  }

  function draw() {
    const cells = floats(cellsAt, count * CELL)
    // Frames are only room between the parts, so they are left out here.
    let n = 0
    const leaves = new Float32Array(count * CELL)
    for (let i = 0; i < count; i++) if (!cells[i * CELL + 5]) leaves.set(cells.subarray(i * CELL, i * CELL + CELL), n++ * CELL)
    gl.bindBuffer(gl.ARRAY_BUFFER, cellBuffer)
    gl.bufferData(gl.ARRAY_BUFFER, leaves.subarray(0, n * CELL), gl.DYNAMIC_DRAW)

    gl.disable(gl.DEPTH_TEST)
    gl.viewport(0, 0, canvas.width, canvas.height)
    gl.bindFramebuffer(gl.FRAMEBUFFER, partsInto)
    gl.clearColor(0, 0, 0, 0)
    gl.clear(gl.COLOR_BUFFER_BIT)
    gl.enable(gl.BLEND)
    gl.blendFunc(gl.ONE, gl.ONE)
    gl.useProgram(parts.p)
    gl.uniform2f(parts.u.size, W, H)
    gl.uniform1f(parts.u.pad, 34)
    gl.uniform1f(parts.u.k, view.k)
    gl.uniform1f(parts.u.gap, view.gap)
    gl.bindVertexArray(partsArray)
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, n)
    gl.disable(gl.BLEND)

    const grid = e.pulse_water(body, waterAt, 170 * 170) >>> 0, cols = grid >>> 16, rows = grid & 0xffff
    gl.activeTexture(gl.TEXTURE1)
    gl.bindTexture(gl.TEXTURE_2D, waterMap)
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16F, cols, rows, 0, gl.RED, gl.FLOAT, floats(waterAt, cols * rows))
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, partsMap)
    gl.bindFramebuffer(gl.FRAMEBUFFER, highInto)
    gl.useProgram(high.p)
    gl.uniform1i(high.u.parts, 0)
    gl.uniform1i(high.u.water, 1)
    gl.uniform4f(high.u.place, place.x, place.y, place.w, place.h)
    gl.uniform2f(high.u.size, W, H)
    gl.uniform1f(high.u.k, view.k)
    gl.bindVertexArray(highArray)
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4)

    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
    gl.clear(gl.COLOR_BUFFER_BIT)
    gl.bindTexture(gl.TEXTURE_2D, highMap)
    gl.activeTexture(gl.TEXTURE1)
    gl.bindTexture(gl.TEXTURE_2D, chartMap)
    gl.useProgram(last.p)
    const u = last.u
    gl.uniform1i(u.heights, 0)
    gl.uniform1i(u.chart, 1)
    gl.uniform4f(u.place, place.x, place.y, place.w, place.h)
    gl.uniform2f(u.size, W, H)
    gl.uniform4f(u.lens, lens.x, lens.y, view.radius, view.lift)
    gl.uniform1f(u.dpr, dpr)
    gl.uniform1f(u.time, still ? 0 : time)
    gl.uniform1f(u.beat, lens.beat)
    gl.uniform1f(u.ink, view.ink)
    gl.uniform1f(u.zoom, view.zoom)
    gl.uniform1f(u.glass, view.glass)
    gl.uniform1f(u.print, view.print)
    gl.bindVertexArray(lastArray)
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4)

    const knots = view.tube && view.glass > 0 ? e.pulse_tube(body, smallAt, 128) >>> 0 : 0
    if (knots > 1) {
      const v = ribbon(knots)
      gl.bindBuffer(gl.ARRAY_BUFFER, tubeBuffer)
      gl.enable(gl.BLEND)
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
      gl.useProgram(tube.p)
      gl.bindVertexArray(tubeArray)
      gl.uniform2f(tube.u.size, W, H)
      gl.uniform1f(tube.u.dpr, dpr)
      gl.uniform1f(tube.u.glass, view.glass)
      gl.uniform1f(tube.u.ends, .962)
      gl.uniform1f(tube.u.pulse, 1.05 - lens.since * 1.75)
      const under = v.slice()
      for (let i = 0; i < under.length; i += 6) { under[i] += 9; under[i + 1] += 15 }
      for (const [data, shadow, wide] of [[under, 1, view.wide * 2.1], [v, 0, view.wide]]) {
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW)
        gl.uniform1f(tube.u.shadow, shadow)
        gl.uniform1f(tube.u.wide, wide)
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, data.length / 6)
      }
      gl.disable(gl.BLEND)
    }
    gl.bindVertexArray(null)
  }

  if (app) take(app)
  return {
    view, lens, gl, resize, take, lay, live, draw, paint,
    get place() { return place },
    get total() { return total },
    reach: (x, y, w, h) => e.pulse_reach(body, x, y, w, h),
    lead: (x, y) => e.pulse_lead(body, x, y, 1),
    release: () => e.pulse_lead(body, 0, 0, 0),
    put: (x, y) => { e.pulse_put(body, x, y); look() },
    hold: (x, y, slack = 1.22) => e.pulse_hold(body, x, y, view.radius + 20, slack),
    /** The middle of the part with this name, or nothing. */
    spot(text) {
      const c = floats(cellsAt, count * CELL).slice()
      for (let i = 0; i < count; i++) if (name(c[i * CELL + 7]).text === text) return { x: c[i * CELL] + c[i * CELL + 2] / 2, y: c[i * CELL + 1] + c[i * CELL + 3] / 2 }
    },
    poke: (x, y, wide, by) => e.pulse_poke(body, x, y, wide, by),
    trace: t => e.pulse_trace(t),
    beat: e.pulse_length(),
    thump(rate, second, seconds = .42) {
      const n = Math.floor(rate * seconds), at = e.blood_alloc(n * 4, 16) >>> 0
      e.pulse_thump(rate, second ? 1 : 0, at, n)
      const out = floats(at, n).slice()
      e.blood_free(at, n * 4)
      return out
    },
  }
}
