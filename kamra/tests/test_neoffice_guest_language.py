# //// Neoffice — added file (no upstream equivalent)
"""A guest reads the language of the hotel, whoever presses the button and also when nobody does (kamra/neoffice_guest_language.py): upstream sent
its own English, and the scheduler speaks English."""

import re
from unittest.mock import patch

import frappe

from kamra import api, banquet, banquet_ops, booking_requests, desk_extras, guest_messages, guest_outreach, neoffice_banquet_quote, recreation, settings, statements
from kamra import neoffice_phrases as phrases
from kamra.folio import post_room_night
from kamra.neoffice_phrases import CONTEXT
from kamra.tests import neoffice_sentences as sentences
from kamra.tests import test_credit_control as credit
from kamra.tests.audit_fixtures import PROP_A, d, guest_folio, make_guest, make_reservation

# with the words of a bill Frappe and ERPNext say, and those a hotel says its own way
FRENCH = {**sentences.catalogue(), "Amount": "Montant", "Quotation": "Devis", "Subtotal": "Sous-total", "Item": "Article",
          **{f"{word}:{CONTEXT}": said for word, said in sentences.catalogue(context=CONTEXT).items()}}
TEXTS = [f"{of}_{part}" for of in ("msg_confirmation", "msg_prearrival", "msg_checkin", "msg_checkout", "rec_expiry") for part in ("subject", "text")]


