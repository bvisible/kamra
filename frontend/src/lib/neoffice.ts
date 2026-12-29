//// Neoffice — added file (no upstream equivalent).
//
// What Neoffice shows instead of the engine's name, and what it leaves out of the engine. Upstream's TRADEMARK.md asks a
// changed fork offered as a service to carry a name of its own and to say it is based on Kamra PMS: the screens say
// NeoHôtel, System Health says the rest. The technical names stay (the app `kamra`, the address /kamra, the DocTypes,
// the roles, the X-Kamra-* headers of the webhooks).
//
// No import here: scripts/neoffice-brand-check.mjs loads this file with Node alone.

export const PRODUCT_NAME = "NeoHôtel"
export const ENGINE_NAME = "Kamra PMS"
/** The Neoffice icon of the design system, where the engine's mark stood. In frontend/public. */
export const PRODUCT_MARK = "neoffice-icon.svg"

// The engine's name as a word of a sentence. Not inside a technical name (X-Kamra-Event), and not the vendor's own paid
// services, which keep their name where a country pack offers them. No lookbehind: an older Safari refuses the whole file.
const ENGINE_IN_TEXT = /(^|[^\w-])Kamra(?: PMS)?(?!\w| (?:Verify|Connect)\b)/g

/** A sentence of the interface, with the product's name where the engine's stood. */
export function productName(text: string): string {
  return text.includes("Kamra") ? text.replace(ENGINE_IN_TEXT, `$1${PRODUCT_NAME}`) : text
}

const PRICED = new WeakMap<object, [RegExp, string][]>()
/** A label upstream writes with the currency already in it (« Quote CHF », screens/configs.ts), in the language of `dictionary`, where it is
 *  kept once with « {cur} » in its place. Undefined when no label of the dictionary is written so. */
export function currencyLabel(dictionary: Record<string, string>, source: string): string | undefined {
  let labels = PRICED.get(dictionary)
  if (!labels) {
    labels = Object.keys(dictionary).filter((k) => k.split("{").length === 2 && k.includes("{cur}")).map((k) =>
      [new RegExp(`^${k.split("{cur}").map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("((?:[^\\s\\w]{1,3}|[A-Z]{2,3}|R\\$|kr) ?)")}$`), dictionary[k]])
    PRICED.set(dictionary, labels)
  }
  for (const [label, said] of labels) {
    const hit = label.exec(source)
    if (hit) return said.replace("{cur}", hit[1])
  }
}

/** Screens Neoffice does not offer, in any menu nor in the search: the engine's own assistant (Nora is the assistant), the
 *  vendor's shop, the experience bookings of v2.8.15, the leisure centre and the central reservations of a group of hotels
 *  (one hotel per instance; until 27.12.2026 only the menu of the desk left those two out, and the hotel opened by itself kept them). */
//// Neoffice — « Experience bookings »: upstream offers them to every hotel; what a walk-in pays there goes in the hotel's
//// till and in no account of the ERP. Decided on 27.12.2026: kept out of the menus. The screen still opens at its address.
//// To offer them again, take the route off this list, once that money reaches the books as a banquet's does.
export const HIDDEN_SCREENS: readonly string[] = [
  "/assistant", "/agents", "/marketplace", "/experience-desk", "/recreation", "/crs",
]
/** Settings pages left out with them, and the vendor's usage reporting (switched off, see kamra/telemetry.py). */
export const HIDDEN_SETTINGS: readonly string[] = ["ai", "usage"]
/** The five videos upstream puts on « Finish setting up »: its own product, by its name and in English, on YouTube. Neoffice has its
 *  manual and its films; `npm run brand:check` holds the condition where the card is drawn. */
export const VENDOR_VIDEOS: boolean = false

/** What a refusal of the server is about, read in its words. Upstream looks for the English ones; the server speaks the reader's language
 *  (`kamra/locale/fr.po`), and a refusal nobody recognised lost its way out: the « Open the till » link, the free dish to confirm, the reason
 *  that lifts the credit control. `kamra/tests/test_neoffice_french.py` holds the French words to these. */
export const REFUSAL = {
  noPrice: /no price|pas de prix/i,
  creditControl: /credit control blocks|contrôle de crédit bloque/i,
  till: /till|session|cashier|caisse/i,
  codeExpired: /expired|expiré/i,
} as const

/** The codes a screen reads to choose what it does next (it asks for the supervisor's PIN, it offers the override of the credit). */
export const CODES_READ: readonly string[] = ["CREDIT_BLOCKED", "SUPERVISOR_PIN_REQUIRED"]

/** A refusal of the engine opens with a code (« NO_OPEN_SESSION: open your till… »), and upstream shows it to the person as it is.
 *  The sentence without it; the codes in `kept` stay, for the screen that still has to read them. */
export function withoutCode(refusal: string, kept: readonly string[] = []): string {
  const [, code, said] = /^([A-Z]+(?:_[A-Z]+)+):\s*(\S[\s\S]*)$/.exec(refusal) ?? []
  return !said || kept.includes(code) ? refusal : said[0].toUpperCase() + said.slice(1)
}
