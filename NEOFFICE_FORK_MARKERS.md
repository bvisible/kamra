<!-- //// Neoffice — added file (no upstream equivalent) -->
# Fork markers: what cannot carry a marker comment

Read by `neoffice-ci/scripts/fork_markers.py`. Every change to upstream code carries a `//// Neoffice` comment with its reason;
these files cannot.

| Artifact | Why |
|---|---|
| `kamra/public/frontend/**` | The built single-page app, committed as upstream commits it. Rebuilt with `npm run build` in `frontend/` after a change to `frontend/` or a merge. |
| `frontend/src/i18n/locales/fr.json` | Added file, data only: the French dictionary (7,104 keys, one per entry of `catalog.csv`), translated with the vocabulary of the hotel space, then reviewed. JSON cannot carry a `////` comment; the rule is in `NEOFFICE.md`. `npm run i18n:coverage` lists any string of `catalog.csv` still missing here. The names of the End of Day checks are those of the staff alert e-mails (`neohotel/locale/fr.po`), so the screen and the e-mail say the same words, with one entry beyond the catalogue (`Unusual against this property's history`); an entry where « Open » names a state is never written as an order, and a button that opens something is never written as a state. |
| `frontend/src/i18n/locales/de.json` | Upstream's German dictionary with two Neoffice entries (the title and the sentence of the reception's card of the meals the restaurant's till put on the rooms, `components/MealsOnTheRooms.tsx`), translated with the hotel space's vocabulary. JSON cannot carry a `////` comment; the reason is here and in `NEOFFICE.md`. |
| `frontend/src/i18n/catalog.csv` | Upstream catalogue of the UI strings with one Neoffice row: `Individual`, the booking type the server keeps in English, shown translated in the « Type » column of the reservations list (`screens/configs.ts`, marked; translated in the catalogue's languages and in French). CSV cannot carry a `////` comment; the reason is here. |
| `frontend/src/i18n/languages.json` | Upstream registry of UI languages with one Neoffice row: `fr` (Français), so the desk's French users get French in the framed Hotel space. JSON cannot carry a `////` comment; the reason is here. |
| `kamra/kamra/doctype/property/property.json` | Upstream's Indian defaults of a new hotel removed (`timezone` Asia/Kolkata, `country` India, `currency` INR): a new hotel takes the instance's zone, country and currency in `Property.before_insert` (marked there), and never moves the ERP's clock (`on_update`, marked). A first hotel had put a whole ERP on Calcutta time (neoffice-maintenance#3433, 27.11.2026). Also the `5000` default of `security_deposit_amount` removed (a leftover of India: a new hotel asked a refundable deposit of 5,000 in its own currency on every stay; a hotel that wants a deposit sets it). JSON cannot carry a marker. |
