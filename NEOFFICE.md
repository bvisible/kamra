<!-- //// Neoffice — added file (no upstream equivalent) -->
# Neoffice fork of Kamra PMS

This repository is a fork of [Kamra PMS](https://github.com/Kamra-PMS/kamra-pms) (Apache-2.0), kept by bVisible /
Neoservice to run Kamra inside Neoffice. It is not the Kamra project and is not endorsed or supported by it.
Following [TRADEMARK.md](TRADEMARK.md), the name "Kamra" stays with upstream: the product built on this fork is called
NeoHôtel and says it is based on Kamra PMS.

## Branch

`version-15` is the only branch: upstream `main` at v2.8.15 plus the changes listed here. Upstream stays reachable
through the `upstream` remote.

## What differs from upstream

Every change carries a `//// Neoffice` comment with its reason: `grep -rn "////" kamra`.

- **Frappe 15 support** (upstream targets Frappe 16 only). `kamra/compat_v15.py` and about a hundred marked lines:
  custom rights ("Permission Types") answered from Custom DocPerm, the map of rights the SPA draws its menus from,
  empty Time fields kept empty, cache reads that see a write made after a miss, fields Frappe 15 drops from a query
  (`last_seen`, `void_seen`), a reserved word in an `order_by`, three `["in", ["", None]]` filters that did not match
  NULL. Tests: `kamra/tests/test_compat_v15.py`. Measured on Frappe 15: evaluation harness 312/312, reception journey
  13/13, full suite 1,550 of 1,563 (the rest fail on Frappe 16 too, or are tests that call Frappe 16 functions).
  Since v2.8.13 also: the guests' files (upstream hangs their guard on `extend_doctype_class`, a hook of Frappe 16:
  `guard_guest_files` puts the same two rules on Frappe 15's own File), the headers a page adds to its answer (the page's security
  policy, the MCP challenge: `response_headers`, `send_response_headers`; without them every page of `/kamra` was an error on Frappe 15),
  what a session's row holds (`session_data`), the page « Roles & permissions » (`shipped_grants`: what
  "back to the defaults" means where DocPerm has no column for a custom right), and `prepare_process`, called before every request
  and job: Frappe keeps the hooks of the apps in its cache, so a worker may never import `hooks.py`.
  A new Custom DocPerm is born with "read" and "export" on: `seed_grants` says every right it copies, and the patch
  `patches/neoffice/take_back_unshipped_rights` takes back what the copy had given beyond Kamra's own rights before v2.8.13 (30 reads,
  among them the till's sessions to housekeeping). `sync_permission_types` (`install.py`, marked) says them too, on either version.
- **The latest Frappe 16 keeps a session under a hash of its id** (`kamra/csrf.py`, `kamra/session_guard.py`, `stored_sid`, marked): upstream
  looks the id itself up, so a token shared by two tabs and the end of a switched-off account's sessions found nothing there. Remove
  when upstream does it.
- **Remove it all when Neoffice runs Frappe 16**: delete `kamra/compat_v15.py`, `kamra/tests/test_compat_v15.py` and
  the marked lines.

