# //// Neoffice — added file (no upstream equivalent)
"""The hotel's service account shows the product's name, not the engine's.

The public booking page and the guest check-in act as one account (install.AGENT_EMAIL). It shows in the user list and
in the chat, where upstream names it "Kamra Agent".
"""

import unittest
from unittest.mock import patch

import frappe

from kamra.install import AGENT_EMAIL, AGENT_NAME, UPSTREAM_AGENT_NAME, ensure_agent_identity


def _name():
	return tuple(frappe.db.get_value("User", AGENT_EMAIL, ["first_name", "last_name"]))


def _set_name(first, last):
	user = frappe.get_doc("User", AGENT_EMAIL)
	user.first_name, user.last_name = first, last
	user.save(ignore_permissions=True)


class TestTheServiceAccountsName(unittest.TestCase):
	def setUp(self):
		ensure_agent_identity()
		self.before = _name()

	def tearDown(self):
		_set_name(*self.before)

	def test_an_account_made_under_the_engines_name_takes_the_products(self):
		_set_name(*UPSTREAM_AGENT_NAME)
		ensure_agent_identity()
		self.assertEqual(_name(), AGENT_NAME)
		self.assertEqual(frappe.db.get_value("User", AGENT_EMAIL, "full_name"), " ".join(AGENT_NAME))

	def test_a_name_the_hotel_gave_it_stays(self):
		_set_name("Réception", "en ligne")
		ensure_agent_identity()
		self.assertEqual(_name(), ("Réception", "en ligne"))


class TestTheServiceAccountTakesNoSeat(unittest.TestCase):
	"""The account is no person of the hotel: it carries the mark that keeps it out of the licence count."""

	def setUp(self):
		field = frappe.get_meta("User").get_field("neo_external_account")
		if not field or "service" not in (field.options or "").split("\n"):
			self.skipTest("this site has no mark for an app's own account (it comes with Neoffice's theme)")

	def mark_of(self, email):
		return frappe.db.get_value("User", email, "neo_external_account")

	def test_an_account_made_before_the_mark_takes_it(self):
		ensure_agent_identity()
		frappe.db.set_value("User", AGENT_EMAIL, "neo_external_account", "")
		ensure_agent_identity()
		self.assertEqual(self.mark_of(AGENT_EMAIL), "service")

	def test_a_new_account_is_born_with_it(self):
		email = "hotel-service-account@yopmail.com"
		self.addCleanup(frappe.delete_doc, "User", email, force=True, ignore_permissions=True, ignore_missing=True)
		with patch("kamra.install.AGENT_EMAIL", email):
			ensure_agent_identity()
		self.assertEqual(self.mark_of(email), "service")


class TestASiteThatDoesNotKnowTheMark(unittest.TestCase):
	"""A value the field does not offer would refuse the save: without the choice, nothing is written."""

	def test_no_field_or_no_such_choice_writes_nothing(self):
		from kamra.install import service_mark

		for field in (None, frappe._dict(options="\nfiduciary")):
			meta = frappe._dict(get_field=lambda name, found=field: found)
			with patch.object(frappe, "get_meta", return_value=meta):
				self.assertEqual(service_mark(), {})
