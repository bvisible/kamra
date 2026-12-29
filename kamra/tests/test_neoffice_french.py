# //// Neoffice — added file (no upstream equivalent)
"""Everything the server says to a person has its French (kamra/locale/fr.po, frontend/src/i18n/locales/fr.json), and reaches the screen in
it. A merge of upstream that brings a sentence makes the first test red: translate it (`python -I kamra/tests/neoffice_sentences.py` lists
what is missing), or say in `kamra/neoffice_phrases.json` that nobody reads it."""

import json
import re
import unittest
from unittest.mock import patch

import frappe
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request, Response

from kamra import neoffice_phrases as phrases
from kamra import owners
from kamra.authz import act_as
from kamra.tests import neoffice_sentences as sentences
from kamra.tests.audit_fixtures import AuditTestCase, ensure_user

OWNER = "ut.french.owner@example.com"
GAP = re.compile(r"\{[^{}]*(?:\{\w*\}[^{}]*)*\}|%\(\w+\)s|%[sd]|<[^<>]+>")
PREFIX = re.compile(r"^[A-Z]+(?:_[A-Z]+)+:")


def _answer(body, path="/api/method/kamra.forecast.forecast", status=200, lang="fr", **form):
	response = Response(json.dumps(body), content_type="application/json", status=status)
	with patch.object(frappe.local, "lang", lang), patch.object(frappe.local, "form_dict", frappe._dict(form)):
		phrases.after_request(Request(EnvironBuilder(path=path).get_environ()), response)
	return json.loads(response.get_data())


class TestEverySentenceHasItsFrench(unittest.TestCase):
	def test_nothing_the_server_says_is_left_in_english(self):
		rows = sentences.missing()
		self.assertFalse(rows, json.dumps({what: list(found.items())[:15] for what, found in rows.items()}, indent=1, ensure_ascii=False))

	def test_the_name_of_an_action_is_read_however_it_is_given(self):
		"""`log_action("check_in", …)` and `log_action(action_type="create_reservation", …)`: the second was in no list, and shown in English."""
		self.assertLessEqual({"check in", "create reservation", "guest blacklisted", "guest blacklist removed"}, set(sentences.read()["actions"]))

	def test_a_translation_keeps_the_values_the_tags_and_the_code_of_its_sentence(self):
		"""A value lost or renamed stops the request in French only; a refusal's code (« PIN_REQUIRED: ») is read by the screens."""
		wrong = []
		for source, said in [*sentences.catalogue().items(), *sentences.catalogue(context=phrases.CONTEXT).items()]:
			if sorted(GAP.findall(source)) != sorted(GAP.findall(said)) or PREFIX.findall(source) != PREFIX.findall(said):
				wrong.append((source, said))
			elif source == said and len(source.split()) > 2:
				wrong.append((source, "left in English"))
		self.assertEqual(wrong, [])

	def test_the_screens_recognise_a_refusal_said_in_french(self):
		"""`REFUSAL` of frontend/src/lib/neoffice.ts: the refusal of upstream it stands for, by its words in English."""
		screen = (sentences.APP.parent / "frontend/src/lib/neoffice.ts").read_text()
		rules = {name: re.compile(rx, re.I) for name, rx in re.findall(r"^  (\w+): /(.+)/i,$", screen, re.M)}
		self.assertEqual(set(rules), {"noPrice", "creditControl", "till", "codeExpired"})
		french = sentences.catalogue()
		for name, words in {
			"noPrice": "These dishes have no price",
			"creditControl": "Credit control blocks",
			"till": "NO_OPEN_SESSION: open your till",
		}.items():
			found = [s for s in french if words in s]
			self.assertTrue(found, words)
			for source in found:
				self.assertRegex(source, rules[name])
				self.assertRegex(french[source], rules[name])