- **What upstream sets for a whole site is held to the hotel** (Kamra is installed on every instance of an ERP, hotel or not;
  decided at the merge of v2.8.13, `kamra/guest_contact.py`, `kamra/session_guard.py`, `kamra/authz.py`, `kamra/hooks.py`, marked):
  the phone and email masked for a role without Guest: View Contact are those the hotel serves (`is_hotel_request`: Kamra's methods, a
  record or a report of its module), upstream masks every answer of the site and refuses every print view and Desk export; a queued
  job of a switched-off account is dropped when it is the hotel's; a private file is held to the desk when it belongs to a stay or a guest.
  Left out: `website_context` (Kamra's icon and splash screen on every site), the `kamra.sso` overrides of Frappe's sign-in and password
  reset, and the rule that no sign-in key may let a visitor make an account. Since v2.8.15 also left out: the groups of a sign-in provider
  that rewrite the roles of an account and empty its role profiles (`on_social_login`, the fields `kamra_*` of Social Login Key); held to
  the hotel's staff: the end of the API key and of the mobile application's sign-in when a password changes
  (`kamra/mcp_oauth.py`, `revoke_on_password_change`). Tests: `kamra/tests/test_neoffice_shared_site.py`. The
  contracts in `NEOFFICE_FORK_MARKERS.md` turn red if a merge brings them back. Remove when Kamra is installed only where a hotel is.
- **The tile of the application is for whom the page lets in** (`kamra/neoffice_app_door.py`, added; `kamra/hooks.py`, marked): upstream
  gives it to every person with a desk; here a person without a role of the hotel is refused by the page (`neohotel/activation.py`), so
  the tile asks the same rule. Remove when upstream declares a rule of its own that reads the roles of its staff.
- **No plan locks a module, nothing goes to the vendor by itself** (`kamra/api.py`, `plan_modules`; `kamra/hooks.py`; `kamra/marketplace.py`,
  `sending_on`, marked): upstream reads in the site config the plan sold by Kamra Cloud, hides the modules outside it behind « Unlock »
  and switches them on every five minutes after an upgrade; here every hotel runs every module and only its own choice switches one off. A
  request for an integration was sent to the vendor with the person's name and e-mail unless the hotel refused: here nothing leaves until
  somebody switches it on. System Health keeps upstream's list of the backups and its « How to upgrade » off the screen: Neoffice keeps the
  backups off the instance and updates the app. Tests: `kamra/tests/test_neoffice_shared_site.py`.
- **One sign-in for the whole ERP** (`kamra/security.py`, `frontend/src/screens/settings/AccessPages.tsx`, marked): upstream takes the
  two-step sign-in of the site for the hotel's. Switched off from the hotel it ended the code of every role of the ERP, and switched on it
  chose the method and the issuer for all of them. Here the hotel asks its own roles only, leaves the site's method when others use it, and
  changes nothing where the site asks everyone; the card says how far the code goes. Tests: `kamra/tests/test_neoffice_two_step.py`.
  Remove when Kamra is installed only where a hotel is.
- **A customer of the portal reads the contact details of the hotel as any visitor** (`kamra/guest_contact.py`, `_hotel_roles`, marked):
  an account of the website may hold the roles of its other pages (a course, a request); one that holds a role of the hotel is judged by the right.
- **Experience bookings** (v2.8.15, `/experience-desk`) are in no menu nor in the search, in the desk and in the hotel opened by itself
  (`HIDDEN_SCREENS` of `lib/neoffice.ts`): what a walk-in pays there goes in the hotel's till and in no account of the ERP. The screen
  answers at its address. So are « Recreation » (`/recreation`) and « Central Reservations » (`/crs`), which only the menu of the desk left out
  until 27.12.2026. Test: `npm run brand:check`.
  Upstream's « What's new » tour, whose first one presents them, is not mounted (`AppShell.tsx`): the news of Neoffice are in its manual.
- **Framed in the Neoffice desk** (`?embed=1`): the application leaves out its own menu, top bar, search and nags, draws a one-row
  menu of the area it is in (`components/FramedStrip.tsx`), talks to the desk (`kamra:route` from the frame, `kamra:navigate`
  to it: `components/FramedBridge.tsx`) and wears the desk's theme (`lib/theme.ts`). Files: `frontend/src/lib/framed.ts`,
  `components/FramedBridge.tsx`, `components/FramedStrip.tsx`, and marked lines in `AppShell.tsx`, `main.tsx`, `index.css`.
- **The statement of the month on Today** (`frontend/src/components/StatementReminder.tsx`, added; marked lines in
  `screens/Today.tsx`; `openInDesk` in `lib/framed.ts`): the hotel app (`neohotel.hesta_page.today_lines`) answers whoever keeps the
  Swiss federal statistics with the month that is due, or whose e-mail did not leave; the front desk and a site without the app get
  nothing. Each line opens the page of the month in the desk, without loading it again, and the lines are read again when the desk
  shows the frame again (`onFrameShownAgain`: the frame is only kept aside, nothing mounts again).
- **French interface** (`frontend/src/i18n/locales/fr.json`, `languages.json`): upstream ships no French. Every sentence of
  the screens (10,078 entries) is translated with the vocabulary of the Neoffice hotel space (folio = « note de client », night audit =
  « clôture du jour »). Inside the desk's frame, the application follows the desk's language (`deskLanguage` in
  `frontend/src/lib/dir.ts`, marked `//// Neoffice`). A new sentence needs its French entry in `fr.json`: `npm run french:check` reads the code
  and lists the missing ones. Upstream's `npm run i18n:coverage` does not see them all: it reads `catalog.csv`, which upstream rebuilds now
  and then (v2.8.13 brought 869 sentences it does not have). The same check refuses a label translated twice into another word: most components
  translate the label they are given, and a French word may be an English word of the dictionary too (« Sales », the rooms to clean, came
  out as « Ventes »). Such a label is given in English.
- **The server speaks French too** (`kamra/locale/fr.po`, `kamra/neoffice_phrases.py` and `.json`, added; marked lines in `kamra/hooks.py`,
  `owners.py`, `rate_sheet.py`, `api.py`): upstream asks for the translation of some 1,800 sentences and writes some 550 more straight into
  its refusals and answers. The first come from the PO file. The others are listed in `neoffice_phrases.json` and said in French as the
  answer leaves, so that seven hundred lines of upstream keep their own text. Code that reads a refusal to know what it is about reads its English
  (`neoffice_phrases.english`), and the screens know both (`REFUSAL` in `lib/neoffice.ts`). A merge that brings a sentence turns
  `kamra/tests/test_neoffice_french.py` red: `python -I kamra/tests/neoffice_sentences.py` lists what is missing. A French word may already
  belong to another application of the desk (`said_by_another_app`): it is left out of the PO file, or the hotel's word would show everywhere.
  The activity log of v2.8.16 (`kamra/activity.py`) writes what changed on a record, field by field, in English for good: the row is read part by
  part as it leaves (`Journal._record`), the label of a field from `fr.json` or from `fr.po` under « NeoHotel ». Its search looks in the text
  as it was written: a French word finds nothing there, a name or a number does.
  The line of a bill the hotel posts itself (« Room 101 · STD · extra bed ») stays in English in the database, where the code reads it again,
  and is said piece by piece (`lines` of the list): on the screens, on the bill sent by e-mail (`guest_table`), and on the invoice of the accounts,
  for which NeoHotel asks `neoffice_phrases.line_in` in the language of the customer (hence `locale/de.po` and `it.po`). What a person typed on a bill stays as typed.
  Remove `neoffice_phrases` when upstream asks for the translation of what it says.
- **A refusal is read by the person who pressed** (`withoutCode` in `lib/neoffice.ts`, marked lines in `lib/api.ts` and
  `screens/FolioView.tsx`): upstream shows the code its refusals open with (« NO_OPEN_SESSION: »), and on a note draws them at the top
  of the page whatever the button pressed. The code is cut for every screen, but the two a screen reads (`CODES_READ`), and the refusal of
  a note follows the window. A merge that makes a screen read another code: `npm run refusal:check` names it.
- **The public booking page of a hotel outside India** (`kamra/public_api.py`, `frontend/src/screens/PublicBooking.tsx`,
  `PublicListing.tsx`, `BookingEngine.tsx`, `components/BookingLinks.tsx`): no leftover security deposit of 5,000, the region
  ("Lausanne, null"), the "Powered by Kamra" line removed (the name is reserved), the booking link under `/kamra/book` (a bare
  `/book` is the Neoffice theme's page on an instance), one idempotency key per booking attempt on the listing page
  (`lib/bookingAttempt.ts`; upstream does it on the booking page since v2.8.13), a
  regional number locale and a currency symbol set apart from the figure, the real country in the structured data, and "Pay at
  hotel" forced where the country has no payment gateway (the "Payments" screen offers nothing else and says why). Tests:
  `kamra/tests/test_neoffice_public_booking.py`. Remove the payment rule the day a gateway exists for the country.
- **A till of the same site may say its rate is final** (`kamra/api.py`, `_resolve_charge_gst`, one marked hunk): Kamra replaces the
  rate of a food line by the hotel's own; a meal already invoiced by the restaurant's till at its own VAT goes on the bill as a
  transit at 0 %, or the guest pays the VAT twice. `frappe.flags.kamra_rate_is_final` is set around one call by the hotel app,
  never by a request; every other caller is taxed as before. Tests live in the hotel app (`test_the_rate_of_the_till_is_kept.py`).
  Remove the day the restaurant's revenue and VAT no longer stay in the till's invoice.
- **A country pack may say the rate of an alcohol line without a rate** (`kamra/localization/__init__.py`, `alcohol_default_tax_rate`,
  and one marked hunk in `kamra/api.py`, `_resolve_charge_gst`): Kamra gave 18 % to any alcohol line that came without a rate, the
  Indian rate, in every country (a Swiss minibar bottle carried 18 % of VAT). A pack that defines `alcohol_tax_rate(property)` says
  the rate (the Swiss pack of the hotel app: its standard rate); every other pack keeps 18, so no other country changes. Tests live
  in the hotel app (`test_the_swiss_vat_rates_follow_the_settings.py`, `test_a_hotel_outside_switzerland_is_as_before.py`). Remove
  the day upstream resolves the rate of an alcohol line from the pack.
- **The payment schedule of a banquet follows the money it received** (`kamra/neoffice_banquet_terms.py`, added; marked hunks in
  `kamra/banquet.py`, `banquet_ops.py`, `venue_booking.py` and the banquet screens): upstream settles a milestone only when somebody picks
  it on the receipt, so a banquet paid in full, closed and invoiced went on asking for its three milestones over a balance of 0. The money
  goes to the milestone picked, then to the others by due date, in part when it is not enough; money given back opens them again; the
  deposit against damage pays none of them; a banquet that was called off asks for nothing. It is worked out when a banquet is read and
  when it is saved: one paid before reads right too, and no closed banquet is saved again (its invoice would go through the accounts once
  more). A payment link and a reminder ask for what is left of a milestone.
- **A rate nobody said is the one of the hotel's country** (`kamra/neoffice_default_tax.py`, added; marked hunks in `kamra/banquet.py`,
  `venue_booking.py`, `banquet_service_item.py`, `experience.py`, `pos_outlet.py` and the banquet screens): a hall, a service and an extra
  were born at 18 % and a menu and a till at 5 %, India's rates, by the `default` of their doctypes; a Swiss hotel quoted a hall let for 900
  at 1,062. The defaults are gone; a line of a banquet without a rate asks the pack for the day of the function, a new extra or till takes
  the pack's rate when it is made, and `kamra/patches/neoffice/drop_the_indian_default_rates.py` takes the old default off a catalogue
  whose country has no such rate (a quotation already made keeps its own). The VAT paid on the cost of a function is a credit wherever
  the sale carries VAT; India alone asks 12 %. The words of India's GST (CGST, IGST, the 5 % scheme) show for a hotel in rupees only. Tests:
  `kamra/tests/test_neoffice_default_tax.py`. Remove the day upstream reads these rates from the pack.
- **A country pack may price the levy of a night** (`kamra/localization/__init__.py`, `room_levy_for_night`, and one marked hunk in
  `kamra/folio.py`, `_post_room_levy`): Kamra's room levy is a percentage of the room rate; a Swiss tourist tax is a sum for each person
  and each night. A pack that defines `room_levy_for_night(prop_doc, reservation, night_rate)` returns the amount, the tax rate and the
  words of the line (the Swiss pack of the hotel app, from the sums of its settings, or from the age table of the hotel); a pack that does
  not, or that answers None (a Swiss hotel with no sum set), leaves the percentage as it was, so no other country changes. The date of the
  night is passed as `date=` to a pack whose function declares that parameter (`inspect.signature`), so that a hotel may count a person's age
  on the night and not on the day of arrival: a pack that does not declare it is called as before (two marked lines more). The quote of a booking still knows the
  percentage only: the tourist tax is on the bill, not in the price announced. Tests live in the hotel app
  (`test_the_tourist_tax_is_per_person_and_per_night.py`). Remove the day upstream lets a pack price the levy.
- **The payment a bill proposes is in whole cents** (`frontend/src/screens/FolioView.tsx`, marked): the balance the form proposed to
  pay (and to refund) had the thousandths of the folio's tax (258.212): rounded to the cent. Remove it the day the folio rounds its tax
  lines. (The charge form that started at India's 5 % is upstream's to say since v2.8.13: it asks for a rate of the pack.)
- **A country pack may tax a meal plan by its code** (`kamra/localization/__init__.py`, `meal_plan_tax_rate`; `kamra/folio.py`, the helper
  `_meal_plan_gst` and one marked line in `post_room_night`; `kamra/pricing.py`, `kamra/kamra/doctype/reservation/reservation.py` and the
  patches `v40.lock_confirmed_night_rates` and `v48.take_tax_out_of_meal_nights`, marked): Kamra taxed every meal plan
  at the rate of the restaurant, in the folio, in the quote of a booking and in the price it locks for each night. A pack that defines `meal_plan_tax_rate(property, plan_code)`
  says the rate by the plan's code (the Swiss pack of the hotel app: the lodging rate for the continental plan, the breakfast, and the
  standard rate for a half or full board); every other pack keeps the rate of its restaurant, so no other country changes. Tests live in
  the hotel app (`test_the_breakfast_is_taxed_with_the_night.py`). Remove the day upstream lets a pack tax a meal plan.
