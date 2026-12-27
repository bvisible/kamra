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

/** Screens Neoffice does not offer, in any menu nor in the search: the engine's own assistant (Nora is the assistant), the
 *  vendor's shop, and the experience bookings of v2.8.15. */
//// Neoffice — « Experience bookings »: upstream offers them to every hotel; what a walk-in pays there goes in the hotel's
//// till and in no account of the ERP. Decided on 27.12.2026: kept out of the menus. The screen still opens at its address.
//// To offer them again, take the route off this list, once that money reaches the books as a banquet's does.
export const HIDDEN_SCREENS: readonly string[] = ["/assistant", "/agents", "/marketplace", "/experience-desk"]
/** Settings pages left out with them, and the vendor's usage reporting (switched off, see kamra/telemetry.py). */
export const HIDDEN_SETTINGS: readonly string[] = ["ai", "usage"]
