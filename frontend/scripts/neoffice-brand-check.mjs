//// Neoffice — added file (no upstream equivalent). Run after a merge of upstream: `npm run brand:check`.
//
// It fails when the engine's name would be seen again: left in a sentence of a catalog once lib/neoffice.ts has renamed it,
// or written straight into a screen, the page's head or the manifest of the installed application.
import assert from "node:assert/strict"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import ts from "typescript"

const root = fileURLToPath(new URL("..", import.meta.url))
const read = (path) => readFileSync(join(root, path), "utf8")
const brand = {}
new Function("exports", ts.transpileModule(read("src/lib/neoffice.ts"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText)(brand)
const { HIDDEN_SCREENS, productName } = brand
const problems = []

// The rename itself.
assert.equal(productName("Kamra warns you."), "NeoHôtel warns you.")
assert.equal(productName("On Kamra PMS, and in Kamra's settings"), "On NeoHôtel, and in NeoHôtel's settings")
assert.equal(productName("Das Kamra-Konto"), "Das NeoHôtel-Konto")
assert.equal(productName("Each request carries X-Kamra-Event."), "Each request carries X-Kamra-Event.")
assert.equal(productName("Kamra Verify reads the ID, with Kamra Connect."), "Kamra Verify reads the ID, with Kamra Connect.")
assert.ok(HIDDEN_SCREENS.includes("/assistant") && HIDDEN_SCREENS.includes("/marketplace"))

// The screens left out of every menu, the hotel opened by itself included: the experience bookings are one of them, and
// a route that upstream renames would come back in the menus without a word.
for (const route of ["/experience-desk", "/recreation", "/crs"]) {
  assert.ok(HIDDEN_SCREENS.includes(route), `${route} would be offered in the menu of the hotel`)
}
const menus = read("src/lib/apps.ts")
for (const route of HIDDEN_SCREENS) {
  assert.ok(menus.includes(`"${route}"`), `${route} is no longer a route of the menus: has upstream renamed it?`)
}

// The vendor's videos of its own product, on the page that finishes the set-up: drawn only where Neoffice says so, and it says no.
assert.equal(brand.VENDOR_VIDEOS, false)
assert.ok(/VENDOR_VIDEOS && <QuickTour \/>/.test(read("src/screens/FinishSetup.tsx")), "FinishSetup draws the vendor's videos")

// Every sentence of the catalogs our hotels read.
const allowed = /X-Kamra-[A-Za-z-]+|Kamra (?:Verify|Connect)/g
for (const language of ["fr", "de", "it"]) {
  let catalog
  try {
    catalog = JSON.parse(read(`src/i18n/locales/${language}.json`))
  } catch {
    continue // a language the application does not have
  }
  for (const [key, value] of Object.entries(catalog)) {
    for (const text of [key, value]) {
      if (/Kamra/.test(productName(text).replace(allowed, ""))) problems.push(`${language}.json: ${text.slice(0, 90)}`)
    }
  }
}

// The name written straight to the screen, without going through the translator.
const straight = [/>\s*kamra\s*</, /^\s*kamra\s*$/m, /KAMRA PMS/, /alt="Kamra/, /Kamra(?: PMS)? v\{/, /asset\("kamra-mark/]
const walk = (dir) =>
  readdirSync(join(root, dir)).flatMap((name) => {
    const path = `${dir}/${name}`
    if (statSync(join(root, path)).isDirectory()) return name === "i18n" ? [] : walk(path)
    return /\.(ts|tsx)$/.test(name) ? [path] : []
  })
for (const path of walk("src")) {
  const code = read(path).replace(/^\s*\/\/.*$/gm, "") // a comment is never seen on screen
  for (const pattern of straight) if (pattern.test(code)) problems.push(`${path}: ${pattern}`)
}
for (const path of ["index.html", "public/manifest.webmanifest"]) {
  if (/Kamra/.test(read(path))) problems.push(`${path}: names the engine`)
}

if (problems.length) {
  console.error(`The engine's name would be seen again (${problems.length}):\n  ${problems.slice(0, 30).join("\n  ")}`)
  process.exit(1)
}
console.log("brand check ok")
