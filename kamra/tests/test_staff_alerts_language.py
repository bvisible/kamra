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
