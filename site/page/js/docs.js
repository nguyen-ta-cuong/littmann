// The docs: where the reader is, copying a command, and a search that needs no server.
const $ = (s, at = document) => at.querySelector(s)
const $$ = (s, at = document) => [...at.querySelectorAll(s)]

// On a phone the list of pages is folded.
const pages = $('.pages'), narrow = matchMedia('(max-width: 860px)')
const fold = () => { pages.open = !narrow.matches }
fold()
narrow.addEventListener('change', fold)

const links = $$('.pages li ul a'), places = links.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))))
function follow() {
  const end = innerHeight + scrollY >= document.documentElement.scrollHeight - 4
  const at = end ? places.length - 1 : Math.max(0, places.findLastIndex(p => p && p.getBoundingClientRect().top < innerHeight * .28))
  links.forEach((a, i) => (i === at ? a.setAttribute('aria-current', 'location') : a.removeAttribute('aria-current')))
}
if (links.length) { addEventListener('scroll', follow, { passive: true }); addEventListener('resize', follow); follow() }

for (const code of $$('.prose pre > code')) {
  const b = document.createElement('button')
  let timer
  b.type = 'button'
  b.textContent = 'Copy'
  b.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(code.textContent.replace(/^\$ /gm, '')); b.textContent = 'Copied' } catch { getSelection().selectAllChildren(code); b.textContent = 'Selected' }
    clearTimeout(timer)
    timer = setTimeout(() => { b.textContent = 'Copy' }, 1800)
  })
  code.after(b)
}

const form = $('.find'), input = $('input', form), hits = $('.hits', form)
let index, at = -1
// It is asked for once, however many keys somebody types until it is here, and again when that went wrong.
const load = () => (index ??= fetch(input.dataset.index).then(r => r.json()).catch(() => { index = undefined }))
input.addEventListener('focus', load)
const esc = s => s.replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`)

function rank(entry, words) {
  const title = entry.title.toLowerCase(), page = entry.page.toLowerCase(), text = entry.text.toLowerCase()
  let n = 0
  for (const w of words) {
    const here = (title.startsWith(w) ? 14 : title.includes(w) ? 9 : 0) + (page.includes(w) ? 4 : 0) + Math.min(4, text.split(w).length - 1)
    if (!here) return 0
    n += here
  }
  return n
}
async function search() {
  const asked = input.value, words = asked.toLowerCase().split(/\s+/).filter(Boolean)
  at = -1
  if (!words.length) { hits.hidden = true; return }
  const all = await load()
  if (input.value !== asked) return
  if (!all) { hits.innerHTML = '<li><p>The search did not load. Try again.</p></li>'; hits.hidden = false; return }
  const found = all.map(e => [rank(e, words), e]).filter(([n]) => n).sort((a, b) => b[0] - a[0]).slice(0, 8)
  hits.innerHTML = found.length ? found.map(([, e]) => {
    const text = e.text, i = Math.max(0, text.toLowerCase().indexOf(words[0]) - 24)
    return `<li><a href="${input.dataset.up}${e.at}"><b>${esc(e.title || e.page)}</b><span>${esc(e.title ? `${e.page}. ` : '')}${esc(text.slice(i, i + 90))}</span></a></li>`
  }).join('') : '<li><p>Nothing about that. Try one word.</p></li>'
  hits.hidden = false
}
input.addEventListener('input', search)
// Whoever is faster than the line gets there as soon as something is found.
form.addEventListener('submit', async e => { e.preventDefault(); if (hits.hidden) await search(); $$('a', hits)[Math.max(at, 0)]?.click() })
input.addEventListener('keydown', e => {
  const all = $$('a', hits)
  if (e.key === 'Escape') { input.value = ''; search(); input.blur() }
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp' || !all.length) return
  e.preventDefault()
  at = (at + (e.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length
  all.forEach((a, i) => a.setAttribute('aria-selected', String(i === at)))
})
addEventListener('keydown', e => {
  if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey || e.target.closest?.('input, textarea, [contenteditable]')) return
  e.preventDefault()
  input.focus()
})