- **The meals the restaurant's till put on the rooms, for the reception** (`frontend/src/components/MealsOnTheRooms.tsx`, one marked
  block in `screens/Billing.tsx`, two strings in `fr.json` and `de.json`): a card on « Guest bills » that lists, per stay in house, the
  meals a till of the same site invoiced and put on the bill (room, guest, each meal with its invoice, till and hour, and what the stay
  owes for them), read only. It asks the hotel app (`neohotel.till_plug.api.to_collect`, which answers hotel accounts only) and draws
  nothing where the app is absent, refuses the account or has nothing to list. Remove it with the restaurant's till on the room.
- **A row of the VAT recap of a printed bill may say who invoiced it** (`frontend/src/screens/FolioView.tsx`, one marked block in the
  recap table): the hotel app answers the call that draws the printed bill (`kamra.api.folio_invoice`) with the meals a till of the same
  site put on the bill shown at their own rate, and adds an `issuer` to each row of `tax_summary` (« Invoiced by the hotel », « Invoiced
  by the till, invoice no. … »). The row's key becomes the rate and the issuer, so that two rows of one rate are two rows, and the issuer
  is written under the rate. A row without an issuer (every upstream row) is drawn as before. Remove it with the restaurant's till on the room.
- **A credit note can aim at one line of the bill** (`frontend/src/screens/FolioView.tsx`, four marked blocks: the type of the answer, the state,
  the button, a panel; three strings in `fr.json`): the two `window.prompt` boxes of the « Credit note » button become a panel (the
  line to credit, the amount, the reason). The hotel app answers the call that draws the bill (`kamra.api.folio_invoice`) with `credit_lines`
  (the lines of the bill that its invoice in the accounts carries) and answers `kamra.ledger.issue_credit_note` itself, which takes the line
  (`charge`) and gives back that line's own VAT. Without `credit_lines` (upstream, books off) the panel asks the amount and the reason only, as
  the boxes did. Remove it the day upstream lets a credit note aim at a line.
