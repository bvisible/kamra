//// Neoffice — added file (no upstream equivalent).
/** The language of a page opened alone from the desk's frame (lib/dir.ts), and the last words a French screen read in English.
 *  A bill opened in a tab of its own is not framed: it could not read the desk's language and the guest's paper came out in English
 *  (neoffice-maintenance#3468). Pure Node: the real code, bundled with esbuild, on a stand-in for the browser. */
import assert from "node:assert/strict"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"
import { build } from "esbuild"

const src = fileURLToPath(new URL("../src/", import.meta.url))
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "desk-language-"))
await build({
  entryPoints: { dir: src + "lib/dir.ts" }, bundle: true, format: "esm", platform: "node", outdir: dir, logLevel: "silent",
  plugins: [{
    // the dictionaries are read by Vite: not what is looked at here
    name: "no-dictionary",
    setup(b) {
      b.onResolve({ filter: /^\.\/locales$/ }, () => ({ path: "locales", namespace: "stub" }))
      b.onLoad({ filter: /.*/, namespace: "stub" }, () => ({ contents: "export const ensureDictionary = async () => {}", loader: "js" }))
    },
  }],
})

// One browser: what it saved stays from one page to the next, as the frame and the tab of one person do.
const saved = new Map()
let copy = 0
async function page({ at, desk }) {
  const html = { attributes: {}, setAttribute(k, v) { this.attributes[k] = v }, getAttribute(k) { return this.attributes[k] ?? null } }
  const location = { pathname: at, search: desk ? "?embed=1" : "", origin: "https://hotel.test" }
  const window = { location, dispatchEvent() {} }
  window.self = window
  window.top = window.parent = desk ? { location, document: { documentElement: { getAttribute: () => desk } } } : window
  Object.assign(globalThis, {
    window,
    document: { documentElement: html },
    localStorage: { getItem: (k) => saved.get(k) ?? null, setItem: (k, v) => saved.set(k, String(v)) },
    fetch: async () => ({ ok: true, json: async () => ({ message: { enabled: ["en", "fr", "de"] } }) }),
  })
  const { initLang, setLang } = await import(`${pathToFileURL(path.join(dir, "dir.js")).href}?page=${++copy}`)
  await initLang()
  return { lang: () => html.attributes.lang, setLang }
}

assert.equal((await page({ at: "/kamra/billing/F-1" })).lang(), "en", "a browser that knows nothing starts in English, as upstream")
assert.equal((await page({ at: "/kamra/reservations", desk: "fr" })).lang(), "fr", "the frame follows the desk")
assert.equal((await page({ at: "/kamra/billing/F-1" })).lang(), "fr", "the bill opened alone from that frame speaks the desk's language")
assert.equal((await page({ at: "/kamra/reservations", desk: "de-CH" })).lang(), "de", "a desk in another language is followed")
const alone = await page({ at: "/kamra/grc/R-1" })
assert.equal(alone.lang(), "de", "and so is the registration card opened after it")
alone.setLang("en")
assert.equal((await page({ at: "/kamra/billing/F-1" })).lang(), "en", "a language picked in the application is kept")
await page({ at: "/kamra/book/hotel", desk: "fr" })
assert.equal(saved.get("kamra-guest-lang"), undefined, "the guest's own language is not touched")

const screen = (name) => fs.readFileSync(`${src}screens/${name}.tsx`, "utf8")
assert.doesNotMatch(screen("FolioView"), /taxLabel\(\)\.toLowerCase\(\)/, "the tax keeps its capitals on the bill")
assert.doesNotMatch(screen("ReservationDetail"), /\} child`|^\s*Finish check-in \(/m, "the children and the check-in button go through the dictionary")

fs.rmSync(dir, { recursive: true, force: true })
console.log("desk language checks passed")
