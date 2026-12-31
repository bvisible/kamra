# //// Neoffice — added file (no upstream equivalent)
"""Who finds NeoHôtel among the applications of the menu: the `has_permission` of `add_to_apps_screen` (hooks.py).

Upstream declares no rule, so every person with a desk had the tile. On our instances the pages under /kamra are the hotel's staff's
(neohotel.activation.before_request): a seller without a role of the hotel clicked the tile and read « Not Permitted » (screen test of
the dock, 01.01.2027). The tile asks the same rule as the page. Without the app neohotel nothing closes the pages, and the tile is
everybody's, as upstream has it. Remove when upstream declares a rule that reads the roles of its staff."""

import frappe


def has_app_permission() -> bool:
	if "neohotel" not in frappe.get_installed_apps():
		return True
	from neohotel import activation

	return activation.is_active() and activation.holds_a_role_of_the_hotel()
