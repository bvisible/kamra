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
