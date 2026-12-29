//// Neoffice — added file (no upstream equivalent).
/** Every sentence a screen shows has its French, read from the code and not from the catalogue.
 *  `i18n:coverage` compares French with `src/i18n/catalog.csv`, which upstream rebuilds only now and then: v2.8.13 brought 869
 *  sentences the catalogue did not have, so the coverage said 100 % while the hotel's first screen read « New bookings ».
 *
 *  Read: the literals of t() / translate() / translateUI() and tn(), the sentences the server sends to the « Finish setup » list
 *  and the menu defaults (as `i18n-extract.mjs` does), and the words a screen shows through a variable, `translate(status)`, where no
 *  literal of the call says the word (SHOWN_LATER): the labels of a list or a field in any file, the states a type lists, the words of a
 *  record, of a pair ["key", "Words"], of a column, a message kept in a state, either side of a choice. Until 27.12 only six files were
 *  read so: « Phones », « Guest arrival », « Roles & permissions » and a hundred others stayed in English, and the check said nothing.
 *  What looks like such a word and is none (a brand, an example, a value kept in English) is listed in NOT_SHOWN.
 *  The sentences of the server are read by `kamra/tests/neoffice_sentences.py`.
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
const text = `"((?:[^"\\\\\\n]|\\\\.)*)"`
const SHOWN_LATER = [
  // a label of a list, a field or a component, wherever it is written
  new RegExp(`\\b(?:label|title|blurb|description|hint|help|sub|group|header|text|empty|placeholder)\\s*(?::|=)\\s*${text}`, "g"),
  // ["needs_connecting", "Connecting rooms"], col("food0", "Food, day"), field("imap_host", "IMAP server"), ["/seasons", "Seasons", "Its help."]
  new RegExp(`(?:\\[|\\b(?:col|field|port)\\()\\s*"[/a-z_0-9-]+",\\s*${text}`, "g"),
  new RegExp(`\\[\\s*"/[a-z0-9/-]+",\\s*"[^"\\n]*",\\s*${text}`, "g"),
  // a message kept and translated where it is shown
  new RegExp(`\\b(?:msg|setError|setMsg|setNote|setNotice)\\(\\s*${text}`, "g"),
  // either side of a choice: `!lines.length ? "Add a line." : …`; the other side when it holds a space (a code has none)
  new RegExp(`\\?\\s*${text}\\s*[:,]`, "g"),
  /(?<!doctype|parent|reason|note|item_name|fontFamily)\s*:\s*"([A-Z][^"\\\n]* [^"\\\n]*)"/g,
]
// the words of a state given as a list: `statusLabels: ["Shown to staff", "Hidden"]` (v2.8.16: the list of booking sources said them in English)
const listed = /\b\w+(?:Labels|Words|Titles)\??\s*[:=]\s*\[((?:\s*"[^"\n]+"\s*,?)+)\s*\]/g
// the choices of a menu: `const REASONS = ["Sold out", …]`, shown by `REASONS.map((r) => <option>{t(r)}</option>)`
const choices = /\bconst (\w+)(?::[^=\n]+)?\s*=\s*\[((?:\s*"[^"\n]+"\s*,?)+)\s*\]/g
const chosen = (code, name) => new RegExp(`\\b${name}\\.map\\(\\(?(\\w+)[\\s\\S]{0,200}?\\b(?:t|translate|translateUI)\\(\\1\\)`).test(code)
const record = /\bconst \w+: (?:Partial<)?Record<[^>=]*,\s*string>>?\s*=\s*\{([\s\S]*?)\n?\}/g
const states = /(?:\btype \w+\s*=|\b\w+\??:)\s*((?:\|?\s*"[^"\n]+"\s*){2,}|(?:\|\s*"[^"\n]+"\s*)+)/g
const given = /\b(?:label|title)(?:\s*:\s*|=\{)(?:t|translate|translateUI)\("((?:[^"\\]|\\.)*)"\)/g
const SHOWN_AS_IS = ["components/GroupControl.tsx: Bill", "screens/StatusWall.tsx: Dirty"]
const twice = []
// Read by a rule above, and nothing to translate: the brands, the examples of a field left empty, the words written into a file for another
// program or kept in English in the records, and the short names of the days a browser gives in the reader's language (lib/weekdays.ts).
const NOT_SHOWN = new Set([
  "Tally", "Zoho Books", "ERPNext", "OpenAI", "CGST", "SGST", "SVB", "USD", "MCP Read", "MCP Manage", "VacationRental", "HotelRoom",
  "Paneer Tikka", "Karnataka", "Sunrise Residency", "Neha Gupta",
])
const EXAMPLES = ["components/OutletExtras.tsx", "lib/nationalities.ts", "lib/countryNames.ts", "lib/neoffice.ts", "lib/weekdays.ts", "lib/tracking.ts"]

// a label written with the currency in it: `Quote ${cur()}` is looked for at « Quote {cur} » (currencyLabel, lib/neoffice.ts)
const priced = /\blabel:\s*`([^`]*\$\{cur\(\)\}[^`]*)`/g

const plain = (s) => s.replace(/\\n/g, "\n").replace(/\\'/g, "'").replace(/\\"/g, '"').replace(/\\u([0-9a-fA-F]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16)))
const missing = new Map()
function need(key, file) {
  if (!/[A-Za-z]{2}/.test(key) || key.includes("${") || key in french || NOT_SHOWN.has(key)) return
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
  for (const m of text.matchAll(priced)) need(m[1].replace("${cur()}", "{cur}"), file)
  for (const m of text.matchAll(plural)) for (const k of [m[2], m[4]]) need(plain(k), file)
  // the words of a state start with a capital; a code (`"all"`, `"room"`) is not shown as it is
  for (const m of text.matchAll(states)) for (const w of m[1].matchAll(/"([A-Z][^"]*)"/g)) need(plain(w[1]), file)
  for (const m of text.matchAll(given)) {
    const [word, where] = [french[plain(m[1])], path.relative(src, file).split(path.sep).join("/")]
    if (word in french && french[word] !== word && !SHOWN_AS_IS.includes(`${where}: ${plain(m[1])}`))
      twice.push(`translated twice: ${JSON.stringify(plain(m[1]))} is shown « ${french[word]} » and not « ${word} »  (src/${where})`)
  }
  if (EXAMPLES.some((f) => file === path.join(src, f))) continue
  const code = text.replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, " ")).replace(/(^|\s)\/\/.*$/gm, "$1")
  const words = [...SHOWN_LATER.flatMap((rx) => [...code.matchAll(rx)].map((m) => m[1])),
    ...[...code.matchAll(record)].flatMap((m) => [...m[1].matchAll(/:\s*"((?:[^"\\]|\\.)*)"/g)].map((w) => w[1])),
    ...[...code.matchAll(listed)].flatMap((m) => [...m[1].matchAll(/"([^"]+)"/g)].map((w) => w[1])),
    ...[...code.matchAll(choices)].filter((m) => chosen(code, m[1])).flatMap((m) => [...m[2].matchAll(/"([^"]+)"/g)].map((w) => w[1]))]
  // words for a person start with a capital and hold small letters; a font, a header of a file and a time zone are none
  for (const w of words)
    if (/^[A-Z(]/.test(w) && /[a-z]{2}/.test(w) && !/\w,\w|, (?:sans-)?serif|^[A-Z][a-z]+\/[A-Z]/.test(w)) need(plain(w), file)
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
