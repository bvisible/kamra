# //// Neoffice — added file (no upstream equivalent)
"""The tile of the hotel among the applications asks a rule before it is shown (kamra/neoffice_app_door.py). Who has it where the app
neohotel holds the door is tested there, with the page itself (neohotel/tests/test_activation.py)."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from kamra.neoffice_app_door import has_app_permission


class TestTheTileAsksARule(FrappeTestCase):
	def test_the_hook_names_the_rule(self):
		[tile] = frappe.get_hooks("add_to_apps_screen", app_name="kamra")
		self.assertIs(frappe.get_attr(tile["has_permission"]), has_app_permission)

	def test_where_nothing_closes_the_pages_the_tile_is_everybodys(self):
		with patch("frappe.get_installed_apps", return_value=["frappe", "kamra"]):
			self.assertTrue(has_app_permission())
