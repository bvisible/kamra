# //// Neoffice — added file (no upstream equivalent)
"""The hotel's service account shows the product's name, not the engine's.

The public booking page and the guest check-in act as one account (install.AGENT_EMAIL). It shows in the user list and
in the chat, where upstream names it "Kamra Agent".
"""

import unittest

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
