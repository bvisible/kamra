//// Neoffice — added file (no upstream equivalent).
/** Every sentence a screen shows has its French, read from the code and not from the catalogue.
 *  `i18n:coverage` compares French with `src/i18n/catalog.csv`, which upstream rebuilds only now and then: v2.8.13 brought 869
 *  sentences the catalogue did not have, so the coverage said 100 % while the hotel's first screen read « New bookings ».
 *
 *  Read: the literals of t() / translate() / translateUI() and tn(), the sentences the server sends to the « Finish setup » list
 *  and the menu defaults (as `i18n-extract.mjs` does), and the words of the lists of screens and fields that are translated where
 *  they are shown (`label: "…"` in the files of SHOWN_LATER), and the states a type lists (`export type EnquiryStatus = "Open" | …`):
 *  a screen shows them through a variable, `translate(status)`, where no literal says the word.
 *
 *  Refused too: a label translated twice into another word. Most components translate the label they are given, so `label={t("Dirty")}`
 *  goes twice through the dictionary: « Dirty » gives « Sales », which is an English word of the dictionary as well, and the rooms to
 *  clean were shown as « Ventes ». Give such a label in English, the component translates it; one that shows its label as it comes is
 *  listed in SHOWN_AS_IS.
 *
 *  npm run french:check            exit 1 when one is missing, and says which
 *  npm run french:check -- --json  the missing ones, with the files that show them */
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..")
const src = path.join(root, "src")
const french = JSON.parse(fs.readFileSync(path.join(src, "i18n/locales/fr.json"), "utf8"))

const call = /\b(?:t|translate|translateUI)\(\s*(["'`])((?:\\.|(?!\1)[^\\])*)\1/g
const plural = /\btn\([^,()]*(?:\([^()]*\))?[^,()]*,\s*(["'`])((?:\\.|(?!\1)[^\\])*)\1\s*,\s*(["'`])((?:\\.|(?!\3)[^\\])*)\3/g
const server = /\b_\(\s*(["'])((?:\\.|(?!\1)[^\\])*)\1\s*\)/g
const menuDefaults =
  /\bS\("menu_(?:categories|courses|prep_stations|allergen_tags)",\s*"[^"\n]*",\s*"textarea",\s*"((?:\\.|[^"\\])*)"/g
const shownLater = /\b(?:label|title|blurb|description|hint|help|sub|group)\s*:\s*"((?:[^"\\]|\\.)*)"/g
const states = /\bexport type \w+\s*=\s*((?:\|?\s*"[^"]+"\s*)+)/g
const given = /\b(?:label|title)(?:\s*:\s*|=\{)(?:t|translate|translateUI)\("((?:[^"\\]|\\.)*)"\)/g
const SHOWN_AS_IS = ["components/GroupControl.tsx: Bill", "screens/StatusWall.tsx: Dirty"]
const twice = []
const SHOWN_LATER = ["lib/apps.ts", "lib/searchIndex.ts", "screens/AuditPack.tsx", "screens/ReportsHub.tsx", "screens/TapeChart.tsx", "screens/configs.ts"]

const plain = (s) => s.replace(/\\n/g, "\n").replace(/\\'/g, "'").replace(/\\"/g, '"').replace(/\\u([0-9a-fA-F]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16)))
const missing = new Map()
function need(key, file) {
  if (!/[A-Za-z]{2}/.test(key) || key.includes("${") || key in french) return
  if (!missing.has(key)) missing.set(key, new Set())
  missing.get(key).add(path.relative(root, file).split(path.sep).join("/"))
}
function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) return walk(p)
    return /\.tsx?$/.test(e.name) && !/\.d\.ts$/.test(e.name) ? [p] : []
  })
}

for (const file of walk(src)) {
  const text = fs.readFileSync(file, "utf8")
  for (const m of text.matchAll(call)) need(plain(m[2]), file)
  for (const m of text.matchAll(plural)) for (const k of [m[2], m[4]]) need(plain(k), file)
  // the words of a state start with a capital; a code (`"all"`, `"room"`) is not shown as it is
  for (const m of text.matchAll(states)) for (const w of m[1].matchAll(/"([A-Z][^"]*)"/g)) need(plain(w[1]), file)
  for (const m of text.matchAll(given)) {
    const [word, where] = [french[plain(m[1])], path.relative(src, file).split(path.sep).join("/")]
    if (word in french && french[word] !== word && !SHOWN_AS_IS.includes(`${where}: ${plain(m[1])}`))
      twice.push(`translated twice: ${JSON.stringify(plain(m[1]))} is shown « ${french[word]} » and not « ${word} »  (src/${where})`)
  }
  if (SHOWN_LATER.some((f) => file === path.join(src, f))) for (const m of text.matchAll(shownLater)) need(plain(m[1]), file)
}
for (const [name, rx] of [["onboarding.py", server], ["settings.py", menuDefaults]]) {
  const file = path.join(root, "../kamra", name)
  for (const m of fs.readFileSync(file, "utf8").matchAll(rx))
    for (const k of name === "settings.py" ? plain(m[1]).split("\n") : [plain(m[2])]) need(k.trim(), file)
}

if (process.argv.includes("--json")) {
  console.log(JSON.stringify(Object.fromEntries([...missing].map(([k, v]) => [k, [...v]])), null, 1))
} else if (missing.size) {
  for (const [k, v] of missing) console.error(`no French: ${JSON.stringify(k)}  (${[...v].join(", ")})`)
  console.error(`${missing.size} sentence(s) of the screens have no French: add them to src/i18n/locales/fr.json`)
} else console.log("every sentence of the screens has its French")
for (const line of twice) console.error(line)
process.exitCode = missing.size || twice.length ? 1 : 0
