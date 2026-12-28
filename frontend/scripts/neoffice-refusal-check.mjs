//// Neoffice — added file (no upstream equivalent).
/** What a person reads when the server refuses (neoffice-maintenance#3468). Upstream's refusals open with a code (« NO_OPEN_SESSION: open
 *  your till… ») and were shown with it; on a note, they were drawn at the top of the page, out of the window of the person who had pressed
 *  « Record » further down. Pure Node: the real code, bundled with esbuild. The place on the screen is looked at in a browser, by
 *  `scripts/e2e/scenarios/hotel-swiss-pack.mjs` of neoffice-devops. */
import assert from "node:assert/strict"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"
import { build } from "esbuild"

const root = fileURLToPath(new URL("../../", import.meta.url))
const src = `${root}frontend/src/`
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "refusal-"))
await build({
  entryPoints: { api: src + "lib/api.ts", neoffice: src + "lib/neoffice.ts" },
  bundle: true, format: "esm", platform: "node", outdir: dir, logLevel: "silent",
  plugins: [{
    name: "stand-ins",
    setup(b) {
      b.onResolve({ filter: /^\.\/(i18n|offline)$/ }, (a) => ({ path: a.path.slice(2), namespace: "stub" }))
      b.onLoad({ filter: /.*/, namespace: "stub" }, () => ({ contents: "export const t = (s) => s", loader: "js" }))
    },
  }],
})
// no BroadcastChannel: the one the application opens between its tabs would keep Node from ending
Object.assign(globalThis, { window: globalThis, BroadcastChannel: undefined, localStorage: { getItem: () => null, setItem() {}, removeItem() {} } })
const load = (name) => import(pathToFileURL(path.join(dir, `${name}.js`)).href)
const { serverError } = await load("api")
const { CODES_READ, REFUSAL, withoutCode } = await load("neoffice")

const files = (at, ending) => fs.readdirSync(at, { recursive: true, encoding: "utf8" }).filter((f) => ending.test(f)).map((f) => path.join(at, f))
const read = (file) => fs.readFileSync(file, "utf8")
const refused = (message) => serverError({ status: 417, body: JSON.stringify({ _server_messages: JSON.stringify([JSON.stringify({ message })]) }) })

// On a note, the refusal follows the window
const note = read(`${src}screens/FolioView.tsx`)
const banner = /\{error && \(([\s\S]*?)\n {6}\)\}/.exec(note)?.[1] ?? ""
assert.match(banner, /role="alert"/, "a refusal is said to who does not see it")
assert.match(banner, /className="sticky /, "a refusal stays in the window of who pressed")
assert.match(banner, /withoutCode\(/, "and shows no code")

// The sentence of the till, as the server says it in French
const till = /^msgid "NO_OPEN_SESSION: [^\n]*"\nmsgstr "([^\n]*)"$/m.exec(read(`${root}kamra/locale/fr.po`))[1]
const shown = refused(till)
assert.doesNotMatch(shown, /[A-Z]+_[A-Z]/, "the person reads no code")
assert.match(shown, /^Ouvrez /, "the sentence opens with a capital")
assert.match(shown, REFUSAL.till, "and is still recognised, for the link to the till")
const menu = JSON.parse(read(`${src}i18n/locales/fr.json`))
assert.deepEqual([...shown.matchAll(/«\s(.+?)\s»/g)].map((m) => m[1]), [menu.Cashier], "it names the till by the name the menu wears")

// Every code of the server is cut, but the ones a screen reads
const codes = new Set([...CODES_READ, ...files(`${root}kamra`, /\.py$/).filter((f) => !/[\\/](tests|scripts)[\\/]/.test(f))
  .flatMap((f) => [...read(f).matchAll(/["']([A-Z]+(?:_[A-Z]+)+): /g)].map((m) => m[1]))])
assert.ok(codes.size > 5, "the codes of the server are found")
const screens = files(src, /\.tsx?$/).filter((f) => !f.endsWith(path.join("lib", "neoffice.ts"))).map(read)
const readBy = [...codes].filter((code) => screens.some((text) => new RegExp(`["'/^(]${code}\\b`).test(text)))
for (const code of readBy) assert.ok(CODES_READ.includes(code), `a screen reads ${code}: add it to CODES_READ (lib/neoffice.ts)`)
for (const code of codes) {
  const said = refused(`${code}: the reason why.`)
  assert.equal(said, CODES_READ.includes(code) ? `${code}: the reason why.` : "The reason why.")
  assert.equal(withoutCode(said), "The reason why.", "and where it is shown, none is left")
}
assert.equal(serverError({ status: 417, body: JSON.stringify({ exception: "frappe.exceptions.ValidationError: PIN_REQUIRED: enter it." }) }),
  "Enter it.", "the other way a refusal comes")
for (const whole of ["Room 12 is occupied", "TVA: 8.1 %", "NO_OPEN_SESSION:", "Folio F_A: closed"]) assert.equal(refused(whole), whole)

fs.rmSync(dir, { recursive: true, force: true })
console.log(`refusal checks passed (${codes.size} codes of the server, ${readBy.length} read by a screen)`)
