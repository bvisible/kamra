# //// Neoffice — added file (no upstream equivalent): the alerts a background job mails to the staff are written in
# //// each reader's language.
"""The scheduled night audit runs in a background job, and a job speaks English. What it mails to the staff must
still reach each person in that person's language."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.utils import getdate

from kamra import folio as folio_mod
from kamra import night_audit as na_mod
from kamra import settings as settings_mod
from kamra.tests.audit_fixtures import (
	PROP_A,
	TODAY,
	AuditTestCase,
	d,
	ensure_user,
	make_property,
)

FRENCH = "staff.alerts.fr@yopmail.com"
ENGLISH = "staff.alerts.en@yopmail.com"

# the site's own translations win over every catalogue, so the test does not depend on which apps carry French
SAID = {
	"Night audit behind - {0}": "FR behind - {0}",
	"{0}: The business date is {1}, {2} days behind today. The scheduled night audit only catches up {3} days "
	"on its own. Check in-house stays and arrivals, then close the open days from End of Day.":
		"FR {0}: date {1}, late {2}, catches {3}.",
	"Night audit held - {0}": "FR held - {0}",
	"{0}: Night audit for {1} was held - {2}. The business date was not rolled. Resolve or acknowledge the "
	"checks and run the audit from End of Day.": "FR {0}: {1} held - {2}.",
	"Vacant rooms": "FR vacant",
	"Night audit failed - {0}": "FR failed - {0}",
	"{0}: the scheduled night audit failed: {1}": "FR {0} failed: {1}",
}


class StaffAlertLanguageTestCase(AuditTestCase):
	def setUp(self):
		super().setUp()
		self.at(TODAY)
		make_property(PROP_A, business_date=d(-10))
		for email, lang in ((FRENCH, "fr"), (ENGLISH, "en")):
			ensure_user(email, ["Hotel Admin"])
			frappe.db.set_value("User", email, "language", lang)
		for source, said in SAID.items():
			frappe.get_doc({"doctype": "Translation", "language": "fr", "source_text": source,
			                "translated_text": said}).insert(ignore_permissions=True)
		self.addCleanup(setattr, frappe.local, "lang", frappe.local.lang)
		frappe.local.lang = "en"  # what a background job speaks
		self.mail = self._stack.enter_context(patch.object(frappe, "sendmail"))

	def sent_to(self, email):
		return next(c.kwargs for c in self.mail.call_args_list if c.kwargs["recipients"] == [email])

	def test_a_late_audit_is_told_to_each_person_in_their_language(self):
		folio_mod._nightly_audit_property(PROP_A, getdate(TODAY))

		french, english = self.sent_to(FRENCH), self.sent_to(ENGLISH)
		self.assertEqual(french["subject"], f"FR behind - {PROP_A}")
		self.assertTrue(french["message"].startswith(f"FR {PROP_A}: date "), french["message"])
		self.assertIn("late 10, catches 3.", french["message"])
		self.assertEqual(english["subject"], f"Night audit behind - {PROP_A}")
		self.assertIn("10 days behind today", english["message"])
		self.assertEqual(frappe.local.lang, "en", "the job gets its own language back")

	def test_a_held_audit_names_its_checks_in_the_language_of_the_reader(self):
		na_mod.hold_and_alert(PROP_A, d(-10), [{"key": "vacant_rooms", "title": "Vacant rooms", "count": 2}])

		french, english = self.sent_to(FRENCH), self.sent_to(ENGLISH)
		self.assertEqual(french["subject"], f"FR held - {PROP_A}")
		self.assertIn("FR vacant: 2", french["message"])
		self.assertEqual(english["subject"], f"Night audit held - {PROP_A}")
		self.assertIn("Vacant rooms: 2", english["message"])

	def test_a_failed_audit_is_told_in_the_language_of_the_reader(self):
		def boom():
			raise RuntimeError("boom")

		with self.assertRaises(RuntimeError):
			na_mod.record_run(PROP_A, "Scheduled", boom)

		self.assertEqual(self.sent_to(FRENCH)["subject"], f"FR failed - {PROP_A}")
		self.assertEqual(self.sent_to(FRENCH)["message"], f"FR {PROP_A} failed: boom")


# //// Neoffice — who is emailed the night audit alerts (front desk setting night_audit_alert_emails)
KEY = "night_audit_alert_emails"
FINANCE = "staff.alerts.finance@yopmail.com"
DESK = "staff.alerts.desk@yopmail.com"  # an address that is nobody's account
BOSS = "staff.alerts.boss@yopmail.com"


class NightAuditAlertAddressesTestCase(AuditTestCase):
	"""A hotel may name the addresses the night audit alerts are emailed to. Named, they replace the accounts of the
	roles; left blank, nothing changes."""

	def setUp(self):
		super().setUp()
		self.at(TODAY)
		make_property(PROP_A, business_date=d(-10))
		for user, role, lang in ((FRENCH, "Hotel Admin", "fr"), (ENGLISH, "Hotel Admin", "en"),
		                         (FINANCE, "Finance", "en")):
			ensure_user(user, [role])
			frappe.db.set_value("User", user, "language", lang)
		# only these three hold the roles, so "who is emailed" has one exact answer
		for user in set(frappe.get_all("Has Role", filters={
				"role": ("in", ["Hotel Admin", "Finance"]), "parenttype": "User",
				"parent": ("not in", [FRENCH, ENGLISH, FINANCE])}, pluck="parent")):
			frappe.db.set_value("User", user, "enabled", 0)
		# the settings are cached outside the transaction the test rolls back
		settings_mod.clear_cache(PROP_A)
		self.addCleanup(settings_mod.clear_cache, PROP_A)
		self.mail = self._stack.enter_context(patch.object(frappe, "sendmail"))

	def choose(self, value):
		settings_mod.write_kv(PROP_A, KEY, value)
		settings_mod.clear_cache(PROP_A)

	def emailed(self):
		return sorted(address for call in self.mail.call_args_list for address in call.kwargs["recipients"])

	def the_three_alerts(self):
		"""The night audit alerts, each raised by the code that raises it."""

		def late():
			folio_mod._nightly_audit_property(PROP_A, getdate(TODAY))

		def held():
			na_mod.hold_and_alert(PROP_A, d(-10), [{"key": "vacant_rooms", "title": "Vacant rooms", "count": 2}])

		def failed():
			def boom():
				raise RuntimeError("boom")

			with self.assertRaises(RuntimeError):
				na_mod.record_run(PROP_A, "Scheduled", boom)

		return {"late": late, "held": held, "failed": failed}

	def test_left_blank_the_accounts_of_the_roles_are_emailed_as_before(self):
		everyone = sorted([FRENCH, ENGLISH, FINANCE])
		expected = {"late": everyone, "held": everyone, "failed": sorted([FRENCH, ENGLISH])}
		for blank in (None, "", " \n , "):  # never set, emptied, only separators
			if blank is not None:
				self.choose(blank)
			for alert, raise_it in self.the_three_alerts().items():
				with self.subTest(alert=alert, blank=blank):
					self.mail.reset_mock()
					raise_it()
					self.assertEqual(self.emailed(), expected[alert])

	def test_named_addresses_replace_the_accounts_of_the_roles(self):
		self.choose(f"{DESK}\n{BOSS}")
		for alert, raise_it in self.the_three_alerts().items():
			with self.subTest(alert=alert):
				self.mail.reset_mock()
				raise_it()
				self.assertEqual(self.emailed(), sorted([DESK, BOSS]))

	def test_the_bell_still_rings_for_the_accounts_of_the_roles(self):
		self.choose(DESK)
		self.the_three_alerts()["held"]()
		for user in (FRENCH, ENGLISH, FINANCE):
			self.assertTrue(frappe.db.exists("Notification Log", {"for_user": user, "document_name": PROP_A}), user)

	def test_a_named_address_reads_in_its_own_language_or_in_the_site_s(self):
		self.addCleanup(frappe.clear_cache)
		frappe.db.set_default("lang", "fr")
		frappe.get_doc({"doctype": "Translation", "language": "fr", "source_text": "Night audit held - {0}",
		                "translated_text": "FR held - {0}"}).insert(ignore_permissions=True)
		frappe.local.lang = "en"  # what a background job speaks
		self.choose(f"{ENGLISH}\n{DESK}")
		self.the_three_alerts()["held"]()

		subjects = {c.kwargs["recipients"][0]: c.kwargs["subject"] for c in self.mail.call_args_list}
		self.assertEqual(subjects, {ENGLISH: f"Night audit held - {PROP_A}", DESK: f"FR held - {PROP_A}"})

	def test_the_notices_about_company_emails_stay_with_the_roles(self):
		self.choose(DESK)
		na_mod.alert_staff(PROP_A, ("Finance",), "Company emails", "Sent.")
		self.assertEqual(self.emailed(), [FINANCE])

	def test_only_email_addresses_are_saved(self):
		frappe.set_user(FRENCH)  # nosemgrep: frappe-setuser -- the hotel admin saves, the base class restores
		typed = f"{DESK}, {BOSS}; {DESK}\n"
		saved = settings_mod.save_settings(PROP_A, "front-desk", {KEY: typed})
		self.assertEqual(saved["values"][KEY], f"{DESK}\n{BOSS}")
		# Frappe's own check would keep the first of two addresses separated by a space, and say nothing
		for wrong in (f"{DESK}\nreception", f"{DESK} {BOSS}", f"The Boss <{BOSS}>"):
			with self.subTest(wrong=wrong), self.assertRaises(frappe.ValidationError):
				settings_mod.save_settings(PROP_A, "front-desk", {KEY: wrong})
		self.assertEqual(settings_mod.get_setting(PROP_A, KEY), f"{DESK}\n{BOSS}")

	def test_an_address_no_server_would_take_is_refused(self):
		frappe.set_user(FRENCH)  # nosemgrep: frappe-setuser -- the hotel admin saves, the base class restores
		for wrong in (f"{DESK}.", f"{'x' * 65}@yopmail.com", f"desk@{'d' * 64}.com"):
			with self.subTest(wrong=wrong), self.assertRaises(frappe.ValidationError):
				settings_mod.save_settings(PROP_A, "front-desk", {KEY: wrong})
		self.assertFalse(settings_mod.get_setting(PROP_A, KEY))

	def test_invisible_characters_of_a_pasted_address_are_dropped(self):
		frappe.set_user(FRENCH)  # nosemgrep: frappe-setuser -- the hotel admin saves, the base class restores
		typed = f"\u200b{DESK}\u200b\n{BOSS}\ufeff"
		saved = settings_mod.save_settings(PROP_A, "front-desk", {KEY: typed})
		self.assertEqual(saved["values"][KEY], f"{DESK}\n{BOSS}")

	def test_the_refusal_shows_what_was_typed_with_no_markup_and_no_entity(self):
		# the screen strips tags and shows entities as they are written
		frappe.set_user(FRENCH)  # nosemgrep: frappe-setuser -- the hotel admin saves, the base class restores
		with self.assertRaises(frappe.ValidationError) as refused:
			settings_mod.save_settings(PROP_A, "front-desk", {KEY: f"The Boss <{BOSS}>"})
		self.assertIn(f"The Boss \u2039{BOSS}\u203a", str(refused.exception))
