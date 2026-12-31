<!-- //// Neoffice — added file (no upstream equivalent) -->
# Fork markers: what cannot carry a marker comment

Read by `neoffice-ci/scripts/fork_markers.py`. Every change to upstream code carries a `//// Neoffice` comment with its reason;
these files cannot.

| Artifact | Why |
|---|---|
| `kamra/public/frontend/**` | The built single-page app, committed as upstream commits it. Rebuilt with `npm run build` in `frontend/` after a change to `frontend/` or a merge. |
| `frontend/src/i18n/locales/fr.json` | Added file, data only: the French dictionary (10,078 keys: the entries of `catalog.csv`, what the screens translate without it, and our own), translated with the vocabulary of the hotel space, then reviewed. JSON cannot carry a `////` comment; the rule is in `NEOFFICE.md`. `npm run i18n:coverage` lists any string of `catalog.csv` still missing here. The names of the End of Day checks are those of the staff alert e-mails (`neohotel/locale/fr.po`), so the screen and the e-mail say the same words, with one entry beyond the catalogue (`Unusual against this property's history`); an entry where « Open » names a state is never written as an order, and a button that opens something is never written as a state. Two words are never mixed up: « acompte » is the money paid in advance on the price, « caution » the money held against damage and given back; upstream says « deposit » for both, so each sentence is read on its screen. |
| `frontend/src/i18n/locales/de.json` | Upstream's German dictionary with a few Neoffice entries (the reception's card of the meals the restaurant's till put on the rooms, `components/MealsOnTheRooms.tsx`; the two sentences of System Health under the product's name; the setting of the night audit alerts) the 122 entries v2.8.13 left without German, translated with the hotel space's vocabulary, and a few corrections: five labels of the banquets translated for another sense (`Cleared by` is the time the hall is emptied, upstream said « released by »; `Billing on`, `Stamp the quotation`, `The working number`, `What was it`); under the lines of a payment, `Entered {entered} · Left {left}` is an amount typed and what remains, upstream's German said « left » as of a guest. JSON cannot carry a `////` comment; the reason is here and in `NEOFFICE.md`. |
| `frontend/src/i18n/catalog.csv` | Upstream catalogue of the UI strings with one Neoffice row: `Individual`, the booking type the server keeps in English, shown translated in the « Type » column of the reservations list (`screens/configs.ts`, marked; translated in the catalogue's languages and in French). CSV cannot carry a `////` comment; the reason is here. |
| `frontend/src/i18n/languages.json` | Upstream registry of UI languages with one Neoffice row: `fr` (Français), so the desk's French users get French in the framed Hotel space. JSON cannot carry a `////` comment; the reason is here. |
| `kamra/neoffice_phrases.json` | Added file, data only: the sentences upstream writes without `_()`, by what becomes of them (`said`: put in French as the answer leaves; `asked_by_name`: asked through a variable; `left`: a header, a prompt, a value the code compares; `said_by_another_app`; `spelled`: a sentence made of pieces, with each sentence it becomes; `inside`: a value or a name, only said inside another sentence, its French under the context « NeoHotel »; `lines`: the pieces of the line of a bill the hotel posts itself, same context; `journal`, `journal_by_hand` and `pieces`: what the activity log says of an action, only put in French under the names an answer gives it). Read by `kamra/neoffice_phrases.py` and by `kamra/tests/test_neoffice_french.py`. |
| `kamra/kamra/doctype/property/property.json` | Upstream's Indian defaults of a new hotel removed (`timezone` Asia/Kolkata, `country` India, `currency` INR): a new hotel takes the instance's zone, country and currency in `Property.before_insert` (marked there), and never moves the ERP's clock (`on_update`, marked). A first hotel had put a whole ERP on Calcutta time (neoffice-maintenance#3433, 27.11.2026). Also the `5000` default of `security_deposit_amount` removed (a leftover of India: a new hotel asked a refundable deposit of 5,000 in its own currency on every stay; a hotel that wants a deposit sets it). JSON cannot carry a marker. |
| `kamra/kamra/doctype/venue/venue.json`, `kamra/kamra/doctype/banquet_menu/banquet_menu.json`, `kamra/kamra/doctype/banquet_service_item/banquet_service_item.json`, `kamra/kamra/doctype/experience/experience.json`, `kamra/kamra/doctype/pos_outlet/pos_outlet.json` | India's tax rates removed as the default of a new hall, menu, service, extra and till (18 % and 5 %): a rate nobody said is the one of the hotel's country, asked in `kamra/neoffice_default_tax.py`. The same file says that a damage billed at a close-out is an indemnity, with no VAT outside India (marked in `kamra/banquet.py` and `venue_booking.py`). A Swiss hotel quoted a hall at 18 %. JSON cannot carry a marker. |
| `kamra/kamra/doctype/banquet_receipt/banquet_receipt.json` | One hidden field added, `payment_term`: the line of the payment schedule picked on this receipt. Upstream ticked that line whatever the amount and forgot which receipt paid it; the money now settles the schedule (`kamra/neoffice_banquet_terms.py`), so the choice has to stay on the receipt. JSON cannot carry a marker. |
| `frontend/public/apple-touch-180.png`, `frontend/public/favicon-32.png` | Upstream's icons replaced by the Neoffice icon of the design system: the product shows as NeoHôtel, which has no mark of its own. An image cannot carry a marker. |
| `frontend/public/manifest.webmanifest` | The installed application is named NeoHôtel, with the Neoffice icon (`npm run brand:check` holds it). JSON cannot carry a marker. |
| `frontend/package.json` | Four scripts added, `refusal:check` (`scripts/neoffice-refusal-check.mjs`), `brand:check` (`scripts/neoffice-brand-check.mjs`), `desk-language:check` (`scripts/neoffice-desk-language-check.mjs`) and `french:check` (`scripts/neoffice-french-check.mjs`). JSON cannot carry a marker. |
| `package.json` | Root `build` script guarded as in our other forks: an instance keeps the committed app (`[skip-build]`), only `FORCE_REBUILD=1` builds. Upstream's runs `npm install` and Vite on every `bench build`, and Vite empties `kamra/public/frontend` first. JSON cannot carry a marker. |
| `kamra/translations/es.csv`, `pt.csv`, `ar.csv`, `zh.csv` | The lines whose English source is a server message renamed to NeoHôtel carry the new name on both sides, so the translation still applies. CSV cannot carry a marker. |
| `kamra/kamra/doctype/guest_loyalty_point_entry/guest_loyalty_point_entry.json` | Upstream's `loyalty_point_entry.json` under a name of its own: « Loyalty Point Entry » is ERPNext's record, and the migrate of an ERP put Kamra's definition in its place (neoffice-maintenance#4299, 25.12.2026). A merge that changes upstream's file is carried into this one. JSON cannot carry a marker. |
| `kamra/kamra/doctype/hotel_integration_request/hotel_integration_request.json` | Upstream's `integration_request.json` (v2.8.15) under a name of its own: « Integration Request » is Frappe's record, the journal of every online payment, and the migrate of an ERP would put Kamra's definition in its place. A merge that changes upstream's file is carried into this one. JSON cannot carry a marker. |

## Contracts: what a merge must not undo

Read by `neoffice-ci/scripts/fork_contracts.py`. Why each one: `NEOFFICE.md`, « What upstream sets for a whole site is held to the hotel ».

| Contract | Rule | Pattern | Why |
| --- | --- | --- | --- |
| `kamra/hooks.py` | absent | `^website_context` | Kamra's icon and splash screen would replace those of every site it is installed on |
| `kamra/hooks.py` | absent | `^\s*"frappe\..*"kamra\.sso\.` | the sign-in and the password reset of an instance are the ERP's, not the hotel's |
| `kamra/hooks.py` | absent | `^_key\["validate"\]` | a shop or a portal may let its customers make an account with a sign-in key |
| `kamra/hooks.py` | absent | `^page_renderer = .*AgentPageRenderer` | the root of the site is the client's: /robots.txt, /llms.txt and /hotel-sitemap.xml are not the hotel's to answer |
| `kamra/hooks.py` | absent | `^website_redirects = \[\s*[{*]` | upstream's redirects would send a site's own /book page and every password link into /kamra |
| `kamra/hooks.py` | present | `"kamra\.compat_v15\.prepare_process"` | Frappe 15 keeps the hooks in its cache: what compat_v15 changes in Frappe is set before each request and job |
| `kamra/hooks.py` | absent | `^on_social_login` | the groups of a sign-in provider would rewrite the roles of an account of the ERP and empty its role profiles |
| `kamra/hooks.py` | absent | `^[^#]*"kamra\.api\.sync_plan_modules"` | no plan in this fork: a job that switches modules on would undo a hotel's own choice |
| `kamra/api.py` | absent | `conf\.get\("kamra_allowed_modules"\)` | a hotel's modules would be locked behind « Unlock » by a line of the site config |
| `kamra/install.py` | absent | `^\tensure_login_key_fields\(\)` | a table of groups that decides nothing must not stand on the ERP's Social Login Key |
| `kamra/marketplace.py` | present | `get_default\(SEND_OFF_KEY\) == "0"` | the name and e-mail of a hotel's staff would go to the vendor by default |
| `kamra/mcp_oauth.py` | present | `not held & set\(role_names\(\)\)` | a password changed anywhere in the ERP would end the key of an integration and the sign-in of the mobile application |
| `kamra/guest_documents.py` | absent | `frappe\.has_permission\("Guest", "delete_id_picture"` | Frappe 15 refuses a permission of its own name: `compat_v15.has_permission` answers it, or nobody could delete an ID picture |
| `kamra/guest_contact.py` | present | `not is_hotel_request\(path, form\)` | the phones, prints and exports of the ERP are not the hotel's to mask |
| `kamra/guest_contact.py` | present | `doc\.meta\.module != "Kamra"` | the hook runs on every document of the site |
| `kamra/session_guard.py` | present | `startswith\(\("kamra\.", "neohotel\."\)\)` | a queued job of the ERP runs even when its account was switched off since |
| `kamra/authz.py` | present | `"attached_to_doctype": \["in", list\(_GUEST_FILES\)\]` | Frappe's own rule answers for the private files of the ERP |
| `kamra/kamra/doctype/*/*.json` | absent | `^ "name": "Loyalty Point Entry"` | ERPNext's record: the migrate would put the hotel's definition in its place, and every sale that gives points would fail (neoffice-maintenance#4299) |
| `kamra/kamra/doctype/*/*.json` | absent | `^ "name": "Integration Request"` | Frappe's record: the migrate would put the hotel's definition in its place, and every online payment of the ERP would fail |
| `kamra/compat_v15.py` | present | `^def guard_guest_files` | Frappe 15 has no `extend_doctype_class`: without it a guest's ID scan is open to whoever reads the booking |
| `kamra/kamra/doctype/venue/venue.json` | absent | `"default": "(5\|18)"` | the tax rates of India would be given again to every hotel that names none |
| `kamra/kamra/doctype/banquet_menu/banquet_menu.json` | absent | `"default": "(5\|18)"` | the tax rates of India would be given again to every hotel that names none |
| `kamra/kamra/doctype/banquet_service_item/banquet_service_item.json` | absent | `"default": "(5\|18)"` | the tax rates of India would be given again to every hotel that names none |
| `kamra/kamra/doctype/experience/experience.json` | absent | `"default": "(5\|18)"` | the tax rates of India would be given again to every hotel that names none |
| `kamra/kamra/doctype/pos_outlet/pos_outlet.json` | absent | `"default": "(5\|18)"` | the tax rates of India would be given again to every hotel that names none |
| `kamra/banquet.py` | present | `from kamra\.neoffice_banquet_terms import due_line, settle` | a banquet paid in full would ask for its three milestones again |
| `kamra/kamra/doctype/venue_booking/venue_booking.py` | present | `from kamra\.neoffice_banquet_terms import close_to_the_cent, settle` | the schedule of a banquet follows the money received, also when some is given back |
| `kamra/hooks.py` | present | `"kamra\.neoffice_phrases\.after_request"` | the refusals and the answers upstream writes without `_()` would be in English again |
| `kamra/hooks.py` | present | `"kamra\.neoffice_app_door\.has_app_permission"` | the tile of the hotel would stand in the menu of people whom the page refuses |
| `kamra/desk_extras.py` | present | `lines, folio\.charges\)` | the bill sent by the desk would say « Room 101 » to a guest who reads French |
| `kamra/guest_messages.py` | present | `lines, f\.charges\)` | the bill sent at check-out would say « Room 101 » to a guest who reads French |
| `kamra/owners.py` | present | `english\(exc\)\.lower\(\)` | upstream reads the English words of a refusal: said in another language, it would go out as it is |
| `kamra/security.py` | present | `_asked_outside\(` | the hotel would switch off, or change, the code the site asks of the other roles of the ERP |
| `kamra/guest_contact.py` | present | `_hotel_roles\(\)` | a customer of the website would see the hotel's own phone masked on its pages |
| `kamra/ledger.py` | present | `quantize\(Decimal\("0\.00001"\)` | the total of a bill is rounded once: with four decimals first, a price without VAT at 8.1 % ends a centime too high |
| `frontend/src/components/BookingDialog.tsx` | present | `data-kf="more-toggle"` | framed on a phone, the ways out upstream adds to the foot of a booking wait behind « More »: shown, they left the form 119 px |
| `frontend/src/AppShell.tsx` | absent | `<(WhatsNewTour\|UpdateNag)` | a page opened alone, a bill for instance, would be covered by the news of upstream, which send the staff to a screen kept hidden here |

## The workflows of the fork

Each carries its own marker; listed here so that a merge of upstream looks at them. A list and not a table row: a row
above would excuse the file from the check.

- `.github/workflows/tests.yml` (added): the fleet's app CI (`bvisible/neoffice-ci`) on our Frappe 15 with payments,
  at every push to `version-15`.
- `.github/workflows/tests-16.yml` (added): the same on our Frappe 16 with ERPNext, at night and by hand. Its input
  `app_ref` plays another commit, such as upstream's tag, to tell a red of ours from a red of theirs.
- `.github/workflows/fork-markers.yml` (added): this file's own check, at every push.
- `.github/workflows/ci.yml`: also runs on `version-15` (job `frontend`); its Frappe 16 job `evals` is left out there.
- `.github/workflows/linters.yml`: also runs on `version-15`.
- **Switched off in the settings of the repository, and to stay so**: `release`, `release-please`, `nightly`, `assets`,
  `docs`, `ghcr-retention`, `deploy-smoke`, `vps-doctor` (they publish or deploy) and `agent` (it starts an agent that
  may write to the repository), `demo-login` (it signs in to upstream's public demonstration four times a day) and
  `image-secrets` (it reads the container image upstream publishes, every week). A new workflow of upstream's that publishes, deploys or starts an agent is switched off
  at the merge that brings it, and added to this line.

## Merge record

| Date | Upstream line | From | To | Notes |
| --- | --- | --- | --- | --- |
| 2026-12-25 | `main` | v2.8.3 (`63fd19b9a`) | v2.8.13 (`4cbbfd77d`) | Whole merge. Ours removed because upstream carries it: the idempotency key of the booking page, the rate the charge form starts at, the first hotel of a new browser, the tax taken out of a meal at billing. |
| 2026-12-27 | `main` | v2.8.13 (`4cbbfd77d`) | v2.8.15 (`537112bea`) | Whole merge. Ours removed because upstream carries it: the language picker that made the top bar wider than a phone, the date filter that ran out of its card. |
| 2026-12-29 | `develop` | v2.8.15 (`537112bea`) | `18580bd8e` (after v2.8.16) | Whole merge. Ours removed because upstream carries it: the country of the hotel, and the address of its page, in what the booking page tells search engines. |