class TestTheAnswerIsInTheReadersLanguage(AuditTestCase):
	"""With sentences of its own, so that it says the same on a site whose catalogues are not compiled."""

	properties = ()

	def setUp(self):
		super().setUp()
		self.book = phrases.Phrasebook({
			"Choose at least one role.": "Choisissez au moins un rôle.",
			"Room {0} is empty - needs cleaning": "La chambre {0} est vide : à nettoyer",
			"Night audit for {0} was held - {1}.": "La clôture de {0} attend : {1}.",
			"{0}: not in Kamra": "{0} : absent de Kamra",
			"{0} {1}: not in Kamra": "{0} {1} : absent de Kamra",
			"The till is closed": "La caisse est fermée",
			"New task: {0} - Room {1}": "Nouvelle tâche : {0} - Chambre {1}",
			"New task: {0}": "Nouvelle tâche : {0}",
			"no guest name": "aucun nom de client",
			"room {0} is not a {1} room": "la chambre {0} n'est pas une chambre {1}",
		}.items(), {"Deep Clean": "Nettoyage en profondeur", "Wedding": "Mariage", "Room {0}": "Chambre {0}"}.items())
		one = patch.object(phrases, "phrasebook", lambda lang: self.book)
		one.start()
		self.addCleanup(one.stop)

	def test_a_sentence_and_a_filled_in_one_are_said_in_french_wherever_they_are(self):
		out = _answer({"message": {"summary": "Choose at least one role.", "rows": [
			{"title": "Room 12 is empty - needs cleaning", "name": "NTF-1", "nights": 3, "read": False, "by": None}]}})
		self.assertEqual(out, {"message": {"summary": "Choisissez au moins un rôle.", "rows": [
			{"title": "La chambre 12 est vide : à nettoyer", "name": "NTF-1", "nights": 3, "read": False, "by": None}]}})

	def test_a_refusal_is_said_in_french_and_its_class_stays(self):
		row = json.dumps({"message": "Choose at least one role.", "title": "Message", "indicator": "red"})
		out = _answer({"exception": "frappe.exceptions.ValidationError: Choose at least one role.", "exc_type": "ValidationError",
		               "exc": json.dumps(["Traceback … Choose at least one role."]), "_server_messages": json.dumps([row])}, status=417)
		self.assertEqual(out["exception"], "frappe.exceptions.ValidationError: Choisissez au moins un rôle.")
		self.assertEqual(json.loads(json.loads(out["_server_messages"])[0])["message"], "Choisissez au moins un rôle.")
		self.assertIn("Choose at least one role.", out["exc"], "a trace is not a sentence")

	def test_a_sentence_inside_another_is_said_too_and_the_closest_template_wins(self):
		self.assertEqual(self.book.say("Night audit for Lakeside was held - The till is closed."), "La clôture de Lakeside attend : La caisse est fermée.")
		self.assertEqual(self.book.say("Room 12: not in Kamra"), "Room 12 : absent de Kamra")

	def test_a_sentence_made_of_pieces_and_the_words_in_it_are_said_too(self):
		self.assertEqual(self.book.say("New task: Deep Clean - Room 12"), "Nouvelle tâche : Nettoyage en profondeur - Chambre 12")
		self.assertEqual(self.book.say("New task: Wedding"), "Nouvelle tâche : Mariage")
		self.assertEqual(self.book.say("no guest name; room 12 is not a Suite room"), "aucun nom de client; la chambre 12 n'est pas une chambre Suite")

	def test_a_name_or_a_value_alone_is_never_translated(self):
		"""« Room 12 » is the name of a room somebody typed, « Deep Clean » the value of a field: the screen saves back what it reads."""
		for value in ("Deep Clean", "Wedding", "Room 12", "Room Deluxe"):
			self.assertEqual(self.book.say(value), value)

	def test_the_activity_log_speaks_french_and_keeps_what_somebody_typed(self):
		"""`rationale` is written in English once and for all: said as the answer leaves, under the names an answer gives it and nowhere else."""
		self.book.journal = phrases.Journal(
			{"Voided {0} {1} by {2}": "Annulé : {0} {1} par {2}", "{0} settings: {1}": "Réglages {0} : {1}", "Payment {0} by {1}": "Paiement {0} par {1}",
			 "{0} departed": "Départ de {0}", "Merged {0} into {1}: {2}": "{0} fusionné dans {1} : {2}"}.items(),
			{"; moved {0}": "\u00a0; déplacé {0}", " from {0}": " depuis {0}"}.items(),
			{"Food & Beverage": "Restauration et boissons", "Minibar": "Mini-bar", "Cash": "Espèces", "Front Desk": "Réception", "Check-in time": "Heure d'arrivée",
			 "Checked Out": "Départ enregistré"},
			("Food & Beverage", "Minibar"), self.book)
		for written, said in {
			"Payment CHF 120 by Cash": "Paiement CHF 120 par Espèces",
			"Voided Food & Beverage dinner CHF 38 by Marie; moved T-1": "Annulé : Restauration et boissons dinner CHF 38 par Marie\u00a0; déplacé T-1",
			"Front Desk settings: Check-in time, Checked Out": "Réglages Réception : Heure d'arrivée, Départ enregistré",
			"Minibar: two waters from the bar CHF 9": "Mini-bar\u00a0: two waters from the bar CHF 9",
			"Merged A into B: the guest departed": "A fusionné dans B : the guest departed",
			"Merged A into B: a towel from reception": "A fusionné dans B : a towel from reception",
			"12 → 14; moved T-1": "12 → 14\u00a0; déplacé T-1",
			"The till is closed": "La caisse est fermée",
			"Guest changed their mind": "Guest changed their mind",
		}.items():
			with self.subTest(written=written):
				self.assertEqual(self.book.journal.say(written), said)
		row = {"rationale": "Marie departed", "guest_name": "Marie departed", "detail": {"note": "Marie departed"}}
		self.assertEqual(_answer({"message": [row]}), {"message": [{**row, "rationale": "Départ de Marie"}]})

	def test_an_arrival_and_the_note_of_its_steps_are_said_in_french_in_the_log(self):
		french = sentences.catalogue()
		logged = [s for template, said in sentences.lists()["journal"].items() for s in said or [template]]
		journal = phrases.Journal([(s, french[s]) for s in logged], (), {"Walk-in": "Sans réservation"}, (), phrases.Phrasebook([(s, french[s]) for s in sentences.lists()["said"] if s in french]))
		for written, said in {
			"Marie Dupont into 101": "Marie Dupont dans 101",
			"Marie Dupont into the whole villa": "Marie Dupont dans toute la villa",
			"Check-in step guest_ids done for Marie Dupont": "Étape d'arrivée «\u00a0guest_ids\u00a0» faite pour Marie Dupont",
			"Check-in step billing_check done for Marie Dupont: Walk-in": "Étape d'arrivée «\u00a0billing_check\u00a0» faite pour Marie Dupont\u00a0: Sans réservation",
			"Check-in step guest_ids done for Marie Dupont: Walk-in ID": "Étape d'arrivée «\u00a0guest_ids\u00a0» faite pour Marie Dupont\u00a0: " + french["Walk-in ID"],
			"Check-in step guest_ids skipped for Marie Dupont: Backfill after check-in": "Étape d'arrivée «\u00a0guest_ids\u00a0» ignorée pour Marie Dupont\u00a0: " + french["Backfill after check-in"],
			"Check-in step guest_ids skipped for Marie Dupont: passport at the embassy": "Étape d'arrivée «\u00a0guest_ids\u00a0» ignorée pour Marie Dupont\u00a0: passport at the embassy",
		}.items():
			with self.subTest(written=written):
				self.assertEqual(journal.say(written), said)

	def test_the_state_of_a_stay_is_said_in_french_in_the_log(self):
		"""v2.8.16 writes « Marie Dupont: Checked In, room 101 »: of the whole sentence, only the room had its French."""
		french, held = sentences.catalogue(), sentences.lists()
		logged = [s for template, said in held["journal"].items() for s in said or [template]] + held["journal_by_hand"]
		journal = phrases.Journal([(s, french[s]) for s in logged], [(s, french[s]) for s in held["pieces"]])
		for written, said in {
			"Marie Dupont: Checked In, room 101": "Marie Dupont\u00a0: arrivée enregistrée, chambre 101",
			"Marie Dupont: Checked In": "Marie Dupont\u00a0: arrivée enregistrée",
			"Marie Dupont: Checked Out, room 101": "Marie Dupont\u00a0: départ enregistré, chambre 101",
			"Marie Dupont: Checked Out": "Marie Dupont\u00a0: départ enregistré",
		}.items():
			with self.subTest(written=written):
				self.assertEqual(journal.say(written), said)

	def the_lines_of_a_bill(self):
		french = sentences.catalogue(context=phrases.CONTEXT)
		self.book.lines = phrases.Phrasebook((piece, french[piece]) for pieces in sentences.lists()["lines"].values() for piece in pieces)

	def test_a_line_the_hotel_posts_itself_is_said_in_french_and_a_typed_one_stays(self):
		"""« Room 101 · STD » reached the guest's bill and the invoice in English: written so for good, and read again by the code."""
		self.the_lines_of_a_bill()
		night = {"charge_type": "Room", "auto_posted": 1}
		for row, said in (
			({**night, "description": "Room 101 · STD"}, "Chambre 101 · STD"),
			({**night, "description": "Room 101 · STD · extra bed"}, "Chambre 101 · STD · lit supplémentaire"),
			({**night, "description": "Room 101 · STD · 2 extra beds"}, "Chambre 101 · STD · 2 lits supplémentaires"),
			({**night, "description": "Extra bed · Room 101"}, "Lit supplémentaire · Chambre 101"),
			({**night, "description": "Room 101 · STD · day use · full day"}, "Chambre 101 · STD · à la journée · journée entière"),
			({**night, "description": "Room 101 · STD · day use · 3 h · split"}, "Chambre 101 · STD · à la journée · 3 h · réparti"),
			({**night, "description": "VOID: Room 101 · STD - Room 101 · wrong"}, "Annulation\u00a0: Chambre 101 · STD - Room 101 · wrong"),
			({"charge_type": "Meal Plan", "auto_posted": 1, "description": "Petit-déjeuner × 2 adult(s)"}, "Petit-déjeuner × 2 adulte(s)"),
			({"charge_type": "Room", "description": "Room 101 · STD"}, "Chambre 101 · STD"),  # the statement, the sheet of a departure
			({"charge_type": "Laundry", "auto_posted": 0, "description": "Reversal: Room 12 · shirts"}, "Correction\u00a0: Room 12 · shirts"),
			({"charge_type": "Room", "auto_posted": 0, "description": "Room service · wine"}, "Room service · wine"),
			({"charge_type": "Room", "description": "Room Revenue"}, "Room Revenue"),  # a transaction code
			({**night, "description": ""}, ""),
			({**night, "description": None}, None),
		):
			self.assertEqual(_answer({"message": {"lines": [row]}}), {"message": {"lines": [{**row, "description": said}]}}, row)
		row = {**night, "description": "Room 101 · STD"}
		self.assertEqual((phrases.line_in("fr", row), phrases.line_in("en", row), phrases.line_in(None, row)), ("Chambre 101 · STD", *["Room 101 · STD"] * 2))

	def test_an_invoice_in_german_or_in_italian_has_its_own_words_too(self):
		"""A customer of the accounts has a language of their own: these lines are the only sentences of the hotel said in it."""
		pieces = {piece for of in sentences.lists()["lines"].values() for piece in of}
		row = {"charge_type": "Room", "auto_posted": 1, "description": "Room 101 · STD · 2 extra beds"}
		for lang, said in (("de", "Zimmer 101 · STD · 2 Zusatzbetten"), ("it", "Camera 101 · STD · 2 letti supplementari")):
			words = sentences.catalogue(sentences.CATALOGUE.with_name(f"{lang}.po"), context=phrases.CONTEXT)
			self.assertEqual(set(words), pieces, lang)
			for piece, translated in words.items():
				self.assertEqual(sorted(GAP.findall(piece)), sorted(GAP.findall(translated)), piece)
			book = phrases.Phrasebook(())
			book.lines = phrases.Phrasebook(words.items())
			with patch.object(phrases, "phrasebook", lambda _lang, book=book: book):
				self.assertEqual(phrases.line_in(lang, row), said)

	def test_the_log_says_in_french_the_night_that_was_voided(self):
		self.the_lines_of_a_bill()
		self.book.journal = phrases.Journal({"Voided {0} {1} by {2}": "Annulé\u00a0: {0} {1} par {2}"}.items(), (), {"Room": "Chambre"}, ("Room",), self.book)
		said = _answer({"message": [{"rationale": "Voided Room Room 101 · STD · extra bed by Marie"}]})
		self.assertEqual(said, {"message": [{"rationale": "Annulé\u00a0: Chambre Chambre 101 · STD · lit supplémentaire par Marie"}]})

	def test_the_log_says_in_french_what_changed_on_a_record(self):
		"""What `kamra.activity` writes of a save, field by field, and the row of a record made or deleted; a text somebody typed stays as it is."""
		journal = phrases.Journal(
			{"order confirmed": "commande confirmée", "{0} taken to the bank{1}": "{0} porté à la banque{1}"}.items(),
			{". Note: {0}": ". Remarque\u00a0: {0}", "{0} changed": "{0}\u00a0: modifié"}.items(),
			{"Yes": "Oui", "No": "Non", "None": "Aucun", "Per Person": "Par personne"}, (), self.book,
			{"Price": "Prix", "Description": "Description", "Meal Price": "Prix du repas", "Price Basis": "Base du prix", "Phone": "Téléphone",
			 "Guest": "Client", "Active": "Actif", "Rows": "Lignes", "added": "ajouté\u00a0:"})
		for written, said in {
			"Rösti: Price CHF 12.00 → CHF 14.00, Description changed": "Rösti\u00a0: Prix CHF 12.00 → CHF 14.00, Description\u00a0: modifié",
			"Marie Dupont: Phone changed": "Marie Dupont\u00a0: Téléphone\u00a0: modifié",
			"Brunch (B-1): Active yes → no, Price Basis none → Per Person": "Brunch (B-1)\u00a0: Actif oui → non, Base du prix aucun → Par personne",
			"Brunch: Rows: + Coffee 3; - Tea 2": "Brunch\u00a0: Lignes\u00a0: + Coffee 3; - Tea 2",
			"Rösti: Price CHF 12.00 → CHF 14.00. Note: Guest changed it": "Rösti\u00a0: Prix CHF 12.00 → CHF 14.00. Remarque\u00a0: Guest changed it",
			"Table 4: order confirmed": "Table 4\u00a0: commande confirmée",
			"CHF 250.00 taken to the bank. Note: slip 12": "CHF 250.00 porté à la banque. Remarque\u00a0: slip 12",
			"Bag 3: 2 of 4 Shirt, 1 of 1 Tie": "Bag 3\u00a0: 2/4 Shirt, 1/1 Tie",
			"Marie Dupont: Room 12 is too hot": "Marie Dupont: Room 12 is too hot",
			"Guest changed their mind": "Guest changed their mind",
			"Price CHF 12.00, Active yes": "Price CHF 12.00, Active yes",
		}.items():
			with self.subTest(written=written):
				self.assertEqual(journal.say(written), said)
		self.book.journal = journal
		row = {"action_type": "menu_item_added", "rationale": "Rösti: Meal Price CHF 12.00, Active yes"}
		self.assertEqual(_answer({"message": [row]})["message"][0]["rationale"], "Rösti\u00a0: Prix du repas CHF 12.00, Actif oui")
		row = {"what": "guest_list_changed", "detail": "added Jean Dupont, added Guest"}
		self.assertEqual(_answer({"message": [row]})["message"][0]["detail"], "ajouté\u00a0: Jean Dupont, ajouté\u00a0: Guest")
		for kept in ({"action_type": "document_added", "rationale": "Guest list.pdf"}, {"action_type": "guest_request", "rationale": "Guest list"}):
			self.assertEqual(_answer({"message": [kept]}), {"message": [kept]}, "the name of a file, or what somebody typed")

	def test_every_field_the_log_may_name_has_its_french(self):
		"""The labels come from the site: one that has no French in the dictionary of the screens has it in the catalogue. What the log
		never names (a section, a figure nobody types) may stay in English."""
		from kamra import activity

		french = {f"{label}:{phrases.CONTEXT}": said for label, said in sentences.catalogue(context=phrases.CONTEXT).items()}
		labels = phrases._labels(french, phrases._screens("fr"))
		named = {
			(name, field.label)
			for name in frappe.get_all("DocType", filters={"module": "Kamra", "istable": 0}, pluck="name") if name not in activity.SKIPPED
			for field in activity._fields(frappe.new_doc(name)) if field.label and not field.get("is_custom_field")  # said by the app that adds it
		}
		self.assertGreater(len(named), 600)
		self.assertEqual(sorted((name, label) for name, label in named if label not in labels), [])

	def test_a_field_another_application_adds_is_named_in_its_own_french(self):
		"""NeoHotel adds the country of residence to a guest: the log said it in English, for no dictionary of Kamra has it."""
		held = frappe.get_all

		def rows(doctype, *args, **kwargs):
			return ["Country of residence", "A field nobody translated"] if doctype == "Custom Field" else held(doctype, *args, **kwargs)

		with patch.object(frappe, "get_all", rows):
			labels = phrases._labels({"Country of residence": "Pays de résidence", "Status": "État"}, {})
		self.assertEqual(labels.get("Country of residence"), "Pays de résidence")
		self.assertNotIn("A field nobody translated", labels)
		self.assertNotIn("Status", labels, "a field of Kamra is said in the words of the hotel only")

	def test_the_night_is_closed_in_the_language_of_the_hotel(self):
		"""Frappe runs its tasks in English, and what a night is refused for stays in the log of the audits as it was said."""
		from kamra import night_audit

		spoken = []
		with patch.object(frappe.local, "lang", "en"), patch.object(frappe.db, "get_default", lambda *args, **kwargs: "fr"):
			for trigger in ("Scheduled", "Manual"):
				night_audit.record_run("ut-french", trigger, lambda: spoken.append(frappe.local.lang))
			self.assertEqual(frappe.local.lang, "en", "the language of the task is put back")
		self.assertEqual(spoken, ["fr", "en"])

	def test_a_document_read_from_the_framework_keeps_its_texts(self):
		"""It is saved back as it was read, and the code looks for some of its texts in English."""
		doc = {"doctype": "Notification", "title": "Room 12 is empty - needs cleaning"}
		for path, form in (("/api/resource/Reservation/R-1", {}), ("/api/method/frappe.client.get", {"doctype": "Reservation"})):
			self.assertEqual(_answer({"data": doc}, path, **form), {"data": doc})
		row = json.dumps([json.dumps({"message": "The till is closed"})])
		said = _answer({"_server_messages": row}, "/api/resource/Reservation/R-1", status=417)["_server_messages"]
		self.assertEqual(json.loads(json.loads(said)[0])["message"], "La caisse est fermée")

	def test_the_rest_of_the_erp_an_english_reader_and_a_connected_agent_read_what_was_written(self):
		body = {"message": "Choose at least one role."}
		self.assertEqual(_answer(body, "/api/method/some_app.api.save"), body)
		self.assertEqual(_answer(body, lang="en"), body)
		self.assertEqual(_answer(body, "/mcp"), body)

	def test_the_name_of_a_guest_stays_hidden_from_an_owner_in_every_language(self):
		"""Upstream reads « booked » in the refusal to hide it: in French the refusal has another word, and named the guest."""
		ensure_user(OWNER, ["Owner"])
		french = "La chambre est réservée (RES-1, Madame Secrète, arrivée le 2026-05-06) pendant cette période."
		source = "Room is booked ({0}, {1}, arriving {2}) during this window."
		book = phrases.Phrasebook([("La chambre est réservée ({0}, {1}, arrivée le {2}) pendant cette période.", source)])
		read = frappe.get_doc

		def refuse(*args, **kwargs):
			raise frappe.ValidationError(french)

		def written(what, *args, **kwargs):  # the hold is refused; the framework still reads the account
			return refuse() if isinstance(what, dict) else read(what, *args, **kwargs)

		with act_as(OWNER), patch.object(frappe.local, "lang", "fr"), patch.object(phrases, "_sources", lambda lang: book), \
				patch.object(owners, "_managed_rooms", lambda *a, **k: ["R-1"]), patch.object(owners, "_room_type_of", lambda room: "T"), \
				patch("kamra.api.create_booking", refuse), patch.object(frappe, "get_doc", written):
			for call in (lambda: owners.block_unit("P", "R-1", "2026-05-06", "2026-05-08"),
			             lambda: owners.book_unit("P", "R-1", "2026-05-06", "2026-05-08", guest_name="UT")):
				with self.assertRaises(frappe.ValidationError) as refused:
					call()
				self.assertIn(str(refused.exception), {frappe._(said, lang) for lang in ("en", "fr") for said in (
					"That unit is already booked for those dates.", "That unit is not free for those dates.")})
				self.assertNotIn("Secrète", str(refused.exception))
