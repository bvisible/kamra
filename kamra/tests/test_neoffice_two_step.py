# //// Neoffice — added file (no upstream equivalent)
"""The hotel shares its sign-in with the ERP (see kamra/security.py, `_asked_outside`): the code switched on from the hotel is asked of the
hotel's roles, and what the site asks of the others is left as it is. Upstream takes the whole site for its own."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.twofactor import should_run_2fa

from kamra import security
from kamra.tests.audit_fixtures import ensure_user

BOOKS = "UT Erp Books"  # a role of the ERP, none of the hotel
CLERK, DESK = "ut.two.step.books@example.com", "ut.two.step.desk@example.com"


def _site(**values):
	frappe.db.set_value("System Settings", "System Settings", values)
	frappe.clear_cache(doctype="System Settings")


def _read(field):
	return frappe.db.get_single_value("System Settings", field, cache=False)


class TestTheHotelSwitchesTheCodeForItsOwnRoles(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")  # nosemgrep: frappe-setuser -- the switch is the administrator's of the site
		ensure_user(CLERK, [BOOKS])
		ensure_user(DESK, ["Front Desk"])
		_site(enable_two_factor_auth=0, two_factor_method="OTP App", otp_issuer_name="Frappe Framework")
		frappe.db.set_value("Role", {"two_factor_auth": 1}, "two_factor_auth", 0)
		for one in (patch("kamra.security._can_send", return_value=True), patch.object(frappe.db, "commit", lambda *a, **k: None)):
			one.start()
			self.addCleanup(one.stop)
		frappe.clear_cache()

	def tearDown(self):
		frappe.set_user("Administrator")  # nosemgrep: frappe-setuser -- test fixture teardown
		frappe.db.rollback()
		frappe.clear_cache()
		super().tearDown()

	def the_erp_asks_its_books(self):
		_site(enable_two_factor_auth=1, two_factor_method="Email", otp_issuer_name="Fiduciary")
		frappe.db.set_value("Role", BOOKS, "two_factor_auth", 1)

	def test_the_hotel_asks_its_roles_and_switches_off_only_them(self):
		self.the_erp_asks_its_books()
		out = security.set_two_step(1, ["Front Desk"], method="OTP App")
		self.assertEqual([r["role"] for r in out["roles"] if r["on"]], ["Front Desk"])
		self.assertTrue(should_run_2fa(DESK) and should_run_2fa(CLERK))
		self.assertEqual((_read("two_factor_method"), _read("otp_issuer_name")), ("Email", "Fiduciary"), "the site had chosen")

		self.assertFalse(security.set_two_step(0)["enabled"])
		self.assertFalse(should_run_2fa(DESK))
		self.assertTrue(should_run_2fa(CLERK), "the hotel took the code of the accountants away")
		seen = security.two_step_status()
		self.assertEqual((seen["enabled"], seen["outside"], seen["everyone"]), (False, True, False))

	def test_a_site_that_asks_everyone_is_not_changed_from_the_hotel(self):
		_site(enable_two_factor_auth=1)
		frappe.db.set_value("Role", "All", "two_factor_auth", 1)
		for call in (lambda: security.set_two_step(1, ["Front Desk"]), lambda: security.set_two_step(0)):
			with self.assertRaises(frappe.ValidationError):
				call()
		self.assertTrue(should_run_2fa(CLERK) and should_run_2fa(DESK))
		seen = security.two_step_status()
		self.assertTrue(seen["enabled"] and seen["everyone"] and all(r["on"] for r in seen["roles"]))

	def test_a_site_without_it_gets_it_for_the_hotel_alone_under_the_name_of_the_product(self):
		security.set_two_step(1, ["Front Desk"], method="Email")
		self.assertEqual((_read("two_factor_method"), _read("otp_issuer_name")), ("Email", "Neoffice"))
		self.assertTrue(should_run_2fa(DESK))
		self.assertFalse(should_run_2fa(CLERK))
		security.set_two_step(0)
		self.assertFalse(int(_read("enable_two_factor_auth") or 0))