- **The arrival form asks where the guest lives** (`frontend/src/components/CheckInDialog.tsx`, five marked blocks: the type of the flow,
  the state, the load, the save and two inputs; two strings in `fr.json`): for a hotel in Switzerland, the details of the guest gain the
  country of residence and the region or canton, which the commune asks for the tourist tax. The hotel app answers `kamra.checkin.checkin_flow`
  and `kamra.checkin.save_guest_details` itself (`guest.residence` in the flow, `residence_country` and `residence_region` in the save) and
  keeps them in two fields of the guest. Without `guest.residence` (upstream, any other country) nothing is drawn and nothing is sent, as before.
- **The arrival form asks what the arrival bulletin needs, and offers the bulletin** (`frontend/src/components/CheckInDialog.tsx`, the same marked blocks
  and one more, in the step of the registration card; four strings in `fr.json`): for a hotel in Switzerland the arrival form gains the postcode and
  the municipality of the address and the place of birth (`guest.residence.postcode`, `.municipality`, `.place_of_birth` in the flow, `residence_postcode`,
  `residence_municipality` and `place_of_birth` in the save, kept by the hotel app in three fields of the guest), and the step of the registration card
  gains a link « Guest bulletin: open to print and sign » to `/guest-bulletin?reservation=…`, a page of the hotel app (the bulletin of the
  ordinance on admission, in the language of the hotel). Without `guest.residence` (upstream, any other country) nothing is drawn and nothing is sent.
