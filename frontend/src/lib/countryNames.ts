//// Neoffice — added file (no upstream equivalent): the arrival window lists the countries the hotel app sends, which are
//// Frappe's English names. They are shown in the language of the screen, the value stays the English name (maintenance#3480).
import { getCountries } from "libphonenumber-js/core"
import metadata from "libphonenumber-js/metadata.min.json"

const codeByEnglishName = new Map<string, string>()

function codeOf(english: string) {
  if (!codeByEnglishName.size) {
    const names = new Intl.DisplayNames(["en"], { type: "region" })
    for (const code of getCountries(metadata)) {
      const name = names.of(code)
      if (name) codeByEnglishName.set(name, code)
    }
  }
  return codeByEnglishName.get(english)
}

/** [value, label] pairs sorted by label; a name the browser does not know keeps its English spelling. */
export function countryOptions(english: string[], language: string): [string, string][] {
  const names = new Intl.DisplayNames([language], { type: "region" })
  return english
    .map((value): [string, string] => {
      const code = codeOf(value)
      return [value, (code && names.of(code)) || value]
    })
    .sort((a, b) => a[1].localeCompare(b[1], language))
}
