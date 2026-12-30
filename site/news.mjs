// What each version brought. The docs say it to people, and latest.json to the app, which shows it before an update.
//
//   node site/news.mjs           the latest version that the docs know
//   node site/news.mjs 0.1.4     what is new in that one, as JSON
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { plain } from './markdown.mjs'

const PAGE = '11-news.md'
/** The card in the app has room for so many sentences, each of so many bytes (`MAX_NEWS` and `MAX_SENTENCE` in
 * apps/mac/update.blood). It would leave out the rest. */
const MOST = 5, LONGEST = 140

/** All versions on the page, the latest first, each with its sentences. */
export async function versions() {
  const out = []
  for (const line of (await readFile(new URL(`docs/${PAGE}`, import.meta.url), 'utf8')).split('\n')) {
    const version = /^## (\d+\.\d+\.\d+)\b/.exec(line)?.[1]
    if (version) out.push({ version, news: [] })
    else if (out.length && line.startsWith('- ')) out.at(-1).news.push(plain(line.slice(2)).trim())
  }
  return out
}

export async function newsOf(version) {
  const found = (await versions()).find(v => v.version === version)
  if (!found?.news.length) throw new Error(`site/docs/${PAGE} does not say what is new in ${version}`)
  if (found.news.length > MOST) throw new Error(`site/docs/${PAGE} has ${found.news.length} lines for ${version}, and the app shows ${MOST}`)
  const long = found.news.find(n => Buffer.byteLength(n) > LONGEST)
  if (long) throw new Error(`site/docs/${PAGE}: this is ${Buffer.byteLength(long)} bytes, and the app shows ${LONGEST}: ${long}`)
  return found.news
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const version = process.argv[2]
  try {
    console.log(version ? JSON.stringify(await newsOf(version), null, 2) : (await versions())[0].version)
  } catch (e) { console.error(`news.mjs: ${e.message}`); process.exit(1) }
}