- **The badge of an open room status case has its own key** (`frontend/src/components/HkQuality.tsx`, one marked block; two strings
  in `fr.json`): upstream gives the badge and the « Open case » button one key, so French could only say one of the two. The badge asks
  for `status|Open case`; a dictionary without it shows the English words. Remove it the day upstream separates the two.
- **The night of a guest whose bill is already invoiced goes on a new bill** (`kamra/folio.py`, two marked hunks, in `_append_charge` and
  `_post_stay_fee`): a stay invoiced before the arrival left its night on a frozen bill, the save was refused and the night audit of the
  whole hotel failed on it every night. The guest in house gets a new Guest bill, as after « Settle & continue stay », and a fee charged
  once for the stay (the pets) is looked for on every bill of the stay, not on the new one only. Test: `test_neoffice_night_after_an_issued_bill.py`.
  Remove the day upstream opens that bill itself.
- **A hotel chooses who is emailed the night audit alerts** (`kamra/night_audit.py`, `kamra/folio.py`, `kamra/settings.py`, marked; two
  strings in `fr.json` and `de.json`): upstream emails a failed night audit to the accounts with the Hotel Admin role, and a held or late
  one also to those with the Finance role. The front desk setting `night_audit_alert_emails` (one address per line), once filled,
  replaces those accounts for the email only (an address no mail server would take is refused);
  the in-app notification stays theirs. Blank, nothing changes. The notices about company emails are not concerned.