class TestAGuestReadsTheLanguageOfTheHotel(credit.CreditControlTestCase):
	def setUp(self):
		super().setUp()
		self.speaks("fr")
		for one in (
			# the same on a site whose catalogues are not compiled
			patch("frappe.translate.get_all_translations", lambda lang=None: FRENCH if lang == "fr" else {}),
			patch("kamra.booking_requests._email_ready", return_value=True),
			# a message that went out is recorded at once
			patch("frappe.db.commit"),
			patch.object(frappe.local, "lang", "en"),
		):
			self._stack.enter_context(one)
		self.mail = self._stack.enter_context(patch("frappe.sendmail"))
		self.hotel = frappe.db.get_value("Property", PROP_A, "property_name")

	def speaks(self, language):
		frappe.db.set_value("Property", PROP_A, "booking_language", language)

	def stay(self):
		res = make_reservation(PROP_A, self.rt, d(-1), d(1), status="Checked In", room=self.room,
		                       guest=make_guest(email="guest@ut-audit.example", phone="+919800000071"))
		frappe.db.set_value("Reservation", res.name, {"check_in_date": "2026-12-28", "check_out_date": "2027-01-01"})
		return frappe.get_doc("Reservation", res.name)

	def sent(self):
		self.assertEqual(frappe.local.lang, "en", "the language of whoever sends is put back")
		self.assertEqual(self.mail.call_count, 1)
		return frappe._dict(self.mail.call_args.kwargs)

	def test_a_text_the_hotel_has_not_written_is_in_the_language_of_its_guests(self):
		upstream = {key: settings.SETTINGS[key][1].default for key in TEXTS}
		self.assertEqual({key: settings.get_setting(PROP_A, key) for key in TEXTS}, {key: FRENCH[text] for key, text in upstream.items()})
		for key, text in upstream.items():
			# « Bienvenue à Hôtel Bellevue »: the name of the hotel takes no word before it
			self.assertNotRegex(FRENCH[text], r"\b(à|de|du|chez|par) \{property_name\}", key)
		page = settings._values(PROP_A, settings.BY_ID["front-desk"])
		self.assertEqual(page["msg_checkin_text"], FRENCH[upstream["msg_checkin_text"]], "and the settings show what leaves")
		settings.write_kv(PROP_A, "msg_checkin_text", "Hello {guest_name}, enjoy!")
		settings.clear_cache(PROP_A)
		self.assertEqual(settings.get_setting(PROP_A, "msg_checkin_text"), "Hello {guest_name}, enjoy!", "what the hotel wrote is left alone")
		self.speaks("en")
		self.assertEqual(settings.get_setting(PROP_A, "msg_checkout_text"), upstream["msg_checkout_text"])

	def test_a_hotel_that_chose_no_language_writes_in_the_one_of_the_site(self):
		self.speaks("")
		with patch.object(frappe.db, "get_default", lambda *args, **kwargs: "fr"):
			self.assertEqual(settings.get_setting(PROP_A, "msg_checkin_subject"), FRENCH["Welcome to {property_name}"])
			self.assertEqual(guest_outreach._language(frappe._dict(booking_language=None)), "fr")

	def test_the_message_of_the_scheduler_its_days_and_the_invoice_attached(self):
		settings.write_kv(PROP_A, "msg_confirmation_email", 1)
		settings.write_kv(PROP_A, "msg_checkout_email", 1)
		settings.clear_cache(PROP_A)
		res = self.stay()
		self.assertEqual(guest_messages.send_event(res.name, "Confirmation"), {"Email": "Sent"})
		mail = self.sent()
		self.assertEqual(mail.subject, FRENCH["Your booking at {property_name} is confirmed"].format(property_name=self.hotel))
		self.assertIn("28 décembre 2026", mail.message)
		self.assertIn("1er janvier 2027", mail.message)
		self.assertNotIn("Hello", mail.message)
		self.mail.reset_mock()
		folio = guest_folio(res.name)
		api.add_folio_charge(folio, "Minibar", "", 120, gst_rate=0)
		api.add_folio_payment(folio, "Cash", 50)
		frappe.db.set_value("Folio Charge", {"parent": folio}, "posting_date", "2026-12-28")
		bill = [frappe._dict(name=folio, invoice_number="INV-UT-1")]
		with patch("kamra.guest_messages._invoices", return_value=bill):
			self.assertEqual(guest_messages.send_event(res.name, "Check-out"), {"Email": "Sent"})
		page = self.sent().attachments[0]["fcontent"].decode()
		self.assertIn('lang="fr"', page)
		for said in ("<th>Montant</th>", "<td>28 décembre 2026</td>", "<td>Espèces</td>"):
			self.assertIn(said, page)

	def test_the_night_on_the_bill_that_is_sent(self):
		"""« Room 101 · STD » is written so on the bill for good: the page a guest receives says « Chambre »."""
		phrases.phrasebook.clear_cache()
		self.addCleanup(phrases.phrasebook.clear_cache)
		res = self.stay()
		self.assertTrue(post_room_night(res, "2026-12-28"))
		folio = guest_folio(res.name)
		for page in (guest_messages.invoice_html(folio), desk_extras._invoice_html(frappe.get_doc("Folio", folio))):
			self.assertIn("<td>Chambre ", page)
			self.assertNotIn("Room ", page)

	def test_the_answer_to_a_booking_request_whoever_gives_it(self):
		res = self.stay()
		booking_requests._notify_guest(res, accepted=False, reason="complet")
		mail = self.sent()
		self.assertEqual(mail.subject, FRENCH["Your booking request at {0}"].format(self.hotel))
		self.assertIn("28 décembre 2026", mail.message)

	def test_the_reminders_of_a_banquet(self):
		event = frappe._dict(name="B-1", property=PROP_A, customer_email="ut@ut-audit.example", customer_name="UT", event_date="2026-12-28",
		                       event_name="Fête", quote_number="Q-1")
		with patch("kamra.neoffice_banquet_terms.still_due", return_value=100):
			banquet_ops._email_term(event, frappe._dict(milestone="Acompte", due_date="2026-12-24"), None, reminder=True)
		mail = self.sent()
		self.assertEqual(mail.subject, FRENCH["Reminder: {0} due for your event on {1}"].format("Acompte", "28 décembre 2026"))
		self.assertIn("24 décembre 2026", mail.message)
		self.mail.reset_mock()
		banquet_ops.maybe_email_guest_quote_chase(event, {})
		mail = self.sent()
		self.assertEqual(mail.subject, FRENCH["Following up: quotation {0}"].format("Q-1"))
		self.assertIn("28 décembre 2026", mail.message)

	def test_the_quotation_of_a_banquet_and_the_invitation_to_taste(self):
		hall = frappe.get_doc({"doctype": "Venue", "property": PROP_A, "venue_name": "Grande salle", "capacity": 80, "base_price": 900}).insert(
			ignore_permissions=True).name
		name = banquet.create_enquiry(property=PROP_A, venue=hall, event_date=d(20), customer_name="UT Fête", attendees=10, session="Evening",
		                              customer_email="ut@ut-audit.example")["function"]
		frappe.db.set_value("Venue Booking", name, {"event_date": "2026-12-28", "event_name": "Anniversaire", "quote_number": "Q-1",
		                                            "quote_version": 1, "quote_valid_till": "2026-12-24"})
		with patch("kamra.banquet_ops._quote_pdf", return_value=None):
			self.assertEqual(banquet_ops.send_quotation(name)["sent"], ["email"])
		mail = self.sent()
		self.assertEqual(mail.subject, FRENCH["Quotation {0} — {1}"].format("Q-1", "Anniversaire"))
		for said in ("Devis Q-1", "Bonjour UT Fête,", "<strong>28 décembre 2026</strong>", "<strong>Grande salle</strong>", "24 décembre 2026", "Montant",
		             FRENCH["Thank you,"]):
			self.assertIn(said, mail.message)
		for upstream in ("Dear", "Please", "valid till", "Amount", "2026-12-"):
			self.assertNotIn(upstream, mail.message)
		self.mail.reset_mock()
		self.the_two_pages_say_the_same_in_english(name)
		settings.write_kv(PROP_A, "banquet_tasting_allowed", 1)
		settings.clear_cache(PROP_A)
		banquet_ops.schedule_tasting(name, "2026-12-20 18:30:00")
		mail = self.sent()
		self.assertIn("20 décembre 2026, 18:30", mail.message)
		self.assertIn("SUMMARY:" + FRENCH["Food tasting - {0}"].format("Anniversaire"), mail.attachments[0]["fcontent"].decode())

	def the_two_pages_say_the_same_in_english(self, name):
		"""kamra/neoffice_banquet_quote.py follows the page of upstream: red here, take over there what upstream changed."""
		self.speaks("en")
		doc, payload = frappe.get_doc("Venue Booking", name), banquet.banquet_document(name, "quote")
		payload["totals"].update(discount=50, service_charge=20, service_charge_percent=10, tax=12.5, subtotal=900, taxable=870,
		                         tax_summary=[{"gst_rate": 8.1, "tax": 12.5}, {"gst_rate": 0, "tax": 0}])
		upstream, ours = (re.sub(r"\s+|(?<=>)|(?=<)", " ", page(doc, payload)).split() for page in (banquet_ops._quote_html, neoffice_banquet_quote.quote_page))
		self.assertEqual(" ".join(ours), " ".join(upstream).replace(doc.venue, "Grande salle"))
		self.assertIn("@ 8.1%", " ".join(ours))
		self.speaks("fr")

	def test_the_reminder_of_a_company_and_its_statement(self):
		frappe.db.set_value("Corporate Account", self.company, "contact_email", "ap@utcredit.test")
		self.terms(days=30)
		self.bill(500)
		with patch("kamra.ledger.aging_date", return_value=d(30)), patch("kamra.night_audit.alert_staff"):
			self.assertTrue(statements.send_property_reminders(PROP_A)["sent"])
		mail = self.sent()
		self.assertEqual(mail.subject, FRENCH["Payment reminder from {0}"].format(self.hotel))
		self.assertIn(FRENCH["Your statement of account is attached."], mail.message)
		self.assertIn(FRENCH["Statement of account"], mail.attachments[0]["fcontent"].decode())

	def test_the_end_of_a_membership(self):
		settings.write_kv(PROP_A, "rec_expiry_email", 1)
		settings.clear_cache(PROP_A)
		plan = recreation.save_plan(PROP_A, "UT Week", "Week", 300)["name"]
		who = recreation.register_customer(PROP_A, "UT Ends", email="ends@ut-audit.example")["name"]
		sold = recreation.sell_membership(who, plan, starts_on=d(-3))["name"]
		frappe.db.set_value("Recreation Membership", sold, "ends_on", "2026-12-28")
		self.assertEqual(recreation._expiry_notice(sold, 1, 0), 1)
		self.assertEqual(self.sent().subject, FRENCH["Your membership at {property_name} ends on {ends_on}"].format(
			property_name=self.hotel, ends_on="28 décembre 2026"))

	def test_the_check_in_link_the_desk_sends(self):
		with patch("kamra.agents_channels.send_outbound", return_value={"sent": True}) as sent:
			api.send_precheckin_link(self.stay().name)
		said = FRENCH["Hi {0}, check in early and skip the front-desk queue for your stay: {1}"]
		self.assertTrue(sent.call_args.args[3].startswith(said.split("{0}")[0]), sent.call_args.args[3])
		self.assertNotIn("skip the", sent.call_args.args[3])


# the inherited tests of the credit control run in their own module
for _name in dir(credit.CreditControlTestCase):
	if _name.startswith("test_"):
		setattr(TestAGuestReadsTheLanguageOfTheHotel, _name, None)
