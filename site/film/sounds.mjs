// Writes what is to be heard and when: node sounds.mjs FOLDER_OF_TAKES > sounds.json
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { TAKES, sounds } from './plan.mjs'
console.log(JSON.stringify(sounds(Object.fromEntries(TAKES.map(t => [t.name, JSON.parse(readFileSync(join(process.argv[2], `${t.name}.json`), 'utf8')).log])))))
