// Drawings for the symbols of macOS that the bar of the app has. Browsers do not know those.
const decoder = new TextDecoder()
const DRAWINGS = {
  'sidebar.left': '<rect x="2" y="4" width="16" height="12.4" rx="2.6"/><path d="M7.6 4v12.4M4 7h1.6M4 9.4h1.6M4 11.8h1.6"/>',
  'sidebar.right': '<rect x="2" y="4" width="16" height="12.4" rx="2.6"/><path d="M12.4 4v12.4M14.4 7H16M14.4 9.4H16M14.4 11.8H16"/>',
  'arrow.clockwise': '<path d="M16.4 10.4a6.4 6.4 0 1 1-2.1-4.7M14.9 2.6v3.5h-3.6"/>',
  folder: '<path d="M2.4 14V5.8A1.6 1.6 0 0 1 4 4.2h3.4l1.8 1.9H16a1.6 1.6 0 0 1 1.6 1.6V14a1.7 1.7 0 0 1-1.7 1.7H4.1A1.7 1.7 0 0 1 2.4 14ZM2.4 8.4h15.2"/>',
}
const paths = new Map()

/** The drawing as paths of a canvas. */
function pathsOf(name) {
  if (!paths.has(name)) {
    const svg = DRAWINGS[name] ?? '', list = []
    for (const [, d] of svg.matchAll(/<path d="([^"]+)"/g)) list.push(new Path2D(d))
    for (const [, x, y, w, h, r] of svg.matchAll(/<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="([\d.]+)"/g)) {
      const p = new Path2D()
      p.roundRect(+x, +y, +w, +h, +r)
      list.push(p)
    }
    paths.set(name, list)
  }
  return paths.get(name)
}

/** Paints what `pkg/ui` calls the icons of a frame: 48 bytes for each, with its place, name and color. */
globalThis.drawSymbols = (ink, frame, scale) => {
  if (!frame.iconCount || !frame.icons) return
  const bytes = new Uint8Array(frame.icons.buffer, frame.icons.byteOffset, frame.iconCount * 48)
  const data = new DataView(bytes.buffer, bytes.byteOffset, bytes.length)
  const text = new Uint8Array(frame.text.buffer, frame.text.byteOffset, frame.textBytes)
  ink.save()
  ink.setTransform(scale, 0, 0, scale, 0, 0)
  for (let p = 0; p < bytes.length; p += 48) {
    const [x, y, w, h] = [0, 4, 8, 12].map(o => data.getFloat32(p + o, true))
    const from = data.getUint32(p + 32, true), name = decoder.decode(text.slice(from, from + data.getUint32(p + 36, true)))
    const [r, g, b, a] = bytes.subarray(p + 44, p + 48)
    ink.save()
    ink.translate(x, y)
    ink.scale(w / 20, h / 20)
    ink.lineWidth = 1.45
    ink.lineCap = ink.lineJoin = 'round'
    ink.strokeStyle = `rgba(${r},${g},${b},${a / 255})`
    for (const d of pathsOf(name)) ink.stroke(d)
    ink.restore()
  }
  ink.restore()
}
