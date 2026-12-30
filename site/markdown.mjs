// As much of Markdown as the docs need: headings, paragraphs, lists, tables, code, notes and links.
//
//   ## Heading {#name}     a name of its own, else it is made from the words
//   > [!NOTE] …            a note
//   <kbd>⌘1</kbd>          keys, as they are

const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
export const plain = s => s.replace(/<\/?kbd>/g, '').replace(/`([^`]*)`/g, '$1').replace(/\*\*(.+?)\*\*/g, '$1').replace(/(^|[^*])\*([^*]+)\*/g, '$1$2').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
export const nameOf = s => plain(s).toLowerCase().replace(/[’']/g, '').replace(/[^a-z0-9_]+/g, '-').replace(/^-|-$/g, '')

function inline(s) {
  const kept = []
  const keep = html => `\u0000${kept.push(html) - 1}\u0000`
  s = s.replace(/`([^`]+)`/g, (_, c) => keep(`<code>${esc(c)}</code>`)).replace(/<kbd>(.*?)<\/kbd>/g, (_, k) => keep(`<kbd>${esc(k)}</kbd>`))
  s = esc(s)
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, text, to) => `<a href="${to}"${/^https?:/.test(to) ? ' rel="noopener"' : ''}>${text}</a>`)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*\w])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>')
  return s.replace(/\u0000(\d+)\u0000/g, (_, i) => kept[i])
}

/** Colors for a shell, JSON, YAML and plain output. */
function colored(code, kind) {
  let s = esc(code)
  if (kind === 'json') return s.replace(/(&quot;(?:[^&]|&(?!quot;))*&quot;)(\s*:)?/g, (_, t, colon) => (colon ? `<b>${t}</b>${colon}` : `<s>${t}</s>`))
  if (kind === 'yaml') return s.replace(/^(\s*-?\s*)([\w-]+)(:)/gm, '$1<b>$2</b>$3').replace(/(^|\s)(#.*)$/gm, '$1<i>$2</i>')
  if (kind === 'blood') return s.replace(/(^|\s)(\/\/.*)$/gm, '$1<i>$2</i>').replace(/\b(name|caps|entry|deps)(:)/g, '<b>$1</b>$2').replace(/(&quot;.*?&quot;)/g, '<s>$1</s>')
  if (kind === 'bash' || kind === 'sh') return s.replace(/(^|\s)(#.*)$/gm, '$1<i>$2</i>').replace(/(^|\s)(--?[a-z][\w-]*)/g, '$1<b>$2</b>')
  return s
}

const cells = line => line.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map(c => c.trim().replace(/\\\|/g, '|'))

export function render(text) {
  const lines = text.replace(/\r/g, '').split('\n'), out = [], heads = [], sections = [{ id: '', title: '', text: '' }]
  const say = s => { sections.at(-1).text += `${plain(s)} ` }
  let i = 0
  const list = (indent, ordered) => {
    const items = []
    while (i < lines.length) {
      const m = /^(\s*)([-*]|\d+\.)\s+(.*)$/.exec(lines[i])
      if (!m || m[1].length < indent || (m[1].length === indent && /\d/.test(m[2]) !== ordered)) break
      if (m[1].length > indent) { items[items.length - 1].more += list(m[1].length, /\d/.test(m[2])); continue }
      const item = { text: m[3], more: '' }
      i++
      while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*([-*]|\d+\.)\s/.test(lines[i])) item.text += ` ${lines[i++].trim()}`
      say(item.text)
      items.push(item)
    }
    const tag = ordered ? 'ol' : 'ul'
    return `<${tag}>${items.map(t => `<li>${inline(t.text)}${t.more}</li>`).join('')}</${tag}>`
  }
  while (i < lines.length) {
    const line = lines[i]
    let m
    if (!line.trim()) { i++; continue }
    if ((m = /^```(\w*)(?:\s+(.*))?$/.exec(line))) {
      const code = []
      i++
      while (i < lines.length && !lines[i].startsWith('```')) code.push(lines[i++])
      i++
      say(code.join(' '))
      out.push(`<pre${m[2] ? ` data-name="${esc(m[2])}"` : ''}><code>${colored(code.join('\n'), m[1])}</code></pre>`)
      continue
    }
    if ((m = /^(#{2,4})\s+(.*?)(?:\s+\{#([\w-]+)\})?$/.exec(line))) {
      const id = m[3] ?? nameOf(m[2]), html = inline(m[2]), level = m[1].length
      if (level === 2) heads.push({ id, html })
      sections.push({ id, title: plain(m[2]), text: '' })
      out.push(`<h${level} id="${id}">${html}<a class="place" href="#${id}" aria-label="Link to this section"></a></h${level}>`)
      i++
      continue
    }
    if (line.startsWith('|') && /^\|[\s:|-]+\|$/.test(lines[i + 1]?.trim() ?? '')) {
      const head = cells(line), right = cells(lines[i + 1]).map(c => c.endsWith(':'))
      i += 2
      const rows = []
      while (i < lines.length && lines[i].startsWith('|')) rows.push(cells(lines[i++]))
      rows.forEach(r => say(r.join(' ')))
      const cell = (tag, c, n) => `<${tag}${right[n] ? ' class="right"' : ''}>${inline(c)}</${tag}>`
      out.push(`<div class="table"><table>${head.some(Boolean) ? `<thead><tr>${head.map((c, n) => cell('th', c, n)).join('')}</tr></thead>` : ''}<tbody>${rows.map(r => `<tr>${r.map((c, n) => cell('td', c, n)).join('')}</tr>`).join('')}</tbody></table></div>`)
      continue
    }
    if (line.startsWith('>')) {
      const said = []
      while (i < lines.length && lines[i].startsWith('>')) said.push(lines[i++].replace(/^>\s?/, ''))
      const body = said.join(' ').replace(/^\[!NOTE\]\s*/, '')
      say(body)
      out.push(`<p class="note">${inline(body)}</p>`)
      continue
    }
    if ((m = /^(\s*)([-*]|\d+\.)\s/.exec(line))) { out.push(list(m[1].length, /\d/.test(m[2]))); continue }
    const said = []
    while (i < lines.length && lines[i].trim() && !/^(#{2,4}\s|```|>|\||\s*([-*]|\d+\.)\s)/.test(lines[i])) said.push(lines[i++].trim())
    if (!said.length) said.push(lines[i++])
    say(said.join(' '))
    out.push(`<p>${inline(said.join(' '))}</p>`)
  }
  return { html: out.join('\n'), heads, sections: sections.filter(s => s.text.trim() || s.title) }
}