- **The product shows as NeoHôtel** (`frontend/src/lib/neoffice.ts`, added; decided on 08.12.2026): the translator renames the
  engine in every sentence it draws (`productName`), so upstream's own strings follow without an edit; the technical names
  (`/kamra`, the app, DocTypes, roles, `X-Kamra-*` headers) and upstream's paid services (« Kamra Verify », « Kamra Connect »)
  stay. Marked besides: the brand blocks, the tab title, the manifest, the icon (Neoffice's: NeoHôtel has no mark of its own),
  `hooks.py`'s titles, a few server messages, and the service account's name (`install.py`: « NeoHôtel Service »; a name the
  hotel gave it stays). The version footer, the update banner, « Latest on GitHub » and « How to upgrade » are removed; System
  Health says « Based on Kamra PMS » with the engine's version. After a merge of upstream: `npm run brand:check` in `frontend/`.
- **Upstream's agent is not offered** (Nora is the assistant of Neoffice): the screens `/assistant`, `/agents` and
  `/marketplace` lead back to Today and leave every menu (`HIDDEN_SCREENS`), the help chat and the « Ask … Agent » button of
  End of Day are gone, the vendor's five videos of its own product are not on « Finish setting up » (`VENDOR_VIDEOS`), the settings pages of the agent's key and of usage reporting are not listed (`HIDDEN_SETTINGS`), nor
  is the paid concierge offered. The service account itself stays: the public booking page and the guest check-in act as it.
  It is marked as an app's own account (`install.py`: `neo_external_account = "service"`, a field of Neoffice's theme),
  so it takes none of the desk accounts of the subscription.
- **Nothing is sent to upstream by itself** (`kamra/telemetry.py`, `kamra/health.py`): upstream reports usage to kamrapms.com
  every day, on by default, from any site with the app installed, and looks for a newer release on GitHub twice a day. Both are
  off unless `site_config.json` says `kamra_telemetry: 1` / `kamra_update_check: 1`.
- **A new browser starts on the account's hotel** (`components/PropertyGate.tsx`, `hasStoredProperty` in `lib/api.ts`, marked): upstream
  takes the account's first hotel by itself since v2.8.13 (`pickOwnProperty`), but its desk draws a first screen on the
  demonstration property before the answer (a 500 in the settings): the desk waits for it. On a phone the language list is a globe alone (`AppShell.tsx`), so the top bar fits.
- **The built SPA is committed** (`kamra/public/frontend`, as upstream does): after any change to `frontend/` or a merge,
  rebuild it (`cd frontend && npm ci && npm run build`) and commit the result; never rebuild it on an instance.

## Tests and linters

At every push to `version-16`, the branch the work goes on since 29.12.2026:

- `tests-16.yml`: the suite of the app on our Frappe 16, with ERPNext; also at night and by hand. `tests.yml` is what version-15 had.
- `fork-markers.yml`: the `//// Neoffice` markers and the contracts of `NEOFFICE_FORK_MARKERS.md`.
- `ci.yml`, job `frontend`: the screen's checks, upstream's own list. Its job « Backend eval harness » is left out on our branches:
  it is written for a hotel in India on a site of its own, and 27 of its 404 checks ask for what this fork took out on purpose.
- `linters.yml`: semgrep and the marketplace install simulation.

Some tests are skipped, each with its reason above it: `grep -rn "unittest.skip" kamra/tests`. A skipped check guards
nothing: look at the list again at each upstream merge.

GitHub Actions also has upstream's release, image and documentation workflows: they stay switched off on the fork.

## Merging upstream

`git fetch upstream` and merge a release tag; a conflict in `kamra/public/frontend` is settled by rebuilding it. After each merge run `kamra/tests/test_compat_v15.py`: two tests fail on
purpose when the merge adds a cache read without `expires=True` or a field named `*_seen` on a doctype that does not
track seen. A new `new_doc` with a Time field is covered by the empty-Time test.

## Security

Findings in upstream code go to upstream, privately, through its `SECURITY.md`. Nothing about them is written here.
